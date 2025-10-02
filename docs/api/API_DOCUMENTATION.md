# WhatsWhere GIS Platform API Documentation

## Overview
The WhatsWhere GIS Platform API provides tiered access to geospatial dataset metadata through OGC-compliant endpoints. Our three-tier system ensures optimal performance while providing appropriate levels of detail for different user needs and business requirements.

## Base URL
```
https://api.whats-where.com/api/
```

## Authentication
Currently, the API operates without authentication for demonstration purposes. In production, authentication will be implemented using API keys tied to subscription tiers.

---

## Tiered Access Model

### Free Tier - DatasetMinimalSerializer
**Use Case**: High-density searches, basic data discovery, evaluation purposes

**Performance**: Optimized for speed with essential fields only

**Fields Included**: 23 core fields focusing on:
- Basic dataset information
- Quality indicators for trust building
- Usage metrics for social proof  
- Essential technical specifications
- Licensing and access information

### Paid Tier - DatasetListSerializer  
**Use Case**: Professional data assessment, project planning, system integration

**Performance**: Balanced detail-to-speed ratio for professional workflows

**Fields Included**: 35+ fields including Free Tier plus:
- Advanced quality metrics (accuracy, provenance)
- Complete temporal coverage information
- Detailed technical specifications
- Thematic classification systems
- Contact and support information

### Enterprise Tier - DatasetEnhancedListSerializer
**Use Case**: Complete data governance, compliance, automated systems integration

**Performance**: Full metadata with spatial geometries for comprehensive analysis

**Fields Included**: 45+ fields including Paid Tier plus:
- Complete provenance and governance metadata
- Full spatial geometries (GeoJSON)
- OGC compliance metadata
- Operational intelligence
- Complete quality assurance information

---

## API Endpoints

### Core Dataset API
#### Dataset Search
**Endpoint**: `GET /api/search/`

**Description**: Search and filter datasets with faceted search capabilities

### Location Search Endpoints

#### Search Datasets by Location
**Endpoint**: `GET /api/search/`

**Description**: Search datasets by location name, coordinates, or geographic area with intelligent location resolution

**Parameters**:
- `q` (string): Text search query for dataset content
- `location` (string): Location query (place name, coordinates, or geographic area)
- `radius` (integer): Search radius in kilometres from location centre (default: 10, max: 500)
- `country` (string): ISO-3 country code filter (e.g., 'GBR', 'FRA', 'USA')
- `bbox` (string): Bounding box filter (west,south,east,north)
- `page` (integer): Page number for pagination (default: 1)
- `page_size` (integer): Results per page (default: 20, max: 100)
- All standard dataset filter parameters (data_type, licensing, access_methods, etc.)

**Example Requests**:
```
GET /api/search/?location=London&radius=50
GET /api/search/?location=51.5074,-0.1278&radius=25
GET /api/search/?location=Thames Estuary&q=satellite
GET /api/search/?country=GBR&data_type=raster
```

**Response Format**:
```json
{
  "total_count": 1247,
  "page": 1,
  "page_size": 20,
  "location_metadata": {
    "resolved_location": "London, United Kingdom",
    "coordinates": {
      "latitude": 51.5074,
      "longitude": -0.1278
    },
    "country_code": "GBR",
    "country_name": "United Kingdom",
    "confidence_score": 0.95,
    "search_radius_km": 50,
    "bounding_box": [
      -1.0128,
      51.0074,
      0.4872,
      52.0074
    ]
  },
  "facets": {
    "data_type": {
      "raster": 623,
      "vector": 398,
      "timeseries": 184,
      "3d": 42
    },
    "countries": {
      "GBR": 1247,
      "IRL": 23,
      "FRA": 8
    },
    "licensing": {
      "open": 892,
      "commercial": 234,
      "restricted": 121
    }
  },
  "results": [
    {
      "id": "12345",
      "title": "Landsat 8 London Metropolitan Area",
      "description": "High-resolution satellite imagery covering Greater London",
      "countries_covered": ["GBR"],
      "bbox": [-0.5, 51.3, 0.3, 51.7],
      "distance_km": 12.4,
      "relevance_score": 0.89
    }
  ]
}
```

