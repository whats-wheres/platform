-- Country reference data for the normalized schema
-- ISO 3166-1 alpha-3 country codes with official names, continents, and simplified boundaries

-- Insert country reference data
INSERT INTO country (code, alpha2, name, continent, bbox) VALUES 
-- Major European Countries
('GBR', 'GB', 'United Kingdom', 'EU', ST_GeomFromText('POLYGON((-8.62 49.91, 1.77 49.91, 1.77 60.86, -8.62 60.86, -8.62 49.91))', 4326)),
('DEU', 'DE', 'Germany', 'EU', ST_GeomFromText('POLYGON((5.87 47.27, 15.04 47.27, 15.04 55.06, 5.87 55.06, 5.87 47.27))', 4326)),
('FRA', 'FR', 'France', 'EU', ST_GeomFromText('POLYGON((-5.14 41.33, 9.56 41.33, 9.56 51.12, -5.14 51.12, -5.14 41.33))', 4326)),
('ESP', 'ES', 'Spain', 'EU', ST_GeomFromText('POLYGON((-9.30 35.95, 4.32 35.95, 4.32 43.79, -9.30 43.79, -9.30 35.95))', 4326)),
('ITA', 'IT', 'Italy', 'EU', ST_GeomFromText('POLYGON((6.63 35.49, 18.78 35.49, 18.78 47.09, 6.63 47.09, 6.63 35.49))', 4326)),
('POL', 'PL', 'Poland', 'EU', ST_GeomFromText('POLYGON((14.12 49.00, 24.15 49.00, 24.15 54.84, 14.12 54.84, 14.12 49.00))', 4326)),
('NLD', 'NL', 'Netherlands', 'EU', ST_GeomFromText('POLYGON((3.36 50.75, 7.23 50.75, 7.23 53.55, 3.36 53.55, 3.36 50.75))', 4326)),
('BEL', 'BE', 'Belgium', 'EU', ST_GeomFromText('POLYGON((2.54 49.50, 6.41 49.50, 6.41 51.51, 2.54 51.51, 2.54 49.50))', 4326)),
('CHE', 'CH', 'Switzerland', 'EU', ST_GeomFromText('POLYGON((5.96 45.82, 10.49 45.82, 10.49 47.81, 5.96 47.81, 5.96 45.82))', 4326)),
('AUT', 'AT', 'Austria', 'EU', ST_GeomFromText('POLYGON((9.53 46.37, 17.16 46.37, 17.16 49.02, 9.53 49.02, 9.53 46.37))', 4326)),
('DNK', 'DK', 'Denmark', 'EU', ST_GeomFromText('POLYGON((8.09 54.56, 15.16 54.56, 15.16 57.75, 8.09 57.75, 8.09 54.56))', 4326)),
('SWE', 'SE', 'Sweden', 'EU', ST_GeomFromText('POLYGON((11.01 55.34, 24.17 55.34, 24.17 69.06, 11.01 69.06, 11.01 55.34))', 4326)),
('NOR', 'NO', 'Norway', 'EU', ST_GeomFromText('POLYGON((4.99 57.98, 31.29 57.98, 31.29 71.19, 4.99 71.19, 4.99 57.98))', 4326)),
('FIN', 'FI', 'Finland', 'EU', ST_GeomFromText('POLYGON((20.65 59.81, 31.59 59.81, 31.59 70.09, 20.65 70.09, 20.65 59.81))', 4326)),
('PRT', 'PT', 'Portugal', 'EU', ST_GeomFromText('POLYGON((-9.53 36.84, -6.19 36.84, -6.19 42.28, -9.53 42.28, -9.53 36.84))', 4326)),
('GRC', 'GR', 'Greece', 'EU', ST_GeomFromText('POLYGON((19.37 34.80, 28.25 34.80, 28.25 41.75, 19.37 41.75, 19.37 34.80))', 4326)),
('IRL', 'IE', 'Ireland', 'EU', ST_GeomFromText('POLYGON((-10.48 51.44, -5.99 51.44, -5.99 55.38, -10.48 55.38, -10.48 51.44))', 4326)),
('CZE', 'CZ', 'Czech Republic', 'EU', ST_GeomFromText('POLYGON((12.24 48.55, 18.87 48.55, 18.87 51.06, 12.24 51.06, 12.24 48.55))', 4326)),
('HUN', 'HU', 'Hungary', 'EU', ST_GeomFromText('POLYGON((16.11 45.74, 22.91 45.74, 22.91 48.58, 16.11 48.58, 16.11 45.74))', 4326)),
('SVK', 'SK', 'Slovakia', 'EU', ST_GeomFromText('POLYGON((16.84 47.73, 22.56 47.73, 22.56 49.61, 16.84 49.61, 16.84 47.73))', 4326)),
('SVN', 'SI', 'Slovenia', 'EU', ST_GeomFromText('POLYGON((13.38 45.42, 16.61 45.42, 16.61 46.88, 13.38 46.88, 13.38 45.42))', 4326)),
('EST', 'EE', 'Estonia', 'EU', ST_GeomFromText('POLYGON((21.77 57.52, 28.21 57.52, 28.21 59.68, 21.77 59.68, 21.77 57.52))', 4326)),
('LVA', 'LV', 'Latvia', 'EU', ST_GeomFromText('POLYGON((20.97 55.67, 28.24 55.67, 28.24 58.09, 20.97 58.09, 20.97 55.67))', 4326)),
('LTU', 'LT', 'Lithuania', 'EU', ST_GeomFromText('POLYGON((20.94 53.90, 26.84 53.90, 26.84 56.45, 20.94 56.45, 20.94 53.90))', 4326)),
('ROU', 'RO', 'Romania', 'EU', ST_GeomFromText('POLYGON((20.26 43.62, 29.71 43.62, 29.71 48.27, 20.26 48.27, 20.26 43.62))', 4326)),
('BGR', 'BG', 'Bulgaria', 'EU', ST_GeomFromText('POLYGON((22.36 41.24, 28.61 41.24, 28.61 44.21, 22.36 44.21, 22.36 41.24))', 4326)),
('HRV', 'HR', 'Croatia', 'EU', ST_GeomFromText('POLYGON((13.50 42.39, 19.43 42.39, 19.43 46.54, 13.50 46.54, 13.50 42.39))', 4326)),
('LUX', 'LU', 'Luxembourg', 'EU', ST_GeomFromText('POLYGON((5.74 49.45, 6.53 49.45, 6.53 50.18, 5.74 50.18, 5.74 49.45))', 4326)),
('MLT', 'MT', 'Malta', 'EU', ST_GeomFromText('POLYGON((14.18 35.78, 14.58 35.78, 14.58 36.08, 14.18 36.08, 14.18 35.78))', 4326)),
('CYP', 'CY', 'Cyprus', 'EU', ST_GeomFromText('POLYGON((32.26 34.57, 34.59 34.57, 34.59 35.69, 32.26 35.69, 32.26 34.57))', 4326)),

