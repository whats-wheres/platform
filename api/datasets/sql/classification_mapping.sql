-- Classification mapping functions for converting ArrayField vocabularies to normalized M:N relationships
-- Handles ISO 19115 topic categories, INSPIRE themes, semantic themes, and keyword processing

-- Function to map topic categories to ISO 19115 classifications
CREATE OR REPLACE FUNCTION map_topic_categories_to_classifications(
    topic_categories TEXT[],
    dataset_id UUID
) 
RETURNS INTEGER AS $$
DECLARE
    category TEXT;
    classification_id INTEGER;
    mappings_created INTEGER := 0;
    confidence_score DOUBLE PRECISION := 0.9; -- High confidence for ISO mappings
BEGIN
    -- Process each topic category
    FOREACH category IN ARRAY topic_categories
    LOOP
        -- Find or create classification for topic category
        SELECT id INTO classification_id
        FROM classification 
        WHERE scheme = 'iso19115' 
        AND code = category;
        
        IF classification_id IS NULL THEN
            -- Create new classification entry
            INSERT INTO classification (
                scheme, 
                code, 
                label, 
                description,
                is_active
            ) VALUES (
                'iso19115',
                category,
                CASE 
                    -- Map common topic category codes to readable names
                    WHEN category = 'boundaries' THEN 'Boundaries'
                    WHEN category = 'climatologyMeteorologyAtmosphere' THEN 'Climatology/Meteorology/Atmosphere'
                    WHEN category = 'economy' THEN 'Economy'
                    WHEN category = 'elevation' THEN 'Elevation'
                    WHEN category = 'environment' THEN 'Environment'
                    WHEN category = 'farming' THEN 'Farming'
                    WHEN category = 'geoscientificInformation' THEN 'Geoscientific Information'
                    WHEN category = 'health' THEN 'Health'
                    WHEN category = 'imageryBaseMapsEarthCover' THEN 'Imagery/Base Maps/Earth Cover'
                    WHEN category = 'intelligenceMilitary' THEN 'Intelligence/Military'
                    WHEN category = 'inlandWaters' THEN 'Inland Waters'
                    WHEN category = 'location' THEN 'Location'
                    WHEN category = 'oceans' THEN 'Oceans'
                    WHEN category = 'planningCadastre' THEN 'Planning/Cadastre'
                    WHEN category = 'society' THEN 'Society'
                    WHEN category = 'structure' THEN 'Structure'
                    WHEN category = 'transportation' THEN 'Transportation'
                    WHEN category = 'utilitiesCommunication' THEN 'Utilities/Communication'
                    ELSE INITCAP(REPLACE(category, '_', ' '))
                END,
                'ISO 19115 Topic Category: ' || category,
                TRUE
            ) RETURNING id INTO classification_id;
        END IF;
        
        -- Create dataset-classification relationship
        INSERT INTO dataset_classification (dataset_id, classification_id, confidence)
        VALUES (dataset_id, classification_id, confidence_score)
        ON CONFLICT (dataset_id, classification_id) DO UPDATE SET
            confidence = GREATEST(EXCLUDED.confidence, dataset_classification.confidence);
            
        mappings_created := mappings_created + 1;
    END LOOP;
    
    RETURN mappings_created;
END
$$ LANGUAGE plpgsql;

-- Function to map INSPIRE themes to classifications
CREATE OR REPLACE FUNCTION map_inspire_themes_to_classifications(
    inspire_themes TEXT[],
    dataset_id UUID
) 
RETURNS INTEGER AS $$
DECLARE
    theme TEXT;
    classification_id INTEGER;
    mappings_created INTEGER := 0;
    confidence_score DOUBLE PRECISION := 0.95; -- Very high confidence for INSPIRE mappings