#### Search Datasets by Country
**Endpoint**: `GET /api/search/?country={country_code}`

**Description**: Search datasets filtered by specific countries using ISO-3 country codes

**Parameters**:
- `country` (string, required): ISO-3 country code (e.g., 'GBR', 'FRA', 'DEU', 'USA')
- All standard search and filter parameters

**Example Requests**:
```
GET /api/search/?country=FRA
GET /api/search/?country=DEU&data_type=vector
GET /api/search/?country=GBR&q=elevation&licensing=open
```

**Response Format**:
```json
{
  "total_count": 523,
  "country_metadata": {
    "country_code": "FRA",
    "country_name": "France",
    "bounding_box": [-5.0, 42.0, 8.0, 51.0],
    "coverage_level": "regional_europe"
  },
  "facets": {
    "data_type": {
      "vector": 234,
      "raster": 189,
      "timeseries": 78,
      "3d": 22
    }
  },
  "results": [...]
}
```

#### Location Suggestions (Autocomplete)
**Endpoint**: `GET /api/search/autocomplete/`

**Description**: Get location suggestions for autocomplete functionality with geographic context

**Parameters**:
- `q` (string, required): Partial location query (minimum 2 characters)
- `limit` (integer): Maximum number of suggestions to return (default: 10, max: 50)
- `country_bias` (string): ISO-3 country code to prioritise results from specific country
- `types` (string): Comma-separated list of location types to include (city, country, region, landmark)

**Example Requests**:
```
GET /api/search/autocomplete/?q=Lon
GET /api/search/autocomplete/?q=Paris&country_bias=FRA
GET /api/search/autocomplete/?q=Thames&types=landmark,region
```

**Response Format**:
```json
{
  "suggestions": [
    {
      "display_name": "London, United Kingdom",
      "location_type": "city",
      "country_code": "GBR",
      "country_name": "United Kingdom",
      "coordinates": {
        "latitude": 51.5074,
        "longitude": -0.1278
      },
      "bounding_box": [-0.5, 51.3, 0.3, 51.7],
      "confidence_score": 0.95,
      "dataset_count": 1247
    },
    {
      "display_name": "Londonderry, United Kingdom",
      "location_type": "city",
      "country_code": "GBR",
      "country_name": "United Kingdom",
      "coordinates": {
        "latitude": 54.9966,
        "longitude": -7.3086
      },
      "confidence_score": 0.78,
      "dataset_count": 43
    }
  ]
}
```

### OGC API Endpoints

#### Landing Page
**Endpoint**: `GET /ogc/`

**Description**: OGC-compliant landing page with API information and navigation links

#### API Definition
**Endpoint**: `GET /ogc/api`

**Description**: OpenAPI 3.0 specification for the OGC API

#### Conformance
**Endpoint**: `GET /ogc/conformance`

**Description**: List of OGC conformance classes implemented by this API

#### Collections
**Endpoint**: `GET /ogc/collections`

**Description**: Available feature collections organized by data source

#### Individual Collection
**Endpoint**: `GET /ogc/collections/{collection_id}`

**Description**: Details for a specific collection

#### Collection Items
**Endpoint**: `GET /ogc/collections/{collection_id}/items`

**Description**: Feature items from a specific collection as GeoJSON FeatureCollection

**Parameters**:
- `limit` (integer): Maximum number of items to return (default: 10, max: 1000)
- `offset` (integer): Number of items to skip for pagination (default: 0)
- `bbox` (string): Bounding box filter (west,south,east,north)

#### Individual Feature
**Endpoint**: `GET /ogc/collections/{collection_id}/items/{feature_id}`

**Description**: Individual feature from a collection as GeoJSON Feature

### Dataset Search Parameters

**Standard Parameters**:
- `q` (string): Text search query for dataset titles, descriptions, and keywords
- `page` (integer): Page number for pagination (default: 1)  
- `page_size` (integer): Results per page (default: 20, max: 100)
- `data_type` (string): Filter by data type (vector, raster, 3d, timeseries, tabular)
- `licensing` (string): Filter by licensing (open, commercial, restricted)
- `access_methods` (string): Filter by access method (download, api, wms, wfs, wmts, wcs, ogcapi, other)

