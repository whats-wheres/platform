-- Bootstrap tables for Platform Database (GIS data, datasets, search)
-- These provide initial table structures for development

-- Dataset management tables
CREATE TABLE IF NOT EXISTS public.datasets_dataset (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE,
    metadata JSONB
);

CREATE TABLE IF NOT EXISTS public.datasets_datasetasset (
    id SERIAL PRIMARY KEY,
    dataset_id INTEGER REFERENCES public.datasets_dataset(id) ON DELETE CASCADE,
    asset_type VARCHAR(50) NOT NULL,
    file_path VARCHAR(500),
    size_bytes BIGINT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Search and gazetteer tables
CREATE TABLE IF NOT EXISTS public.datasets_ukgazetteer (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    name_1 VARCHAR(255),
    admin_name VARCHAR(255),
    country_code VARCHAR(10),
    feature_class VARCHAR(10),
    feature_code VARCHAR(10),
    latitude DECIMAL(10, 8),
    longitude DECIMAL(11, 8),
    population INTEGER,
    elevation INTEGER,
    timezone VARCHAR(50),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create spatial index if PostGIS is available
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'postgis') THEN
        -- Add geometry column for spatial operations
        PERFORM AddGeometryColumn('public', 'datasets_ukgazetteer', 'geom', 4326, 'POINT', 2);
        
        -- Create spatial index
        CREATE INDEX IF NOT EXISTS idx_ukgazetteer_geom ON public.datasets_ukgazetteer USING GIST (geom);
    END IF;
END $$;

-- Dataset collections
CREATE TABLE IF NOT EXISTS public.datasets_datasetcollection (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    is_public BOOLEAN DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS public.datasets_datasetcollection_datasets (
    id SERIAL PRIMARY KEY,
    datasetcollection_id INTEGER REFERENCES public.datasets_datasetcollection(id) ON DELETE CASCADE,
    dataset_id INTEGER REFERENCES public.datasets_dataset(id) ON DELETE CASCADE,
    UNIQUE(datasetcollection_id, dataset_id)
);

-- View history for analytics
CREATE TABLE IF NOT EXISTS public.datasets_viewhistory (
    id SERIAL PRIMARY KEY,
    dataset_id INTEGER REFERENCES public.datasets_dataset(id) ON DELETE CASCADE,
    user_id INTEGER, -- Will reference users database
    ip_address INET,
    user_agent TEXT,
    viewed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_datasets_dataset_active ON public.datasets_dataset(is_active);
CREATE INDEX IF NOT EXISTS idx_datasets_dataset_created ON public.datasets_dataset(created_at);
CREATE INDEX IF NOT EXISTS idx_datasets_viewhistory_dataset ON public.datasets_viewhistory(dataset_id);
CREATE INDEX IF NOT EXISTS idx_datasets_viewhistory_viewed ON public.datasets_viewhistory(viewed_at);

-- Log successful initialization
SELECT 'Platform database bootstrap tables created successfully' AS bootstrap_status;