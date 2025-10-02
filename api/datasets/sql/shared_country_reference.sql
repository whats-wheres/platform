-- Shared Country Reference System for GlobalGazetteer Integration
-- Creates synchronized country references between local country table and GlobalGazetteer
-- Ensures consistent country identification and geographic coverage analysis

-- Helper function to map alpha2 codes to alpha3 codes (canonical country PK)
CREATE OR REPLACE FUNCTION map_alpha2_to_alpha3(alpha2_code text)
RETURNS text AS $$
BEGIN
    RETURN (
        SELECT c.code 
        FROM country c 
        WHERE c.alpha2 = alpha2_code
    );
END
$$ LANGUAGE plpgsql STABLE;

-- Function to synchronize country references with GlobalGazetteer
CREATE OR REPLACE FUNCTION sync_country_references_with_gazetteer()
RETURNS TABLE(
    operation_type TEXT,
    country_code TEXT,
    country_name TEXT,
    gazetteer_matches INTEGER,
    population_total BIGINT,
    admin_features INTEGER,
    sync_status TEXT,
    confidence_score DOUBLE PRECISION
) AS $$
BEGIN
    RETURN QUERY
    WITH gazetteer_country_analysis AS (
        -- Analyze country presence in GlobalGazetteer
        SELECT 
            g.country_code,
            COUNT(*) as total_features,
            COUNT(*) FILTER (WHERE g.feature_class = 'A') as admin_count,
            COUNT(*) FILTER (WHERE g.feature_class = 'P') as populated_places,
            COALESCE(SUM(g.population), 0) as total_population,
            COUNT(DISTINCT g.admin1_code) as admin1_regions,
            COUNT(DISTINCT g.admin2_code) as admin2_regions,
            -- Get the most common country name from gazetteer
            MODE() WITHIN GROUP (ORDER BY g.country) as gazetteer_country_name,
            -- Calculate confidence based on feature richness
            CASE 
                WHEN COUNT(*) >= 1000 AND COUNT(*) FILTER (WHERE g.feature_class = 'A') >= 10 THEN 0.95
                WHEN COUNT(*) >= 500 AND COUNT(*) FILTER (WHERE g.feature_class = 'A') >= 5 THEN 0.9
                WHEN COUNT(*) >= 100 AND COUNT(*) FILTER (WHERE g.feature_class = 'A') >= 3 THEN 0.85
                WHEN COUNT(*) >= 50 THEN 0.8
                WHEN COUNT(*) >= 10 THEN 0.7
                ELSE 0.6
            END as gazetteer_confidence
        FROM datasets_globalgazetteer g
        WHERE g.country_code IS NOT NULL
        AND LENGTH(g.country_code) = 2  -- ISO 3166-1 alpha-2 format
        GROUP BY g.country_code
    ),
    country_sync_analysis AS (
        -- Compare existing country table with gazetteer data
        SELECT 
            COALESCE(c.alpha2, gca.country_code) as country_code_unified,
            c.alpha2 as local_country_code,
            c.name as local_country_name,
            c.code as local_alpha3,
            gca.country_code as gazetteer_country_code,
            gca.gazetteer_country_name,
            COALESCE(gca.total_features, 0) as gazetteer_feature_count,
            COALESCE(gca.admin_count, 0) as gazetteer_admin_features,
            COALESCE(gca.total_population, 0) as gazetteer_population,
            COALESCE(gca.gazetteer_confidence, 0) as confidence,
            CASE 
                -- Country exists in both systems
                WHEN c.alpha2 IS NOT NULL AND gca.country_code IS NOT NULL THEN 'UPDATE_EXISTING'
                -- Country in gazetteer but not in local table
                WHEN c.alpha2 IS NULL AND gca.country_code IS NOT NULL THEN 'ADD_FROM_GAZETTEER'
                -- Country in local table but not in gazetteer (rare but possible)
                WHEN c.alpha2 IS NOT NULL AND gca.country_code IS NULL THEN 'LOCAL_ONLY'
                ELSE 'NO_ACTION'
            END as sync_operation
        FROM country c
        FULL OUTER JOIN gazetteer_country_analysis gca ON c.alpha2 = gca.country_code
    ),
    sync_operations AS (
        -- Countries to add from gazetteer
        SELECT 
            'ADD_COUNTRY' as operation_type,
            csa.country_code_unified as country_code,
            csa.gazetteer_country_name as country_name,
            csa.gazetteer_feature_count::INTEGER as gazetteer_matches,
            csa.gazetteer_population as population_total,
            csa.gazetteer_admin_features::INTEGER as admin_features,
            'PENDING_ADD' as sync_status,
            csa.confidence as confidence_score
        FROM country_sync_analysis csa
        WHERE csa.sync_operation = 'ADD_FROM_GAZETTEER'
        AND csa.gazetteer_feature_count >= 10  -- Only add countries with significant presence
        
        UNION ALL
        
        -- Countries to update with gazetteer information
        SELECT 
            'UPDATE_COUNTRY' as operation_type,
            csa.country_code_unified as country_code,
            COALESCE(csa.local_country_name, csa.gazetteer_country_name) as country_name,
            csa.gazetteer_feature_count::INTEGER as gazetteer_matches,
            csa.gazetteer_population as population_total,
            csa.gazetteer_admin_features::INTEGER as admin_features,
            CASE 
                WHEN csa.local_country_name != csa.gazetteer_country_name THEN 'NAME_MISMATCH'
                WHEN csa.gazetteer_feature_count = 0 THEN 'NO_GAZETTEER_DATA'
                ELSE 'SYNCHRONIZED'
            END as sync_status,
            csa.confidence as confidence_score
        FROM country_sync_analysis csa
        WHERE csa.sync_operation = 'UPDATE_EXISTING'
        
        UNION ALL
        
        -- Countries that exist locally but not in gazetteer
        SELECT 
            'LOCAL_ONLY' as operation_type,
            csa.country_code_unified as country_code,
            csa.local_country_name as country_name,
            0::INTEGER as gazetteer_matches,
            0::BIGINT as population_total,
            0::INTEGER as admin_features,
            'NO_GAZETTEER_PRESENCE' as sync_status,
            0.0 as confidence_score
        FROM country_sync_analysis csa
        WHERE csa.sync_operation = 'LOCAL_ONLY'
    )
    SELECT 
        so.operation_type,
        so.country_code,
        so.country_name,
        so.gazetteer_matches,
        so.population_total,
        so.admin_features,
        so.sync_status,
        so.confidence_score
    FROM sync_operations so
    ORDER BY 
        so.operation_type, 
        so.gazetteer_matches DESC, 
        so.confidence_score DESC,
        so.country_code;