**Location and Geographic Parameters**:
- `location` (string): Location-based search using place names or coordinates
  - **Place names**: "London", "Thames Estuary", "Yorkshire Dales"
  - **Coordinates**: "51.5074,-0.1278" (latitude,longitude)
  - **Areas**: "Greater London", "Scottish Highlands"
- `country` (string): Filter by ISO-3 country code (e.g., 'GBR', 'FRA', 'DEU', 'USA')
- `radius` (integer): Search radius in kilometres from location centre (default: 10, max: 500)
  - Only applicable when used with `location` parameter
  - Defines search area around resolved location coordinates
- `bbox` (string): Bounding box filter (west,south,east,north) in decimal degrees
  - Format: "west,south,east,north" (e.g., "-2.0,51.0,1.0,53.0")
  - Coordinate system: WGS84 (EPSG:4326)

**Location Search Examples**:
```
# Search by place name with radius
?location=Edinburgh&radius=25

# Search by coordinates with radius  
?location=55.9533,-3.1883&radius=50

# Filter by country
?country=GBR&data_type=raster

# Combined location and text search
?location=Lake District&q=elevation&data_type=raster

# Bounding box search
?bbox=-3.5,54.0,-2.5,55.0
```

**Additional Filter Parameters**:
- Plus additional filter parameters for advanced search including temporal, quality, and metadata-based filters

**Response Structure**:
```json
{
  "results": [...],           // Array of dataset objects (tier-dependent fields)
  "pagination": {
    "current_page": 1,
    "total_pages": 37,
    "total_results": 737,
    "page_size": 20,
    "has_next": true,
    "has_previous": false
  },
  "facets": {                 // Available filters with counts
    "data_sources": [...],
    "data_types": [...],
    "formats": [...],
    "licensing": [...],
    "topic_categories": [...],
    "themes": [...],
    "access_methods": [...]
  },
  "query": {                  // Applied search parameters
    "text": "",
    "location": ""
  }
}
```

---

## Field Reference by Tier

### Free Tier Fields (23 fields)

#### Core Information
```json
{
  "id": "uuid",                    // Unique dataset identifier
  "title": "string",               // Dataset display name  
  "description": "string",         // Detailed description
  "data_source": {                 // Provider information
    "id": "uuid",
    "name": "string", 
    "source_type": "string",
    "description": "string"
  },
  "bbox": [west, south, east, north], // Bounding box coordinates
  "data_type": "string",           // vector|raster|3d|timeseries|tabular
  "licensing": "string",           // open|commercial|restricted
  "source_url": "string",          // Direct data access URL
  "access_methods": ["string"],    // Available access methods
  "formats_available": ["string"]  // Available file formats
}
```

#### Quality Indicators (Build Trust)
```json
{
  "quality_score": 85.2,                    // Overall quality (0-100)
  "metadata_completeness_score": 92.1,      // Documentation completeness (0-100)
  "last_updated": "2024-08-15T10:30:00Z"    // Data freshness timestamp
}
```

#### Usage Metrics (Social Proof)
```json
{
  "download_count": 1247,          // Total downloads
  "view_count": 3421               // Total views
}
```

#### Essential Technical Specifications
```json
{
  "coordinate_system": "EPSG:4326",      // Spatial reference system
  "resolution_meters": 1.0,              // Spatial resolution
  "estimated_file_size": 2847392         // File size in bytes
}
```

#### Licensing Details
```json
{
  "license_url": "string",         // License information URL
  "use_limitations": "string"      // Usage restrictions
}
```

#### Discovery & Classification
```json
{
  "keywords": ["string"],          // Searchable keywords
  "topic_categories": ["string"],  // ISO topic categories
  "feature_types": ["string"]      // Data content types
}
```

#### Status Fields
```json
{
  "is_public": true,               // Public availability
  "is_available": true             // Current availability
}
```

### Paid Tier Additional Fields (12+ additional fields)

#### Advanced Quality Metrics
```json
{
  "accuracy_meters": 0.5,          // Positional accuracy
  "processing_level": "Level 2",   // Data processing stage  
  "lineage_statement": "string"    // Data provenance description
}
```

