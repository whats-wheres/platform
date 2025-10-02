-- Auto-classification Functions for Geographic Feature Analysis
-- Leverages GlobalGazetteer feature classes and administrative hierarchies for intelligent dataset classification
-- Provides sophisticated spatial analysis and contextual classification capabilities

-- Function to analyze gazetteer feature density within dataset boundaries
CREATE OR REPLACE FUNCTION analyze_gazetteer_feature_density(
    dataset_geom geometry,
    analysis_buffer_meters DOUBLE PRECISION DEFAULT 1000.0,
    min_feature_significance DOUBLE PRECISION DEFAULT 0.1
)
RETURNS TABLE(
    feature_class CHAR(1),
    feature_code TEXT,
    feature_count BIGINT,
    total_population BIGINT,
    feature_density_per_sqkm DOUBLE PRECISION,
    dominant_feature_type TEXT,
    classification_confidence DOUBLE PRECISION
) AS $$
DECLARE
    dataset_area_sqkm DOUBLE PRECISION;
    buffered_geom geometry;
    geom_4326 geometry;
BEGIN
    -- Apply SRID normalisation - ensure geometry is in 4326
    geom_4326 := ST_Transform(dataset_geom, 4326);
    
    -- Create analysis buffer around dataset geometry
    buffered_geom := ST_Buffer(geography(geom_4326), analysis_buffer_meters)::geometry;
    
    -- Calculate dataset area in square kilometres
    dataset_area_sqkm := ST_Area(geography(geom_4326)) / 1000000.0;
    
    -- Prevent division by zero for very small areas
    IF dataset_area_sqkm < 0.001 THEN
        dataset_area_sqkm := 0.001;
    END IF;
    
    RETURN QUERY
    WITH feature_analysis AS (
        SELECT 
            g.feature_class,
            g.feature_code,
            COUNT(*) as count,
            COALESCE(SUM(g.population), 0) as pop_sum,
            COUNT(*)::DOUBLE PRECISION / dataset_area_sqkm as density,
            -- Classify feature significance
            CASE g.feature_class
                WHEN 'P' THEN 'Populated Places'
                WHEN 'A' THEN 'Administrative'
                WHEN 'H' THEN 'Hydrographic'
                WHEN 'L' THEN 'Area Features'
                WHEN 'R' THEN 'Roads/Railways'
                WHEN 'S' THEN 'Structures'
                WHEN 'T' THEN 'Hypsographic'
                WHEN 'U' THEN 'Undersea'
                WHEN 'V' THEN 'Vegetation'
                ELSE 'Other'
            END as feature_type,
            -- Calculate confidence based on feature density and significance
            CASE 
                WHEN g.feature_class = 'P' AND COUNT(*) > 10 THEN 0.9
                WHEN g.feature_class = 'A' AND COUNT(*) > 5 THEN 0.85
                WHEN g.feature_class = 'H' AND COUNT(*) > 15 THEN 0.8
                WHEN COUNT(*) > 20 THEN 0.75
                WHEN COUNT(*) > 5 THEN 0.6
                ELSE 0.4
            END as confidence
        FROM datasets_globalgazetteer g
        WHERE ST_Intersects(g.coordinates, buffered_geom)
        AND g.feature_class IS NOT NULL
        GROUP BY g.feature_class, g.feature_code
        HAVING COUNT(*)::DOUBLE PRECISION / dataset_area_sqkm >= min_feature_significance
    )
    SELECT 
        fa.feature_class,
        fa.feature_code,
        fa.count,
        fa.pop_sum,
        ROUND(fa.density, 3),
        fa.feature_type,
        ROUND(fa.confidence, 3)
    FROM feature_analysis fa
    ORDER BY fa.density DESC, fa.count DESC;
END
$$ LANGUAGE plpgsql;

-- Function to automatically classify dataset based on geographic context and features
CREATE OR REPLACE FUNCTION auto_classify_dataset_by_geography(
    dataset_id UUID,
    confidence_threshold DOUBLE PRECISION DEFAULT 0.6
)
RETURNS TABLE(
    classification_type TEXT,
    classification_value TEXT,
    confidence_score DOUBLE PRECISION,
    evidence_summary TEXT,
    suggested_tags TEXT[]
) AS $$
DECLARE
    dataset_geom geometry;
    dataset_centroid geometry;
    dataset_area_sqkm DOUBLE PRECISION;
    country_coverage_info TEXT;