END
$$ LANGUAGE plpgsql;

-- Function to execute country synchronization with GlobalGazetteer
CREATE OR REPLACE FUNCTION execute_country_sync_with_gazetteer(
    apply_changes BOOLEAN DEFAULT FALSE,
    min_gazetteer_features INTEGER DEFAULT 10
)
RETURNS TABLE(
    countries_added INTEGER,
    countries_updated INTEGER,
    countries_flagged INTEGER,
    sync_summary TEXT
) AS $$
DECLARE
    added_count INTEGER := 0;
    updated_count INTEGER := 0;
    flagged_count INTEGER := 0;
    sync_rec RECORD;
    summary_text TEXT := '';
BEGIN
    -- Process synchronization operations
    FOR sync_rec IN 
        SELECT * FROM sync_country_references_with_gazetteer()
        WHERE (operation_type = 'ADD_COUNTRY' AND gazetteer_matches >= min_gazetteer_features)
           OR operation_type IN ('UPDATE_COUNTRY', 'LOCAL_ONLY')
    LOOP
        CASE sync_rec.operation_type
            WHEN 'ADD_COUNTRY' THEN
                IF apply_changes THEN
                    -- Add new country from gazetteer data
                    INSERT INTO country (alpha2, name, code)
                    VALUES (
                        sync_rec.country_code,
                        sync_rec.country_name,
                        NULL  -- Alpha-3 code would need additional lookup
                    )
                    ON CONFLICT (alpha2) DO NOTHING;
                END IF;
                added_count := added_count + 1;
                
            WHEN 'UPDATE_COUNTRY' THEN
                IF apply_changes AND sync_rec.sync_status = 'NAME_MISMATCH' THEN
                    -- Update country name if there's a mismatch and gazetteer has good confidence
                    UPDATE country 
                    SET name = sync_rec.country_name
                    WHERE alpha2 = sync_rec.country_code
                    AND sync_rec.confidence_score >= 0.8;
                END IF;
                updated_count := updated_count + 1;
                
            WHEN 'LOCAL_ONLY' THEN
                flagged_count := flagged_count + 1;
        END CASE;
    END LOOP;
    
    -- Build summary
    summary_text := format(
        'Country synchronization with GlobalGazetteer: %s countries added, %s updated, %s flagged for review. Applied: %s',
        added_count, updated_count, flagged_count, apply_changes
    );
    
    RETURN QUERY
    SELECT added_count, updated_count, flagged_count, summary_text;
END
$$ LANGUAGE plpgsql;

-- Function to create country-to-gazetteer mapping for enhanced lookups
CREATE OR REPLACE FUNCTION create_country_gazetteer_mapping()
RETURNS TABLE(
    country_code TEXT,
    country_name TEXT,
    gazetteer_features INTEGER,
    population_centres INTEGER,
    major_cities INTEGER,
    administrative_divisions INTEGER,
    geographic_coverage_score DOUBLE PRECISION,
    recommended_for_analysis BOOLEAN
) AS $$
BEGIN
    RETURN QUERY
    WITH country_gazetteer_stats AS (
        SELECT 
            g.country_code,
            COUNT(*) as total_features,
            COUNT(*) FILTER (WHERE g.feature_class = 'P') as population_features,
            COUNT(*) FILTER (WHERE g.feature_class = 'P' AND g.population >= 100000) as major_cities_count,
            COUNT(*) FILTER (WHERE g.feature_class = 'A') as admin_features,
            COUNT(DISTINCT g.admin1_code) FILTER (WHERE g.admin1_code IS NOT NULL) as admin1_divisions,
            COUNT(DISTINCT g.admin2_code) FILTER (WHERE g.admin2_code IS NOT NULL) as admin2_divisions,
            COALESCE(SUM(g.population), 0) as total_population,
            -- Calculate geographic coverage score
            CASE 
                WHEN COUNT(*) >= 1000 THEN 1.0
                WHEN COUNT(*) >= 500 THEN 0.9
                WHEN COUNT(*) >= 200 THEN 0.8
                WHEN COUNT(*) >= 100 THEN 0.7
                WHEN COUNT(*) >= 50 THEN 0.6
                WHEN COUNT(*) >= 20 THEN 0.5
                WHEN COUNT(*) >= 10 THEN 0.4
                ELSE 0.3
            END * 
            -- Bonus for feature diversity
            (1.0 + 
             CASE WHEN COUNT(*) FILTER (WHERE g.feature_class = 'P') > 0 THEN 0.1 ELSE 0 END +
             CASE WHEN COUNT(*) FILTER (WHERE g.feature_class = 'A') > 0 THEN 0.1 ELSE 0 END +
             CASE WHEN COUNT(*) FILTER (WHERE g.feature_class = 'H') > 0 THEN 0.05 ELSE 0 END +
             CASE WHEN COUNT(*) FILTER (WHERE g.feature_class = 'T') > 0 THEN 0.05 ELSE 0 END
            ) as coverage_score
        FROM datasets_globalgazetteer g
        WHERE g.country_code IS NOT NULL
        AND LENGTH(g.country_code) = 2
        GROUP BY g.country_code
    )
    SELECT 
        cgs.country_code,
        COALESCE(c.name, 'Unknown Country') as country_name,
        cgs.total_features::INTEGER as gazetteer_features,
        cgs.population_features::INTEGER as population_centres,
        cgs.major_cities_count::INTEGER as major_cities,
        (cgs.admin1_divisions + cgs.admin2_divisions)::INTEGER as administrative_divisions,
        ROUND(LEAST(1.0, cgs.coverage_score), 3) as geographic_coverage_score,
        CASE 
            WHEN cgs.coverage_score >= 0.6 AND cgs.total_features >= 50 THEN TRUE
            WHEN cgs.coverage_score >= 0.4 AND cgs.total_features >= 20 THEN TRUE
            ELSE FALSE
        END as recommended_for_analysis
    FROM country_gazetteer_stats cgs
    LEFT JOIN country c ON cgs.country_code = c.alpha2
    ORDER BY cgs.coverage_score DESC, cgs.total_features DESC;