#### Temporal Coverage
```json
{
  "temporal_start": "2020-01-01T00:00:00Z",  // Coverage start date
  "temporal_end": "2024-12-31T23:59:59Z",    // Coverage end date
  "update_frequency": "monthly"               // Update schedule
}
```

#### Advanced Technical Specifications
```json
{
  "scale_denominator": 25000,      // Map scale (e.g., 1:25000)
  "vector_type": "polygon",        // For vector data: point|line|polygon
  "platform": "Landsat 8/9",      // Data collection platform
  "instruments": ["OLI", "TIRS"]   // Sensors/instruments used
}
```

#### Thematic Classification
```json
{
  "themes": ["Regional Data"],     // Thematic groupings
  "inspire_themes": ["Transport"], // INSPIRE directive themes
  "semantic_tags": ["roads"]       // AI-generated semantic tags
}
```

#### Contact & Support
```json
{
  "contact_organisation": "string", // Data provider organisation
  "contact_email": "string",        // Support contact email
  "contact_role": "distributor"     // Provider role
}
```

#### Computed Fields
```json
{
  "primary_access_method": "download" // Recommended access method
}
```

#### Timestamps
```json
{
  "created_at": "2024-01-15T09:00:00Z",  // Dataset ingestion date
  "updated_at": "2024-08-23T15:30:00Z"   // Last modification date
}
```

### Enterprise Tier Additional Fields (10+ additional fields)

#### Full Provenance & Governance
```json
{
  "external_id": "OS_OPEN_ROADS_2024",    // Original source identifier
  "collection_id": "os_open_data",         // Dataset collection membership
  "harvest_status": "completed",           // Data ingestion status
  "purpose": "string"                      // Intended use case
}
```

#### Advanced Spatial Data
```json
{
  "geometry": {                           // Complete GeoJSON geometry
    "type": "Polygon",
    "coordinates": [[[...]]]
  },
  "spatial_representation_type": "vector" // Spatial representation method
}
```

#### Quality Assurance
```json
{
  "other_constraints": "string",          // Additional constraints
  "access_constraints": "string"          // Access limitations
}
```

#### OGC & Advanced Metadata
```json
{
  "ogc_metadata": {...},                  // Complete OGC service metadata
  "ogc_service_url": "string",            // Base URL for OGC services
  "ogc_layer_name": "string",             // Layer name for OGC services
  "preview_wms_url": "string",            // Web Map Service preview URL
  "thumbnail_url": "string"               // Visual preview image URL
}
```

#### Computed Enterprise Fields
```json
{
  "spatial_precision": {                  // Detailed precision analysis
    "level": "very_high",
    "description": "1.0m resolution"
  },
  "thematic_tags": ["string"]             // Advanced semantic analysis
}
```

---

## Example Responses

### Free Tier Response Example
```json
{
  "results": [
    {
      "id": "3f98652f-030a-4d56-9d7d-849e3a85609a",
      "title": "OS Open Names", 
      "description": "A comprehensive gazetteer of place names...",
      "data_source": {
        "id": "fa0cc2fc-1c45-4249-92b1-fe5146465e39",
        "name": "Ordnance Survey",
        "source_type": "OGC",
        "description": "Great Britain's national mapping agency..."
      },
      "bbox": [-8.74, 49.84, 1.96, 60.9],
      "data_type": "vector",
      "licensing": "open", 
      "source_url": "https://www.ordnancesurvey.co.uk/products/os-open-names",
      "access_methods": ["download", "wfs", "ogcapi"],
      "formats_available": ["CSV", "GML", "Shapefile"],
      "quality_score": 95.8,
      "metadata_completeness_score": 98.2,
      "last_updated": "2024-08-15T10:30:00Z",
      "download_count": 15847,
      "view_count": 45632,
      "coordinate_system": "EPSG:27700",
      "resolution_meters": null,
      "estimated_file_size": 1247392847,
      "license_url": "https://www.ordnancesurvey.co.uk/about/governance/policies/open-data.html",
      "use_limitations": "Attribution required",
      "keywords": ["names", "gazetteer", "places", "postcodes"],
      "topic_categories": ["location", "society"],
      "feature_types": ["addresses", "points"],
      "is_public": true,
      "is_available": true
    }
  ],
  "pagination": {...},
  "facets": {...},
  "query": {...}
}
```

