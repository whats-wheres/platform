-- Classification reference data for the normalized schema
-- Unified taxonomy system replacing the various ArrayFields with controlled vocabularies

-- Insert ISO 19115 Topic Categories
INSERT INTO classification (code, label, scheme, description, is_active) VALUES 
-- ISO 19115 Topic Categories (mandatory for geospatial metadata)
('farming', 'Farming', 'iso19115', 'Rearing of animals and/or cultivation of plants for food, feed, fibre, fuel and other purposes', true),
('biota', 'Biota', 'iso19115', 'Flora and/or fauna in natural environment; includes ecological studies, environmental impact assessments', true),
('boundaries', 'Boundaries', 'iso19115', 'Legal land descriptions including political and administrative boundaries', true),
('climatologyMeteorologyAtmosphere', 'Climatology/Meteorology/Atmosphere', 'iso19115', 'Processes and phenomena of the atmosphere including weather, climate, atmospheric conditions', true),
('economy', 'Economy', 'iso19115', 'Economic activities, conditions and employment including production, labour, revenue, commerce', true),
('elevation', 'Elevation', 'iso19115', 'Height above or below seal level including bathymetry, digital elevation models, slope', true),
('environment', 'Environment', 'iso19115', 'Environmental resources, protection and conservation including pollution, waste storage, environmental impact', true),
('geoscientificInformation', 'Geoscientific Information', 'iso19115', 'Information pertaining to earth sciences including geophysical features, geology, minerals, earthquakes', true),
('health', 'Health', 'iso19115', 'Health, health services, human ecology, and safety including disease, health factors, hygiene, mental health', true),
('imageryBaseMapsEarthCover', 'Imagery/Base Maps/Earth Cover', 'iso19115', 'Base maps including land cover, topographic maps, imagery, unclassified images, annotations', true),
('intelligenceMilitary', 'Intelligence/Military', 'iso19115', 'Military bases, structures, activities including strategic military installations and operations', true),
('inlandWaters', 'Inland Waters', 'iso19115', 'Inland water features, drainage systems and their characteristics including rivers, glaciers, lakes', true),
('location', 'Location', 'iso19115', 'Positional information and services including addresses, geodetic networks, control points, postal zones', true),
('oceans', 'Oceans', 'iso19115', 'Features and characteristics of salt water bodies including tides, tsunamis, coastal information', true),
('planningCadastre', 'Planning/Cadastre', 'iso19115', 'Information used for appropriate actions for future use of the land including land use maps, zoning maps', true),
('society', 'Society', 'iso19115', 'Characteristics of society and cultures including settlements, anthropology, archaeology, education', true),
('structure', 'Structure', 'iso19115', 'Man-made construction including buildings, museums, churches, factories, housing, monuments', true),
('transportation', 'Transportation', 'iso19115', 'Means and aids for conveying persons and/or goods including roads, airports, shipping routes, tunnels', true),
('utilitiesCommunication', 'Utilities/Communication', 'iso19115', 'Energy, water and waste systems and communications infrastructure including sources, transmission networks', true);

-- Insert INSPIRE Themes with hierarchical relationships
-- Annex I Themes (core reference data)
INSERT INTO classification (code, label, scheme, description, parent_id, is_active) VALUES 
('coordinate-reference-systems', 'Coordinate Reference Systems', 'inspire', 'Systems for uniquely referencing spatial information in space as a set of coordinates', NULL, true),
('geographical-grid-systems', 'Geographical Grid Systems', 'inspire', 'Harmonised multi-resolution grid with a common point of origin and standardised location', NULL, true),
('geographical-names', 'Geographical Names', 'inspire', 'Names of areas, regions, localities, cities, suburbs, towns or settlements', NULL, true),
('administrative-units', 'Administrative Units', 'inspire', 'Units of administration where Member States have and/or exercise jurisdictional rights', NULL, true),
('addresses', 'Addresses', 'inspire', 'Location of properties based on address identifiers, usually by road name, house number, postal code', NULL, true),
('cadastral-parcels', 'Cadastral Parcels', 'inspire', 'Areas defined by cadastral registers or equivalent', NULL, true),
('transport-networks', 'Transport Networks', 'inspire', 'Road, rail, air and water transport networks and related infrastructure', NULL, true),
('hydrography', 'Hydrography', 'inspire', 'Hydrographic elements including marine areas and all other water bodies', NULL, true),
('protected-sites', 'Protected Sites', 'inspire', 'Area designated or managed within a framework of international, Community and Member States legislation', NULL, true);

