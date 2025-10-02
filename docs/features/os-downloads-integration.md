# OS Downloads API Premium Integration Documentation

## Overview

This document outlines the implementation of Phase 3 Premium Integration for the OS Downloads API, enabling advanced data package discovery and download capabilities for authorized users.

## Architecture

### Backend Infrastructure

The OS Downloads API integration is built around three core Django models and a comprehensive service layer:

#### Models (`api/datasets/datasets_models.py`)

1. **OSDataPackage**
   - Represents OS data products (OpenData vs Premium)
   - Fields: `name`, `description`, `is_premium`, `requires_auth`, `formats`, `themes`
   - Links to Dataset model via `datasets` foreign key relationship

2. **OSDataPackageVersion**  
   - Tracks versioned releases of data packages
   - Fields: `package`, `version`, `release_date`, `file_size`, `download_url`
   - Enables version-specific downloads and metadata tracking

3. **OSDownloadRequest**
   - Logs user download requests for analytics and quota management
   - Fields: `user`, `package_version`, `geographic_extent`, `status`, `download_url`
   - Tracks success/failure rates and user access patterns

#### Service Layer (`api/datasets/os_downloads_service.py`)

The `OSDownloadsService` class provides a comprehensive API wrapper with 719 lines of functionality:

**Core Methods:**
- `get_opendata_products()` - Fetches available OpenData products 
- `get_opendata_downloads()` - Gets direct download links for OpenData
- `get_data_packages()` - Retrieves Premium data packages (auth required)
- `get_package_versions()` - Lists available versions for a package
- `request_download()` - Initiates download request workflow

**Geographic Utilities:**
- `get_national_grid_squares()` - Converts bounding box to National Grid squares
- `validate_grid_square()` - Validates National Grid square format (e.g., "HP", "HT12")
- `bbox_to_grid_squares()` - Converts geographic bounds to OS grid system

**Authentication:**
- `authenticate()` - Handles OS API key validation
- `get_auth_headers()` - Prepares authenticated request headers
- Premium features require valid OS API credentials

## API Endpoints

### OpenData Endpoints (No Authentication)
```
GET /api/os/opendata/products/
GET /api/os/opendata/downloads/{product_id}/
GET /api/os/opendata/extent/{bbox}/
```

### Premium Endpoints (Authentication Required)
```
GET /api/os/premium/packages/
GET /api/os/premium/packages/{package_id}/versions/
POST /api/os/premium/download-request/
GET /api/os/premium/download-status/{request_id}/
```

## Geographic Area Processing

The integration supports precise geographic filtering using the OS National Grid system:

### National Grid Squares
- 100km squares (e.g., HP, HT, HU, HY)
- 10km squares (e.g., HP12, HT34)  
- 1km squares (e.g., HP1234, HT5678)

### Conversion Process
1. User selects area on map or searches location
2. Frontend sends bounding box coordinates (WGS84)
3. Backend converts to British National Grid (EPSG:27700)
4. System identifies relevant National Grid squares
5. API filters available data packages by geographic coverage

## Data Flow

### OpenData Workflow
1. User browses available OpenData products
2. System fetches current product list from OS API
3. User selects geographic area of interest
4. System identifies relevant National Grid squares
5. Direct download links provided (no authentication needed)

### Premium Workflow  
1. User authenticates with OS API credentials
2. System validates authentication and retrieves Premium packages
3. User selects data package and version
4. System creates download request with geographic filters
5. OS API processes request and provides download URL
6. System tracks request status and completion

## Authentication & Authorization

### OS API Key Management
- Premium features require valid OS API key
- Keys stored securely in Django settings
- Rate limiting applied per authentication tier
- Failed authentication logged for security monitoring

### User Access Control
- OpenData: No authentication required
- Premium: OS API key validation required
- Enterprise: Additional user verification steps

## Error Handling

### API Error Responses
- Invalid geographic extent: `400 Bad Request`
- Authentication failure: `401 Unauthorized` 
- Rate limit exceeded: `429 Too Many Requests`
- Data not available: `404 Not Found`
- Server errors: `500 Internal Server Error`

### Fallback Strategies
- Cache frequently requested data packages
- Graceful degradation to OpenData when Premium unavailable
- Retry logic with exponential backoff
- User-friendly error messages with suggested alternatives

## Performance Considerations

### Caching Strategy
- Cache OpenData product lists (1 hour TTL)
- Cache National Grid square mappings (24 hour TTL)
- Cache user authentication status (30 minutes TTL)

### Database Optimization
- Indexes on geographic fields and user lookups
- Partitioning of download request logs by date
- Periodic cleanup of expired download URLs

## Security Measures

### Data Protection
- API keys encrypted at rest
- Download URLs expire after configurable timeout
- Request logging for audit trails
- Rate limiting to prevent abuse

### Input Validation
- Geographic bounds validation
- National Grid square format checking
- File size and format verification
- Malicious payload detection

## Monitoring & Analytics

### Key Metrics
- Download request success/failure rates
- Geographic distribution of requests
- Popular data packages and formats
- API response times and error rates

### Logging
- All download requests logged with metadata
- Authentication attempts and failures tracked
- Geographic area access patterns recorded
- Performance metrics collected

## Migration Requirements

### Database Changes
```bash
# Create migration for new OS models
python manage.py makemigrations datasets

# Apply migration
python manage.py migrate datasets
```

### Environment Variables
```env
OS_API_KEY=your_os_api_key_here
OS_API_BASE_URL=https://api.os.uk/downloads/v1
OS_PREMIUM_ENABLED=true
```

## Testing Strategy

### Unit Tests
- Model validation and relationships
- Service method functionality
- Geographic conversion utilities
- Authentication workflows

### Integration Tests  
- End-to-end API workflows
- Geographic area filtering accuracy
- Premium authentication flows
- Error handling scenarios

### Performance Tests
- Large geographic area processing
- Concurrent download request handling
- API response time benchmarks
- Database query optimization validation

## Future Enhancements

### Planned Features
- Real-time download progress tracking
- Batch download capabilities for multiple areas
- Advanced geographic filtering (custom polygons)
- Integration with user account management
- Download history and favorites

### Scalability Improvements
- Async processing for large download requests
- CDN integration for popular datasets
- Load balancing for high-traffic periods
- Database sharding for request logs

## Configuration

### Django Settings
```python
# OS Downloads API Configuration
OS_DOWNLOADS_API = {
    'BASE_URL': 'https://api.os.uk/downloads/v1',
    'API_KEY': os.environ.get('OS_API_KEY'),
    'PREMIUM_ENABLED': True,
    'CACHE_TTL': 3600,  # 1 hour
    'MAX_GRID_SQUARES': 100,  # Limit per request
    'DOWNLOAD_TIMEOUT': 1800,  # 30 minutes
}
```

### Frontend Configuration
```javascript
// API endpoints configuration
const OS_API_CONFIG = {
    baseURL: '/api/os/',
    endpoints: {
        opendata: 'opendata/',
        premium: 'premium/',
        download: 'download-request/'
    }
};
```

This documentation provides the foundation for understanding and maintaining the OS Downloads API Premium Integration. The implementation is complete in the backend but requires frontend deployment and testing before full activation.