BEGIN
    -- Get dataset geometry and basic info
    SELECT dc.geometry, ST_Centroid(dc.geometry), ST_Area(geography(dc.geometry)) / 1000000.0
    INTO dataset_geom, dataset_centroid, dataset_area_sqkm
    FROM dataset_coverage dc
    WHERE dc.dataset_id = $1;
    
    -- If no geometry found, return empty results
    IF dataset_geom IS NULL THEN
        RETURN;
    END IF;
    
    -- Get country coverage summary
    SELECT string_agg(c.name, ', ' ORDER BY dco.coverage_percent DESC)
    INTO country_coverage_info
    FROM dataset_country dco
    JOIN country c ON dco.country_id = c.code
    WHERE dco.dataset_id = $1
    LIMIT 5;
    
    -- Administrative/Political Classification
    RETURN QUERY
    WITH admin_analysis AS (
        SELECT 
            COUNT(*) as admin_count,
            COUNT(DISTINCT g.country_code) as country_count,
            COUNT(DISTINCT g.admin1_code) as admin1_count,
            COUNT(DISTINCT g.admin2_code) as admin2_count,
            CASE 
                WHEN COUNT(DISTINCT g.country_code) = 1 AND COUNT(*) > 10 THEN 0.9
                WHEN COUNT(DISTINCT g.country_code) <= 3 AND COUNT(*) > 5 THEN 0.75
                WHEN COUNT(*) > 0 THEN 0.6
                ELSE 0.0
            END as admin_confidence
        FROM datasets_globalgazetteer g
        WHERE g.feature_class = 'A'
        AND ST_Intersects(g.coordinates, dataset_geom)
    ),
    population_analysis AS (
        SELECT 
            COUNT(*) as settlement_count,
            COALESCE(SUM(g.population), 0) as total_population,
            COALESCE(AVG(g.population), 0) as avg_population,
            COUNT(*) FILTER (WHERE g.population >= 100000) as major_cities,
            COUNT(*) FILTER (WHERE g.population >= 10000) as towns,
            CASE 
                WHEN COUNT(*) FILTER (WHERE g.population >= 100000) >= 3 THEN 0.9
                WHEN COUNT(*) FILTER (WHERE g.population >= 10000) >= 10 THEN 0.8
                WHEN COUNT(*) >= 20 THEN 0.7
                WHEN COUNT(*) >= 5 THEN 0.6
                ELSE 0.4
            END as population_confidence
        FROM datasets_globalgazetteer g
        WHERE g.feature_class = 'P'
        AND ST_Intersects(g.coordinates, dataset_geom)
    ),
    hydrographic_analysis AS (
        SELECT 
            COUNT(*) as water_features,
            COUNT(*) FILTER (WHERE g.feature_code IN ('STM', 'RVR', 'CNFL', 'LK')) as major_water,
            COUNT(*) FILTER (WHERE g.feature_code LIKE 'STM%' OR g.feature_code LIKE 'RVR%') as waterways,
            COUNT(*) FILTER (WHERE g.feature_code LIKE 'LK%' OR g.feature_code LIKE 'RSV%') as water_bodies,
            CASE 
                WHEN COUNT(*) >= 50 THEN 0.85
                WHEN COUNT(*) >= 20 THEN 0.7
                WHEN COUNT(*) >= 5 THEN 0.6
                ELSE 0.4
            END as hydro_confidence
        FROM datasets_globalgazetteer g
        WHERE g.feature_class = 'H'
        AND ST_Intersects(g.coordinates, dataset_geom)
    ),
    terrain_analysis AS (
        SELECT 
            COUNT(*) as terrain_features,
            COUNT(*) FILTER (WHERE g.feature_code LIKE 'MT%' OR g.feature_code LIKE 'PK%') as mountains,
            COUNT(*) FILTER (WHERE g.feature_code LIKE 'VLY%' OR g.feature_code LIKE 'PLN%') as valleys_plains,
            COUNT(*) FILTER (WHERE g.feature_code LIKE 'HLL%' OR g.feature_code LIKE 'UPLD%') as hills,
            CASE 
                WHEN COUNT(*) >= 30 THEN 0.8
                WHEN COUNT(*) >= 10 THEN 0.65
                WHEN COUNT(*) >= 3 THEN 0.5
                ELSE 0.3
            END as terrain_confidence
        FROM datasets_globalgazetteer g
        WHERE g.feature_class = 'T'
        AND ST_Intersects(g.coordinates, dataset_geom)
    )
    SELECT 
        'administrative'::TEXT,
        CASE 
            WHEN aa.country_count = 1 THEN 'national_dataset'
            WHEN aa.country_count <= 3 THEN 'regional_dataset'
            WHEN aa.admin1_count <= 5 THEN 'sub_national_dataset'
            ELSE 'multi_jurisdictional_dataset'
        END,
        aa.admin_confidence,
        format('Administrative features: %s, Countries: %s, Admin regions: %s', 
               aa.admin_count, aa.country_count, aa.admin1_count),
        CASE 
            WHEN aa.country_count = 1 THEN ARRAY['national', 'government', 'administrative']
            WHEN aa.country_count <= 3 THEN ARRAY['regional', 'cross-border', 'administrative']
            ELSE ARRAY['international', 'multi-jurisdictional']
        END
    FROM admin_analysis aa
    WHERE aa.admin_confidence >= confidence_threshold
    
    UNION ALL
    
    SELECT 
        'demographic'::TEXT,
        CASE 
            WHEN pa.major_cities >= 3 THEN 'urban_analysis'
            WHEN pa.towns >= 10 THEN 'settlement_analysis'
            WHEN pa.settlement_count >= 20 THEN 'population_distribution'
            ELSE 'demographic_context'
        END,
        pa.population_confidence,
        format('Settlements: %s, Major cities: %s, Total population: %s', 
               pa.settlement_count, pa.major_cities, pa.total_population),
        CASE 
            WHEN pa.major_cities >= 3 THEN ARRAY['urban', 'metropolitan', 'cities', 'population']
            WHEN pa.towns >= 10 THEN ARRAY['settlements', 'towns', 'demographic', 'population']
            ELSE ARRAY['population', 'demographic', 'settlement']
        END
    FROM population_analysis pa
    WHERE pa.population_confidence >= confidence_threshold
    
    UNION ALL
    
    SELECT 
        'hydrographic'::TEXT,
        CASE 
            WHEN ha.waterways >= 20 THEN 'waterway_network'
            WHEN ha.water_bodies >= 10 THEN 'water_resources'
            WHEN ha.major_water >= 5 THEN 'hydrological_features'
            ELSE 'water_context'
        END,
        ha.hydro_confidence,
        format('Water features: %s, Major waterways: %s, Water bodies: %s', 
               ha.water_features, ha.waterways, ha.water_bodies),
        CASE 
            WHEN ha.waterways >= 20 THEN ARRAY['waterways', 'rivers', 'hydrology', 'drainage']
            WHEN ha.water_bodies >= 10 THEN ARRAY['lakes', 'reservoirs', 'water resources', 'hydrology']
            ELSE ARRAY['water', 'hydrology', 'aquatic']
        END
    FROM hydrographic_analysis ha
    WHERE ha.hydro_confidence >= confidence_threshold
    
    UNION ALL
    
    SELECT 
        'topographic'::TEXT,
        CASE 
            WHEN ta.mountains >= 10 THEN 'mountainous_terrain'
            WHEN ta.hills >= 15 THEN 'hilly_terrain'
            WHEN ta.valleys_plains >= 10 THEN 'varied_topography'
            ELSE 'terrain_analysis'
        END,
        ta.terrain_confidence,
        format('Terrain features: %s, Mountains: %s, Hills: %s, Valleys/Plains: %s', 
               ta.terrain_features, ta.mountains, ta.hills, ta.valleys_plains),
        CASE 
            WHEN ta.mountains >= 10 THEN ARRAY['mountains', 'peaks', 'elevation', 'topography']
            WHEN ta.hills >= 15 THEN ARRAY['hills', 'highlands', 'elevation', 'terrain']
            ELSE ARRAY['topography', 'terrain', 'landforms']
        END
    FROM terrain_analysis ta
    WHERE ta.terrain_confidence >= confidence_threshold
    
    UNION ALL
    
    SELECT 
        'geographic_scope'::TEXT,
        CASE 
            WHEN dataset_area_sqkm >= 1000000 THEN 'continental_scope'
            WHEN dataset_area_sqkm >= 100000 THEN 'national_scope'
            WHEN dataset_area_sqkm >= 10000 THEN 'regional_scope'
            WHEN dataset_area_sqkm >= 1000 THEN 'local_scope'
            ELSE 'site_specific'
        END,
        CASE 
            WHEN dataset_area_sqkm >= 100000 THEN 0.9
            WHEN dataset_area_sqkm >= 10000 THEN 0.8
            WHEN dataset_area_sqkm >= 1000 THEN 0.7
            ELSE 0.6
        END,
        format('Coverage area: %s sq km, Countries: %s', 
               ROUND(dataset_area_sqkm, 2), COALESCE(country_coverage_info, 'Unknown')),
        CASE 
            WHEN dataset_area_sqkm >= 1000000 THEN ARRAY['continental', 'large-scale', 'global']
            WHEN dataset_area_sqkm >= 100000 THEN ARRAY['national', 'country-wide', 'large-scale']
            WHEN dataset_area_sqkm >= 10000 THEN ARRAY['regional', 'multi-county', 'medium-scale']
            WHEN dataset_area_sqkm >= 1000 THEN ARRAY['local', 'county', 'municipal', 'small-scale']
            ELSE ARRAY['site-specific', 'local', 'detailed']
        END;