BEGIN
    -- Process each INSPIRE theme
    FOREACH theme IN ARRAY inspire_themes
    LOOP
        -- Find or create classification for INSPIRE theme
        SELECT id INTO classification_id
        FROM classification 
        WHERE scheme = 'inspire' 
        AND code = theme;
        
        IF classification_id IS NULL THEN
            -- Create new classification entry
            INSERT INTO classification (
                scheme, 
                code, 
                label, 
                description,
                is_active
            ) VALUES (
                'inspire',
                theme,
                CASE 
                    -- Map common INSPIRE theme codes to readable names
                    WHEN theme = 'Administrative units' THEN 'Administrative Units'
                    WHEN theme = 'Addresses' THEN 'Addresses'
                    WHEN theme = 'Agricultural and aquaculture facilities' THEN 'Agricultural and Aquaculture Facilities'
                    WHEN theme = 'Area management/restriction/regulation zones and reporting units' THEN 'Protected Sites'
                    WHEN theme = 'Atmospheric conditions' THEN 'Atmospheric Conditions'
                    WHEN theme = 'Bio-geographical regions' THEN 'Bio-geographical Regions'
                    WHEN theme = 'Buildings' THEN 'Buildings'
                    WHEN theme = 'Cadastral parcels' THEN 'Cadastral Parcels'
                    WHEN theme = 'Coordinate reference systems' THEN 'Coordinate Reference Systems'
                    WHEN theme = 'Elevation' THEN 'Elevation'
                    WHEN theme = 'Energy resources' THEN 'Energy Resources'
                    WHEN theme = 'Environmental monitoring facilities' THEN 'Environmental Monitoring Facilities'
                    WHEN theme = 'Geographical grid systems' THEN 'Geographical Grid Systems'
                    WHEN theme = 'Geographical names' THEN 'Geographical Names'
                    WHEN theme = 'Geology' THEN 'Geology'
                    WHEN theme = 'Habitats and biotopes' THEN 'Habitats and Biotopes'
                    WHEN theme = 'Human health and safety' THEN 'Human Health and Safety'
                    WHEN theme = 'Hydrography' THEN 'Hydrography'
                    WHEN theme = 'Land cover' THEN 'Land Cover'
                    WHEN theme = 'Land use' THEN 'Land Use'
                    WHEN theme = 'Meteorological geographical features' THEN 'Meteorological Geographical Features'
                    WHEN theme = 'Mineral resources' THEN 'Mineral Resources'
                    WHEN theme = 'Natural risk zones' THEN 'Natural Risk Zones'
                    WHEN theme = 'Oceanographic geographical features' THEN 'Oceanographic Geographical Features'
                    WHEN theme = 'Orthoimagery' THEN 'Orthoimagery'
                    WHEN theme = 'Population distribution and demography' THEN 'Population Distribution'
                    WHEN theme = 'Production and industrial facilities' THEN 'Production and Industrial Facilities'
                    WHEN theme = 'Sea regions' THEN 'Sea Regions'
                    WHEN theme = 'Soil' THEN 'Soil'
                    WHEN theme = 'Species distribution' THEN 'Species Distribution'
                    WHEN theme = 'Statistical units' THEN 'Statistical Units'
                    WHEN theme = 'Transport networks' THEN 'Transport Networks'
                    WHEN theme = 'Utility and governmental services' THEN 'Utility and Government Services'
                    ELSE INITCAP(theme)
                END,
                'INSPIRE Theme: ' || theme,
                TRUE
            ) RETURNING id INTO classification_id;
        END IF;
        
        -- Create dataset-classification relationship
        INSERT INTO dataset_classification (dataset_id, classification_id, confidence)
        VALUES (dataset_id, classification_id, confidence_score)
        ON CONFLICT (dataset_id, classification_id) DO UPDATE SET
            confidence = GREATEST(EXCLUDED.confidence, dataset_classification.confidence);
            
        mappings_created := mappings_created + 1;
    END LOOP;
    
    RETURN mappings_created;
END
$$ LANGUAGE plpgsql;

