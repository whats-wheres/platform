-- Search vector update trigger for automatic maintenance
-- This trigger automatically updates the search_vector column when dataset titles or descriptions change

-- Create the trigger function
CREATE OR REPLACE FUNCTION update_dataset_search_vector()
RETURNS TRIGGER AS $$
BEGIN
    -- Update search vector combining title and description
    NEW.search_vector := to_tsvector('english', 
        COALESCE(NEW.title, '') || ' ' || COALESCE(NEW.description, '')
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Create the trigger
DROP TRIGGER IF EXISTS dataset_search_vector_update ON dataset;
CREATE TRIGGER dataset_search_vector_update
    BEFORE INSERT OR UPDATE OF title, description ON dataset
    FOR EACH ROW
    EXECUTE FUNCTION update_dataset_search_vector();

-- Backfill existing records
UPDATE dataset 
SET search_vector = to_tsvector('english', 
    COALESCE(title, '') || ' ' || COALESCE(description, '')
)
WHERE search_vector IS NULL;

-- Create GIN index on search_vector if it doesn't exist
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_search_vector_gin 
ON dataset USING GIN (search_vector);

-- Comment on the trigger function
COMMENT ON FUNCTION update_dataset_search_vector() IS 
'Automatically updates the search_vector column when dataset title or description changes';

-- Comment on the trigger
COMMENT ON TRIGGER dataset_search_vector_update ON dataset IS 
'Maintains search_vector column automatically for full-text search';