END
$$ LANGUAGE plpgsql;

-- Function to detect dataset themes based on spatial patterns and feature distribution
CREATE OR REPLACE FUNCTION detect_dataset_themes(
    dataset_id UUID,
    theme_confidence_threshold DOUBLE PRECISION DEFAULT 0.5
)
RETURNS TABLE(
    theme_category TEXT,
    theme_name TEXT,
    confidence_score DOUBLE PRECISION,
    feature_evidence TEXT,
    recommended_classifications TEXT[]
) AS $$
DECLARE
    dataset_geom geometry;
BEGIN
    -- Get dataset geometry
    SELECT dc.geometry INTO dataset_geom
    FROM dataset_coverage dc
    WHERE dc.dataset_id = $1;
    
    IF dataset_geom IS NULL THEN
        RETURN;
    END IF;
    
    RETURN QUERY
    WITH theme_indicators AS (
        -- Transport theme detection
        SELECT 
            'transport'::TEXT as category,
            CASE 
                WHEN COUNT(*) FILTER (WHERE g.feature_code LIKE 'RD%') >= 20 THEN 'road_networks'
                WHEN COUNT(*) FILTER (WHERE g.feature_code LIKE 'RR%') >= 10 THEN 'railway_systems'
                WHEN COUNT(*) FILTER (WHERE g.feature_code IN ('AIRP', 'AIRF')) >= 3 THEN 'aviation_infrastructure'
                WHEN COUNT(*) FILTER (WHERE g.feature_code LIKE 'PRT%') >= 5 THEN 'port_facilities'
                ELSE 'transport_infrastructure'
            END as theme_name,
            CASE 
                WHEN COUNT(*) >= 50 THEN 0.9
                WHEN COUNT(*) >= 20 THEN 0.8
                WHEN COUNT(*) >= 10 THEN 0.7
                ELSE 0.5
            END as confidence,
            format('Roads: %s, Railways: %s, Airports: %s, Ports: %s',
                   COUNT(*) FILTER (WHERE g.feature_code LIKE 'RD%'),
                   COUNT(*) FILTER (WHERE g.feature_code LIKE 'RR%'),
                   COUNT(*) FILTER (WHERE g.feature_code IN ('AIRP', 'AIRF')),
                   COUNT(*) FILTER (WHERE g.feature_code LIKE 'PRT%')) as evidence,
            ARRAY['transport', 'infrastructure', 'mobility', 'logistics']::TEXT[] as classifications
        FROM datasets_globalgazetteer g
        WHERE g.feature_class = 'R'
        AND ST_Intersects(g.coordinates, dataset_geom)
        HAVING COUNT(*) >= 5
        
        UNION ALL
        
        -- Environmental theme detection
        SELECT 
            'environmental'::TEXT,
            CASE 
                WHEN COUNT(*) FILTER (WHERE g.feature_code LIKE 'FRST%') >= 10 THEN 'forest_ecosystems'
                WHEN COUNT(*) FILTER (WHERE g.feature_code LIKE 'GRAS%') >= 15 THEN 'grassland_systems'
                WHEN COUNT(*) FILTER (WHERE g.feature_code LIKE 'SCRB%') >= 10 THEN 'shrubland_ecosystems'
                WHEN COUNT(*) FILTER (WHERE g.feature_code LIKE 'CULT%') >= 20 THEN 'agricultural_landscapes'
                ELSE 'land_cover_analysis'
            END,
            CASE 
                WHEN COUNT(*) >= 40 THEN 0.85
                WHEN COUNT(*) >= 20 THEN 0.75
                WHEN COUNT(*) >= 10 THEN 0.65
                ELSE 0.5
            END,
            format('Forests: %s, Grasslands: %s, Agriculture: %s, Other vegetation: %s',
                   COUNT(*) FILTER (WHERE g.feature_code LIKE 'FRST%'),
                   COUNT(*) FILTER (WHERE g.feature_code LIKE 'GRAS%'),
                   COUNT(*) FILTER (WHERE g.feature_code LIKE 'CULT%'),
                   COUNT(*) - COUNT(*) FILTER (WHERE g.feature_code LIKE ANY(ARRAY['FRST%', 'GRAS%', 'CULT%']))),
            ARRAY['environmental', 'ecology', 'land cover', 'natural resources']::TEXT[]
        FROM datasets_globalgazetteer g
        WHERE g.feature_class = 'V'
        AND ST_Intersects(g.coordinates, dataset_geom)
        HAVING COUNT(*) >= 8
        
        UNION ALL
        
        -- Urban planning theme detection
        SELECT 
            'urban_planning'::TEXT,
            CASE 
                WHEN COUNT(*) FILTER (WHERE g.population >= 1000000) >= 2 THEN 'metropolitan_planning'
                WHEN COUNT(*) FILTER (WHERE g.population >= 100000) >= 5 THEN 'urban_development'
                WHEN COUNT(*) FILTER (WHERE g.population >= 10000) >= 15 THEN 'regional_planning'
                ELSE 'settlement_planning'
            END,
            CASE 
                WHEN COUNT(*) FILTER (WHERE g.population >= 100000) >= 3 THEN 0.9
                WHEN COUNT(*) FILTER (WHERE g.population >= 10000) >= 10 THEN 0.8
                WHEN COUNT(*) >= 20 THEN 0.7
                ELSE 0.6
            END,
            format('Major cities: %s, Towns: %s, Total settlements: %s, Population: %s',
                   COUNT(*) FILTER (WHERE g.population >= 100000),
                   COUNT(*) FILTER (WHERE g.population >= 10000 AND g.population < 100000),
                   COUNT(*),
                   COALESCE(SUM(g.population), 0)),
            ARRAY['urban planning', 'development', 'settlements', 'demographics']::TEXT[]
        FROM datasets_globalgazetteer g
        WHERE g.feature_class = 'P'
        AND ST_Intersects(g.coordinates, dataset_geom)
        HAVING COUNT(*) >= 10
        
        UNION ALL
        
        -- Water resources theme detection
        SELECT 
            'water_resources'::TEXT,
            CASE 
                WHEN COUNT(*) FILTER (WHERE g.feature_code LIKE 'LK%') >= 15 THEN 'lake_systems'
                WHEN COUNT(*) FILTER (WHERE g.feature_code LIKE 'STM%' OR g.feature_code LIKE 'RVR%') >= 25 THEN 'river_networks'
                WHEN COUNT(*) FILTER (WHERE g.feature_code LIKE 'RSV%') >= 10 THEN 'reservoir_management'
                WHEN COUNT(*) FILTER (WHERE g.feature_code LIKE 'WLL%' OR g.feature_code LIKE 'SPNG%') >= 20 THEN 'groundwater_resources'
                ELSE 'water_management'
            END,
            CASE 
                WHEN COUNT(*) >= 60 THEN 0.9
                WHEN COUNT(*) >= 30 THEN 0.8
                WHEN COUNT(*) >= 15 THEN 0.7
                ELSE 0.6
            END,
            format('Lakes: %s, Rivers/Streams: %s, Reservoirs: %s, Wells/Springs: %s',
                   COUNT(*) FILTER (WHERE g.feature_code LIKE 'LK%'),
                   COUNT(*) FILTER (WHERE g.feature_code LIKE 'STM%' OR g.feature_code LIKE 'RVR%'),
                   COUNT(*) FILTER (WHERE g.feature_code LIKE 'RSV%'),
                   COUNT(*) FILTER (WHERE g.feature_code LIKE 'WLL%' OR g.feature_code LIKE 'SPNG%')),
            ARRAY['water resources', 'hydrology', 'water management', 'aquatic']::TEXT[]
        FROM datasets_globalgazetteer g
        WHERE g.feature_class = 'H'
        AND ST_Intersects(g.coordinates, dataset_geom)
        HAVING COUNT(*) >= 10
    )
    SELECT 
        ti.category,
        ti.theme_name,
        ROUND(ti.confidence, 3),
        ti.evidence,
        ti.classifications
    FROM theme_indicators ti
    WHERE ti.confidence >= theme_confidence_threshold
    ORDER BY ti.confidence DESC;
