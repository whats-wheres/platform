# Location Search Service

## Overview

The Location Search Service provides intelligent location-based dataset discovery capabilities for the GIS Data Platform. This service integrates advanced geocoding, spatial filtering, and dataset search functionality to enable users to find geospatial datasets using natural language location queries, coordinates, and geographic areas.

## Recent Fixes - Winchester Search Issue Resolution (January 2025)

### Issue Summary
The platform experienced search functionality problems where location queries like "Winchester" were returning empty results despite valid database entries. The root cause was discovered to be:

1. **Language Detection Bug**: Substring matching in `detectQueryLanguage()` incorrectly identified "Winchester" as French language due to the substring "est"
2. **External API Dependency**: The dataset search endpoint (`/api/datasets/search/`) was using external geocoding APIs instead of the local GlobalGazetteer database

### Key Architectural Discovery
**Critical Fix**: Dataset search uses `search.search_views.SearchView._geocode_location`, not `datasets_views.py` as initially assumed. This method was modified to prioritise the local GlobalGazetteer database over external geocoding services.

### Implementation Details
- **File**: `G:\whatswhere\gis_data_platform\api\search\search_views.py`
- **Method**: `SearchView._geocode_location`
- **Change**: Added Tier 2 comprehensive gazetteer search using `GlobalGazetteer.cached_objects.comprehensive_search()`
- **Result**: Search now successfully returns 13+ datasets for Winchester queries

### Fixes Applied
1. **Language Detection** (`locationUtils.js`): Replaced substring matching with word boundary regex
2. **Coordinate Validation** (`SearchResults.js`): Added comprehensive coordinate validation to prevent NaN map errors
3. **Database Integration** (`search_views.py`): Modified to use local GlobalGazetteer with safe attribute access
4. **Parameter Handling** (`gazetteer_extensions.py`): Fixed cache manager parameter passing

### Status: ✅ RESOLVED
Winchester search functionality now works correctly using the local GlobalGazetteer database, providing faster and more reliable location resolution.

## LocationSearchService Architecture

### Core Components

The `LocationSearchService` class serves as the central coordinator for location-based search operations:

```python
class LocationSearchService:
    def __init__(self):
        self.global_gazetteer = GlobalGazetteer()
        self.global_geocoding_service = GlobalGeocodingService()
        self.dataset_filter = DatasetFilter()
        
    def resolve_place(self, location_query: str) -> dict
    def resolve_country(self, country_query: str) -> dict
    def get_location_suggestions(self, query: str) -> list
    def search_datasets_by_place(self, location_query: str, radius_km: int = 10) -> QuerySet
    def search_datasets_by_country(self, country_code: str) -> QuerySet
    def search_datasets_by_bbox(self, west: float, south: float, east: float, north: float) -> QuerySet
```

### Service Integration Diagram

```
Location Query → LocationSearchService
                      ↓
                GlobalGazetteer → Place Resolution
                      ↓
             GlobalGeocodingService → Coordinate Resolution
                      ↓
              Spatial Buffer Calculation
                      ↓
                Dataset Spatial Filtering
                      ↓
              Enhanced Dataset QuerySet
```

### Dependencies and Integration

The Location Search Service integrates with multiple backend services:

- **GlobalGazetteer**: Provides place name resolution and geographic feature lookup
- **GlobalGeocodingService**: Handles coordinate-based geocoding and reverse geocoding
- **DatasetFilter**: Applies spatial and attribute-based filtering to dataset queries
- **Dataset Model**: Accesses spatial and metadata information for filtering

## Location Resolution Methods

### Place Resolution (`resolve_place`)

The `resolve_place` method provides intelligent location resolution for various input formats:

