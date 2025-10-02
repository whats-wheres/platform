-- Comprehensive geographic validation functions using GlobalGazetteer as authoritative reference
-- These functions provide quality assurance for dataset geographic metadata

-- Spatial consistency validation: Check if dataset geometries align with known geographic boundaries
CREATE OR REPLACE FUNCTION validate_spatial_consistency(
    dataset_geom geometry,
    tolerance_meters DOUBLE PRECISION DEFAULT 1000.0
) 
RETURNS TABLE(
    validation_type VARCHAR(30),
    status VARCHAR(20),
    confidence_score DOUBLE PRECISION,
    issue_count INTEGER,
    recommendation TEXT
) AS $$
DECLARE
    geom_area_sqkm DOUBLE PRECISION;
    geom_bbox box2d;
BEGIN
    -- Calculate basic geometry metrics
    geom_area_sqkm := ST_Area(ST_Transform(dataset_geom, 3857)) / 1000000.0;
    geom_bbox := ST_Envelope(dataset_geom);
    
    -- Check geometry validity
    RETURN QUERY
    SELECT 
        'geometry_validity'::VARCHAR(30) as validation_type,
        CASE WHEN ST_IsValid(dataset_geom) THEN 'VALID' ELSE 'INVALID' END::VARCHAR(20) as status,
        CASE WHEN ST_IsValid(dataset_geom) THEN 1.0 ELSE 0.0 END as confidence_score,
        CASE WHEN ST_IsValid(dataset_geom) THEN 0 ELSE 1 END as issue_count,
        CASE 
            WHEN ST_IsValid(dataset_geom) THEN 'Geometry is topologically valid'
            ELSE 'Geometry has topology errors - ' || ST_IsValidReason(dataset_geom)
        END as recommendation;
    
    -- Check coordinate system consistency
    RETURN QUERY
    SELECT 
        'coordinate_system'::VARCHAR(30) as validation_type,
        CASE 
            WHEN ST_SRID(dataset_geom) = 4326 THEN 'VALID'
            WHEN ST_SRID(dataset_geom) = 0 THEN 'UNKNOWN'
            ELSE 'NON_STANDARD'
        END::VARCHAR(20) as status,
        CASE 
            WHEN ST_SRID(dataset_geom) = 4326 THEN 1.0
            WHEN ST_SRID(dataset_geom) = 0 THEN 0.5
            ELSE 0.3
        END as confidence_score,
        CASE 
            WHEN ST_SRID(dataset_geom) = 4326 THEN 0
            ELSE 1
        END as issue_count,
        CASE 
            WHEN ST_SRID(dataset_geom) = 4326 THEN 'Coordinate system is WGS84 as expected'
            WHEN ST_SRID(dataset_geom) = 0 THEN 'Unknown coordinate system - verify projection'
            ELSE 'Non-standard coordinate system: ' || ST_SRID(dataset_geom)::TEXT
        END as recommendation;
    
    -- Check reasonable extent
    RETURN QUERY
    SELECT 
        'geographic_extent'::VARCHAR(30) as validation_type,
        CASE 
            WHEN geom_area_sqkm > 0 AND geom_area_sqkm < 200000000 THEN 'REASONABLE'  -- Less than Earth's surface area
            WHEN geom_area_sqkm = 0 THEN 'ZERO_AREA'
            ELSE 'UNREASONABLE'
        END::VARCHAR(20) as status,
        CASE 
            WHEN geom_area_sqkm > 0 AND geom_area_sqkm < 200000000 THEN 0.9
            WHEN geom_area_sqkm = 0 THEN 0.1
            ELSE 0.0
        END as confidence_score,
        CASE 
            WHEN geom_area_sqkm > 0 AND geom_area_sqkm < 200000000 THEN 0
            ELSE 1
        END as issue_count,
        CASE 
            WHEN geom_area_sqkm > 0 AND geom_area_sqkm < 200000000 THEN 
                format('Geographic extent is reasonable: %s km²', ROUND(geom_area_sqkm::NUMERIC, 2))
            WHEN geom_area_sqkm = 0 THEN 'Zero area geometry - check if this is intentional'
            ELSE format('Unreasonable area: %s km² - check geometry validity', ROUND(geom_area_sqkm::NUMERIC, 2))
        END as recommendation;
    
    -- Check coordinate bounds
    RETURN QUERY
    SELECT 
        'coordinate_bounds'::VARCHAR(30) as validation_type,
        CASE 
            WHEN ST_XMin(geom_bbox) >= -180 AND ST_XMax(geom_bbox) <= 180 AND
                 ST_YMin(geom_bbox) >= -90 AND ST_YMax(geom_bbox) <= 90 THEN 'VALID'
            ELSE 'INVALID'
        END::VARCHAR(20) as status,
        CASE 
            WHEN ST_XMin(geom_bbox) >= -180 AND ST_XMax(geom_bbox) <= 180 AND
                 ST_YMin(geom_bbox) >= -90 AND ST_YMax(geom_bbox) <= 90 THEN 1.0
            ELSE 0.0
        END as confidence_score,
        CASE 
            WHEN ST_XMin(geom_bbox) >= -180 AND ST_XMax(geom_bbox) <= 180 AND
                 ST_YMin(geom_bbox) >= -90 AND ST_YMax(geom_bbox) <= 90 THEN 0
            ELSE 1
        END as issue_count,
        CASE 
            WHEN ST_XMin(geom_bbox) >= -180 AND ST_XMax(geom_bbox) <= 180 AND
                 ST_YMin(geom_bbox) >= -90 AND ST_YMax(geom_bbox) <= 90 THEN 
                'Coordinate bounds are within valid WGS84 range'
            ELSE 
                format('Invalid coordinates: X(%s,%s) Y(%s,%s)', 
                       ST_XMin(geom_bbox), ST_XMax(geom_bbox), 
                       ST_YMin(geom_bbox), ST_YMax(geom_bbox))
        END as recommendation;
END
$$ LANGUAGE plpgsql;

-- Country assignment validation: Compare spatial detection results with GlobalGazetteer place data
CREATE OR REPLACE FUNCTION validate_country_assignments_comprehensive(
    dataset_uuid UUID,
    expected_countries TEXT[] DEFAULT NULL,
    confidence_threshold DOUBLE PRECISION DEFAULT 0.3
) 
RETURNS TABLE(
    country_code VARCHAR(2),
    assignment_status VARCHAR(25),
    spatial_evidence DOUBLE PRECISION,
    gazetteer_evidence INTEGER,
    combined_confidence DOUBLE PRECISION,
    discrepancy_level VARCHAR(15),
    validation_notes TEXT
) AS $$
DECLARE
    dataset_geom geometry;