-- Function to map semantic themes to classifications
CREATE OR REPLACE FUNCTION map_semantic_themes_to_classifications(
    themes TEXT[],
    dataset_id UUID
) 
RETURNS INTEGER AS $$
DECLARE
    theme TEXT;
    classification_id INTEGER;
    mappings_created INTEGER := 0;
    confidence_score DOUBLE PRECISION := 0.7; -- Medium confidence for semantic themes
BEGIN
    -- Process each semantic theme
    FOREACH theme IN ARRAY themes
    LOOP
        -- Clean and normalise theme
        theme := TRIM(LOWER(theme));
        
        -- Skip empty or very short themes
        CONTINUE WHEN theme IS NULL OR LENGTH(theme) < 3;
        
        -- Find or create classification for semantic theme
        SELECT id INTO classification_id
        FROM classification 
        WHERE scheme = 'theme' 
        AND LOWER(code) = theme;
        
        IF classification_id IS NULL THEN
            -- Create new classification entry
            INSERT INTO classification (
                scheme, 
                code, 
                label, 
                description,
                is_active
            ) VALUES (
                'theme',
                theme,
                INITCAP(REPLACE(theme, '_', ' ')),
                'Semantic theme classification: ' || theme,
                TRUE
            ) RETURNING id INTO classification_id;
        END IF;
        
        -- Create dataset-classification relationship
        INSERT INTO dataset_classification (dataset_id, classification_id, confidence)
        VALUES (dataset_id, classification_id, confidence_score)
        ON CONFLICT (dataset_id, classification_id) DO UPDATE SET
            confidence = GREATEST(EXCLUDED.confidence, dataset_classification.confidence);
            
        mappings_created := mappings_created + 1;
    END LOOP;
    
    RETURN mappings_created;
END
$$ LANGUAGE plpgsql;

-- Function to process keywords and create tag-type classifications
CREATE OR REPLACE FUNCTION process_keywords_to_classifications(
    keywords TEXT[],
    dataset_id UUID
) 
RETURNS INTEGER AS $$
DECLARE
    keyword TEXT;
    classification_id INTEGER;
    mappings_created INTEGER := 0;
    confidence_score DOUBLE PRECISION := 0.5; -- Lower confidence for keyword-derived tags
    clean_keyword TEXT;
BEGIN
    -- Process each keyword
    FOREACH keyword IN ARRAY keywords
    LOOP
        -- Clean and normalise keyword
        clean_keyword := TRIM(LOWER(keyword));
        
        -- Skip empty, very short, or common stop words
        CONTINUE WHEN clean_keyword IS NULL 
            OR LENGTH(clean_keyword) < 3
            OR clean_keyword IN ('data', 'dataset', 'information', 'service', 'map', 'layer', 'gis');
        
        -- Find or create classification for keyword tag
        SELECT id INTO classification_id
        FROM classification 
        WHERE scheme = 'tag' 
        AND LOWER(code) = clean_keyword;
        
        IF classification_id IS NULL THEN
            -- Create new classification entry
            INSERT INTO classification (
                scheme, 
                code, 
                label, 
                description,
                is_active
            ) VALUES (
                'tag',
                clean_keyword,
                INITCAP(REPLACE(clean_keyword, '_', ' ')),
                'Keyword-derived tag: ' || clean_keyword,
                TRUE
            ) RETURNING id INTO classification_id;
        END IF;
        
        -- Create dataset-classification relationship
        INSERT INTO dataset_classification (dataset_id, classification_id, confidence)
        VALUES (dataset_id, classification_id, confidence_score)
        ON CONFLICT (dataset_id, classification_id) DO UPDATE SET
            confidence = GREATEST(EXCLUDED.confidence, dataset_classification.confidence);
            
        mappings_created := mappings_created + 1;
    END LOOP;
    
    RETURN mappings_created;
END
$$ LANGUAGE plpgsql;