-- North American Countries
('USA', 'US', 'United States', 'NA', ST_GeomFromText('POLYGON((-180.00 18.91, -66.94 18.91, -66.94 71.44, -180.00 71.44, -180.00 18.91))', 4326)),
('CAN', 'CA', 'Canada', 'NA', ST_GeomFromText('POLYGON((-141.00 41.68, -52.64 41.68, -52.64 83.11, -141.00 83.11, -141.00 41.68))', 4326)),
('MEX', 'MX', 'Mexico', 'NA', ST_GeomFromText('POLYGON((-117.13 14.54, -86.81 14.54, -86.81 32.72, -117.13 32.72, -117.13 14.54))', 4326)),

-- Asian Countries
('CHN', 'CN', 'China', 'AS', ST_GeomFromText('POLYGON((73.50 18.16, 134.77 18.16, 134.77 53.56, 73.50 53.56, 73.50 18.16))', 4326)),
('JPN', 'JP', 'Japan', 'AS', ST_GeomFromText('POLYGON((129.41 30.93, 145.82 30.93, 145.82 45.52, 129.41 45.52, 129.41 30.93))', 4326)),
('IND', 'IN', 'India', 'AS', ST_GeomFromText('POLYGON((68.18 6.75, 97.40 6.75, 97.40 35.51, 68.18 35.51, 68.18 6.75))', 4326)),
('KOR', 'KR', 'South Korea', 'AS', ST_GeomFromText('POLYGON((125.89 33.19, 129.58 33.19, 129.58 38.61, 125.89 38.61, 125.89 33.19))', 4326)),
('RUS', 'RU', 'Russia', 'AS', ST_GeomFromText('POLYGON((19.64 41.19, 180.00 41.19, 180.00 81.86, 19.64 81.86, 19.64 41.19))', 4326)),
('IDN', 'ID', 'Indonesia', 'AS', ST_GeomFromText('POLYGON((95.01 -10.36, 141.02 -10.36, 141.02 6.08, 95.01 6.08, 95.01 -10.36))', 4326)),
('THA', 'TH', 'Thailand', 'AS', ST_GeomFromText('POLYGON((97.35 5.61, 105.64 5.61, 105.64 20.46, 97.35 20.46, 97.35 5.61))', 4326)),
('MYS', 'MY', 'Malaysia', 'AS', ST_GeomFromText('POLYGON((99.64 0.85, 119.27 0.85, 119.27 7.36, 99.64 7.36, 99.64 0.85))', 4326)),
('SGP', 'SG', 'Singapore', 'AS', ST_GeomFromText('POLYGON((103.61 1.16, 104.04 1.16, 104.04 1.47, 103.61 1.47, 103.61 1.16))', 4326)),
('PHL', 'PH', 'Philippines', 'AS', ST_GeomFromText('POLYGON((116.93 4.59, 126.60 4.59, 126.60 21.12, 116.93 21.12, 116.93 4.59))', 4326)),
('VNM', 'VN', 'Vietnam', 'AS', ST_GeomFromText('POLYGON((102.14 8.38, 109.46 8.38, 109.46 23.39, 102.14 23.39, 102.14 8.38))', 4326)),