BEGIN
    -- Get dataset geometry
    SELECT geometry INTO dataset_geom
    FROM dataset_coverage
    WHERE dataset_id = dataset_uuid;
    
    IF dataset_geom IS NULL THEN
        RETURN QUERY 
        SELECT NULL::VARCHAR(2), 'NO_GEOMETRY'::VARCHAR(25), 0.0, 0, 0.0, 
               'CRITICAL'::VARCHAR(15), 'Dataset has no spatial coverage geometry'::TEXT;
        RETURN;
    END IF;
    
    RETURN QUERY
    WITH current_assignments AS (
        SELECT c.alpha2 as country_code, dc.coverage_percent
        FROM dataset_country dc
        JOIN country c ON dc.country_id = c.code
        WHERE dc.dataset_id = dataset_uuid
    ),
    enhanced_detection AS (
        SELECT * FROM detect_countries_with_gazetteer_confidence(dataset_geom, 0.01, 0.1)
    ),
    expected_list AS (
        SELECT unnest(COALESCE(expected_countries, ARRAY[]::TEXT[])) as expected_country
    )
    -- Validate current assignments
    SELECT 
        ca.country_code,
        CASE 
            WHEN ed.country_code IS NOT NULL AND ed.confidence_score >= 0.7 THEN 'CONFIRMED_HIGH'
            WHEN ed.country_code IS NOT NULL AND ed.confidence_score >= 0.4 THEN 'CONFIRMED_MEDIUM'
            WHEN ed.country_code IS NOT NULL AND ed.confidence_score >= 0.2 THEN 'CONFIRMED_LOW'
            WHEN ed.country_code IS NOT NULL THEN 'WEAK_CONFIRMATION'
            ELSE 'UNCONFIRMED'
        END::VARCHAR(25) as assignment_status,
        COALESCE(ed.coverage_percent, 0.0) as spatial_evidence,
        COALESCE(ed.place_count, 0) as gazetteer_evidence,
        COALESCE(ed.confidence_score, 0.0) as combined_confidence,
        CASE 
            WHEN ABS(ca.coverage_percent - COALESCE(ed.coverage_percent, 0)) > 20 THEN 'HIGH'
            WHEN ABS(ca.coverage_percent - COALESCE(ed.coverage_percent, 0)) > 10 THEN 'MEDIUM'
            WHEN ABS(ca.coverage_percent - COALESCE(ed.coverage_percent, 0)) > 5 THEN 'LOW'
            ELSE 'MINIMAL'
        END::VARCHAR(15) as discrepancy_level,
        CASE 
            WHEN ed.country_code IS NULL THEN 'No spatial or gazetteer evidence found - consider removal'
            WHEN ed.confidence_score >= 0.7 THEN 'High confidence assignment validated'
            WHEN ed.confidence_score >= 0.4 THEN 'Medium confidence - acceptable assignment'
            WHEN ed.confidence_score >= 0.2 THEN 'Low confidence - manual review recommended'
            ELSE 'Very low confidence - likely false positive'
        END as validation_notes
    FROM current_assignments ca
    LEFT JOIN enhanced_detection ed ON ca.country_code = ed.country_code
    
    UNION ALL
    
    -- Identify potentially missing countries
    SELECT 
        ed.country_code,
        'POTENTIALLY_MISSING'::VARCHAR(25) as assignment_status,
        ed.coverage_percent as spatial_evidence,
        ed.place_count as gazetteer_evidence,
        ed.confidence_score as combined_confidence,
        'N/A'::VARCHAR(15) as discrepancy_level,
        format('High confidence detection not in current assignments: %s confidence', 
               ROUND(ed.confidence_score::NUMERIC, 2)) as validation_notes
    FROM enhanced_detection ed
    WHERE ed.confidence_score >= confidence_threshold
    AND ed.country_code NOT IN (SELECT country_code FROM current_assignments)
    
    UNION ALL
    
    -- Check expected countries if provided
    SELECT 
        el.expected_country::VARCHAR(2) as country_code,
        CASE 
            WHEN ca.country_code IS NOT NULL THEN 'EXPECTED_PRESENT'
            ELSE 'EXPECTED_MISSING'
        END::VARCHAR(25) as assignment_status,
        COALESCE(ed.coverage_percent, 0.0) as spatial_evidence,
        COALESCE(ed.place_count, 0) as gazetteer_evidence,
        COALESCE(ed.confidence_score, 0.0) as combined_confidence,
        'N/A'::VARCHAR(15) as discrepancy_level,
        CASE 
            WHEN ca.country_code IS NOT NULL THEN 'Expected country is present in assignments'
            ELSE 'Expected country missing - investigate geometry or reference data'
        END as validation_notes
    FROM expected_list el
    LEFT JOIN current_assignments ca ON el.expected_country = ca.country_code
    LEFT JOIN enhanced_detection ed ON el.expected_country = ed.country_code
    WHERE expected_countries IS NOT NULL
    
    ORDER BY combined_confidence DESC, spatial_evidence DESC;
END
$$ LANGUAGE plpgsql;

-- Coordinate system validation: Verify dataset coordinate systems using GlobalGazetteer reference points
CREATE OR REPLACE FUNCTION validate_coordinate_systems(
    dataset_geom geometry,
    sample_size INTEGER DEFAULT 10
) 
RETURNS TABLE(
    validation_aspect VARCHAR(30),
    detected_srid INTEGER,
    confidence_level VARCHAR(15),
    sample_points_checked INTEGER,
    coordinate_anomalies INTEGER,
    recommendation TEXT
) AS $$
DECLARE
    dataset_srid INTEGER;
    centroid_point geometry;
    sample_points geometry[];
    anomaly_count INTEGER := 0;