-- Annex II Themes (related to land cover and reference data)
INSERT INTO classification (code, label, scheme, description, parent_id, is_active) VALUES 
('elevation-inspire', 'Elevation', 'inspire', 'Digital elevation models for land, ice and ocean surface including bathymetry and coastline', NULL, true),
('land-cover', 'Land Cover', 'inspire', 'Physical and biological cover of the earth surface including artificial surfaces, agricultural areas', NULL, true),
('orthoimagery', 'Orthoimagery', 'inspire', 'Geo-referenced image data of the Earth surface from satellite or airborne sensors', NULL, true),
('geology', 'Geology', 'inspire', 'Geology characterised according to composition, structure and origin of rock formations', NULL, true);

-- Annex III Themes (thematic data)
INSERT INTO classification (code, label, scheme, description, parent_id, is_active) VALUES 
('statistical-units', 'Statistical Units', 'inspire', 'Units for dissemination or use of statistical information', NULL, true),
('buildings', 'Buildings', 'inspire', 'Geographical location of buildings', NULL, true),
('soil', 'Soil', 'inspire', 'Soils and subsoil characterised according to depth, texture, structure and content', NULL, true),
('land-use', 'Land Use', 'inspire', 'Territory characterised according to its current and future planned functional dimension', NULL, true),
('human-health-and-safety', 'Human Health and Safety', 'inspire', 'Geographical distribution of dominance of pathologies, information on impact of environmental conditions', NULL, true),
('utility-and-governmental-services', 'Utility and Governmental Services', 'inspire', 'Utility services such as sewage, waste management, energy supply, governmental services', NULL, true),
('environmental-monitoring-facilities', 'Environmental Monitoring Facilities', 'inspire', 'Location and operation of environmental monitoring facilities including observation, measurement', NULL, true),
('production-and-industrial-facilities', 'Production and Industrial Facilities', 'inspire', 'Industrial production sites including installations covered by Council Directive 96/61/EC', NULL, true),
('agricultural-and-aquaculture-facilities', 'Agricultural and Aquaculture Facilities', 'inspire', 'Farming equipment and production facilities including livestock and aquaculture', NULL, true),
('population-distribution-and-demography', 'Population Distribution and Demography', 'inspire', 'Geographical distribution of people including population characteristics', NULL, true),
('area-management-restriction-regulation-zones', 'Area Management/Restriction/Regulation Zones', 'inspire', 'Areas managed, regulated or used for reporting at international, European, national, regional levels', NULL, true),
('natural-risk-zones', 'Natural Risk Zones', 'inspire', 'Vulnerable areas characterised according to natural hazards including floods, landslides, avalanches', NULL, true),
('atmospheric-conditions', 'Atmospheric Conditions', 'inspire', 'Physical conditions of the atmosphere including spatial data on weather, climate, atmospheric phenomena', NULL, true),
('meteorological-geographical-features', 'Meteorological Geographical Features', 'inspire', 'Weather conditions and their measurements including precipitation, temperature, wind, humidity', NULL, true),
('oceanographic-geographical-features', 'Oceanographic Geographical Features', 'inspire', 'Physical conditions of oceans including salinity, temperature, currents, tides', NULL, true),
('sea-regions', 'Sea Regions', 'inspire', 'Physical conditions and characteristics of seas and saline water bodies', NULL, true),
('bio-geographical-regions', 'Bio-geographical Regions', 'inspire', 'Areas of relatively homogeneous ecological conditions with common characteristics', NULL, true),
('habitats-and-biotopes', 'Habitats and Biotopes', 'inspire', 'Geographical areas characterised by specific ecological conditions, processes, structure, life functions', NULL, true),
('species-distribution', 'Species Distribution', 'inspire', 'Geographical distribution of occurrence of animal and plant species aggregated by grid, region or habitat', NULL, true),
('energy-resources', 'Energy Resources', 'inspire', 'Energy resources including hydrocarbons, hydropower, bio-energy, solar, wind, geothermal', NULL, true),
('mineral-resources', 'Mineral Resources', 'inspire', 'Mineral resources including metal ores, industrial minerals, construction materials', NULL, true);