-- Oceania Countries
('AUS', 'AU', 'Australia', 'OC', ST_GeomFromText('POLYGON((113.34 -43.63, 153.57 -43.63, 153.57 -10.68, 113.34 -10.68, 113.34 -43.63))', 4326)),
('NZL', 'NZ', 'New Zealand', 'OC', ST_GeomFromText('POLYGON((166.51 -46.64, 178.52 -46.64, 178.52 -34.40, 166.51 -34.40, 166.51 -34.40))', 4326)),
('FJI', 'FJ', 'Fiji', 'OC', ST_GeomFromText('POLYGON((177.13 -20.68, 180.00 -20.68, 180.00 -12.48, 177.13 -12.48, 177.13 -20.68))', 4326)),

-- South American Countries
('BRA', 'BR', 'Brazil', 'SA', ST_GeomFromText('POLYGON((-73.98 -33.75, -34.79 -33.75, -34.79 5.27, -73.98 5.27, -73.98 -33.75))', 4326)),
('ARG', 'AR', 'Argentina', 'SA', ST_GeomFromText('POLYGON((-73.56 -55.06, -53.63 -55.06, -53.63 -21.78, -73.56 -21.78, -73.56 -55.06))', 4326)),
('CHL', 'CL', 'Chile', 'SA', ST_GeomFromText('POLYGON((-109.45 -55.92, -66.42 -55.92, -66.42 -17.51, -109.45 -17.51, -109.45 -55.92))', 4326)),
('PER', 'PE', 'Peru', 'SA', ST_GeomFromText('POLYGON((-81.33 -18.35, -68.67 -18.35, -68.67 -0.04, -81.33 -0.04, -81.33 -18.35))', 4326)),
('COL', 'CO', 'Colombia', 'SA', ST_GeomFromText('POLYGON((-79.02 -4.23, -66.87 -4.23, -66.87 12.44, -79.02 12.44, -79.02 -4.23))', 4326)),
('VEN', 'VE', 'Venezuela', 'SA', ST_GeomFromText('POLYGON((-73.38 0.73, -59.80 0.73, -59.80 12.20, -73.38 12.20, -73.38 0.73))', 4326)),
('ECU', 'EC', 'Ecuador', 'SA', ST_GeomFromText('POLYGON((-81.01 -4.96, -75.19 -4.96, -75.19 1.68, -81.01 1.68, -81.01 -4.96))', 4326)),
('BOL', 'BO', 'Bolivia', 'SA', ST_GeomFromText('POLYGON((-69.65 -22.90, -57.45 -22.90, -57.45 -9.68, -69.65 -9.68, -69.65 -22.90))', 4326)),
('PRY', 'PY', 'Paraguay', 'SA', ST_GeomFromText('POLYGON((-62.69 -27.61, -54.29 -27.61, -54.29 -19.29, -62.69 -19.29, -62.69 -27.61))', 4326)),
('URY', 'UY', 'Uruguay', 'SA', ST_GeomFromText('POLYGON((-58.44 -34.98, -53.21 -34.98, -53.21 -30.11, -58.44 -30.11, -58.44 -34.98))', 4326)),