BEGIN
    dataset_srid := ST_SRID(dataset_geom);
    centroid_point := ST_Centroid(dataset_geom);
    
    -- Basic SRID validation
    RETURN QUERY
    SELECT 
        'srid_declaration'::VARCHAR(30) as validation_aspect,
        dataset_srid as detected_srid,
        CASE 
            WHEN dataset_srid = 4326 THEN 'HIGH'
            WHEN dataset_srid > 0 THEN 'MEDIUM'
            ELSE 'LOW'
        END::VARCHAR(15) as confidence_level,
        0 as sample_points_checked,
        0 as coordinate_anomalies,
        CASE 
            WHEN dataset_srid = 4326 THEN 'SRID correctly set to WGS84 (4326)'
            WHEN dataset_srid > 0 THEN format('Non-standard SRID: %s - verify if appropriate', dataset_srid)
            ELSE 'No SRID specified - coordinate system unknown'
        END as recommendation;
    
    -- Sample point validation against GlobalGazetteer
    WITH nearby_places AS (
        SELECT 
            g.coordinates,
            ST_Distance(geography(centroid_point), geography(g.coordinates)) / 1000.0 as distance_km
        FROM datasets_globalgazetteer g
        WHERE g.coordinates IS NOT NULL
        AND ST_DWithin(geography(centroid_point), geography(g.coordinates), 100000)  -- 100km radius
        ORDER BY ST_Distance(geography(centroid_point), geography(g.coordinates))
        LIMIT sample_size
    ),
    coordinate_analysis AS (
        SELECT 
            COUNT(*) as total_sample_points,
            COUNT(CASE WHEN distance_km > 50 THEN 1 END) as distant_points,
            AVG(distance_km) as avg_distance_km,
            MAX(distance_km) as max_distance_km
        FROM nearby_places
    )
    SELECT 
        'reference_alignment'::VARCHAR(30) as validation_aspect,
        dataset_srid as detected_srid,
        CASE 
            WHEN ca.avg_distance_km < 10 THEN 'HIGH'
            WHEN ca.avg_distance_km < 25 THEN 'MEDIUM'
            ELSE 'LOW'
        END::VARCHAR(15) as confidence_level,
        ca.total_sample_points::INTEGER as sample_points_checked,
        ca.distant_points::INTEGER as coordinate_anomalies,
        CASE 
            WHEN ca.avg_distance_km < 10 THEN 
                format('Good alignment with reference points (avg: %s km)', ROUND(ca.avg_distance_km::NUMERIC, 1))
            WHEN ca.avg_distance_km < 25 THEN 
                format('Reasonable alignment (avg: %s km) - minor coordinate issues possible', ROUND(ca.avg_distance_km::NUMERIC, 1))
            ELSE 
                format('Poor alignment (avg: %s km) - coordinate system may be incorrect', ROUND(ca.avg_distance_km::NUMERIC, 1))
        END as recommendation
    FROM coordinate_analysis ca;
END
$$ LANGUAGE plpgsql;

-- Temporal-spatial validation: Check if temporal ranges make sense for geographic coverage
CREATE OR REPLACE FUNCTION validate_temporal_spatial_consistency(
    dataset_geom geometry,
    dataset_start_date DATE DEFAULT NULL,
    dataset_end_date DATE DEFAULT NULL
) 
RETURNS TABLE(
    validation_type VARCHAR(25),
    status VARCHAR(20),
    temporal_span_years DOUBLE PRECISION,
    spatial_coverage_sqkm DOUBLE PRECISION,
    consistency_score DOUBLE PRECISION,
    findings TEXT
) AS $$
DECLARE
    geom_area_sqkm DOUBLE PRECISION;
    temporal_span DOUBLE PRECISION;
    consistency_assessment DOUBLE PRECISION;
BEGIN
    geom_area_sqkm := ST_Area(ST_Transform(dataset_geom, 3857)) / 1000000.0;
    
    -- Calculate temporal span if dates provided
    IF dataset_start_date IS NOT NULL AND dataset_end_date IS NOT NULL THEN
        temporal_span := EXTRACT(EPOCH FROM (dataset_end_date - dataset_start_date)) / (365.25 * 24 * 3600);
    ELSE
        temporal_span := NULL;
    END IF;
    
    -- Temporal range validation
    RETURN QUERY
    SELECT 
        'temporal_range'::VARCHAR(25) as validation_type,
        CASE 
            WHEN dataset_start_date IS NULL OR dataset_end_date IS NULL THEN 'INCOMPLETE'
            WHEN dataset_end_date > CURRENT_DATE THEN 'FUTURE_END'
            WHEN dataset_start_date > dataset_end_date THEN 'INVERTED'
            WHEN temporal_span > 100 THEN 'VERY_LONG'
            WHEN temporal_span < 0 THEN 'NEGATIVE'
            ELSE 'REASONABLE'
        END::VARCHAR(20) as status,
        temporal_span as temporal_span_years,
        geom_area_sqkm as spatial_coverage_sqkm,
        CASE 
            WHEN dataset_start_date IS NULL OR dataset_end_date IS NULL THEN 0.5
            WHEN dataset_start_date > dataset_end_date THEN 0.0
            WHEN temporal_span > 100 THEN 0.3
            WHEN temporal_span < 0 THEN 0.0
            ELSE 1.0
        END as consistency_score,
        CASE 
            WHEN dataset_start_date IS NULL OR dataset_end_date IS NULL THEN 'Temporal information incomplete'
            WHEN dataset_start_date > dataset_end_date THEN 'Start date is after end date'
            WHEN dataset_end_date > CURRENT_DATE THEN 'End date is in the future'
            WHEN temporal_span > 100 THEN format('Very long temporal span: %s years', ROUND(temporal_span::NUMERIC, 1))
            WHEN temporal_span < 0 THEN 'Negative temporal span'
            ELSE format('Reasonable temporal span: %s years', ROUND(temporal_span::NUMERIC, 1))
        END as findings;
    
    -- Temporal-spatial coherence (if temporal data available)
    IF temporal_span IS NOT NULL AND temporal_span > 0 THEN
        -- Calculate expected data collection effort based on area and time
        consistency_assessment := LEAST(1.0, 
            CASE 
                WHEN geom_area_sqkm < 1000 AND temporal_span < 1 THEN 0.9  -- Small area, short time - high consistency
                WHEN geom_area_sqkm > 1000000 AND temporal_span < 1 THEN 0.3  -- Large area, short time - low consistency
                WHEN geom_area_sqkm < 1000 AND temporal_span > 10 THEN 0.6  -- Small area, long time - medium consistency
                ELSE 0.7  -- Default reasonable consistency
            END
        );
        
        RETURN QUERY
        SELECT 
            'temporal_spatial_coherence'::VARCHAR(25) as validation_type,
            CASE 
                WHEN consistency_assessment >= 0.8 THEN 'COHERENT'
                WHEN consistency_assessment >= 0.5 THEN 'REASONABLE'
                ELSE 'QUESTIONABLE'
            END::VARCHAR(20) as status,
            temporal_span as temporal_span_years,
            geom_area_sqkm as spatial_coverage_sqkm,
            consistency_assessment as consistency_score,
            CASE 
                WHEN consistency_assessment >= 0.8 THEN 'Temporal and spatial extents are well-balanced'
                WHEN consistency_assessment >= 0.5 THEN 'Temporal and spatial extents are reasonable'
                ELSE format('Potential inconsistency: %s km² over %s years may be unrealistic', 
                           ROUND(geom_area_sqkm::NUMERIC, 0), ROUND(temporal_span::NUMERIC, 1))
            END as findings;
    END IF;