END
$$ LANGUAGE plpgsql;

-- Function to validate dataset country assignments using gazetteer data
CREATE OR REPLACE FUNCTION validate_dataset_countries_with_gazetteer(
    dataset_id UUID DEFAULT NULL,  -- NULL means validate all datasets
    confidence_threshold DOUBLE PRECISION DEFAULT 0.7
)
RETURNS TABLE(
    dataset_id_val UUID,
    dataset_title TEXT,
    assigned_country_code TEXT,
    assigned_country_name TEXT,
    gazetteer_suggested_countries TEXT[],
    gazetteer_confidence DOUBLE PRECISION,
    validation_status TEXT,
    recommendations TEXT
) AS $$
BEGIN
    RETURN QUERY
    WITH dataset_gazetteer_analysis AS (
        SELECT 
            d.id as dataset_id,
            d.title as dataset_title,
            dc.geometry as dataset_geometry,
            -- Get countries from gazetteer within dataset bounds
            ARRAY_AGG(DISTINCT g.country_code ORDER BY g.country_code) 
                FILTER (WHERE g.country_code IS NOT NULL) as gazetteer_countries,
            COUNT(*) FILTER (WHERE g.country_code IS NOT NULL) as gazetteer_features,
            COUNT(DISTINCT g.country_code) as gazetteer_country_count,
            -- Calculate confidence based on feature density and consistency
            CASE 
                WHEN COUNT(DISTINCT g.country_code) = 1 AND COUNT(*) >= 50 THEN 0.95
                WHEN COUNT(DISTINCT g.country_code) = 1 AND COUNT(*) >= 20 THEN 0.9
                WHEN COUNT(DISTINCT g.country_code) = 1 AND COUNT(*) >= 5 THEN 0.8
                WHEN COUNT(DISTINCT g.country_code) <= 3 AND COUNT(*) >= 20 THEN 0.7
                WHEN COUNT(DISTINCT g.country_code) <= 5 AND COUNT(*) >= 10 THEN 0.6
                ELSE 0.5
            END as gazetteer_confidence
        FROM dataset d
        JOIN dataset_coverage dc ON d.id = dc.dataset_id
        LEFT JOIN datasets_globalgazetteer g ON ST_Intersects(g.coordinates, dc.geometry)
        WHERE ($1 IS NULL OR d.id = $1)  -- Filter by dataset_id if provided
        AND dc.geometry IS NOT NULL
        GROUP BY d.id, d.title, dc.geometry
    ),
    current_assignments AS (
        SELECT 
            dco.dataset_id,
            ARRAY_AGG(dco.country_id ORDER BY dco.coverage_percent DESC) as assigned_countries,
            ARRAY_AGG(c.name ORDER BY dco.coverage_percent DESC) as assigned_country_names,
            MAX(dco.coverage_percent) as max_coverage_percent
        FROM dataset_country dco
        JOIN country c ON dco.country_id = c.code
        GROUP BY dco.dataset_id
    )
    SELECT 
        dga.dataset_id::UUID,
        dga.dataset_title,
        CASE 
            WHEN ca.assigned_countries IS NOT NULL THEN ca.assigned_countries[1]
            ELSE NULL
        END as assigned_country_code,
        CASE 
            WHEN ca.assigned_country_names IS NOT NULL THEN ca.assigned_country_names[1] 
            ELSE NULL
        END as assigned_country_name,
        dga.gazetteer_countries as gazetteer_suggested_countries,
        dga.gazetteer_confidence,
        CASE 
            -- Perfect match: assigned country matches gazetteer suggestion
            WHEN ca.assigned_countries IS NOT NULL 
             AND dga.gazetteer_countries IS NOT NULL
             AND ca.assigned_countries[1] = ANY(SELECT array_agg(map_alpha2_to_alpha3(gc)) FROM unnest(dga.gazetteer_countries) AS gc) THEN 'VALIDATED'
             
            -- Partial match: some overlap between assignments and gazetteer
            WHEN ca.assigned_countries IS NOT NULL 
             AND dga.gazetteer_countries IS NOT NULL
             AND ca.assigned_countries && (SELECT array_agg(map_alpha2_to_alpha3(gc)) FROM unnest(dga.gazetteer_countries) AS gc) THEN 'PARTIAL_MATCH'
             
            -- No match: assigned countries don't match gazetteer suggestions
            WHEN ca.assigned_countries IS NOT NULL 
             AND dga.gazetteer_countries IS NOT NULL
             AND NOT (ca.assigned_countries && (SELECT array_agg(map_alpha2_to_alpha3(gc)) FROM unnest(dga.gazetteer_countries) AS gc)) THEN 'MISMATCH'
             
            -- Missing assignment: gazetteer suggests countries but none assigned
            WHEN ca.assigned_countries IS NULL 
             AND dga.gazetteer_countries IS NOT NULL 
             AND dga.gazetteer_confidence >= confidence_threshold THEN 'MISSING_ASSIGNMENT'
             
            -- No gazetteer data available
            WHEN dga.gazetteer_countries IS NULL OR array_length(dga.gazetteer_countries, 1) = 0 THEN 'NO_GAZETTEER_DATA'
             
            ELSE 'REVIEW_REQUIRED'
        END as validation_status,
        CASE 
            WHEN ca.assigned_countries IS NOT NULL 
             AND dga.gazetteer_countries IS NOT NULL
             AND ca.assigned_countries[1] = ANY(SELECT array_agg(map_alpha2_to_alpha3(gc)) FROM unnest(dga.gazetteer_countries) AS gc)
             THEN 'Country assignment validated by gazetteer data'
             
            WHEN ca.assigned_countries IS NOT NULL 
             AND dga.gazetteer_countries IS NOT NULL
             AND NOT (ca.assigned_countries && (SELECT array_agg(map_alpha2_to_alpha3(gc)) FROM unnest(dga.gazetteer_countries) AS gc))
             THEN format('Consider reassigning from %s to %s based on gazetteer analysis', 
                        array_to_string(ca.assigned_countries, ', '),
                        array_to_string((SELECT array_agg(map_alpha2_to_alpha3(gc)) FROM unnest(dga.gazetteer_countries) AS gc), ', '))
                        
            WHEN ca.assigned_countries IS NULL 
             AND dga.gazetteer_countries IS NOT NULL 
             AND dga.gazetteer_confidence >= confidence_threshold
             THEN format('Assign country: %s (confidence: %s)', 
                        array_to_string(dga.gazetteer_countries, ', '),
                        ROUND(dga.gazetteer_confidence, 3))
                        
            WHEN dga.gazetteer_countries IS NULL
             THEN 'No gazetteer data available for validation'
             
            ELSE 'Manual review recommended'
        END as recommendations
    FROM dataset_gazetteer_analysis dga
    LEFT JOIN current_assignments ca ON dga.dataset_id = ca.dataset_id
    WHERE dga.gazetteer_confidence >= confidence_threshold * 0.5  -- Show lower confidence for review
    ORDER BY 
        CASE 
            WHEN validation_status = 'MISMATCH' THEN 1
            WHEN validation_status = 'MISSING_ASSIGNMENT' THEN 2
            WHEN validation_status = 'PARTIAL_MATCH' THEN 3
            WHEN validation_status = 'REVIEW_REQUIRED' THEN 4
            WHEN validation_status = 'NO_GAZETTEER_DATA' THEN 5
            ELSE 6
        END,
        dga.gazetteer_confidence DESC;
