# API Reference

## Overview

The WhatsWhere GIS Platform API provides programmatic access to search and retrieve geospatial dataset metadata from multiple sources. The API follows RESTful principles, uses OGC-compliant endpoints, and returns JSON responses with a three-tier access model for optimal performance.

## Base URL

```
Development: http://localhost:8000/api
Staging: https://api-staging.yourdomainname.com/api  
Production: https://api.whats-where.com/api
```

**Note**: Replace `yourdomainname.com` with your actual domain when deploying to staging/production.

## Authentication

The API uses Bearer token authentication. Include your API key in the Authorization header:

```http
Authorization: Bearer YOUR_API_KEY
```

### Obtaining an API Key

1. Register for an account at the platform
2. Navigate to your dashboard
3. Click "Generate API Key" in the API section
4. Copy and securely store your API key

## Tiered Access Model

### Free Tier - Web Access Only
**Use Case**: Basic data discovery, evaluation purposes

**Limits**: 100 web searches/month, 0 API calls/month

**Access**: Web interface only, no programmatic API access

**Features**:
- Basic dataset information
- Quality indicators for trust building
- Usage metrics for social proof  
- Essential technical specifications
- Licensing and access information

### Starter Tier - Basic API Access
**Use Case**: Small projects, individual developers, testing integrations

**Limits**: 500 web searches/month, 1,000 API calls/month

**Overage Pricing**: $0.02 per additional API call

**Fields Included**: DatasetMinimalSerializer (23 core fields)
- Basic dataset information with API access
- Essential technical specifications
- Standard support

### Pro Tier - Professional API Access  
**Use Case**: Professional data assessment, project planning, business integrations

**Limits**: Unlimited web searches, 5,000 API calls/month

**Overage Pricing**: $0.02 per additional API call

**Fields Included**: DatasetListSerializer (35+ fields)
- Advanced quality metrics (accuracy, provenance)
- Complete temporal coverage information
- Detailed technical specifications
- Priority support and advanced features

### Enterprise Tier - High-Volume API Access
**Use Case**: Large-scale applications, automated systems, enterprise integrations

**Limits**: Unlimited web searches, 50,000 API calls/month

**Overage Pricing**: $0.01 per additional API call

**Fields Included**: DatasetEnhancedListSerializer (45+ fields)
- Complete provenance and governance metadata
- Full spatial geometries (GeoJSON)
- OGC compliance metadata
- Dedicated support and custom integrations

## Rate Limiting

Rate limits are enforced based on your subscription tier:

| Tier | Monthly API Calls | Hourly Rate Limit* | Overage Price |
|------|------------------|-------------------|---------------|
| Free | 0 | No API access | N/A |
| Starter | 1,000 | ~1-2 per hour | $0.02/call |
| Pro | 5,000 | ~7 per hour | $0.02/call |
| Enterprise | 50,000 | ~70 per hour | $0.01/call |

*Hourly rate limits are calculated as monthly limit ÷ (30 days × 24 hours)

Rate limit headers are included in all responses:
- `X-RateLimit-Limit`: Maximum requests allowed
- `X-RateLimit-Remaining`: Requests remaining
- `X-RateLimit-Reset`: Unix timestamp when limit resets

## Endpoints

### Dataset Search

Search for datasets using various filters and spatial queries.

#### Endpoint
```
GET /datasets/search/
```

#### Parameters

| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `q` | string | No | Full-text search query | `satellite imagery` |
| `location` | string | No | Location name or postcode for spatial search | `Edinburgh` or `SW1A 1AA` |
| `country_code` | string | No | Filter location geocoding by country (ISO code) | `GB`, `FR`, `US`, `DE` |
| `bbox` | string | No | Bounding box filter (west,south,east,north) | `-2.5,51.3,-2.3,51.5` |
| `buffer_km` | float | No | Buffer radius in kilometers for location search | `10` |
| `data_type` | string | No | Filter by data type | `raster`, `vector`, `timeseries`, `3d`, `tabular` |
| `format` | string | No | Filter by file format | `GeoTIFF`, `Shapefile`, `GeoJSON` |
| `licensing` | string | No | Filter by license type | `open`, `commercial`, `restricted` |
| `source` | string | No | Filter by data source | `NASA`, `USGS`, `Ordnance Survey` |
| `has_api` | boolean | No | Filter datasets with API access | `true` or `false` |
| `has_download` | boolean | No | Filter datasets with direct download | `true` or `false` |
| `min_quality` | integer | No | Minimum quality score (0-100) | `80` |
| `max_quality` | integer | No | Maximum quality score (0-100) | `100` |
| `min_scale` | integer | No | Minimum map scale denominator | `1000` |
| `max_scale` | integer | No | Maximum map scale denominator | `50000` |
| `temporal_start` | date | No | Start of temporal coverage (ISO 8601) | `2020-01-01` |
| `temporal_end` | date | No | End of temporal coverage (ISO 8601) | `2023-12-31` |
| `coverage_area` | string | No | Geographic coverage area | `uk`, `global`, `europe` |
| `resolution` | string | No | Spatial resolution | `high`, `medium`, `low` |
| `coordinate_system` | string | No | Coordinate reference system | `EPSG:4326`, `EPSG:27700` |
| `limit` | integer | No | Results per page (max 100, default 20) | `50` |
| `offset` | integer | No | Pagination offset | `100` |
| `ordering` | string | No | Sort order | `relevance`, `-last_updated`, `quality_score` |

#### Example Request

```bash
curl -X GET "http://localhost:8000/api/datasets/search/?q=elevation&data_type=raster&location=Bristol&buffer_km=20&has_download=true&limit=10" \
  -H "Authorization: Bearer YOUR_API_KEY"
```

#### Example Response

```json
{
  "total_count": 42,
  "next": "http://localhost:8000/api/datasets/search/?offset=10&limit=10",
  "previous": null,
  "results": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "title": "UK Digital Elevation Model - 5m Resolution",
      "description": "High-resolution digital terrain model covering the United Kingdom",
      "data_type": "raster",
      "formats_available": ["GeoTIFF", "ASCII Grid"],
      "licensing": "open",
      "quality_score": 95,
      "last_updated": "2023-08-15T10:30:00Z",
      "temporal_coverage": {
        "start": "2020-01-01",
        "end": "2023-12-31"
      },
      "spatial_coverage": {
        "bbox": [-8.5, 49.5, 2.0, 61.0],
        "coverage_area": "uk"
      },
      "access_methods": ["download", "wms", "api"],
      "download_url": "https://api.example.com/datasets/dem-uk-5m/download",
      "source_organisation": "Ordnance Survey",
      "contact_email": "data@os.uk"
    }
  ],
  "facets": {
    "data_type": {
      "raster": 28,
      "vector": 14
    },
    "licensing": {
      "open": 35,
      "commercial": 7
    },
    "source": {
      "Ordnance Survey": 15,
      "NASA": 12,
      "USGS": 8
    }
  },
  "query": {
    "text": "elevation",
    "location": "Bristol",
    "geocoded_location": {
      "lat": 51.4545,
      "lon": -2.5879,
      "display_name": "Bristol, England, United Kingdom",
      "type": "city",
      "country_code": "GB",
      "country_name": "United Kingdom",
      "admin_hierarchy": {
        "level_1": "England",
        "level_2": "Bristol"
      },
      "confidence_score": 0.98
    }
  }
}
```

### Dataset Detail

Get detailed information about a specific dataset.

#### Endpoint
```
GET /datasets/datasets/{id}/
```

#### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `id` | UUID | Yes | Dataset unique identifier |

#### Example Request

```bash
curl -X GET "http://localhost:8000/api/datasets/datasets/550e8400-e29b-41d4-a716-446655440000/" \
  -H "Authorization: Bearer YOUR_API_KEY"
```

### Spatial Search

Perform spatial queries using geometry. **Recommended method is POST** for complex geometries.

#### Primary Endpoint (Recommended)
```
POST /datasets/spatial/
```