END
$$ LANGUAGE plpgsql;

-- Quality assessment: Use GlobalGazetteer to evaluate dataset geographic metadata quality
CREATE OR REPLACE FUNCTION assess_geographic_data_quality(
    dataset_geom geometry,
    dataset_title TEXT DEFAULT NULL
) 
RETURNS TABLE(
    quality_dimension VARCHAR(25),
    score DOUBLE PRECISION,
    max_score DOUBLE PRECISION,
    quality_grade VARCHAR(10),
    improvement_suggestions TEXT
) AS $$
DECLARE
    place_density_result RECORD;
    feature_analysis_result RECORD;
    total_quality_score DOUBLE PRECISION := 0.0;
BEGIN
    -- Get place density analysis
    SELECT * INTO place_density_result
    FROM calculate_place_density(dataset_geom)
    LIMIT 1;
    
    -- Get feature analysis
    SELECT COUNT(*) as total_features, 
           COUNT(DISTINCT feature_class) as feature_diversity,
           SUM(avg_population) as total_population
    INTO feature_analysis_result
    FROM analyze_geographic_features(dataset_geom);
    
    -- Spatial coverage quality (based on place density)
    RETURN QUERY
    SELECT 
        'spatial_coverage'::VARCHAR(25) as quality_dimension,
        CASE 
            WHEN place_density_result.quality_assessment = 'EXCELLENT' THEN 10.0
            WHEN place_density_result.quality_assessment = 'GOOD' THEN 8.0
            WHEN place_density_result.quality_assessment = 'MODERATE' THEN 6.0
            WHEN place_density_result.quality_assessment = 'LIMITED' THEN 4.0
            ELSE 2.0
        END as score,
        10.0 as max_score,
        place_density_result.quality_assessment::VARCHAR(10) as quality_grade,
        CASE 
            WHEN place_density_result.quality_assessment = 'EXCELLENT' THEN 'Spatial coverage has excellent place density'
            WHEN place_density_result.quality_assessment = 'GOOD' THEN 'Good spatial coverage with adequate place density'
            WHEN place_density_result.quality_assessment = 'MODERATE' THEN 'Moderate coverage - consider verifying geometry boundaries'
            WHEN place_density_result.quality_assessment = 'LIMITED' THEN 'Limited place density - geometry may be too broad or incorrect'
            ELSE 'Very sparse place density - verify geometry accuracy and extent'
        END as improvement_suggestions;
    
    -- Feature diversity quality
    RETURN QUERY
    SELECT 
        'feature_diversity'::VARCHAR(25) as quality_dimension,
        LEAST(10.0, feature_analysis_result.feature_diversity * 2.0) as score,
        10.0 as max_score,
        CASE 
            WHEN feature_analysis_result.feature_diversity >= 5 THEN 'EXCELLENT'
            WHEN feature_analysis_result.feature_diversity >= 3 THEN 'GOOD'
            WHEN feature_analysis_result.feature_diversity >= 2 THEN 'MODERATE'
            ELSE 'LIMITED'
        END::VARCHAR(10) as quality_grade,
        CASE 
            WHEN feature_analysis_result.feature_diversity >= 5 THEN 'Excellent feature diversity indicates comprehensive coverage'
            WHEN feature_analysis_result.feature_diversity >= 3 THEN 'Good feature diversity'
            WHEN feature_analysis_result.feature_diversity >= 2 THEN 'Limited feature diversity - coverage may be specialized'
            ELSE 'Very limited feature types - verify if coverage is complete'
        END as improvement_suggestions;
    
    -- Geographic context richness (based on total features and population)
    RETURN QUERY
    SELECT 
        'context_richness'::VARCHAR(25) as quality_dimension,
        LEAST(10.0, (feature_analysis_result.total_features / 100.0) * 5.0 + 
                    (COALESCE(feature_analysis_result.total_population, 0) / 10000000.0) * 5.0) as score,
        10.0 as max_score,
        CASE 
            WHEN feature_analysis_result.total_features >= 100 AND 
                 COALESCE(feature_analysis_result.total_population, 0) >= 1000000 THEN 'EXCELLENT'
            WHEN feature_analysis_result.total_features >= 50 THEN 'GOOD'
            WHEN feature_analysis_result.total_features >= 20 THEN 'MODERATE'
            ELSE 'LIMITED'
        END::VARCHAR(10) as quality_grade,
        CASE 
            WHEN feature_analysis_result.total_features >= 100 THEN 'Rich geographic context with many reference points'
            WHEN feature_analysis_result.total_features >= 50 THEN 'Good geographic context'
            WHEN feature_analysis_result.total_features >= 20 THEN 'Adequate context - consider expanding coverage if needed'
            ELSE 'Limited context - dataset may cover very specific or remote area'
        END as improvement_suggestions;
    
    -- Title-geography alignment (if title provided)
    IF dataset_title IS NOT NULL THEN
        RETURN QUERY
        WITH title_countries AS (
            -- Simple heuristic: look for country names in title
            SELECT 
                c.alpha2,
                c.name,
                CASE 
                    WHEN UPPER(dataset_title) LIKE '%' || UPPER(c.name) || '%' THEN 1
                    ELSE 0
                END as mentioned_in_title
            FROM country c
        ),
        detected_countries AS (
            SELECT country_code 
            FROM detect_countries_with_gazetteer_confidence(dataset_geom, 0.1, 0.5)
            WHERE confidence_score >= 0.5
        ),
        alignment_analysis AS (
            SELECT 
                COUNT(tc.alpha2) as countries_in_title,
                COUNT(dc.country_code) as countries_detected,
                COUNT(CASE WHEN tc.mentioned_in_title = 1 AND dc.country_code IS NOT NULL THEN 1 END) as aligned_countries
            FROM title_countries tc
            LEFT JOIN detected_countries dc ON tc.alpha2 = dc.country_code
        )
        SELECT 
            'title_geography_alignment'::VARCHAR(25) as quality_dimension,
            CASE 
                WHEN aa.countries_in_title = 0 THEN 5.0  -- Neutral score if no countries in title
                WHEN aa.aligned_countries = aa.countries_in_title AND aa.countries_in_title > 0 THEN 10.0
                WHEN aa.aligned_countries > 0 THEN 7.0
                ELSE 3.0
            END as score,
            10.0 as max_score,
            CASE 
                WHEN aa.countries_in_title = 0 THEN 'NEUTRAL'
                WHEN aa.aligned_countries = aa.countries_in_title AND aa.countries_in_title > 0 THEN 'EXCELLENT'
                WHEN aa.aligned_countries > 0 THEN 'GOOD'
                ELSE 'POOR'
            END::VARCHAR(10) as quality_grade,
            CASE 
                WHEN aa.countries_in_title = 0 THEN 'No country names detected in title'
                WHEN aa.aligned_countries = aa.countries_in_title THEN 'Title geography aligns perfectly with spatial coverage'
                WHEN aa.aligned_countries > 0 THEN 'Partial alignment between title and spatial coverage'
                ELSE 'Title mentions countries not found in spatial coverage - verify accuracy'
            END as improvement_suggestions
        FROM alignment_analysis aa;
    END IF;