END
$$ LANGUAGE plpgsql;

-- Function to suggest ISO 19115 topic categories based on geographic analysis
CREATE OR REPLACE FUNCTION suggest_iso19115_categories(
    dataset_id UUID,
    min_confidence DOUBLE PRECISION DEFAULT 0.6
)
RETURNS TABLE(
    iso_category TEXT,
    category_code TEXT,
    confidence_score DOUBLE PRECISION,
    justification TEXT
) AS $$
DECLARE
    dataset_geom geometry;
    dataset_area_sqkm DOUBLE PRECISION;
BEGIN
    -- Get dataset geometry and area
    SELECT dc.geometry, ST_Area(geography(dc.geometry)) / 1000000.0
    INTO dataset_geom, dataset_area_sqkm
    FROM dataset_coverage dc
    WHERE dc.dataset_id = $1;
    
    IF dataset_geom IS NULL THEN
        RETURN;
    END IF;
    
    RETURN QUERY
    WITH category_analysis AS (
        -- Location category
        SELECT 
            'location'::TEXT as category,
            '013'::TEXT as code,
            CASE 
                WHEN COUNT(*) FILTER (WHERE g.feature_class = 'P') >= 10 THEN 0.9
                WHEN COUNT(*) FILTER (WHERE g.feature_class = 'A') >= 5 THEN 0.85
                WHEN COUNT(*) >= 20 THEN 0.8
                ELSE 0.6
            END as confidence,
            format('Geographic places and administrative boundaries identified: %s features',
                   COUNT(*)) as justification
        FROM datasets_globalgazetteer g
        WHERE ST_Intersects(g.coordinates, dataset_geom)
        AND g.feature_class IN ('P', 'A')
        
        UNION ALL
        
        -- Environment category
        SELECT 
            'environment'::TEXT,
            '007'::TEXT,
            CASE 
                WHEN COUNT(*) FILTER (WHERE g.feature_class = 'V') >= 15 THEN 0.85
                WHEN COUNT(*) FILTER (WHERE g.feature_class = 'H') >= 20 THEN 0.8
                WHEN COUNT(*) FILTER (WHERE g.feature_class = 'T') >= 10 THEN 0.75
                ELSE 0.5
            END,
            format('Environmental features detected: %s vegetation, %s hydrographic, %s terrain',
                   COUNT(*) FILTER (WHERE g.feature_class = 'V'),
                   COUNT(*) FILTER (WHERE g.feature_class = 'H'),
                   COUNT(*) FILTER (WHERE g.feature_class = 'T'))
        FROM datasets_globalgazetteer g
        WHERE ST_Intersects(g.coordinates, dataset_geom)
        AND g.feature_class IN ('V', 'H', 'T')
        
        UNION ALL
        
        -- Planning Cadastre category
        SELECT 
            'planningCadastre'::TEXT,
            '016'::TEXT,
            CASE 
                WHEN dataset_area_sqkm <= 1000 AND COUNT(*) FILTER (WHERE g.feature_class = 'A') >= 3 THEN 0.8
                WHEN COUNT(*) FILTER (WHERE g.feature_class = 'S') >= 10 THEN 0.75
                ELSE 0.5
            END,
            format('Administrative boundaries and structures for planning: %s admin, %s structures',
                   COUNT(*) FILTER (WHERE g.feature_class = 'A'),
                   COUNT(*) FILTER (WHERE g.feature_class = 'S'))
        FROM datasets_globalgazetteer g
        WHERE ST_Intersects(g.coordinates, dataset_geom)
        AND g.feature_class IN ('A', 'S')
        
        UNION ALL
        
        -- Transportation category
        SELECT 
            'transportation'::TEXT,
            '018'::TEXT,
            CASE 
                WHEN COUNT(*) FILTER (WHERE g.feature_class = 'R') >= 20 THEN 0.85
                WHEN COUNT(*) FILTER (WHERE g.feature_class = 'R') >= 10 THEN 0.7
                ELSE 0.5
            END,
            format('Transportation infrastructure identified: %s features',
                   COUNT(*) FILTER (WHERE g.feature_class = 'R'))
        FROM datasets_globalgazetteer g
        WHERE ST_Intersects(g.coordinates, dataset_geom)
        AND g.feature_class = 'R'
        
        UNION ALL
        
        -- Society category
        SELECT 
            'society'::TEXT,
            '019'::TEXT,
            CASE 
                WHEN COUNT(*) FILTER (WHERE g.feature_class = 'P' AND g.population >= 10000) >= 10 THEN 0.8
                WHEN COUNT(*) FILTER (WHERE g.feature_class = 'P') >= 20 THEN 0.75
                ELSE 0.6
            END,
            format('Population centres and social infrastructure: %s settlements, total population %s',
                   COUNT(*) FILTER (WHERE g.feature_class = 'P'),
                   COALESCE(SUM(g.population) FILTER (WHERE g.feature_class = 'P'), 0))
        FROM datasets_globalgazetteer g
        WHERE ST_Intersects(g.coordinates, dataset_geom)
        AND g.feature_class = 'P'
        
        UNION ALL
        
        -- Structure category
        SELECT 
            'structure'::TEXT,
            '017'::TEXT,
            CASE 
                WHEN COUNT(*) FILTER (WHERE g.feature_class = 'S') >= 15 THEN 0.75
                WHEN COUNT(*) FILTER (WHERE g.feature_class = 'S') >= 5 THEN 0.65
                ELSE 0.4
            END,
            format('Built structures and infrastructure: %s features',
                   COUNT(*) FILTER (WHERE g.feature_class = 'S'))
        FROM datasets_globalgazetteer g
        WHERE ST_Intersects(g.coordinates, dataset_geom)
        AND g.feature_class = 'S'
        
        UNION ALL
        
        -- Boundaries category
        SELECT 
            'boundaries'::TEXT,
            '003'::TEXT,
            CASE 
                WHEN COUNT(DISTINCT g.country_code) >= 3 THEN 0.9
                WHEN COUNT(DISTINCT g.country_code) = 2 THEN 0.8
                WHEN COUNT(DISTINCT g.admin1_code) >= 5 THEN 0.75
                ELSE 0.6
            END,
            format('Administrative boundaries: %s countries, %s admin1 regions',
                   COUNT(DISTINCT g.country_code),
                   COUNT(DISTINCT g.admin1_code))
        FROM datasets_globalgazetteer g
        WHERE ST_Intersects(g.coordinates, dataset_geom)
        AND g.feature_class = 'A'
    )
    SELECT 
        ca.category,
        ca.code,
        ROUND(ca.confidence, 3),
        ca.justification
    FROM category_analysis ca
    WHERE ca.confidence >= min_confidence
    ORDER BY ca.confidence DESC;