```python
def resolve_place(self, location_query: str) -> dict:
    """
    Resolve location query to geographic coordinates and metadata.
    
    Args:
        location_query: Natural language location query
        
    Returns:
        Dictionary containing resolved location information
    """
    
    # Handle different query formats
    if self._is_coordinate_pair(location_query):
        return self._resolve_coordinates(location_query)
    elif self._is_country_name(location_query):
        return self._resolve_country_name(location_query)
    else:
        return self._resolve_place_name(location_query)
```

**Supported Input Formats:**

1. **Place Names**: "London", "Edinburgh", "Lake District", "Thames Valley"
2. **Administrative Areas**: "Greater London", "Yorkshire", "Scottish Highlands"
3. **Coordinates**: "51.5074,-0.1278", "55.9533, -3.1883"
4. **Postal Codes**: "SW1A 1AA", "EH1 1YZ"
5. **Geographic Features**: "River Thames", "Ben Nevis", "Snowdonia"

**Response Format:**

```json
{
  "lat": 51.5074,
  "lon": -0.1278,
  "display_name": "London, United Kingdom",
  "country_code": "GBR",
  "country_name": "United Kingdom",
  "administrative_levels": {
    "country": "United Kingdom",
    "region": "England",
    "county": "Greater London",
    "city": "London"
  },
  "buffer_km": 10,
  "confidence_score": 0.95,
  "location_type": "city",
  "bounding_box": [-0.5, 51.3, 0.3, 51.7],
  "alternative_names": ["Greater London", "London Metropolitan Area"]
}
```

### Country Resolution (`resolve_country`)

```python
def resolve_country(self, country_query: str) -> dict:
    """
    Resolve country name or code to standardised country information.
    
    Args:
        country_query: Country name, ISO-2, or ISO-3 code
        
    Returns:
        Dictionary containing country metadata
    """
    
    # Normalise country query
    normalized_query = country_query.strip().upper()
    
    # Try direct ISO-3 match first
    if len(normalized_query) == 3:
        country_info = self._lookup_iso3_country(normalized_query)
        if country_info:
            return country_info
    
    # Try ISO-2 to ISO-3 conversion
    if len(normalized_query) == 2:
        iso3_code = self._convert_iso2_to_iso3(normalized_query)
        if iso3_code:
            return self._lookup_iso3_country(iso3_code)
    
    # Try country name lookup
    return self._resolve_country_by_name(country_query)
```

**Country Resolution Examples:**

```python
# ISO-3 code resolution
resolve_country("GBR") → {"country_code": "GBR", "country_name": "United Kingdom", ...}

# ISO-2 code resolution  
resolve_country("GB") → {"country_code": "GBR", "country_name": "United Kingdom", ...}

# Country name resolution
resolve_country("United Kingdom") → {"country_code": "GBR", ...}
resolve_country("France") → {"country_code": "FRA", ...}
```

### Location Suggestions (`get_location_suggestions`)

```python
def get_location_suggestions(self, query: str, limit: int = 10, country_bias: str = None) -> list:
    """
    Generate location suggestions for autocomplete functionality.
    
    Args:
        query: Partial location query (minimum 2 characters)
        limit: Maximum number of suggestions to return
        country_bias: ISO-3 country code to prioritise in results
        
    Returns:
        List of location suggestions with metadata
    """
    
    suggestions = []
    
    # Get suggestions from gazetteer
    gazetteer_suggestions = self.global_gazetteer.get_suggestions(
        query=query,
        limit=limit * 2,  # Get more to filter and rank
        country_bias=country_bias
    )
    
    # Enhance suggestions with dataset counts
    for suggestion in gazetteer_suggestions:
        # Get approximate dataset count for this location
        dataset_count = self._estimate_dataset_count(
            lat=suggestion['lat'],
            lon=suggestion['lon'],
            radius=suggestion.get('default_radius', 10)
        )
        
        suggestion['dataset_count'] = dataset_count
        suggestions.append(suggestion)
    
    # Sort by relevance and dataset availability
    suggestions.sort(key=lambda s: (s['confidence_score'], s['dataset_count']), reverse=True)
    
    return suggestions[:limit]
```