END
$$ LANGUAGE plpgsql;

-- Function to auto-assign countries based on gazetteer analysis
CREATE OR REPLACE FUNCTION auto_assign_countries_from_gazetteer(
    dataset_id UUID DEFAULT NULL,
    confidence_threshold DOUBLE PRECISION DEFAULT 0.8,
    apply_assignments BOOLEAN DEFAULT FALSE
)
RETURNS TABLE(
    datasets_processed INTEGER,
    assignments_created INTEGER,
    assignments_updated INTEGER,
    high_confidence_assignments INTEGER,
    processing_summary TEXT
) AS $$
DECLARE
    processed_count INTEGER := 0;
    created_count INTEGER := 0;
    updated_count INTEGER := 0;
    high_conf_count INTEGER := 0;
    validation_rec RECORD;
    country_code_to_assign TEXT;
    coverage_percent DOUBLE PRECISION;
BEGIN
    -- Process datasets that need country assignment based on gazetteer
    FOR validation_rec IN 
        SELECT * FROM validate_dataset_countries_with_gazetteer(dataset_id, confidence_threshold)
        WHERE validation_status IN ('MISSING_ASSIGNMENT', 'MISMATCH')
        AND gazetteer_confidence >= confidence_threshold
        AND array_length(gazetteer_suggested_countries, 1) > 0
    LOOP
        processed_count := processed_count + 1;
        
        -- Use the first (most likely) suggested country, convert alpha-2 to alpha-3
        country_code_to_assign := map_alpha2_to_alpha3(validation_rec.gazetteer_suggested_countries[1]);
        
        -- Calculate coverage percentage based on confidence (simplified)
        coverage_percent := validation_rec.gazetteer_confidence * 100;
        
        IF apply_assignments THEN
            -- Insert or update country assignment
            INSERT INTO dataset_country (dataset_id, country_id, coverage_percent)
            VALUES (validation_rec.dataset_id_val, country_code_to_assign, coverage_percent)
            ON CONFLICT (dataset_id, country_id) DO UPDATE SET
                coverage_percent = GREATEST(EXCLUDED.coverage_percent, dataset_country.coverage_percent);
            
            -- Check if this was an insert or update
            IF FOUND THEN
                IF validation_rec.validation_status = 'MISSING_ASSIGNMENT' THEN
                    created_count := created_count + 1;
                ELSE
                    updated_count := updated_count + 1;
                END IF;
            END IF;
        ELSE
            -- Just count what would be done
            IF validation_rec.validation_status = 'MISSING_ASSIGNMENT' THEN
                created_count := created_count + 1;
            ELSE
                updated_count := updated_count + 1;
            END IF;
        END IF;
        
        -- Count high confidence assignments
        IF validation_rec.gazetteer_confidence >= 0.9 THEN
            high_conf_count := high_conf_count + 1;
        END IF;
    END LOOP;
    
    RETURN QUERY
    SELECT 
        processed_count,
        created_count,
        updated_count,
        high_conf_count,
        format('Processed %s datasets, would create %s and update %s country assignments (applied: %s)',
               processed_count, created_count, updated_count, apply_assignments);
END
$$ LANGUAGE plpgsql;

-- Function to create comprehensive country synchronization report
CREATE OR REPLACE FUNCTION generate_country_sync_report()
RETURNS TEXT AS $$
DECLARE
    report_text TEXT := '';
    sync_summary TEXT;
    mapping_summary TEXT;
    validation_summary TEXT;
BEGIN
    -- Synchronization status
    SELECT string_agg(
        format('- %s: %s countries (%s features avg)', 
               operation_type, COUNT(*), ROUND(AVG(gazetteer_matches))), 
        E'\n'
    ) INTO sync_summary
    FROM sync_country_references_with_gazetteer()
    GROUP BY operation_type;
    
    -- Mapping coverage
    SELECT string_agg(
        format('- %s: %s features, coverage score %s%s', 
               country_code, gazetteer_features, 
               ROUND(geographic_coverage_score * 100, 1),
               CASE WHEN recommended_for_analysis THEN ' (recommended)' ELSE '' END), 
        E'\n'
    ) INTO mapping_summary
    FROM create_country_gazetteer_mapping()
    WHERE geographic_coverage_score >= 0.5
    ORDER BY geographic_coverage_score DESC
    LIMIT 20;
    
    -- Validation issues
    SELECT string_agg(
        format('- %s: %s datasets', validation_status, COUNT(*)), 
        E'\n'
    ) INTO validation_summary
    FROM validate_dataset_countries_with_gazetteer()
    GROUP BY validation_status
    ORDER BY COUNT(*) DESC;
    
    -- Build comprehensive report
    report_text := format(
        E'# Country-Gazetteer Synchronization Report\n\n' ||
        E'## Synchronization Status\n%s\n\n' ||
        E'## Top Countries by Gazetteer Coverage\n%s\n\n' ||
        E'## Dataset Country Validation\n%s\n\n' ||
        E'Generated: %s\n\n' ||
        E'## Recommendations\n' ||
        E'1. Execute sync for countries with high feature counts\n' ||
        E'2. Review datasets with country assignment mismatches\n' ||
        E'3. Consider auto-assignment for missing countries with high confidence\n',
        COALESCE(sync_summary, 'No synchronization operations identified'),
        COALESCE(mapping_summary, 'No significant country mappings found'),
        COALESCE(validation_summary, 'No validation data available'),
        CURRENT_TIMESTAMP
    );
    
    RETURN report_text;