END
$$ LANGUAGE plpgsql;

-- Function to create comprehensive auto-classification report
CREATE OR REPLACE FUNCTION generate_auto_classification_report(
    dataset_id UUID
)
RETURNS TEXT AS $$
DECLARE
    report_text TEXT := '';
    feature_summary TEXT;
    theme_summary TEXT;
    iso_summary TEXT;
    geo_summary TEXT;
BEGIN
    -- Feature Analysis Summary
    SELECT string_agg(
        format('- %s features (%s): %s items, density %s per km²', 
               dominant_feature_type, feature_class, feature_count, feature_density_per_sqkm), 
        E'\n'
    ) INTO feature_summary
    FROM analyze_gazetteer_feature_density(
        dataset_geom => (SELECT geometry FROM dataset_coverage WHERE dataset_id = $1),
        analysis_buffer_meters => 1000.0,
        min_feature_significance => 0.1
    ) 
    WHERE classification_confidence >= 0.6;
    
    -- Theme Detection Summary  
    SELECT string_agg(
        format('- %s: %s (confidence: %s)', 
               theme_category, theme_name, confidence_score), 
        E'\n'
    ) INTO theme_summary
    FROM detect_dataset_themes($1);
    
    -- ISO Classification Summary
    SELECT string_agg(
        format('- %s (%s): confidence %s', 
               iso_category, category_code, confidence_score), 
        E'\n'
    ) INTO iso_summary
    FROM suggest_iso19115_categories($1);
    
    -- Geographic Classification Summary
    SELECT string_agg(
        format('- %s: %s (confidence: %s)', 
               classification_type, classification_value, confidence_score), 
        E'\n'
    ) INTO geo_summary
    FROM auto_classify_dataset_by_geography($1);
    
    -- Build comprehensive report
    report_text := format(
        E'# Auto-Classification Report for Dataset ID: %s\n\n' ||
        E'## Geographic Feature Analysis\n%s\n\n' ||
        E'## Detected Themes\n%s\n\n' ||
        E'## Suggested ISO 19115 Categories\n%s\n\n' ||
        E'## Geographic Classifications\n%s\n\n' ||
        E'Generated: %s',
        $1,
        COALESCE(feature_summary, 'No significant features detected'),
        COALESCE(theme_summary, 'No themes detected above threshold'),
        COALESCE(iso_summary, 'No ISO categories recommended'),
        COALESCE(geo_summary, 'No geographic classifications determined'),
        CURRENT_TIMESTAMP
    );
    
    RETURN report_text;