END
$$ LANGUAGE plpgsql;

-- Boundary validation: Ensure dataset coverage aligns with known administrative boundaries
CREATE OR REPLACE FUNCTION validate_administrative_boundaries(
    dataset_geom geometry,
    boundary_tolerance_km DOUBLE PRECISION DEFAULT 5.0
) 
RETURNS TABLE(
    boundary_type VARCHAR(20),
    validation_status VARCHAR(20),
    boundary_alignment_score DOUBLE PRECISION,
    major_discrepancies INTEGER,
    recommendation TEXT
) AS $$
DECLARE
    tolerance_m DOUBLE PRECISION;
BEGIN
    tolerance_m := boundary_tolerance_km * 1000.0;
    
    -- Country boundary alignment
    RETURN QUERY
    WITH country_boundaries AS (
        SELECT 
            c.alpha2,
            c.name,
            c.geom,
            ST_Area(ST_Transform(ST_Intersection(dataset_geom, c.geom), 3857)) / 
            ST_Area(ST_Transform(dataset_geom, 3857)) * 100 as overlap_percent
        FROM country c
        WHERE c.geom IS NOT NULL
        AND ST_Intersects(dataset_geom, c.geom)
        AND ST_Area(ST_Transform(ST_Intersection(dataset_geom, c.geom), 3857)) > 0
    ),
    boundary_analysis AS (
        SELECT 
            COUNT(*) as intersecting_countries,
            SUM(overlap_percent) as total_overlap_percent,
            MAX(overlap_percent) as max_country_overlap,
            COUNT(CASE WHEN overlap_percent > 80 THEN 1 END) as well_contained_countries
        FROM country_boundaries
    )
    SELECT 
        'country_boundaries'::VARCHAR(20) as boundary_type,
        CASE 
            WHEN ba.total_overlap_percent >= 90 THEN 'WELL_ALIGNED'
            WHEN ba.total_overlap_percent >= 70 THEN 'REASONABLY_ALIGNED'
            WHEN ba.total_overlap_percent >= 50 THEN 'PARTIALLY_ALIGNED'
            ELSE 'POORLY_ALIGNED'
        END::VARCHAR(20) as validation_status,
        COALESCE(ba.total_overlap_percent / 100.0, 0.0) as boundary_alignment_score,
        GREATEST(0, ba.intersecting_countries - ba.well_contained_countries) as major_discrepancies,
        CASE 
            WHEN ba.total_overlap_percent >= 90 THEN 
                format('Excellent alignment with %s countries', ba.intersecting_countries)
            WHEN ba.total_overlap_percent >= 70 THEN 
                format('Good alignment with %s countries, minor boundary issues', ba.intersecting_countries)
            WHEN ba.total_overlap_percent >= 50 THEN 
                format('Partial alignment - %s%% coverage across %s countries', 
                       ROUND(ba.total_overlap_percent::NUMERIC, 0), ba.intersecting_countries)
            ELSE 
                format('Poor boundary alignment - %s%% coverage, review geometry', 
                       ROUND(COALESCE(ba.total_overlap_percent, 0)::NUMERIC, 0))
        END as recommendation
    FROM boundary_analysis ba;
    
    -- Administrative level boundary check using GlobalGazetteer
    RETURN QUERY
    WITH admin_places AS (
        SELECT 
            COUNT(*) as total_admin_places,
            COUNT(CASE WHEN feature_code IN ('ADM1', 'ADMD') THEN 1 END) as state_level,
            COUNT(CASE WHEN feature_code = 'ADM2' THEN 1 END) as county_level,
            COUNT(CASE WHEN feature_code IN ('ADM3', 'ADM4') THEN 1 END) as local_level
        FROM datasets_globalgazetteer g
        WHERE g.feature_class = 'A'
        AND g.coordinates IS NOT NULL
        AND ST_Within(ST_Transform(g.coordinates, 4326), ST_Transform(dataset_geom, 4326))
    )
    SELECT 
        'administrative_hierarchy'::VARCHAR(20) as boundary_type,
        CASE 
            WHEN ap.total_admin_places >= 10 THEN 'COMPREHENSIVE'
            WHEN ap.total_admin_places >= 5 THEN 'ADEQUATE'
            WHEN ap.total_admin_places >= 1 THEN 'LIMITED'
            ELSE 'INSUFFICIENT'
        END::VARCHAR(20) as validation_status,
        LEAST(1.0, ap.total_admin_places / 20.0) as boundary_alignment_score,
        CASE 
            WHEN ap.state_level = 0 AND ap.county_level = 0 THEN 2
            WHEN ap.state_level = 0 OR ap.county_level = 0 THEN 1
            ELSE 0
        END as major_discrepancies,
        format('Administrative coverage: %s total places (%s state, %s county, %s local level)',
               ap.total_admin_places, ap.state_level, ap.county_level, ap.local_level) as recommendation
    FROM admin_places ap;
END
$$ LANGUAGE plpgsql;