END
$$ LANGUAGE plpgsql;

-- CONSTRAINT DOCUMENTATION: Country Primary Key Standard
-- The canonical country primary key is country.code (ISO 3166-1 alpha-3)
-- All dataset_country.country_id references use alpha-3 codes
-- Use map_alpha2_to_alpha3() function to convert alpha-2 to alpha-3 when needed
-- GlobalGazetteer uses alpha-2 codes, so joins require conversion

-- Performance optimization indexes for country synchronization
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_globalgazetteer_country_analysis
ON datasets_globalgazetteer (country_code, feature_class)
WHERE country_code IS NOT NULL;

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_globalgazetteer_country_population
ON datasets_globalgazetteer (country_code, population DESC NULLS LAST)
WHERE country_code IS NOT NULL AND population IS NOT NULL;

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_country_alpha2_name
ON country (alpha2, name)
WHERE alpha2 IS NOT NULL;

-- Missing utility functions implementation

-- Function to add foreign key constraints for country references
CREATE OR REPLACE FUNCTION add_foreign_key_constraints()
RETURNS TABLE(
    constraint_name TEXT,
    status TEXT,
    details TEXT
) AS $$
BEGIN
    -- Add FK constraint for dataset_country.country_id -> country.code
    BEGIN
        EXECUTE 'ALTER TABLE dataset_country ADD CONSTRAINT fk_dataset_country_country_id 
                 FOREIGN KEY (country_id) REFERENCES country(code) ON DELETE CASCADE';
        RETURN QUERY SELECT 'fk_dataset_country_country_id'::TEXT, 'SUCCESS'::TEXT, 'Foreign key constraint added'::TEXT;
    EXCEPTION 
        WHEN duplicate_object THEN
            RETURN QUERY SELECT 'fk_dataset_country_country_id'::TEXT, 'EXISTS'::TEXT, 'Constraint already exists'::TEXT;
        WHEN OTHERS THEN
            RETURN QUERY SELECT 'fk_dataset_country_country_id'::TEXT, 'ERROR'::TEXT, ('Failed: ' || SQLERRM)::TEXT;
    END;
    
    -- Add FK constraint for datasets_globalgazetteer.country_code -> country.alpha2
    BEGIN
        EXECUTE 'ALTER TABLE datasets_globalgazetteer ADD CONSTRAINT fk_globalgazetteer_country_code 
                 FOREIGN KEY (country_code) REFERENCES country(alpha2) ON DELETE SET NULL';
        RETURN QUERY SELECT 'fk_globalgazetteer_country_code'::TEXT, 'SUCCESS'::TEXT, 'Foreign key constraint added'::TEXT;
    EXCEPTION 
        WHEN duplicate_object THEN
            RETURN QUERY SELECT 'fk_globalgazetteer_country_code'::TEXT, 'EXISTS'::TEXT, 'Constraint already exists'::TEXT;
        WHEN OTHERS THEN
            RETURN QUERY SELECT 'fk_globalgazetteer_country_code'::TEXT, 'ERROR'::TEXT, ('Failed: ' || SQLERRM)::TEXT;
    END;
END
$$ LANGUAGE plpgsql;

-- Function to validate ISO country codes
CREATE OR REPLACE FUNCTION validate_iso_country_codes(
    check_alpha2 BOOLEAN DEFAULT true,
    check_alpha3 BOOLEAN DEFAULT true
) 
RETURNS TABLE(
    validation_type TEXT,
    country_id TEXT,
    country_name TEXT,
    issue_description TEXT,
    severity TEXT
) AS $$
BEGIN
    -- Check for invalid alpha-2 codes
    IF check_alpha2 THEN
        RETURN QUERY
        SELECT 
            'INVALID_ALPHA2'::TEXT as validation_type,
            c.code as country_id,
            c.name as country_name,
            'Alpha-2 code is not 2 characters or contains invalid characters'::TEXT as issue_description,
            'HIGH'::TEXT as severity
        FROM country c
        WHERE c.alpha2 IS NOT NULL 
        AND (LENGTH(c.alpha2) != 2 OR c.alpha2 !~ '^[A-Z]{2}$');
    END IF;
    
    -- Check for invalid alpha-3 codes  
    IF check_alpha3 THEN
        RETURN QUERY
        SELECT 
            'INVALID_ALPHA3'::TEXT as validation_type,
            c.code as country_id,
            c.name as country_name,
            'Alpha-3 code is not 3 characters or contains invalid characters'::TEXT as issue_description,
            'HIGH'::TEXT as severity
        FROM country c
        WHERE c.code IS NOT NULL 
        AND (LENGTH(c.code) != 3 OR c.code !~ '^[A-Z]{3}$');
    END IF;
    
    -- Check for duplicate alpha-2 codes
    RETURN QUERY
    SELECT 
        'DUPLICATE_ALPHA2'::TEXT as validation_type,
        c1.code as country_id,
        c1.name as country_name,
        ('Duplicate alpha-2 code: ' || c1.alpha2 || ' also used by ' || c2.name)::TEXT as issue_description,
        'CRITICAL'::TEXT as severity
    FROM country c1
    JOIN country c2 ON c1.alpha2 = c2.alpha2 AND c1.code != c2.code
    WHERE c1.alpha2 IS NOT NULL;
    
    -- Check for duplicate alpha-3 codes
    RETURN QUERY
    SELECT 
        'DUPLICATE_ALPHA3'::TEXT as validation_type,
        c1.code as country_id,
        c1.name as country_name,
        ('Duplicate alpha-3 code: ' || c1.code || ' also used by ' || c2.name)::TEXT as issue_description,
        'CRITICAL'::TEXT as severity
    FROM country c1
    JOIN country c2 ON c1.code = c2.code AND c1.id != c2.id;