-- African Countries
('ZAF', 'ZA', 'South Africa', 'AF', ST_GeomFromText('POLYGON((16.34 -34.84, 32.89 -34.84, 32.89 -22.13, 16.34 -22.13, 16.34 -34.84))', 4326)),
('EGY', 'EG', 'Egypt', 'AF', ST_GeomFromText('POLYGON((24.70 22.00, 36.89 22.00, 36.89 31.67, 24.70 31.67, 24.70 22.00))', 4326)),
('NGA', 'NG', 'Nigeria', 'AF', ST_GeomFromText('POLYGON((2.67 4.27, 14.68 4.27, 14.68 13.89, 2.67 13.89, 2.67 4.27))', 4326)),
('KEN', 'KE', 'Kenya', 'AF', ST_GeomFromText('POLYGON((33.91 -4.68, 41.91 -4.68, 41.91 5.51, 33.91 5.51, 33.91 -4.68))', 4326)),
('ETH', 'ET', 'Ethiopia', 'AF', ST_GeomFromText('POLYGON((32.99 3.40, 47.99 3.40, 47.99 14.89, 32.99 14.89, 32.99 3.40))', 4326)),
('GHA', 'GH', 'Ghana', 'AF', ST_GeomFromText('POLYGON((-3.26 4.74, 1.19 4.74, 1.19 11.17, -3.26 11.17, -3.26 4.74))', 4326)),
('TZA', 'TZ', 'Tanzania', 'AF', ST_GeomFromText('POLYGON((29.34 -11.76, 40.32 -11.76, 40.32 -0.99, 29.34 -0.99, 29.34 -11.76))', 4326)),
('UGA', 'UG', 'Uganda', 'AF', ST_GeomFromText('POLYGON((29.57 -1.48, 35.00 -1.48, 35.00 4.23, 29.57 4.23, 29.57 -1.48))', 4326)),
('MOZ', 'MZ', 'Mozambique', 'AF', ST_GeomFromText('POLYGON((30.22 -26.87, 40.84 -26.87, 40.84 -10.47, 30.22 -10.47, 30.22 -26.87))', 4326)),
('MAR', 'MA', 'Morocco', 'AF', ST_GeomFromText('POLYGON((-17.02 21.42, -1.12 21.42, -1.12 35.76, -17.02 35.76, -17.02 21.42))', 4326)),

-- Middle Eastern Countries
('TUR', 'TR', 'Turkey', 'AS', ST_GeomFromText('POLYGON((25.67 35.81, 44.79 35.81, 44.79 42.11, 25.67 42.11, 25.67 35.81))', 4326)),
('IRN', 'IR', 'Iran', 'AS', ST_GeomFromText('POLYGON((44.03 25.06, 63.32 25.06, 63.32 39.78, 44.03 39.78, 44.03 25.06))', 4326)),
('SAU', 'SA', 'Saudi Arabia', 'AS', ST_GeomFromText('POLYGON((34.63 16.35, 55.67 16.35, 55.67 32.16, 34.63 32.16, 34.63 16.35))', 4326)),
('ARE', 'AE', 'United Arab Emirates', 'AS', ST_GeomFromText('POLYGON((51.58 22.63, 56.40 22.63, 56.40 26.08, 51.58 26.08, 51.58 22.63))', 4326)),
('ISR', 'IL', 'Israel', 'AS', ST_GeomFromText('POLYGON((34.27 29.50, 35.84 29.50, 35.84 33.34, 34.27 33.34, 34.27 29.50))', 4326)),
('JOR', 'JO', 'Jordan', 'AS', ST_GeomFromText('POLYGON((34.96 29.19, 39.30 29.19, 39.30 33.37, 34.96 33.37, 34.96 29.19))', 4326)),
('LBN', 'LB', 'Lebanon', 'AS', ST_GeomFromText('POLYGON((35.10 33.05, 36.62 33.05, 36.62 34.69, 35.10 34.69, 35.10 33.05))', 4326)),
('SYR', 'SY', 'Syria', 'AS', ST_GeomFromText('POLYGON((35.73 32.31, 42.35 32.31, 42.35 37.30, 35.73 37.30, 35.73 32.31))', 4326)),
('IRQ', 'IQ', 'Iraq', 'AS', ST_GeomFromText('POLYGON((38.79 29.06, 48.57 29.06, 48.57 37.38, 38.79 37.38, 38.79 29.06))', 4326)),