-- Duplicate detection: Identify potentially duplicate datasets based on spatial overlap
CREATE OR REPLACE FUNCTION detect_geographic_duplicates(
    dataset_geom geometry,
    overlap_threshold DOUBLE PRECISION DEFAULT 80.0,
    exclude_dataset_id UUID DEFAULT NULL
) 
RETURNS TABLE(
    potential_duplicate_id UUID,
    overlap_percentage DOUBLE PRECISION,
    shared_countries INTEGER,
    similarity_score DOUBLE PRECISION,
    duplicate_likelihood VARCHAR(15),
    analysis_notes TEXT
) AS $$
BEGIN
    RETURN QUERY
    WITH candidate_datasets AS (
        SELECT 
            d.id,
            dc.geometry,
            ST_Area(ST_Transform(dc.geometry, 3857)) / 1000000.0 as area_sqkm
        FROM dataset d
        JOIN dataset_coverage dc ON d.id = dc.dataset_id
        WHERE dc.geometry IS NOT NULL
        AND (exclude_dataset_id IS NULL OR d.id != exclude_dataset_id)
        AND ST_Intersects(dc.geometry, dataset_geom)
    ),
    overlap_analysis AS (
        SELECT 
            cd.id,
            cd.area_sqkm,
            ST_Area(ST_Transform(ST_Intersection(cd.geometry, dataset_geom), 3857)) / 1000000.0 as intersection_area,
            (ST_Area(ST_Transform(ST_Intersection(cd.geometry, dataset_geom), 3857)) / 
             ST_Area(ST_Transform(ST_Union(cd.geometry, dataset_geom), 3857))) * 100 as jaccard_overlap,
            (ST_Area(ST_Transform(ST_Intersection(cd.geometry, dataset_geom), 3857)) / 
             LEAST(ST_Area(ST_Transform(cd.geometry, 3857)), ST_Area(ST_Transform(dataset_geom, 3857)))) * 100 as smaller_overlap
        FROM candidate_datasets cd
    ),
    country_comparison AS (
        SELECT 
            oa.id,
            oa.jaccard_overlap,
            oa.smaller_overlap,
            oa.area_sqkm,
            COUNT(dc1.country_id) as shared_countries
        FROM overlap_analysis oa
        LEFT JOIN dataset_country dc1 ON oa.id = dc1.dataset_id
        LEFT JOIN dataset_country dc2 ON dc1.country_id = dc2.country_id 
            AND (exclude_dataset_id IS NULL OR dc2.dataset_id = exclude_dataset_id)
        GROUP BY oa.id, oa.jaccard_overlap, oa.smaller_overlap, oa.area_sqkm
    )
    SELECT 
        cc.id as potential_duplicate_id,
        cc.smaller_overlap as overlap_percentage,
        COALESCE(cc.shared_countries, 0) as shared_countries,
        -- Combined similarity score based on overlap and shared countries
        (cc.smaller_overlap / 100.0 * 0.7) + 
        (LEAST(cc.shared_countries / 5.0, 1.0) * 0.3) as similarity_score,
        CASE 
            WHEN cc.smaller_overlap >= 90 AND cc.shared_countries >= 3 THEN 'VERY_HIGH'
            WHEN cc.smaller_overlap >= 80 AND cc.shared_countries >= 2 THEN 'HIGH'
            WHEN cc.smaller_overlap >= 60 AND cc.shared_countries >= 1 THEN 'MEDIUM'
            WHEN cc.smaller_overlap >= 40 THEN 'LOW'
            ELSE 'VERY_LOW'
        END::VARCHAR(15) as duplicate_likelihood,
        format('Spatial overlap: %s%%, Shared countries: %s, Area: %s km²',
               ROUND(cc.smaller_overlap::NUMERIC, 1),
               cc.shared_countries,
               ROUND(cc.area_sqkm::NUMERIC, 0)) as analysis_notes
    FROM country_comparison cc
    WHERE cc.smaller_overlap >= overlap_threshold * 0.5  -- Include potential matches above half threshold
    ORDER BY similarity_score DESC, cc.smaller_overlap DESC;
END
$$ LANGUAGE plpgsql;

-- Completeness assessment: Evaluate geographic coverage completeness using GlobalGazetteer
CREATE OR REPLACE FUNCTION assess_geographic_completeness(
    dataset_geom geometry,
    expected_feature_density DOUBLE PRECISION DEFAULT 5.0
) 
RETURNS TABLE(
    completeness_aspect VARCHAR(25),
    coverage_score DOUBLE PRECISION,
    expected_features INTEGER,
    actual_features INTEGER,
    completeness_percentage DOUBLE PRECISION,
    gaps_identified TEXT[]
) AS $$
DECLARE
    geom_area_sqkm DOUBLE PRECISION;
    expected_places INTEGER;
    actual_places INTEGER;
BEGIN
    geom_area_sqkm := ST_Area(ST_Transform(dataset_geom, 3857)) / 1000000.0;
    expected_places := CEIL(geom_area_sqkm * expected_feature_density);
    
    -- Overall place completeness
    SELECT COUNT(*) INTO actual_places
    FROM datasets_globalgazetteer g
    WHERE g.coordinates IS NOT NULL
    AND ST_Within(ST_Transform(g.coordinates, 4326), ST_Transform(dataset_geom, 4326));
    
    RETURN QUERY
    SELECT 
        'overall_completeness'::VARCHAR(25) as completeness_aspect,
        LEAST(1.0, actual_places::DOUBLE PRECISION / GREATEST(expected_places, 1)) as coverage_score,
        expected_places as expected_features,
        actual_places as actual_features,
        LEAST(100.0, (actual_places::DOUBLE PRECISION / GREATEST(expected_places, 1)) * 100) as completeness_percentage,
        CASE 
            WHEN actual_places >= expected_places THEN ARRAY['No significant gaps identified']
            WHEN actual_places < expected_places * 0.5 THEN ARRAY['Major gaps in place coverage', 'Verify geometry boundaries']
            ELSE ARRAY['Minor gaps in place coverage']
        END as gaps_identified;
    
    -- Administrative completeness
    RETURN QUERY
    WITH admin_analysis AS (
        SELECT 
            COUNT(*) as total_admin,
            COUNT(CASE WHEN feature_code IN ('ADM1', 'ADMD') THEN 1 END) as admin1_count,
            COUNT(CASE WHEN feature_code = 'ADM2' THEN 1 END) as admin2_count,
            COUNT(DISTINCT country_code) as countries_covered
        FROM datasets_globalgazetteer g
        WHERE g.feature_class = 'A'
        AND g.coordinates IS NOT NULL
        AND ST_Within(ST_Transform(g.coordinates, 4326), ST_Transform(dataset_geom, 4326))
    )
    SELECT 
        'administrative_completeness'::VARCHAR(25) as completeness_aspect,
        LEAST(1.0, (aa.admin1_count + aa.admin2_count) / 10.0) as coverage_score,
        GREATEST(aa.countries_covered * 2, 5) as expected_features,  -- Expect at least 2 admin levels per country
        (aa.admin1_count + aa.admin2_count) as actual_features,
        LEAST(100.0, ((aa.admin1_count + aa.admin2_count)::DOUBLE PRECISION / GREATEST(aa.countries_covered * 2, 5)) * 100) as completeness_percentage,
        CASE 
            WHEN aa.admin1_count = 0 THEN ARRAY['Missing state/province level administrative divisions']
            WHEN aa.admin2_count = 0 THEN ARRAY['Missing county/district level administrative divisions']
            WHEN aa.total_admin < aa.countries_covered THEN ARRAY['Insufficient administrative coverage']
            ELSE ARRAY['Administrative coverage appears adequate']
        END as gaps_identified
    FROM admin_analysis aa;
    
    -- Population center completeness
    RETURN QUERY
    WITH population_analysis AS (
        SELECT 
            COUNT(*) as total_populated_places,
            COUNT(CASE WHEN COALESCE(population, 0) >= 100000 THEN 1 END) as major_cities,
            COUNT(CASE WHEN COALESCE(population, 0) >= 10000 AND COALESCE(population, 0) < 100000 THEN 1 END) as towns,
            COUNT(CASE WHEN COALESCE(population, 0) > 0 AND COALESCE(population, 0) < 10000 THEN 1 END) as small_places,
            SUM(COALESCE(population::BIGINT, 0)) as total_population
        FROM datasets_globalgazetteer g
        WHERE g.feature_class = 'P'
        AND g.coordinates IS NOT NULL
        AND ST_Within(ST_Transform(g.coordinates, 4326), ST_Transform(dataset_geom, 4326))
    ),
    expected_population AS (
        -- Rough estimate: 1 major city per 50,000 km², 1 town per 5,000 km²
        SELECT 
            GREATEST(1, CEIL(geom_area_sqkm / 50000.0)) as expected_major_cities,
            GREATEST(5, CEIL(geom_area_sqkm / 5000.0)) as expected_towns
    )
    SELECT 
        'population_center_completeness'::VARCHAR(25) as completeness_aspect,
        LEAST(1.0, (pa.major_cities::DOUBLE PRECISION / ep.expected_major_cities + 
                   pa.towns::DOUBLE PRECISION / ep.expected_towns) / 2.0) as coverage_score,
        (ep.expected_major_cities + ep.expected_towns) as expected_features,
        (pa.major_cities + pa.towns) as actual_features,
        LEAST(100.0, ((pa.major_cities + pa.towns)::DOUBLE PRECISION / 
                     (ep.expected_major_cities + ep.expected_towns)) * 100) as completeness_percentage,
        ARRAY[
            format('Major cities: %s found (expected ~%s)', pa.major_cities, ep.expected_major_cities),
            format('Towns: %s found (expected ~%s)', pa.towns, ep.expected_towns),
            format('Total population represented: %s', pa.total_population)
        ] as gaps_identified
    FROM population_analysis pa
    CROSS JOIN expected_population ep;