END
$$ LANGUAGE plpgsql;

-- Function to assign continents to countries
CREATE OR REPLACE FUNCTION assign_continents_to_countries()
RETURNS TABLE(
    country_code TEXT,
    country_name TEXT,
    assigned_continent TEXT,
    status TEXT
) AS $$
BEGIN
    -- Add continent column if it doesn't exist
    BEGIN
        EXECUTE 'ALTER TABLE country ADD COLUMN IF NOT EXISTS continent VARCHAR(20)';
    EXCEPTION 
        WHEN OTHERS THEN
            NULL; -- Column might already exist
    END;
    
    -- Update countries with continent assignments based on alpha-2 codes
    UPDATE country SET continent = 
        CASE 
            -- Africa
            WHEN alpha2 IN ('DZ','AO','BJ','BW','BF','BI','CM','CV','CF','TD','KM','CG','CD','CI','DJ','EG','GQ','ER','ET','GA','GM','GH','GN','GW','KE','LS','LR','LY','MG','MW','ML','MR','MU','MA','MZ','NA','NE','NG','RW','ST','SN','SC','SL','SO','ZA','SS','SD','SZ','TZ','TG','TN','UG','ZM','ZW') THEN 'Africa'
            
            -- Asia  
            WHEN alpha2 IN ('AF','AM','AZ','BH','BD','BT','BN','KH','CN','CY','GE','IN','ID','IR','IQ','IL','JP','JO','KZ','KW','KG','LA','LB','MY','MV','MN','MM','NP','KP','OM','PK','PS','PH','QA','SA','SG','KR','LK','SY','TJ','TH','TL','TR','TM','AE','UZ','VN','YE') THEN 'Asia'
            
            -- Europe
            WHEN alpha2 IN ('AL','AD','AT','BY','BE','BA','BG','HR','CZ','DK','EE','FI','FR','DE','GR','HU','IS','IE','IT','XK','LV','LI','LT','LU','MK','MT','MD','MC','ME','NL','NO','PL','PT','RO','RU','SM','RS','SK','SI','ES','SE','CH','UA','GB','VA') THEN 'Europe'
            
            -- North America
            WHEN alpha2 IN ('AG','BS','BB','BZ','CA','CR','CU','DM','DO','SV','GD','GT','HT','HN','JM','MX','NI','PA','KN','LC','VC','TT','US') THEN 'North America'
            
            -- South America  
            WHEN alpha2 IN ('AR','BO','BR','CL','CO','EC','FK','GF','GY','PY','PE','SR','UY','VE') THEN 'South America'
            
            -- Oceania
            WHEN alpha2 IN ('AU','FJ','KI','MH','FM','NR','NZ','PW','PG','WS','SB','TO','TV','VU') THEN 'Oceania'
            
            -- Antarctica
            WHEN alpha2 IN ('AQ') THEN 'Antarctica'
            
            ELSE 'Unknown'
        END
    WHERE continent IS NULL OR continent = '';
    
    -- Return results
    RETURN QUERY
    SELECT 
        c.code as country_code,
        c.name as country_name,
        COALESCE(c.continent, 'Not assigned') as assigned_continent,
        CASE 
            WHEN c.continent IS NOT NULL AND c.continent != '' THEN 'SUCCESS'
            ELSE 'FAILED'
        END as status
    FROM country c
    ORDER BY c.continent, c.name;
END
$$ LANGUAGE plpgsql;

-- Function to calculate boundary population from GlobalGazetteer data
CREATE OR REPLACE FUNCTION calculate_boundary_population(
    target_country_code VARCHAR(3)
) 
RETURNS TABLE(
    country_code TEXT,
    country_name TEXT,
    total_population BIGINT,
    populated_places_count INTEGER,
    major_cities_count INTEGER,
    average_place_size DOUBLE PRECISION,
    calculation_method TEXT
) AS $$
DECLARE
    country_alpha2 VARCHAR(2);
BEGIN
    -- Get alpha-2 code for the country
    SELECT c.alpha2 INTO country_alpha2
    FROM country c
    WHERE c.code = target_country_code;
    
    IF country_alpha2 IS NULL THEN
        RETURN QUERY SELECT 
            target_country_code::TEXT,
            'Country not found'::TEXT,
            0::BIGINT,
            0::INTEGER,
            0::INTEGER,
            0.0::DOUBLE PRECISION,
            'ERROR'::TEXT;
        RETURN;
    END IF;
    
    -- Calculate population from GlobalGazetteer data
    RETURN QUERY
    SELECT 
        target_country_code::TEXT as country_code,
        c.name::TEXT as country_name,
        COALESCE(SUM(g.population), 0)::BIGINT as total_population,
        COUNT(g.*)::INTEGER as populated_places_count,
        COUNT(*) FILTER (WHERE g.population >= 100000)::INTEGER as major_cities_count,
        CASE 
            WHEN COUNT(*) FILTER (WHERE g.population > 0) > 0 THEN
                AVG(g.population) FILTER (WHERE g.population > 0)
            ELSE 0.0
        END::DOUBLE PRECISION as average_place_size,
        'GAZETTEER_AGGREGATION'::TEXT as calculation_method
    FROM country c
    LEFT JOIN datasets_globalgazetteer g ON g.country_code = c.alpha2
    WHERE c.code = target_country_code
    AND (g.population IS NULL OR g.population > 0)
    GROUP BY c.code, c.name;
END
$$ LANGUAGE plpgsql;

-- Function to standardize country names using consistent mapping and leveraging standardise_gazetteer_name
CREATE OR REPLACE FUNCTION standardize_country_names(
    dry_run BOOLEAN DEFAULT TRUE,
    confidence_threshold DOUBLE PRECISION DEFAULT 0.8
)
RETURNS TABLE(
    country_code TEXT,
    original_name TEXT,
    standardized_name TEXT,
    change_confidence DOUBLE PRECISION,
    operation_status TEXT,
    change_log TEXT
) AS $$
DECLARE
    country_record RECORD;
    standardized_name_result TEXT;
    change_applied BOOLEAN := FALSE;
    gazetteer_name_match TEXT;