#### Request Body

Send GeoJSON geometry and parameters as JSON:

```json
{
  "geometry": {
    "type": "Polygon",
    "coordinates": [
      [
        [-2.5, 51.3],
        [-2.3, 51.3], 
        [-2.3, 51.5],
        [-2.5, 51.5],
        [-2.5, 51.3]
      ]
    ]
  },
  "spatial_op": "intersects",
  "buffer_m": 1000,
  "limit": 50,
  "offset": 0
}
```

#### Parameters

| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `geometry` | GeoJSON | Yes | Search geometry (coordinates as [lon, lat]) | See example above |
| `spatial_op` | string | No | Spatial operation (default: intersects) | `intersects`, `contains`, `within` |
| `buffer_m` | float | No | Buffer distance in metres | `1000` |
| `limit` | integer | No | Maximum results (default 20, max 100) | `50` |
| `offset` | integer | No | Pagination offset | `0` |

#### Example Request

```bash
curl -X POST "http://localhost:8000/api/datasets/spatial/" \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "geometry": {
      "type": "Point",
      "coordinates": [-2.5, 51.4]
    },
    "spatial_op": "intersects",
    "buffer_m": 5000
  }'
```

#### Legacy GET Support

```
GET /datasets/spatial/
```

**⚠️ Important Limitations for GET Requests:**

| Constraint | Limit | Recommendation |
|------------|-------|----------------|
| **Maximum URL Length** | 8,192 characters | Use POST for complex geometries |
| **GeoJSON Encoding** | URL-encoded JSON string | Use POST to avoid encoding issues |
| **Polygon Complexity** | Max 50 coordinate pairs | Use POST for complex polygons |

#### GET Parameters

| Parameter | Type | Required | Description | Encoding Example |
|-----------|------|----------|-------------|------------------|
| `geometry` | string | Yes | URL-encoded GeoJSON | `%7B%22type%22%3A%22Point%22%2C%22coordinates%22%3A%5B-2.5%2C51.4%5D%7D` |
| `spatial_op` | string | No | Spatial operation | `intersects` |
| `buffer_m` | float | No | Buffer distance in metres | `1000` |

#### GET Example Request

```bash
# Simple point geometry (URL-encoded)
curl -X GET "http://localhost:8000/api/datasets/spatial/?geometry=%7B%22type%22%3A%22Point%22%2C%22coordinates%22%3A%5B-2.5%2C51.4%5D%7D&spatial_op=intersects&buffer_m=1000" \
  -H "Authorization: Bearer YOUR_API_KEY"
```

**Note**: All coordinates use GeoJSON format [longitude, latitude] as per RFC 7946.

### Autocomplete Suggestions

Get search suggestions and autocomplete for locations, datasets, and themes.

#### Endpoint
```
GET /search/autocomplete/
```

#### Parameters

| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `q` | string | Yes | Search query (minimum 2 characters) | `london` or `satellite` |
| `type` | string | No | Suggestion type filter | `all`, `locations`, `titles`, `themes` |
| `limit` | integer | No | Maximum number of suggestions (default 15) | `10` |
| `country_code` | string | No | Filter location suggestions by country | `GB`, `FR`, `US` |
| `country` | string | No | Alternative country filter (backwards compatibility) | `GB` |
| `bbox` | string | No | Restrict location geocoding to bounding box (west,south,east,north) | `-2.5,51.3,-2.3,51.5` |

#### Example Request

```bash
curl -X GET "http://localhost:8000/api/search/autocomplete/?q=paris&type=locations&country_code=FR&limit=5" \
  -H "Authorization: Bearer YOUR_API_KEY"

# Example with bounding box restriction
curl -X GET "http://localhost:8000/api/search/autocomplete/?q=london&type=locations&bbox=-0.5,51.3,0.2,51.7&limit=10" \
  -H "Authorization: Bearer YOUR_API_KEY"
```

#### Example Response