END
$$ LANGUAGE plpgsql;

-- Anomaly detection: Identify unusual or suspicious geographic assignments
CREATE OR REPLACE FUNCTION detect_geographic_anomalies(
    dataset_geom geometry,
    anomaly_sensitivity DOUBLE PRECISION DEFAULT 0.3
) 
RETURNS TABLE(
    anomaly_type VARCHAR(25),
    severity VARCHAR(15),
    confidence DOUBLE PRECISION,
    affected_areas INTEGER,
    description TEXT,
    suggested_action TEXT
) AS $$
DECLARE
    geom_area_sqkm DOUBLE PRECISION;
    geom_bbox box2d;
    bbox_width_deg DOUBLE PRECISION;
    bbox_height_deg DOUBLE PRECISION;
BEGIN
    geom_area_sqkm := ST_Area(ST_Transform(dataset_geom, 3857)) / 1000000.0;
    geom_bbox := ST_Envelope(dataset_geom);
    bbox_width_deg := ST_XMax(geom_bbox) - ST_XMin(geom_bbox);
    bbox_height_deg := ST_YMax(geom_bbox) - ST_YMin(geom_bbox);
    
    -- Geometry anomalies
    RETURN QUERY
    SELECT 
        'extreme_aspect_ratio'::VARCHAR(25) as anomaly_type,
        CASE 
            WHEN GREATEST(bbox_width_deg, bbox_height_deg) / LEAST(bbox_width_deg, bbox_height_deg) > 50 THEN 'HIGH'
            WHEN GREATEST(bbox_width_deg, bbox_height_deg) / LEAST(bbox_width_deg, bbox_height_deg) > 20 THEN 'MEDIUM'
            ELSE 'LOW'
        END::VARCHAR(15) as severity,
        CASE 
            WHEN GREATEST(bbox_width_deg, bbox_height_deg) / LEAST(bbox_width_deg, bbox_height_deg) > 50 THEN 0.9
            WHEN GREATEST(bbox_width_deg, bbox_height_deg) / LEAST(bbox_width_deg, bbox_height_deg) > 20 THEN 0.7
            ELSE 0.3
        END as confidence,
        1 as affected_areas,
        format('Extreme aspect ratio: %s:1 (width: %s°, height: %s°)',
               ROUND((GREATEST(bbox_width_deg, bbox_height_deg) / LEAST(bbox_width_deg, bbox_height_deg))::NUMERIC, 1),
               ROUND(bbox_width_deg::NUMERIC, 2),
               ROUND(bbox_height_deg::NUMERIC, 2)) as description,
        CASE 
            WHEN GREATEST(bbox_width_deg, bbox_height_deg) / LEAST(bbox_width_deg, bbox_height_deg) > 50 THEN 
                'Verify if this represents a linear feature (e.g., pipeline, border) or if geometry is incorrect'
            ELSE 'Aspect ratio is within reasonable bounds'
        END as suggested_action
    WHERE GREATEST(bbox_width_deg, bbox_height_deg) / LEAST(bbox_width_deg, bbox_height_deg) > 10;
    
    -- Area anomalies
    RETURN QUERY
    SELECT 
        'unrealistic_area'::VARCHAR(25) as anomaly_type,
        CASE 
            WHEN geom_area_sqkm > 100000000 THEN 'CRITICAL'  -- Larger than largest country
            WHEN geom_area_sqkm > 50000000 THEN 'HIGH'      -- Larger than most countries
            WHEN geom_area_sqkm < 0.001 THEN 'HIGH'         -- Smaller than a building
            ELSE 'LOW'
        END::VARCHAR(15) as severity,
        CASE 
            WHEN geom_area_sqkm > 100000000 OR geom_area_sqkm < 0.001 THEN 0.95
            WHEN geom_area_sqkm > 50000000 THEN 0.8
            ELSE 0.2
        END as confidence,
        1 as affected_areas,
        format('Dataset area: %s km² appears unrealistic', ROUND(geom_area_sqkm::NUMERIC, 3)) as description,
        CASE 
            WHEN geom_area_sqkm > 100000000 THEN 'Area exceeds any single country - check for coordinate system errors'
            WHEN geom_area_sqkm > 50000000 THEN 'Very large area - verify this is intentional'
            WHEN geom_area_sqkm < 0.001 THEN 'Extremely small area - check coordinate precision and units'
            ELSE 'Area appears reasonable'
        END as suggested_action
    WHERE geom_area_sqkm > 50000000 OR geom_area_sqkm < 0.001;
    
    -- Coordinate anomalies
    RETURN QUERY
    WITH coordinate_check AS (
        SELECT 
            CASE 
                WHEN ST_XMin(geom_bbox) < -180 OR ST_XMax(geom_bbox) > 180 THEN 'longitude_out_of_range'
                WHEN ST_YMin(geom_bbox) < -90 OR ST_YMax(geom_bbox) > 90 THEN 'latitude_out_of_range'
                WHEN ST_XMin(geom_bbox) = ST_XMax(geom_bbox) OR ST_YMin(geom_bbox) = ST_YMax(geom_bbox) THEN 'zero_dimension'
                ELSE NULL
            END as coordinate_issue
    )
    SELECT 
        'coordinate_anomaly'::VARCHAR(25) as anomaly_type,
        'CRITICAL'::VARCHAR(15) as severity,
        1.0 as confidence,
        1 as affected_areas,
        CASE 
            WHEN cc.coordinate_issue = 'longitude_out_of_range' THEN 
                format('Longitude out of valid range: %s to %s', ST_XMin(geom_bbox), ST_XMax(geom_bbox))
            WHEN cc.coordinate_issue = 'latitude_out_of_range' THEN 
                format('Latitude out of valid range: %s to %s', ST_YMin(geom_bbox), ST_YMax(geom_bbox))
            WHEN cc.coordinate_issue = 'zero_dimension' THEN 
                'Geometry has zero width or height'
            ELSE 'Unknown coordinate issue'
        END as description,
        'Fix coordinate system or geometry definition - coordinates must be within valid WGS84 bounds' as suggested_action
    FROM coordinate_check cc
    WHERE cc.coordinate_issue IS NOT NULL;
    
    -- Place density anomalies
    RETURN QUERY
    WITH place_density_check AS (
        SELECT 
            COUNT(*) as total_places,
            geom_area_sqkm,
            COUNT(*)::DOUBLE PRECISION / geom_area_sqkm as places_per_sqkm
        FROM datasets_globalgazetteer g
        WHERE g.coordinates IS NOT NULL
        AND ST_Within(ST_Transform(g.coordinates, 4326), ST_Transform(dataset_geom, 4326))
        GROUP BY geom_area_sqkm
    )
    SELECT 
        'place_density_anomaly'::VARCHAR(25) as anomaly_type,
        CASE 
            WHEN pdc.places_per_sqkm > 1000 THEN 'HIGH'      -- Extremely dense
            WHEN pdc.places_per_sqkm < 0.01 THEN 'HIGH'     -- Extremely sparse
            WHEN pdc.places_per_sqkm > 100 THEN 'MEDIUM'    -- Very dense
            WHEN pdc.places_per_sqkm < 0.1 THEN 'MEDIUM'    -- Very sparse
            ELSE 'LOW'
        END::VARCHAR(15) as severity,
        CASE 
            WHEN pdc.places_per_sqkm > 1000 OR pdc.places_per_sqkm < 0.01 THEN 0.8
            WHEN pdc.places_per_sqkm > 100 OR pdc.places_per_sqkm < 0.1 THEN 0.6
            ELSE 0.3
        END as confidence,
        pdc.total_places as affected_areas,
        format('Place density: %s places per km² (%s total places in %s km²)',
               ROUND(pdc.places_per_sqkm::NUMERIC, 3),
               pdc.total_places,
               ROUND(pdc.geom_area_sqkm::NUMERIC, 0)) as description,
        CASE 
            WHEN pdc.places_per_sqkm > 1000 THEN 'Extremely high density - check if geometry covers urban core only'
            WHEN pdc.places_per_sqkm < 0.01 THEN 'Extremely low density - verify coverage includes inhabited areas'
            WHEN pdc.places_per_sqkm > 100 THEN 'High density - typical of urban areas'
            WHEN pdc.places_per_sqkm < 0.1 THEN 'Low density - typical of rural or remote areas'
            ELSE 'Place density appears normal'
        END as suggested_action
    FROM place_density_check pdc
    WHERE pdc.places_per_sqkm > 100 OR pdc.places_per_sqkm < 0.1;