-- Additional regions for comprehensive coverage
('ISL', 'IS', 'Iceland', 'EU', ST_GeomFromText('POLYGON((-24.53 63.39, -13.50 63.39, -13.50 66.54, -24.53 66.54, -24.53 63.39))', 4326)),
('GRL', 'GL', 'Greenland', 'NA', ST_GeomFromText('POLYGON((-73.04 59.78, -11.31 59.78, -11.31 83.63, -73.04 83.63, -73.04 59.78))', 4326)),

-- Special administrative regions and territories
('HKG', 'HK', 'Hong Kong', 'AS', ST_GeomFromText('POLYGON((113.84 22.15, 114.41 22.15, 114.41 22.56, 113.84 22.56, 113.84 22.15))', 4326)),
('MAC', 'MO', 'Macau', 'AS', ST_GeomFromText('POLYGON((113.53 22.11, 113.57 22.11, 113.57 22.22, 113.53 22.22, 113.53 22.11))', 4326)),

-- Global and international designations
('XXT', NULL, 'International Waters', 'AN', NULL),
('XXX', NULL, 'Global Coverage', 'AN', NULL),
('UNK', NULL, 'Unknown Territory', 'AN', NULL);

-- Update statistics for the country table
ANALYZE country;

-- Create view for continent-wise country statistics
CREATE OR REPLACE VIEW continent_country_stats AS
SELECT 
    continent,
    COUNT(*) as country_count,
    COUNT(bbox) as countries_with_boundaries
FROM country 
WHERE code NOT IN ('XXT', 'XXX', 'UNK')  -- Exclude special codes
GROUP BY continent
ORDER BY country_count DESC;

-- Create view for country coverage validation
CREATE OR REPLACE VIEW country_coverage_validation AS
SELECT 
    c.code,
    c.name,
    c.continent,
    CASE 
        WHEN c.bbox IS NOT NULL THEN 'Available'
        ELSE 'Missing'
    END as boundary_status,
    COUNT(dc.dataset_id) as datasets_covering
FROM country c
LEFT JOIN dataset_country dc ON c.code = dc.country_id
GROUP BY c.code, c.name, c.continent, c.bbox
ORDER BY datasets_covering DESC, c.continent, c.name;

-- Index to optimise country lookups by name (case-insensitive)
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_country_name_lower 
ON country (LOWER(name));

-- Validation queries to ensure data quality
/*
-- Check for countries without boundaries
SELECT code, name FROM country WHERE bbox IS NULL AND code NOT IN ('XXT', 'XXX', 'UNK');

-- Check continent distribution
SELECT continent, COUNT(*) FROM country GROUP BY continent ORDER BY COUNT(*) DESC;

-- Validate bounding boxes (should all be valid geometries)
SELECT code, name FROM country WHERE bbox IS NOT NULL AND NOT ST_IsValid(bbox);

-- Check for overlapping country boundaries (may indicate data quality issues)
SELECT 
    a.code as country_a, 
    b.code as country_b,
    ST_Area(ST_Intersection(a.bbox, b.bbox)) / 1000000.0 as overlap_sqkm
FROM country a, country b 
WHERE a.code < b.code 
AND a.bbox IS NOT NULL 
AND b.bbox IS NOT NULL 
AND ST_Overlaps(a.bbox, b.bbox)
AND ST_Area(ST_Intersection(a.bbox, b.bbox)) > 1000000  -- > 1000 km²
ORDER BY overlap_sqkm DESC;
*/