```json
{
  "suggestions": [
    {
      "text": "Paris, Île-de-France, France",
      "type": "location",
      "place_type": "city",
      "coordinates": [2.3522, 48.8566],
      "lat": 48.8566,
      "lon": 2.3522,
      "country_code": "FR",
      "country_name": "France",
      "admin_hierarchy": {
        "level_1": "Île-de-France",
        "level_2": "Paris"
      },
      "confidence_score": 0.95
    },
    {
      "text": "Satellite imagery",
      "type": "theme",
      "frequency": 42
    }
  ],
  "query": "paris",
  "suggestion_types": {
    "titles": 0,
    "themes": 1,
    "locations": 1
  }
}
```

#### Location Response Fields

| Field | Type | Description |
|-------|------|-------------|
| `coordinates` | array | GeoJSON format [longitude, latitude] (only included if both lat/lon are valid numbers) |
| `lat` | float | Latitude (convenience field) |
| `lon` | float | Longitude (convenience field) |
| `country_code` | string | ISO country code (e.g., "GB", "FR") |
| `country_name` | string | Full country name |
| `admin_hierarchy` | object | Administrative divisions |
| `confidence_score` | float | Data quality confidence (0-1) |

#### Enhanced Geocoding System

The API uses an intelligent geocoding service with the following features:

- **Provider Cascading**: Multiple geocoding providers with automatic fallback
- **Intelligent Caching**: Results cached with TTL and usage analytics for improved performance
- **Country-aware Indexing**: Consistent handling of country codes with normalization
- **Confidence Scoring**: Provider-specific confidence thresholds ensure quality results
- **Global Support**: International address patterns and multilingual place names
- **Configurable Settings**: Adjustable cache TTL, confidence thresholds, and timeout settings

### Popular Datasets

Get trending and popular datasets.

#### Endpoint
```
GET /datasets/datasets/popular/
```

#### Parameters

| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `period` | string | No | Time period for popularity | `day`, `week`, `month`, `all` |
| `limit` | integer | No | Number of results (max 100) | `20` |

### Platform Statistics

Get platform statistics including total datasets, data sources, and available formats.

#### Endpoint
```
GET /datasets/datasets/statistics/
```

#### Parameters

No parameters required.

#### Rate Limiting

- **Development**: 10,000 requests/hour for anonymous users
- **Production**: Based on subscription tier

#### Frontend Caching

The frontend implements intelligent caching for this endpoint:
- **Cache Duration**: 1 hour (3600000ms)
- **Storage**: localStorage with key `dashboard_stats_cache`
- **Fallback**: Shows cached data with timestamp on API failure
- **Expiration**: Automatic cache invalidation after 1 hour

#### Example Request

```bash
curl -X GET "http://localhost:8000/api/datasets/datasets/statistics/" \
  -H "Authorization: Bearer YOUR_API_KEY"
```

#### Example Response

```json
{
  "total_datasets": 0,
  "data_sources": [],
  "available_formats": [],
  "temporal_range": {
    "min_date": null,
    "max_date": null
  },
  "countries_covered": 0
}
```

#### Response Fields

| Field | Type | Description |
|-------|------|-------------|
| `total_datasets` | integer | Total number of available datasets |
| `data_sources` | array | List of active data source names |
| `available_formats` | array | List of supported data formats |
| `temporal_range` | object | Date range of available data |
| `countries_covered` | integer | Number of countries with data coverage |

#### Error Handling

- **429 Rate Limit**: Check rate limit headers and retry after specified time
- **500 Server Error**: Frontend automatically falls back to cached data
- **Network Error**: Cached data displayed with "Last updated" timestamp

### Analytics Dashboard

Get dataset analytics and usage statistics (Professional/Enterprise tiers only).

#### Endpoint
```
GET /datasets/datasets/analytics/
```

#### Parameters

| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `period` | string | No | Analysis period | `day`, `week`, `month` |
| `include_charts` | boolean | No | Include chart data | `true` |

## User Management Endpoints

### User Registration

Register a new user account.

#### Endpoint
```
POST /users/register/
```

#### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `email` | string | Yes | User email address |
| `password` | string | Yes | Password (minimum 8 characters) |
| `first_name` | string | No | First name |
| `last_name` | string | No | Last name |
| `organisation` | string | No | Organisation name |

### User Login

Authenticate and receive JWT tokens.

#### Endpoint
```
POST /users/login/
```

#### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `email` | string | Yes | User email address |
| `password` | string | Yes | User password |

### User Profile

Get or update user profile information.

#### Endpoints
```
GET /users/profile/
PUT /users/profile/
```

### API Key Management

Refresh user API key.

#### Endpoint
```
POST /users/refresh-api-key/
```

### Usage Statistics

Get user API usage statistics.

#### Endpoints
```
GET /users/usage-stats/
GET /users/api-usage/
```

## Billing Endpoints

### Products and Pricing

Get available subscription products.

#### Endpoint
```
GET /billing/products/
```

### Subscription Management

#### Create Checkout Session
```
POST /billing/checkout/create-session/
```

#### Customer Portal Session
```
POST /billing/portal/create-session/
```

#### Subscription Status
```
GET /billing/subscription/status/
```

#### Cancel Subscription
```
POST /billing/subscription/cancel/
```

## Ordnance Survey Downloads

### OS OpenData Products

Get available Ordnance Survey open data products.

#### Endpoint
```
GET /os/opendata/products/
```

### OS Downloads by Product

Get download links for specific OS products.

#### Endpoint
```
GET /os/opendata/downloads/{product_id}/
```

### OS Area Downloads

Get downloads filtered by geographic area.

#### Endpoint
```
GET /os/opendata/area-downloads/
```

### National Grid Squares

Get UK National Grid square information.

#### Endpoint
```
GET /os/grid-squares/
```

## OGC Compliant Endpoints

The platform provides OGC API - Features compliant endpoints for standards-based access.

### OGC Landing Page

Get API capabilities and links.

#### Endpoint
```
GET /ogc/
```

### OGC Collections

List available feature collections.

#### Endpoint
```
GET /ogc/collections
```

### Collection Items

Get items from a specific collection.

#### Endpoint
```
GET /ogc/collections/{collection_id}/items
```

### Feature Detail

Get details of a specific feature.

#### Endpoint
```
GET /ogc/collections/{collection_id}/items/{feature_id}
```

## Error Handling

The API uses conventional HTTP response codes:

| Status Code | Meaning |
|-------------|---------|
| 200 | OK - Request succeeded |
| 201 | Created - Resource created successfully |
| 400 | Bad Request - Invalid parameters |
| 401 | Unauthorized - Invalid or missing API key |
| 403 | Forbidden - Access denied |
| 404 | Not Found - Resource not found |
| 429 | Too Many Requests - Rate limit exceeded |
| 500 | Internal Server Error - Server error |

### Error Response Format

```json
{
  "error": {
    "code": "INVALID_PARAMETERS",
    "message": "The request contains invalid parameters",
    "details": {
      "bbox": ["Invalid bounding box format"]
    }
  }
}
```

## Pagination

All list endpoints support pagination using `limit` and `offset` parameters:

- `limit`: Number of results per page (default: 20, max: 100)
- `offset`: Number of results to skip

Responses include pagination metadata:

```json
{
  "total_count": 1500,
  "next": "http://localhost:8000/api/datasets/search/?offset=20&limit=20",
  "previous": null,
  "results": [...]
}
```

## CORS and Security

The API includes appropriate CORS headers for web applications and implements:

- Rate limiting per API key
- Input validation and sanitization  
- SQL injection prevention
- XSS protection headers
- HTTPS enforcement in production

## SDKs and Libraries

Official SDKs are available for:

- Python: `whatswhereapi-python` 
- JavaScript/Node.js: `whatswhereapi-js`
- R: `whatswhereapi-r`

## Support

For API support and questions:

- Documentation: [API Documentation](../README.md)
- Email: api-support@whats-where.com
- GitHub Issues: [Project Repository]

---

**Last Updated**: August 2025  
**API Version**: v1  
**Documentation Version**: 1.0