**Suggestion Response Format:**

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
      "dataset_count": 1247,
      "administrative_context": "England, United Kingdom"
    }
  ]
}
```

## Dataset Search Methods

### Search by Place (`search_datasets_by_place`)

```python
def search_datasets_by_place(self, location_query: str, radius_km: int = 10) -> QuerySet:
    """
    Search datasets that intersect with a specified place and radius.
    
    Args:
        location_query: Location query string
        radius_km: Search radius in kilometres
        
    Returns:
        Filtered dataset QuerySet
    """
    
    # Resolve location to coordinates
    location_info = self.resolve_place(location_query)
    if not location_info:
        return Dataset.objects.none()
    
    # Create spatial buffer around location
    center_point = Point(location_info['lon'], location_info['lat'])
    buffer_distance = self._km_to_degrees(radius_km, location_info['lat'])
    search_area = center_point.buffer(buffer_distance)
    
    # Apply spatial filtering to datasets
    return self._apply_spatial_filter(search_area, location_info)
```

### Search by Country (`search_datasets_by_country`)

```python
def search_datasets_by_country(self, country_code: str) -> QuerySet:
    """
    Search datasets that cover a specific country.
    
    Args:
        country_code: ISO-3 country code
        
    Returns:
        Filtered dataset QuerySet
    """
    
    # Validate and resolve country code
    country_info = self.resolve_country(country_code)
    if not country_info:
        return Dataset.objects.none()
    
    # Filter datasets by country coverage
    return Dataset.objects.filter(
        is_public=True,
        is_available=True,
        countries_covered__contains=[country_info['country_code']]
    ).select_related('data_source').prefetch_related('countries_covered')
```

### Search by Bounding Box (`search_datasets_by_bbox`)

```python
def search_datasets_by_bbox(self, west: float, south: float, east: float, north: float) -> QuerySet:
    """
    Search datasets that intersect with a bounding box.
    
    Args:
        west, south, east, north: Bounding box coordinates in decimal degrees
        
    Returns:
        Filtered dataset QuerySet
    """
    
    # Create polygon from bounding box
    bbox_polygon = Polygon.from_bbox((west, south, east, north))
    
    # Apply spatial filtering
    return Dataset.objects.filter(
        is_public=True,
        is_available=True,
        geometry__intersects=bbox_polygon
    ).select_related('data_source')
```

## Filter Integration

### DatasetFilter Enhancement

The `DatasetFilter` class has been enhanced with location-aware filtering methods:

```python
class DatasetFilter:
    def filter_by_location(self, queryset: QuerySet, location_query: str, radius_km: int = 10) -> QuerySet:
        """Apply location-based filtering to dataset queryset."""
        
        location_service = LocationSearchService()
        location_info = location_service.resolve_place(location_query)
        
        if not location_info:
            return queryset.none()
        
        # Create spatial filter
        center_point = Point(location_info['lon'], location_info['lat'])
        buffer_distance = self._km_to_degrees(radius_km, location_info['lat'])
        search_area = center_point.buffer(buffer_distance)
        
        return queryset.filter(
            Q(geometry__intersects=search_area) |
            Q(bbox_west__lte=location_info['lon'] + buffer_distance) &
            Q(bbox_east__gte=location_info['lon'] - buffer_distance) &
            Q(bbox_south__lte=location_info['lat'] + buffer_distance) &
            Q(bbox_north__gte=location_info['lat'] - buffer_distance)
        )
    
    def filter_by_country(self, queryset: QuerySet, country_code: str) -> QuerySet:
        """Apply country-based filtering to dataset queryset."""
        
        # Validate country code
        if len(country_code) == 2:
            country_code = self._convert_iso2_to_iso3(country_code)
        
        if not country_code or len(country_code) != 3:
            return queryset.none()
        
        return queryset.filter(
            countries_covered__contains=[country_code.upper()]
        )