-- Comprehensive function to process all classification types for a dataset
CREATE OR REPLACE FUNCTION process_dataset_classifications(
    dataset_record RECORD
) 
RETURNS TABLE(
    classification_type VARCHAR(20),
    mappings_created INTEGER
) AS $$
DECLARE
    topic_count INTEGER := 0;
    inspire_count INTEGER := 0;
    theme_count INTEGER := 0;
    keyword_count INTEGER := 0;
BEGIN
    -- Process topic categories
    IF dataset_record.topic_categories IS NOT NULL AND array_length(dataset_record.topic_categories, 1) > 0 THEN
        SELECT map_topic_categories_to_classifications(dataset_record.topic_categories, (SELECT d.id FROM dataset d WHERE d.external_id = dataset_record.id::TEXT)) INTO topic_count;
    END IF;
    
    -- Process INSPIRE themes
    IF dataset_record.inspire_themes IS NOT NULL AND array_length(dataset_record.inspire_themes, 1) > 0 THEN
        SELECT map_inspire_themes_to_classifications(dataset_record.inspire_themes, (SELECT d.id FROM dataset d WHERE d.external_id = dataset_record.id::TEXT)) INTO inspire_count;
    END IF;
    
    -- Process semantic themes
    IF dataset_record.themes IS NOT NULL AND array_length(dataset_record.themes, 1) > 0 THEN
        SELECT map_semantic_themes_to_classifications(dataset_record.themes, (SELECT d.id FROM dataset d WHERE d.external_id = dataset_record.id::TEXT)) INTO theme_count;
    END IF;
    
    -- Process keywords
    IF dataset_record.keywords IS NOT NULL AND array_length(dataset_record.keywords, 1) > 0 THEN
        SELECT process_keywords_to_classifications(dataset_record.keywords, (SELECT d.id FROM dataset d WHERE d.external_id = dataset_record.id::TEXT)) INTO keyword_count;
    END IF;
    
    -- Return results
    RETURN QUERY VALUES 
        ('topic_categories'::VARCHAR(20), topic_count),
        ('inspire_themes'::VARCHAR(20), inspire_count),
        ('semantic_themes'::VARCHAR(20), theme_count),
        ('keywords'::VARCHAR(20), keyword_count);
END
$$ LANGUAGE plpgsql;

-- Batch processing function for classification migration
CREATE OR REPLACE FUNCTION migrate_classifications_batch(
    batch_size INTEGER DEFAULT 1000,
    offset_value INTEGER DEFAULT 0
) 
RETURNS TABLE(
    datasets_processed INTEGER,
    total_classifications_created INTEGER,
    topic_categories_created INTEGER,
    inspire_themes_created INTEGER,
    semantic_themes_created INTEGER,
    keywords_created INTEGER,
    errors_encountered INTEGER
) AS $$
DECLARE
    dataset_record RECORD;
    classification_record RECORD;
    datasets_count INTEGER := 0;
    total_count INTEGER := 0;
    topic_count INTEGER := 0;
    inspire_count INTEGER := 0;
    theme_count INTEGER := 0;
    keyword_count INTEGER := 0;
    errors_count INTEGER := 0;