BEGIN
    FOR country_record IN
        SELECT c.code, c.name, c.alpha2
        FROM country c
        WHERE c.name IS NOT NULL
    LOOP
        -- Use standardise_gazetteer_name for basic standardisation
        standardized_name_result := standardise_gazetteer_name(country_record.name, 2);
        
        -- Check for gazetteer name matches to improve confidence
        SELECT g.country INTO gazetteer_name_match
        FROM datasets_globalgazetteer g
        WHERE g.country_code = country_record.alpha2
        AND g.country IS NOT NULL
        GROUP BY g.country
        ORDER BY COUNT(*) DESC
        LIMIT 1;
        
        -- Use gazetteer match if it has high confidence
        IF gazetteer_name_match IS NOT NULL AND 
           standardise_gazetteer_name(gazetteer_name_match, 2) != standardized_name_result THEN
            standardized_name_result := gazetteer_name_match;
        END IF;
        
        -- Calculate confidence score
        DECLARE
            name_similarity DOUBLE PRECISION;
            confidence_score DOUBLE PRECISION;
        BEGIN
            -- Simple similarity based on length and character differences
            name_similarity := 1.0 - (LENGTH(standardized_name_result) - LENGTH(country_record.name))::DOUBLE PRECISION / 
                              GREATEST(LENGTH(standardized_name_result), LENGTH(country_record.name));
            confidence_score := GREATEST(0.0, LEAST(1.0, name_similarity + 
                                CASE WHEN gazetteer_name_match IS NOT NULL THEN 0.3 ELSE 0.0 END));
            
            -- Apply changes if not dry run and confidence is high enough
            IF NOT dry_run AND confidence_score >= confidence_threshold AND 
               standardized_name_result != country_record.name THEN
                UPDATE country 
                SET name = standardized_name_result
                WHERE code = country_record.code;
                change_applied := TRUE;
            END IF;
            
            RETURN QUERY SELECT 
                country_record.code::TEXT,
                country_record.name::TEXT,
                standardized_name_result::TEXT,
                confidence_score,
                CASE 
                    WHEN dry_run THEN 'DRY_RUN'
                    WHEN change_applied THEN 'APPLIED'
                    WHEN confidence_score < confidence_threshold THEN 'LOW_CONFIDENCE'
                    ELSE 'NO_CHANGE_NEEDED'
                END::TEXT,
                format('Confidence: %.2f, Gazetteer match: %s', 
                       confidence_score, COALESCE(gazetteer_name_match, 'None'))::TEXT;
        END;
    END LOOP;
END
$$ LANGUAGE plpgsql;

-- Function to populate country boundaries from boundary source tables
CREATE OR REPLACE FUNCTION populate_country_boundaries(
    source_table TEXT DEFAULT 'administrative_boundaries',
    boundary_source_description TEXT DEFAULT 'Natural Earth',
    dry_run BOOLEAN DEFAULT TRUE
)
RETURNS TABLE(
    country_code TEXT,
    country_name TEXT,
    boundary_status TEXT,
    bbox_status TEXT,
    operation_details TEXT
) AS $$
DECLARE
    country_record RECORD;
    boundary_geom GEOMETRY;
    boundary_bbox GEOMETRY;
    sql_command TEXT;
    boundaries_updated INTEGER := 0;
    boundaries_failed INTEGER := 0;
BEGIN
    -- Check if source table exists
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.tables 
        WHERE table_name = source_table
    ) THEN
        RETURN QUERY SELECT 
            'N/A'::TEXT,
            'N/A'::TEXT,
            'ERROR'::TEXT,
            'ERROR'::TEXT,
            ('Source table not found: ' || source_table)::TEXT;
        RETURN;
    END IF;
    
    -- Process each country
    FOR country_record IN
        SELECT c.code, c.name, c.alpha2, c.alpha3
        FROM country c
    LOOP
        BEGIN
            -- Try to find boundary by various ISO codes and name matching
            sql_command := format(
                'SELECT geometry FROM %I WHERE 
                 UPPER(iso_a2) = UPPER($1) OR 
                 UPPER(iso_a3) = UPPER($2) OR 
                 UPPER(name) = UPPER($3) OR 
                 UPPER(name_en) = UPPER($3)
                 LIMIT 1',
                source_table
            );
            
            EXECUTE sql_command INTO boundary_geom
            USING country_record.alpha2, country_record.code, country_record.name;
            
            IF boundary_geom IS NOT NULL THEN
                -- Calculate bounding box
                boundary_bbox := ST_Envelope(boundary_geom);
                
                -- Apply updates if not dry run
                IF NOT dry_run THEN
                    -- Update country table with geometry and bbox (assuming these columns exist or can be added)
                    BEGIN
                        UPDATE country 
                        SET geom = boundary_geom,
                            bbox = boundary_bbox
                        WHERE code = country_record.code;
                        boundaries_updated := boundaries_updated + 1;
                    EXCEPTION
                        WHEN OTHERS THEN
                            -- If columns don't exist, log but continue
                            boundaries_failed := boundaries_failed + 1;
                    END;
                END IF;
                
                RETURN QUERY SELECT 
                    country_record.code::TEXT,
                    country_record.name::TEXT,
                    CASE 
                        WHEN dry_run THEN 'DRY_RUN_MATCH'
                        WHEN boundaries_failed > 0 THEN 'SCHEMA_ERROR'
                        ELSE 'UPDATED'
                    END::TEXT,
                    CASE 
                        WHEN boundary_bbox IS NOT NULL THEN 'CALCULATED'
                        ELSE 'FAILED'
                    END::TEXT,
                    format('Source: %s, Area: %.2f km²', 
                           boundary_source_description,
                           ST_Area(ST_Transform(boundary_geom, 3857)) / 1000000.0)::TEXT;
            ELSE
                RETURN QUERY SELECT 
                    country_record.code::TEXT,
                    country_record.name::TEXT,
                    'NO_MATCH'::TEXT,
                    'NO_BOUNDARY'::TEXT,
                    ('No boundary found in ' || source_table)::TEXT;
            END IF;
            
        EXCEPTION
            WHEN OTHERS THEN
                RETURN QUERY SELECT 
                    country_record.code::TEXT,
                    country_record.name::TEXT,
                    'ERROR'::TEXT,
                    'ERROR'::TEXT,
                    ('Boundary processing failed: ' || SQLERRM)::TEXT;
        END;
    END LOOP;
    
    -- Summary
    RETURN QUERY SELECT 
        'SUMMARY'::TEXT,
        format('%s boundaries processed', boundaries_updated + boundaries_failed)::TEXT,
        format('Updated: %s, Failed: %s', boundaries_updated, boundaries_failed)::TEXT,
        CASE 
            WHEN dry_run THEN 'DRY_RUN_COMPLETE'
            ELSE 'OPERATION_COMPLETE'
        END::TEXT,
        format('Source: %s, Total countries processed', boundary_source_description)::TEXT;