END
$$ LANGUAGE plpgsql;

-- Comprehensive validation reporting function
CREATE OR REPLACE FUNCTION generate_comprehensive_validation_report(
    dataset_uuid UUID
) 
RETURNS TABLE(
    report_section VARCHAR(30),
    validation_summary JSONB,
    overall_score DOUBLE PRECISION,
    priority_issues TEXT[],
    recommendations TEXT[]
) AS $$
DECLARE
    dataset_geom geometry;
    validation_results JSONB := '{}'::JSONB;
BEGIN
    -- Get dataset geometry
    SELECT geometry INTO dataset_geom
    FROM dataset_coverage
    WHERE dataset_id = dataset_uuid;
    
    IF dataset_geom IS NULL THEN
        RETURN QUERY 
        SELECT 'ERROR'::VARCHAR(30), '{"error": "No geometry found"}'::JSONB, 0.0, 
               ARRAY['Dataset has no spatial coverage']::TEXT[], 
               ARRAY['Add spatial coverage geometry to dataset']::TEXT[];
        RETURN;
    END IF;
    
    -- Generate comprehensive validation report combining all validation functions
    RETURN QUERY
    WITH all_validations AS (
        -- Spatial consistency
        SELECT 'spatial_consistency' as section, 
               jsonb_agg(jsonb_build_object(
                   'type', validation_type, 'status', status, 
                   'confidence', confidence_score, 'issues', issue_count
               )) as results,
               AVG(confidence_score) as avg_score
        FROM validate_spatial_consistency(dataset_geom)
        
        UNION ALL
        
        -- Country assignments
        SELECT 'country_assignments' as section,
               jsonb_agg(jsonb_build_object(
                   'country', country_code, 'status', assignment_status,
                   'confidence', combined_confidence, 'discrepancy', discrepancy_level
               )) as results,
               AVG(combined_confidence) as avg_score
        FROM validate_country_assignments_comprehensive(dataset_uuid)
        
        UNION ALL
        
        -- Geographic quality
        SELECT 'geographic_quality' as section,
               jsonb_agg(jsonb_build_object(
                   'dimension', quality_dimension, 'score', score, 
                   'max_score', max_score, 'grade', quality_grade
               )) as results,
               AVG(score / max_score) as avg_score
        FROM assess_geographic_data_quality(dataset_geom)
    )
    SELECT 
        av.section::VARCHAR(30) as report_section,
        av.results as validation_summary,
        av.avg_score as overall_score,
        ARRAY[]::TEXT[] as priority_issues,  -- Would be populated with specific high-priority issues
        ARRAY[]::TEXT[] as recommendations   -- Would be populated with specific recommendations
    FROM all_validations av
    ORDER BY av.avg_score ASC;  -- Show problem areas first
END
$$ LANGUAGE plpgsql;