BEGIN
    -- Process datasets in batch
    FOR dataset_record IN 
        SELECT 
            id, 
            topic_categories, 
            inspire_themes, 
            themes, 
            keywords
        FROM datasets_dataset
        WHERE (
            topic_categories IS NOT NULL AND array_length(topic_categories, 1) > 0
        ) OR (
            inspire_themes IS NOT NULL AND array_length(inspire_themes, 1) > 0
        ) OR (
            themes IS NOT NULL AND array_length(themes, 1) > 0
        ) OR (
            keywords IS NOT NULL AND array_length(keywords, 1) > 0
        )
        ORDER BY id
        LIMIT batch_size OFFSET offset_value
    LOOP
        BEGIN
            datasets_count := datasets_count + 1;
            
            -- Process all classification types for this dataset
            FOR classification_record IN 
                SELECT * FROM process_dataset_classifications(dataset_record)
            LOOP
                total_count := total_count + classification_record.mappings_created;
                
                -- Aggregate counts by type
                CASE classification_record.classification_type
                    WHEN 'topic_categories' THEN topic_count := topic_count + classification_record.mappings_created;
                    WHEN 'inspire_themes' THEN inspire_count := inspire_count + classification_record.mappings_created;
                    WHEN 'semantic_themes' THEN theme_count := theme_count + classification_record.mappings_created;
                    WHEN 'keywords' THEN keyword_count := keyword_count + classification_record.mappings_created;
                END CASE;
            END LOOP;
            
        EXCEPTION
            WHEN OTHERS THEN
                errors_count := errors_count + 1;
                -- Log error details (safely handle missing log table)
                BEGIN
                    INSERT INTO processing_log (operation, dataset_id, message, created_at)
                    VALUES ('classification_migration_error', dataset_record.id::TEXT, SQLERRM, NOW());
                EXCEPTION
                    WHEN undefined_table THEN
                        RAISE NOTICE 'classification_migration_error: % (dataset_id=%)', SQLERRM, dataset_record.id;
                END;
        END;
    END LOOP;
    
    -- Return statistics
    RETURN QUERY
    SELECT 
        datasets_count, 
        total_count, 
        topic_count, 
        inspire_count, 
        theme_count, 
        keyword_count, 
        errors_count;
END
$$ LANGUAGE plpgsql;

-- Function to validate classification mappings
CREATE OR REPLACE FUNCTION validate_classification_mappings(dataset_id UUID)
RETURNS TABLE(
    classification_type VARCHAR(20),
    original_array_count INTEGER,
    mapped_count INTEGER,
    mapping_coverage DOUBLE PRECISION,
    validation_status VARCHAR(10)
) AS $$
DECLARE
    dataset_record RECORD;
    topic_array_count INTEGER := 0;
    topic_mapped_count INTEGER := 0;
    inspire_array_count INTEGER := 0;
    inspire_mapped_count INTEGER := 0;
    theme_array_count INTEGER := 0;
    theme_mapped_count INTEGER := 0;
    keyword_array_count INTEGER := 0;
    keyword_mapped_count INTEGER := 0;
BEGIN
    -- Get original dataset with arrays
    SELECT 
        topic_categories, 
        inspire_themes, 
        themes, 
        keywords
    INTO dataset_record
    FROM datasets_dataset
    WHERE id = (SELECT external_id FROM dataset WHERE id = dataset_id)::INTEGER;
    
    -- Count original arrays
    topic_array_count := COALESCE(array_length(dataset_record.topic_categories, 1), 0);
    inspire_array_count := COALESCE(array_length(dataset_record.inspire_themes, 1), 0);
    theme_array_count := COALESCE(array_length(dataset_record.themes, 1), 0);
    keyword_array_count := COALESCE(array_length(dataset_record.keywords, 1), 0);
    
    -- Count mapped classifications
    SELECT COUNT(*) INTO topic_mapped_count
    FROM dataset_classification dc
    JOIN classification c ON dc.classification_id = c.id
    WHERE dc.dataset_id = dataset_id AND c.scheme = 'iso19115';
    
    SELECT COUNT(*) INTO inspire_mapped_count
    FROM dataset_classification dc
    JOIN classification c ON dc.classification_id = c.id
    WHERE dc.dataset_id = dataset_id AND c.scheme = 'inspire';
    
    SELECT COUNT(*) INTO theme_mapped_count
    FROM dataset_classification dc
    JOIN classification c ON dc.classification_id = c.id
    WHERE dc.dataset_id = dataset_id AND c.scheme = 'theme';
    
    SELECT COUNT(*) INTO keyword_mapped_count
    FROM dataset_classification dc
    JOIN classification c ON dc.classification_id = c.id
    WHERE dc.dataset_id = dataset_id AND c.scheme = 'tag';
    
    -- Return validation results
    RETURN QUERY VALUES 
        ('topic_categories'::VARCHAR(20), topic_array_count, topic_mapped_count, 
         CASE WHEN topic_array_count > 0 THEN topic_mapped_count::DOUBLE PRECISION / topic_array_count * 100 ELSE 0 END,
         CASE WHEN topic_array_count = topic_mapped_count THEN 'PASS'::VARCHAR(10) ELSE 'REVIEW'::VARCHAR(10) END),
        ('inspire_themes'::VARCHAR(20), inspire_array_count, inspire_mapped_count,
         CASE WHEN inspire_array_count > 0 THEN inspire_mapped_count::DOUBLE PRECISION / inspire_array_count * 100 ELSE 0 END,
         CASE WHEN inspire_array_count = inspire_mapped_count THEN 'PASS'::VARCHAR(10) ELSE 'REVIEW'::VARCHAR(10) END),
        ('semantic_themes'::VARCHAR(20), theme_array_count, theme_mapped_count,
         CASE WHEN theme_array_count > 0 THEN theme_mapped_count::DOUBLE PRECISION / theme_array_count * 100 ELSE 0 END,
         CASE WHEN theme_array_count = theme_mapped_count THEN 'PASS'::VARCHAR(10) ELSE 'REVIEW'::VARCHAR(10) END),
        ('keywords'::VARCHAR(20), keyword_array_count, keyword_mapped_count,
         CASE WHEN keyword_array_count > 0 THEN keyword_mapped_count::DOUBLE PRECISION / keyword_array_count * 100 ELSE 0 END,
         CASE WHEN keyword_mapped_count >= LEAST(keyword_array_count, 10) THEN 'PASS'::VARCHAR(10) ELSE 'REVIEW'::VARCHAR(10) END);