END
$$ LANGUAGE plpgsql;

-- Function for batch auto-classification processing
CREATE OR REPLACE FUNCTION batch_auto_classify_datasets(
    batch_size INTEGER DEFAULT 50,
    confidence_threshold DOUBLE PRECISION DEFAULT 0.7,
    apply_classifications BOOLEAN DEFAULT FALSE
)
RETURNS TABLE(
    datasets_processed INTEGER,
    classifications_generated INTEGER,
    classifications_applied INTEGER,
    average_confidence DOUBLE PRECISION,
    processing_duration INTERVAL
) AS $$
DECLARE
    start_time TIMESTAMP;
    end_time TIMESTAMP;
    processed_count INTEGER := 0;
    generated_count INTEGER := 0;
    applied_count INTEGER := 0;
    total_confidence DOUBLE PRECISION := 0;
    dataset_rec RECORD;
    class_rec RECORD;
    new_class_id INTEGER;
BEGIN
    start_time := clock_timestamp();
    
    -- Process datasets with geometry
    FOR dataset_rec IN 
        SELECT d.id::UUID, d.title
        FROM dataset d
        JOIN dataset_coverage dc ON d.id = dc.dataset_id
        WHERE dc.geometry IS NOT NULL
        ORDER BY d.id
        LIMIT batch_size
    LOOP
        processed_count := processed_count + 1;
        
        -- Generate auto-classifications for this dataset
        FOR class_rec IN 
            SELECT * FROM auto_classify_dataset_by_geography(dataset_rec.id, confidence_threshold)
            WHERE confidence_score >= confidence_threshold
        LOOP
            generated_count := generated_count + 1;
            total_confidence := total_confidence + class_rec.confidence_score;
            
            -- Apply classifications if requested
            IF apply_classifications THEN
                -- Create or find classification record
                SELECT id INTO new_class_id
                FROM classification
                WHERE scheme = 'auto_geographic'
                AND code = class_rec.classification_value;
                
                IF new_class_id IS NULL THEN
                    INSERT INTO classification (scheme, code, label, description)
                    VALUES (
                        'auto_geographic',
                        class_rec.classification_value,
                        initcap(replace(class_rec.classification_value, '_', ' ')),
                        format('Auto-generated %s classification: %s', 
                               class_rec.classification_type, class_rec.evidence_summary)
                    ) RETURNING id INTO new_class_id;
                END IF;
                
                -- Apply to dataset if not already exists
                INSERT INTO dataset_classification (dataset_id, classification_id, confidence)
                VALUES (dataset_rec.id, new_class_id, class_rec.confidence_score)
                ON CONFLICT (dataset_id, classification_id) DO UPDATE SET
                    confidence = GREATEST(EXCLUDED.confidence, dataset_classification.confidence);
                
                applied_count := applied_count + 1;
            END IF;
        END LOOP;
    END LOOP;
    
    end_time := clock_timestamp();
    
    RETURN QUERY
    SELECT 
        processed_count,
        generated_count,
        applied_count,
        CASE WHEN generated_count > 0 THEN total_confidence / generated_count ELSE 0.0 END,
        end_time - start_time;
END
$$ LANGUAGE plpgsql;

-- Note: Spatial indexes on coordinates are managed by setup_gazetteer_integration.py
-- to prevent duplicate index creation. Index will be named idx_datasets_globalgazetteer_spatial

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_globalgazetteer_feature_analysis
ON datasets_globalgazetteer (feature_class, feature_code, population DESC NULLS LAST)
WHERE feature_class IS NOT NULL AND feature_code IS NOT NULL;

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_globalgazetteer_admin_analysis
ON datasets_globalgazetteer (country_code, admin1_code, admin2_code)
WHERE feature_class = 'A';

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_coverage_geom_not_null
ON dataset_coverage USING GIST (geometry)
WHERE geometry IS NOT NULL;

-- Regression test to ensure renamed function compiles and returns rows
SELECT 'Regression test passed: analyze_gazetteer_feature_density function compiles correctly' as test_result
WHERE EXISTS (
    SELECT 1 FROM analyze_gazetteer_feature_density(
        ST_MakeEnvelope(-1, 50, 1, 52, 4326),
        1000.0,
        0.1
    )
    LIMIT 1
);