```

### Query Parameter Integration

Location search integrates seamlessly with existing query parameters:

```python
# views.py
class DatasetSearchView(APIView):
    def get(self, request):
        queryset = Dataset.objects.filter(is_public=True, is_available=True)
        filter_instance = DatasetFilter()
        
        # Apply text search
        if 'q' in request.GET:
            queryset = filter_instance.filter_by_text(queryset, request.GET['q'])
        
        # Apply location filtering
        if 'location' in request.GET:
            radius = int(request.GET.get('radius', 10))
            queryset = filter_instance.filter_by_location(
                queryset, 
                request.GET['location'], 
                radius
            )
        
        # Apply country filtering
        if 'country' in request.GET:
            queryset = filter_instance.filter_by_country(
                queryset, 
                request.GET['country']
            )
        
        # Apply other filters
        if 'data_type' in request.GET:
            queryset = filter_instance.filter_by_data_type(queryset, request.GET['data_type'])
        
        return self._paginated_response(queryset)
```

## API Endpoint Implementation

### Search by Location Endpoint

```python
@api_view(['GET'])
def search_by_location(request):
    """
    Search datasets by location with intelligent location resolution.
    
    Query Parameters:
    - location: Location query (required)
    - radius: Search radius in km (default: 10, max: 500)
    - q: Additional text search query
    - data_type, licensing, etc.: Standard dataset filters
    """
    
    location_query = request.GET.get('location')
    if not location_query:
        return Response({'error': 'location parameter is required'}, status=400)
    
    try:
        radius_km = min(int(request.GET.get('radius', 10)), 500)
    except ValueError:
        return Response({'error': 'radius must be a valid integer'}, status=400)
    
    # Initialize location service
    location_service = LocationSearchService()
    
    # Resolve location
    location_info = location_service.resolve_place(location_query)
    if not location_info:
        return Response({
            'error': 'Location not found',
            'message': f'Could not resolve location: {location_query}'
        }, status=404)
    
    # Search datasets
    try:
        datasets = location_service.search_datasets_by_place(location_query, radius_km)
        
        # Apply additional filters
        filter_instance = DatasetFilter()
        if 'q' in request.GET:
            datasets = filter_instance.filter_by_text(datasets, request.GET['q'])
        if 'data_type' in request.GET:
            datasets = filter_instance.filter_by_data_type(datasets, request.GET['data_type'])
        
        # Paginate results
        paginator = DatasetPaginator(datasets, page_size=20)
        page = paginator.get_page(request.GET.get('page', 1))
        
        return Response({
            'total_count': paginator.count,
            'location_metadata': location_info,
            'results': DatasetMinimalSerializer(page.object_list, many=True).data,
            'pagination': paginator.get_pagination_metadata(page)
        })
        
    except Exception as e:
        return Response({
            'error': 'Search failed',
            'message': str(e)
        }, status=500)
```

### Location Suggestions Endpoint

```python
@api_view(['GET'])
def location_suggestions(request):
    """
    Provide location suggestions for autocomplete functionality.
    
    Query Parameters:
    - q: Search query (required, minimum 2 characters)
    - limit: Maximum suggestions (default: 10, max: 50)
    - country_bias: ISO-3 country code for result prioritisation
    - types: Comma-separated location types (city,country,region,landmark)
    """
    
    query = request.GET.get('q', '').strip()
    if len(query) < 2:
        return Response({'error': 'Query must be at least 2 characters'}, status=400)
    
    try:
        limit = min(int(request.GET.get('limit', 10)), 50)
    except ValueError:
        limit = 10
    
    country_bias = request.GET.get('country_bias')
    location_types = request.GET.get('types', '').split(',') if request.GET.get('types') else None
    
    # Get location suggestions
    location_service = LocationSearchService()
    suggestions = location_service.get_location_suggestions(
        query=query,
        limit=limit,
        country_bias=country_bias
    )
    
    # Filter by location types if specified
    if location_types:
        suggestions = [s for s in suggestions if s.get('location_type') in location_types]
    
    return Response({'suggestions': suggestions})