-- Semantic Themes (broader domain classifications)
INSERT INTO classification (code, label, scheme, description, is_active) VALUES 
('earth-observation', 'Earth Observation', 'theme', 'Satellite and aerial imagery, remote sensing data and derived products', true),
('climate', 'Climate', 'theme', 'Climate data, projections, and climate change impact assessments', true),
('disaster-management', 'Disaster Management', 'theme', 'Emergency response, hazard mapping, risk assessment and disaster mitigation', true),
('smart-cities', 'Smart Cities', 'theme', 'Urban planning, IoT sensors, city services and infrastructure management', true),
('sustainability', 'Sustainability', 'theme', 'Environmental indicators, sustainable development goals, green infrastructure', true),
('marine', 'Marine and Maritime', 'theme', 'Ocean data, marine spatial planning, fisheries, shipping', true),
('forestry', 'Forestry', 'theme', 'Forest inventory, deforestation monitoring, timber resources, carbon stocks', true),
('agriculture', 'Agriculture and Food Security', 'theme', 'Crop monitoring, yield estimation, agricultural statistics, food production', true),
('water-resources', 'Water Resources', 'theme', 'Water quality, supply, management, groundwater, watershed management', true),
('biodiversity', 'Biodiversity', 'theme', 'Species conservation, ecosystem services, protected areas, habitat mapping', true),
('energy', 'Energy', 'theme', 'Renewable energy potential, energy infrastructure, consumption patterns', true),
('transport', 'Transport', 'theme', 'Traffic flow, transport planning, logistics, mobility patterns', true),
('health', 'Public Health', 'theme', 'Disease mapping, health indicators, air quality, environmental health', true),
('demographics', 'Demographics', 'theme', 'Population statistics, census data, migration patterns, socio-economic indicators', true),
('historical', 'Historical', 'theme', 'Historical maps, cultural heritage sites, archaeological data, temporal analysis', true);

-- Common descriptive tags (replacing free-text arrays)
INSERT INTO classification (code, label, scheme, description, is_active) VALUES 
('high-resolution', 'High Resolution', 'tag', 'Data with fine spatial or temporal resolution providing detailed information', true),
('real-time', 'Real-time', 'tag', 'Data updated continuously or at very short intervals', true),
('open-data', 'Open Data', 'tag', 'Freely available data without restrictions on use', true),
('commercial', 'Commercial', 'tag', 'Data available through commercial licensing or purchase', true),
('experimental', 'Experimental', 'tag', 'Research-grade or prototype data products', true),
('validated', 'Validated', 'tag', 'Data that has undergone quality control and validation procedures', true),
('multi-temporal', 'Multi-temporal', 'tag', 'Data covering multiple time periods or time series', true),
('global-coverage', 'Global Coverage', 'tag', 'Data with worldwide spatial coverage', true),
('regional', 'Regional', 'tag', 'Data covering specific geographic regions', true),
('national', 'National', 'tag', 'Data covering entire countries or national territories', true),
('local', 'Local', 'tag', 'Data covering cities, municipalities or local areas', true),
('forecast', 'Forecast', 'tag', 'Predictive data or model outputs for future conditions', true),
('observations', 'Observations', 'tag', 'Direct measurements or observations from sensors or field work', true),
('derived-products', 'Derived Products', 'tag', 'Processed data products created from raw observations', true),
('model-outputs', 'Model Outputs', 'tag', 'Results from numerical models or simulations', true);

-- Domain-specific classifications for specialised datasets
INSERT INTO classification (code, label, scheme, description, is_active) VALUES 
-- Remote Sensing specific
('optical', 'Optical Imagery', 'domain', 'Visible and near-infrared satellite or aerial imagery', true),
('radar', 'Radar Imagery', 'domain', 'Synthetic Aperture Radar (SAR) and other radar-based imagery', true),
('hyperspectral', 'Hyperspectral', 'domain', 'Imagery with many narrow spectral bands for detailed spectral analysis', true),
('lidar', 'LiDAR', 'domain', 'Light Detection and Ranging point cloud data for elevation and 3D mapping', true),

-- Meteorological specific
('numerical-weather-prediction', 'Numerical Weather Prediction', 'domain', 'Model-based weather forecasts and meteorological predictions', true),
('surface-observations', 'Surface Observations', 'domain', 'Weather station measurements and ground-based observations', true),
('upper-air', 'Upper Air', 'domain', 'Atmospheric data from radiosondes, aircraft, and satellite soundings', true),