END
$$ LANGUAGE plpgsql;

-- Function to get classification statistics
CREATE OR REPLACE FUNCTION get_classification_statistics()
RETURNS TABLE(
    classification_type VARCHAR(20),
    unique_classifications INTEGER,
    total_dataset_relationships INTEGER,
    avg_classifications_per_dataset DOUBLE PRECISION,
    most_common_classification TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        c.scheme::VARCHAR(20) as classification_type,
        COUNT(DISTINCT c.id)::INTEGER as unique_classifications,
        COUNT(dc.id)::INTEGER as total_dataset_relationships,
        CASE 
            WHEN COUNT(DISTINCT dc.dataset_id) > 0 
            THEN COUNT(dc.id)::DOUBLE PRECISION / COUNT(DISTINCT dc.dataset_id)
            ELSE 0.0 
        END as avg_classifications_per_dataset,
        (
            SELECT c2.label 
            FROM classification c2 
            JOIN dataset_classification dc2 ON c2.id = dc2.classification_id 
            WHERE c2.scheme = c.scheme 
            GROUP BY c2.id, c2.label 
            ORDER BY COUNT(*) DESC 
            LIMIT 1
        ) as most_common_classification
    FROM classification c
    LEFT JOIN dataset_classification dc ON c.id = dc.classification_id
    GROUP BY c.scheme
    ORDER BY c.scheme;
END
$$ LANGUAGE plpgsql;

-- Create indexes for optimal classification query performance
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_classification_scheme_code 
ON classification (scheme, code);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_classification_confidence 
ON dataset_classification (confidence DESC) 
WHERE confidence > 0.5;

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_classification_scheme 
ON classification (scheme);

-- Create view for classification overview
CREATE OR REPLACE VIEW classification_overview AS
SELECT 
    'Classification Statistics' as metric_name,
    jsonb_build_object(
        'total_classifications', (SELECT COUNT(*) FROM classification),
        'total_dataset_relationships', (SELECT COUNT(*) FROM dataset_classification),
        'by_type', (
            SELECT jsonb_object_agg(
                classification_type, 
                jsonb_build_object(
                    'unique_count', unique_classifications,
                    'relationship_count', total_dataset_relationships,
                    'avg_per_dataset', avg_classifications_per_dataset
                )
            )
            FROM get_classification_statistics()
        )
    ) as metrics;