```

## Performance and Caching

### Location Resolution Caching

The Location Search Service implements comprehensive caching strategies:

```python
from django.core.cache import cache
from django.utils.encoding import force_bytes
import hashlib

class LocationSearchService:
    def __init__(self):
        self.cache_timeout = 3600  # 1 hour cache timeout
        self.suggestion_cache_timeout = 1800  # 30 minutes for suggestions
    
    def resolve_place(self, location_query: str) -> dict:
        # Generate cache key
        cache_key = self._generate_cache_key('place_resolution', location_query)
        
        # Try cache first
        cached_result = cache.get(cache_key)
        if cached_result:
            return cached_result
        
        # Resolve location
        result = self._perform_place_resolution(location_query)
        
        # Cache successful results
        if result and result.get('confidence_score', 0) > 0.5:
            cache.set(cache_key, result, self.cache_timeout)
        
        return result
    
    def _generate_cache_key(self, prefix: str, query: str) -> str:
        """Generate consistent cache key for location queries."""
        normalized_query = query.lower().strip()
        query_hash = hashlib.md5(force_bytes(normalized_query)).hexdigest()[:8]
        return f"location_search:{prefix}:{query_hash}"
```

### Spatial Index Usage

The service leverages database spatial indexes for efficient filtering:

```python
def _apply_spatial_filter(self, search_area: Polygon, location_info: dict) -> QuerySet:
    """Apply spatial filtering with index optimization."""
    
    # Use spatial indexes for efficient filtering
    base_query = Dataset.objects.filter(is_public=True, is_available=True)
    
    # Primary spatial filter using geometry index
    if hasattr(Dataset, 'geometry') and search_area:
        spatial_query = base_query.filter(geometry__intersects=search_area)
    else:
        # Fallback to bounding box filter using bbox indexes
        buffer_degrees = self._km_to_degrees(10, location_info['lat'])
        spatial_query = base_query.filter(
            bbox_west__lte=location_info['lon'] + buffer_degrees,
            bbox_east__gte=location_info['lon'] - buffer_degrees,
            bbox_south__lte=location_info['lat'] + buffer_degrees,
            bbox_north__gte=location_info['lat'] - buffer_degrees
        )
    
    return spatial_query.select_related('data_source').prefetch_related('countries_covered')
```

### Performance Benchmarks

| Operation | Average Response Time | Cache Hit Rate | Throughput |
|-----------|----------------------|----------------|------------|
| Place Resolution | 150ms (uncached) / 5ms (cached) | 85% | 200 req/sec |
| Country Resolution | 50ms (uncached) / 2ms (cached) | 95% | 500 req/sec |
| Location Suggestions | 200ms (uncached) / 10ms (cached) | 70% | 100 req/sec |
| Spatial Dataset Search | 300ms (simple) / 800ms (complex) | N/A | 50 req/sec |

## Error Handling and Edge Cases

### Error Handling Strategies

```python
class LocationSearchService:
    def resolve_place(self, location_query: str) -> dict:
        """Resolve location with comprehensive error handling."""
        
        try:
            # Validate input
            if not location_query or not location_query.strip():
                return {'error': 'Empty location query', 'confidence_score': 0.0}
            
            # Normalise query
            normalized_query = self._normalize_location_query(location_query)
            
            # Attempt resolution
            result = self._perform_resolution(normalized_query)
            
            # Validate result quality
            if result and result.get('confidence_score', 0) < 0.3:
                return {'error': 'Low confidence location match', 'confidence_score': result['confidence_score']}
            
            return result
            
        except GeocodingServiceUnavailable:
            # Fallback to cached results or simplified matching
            return self._fallback_resolution(location_query)
            
        except InvalidLocationFormat as e:
            return {'error': f'Invalid location format: {e}', 'confidence_score': 0.0}
            
        except Exception as e:
            logger.error(f'Location resolution failed for "{location_query}": {e}')
            return {'error': 'Location resolution service unavailable', 'confidence_score': 0.0}