-- Geological specific
('geophysical', 'Geophysical', 'domain', 'Gravity, magnetic, seismic and other geophysical survey data', true),
('geochemical', 'Geochemical', 'domain', 'Chemical analysis of rocks, minerals, soils and water samples', true),
('structural-geology', 'Structural Geology', 'domain', 'Geological structures, faults, folds and tectonic features', true),

-- Marine specific
('bathymetry', 'Bathymetry', 'domain', 'Ocean and sea floor depth measurements and mapping', true),
('oceanographic', 'Oceanographic', 'domain', 'Physical and chemical properties of ocean waters', true),
('marine-biology', 'Marine Biology', 'domain', 'Marine ecosystems, species distribution and biological oceanography', true);

-- Create hierarchical relationships for INSPIRE themes
-- Link detailed themes to broader categories where appropriate
UPDATE classification SET parent_id = (SELECT id FROM classification WHERE code = 'transport-networks' AND scheme = 'inspire')
WHERE code IN ('transport') AND scheme = 'theme';

UPDATE classification SET parent_id = (SELECT id FROM classification WHERE code = 'hydrography' AND scheme = 'inspire')
WHERE code IN ('water-resources', 'marine') AND scheme = 'theme';

UPDATE classification SET parent_id = (SELECT id FROM classification WHERE code = 'land-cover' AND scheme = 'inspire')
WHERE code IN ('agriculture', 'forestry') AND scheme = 'theme';

UPDATE classification SET parent_id = (SELECT id FROM classification WHERE code = 'atmospheric-conditions' AND scheme = 'inspire')
WHERE code IN ('climate') AND scheme = 'theme';

-- Update statistics for the classification table
ANALYZE classification;

-- Create view for hierarchical classification display
CREATE OR REPLACE VIEW classification_hierarchy AS
WITH RECURSIVE classification_tree AS (
    -- Root level classifications (no parent)
    SELECT 
        id,
        code,
        label,
        scheme,
        description,
        parent_id,
        0 as level,
        ARRAY[code] as path,
        code as root_code
    FROM classification 
    WHERE parent_id IS NULL AND is_active = true
    
    UNION ALL
    
    -- Child classifications
    SELECT 
        c.id,
        c.code,
        c.label,
        c.scheme,
        c.description,
        c.parent_id,
        ct.level + 1,
        ct.path || c.code,
        ct.root_code
    FROM classification c
    INNER JOIN classification_tree ct ON c.parent_id = ct.id
    WHERE c.is_active = true
)
SELECT 
    id,
    code,
    label,
    scheme,
    description,
    parent_id,
    level,
    path,
    root_code,
    REPEAT('  ', level) || label as indented_label
FROM classification_tree
ORDER BY scheme, root_code, level, code;

-- Create view for classification usage statistics
CREATE OR REPLACE VIEW classification_usage_stats AS
SELECT 
    c.scheme,
    c.code,
    c.label,
    COUNT(dc.dataset_id) as dataset_count,
    COUNT(CASE WHEN dc.is_primary = true THEN 1 END) as primary_classification_count,
    AVG(dc.confidence) as avg_confidence
FROM classification c
LEFT JOIN dataset_classification dc ON c.id = dc.classification_id
WHERE c.is_active = true
GROUP BY c.id, c.scheme, c.code, c.label
ORDER BY dataset_count DESC, c.scheme, c.code;

-- Create indexes for efficient classification queries
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_classification_scheme_label_lower 
ON classification (scheme, LOWER(label));

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_classification_parent_active 
ON classification (parent_id, is_active) 
WHERE is_active = true;

-- Validation queries to ensure data quality
/*
-- Check for orphaned child classifications
SELECT c.code, c.label, c.parent_id 
FROM classification c 
WHERE c.parent_id IS NOT NULL 
AND NOT EXISTS (SELECT 1 FROM classification p WHERE p.id = c.parent_id);

-- Check scheme distribution
SELECT scheme, COUNT(*) as count 
FROM classification 
WHERE is_active = true 
GROUP BY scheme 
ORDER BY count DESC;

-- Check for duplicate codes within schemes
SELECT scheme, code, COUNT(*) 
FROM classification 
GROUP BY scheme, code 
HAVING COUNT(*) > 1;

-- Find classifications without descriptions
SELECT scheme, code, label 
FROM classification 
WHERE description IS NULL OR description = '' 
ORDER BY scheme, code;

-- Check hierarchy depth
SELECT MAX(level) as max_depth, scheme 
FROM classification_hierarchy 
GROUP BY scheme;
*/