### Paid Tier Response Additions
```json
{
  "accuracy_meters": 1.0,
  "processing_level": "Processed",
  "lineage_statement": "Derived from Ordnance Survey AddressBase...",
  "temporal_start": "2024-01-01T00:00:00Z",
  "temporal_end": "2024-12-31T23:59:59Z", 
  "update_frequency": "quarterly",
  "scale_denominator": null,
  "vector_type": "point",
  "platform": "Ground Survey",
  "instruments": ["GPS", "Field Survey"],
  "themes": ["Address Base", "OS Open Data"],
  "inspire_themes": [],
  "semantic_tags": ["addresses", "locations", "naming"],
  "contact_organisation": "Ordnance Survey",
  "contact_email": "customerservices@os.uk",
  "contact_role": "distributor",
  "primary_access_method": "download",
  "created_at": "2024-01-15T09:00:00Z",
  "updated_at": "2024-08-23T15:30:00Z"
}
```

### Enterprise Tier Response Additions
```json
{
  "external_id": "OS_OPEN_NAMES_2024",
  "collection_id": "os_open_data",
  "harvest_status": "completed",
  "purpose": "Gazetteer and addressing applications",
  "spatial_representation_type": "vector",
  "other_constraints": "None",
  "access_constraints": "None - Open Data",
  "ogc_metadata": {
    "service_type": "WFS",
    "version": "2.0.0",
    "capabilities_url": "https://api.os.uk/features/v1/wfs?service=WFS&request=GetCapabilities"
  },
  "ogc_service_url": "https://api.os.uk/features/v1/wfs",
  "ogc_layer_name": "OS_Open_Names",
  "preview_wms_url": "https://api.os.uk/maps/vector/v1/wms",
  "thumbnail_url": "https://api.os.uk/downloads/v1/products/OpenNames/downloads/thumbnail.png",
  "spatial_precision": {
    "level": "high",
    "description": "Address point precision"
  },
  "thematic_tags": ["gazetteer", "addressing", "location_reference"],
  "geometry": {
    "type": "Polygon", 
    "coordinates": [[[-8.74, 49.84], [1.96, 49.84], [1.96, 60.9], [-8.74, 60.9], [-8.74, 49.84]]]
  }
}
```

---

## Geographic Coverage and Worldwide Capabilities

### Coverage Modes

The WhatsWhere GIS Platform operates in three distinct geographic modes, each optimised for different coverage levels and performance characteristics:

#### UK-Only Mode
- **Coverage**: United Kingdom and surrounding territorial waters
- **Countries**: GBR (Great Britain)
- **Performance**: Highest performance, optimised for UK-focused applications
- **Dataset Count**: ~50,000 datasets
- **Typical Response Time**: <200ms

#### Regional Europe Mode  
- **Coverage**: European Union and associated European countries
- **Countries**: 30 European countries including GBR, FRA, DEU, ITA, ESP, etc.
- **Performance**: Balanced performance with extended European coverage
- **Dataset Count**: ~200,000 datasets
- **Typical Response Time**: <500ms

#### Global Mode
- **Coverage**: Worldwide dataset discovery
- **Countries**: All ISO-3 country codes supported
- **Performance**: Comprehensive global coverage with additional infrastructure requirements
- **Dataset Count**: 1,000,000+ datasets
- **Typical Response Time**: <1000ms

### Country Code Support

The platform uses ISO-3 country codes for consistent international coverage:

**Common Country Codes**:
- `GBR` - United Kingdom
- `FRA` - France  
- `DEU` - Germany
- `ITA` - Italy
- `ESP` - Spain
- `USA` - United States
- `CAN` - Canada
- `AUS` - Australia
- `JPN` - Japan
- `BRA` - Brazil

### Location Resolution

The platform includes intelligent location resolution capabilities:

**Supported Location Types**:
- **Cities and Towns**: "London", "Paris", "Berlin", "Tokyo"
- **Administrative Regions**: "Yorkshire", "Provence", "Bavaria", "California"
- **Geographic Features**: "Thames Valley", "Scottish Highlands", "Rocky Mountains"
- **Coordinates**: Decimal degrees format (latitude,longitude)

**Resolution Accuracy**:
- Major cities: >95% accuracy
- Administrative regions: >90% accuracy
- Geographic features: >85% accuracy
- Coordinate queries: 100% accuracy

### Regional Performance Optimisation

Different geographic modes include specific optimisations:

**UK-Only Mode Optimisations**:
- Specialised spatial indexes for British National Grid
- Pre-computed location suggestions for UK places
- Optimised for Ordnance Survey and UK government data sources

**Regional Europe Optimisations**:
- Multi-language place name support
- European coordinate system support (ETRS89)
- Optimised for European Space Agency and national mapping agencies

**Global Mode Optimisations**:
- Distributed spatial indexing for global coverage
- Time zone aware temporal filtering
- Multi-language search capabilities
- Support for diverse coordinate reference systems

### Data Source Coverage

**UK-Only Mode Sources**:
- Ordnance Survey (OS) datasets
- UK government open data
- British research institutions
- UK environmental agencies

**Regional Europe Mode Sources**:
- European Space Agency (ESA)
- National mapping agencies across Europe
- European Environment Agency
- European research networks

**Global Mode Sources**:
- NASA and USGS datasets
- International satellite missions
- Global research collaborations
- National space agencies worldwide

---

## Performance Characteristics

| Tier | Avg Response Time | Fields Returned | Use Case |
|------|------------------|-----------------|----------|
| Free | <100ms | 23 fields | Discovery, evaluation |
| Paid | <200ms | 35+ fields | Professional planning |
| Enterprise | <500ms | 45+ fields | Complete governance |

---

## Rate Limits (Planned)

| Tier | Requests/Hour | Requests/Day | Concurrent Requests |
|------|---------------|--------------|-------------------|
| Free | 100 | 1,000 | 2 |
| Paid | 1,000 | 10,000 | 10 |
| Enterprise | Unlimited | Unlimited | 50 |

---

## Error Responses

### Standard Error Format
```json
{
  "error": {
    "code": "INVALID_PARAMETER",
    "message": "Invalid bbox parameter format",
    "details": "Expected format: west,south,east,north"
  }
}
```

### Common Error Codes
- `400` - Bad Request (invalid parameters)
- `404` - Not Found (endpoint or resource not found)
- `429` - Too Many Requests (rate limit exceeded)
- `500` - Internal Server Error (system error)

---

## Changelog

### Version 2.2.0 (Current)
- **Worldwide Coverage Implementation**: Added support for UK-only, Regional Europe, and Global geographic modes
- **Location-based Search**: New `/api/search/` endpoints with intelligent location resolution
- **Country Filtering**: Added ISO-3 country code filtering with `/api/search/?country=` parameter
- **Location Autocomplete**: New `/api/search/autocomplete/` endpoint for location suggestions
- **Enhanced Geographic Parameters**: Added `location`, `country`, and `radius` search parameters
- **Performance Optimisation**: Mode-specific database indexing and query optimisation
- **Location Metadata**: Enhanced response formats with resolved location data and geographic context

### Version 2.1.0
- Added tiered access model with Free/Paid/Enterprise tiers
- Enhanced metadata fields across all tiers
- Improved quality indicators and usage metrics
- Added comprehensive field documentation
- Implemented OGC API - Common and Features compliance
- Removed STAC references in favor of OGC standards
- Added OpenAPI 3.0 specification endpoint

### Version 2.0.0
- Added spatial search capabilities
- Implemented faceted search
- Added GeoJSON response support
- Enhanced pagination and filtering

---

## Support

For API support and questions:
- **Free Tier**: Community forums and documentation
- **Paid Tier**: Email support within 48 hours  
- **Enterprise Tier**: Dedicated support team, priority response

Contact: `api-support@whats-where.com`

---

*Last Updated: September 5, 2025*
*API Version: 2.2.0*