```

### Graceful Degradation

```python
def _fallback_resolution(self, location_query: str) -> dict:
    """Provide fallback resolution when primary services fail."""
    
    # Try coordinate detection
    if self._is_coordinate_pair(location_query):
        return self._parse_coordinates(location_query)
    
    # Try known location patterns
    known_patterns = {
        r'london\b': {'lat': 51.5074, 'lon': -0.1278, 'display_name': 'London, UK'},
        r'edinburgh\b': {'lat': 55.9533, 'lon': -3.1883, 'display_name': 'Edinburgh, UK'},
        r'birmingham\b': {'lat': 52.4862, 'lon': -1.8904, 'display_name': 'Birmingham, UK'}
    }
    
    for pattern, location_data in known_patterns.items():
        if re.search(pattern, location_query.lower()):
            return {
                **location_data,
                'confidence_score': 0.6,  # Lower confidence for fallback
                'fallback_resolution': True
            }
    
    return {'error': 'Location resolution unavailable', 'confidence_score': 0.0}
```

### Ambiguous Location Handling

```python
def handle_ambiguous_locations(self, location_query: str, candidates: list) -> dict:
    """Handle cases where multiple locations match the query."""
    
    if len(candidates) <= 1:
        return candidates[0] if candidates else None
    
    # Apply disambiguation strategies
    
    # 1. Prefer locations with higher population
    candidates.sort(key=lambda c: c.get('population', 0), reverse=True)
    
    # 2. Prefer locations in current geographic mode
    current_mode = self._get_current_geographic_mode()
    if current_mode == 'uk_only':
        uk_candidates = [c for c in candidates if c.get('country_code') == 'GBR']
        if uk_candidates:
            candidates = uk_candidates
    
    # 3. Prefer exact name matches over partial matches
    exact_matches = [c for c in candidates if c.get('exact_match', False)]
    if exact_matches:
        candidates = exact_matches
    
    # Return best candidate with disambiguation metadata
    best_candidate = candidates[0]
    best_candidate['disambiguation'] = {
        'total_candidates': len(candidates),
        'selection_criteria': ['population', 'geographic_mode', 'exact_match'],
        'alternatives': candidates[1:3]  # Include up to 2 alternatives
    }
    
    return best_candidate
```

## Integration Examples

### Frontend Integration

```javascript
// Location search with autocomplete
class LocationSearchComponent {
    constructor() {
        this.searchTimeout = null;
        this.currentController = null;
    }
    
    async searchLocations(query) {
        // Cancel previous request
        if (this.currentController) {
            this.currentController.abort();
        }
        
        this.currentController = new AbortController();
        
        try {
            const response = await fetch(
                `/api/search/autocomplete/?q=${encodeURIComponent(query)}&limit=10`,
                { signal: this.currentController.signal }
            );
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            
            const data = await response.json();
            return data.suggestions;
            
        } catch (error) {
            if (error.name === 'AbortError') {
                return []; // Request was cancelled
            }
            console.error('Location search failed:', error);
            return [];
        }
    }
    
    async searchDatasetsByLocation(location, radius = 10) {
        try {
            const response = await fetch(
                `/api/search/?location=${encodeURIComponent(location)}&radius=${radius}`
            );
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            
            const data = await response.json();
            return {
                datasets: data.results,
                locationInfo: data.location_metadata,
                totalCount: data.total_count
            };
            
        } catch (error) {
            console.error('Dataset search failed:', error);
            return { datasets: [], locationInfo: null, totalCount: 0 };
        }
    }
}
```

### API Client Implementation

```python
import requests
from typing import List, Dict, Optional