END
$$ LANGUAGE plpgsql;

-- Function to rollback the last country sync operation
CREATE OR REPLACE FUNCTION rollback_last_country_sync(
    dry_run BOOLEAN DEFAULT TRUE,
    rollback_to_timestamp TIMESTAMP DEFAULT NULL
)
RETURNS TABLE(
    operation_step TEXT,
    affected_records INTEGER,
    rollback_status TEXT,
    operation_details TEXT
) AS $$
DECLARE
    sync_timestamp TIMESTAMP;
    countries_affected INTEGER := 0;
    relationships_affected INTEGER := 0;
    backup_exists BOOLEAN := FALSE;
BEGIN
    -- Determine rollback timestamp (use provided or default to 1 hour ago)
    sync_timestamp := COALESCE(rollback_to_timestamp, CURRENT_TIMESTAMP - INTERVAL '1 hour');
    
    -- Check if we have backup data (would be created by sync operations)
    SELECT EXISTS (
        SELECT 1 FROM information_schema.tables 
        WHERE table_name = 'country_sync_backup'
    ) INTO backup_exists;
    
    -- Safety check
    IF NOT dry_run AND NOT backup_exists THEN
        RETURN QUERY SELECT 
            'SAFETY_CHECK'::TEXT,
            0,
            'BLOCKED'::TEXT,
            'No backup table found. Cannot safely rollback country sync.'::TEXT;
        RETURN;
    END IF;
    
    -- Step 1: Rollback country table changes
    BEGIN
        IF backup_exists THEN
            IF NOT dry_run THEN
                -- Restore country records from backup
                UPDATE country 
                SET name = backup.name,
                    geom = backup.geom,
                    bbox = backup.bbox
                FROM country_sync_backup backup
                WHERE country.code = backup.code
                AND backup.backup_timestamp <= sync_timestamp;
                GET DIAGNOSTICS countries_affected = ROW_COUNT;
            ELSE
                -- Count what would be affected
                SELECT COUNT(*) INTO countries_affected
                FROM country_sync_backup backup
                WHERE backup.backup_timestamp <= sync_timestamp;
            END IF;
            
            RETURN QUERY SELECT 
                'RESTORE_COUNTRIES'::TEXT,
                countries_affected,
                CASE 
                    WHEN dry_run THEN 'DRY_RUN'
                    ELSE 'SUCCESS'
                END::TEXT,
                format('Country records restored from backup created before %s', sync_timestamp)::TEXT;
        ELSE
            RETURN QUERY SELECT 
                'RESTORE_COUNTRIES'::TEXT,
                0,
                'SKIPPED'::TEXT,
                'No country backup table available'::TEXT;
        END IF;
    EXCEPTION
        WHEN OTHERS THEN
            RETURN QUERY SELECT 
                'RESTORE_COUNTRIES'::TEXT,
                0,
                'ERROR'::TEXT,
                ('Country restoration failed: ' || SQLERRM)::TEXT;
    END;
    
    -- Step 2: Rollback dataset-country relationships created by sync
    BEGIN
        IF NOT dry_run THEN
            -- Remove dataset-country relationships created after sync timestamp
            DELETE FROM dataset_country 
            WHERE created_at > sync_timestamp
            OR updated_at > sync_timestamp;
            GET DIAGNOSTICS relationships_affected = ROW_COUNT;
        ELSE
            -- Count what would be affected
            SELECT COUNT(*) INTO relationships_affected
            FROM dataset_country 
            WHERE created_at > sync_timestamp
            OR updated_at > sync_timestamp;
        END IF;
        
        RETURN QUERY SELECT 
            'REMOVE_SYNC_RELATIONSHIPS'::TEXT,
            relationships_affected,
            CASE 
                WHEN dry_run THEN 'DRY_RUN'
                ELSE 'SUCCESS'
            END::TEXT,
            format('Dataset-country relationships created after %s', sync_timestamp)::TEXT;
    EXCEPTION
        WHEN OTHERS THEN
            RETURN QUERY SELECT 
                'REMOVE_SYNC_RELATIONSHIPS'::TEXT,
                0,
                'ERROR'::TEXT,
                ('Relationship rollback failed: ' || SQLERRM)::TEXT;
    END;
    
    -- Step 3: Clean up materialized views affected by rollback
    IF NOT dry_run THEN
        BEGIN
            REFRESH MATERIALIZED VIEW datasets_near_cities;
            RETURN QUERY SELECT 
                'REFRESH_VIEWS'::TEXT,
                1,
                'SUCCESS'::TEXT,
                'Materialized views refreshed after rollback'::TEXT;
        EXCEPTION
            WHEN OTHERS THEN
                RETURN QUERY SELECT 
                    'REFRESH_VIEWS'::TEXT,
                    0,
                    'WARNING'::TEXT,
                    ('View refresh failed: ' || SQLERRM)::TEXT;
        END;
    ELSE
        RETURN QUERY SELECT 
            'REFRESH_VIEWS'::TEXT,
            1,
            'DRY_RUN'::TEXT,
            'Would refresh materialized views after rollback'::TEXT;
    END IF;
    
    -- Summary
    RETURN QUERY SELECT 
        'ROLLBACK_SUMMARY'::TEXT,
        countries_affected + relationships_affected,
        CASE 
            WHEN dry_run THEN 'DRY_RUN_COMPLETE'
            ELSE 'ROLLBACK_COMPLETE'
        END::TEXT,
        format('Rollback to %s: %s countries, %s relationships', 
               sync_timestamp, countries_affected, relationships_affected)::TEXT;
END
$$ LANGUAGE plpgsql;