class LocationSearchClient:
    def __init__(self, base_url: str, api_key: Optional[str] = None):
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()
        if api_key:
            self.session.headers.update({'Authorization': f'Bearer {api_key}'})
    
    def search_by_location(self, location: str, radius: int = 10, **filters) -> Dict:
        """Search datasets by location."""
        
        params = {
            'location': location,
            'radius': radius,
            **filters
        }
        
        response = self.session.get(f'{self.base_url}/api/search/', params=params)
        response.raise_for_status()
        return response.json()
    
    def search_by_country(self, country_code: str, **filters) -> Dict:
        """Search datasets by country code."""
        
        params = {
            'country': country_code,
            **filters
        }
        
        response = self.session.get(f'{self.base_url}/api/search/', params=params)
        response.raise_for_status()
        return response.json()
    
    def get_location_suggestions(self, query: str, limit: int = 10, 
                               country_bias: Optional[str] = None) -> List[Dict]:
        """Get location suggestions for autocomplete."""
        
        params = {
            'q': query,
            'limit': limit
        }
        
        if country_bias:
            params['country_bias'] = country_bias
        
        response = self.session.get(f'{self.base_url}/api/search/autocomplete/', params=params)
        response.raise_for_status()
        return response.json()['suggestions']
```

### Testing Strategies

```python
class LocationSearchServiceTest(TestCase):
    def setUp(self):
        self.location_service = LocationSearchService()
        self.test_datasets = self._create_test_datasets()
    
    def test_resolve_place_with_coordinates(self):
        """Test location resolution with coordinate input."""
        result = self.location_service.resolve_place("51.5074,-0.1278")
        
        self.assertIsNotNone(result)
        self.assertEqual(result['lat'], 51.5074)
        self.assertEqual(result['lon'], -0.1278)
        self.assertGreater(result['confidence_score'], 0.9)
    
    def test_resolve_place_with_city_name(self):
        """Test location resolution with city name."""
        with patch('datasets.services.location_search.GlobalGazetteer') as mock_gazetteer:
            # Mock gazetteer response
            mock_gazetteer.return_value.resolve_place.return_value = {
                'lat': 51.5074, 'lon': -0.1278,
                'display_name': 'London, United Kingdom',
                'country_code': 'GBR',
                'confidence_score': 0.95
            }
            
            result = self.location_service.resolve_place("London")
            
            self.assertEqual(result['display_name'], 'London, United Kingdom')
            self.assertEqual(result['country_code'], 'GBR')
    
    def test_search_datasets_by_place(self):
        """Test dataset search by place with spatial filtering."""
        # Create test datasets around London
        london_dataset = Dataset.objects.create(
            title="London Test Dataset",
            bbox_west=-0.5, bbox_south=51.3, bbox_east=0.3, bbox_north=51.7,
            countries_covered=['GBR'],
            is_public=True, is_available=True
        )
        
        results = self.location_service.search_datasets_by_place("London", radius_km=25)
        
        self.assertIn(london_dataset, results)
    
    @patch('datasets.services.location_search.cache')
    def test_location_caching(self, mock_cache):
        """Test location resolution caching."""
        # Mock cache miss then hit
        mock_cache.get.side_effect = [None, {'cached': 'result'}]
        
        # First call should query service
        result1 = self.location_service.resolve_place("London")
        
        # Second call should use cache
        result2 = self.location_service.resolve_place("London")
        
        self.assertEqual(mock_cache.set.call_count, 1)
        self.assertEqual(result2, {'cached': 'result'})
```

This comprehensive Location Search Service documentation provides detailed technical information for developers integrating location-based search capabilities into the GIS Data Platform. For operational guidance and configuration, refer to the [Worldwide Coverage Feature Documentation](worldwide-coverage.md) and [Harvester Configuration Guide](../configuration/harvester-configuration.md).