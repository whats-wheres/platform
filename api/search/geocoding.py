from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, List, Dict, Any
import requests
import logging
import time
import threading
from django.contrib.gis.geos import Point
from django.utils import timezone
from datetime import timedelta
from django.conf import settings
# OpenCage imports moved to lazy loading in OpenCageProvider.__init__
from decimal import Decimal, InvalidOperation
from search.utils.buffering import get_location_buffer
from search.utils.countries import ISO3_TO_ISO2, normalize_country_code

logger = logging.getLogger(__name__)

# Bounding Box Conventions:
# Standard API format: [west, south, east, north] (W,S,E,N) for consistency
# - Nominatim viewbox parameter uses: west,north,east,south (converted from standard)
# - OpenCage region_bounds parameter uses: (west,south,east,north) tuple format (matches standard)
# All internal bbox processing should validate coordinates are in proper ranges
STANDARD_BBOX_FORMAT = "[west, south, east, north]"  # API standard coordinate order

def _validate_bbox_format(bbox: List[float]) -> bool:
    """
    Validate bounding box coordinates format and ranges.
    
    Args:
        bbox: List of 4 floats [west, south, east, north]
        
    Returns:
        True if valid bbox format, False otherwise
        
    Note: Follows W,S,E,N convention for consistency with standard API format
    """
    if not bbox or len(bbox) != 4:
        return False
    
    try:
        west, south, east, north = map(float, bbox)
        
        # Validate coordinate ranges
        if not (-180 <= west <= 180 and -180 <= east <= 180):
            return False
        if not (-90 <= south <= 90 and -90 <= north <= 90):
            return False
        
        # Validate logical ordering (west < east, south < north)
        if west >= east or south >= north:
            return False
            
        return True
        
    except (ValueError, TypeError):
        return False

# ISO 3166-1 alpha-2 country codes
ISO_COUNTRY_CODES = {
    'AD', 'AE', 'AF', 'AG', 'AI', 'AL', 'AM', 'AO', 'AQ', 'AR', 'AS', 'AT', 
    'AU', 'AW', 'AX', 'AZ', 'BA', 'BB', 'BD', 'BE', 'BF', 'BG', 'BH', 'BI', 
    'BJ', 'BL', 'BM', 'BN', 'BO', 'BQ', 'BR', 'BS', 'BT', 'BV', 'BW', 'BY', 
    'BZ', 'CA', 'CC', 'CD', 'CF', 'CG', 'CH', 'CI', 'CK', 'CL', 'CM', 'CN', 
    'CO', 'CR', 'CU', 'CV', 'CW', 'CX', 'CY', 'CZ', 'DE', 'DJ', 'DK', 'DM', 
    'DO', 'DZ', 'EC', 'EE', 'EG', 'EH', 'ER', 'ES', 'ET', 'FI', 'FJ', 'FK', 
    'FM', 'FO', 'FR', 'GA', 'GB', 'GD', 'GE', 'GF', 'GG', 'GH', 'GI', 'GL', 
    'GM', 'GN', 'GP', 'GQ', 'GR', 'GS', 'GT', 'GU', 'GW', 'GY', 'HK', 'HM', 
    'HN', 'HR', 'HT', 'HU', 'ID', 'IE', 'IL', 'IM', 'IN', 'IO', 'IQ', 'IR', 
    'IS', 'IT', 'JE', 'JM', 'JO', 'JP', 'KE', 'KG', 'KH', 'KI', 'KM', 'KN', 
    'KP', 'KR', 'KW', 'KY', 'KZ', 'LA', 'LB', 'LC', 'LI', 'LK', 'LR', 'LS', 
    'LT', 'LU', 'LV', 'LY', 'MA', 'MC', 'MD', 'ME', 'MF', 'MG', 'MH', 'MK', 
    'ML', 'MM', 'MN', 'MO', 'MP', 'MQ', 'MR', 'MS', 'MT', 'MU', 'MV', 'MW', 
    'MX', 'MY', 'MZ', 'NA', 'NC', 'NE', 'NF', 'NG', 'NI', 'NL', 'NO', 'NP', 
    'NR', 'NU', 'NZ', 'OM', 'PA', 'PE', 'PF', 'PG', 'PH', 'PK', 'PL', 'PM', 
    'PN', 'PR', 'PS', 'PT', 'PW', 'PY', 'QA', 'RE', 'RO', 'RS', 'RU', 'RW', 
    'SA', 'SB', 'SC', 'SD', 'SE', 'SG', 'SH', 'SI', 'SJ', 'SK', 'SL', 'SM', 
    'SN', 'SO', 'SR', 'SS', 'ST', 'SV', 'SX', 'SY', 'SZ', 'TC', 'TD', 'TF', 
    'TG', 'TH', 'TJ', 'TK', 'TL', 'TM', 'TN', 'TO', 'TR', 'TT', 'TV', 'TW', 
    'TZ', 'UA', 'UG', 'UM', 'US', 'UY', 'UZ', 'VA', 'VC', 'VE', 'VG', 'VI', 
    'VN', 'VU', 'WF', 'WS', 'YE', 'YT', 'ZA', 'ZM', 'ZW'
}



@dataclass
class GeocodeResult:
    """Standardized geocoding result format across all providers"""
    lat: float
    lon: float
    display_name: str
    place_type: str
    place_class: str
    confidence_score: float  # 0.0-1.0
    provider_name: str
    importance: float = 0.5
    buffer_km: float = 10.0
    country_code: Optional[str] = None
    country_name: Optional[str] = None
    admin_hierarchy: Dict[str, str] = None
    external_id: Optional[str] = None
    from_cache: bool = False  # Indicates if result was retrieved from cache
    
    def __post_init__(self):
        if self.admin_hierarchy is None:
            self.admin_hierarchy = {}


class BaseProvider(ABC):
    """Abstract base class for geocoding providers"""
    
    @abstractmethod
    def geocode(self, query: str, **kwargs) -> Optional[GeocodeResult]:
        """Geocode a location query and return standardized result"""
        pass
    
    @abstractmethod
    def get_name(self) -> str:
        """Return provider identifier"""
        pass
    
    def get_confidence_threshold(self) -> float:
        """Return minimum acceptable confidence score for this provider"""
        return 0.5


class NominatimProvider(BaseProvider):
    """Nominatim geocoding provider with global support"""
    
    # Class-level cache for base URL health checks
    _url_health_cache = {}
    _health_check_ttl = 900  # 15 minutes TTL
    
    def __init__(self):
        # Default to self-hosted service, fallback to public OSM service
        self.base_url = getattr(settings, 'NOMINATIM_BASE_URL', 'http://nominatim:8080')
        self.last_request_time = 0
        # Self-hosted service can handle much higher rates than external OSM service
        default_interval = 0.1 if 'nominatim:' in self.base_url or 'localhost:' in self.base_url else 1.0
        self.min_request_interval = getattr(settings, 'NOMINATIM_REQUEST_INTERVAL', default_interval)
        self.request_timeout = getattr(settings, 'GEOCODING_REQUEST_TIMEOUT', 10)
        self.max_retries = getattr(settings, 'GEOCODING_MAX_RETRIES', 3)
        
        # Create persistent session for connection pooling
        self.session = requests.Session()
        # Configure connection pool settings for better performance
        adapter = requests.adapters.HTTPAdapter(
            pool_connections=10,  # Number of connection pools to cache
            pool_maxsize=20,      # Maximum number of connections in pool
            max_retries=0,        # We handle retries ourselves
            pool_block=False      # Don't block when pool is full
        )
        self.session.mount('http://', adapter)
        self.session.mount('https://', adapter)
        
        # Validate configuration
        self._validate_config()
        
        # Test base URL accessibility (with memoization) - disabled by default to reduce latency
        if getattr(settings, 'NOMINATIM_HEALTH_CHECK_ENABLED', False):
            self._test_base_url_accessibility()
    
    def _validate_config(self):
        """Validate provider configuration"""
        if not self.base_url.startswith(('http://', 'https://')):
            logger.warning(f"Invalid Nominatim base URL format: {self.base_url}")
        
        # Validate numeric settings
        if self.min_request_interval <= 0:
            logger.warning(f"Invalid request interval: {self.min_request_interval}s, using default 1.0s")
            self.min_request_interval = 1.0
        
        if self.request_timeout <= 0:
            logger.warning(f"Invalid request timeout: {self.request_timeout}s, using default 10s")
            self.request_timeout = 10
        
        if self.max_retries < 0:
            logger.warning(f"Invalid max retries: {self.max_retries}, using default 3")
            self.max_retries = 3
        
        logger.info(f"NominatimProvider initialized with base_url: {self.base_url}, "
                   f"request_interval: {self.min_request_interval}s, timeout: {self.request_timeout}s, "
                   f"max_retries: {self.max_retries}")
    
    def _test_base_url_accessibility(self):
        """Test if base URL is accessible with memoization"""
        current_time = time.time()
        
        # Check if we have a cached result that's still valid
        if self.base_url in self._url_health_cache:
            cached_result = self._url_health_cache[self.base_url]
            if current_time - cached_result['timestamp'] < self._health_check_ttl:
                # Use cached result
                if cached_result['status'] == 'accessible':
                    logger.debug(f"Using cached health check result: {self.base_url} is accessible")
                else:
                    logger.debug(f"Using cached health check result: {self.base_url} is not accessible")
                return
        
        # Perform health check using lightweight search endpoint
        # Many Nominatim instances don't expose /status, so use a minimal search instead
        health_check_path = getattr(settings, 'NOMINATIM_HEALTH_CHECK_PATH', '/search?q=test&limit=1&format=json')
        try:
            test_url = f"{self.base_url}{health_check_path}"
            response = self.session.get(test_url, timeout=5)
            if response.status_code == 200:
                logger.info(f"Nominatim base URL is accessible: {self.base_url}")
                # Cache successful result
                self._url_health_cache[self.base_url] = {
                    'timestamp': current_time,
                    'status': 'accessible'
                }
            else:
                logger.warning(f"Nominatim base URL returned status {response.status_code}: {self.base_url}")
                # Cache failed result
                self._url_health_cache[self.base_url] = {
                    'timestamp': current_time,
                    'status': 'inaccessible'
                }
        except requests.RequestException as e:
            logger.warning(f"Could not verify Nominatim base URL accessibility: {self.base_url} - {e}")
            # Cache failed result
            self._url_health_cache[self.base_url] = {
                'timestamp': current_time,
                'status': 'inaccessible'
            }
        except Exception as e:
            logger.warning(f"Unexpected error testing Nominatim base URL: {e}")
            # Cache failed result
            self._url_health_cache[self.base_url] = {
                'timestamp': current_time,
                'status': 'inaccessible'
            }
    
    def geocode(self, query: str, **kwargs) -> Optional[GeocodeResult]:
        """Geocode using Nominatim API with retry logic and enhanced error handling"""
        # Use per-call timeout from kwargs or fall back to instance default
        timeout = kwargs.get('timeout', self.request_timeout)
        
        for attempt in range(self.max_retries + 1):
            try:
                # Rate limiting - ensure minimum interval between requests
                current_time = time.time()
                time_since_last = current_time - self.last_request_time
                if time_since_last < self.min_request_interval:
                    time.sleep(self.min_request_interval - time_since_last)
                
                # Build request parameters
                max_results = getattr(settings, 'NOMINATIM_MAX_RESULTS', 5)
                params = {
                    'q': query.strip(),
                    'format': 'json',
                    'limit': max_results,
                    'addressdetails': 1,
                    'extratags': 1
                }
                
                # Add country filter if provided (removes UK-only restriction)
                country_code = kwargs.get('country_code')
                if country_code:
                    params['countrycodes'] = country_code.lower()
                
                # Add bounding box filtering support if enabled
                bbox = kwargs.get('bbox')
                if bbox and getattr(settings, 'NOMINATIM_ENABLE_BBOX_FILTERING', True):
                    # Validate bbox format before applying
                    if _validate_bbox_format(bbox):
                        # Convert from standard API format [west,south,east,north] to Nominatim's viewbox format
                        west, south, east, north = bbox  # Standard API format
                        # Nominatim viewbox format: west,north,east,south
                        params['viewbox'] = f'{west},{north},{east},{south}'
                        params['bounded'] = '1'
                    else:
                        logger.warning(f"Invalid bbox format provided to NominatimProvider: {bbox}, skipping bounding box filtering")
                
                # Build User-Agent - different approach for self-hosted vs external service
                is_self_hosted = 'nominatim:' in self.base_url or 'localhost:' in self.base_url
                if is_self_hosted:
                    user_agent = getattr(settings, 'GEOCODING_USER_AGENT', 'WhatsWhere-GISDataPlatform-SelfHosted/1.0')
                    full_user_agent = user_agent
                else:
                    # External service - include contact info following OSM policy
                    user_agent = getattr(settings, 'GEOCODING_USER_AGENT', 'WhatsWhere-GISDataPlatform/1.0')
                    contact_info = getattr(settings, 'GEOCODING_CONTACT', 'https://github.com/your-org/gis-data-platform')
                    full_user_agent = f"{user_agent} (+{contact_info})"
                
                # Add language preference support with default from settings
                preferred_lang = kwargs.get('accept_language', getattr(settings, 'NOMINATIM_LANGUAGE_PREFERENCE', None))
                if preferred_lang:
                    headers = {
                        'User-Agent': full_user_agent,
                        'Accept-Language': preferred_lang
                    }
                else:
                    headers = {'User-Agent': full_user_agent}
                
                logger.debug(f"Nominatim geocoding request (attempt {attempt + 1}): {self.base_url}/search with params: {params}")
                
                response = self.session.get(
                    f'{self.base_url}/search',
                    params=params,
                    headers=headers,
                    timeout=timeout
                )
                
                self.last_request_time = time.time()
                
                if response.status_code == 200:
                    data = response.json()
                    if data and len(data) > 0:
                        # Process all results and select the best one based on confidence score
                        best_result = None
                        best_confidence = 0.0
                        min_confidence = kwargs.get('min_confidence', 0.1)
                        
                        for location_data in data:
                            try:
                                # Validate coordinates are within valid ranges and finite
                                lat = float(location_data['lat'])
                                lon = float(location_data['lon'])
                                
                                # Reject non-finite values (NaN, inf, -inf)
                                import math
                                if not math.isfinite(lat) or not math.isfinite(lon):
                                    logger.debug(f"Non-finite coordinates from Nominatim: lat={lat}, lon={lon}")
                                    continue
                                    
                                if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
                                    logger.debug(f"Invalid coordinates from Nominatim: lat={lat}, lon={lon}")
                                    continue
                                
                                # Check for obviously invalid results (coordinates at 0,0 unless specifically searching)
                                # Tunable via GEOCODING_ZERO_ZERO_REJECT setting
                                if (getattr(settings, 'GEOCODING_ZERO_ZERO_REJECT', True) and 
                                    lat == 0.0 and lon == 0.0 and '0,0' not in query.lower()):
                                    logger.debug(f"Suspicious 0,0 coordinates for query: {query}")
                                    continue
                                
                                # Validate display_name is not empty or too generic
                                display_name = location_data.get('display_name', '').strip()
                                if not display_name or len(display_name) < 3:
                                    logger.debug(f"Invalid or too generic display_name: {display_name}")
                                    continue
                                
                                # Determine location type and appropriate buffer using enhanced logic
                                location_type = location_data.get('type', 'unknown')
                                location_class = location_data.get('class', '')
                                buffer_info = self._get_location_buffer(location_type, location_class, query.strip())
                                
                                # Enhanced confidence scoring with multiple factors
                                raw_importance = location_data.get('importance', 0.5)
                                base_confidence = min(max(raw_importance, 0.0), 1.0)
                                
                                # Boost confidence for exact name matches using stricter comparison
                                query_lower = query.lower().strip()
                                display_lower = display_name.lower()
                                # Use stricter check: normalize(query) == normalize(display_name.split(',')[0])
                                display_leading_component = display_lower.split(',')[0].strip()
                                match_bonus = getattr(settings, 'GEOCODING_CONFIDENCE_BOOST_EXACT_MATCH', 0.1) if query_lower == display_leading_component else 0.0
                                
                                # Reduce confidence for very generic place types (tunable)
                                generic_types = {'yes', 'unclassified', 'unknown'}
                                type_multiplier = getattr(settings, 'NOMINATIM_GENERIC_TYPE_MULTIPLIER', 0.7) if location_type in generic_types else 1.0
                                
                                # Calculate final confidence score using additive approach to prevent exceeding 1.0
                                # Rationale: Apply type multiplier first, then add match bonus, finally clamp to [0.0, 1.0]
                                # This prevents confidence inflation when bonuses are applied to already high base scores
                                raw_confidence_score = min(max(base_confidence * type_multiplier + match_bonus, 0.0), 1.0)
                                # Apply provider-specific normalization
                                confidence_score = normalize_confidence_score(raw_confidence_score, 'nominatim')
                                
                                # Skip if below minimum confidence threshold
                                if confidence_score < min_confidence:
                                    logger.debug(f"Confidence {confidence_score} below threshold {min_confidence} for result: {display_name}")
                                    continue
                                
                                # Check if this is the best result so far
                                if confidence_score > best_confidence:
                                    # Extract administrative hierarchy with enhanced mappings
                                    address = location_data.get('address', {})
                                    admin_hierarchy = self._extract_admin_hierarchy(address)
                                    
                                    best_result = GeocodeResult(
                                        lat=lat,
                                        lon=lon,
                                        display_name=display_name,
                                        place_type=location_type,
                                        place_class=location_class,
                                        confidence_score=confidence_score,
                                        provider_name=self.get_name(),
                                        importance=raw_importance,
                                        buffer_km=buffer_info['buffer_km'],
                                        country_code=address.get('country_code', '').upper() if address.get('country_code') else None,
                                        country_name=address.get('country'),
                                        admin_hierarchy=admin_hierarchy,
                                        external_id=location_data.get('place_id')
                                    )
                                    best_confidence = confidence_score
                                    
                            except (KeyError, ValueError, TypeError) as e:
                                logger.debug(f"Error processing Nominatim result: {e}")
                                continue
                        
                        # Return the best result found, or None if no valid results
                        if best_result:
                            logger.debug(f"Nominatim geocoding successful (best of {len(data)}): {best_result}")
                            return best_result
                        else:
                            logger.warning(f"No valid Nominatim results above confidence threshold for: {query}")
                            return None
                    else:
                        logger.warning(f"No Nominatim results for: {query}")
                        return None
                        
                elif response.status_code == 400:
                    # Bad request - don't retry
                    logger.error(f"Nominatim bad request (400) for query: {query}")
                    return None
                        
                elif response.status_code == 403:
                    # Forbidden - don't retry
                    logger.error(f"Nominatim forbidden (403) for query: {query}")
                    return None
                        
                elif response.status_code == 404:
                    # Not found - don't retry
                    logger.warning(f"Nominatim not found (404) for query: {query}")
                    return None
                        
                elif response.status_code == 429:
                    # Rate limiting - implement exponential backoff with jitter
                    if attempt < self.max_retries:
                        import random
                        backoff_time = (2 ** attempt) * self.min_request_interval
                        jitter = random.uniform(0, 0.1 * backoff_time)  # Add 10% jitter
                        total_wait = backoff_time + jitter
                        logger.warning(f"Nominatim rate limit hit (429), backing off for {total_wait:.2f}s (attempt {attempt + 1})")
                        time.sleep(total_wait)
                        continue
                    else:
                        logger.error(f"Nominatim rate limit exceeded after {self.max_retries} retries for: {query}")
                        return None
                        
                elif response.status_code >= 500:
                    # Server error - retry with exponential backoff
                    if attempt < self.max_retries:
                        import random
                        backoff_time = (2 ** attempt) * self.min_request_interval
                        jitter = random.uniform(0, 0.1 * backoff_time)
                        total_wait = backoff_time + jitter
                        logger.warning(f"Nominatim server error ({response.status_code}), retrying in {total_wait:.2f}s (attempt {attempt + 1})")
                        time.sleep(total_wait)
                        continue
                    else:
                        logger.error(f"Nominatim server error ({response.status_code}) after {self.max_retries} retries for: {query}")
                        return None
                        
                else:
                    logger.error(f"Nominatim API error: {response.status_code} for query: {query}")
                    return None
                    
            except requests.Timeout as e:
                if attempt < self.max_retries:
                    backoff_time = (2 ** attempt) * self.min_request_interval
                    logger.warning(f"Nominatim request timeout, retrying in {backoff_time}s (attempt {attempt + 1}): {e}")
                    time.sleep(backoff_time)
                    continue
                else:
                    logger.error(f'Nominatim timeout after {self.max_retries} retries for "{query}": {e}')
                    return None
                    
            except requests.RequestException as e:
                if attempt < self.max_retries:
                    backoff_time = (2 ** attempt) * self.min_request_interval
                    logger.warning(f"Nominatim request error, retrying in {backoff_time}s (attempt {attempt + 1}): {e}")
                    time.sleep(backoff_time)
                    continue
                else:
                    logger.error(f'Nominatim request error after {self.max_retries} retries for "{query}": {e}')
                    return None
                    
            except (KeyError, ValueError, TypeError) as e:
                logger.error(f'Nominatim response parsing error for "{query}": {e}')
                return None
                
            except Exception as e:
                logger.error(f'Unexpected Nominatim error for "{query}": {e}')
                return None
        
        return None
    
    def _extract_admin_hierarchy(self, address: Dict[str, Any]) -> Dict[str, str]:
        """Extract administrative hierarchy from Nominatim address components with comprehensive international support"""
        hierarchy = {}
        
        # Enhanced comprehensive mapping for international administrative divisions
        # Priority: state/province level_1 > county level_2 to avoid misclassification
        level_mappings = {
            'level_1': [
                # Primary administrative divisions (states, provinces, regions)
                'state', 'province', 'region', 'state_district', 
                'administrative_area_level_1', 'ISO3166-2-lvl4',
                'department', 'prefecture', 'oblast',
                # Additional international variants
                'federal_state', 'autonomous_region', 'territory',
                'governorate', 'emirate', 'canton', 'land',
                'voivodeship', 'kraj', 'län', 'fylke', 'maakunta',
                # More comprehensive international coverage
                'bundesland', 'comunidad_autonoma', 'regione', 'wilaya',
                'muhafazah', 'changwat', 'do', 'ken', 'sheng', 'bang'
            ],
            'level_2': [
                # Secondary administrative divisions (counties, districts)
                'county', 'district', 'administrative_area_level_2',
                'city_district', 'municipality', 'arrondissement',
                'commune', 'parish', 'ward', 'subdivision',
                # Additional international variants
                'metropolitan_area', 'urban_area', 'rural_area',
                'powiat', 'kreis', 'comarca', 'rayon', 'wilaya',
                'amphoe', 'regency', 'prefecture_level_city',
                # Enhanced coverage
                'landkreis', 'departement', 'provincia', 'gun', 'shi',
                'thesaban', 'kabupaten', 'condado', 'contea'
            ],
            'level_3': [
                # Local administrative divisions (cities, towns, villages)
                'municipality', 'city', 'town', 'village',
                'administrative_area_level_3', 'suburb', 'neighbourhood',
                'locality', 'hamlet', 'borough', 'quarter',
                # Additional international variants
                'neighborhood', 'district', 'subdistrict', 'ward',
                'gmina', 'gemeinde', 'municipio', 'commune',
                'tambon', 'kelurahan', 'barangay', 'mahalla',
                # Enhanced coverage
                'stadt', 'ville', 'ciudad', 'cidade', 'polis',
                'machi', 'thesaban_nakhon', 'thesaban_mueang'
            ],
            'level_4': [
                # Very local divisions (neighborhoods, quarters)
                'neighbourhood', 'neighborhood', 'quarter', 'district',
                'administrative_area_level_4', 'suburb', 'sublocality',
                'residential', 'commercial', 'industrial',
                'osiedle', 'ortsteil', 'barrio', 'favela',
                # Enhanced coverage
                'quartier', 'rione', 'bairro', 'colonia', 'mahalla',
                'soi', 'kampung', 'purok', 'sitio'
            ]
        }
        
        # Extract hierarchy with priority order and improved fallback
        for level, keys in level_mappings.items():
            for key in keys:
                if key in address and address[key]:
                    # Only use the first match per level to maintain priority
                    if level not in hierarchy:
                        hierarchy[level] = address[key]
                        break
        
        # Enhanced fallback logic for unmapped administrative levels
        for key, value in address.items():
            if value and isinstance(value, str) and value.strip():  # Only process non-empty string values
                # Handle admin_level_N patterns
                if key.startswith('admin_level_') and key.split('_')[-1].isdigit():
                    level_num = key.split('_')[-1]
                    level_key = f'level_{level_num}'
                    if level_key not in hierarchy:
                        hierarchy[level_key] = value.strip()
                
                # Handle ISO3166-2 patterns
                elif key.startswith('ISO3166-2-lvl') and key.split('lvl')[-1].isdigit():
                    level_num = key.split('lvl')[-1]
                    level_key = f'level_{level_num}'
                    if level_key not in hierarchy:
                        hierarchy[level_key] = value.strip()
                
                # Handle other administrative patterns
                elif any(admin_term in key.lower() for admin_term in ['admin', 'level', 'division']):
                    # Try to extract level number from various patterns
                    import re
                    level_match = re.search(r'(\d+)', key)
                    if level_match:
                        level_num = level_match.group(1)
                        level_key = f'level_{level_num}'
                        if level_key not in hierarchy:
                            hierarchy[level_key] = value.strip()
        
        # Add special handling for common address components that might be missed
        special_mappings = {
            'postcode': 'postal_code',
            'postal_code': 'postal_code',
            'zipcode': 'postal_code',
            'house_number': 'house_number',
            'road': 'street',
            'street': 'street',
            'pedestrian': 'street',
            'footway': 'street',
            'avenue': 'street',
            'boulevard': 'street',
            'lane': 'street',
            'way': 'street'
        }
        
        for key, mapped_key in special_mappings.items():
            if key in address and address[key] and isinstance(address[key], str):
                value = address[key].strip()
                if value and mapped_key not in hierarchy:
                    hierarchy[mapped_key] = value
        
        # Clean up hierarchy - remove empty values and standardize formatting
        clean_hierarchy = {}
        for key, value in hierarchy.items():
            if value and isinstance(value, str):
                clean_value = value.strip()
                if clean_value and len(clean_value) > 0:
                    clean_hierarchy[key] = clean_value
        
        return clean_hierarchy
    
    def _get_location_buffer(self, location_type: str, location_class: str, query_text: str) -> dict:
        return get_location_buffer(location_type, location_class, query_text)
    
    def get_name(self) -> str:
        return 'nominatim'
    
    def get_confidence_threshold(self) -> float:
        return 0.5

    def close(self):
        """Close the HTTP session and clean up resources"""
        if hasattr(self, 'session') and self.session:
            try:
                self.session.close()
                logger.debug("NominatimProvider session closed successfully")
            except Exception as e:
                logger.warning(f"Error closing NominatimProvider session: {e}")
            finally:
                self.session = None


def normalize_confidence_score(confidence_score: float, provider_name: str) -> float:
    """
    Normalize confidence scores from different providers to a consistent 0-1 range.
    
    Different providers return confidence scores on different scales:
    - OpenCage: 0-10 scale (already normalized in _calculate_confidence)  
    - Nominatim: Uses importance 0-1 scale with additive bonuses
    - GlobalGazetteer/local: Custom scoring algorithms
    
    Args:
        confidence_score: Raw confidence score from provider
        provider_name: Name of the geocoding provider
    
    Returns:
        Normalized confidence score in 0-1 range
    """
    if not isinstance(confidence_score, (int, float)):
        return 0.5  # Default fallback
    
    # Ensure input is in valid range
    if confidence_score < 0:
        return 0.0
    if confidence_score > 1.0 and provider_name != 'opencage':
        # For non-OpenCage providers, clamp values > 1.0
        confidence_score = min(confidence_score, 1.0)
    
    # Provider-specific normalization
    if provider_name == 'opencage':
        # OpenCage already normalizes to 0-1 in _calculate_confidence
        return min(max(confidence_score, 0.0), 1.0)
    
    elif provider_name == 'nominatim':
        # Nominatim uses importance (0-1) with additive bonuses that can exceed 1.0
        # Apply gentle scaling to keep high-confidence results meaningful
        if confidence_score <= 1.0:
            return confidence_score
        else:
            # For scores > 1.0, apply logarithmic scaling to preserve ranking
            import math
            return min(1.0, 1.0 - (1.0 / (1.0 + math.log10(confidence_score))))
    
    elif provider_name in ['ukgazetteer', 'local_gazetteer']:
        # Local gazetteer typically uses 0-1 scale but may have different calibration
        # Apply minor adjustment to account for potentially more conservative scoring
        adjusted_score = min(confidence_score * 1.1, 1.0)  # 10% boost, capped at 1.0
        return adjusted_score
    
    else:
        # Unknown provider - assume 0-1 scale and clamp
        return min(max(confidence_score, 0.0), 1.0)

class OpenCageProvider(BaseProvider):
    """
    OpenCage geocoding provider with comprehensive error handling and rate limiting.
    Provides high-quality global geocoding with commercial API reliability.
    
    Retry semantics: Makes max_retries + 1 attempts total (initial + retries).
    For example, max_retries=3 means 4 total attempts: 0, 1, 2, 3.
    """
    
    def __init__(self):
        """Initialize OpenCage provider with configuration and validation"""
        self.api_key = getattr(settings, 'OPENCAGE_API_KEY', None)
        # Note: OPENCAGE_BASE_URL not supported by official OpenCage client
        self.request_interval = getattr(settings, 'OPENCAGE_REQUEST_INTERVAL', 1.0)  # Safe default for free tier
        self.language = getattr(settings, 'OPENCAGE_LANGUAGE', 'en')
        self.region_bias = getattr(settings, 'OPENCAGE_REGION_BIAS', None)
        self.health_check_enabled = getattr(settings, 'OPENCAGE_HEALTH_CHECK_ENABLED', False)
        self.timeout = getattr(settings, 'GEOCODING_REQUEST_TIMEOUT', 10)
        self.max_retries = getattr(settings, 'GEOCODING_MAX_RETRIES', 3)
        self.min_confidence = getattr(settings, 'OPENCAGE_MIN_CONFIDENCE', 0.8)
        
        self._last_request_time = time.monotonic()
        self._rate_lock = threading.Lock()
        self._client = None
        
        # Validate configuration
        is_valid = self._validate_api_key()
        
        # Initialize client if API key is available and valid
        if is_valid:
            try:
                from opencage.geocoder import OpenCageGeocode
                self._client = OpenCageGeocode(self.api_key, timeout=self.timeout)
                self._opencage_available = True
            except ImportError as e:
                logger.warning(f"OpenCage package not available: {e}. Provider will be disabled.")
                self._client = None
                self._opencage_available = False
        else:
            self._client = None
            self._opencage_available = False
            
        # Optional health check
        if self.health_check_enabled and self._client:
            self._test_api_accessibility()
    
    def _validate_api_key(self):
        """Validate API key format and availability"""
        if not self.api_key:
            logger.warning("OpenCage API key not configured. Provider will be unavailable.")
            return False
            
        if not isinstance(self.api_key, str) or len(self.api_key) < 20:
            logger.error(f"Invalid OpenCage API key format. Expected string of at least 20 characters.")
            return False
            
        return True

    def _is_valid_country_code(self, country_code: str) -> bool:
        """Validate ISO 3166-1 alpha-2 country code"""
        return country_code.upper() in ISO_COUNTRY_CODES
    
    def _validate_bounds(self, bounds: str) -> bool:
        """Validate bounds parameter format for region bias"""
        if not bounds or not isinstance(bounds, str):
            return False
        
        try:
            # Bounds should be in format: min_lng,min_lat,max_lng,max_lat (OpenCage lon,lat order)
            coords = bounds.split(',')
            if len(coords) != 4:
                return False
            
            # Try to convert all coordinates to floats
            min_lng, min_lat, max_lng, max_lat = map(float, coords)
            
            # Basic validation: lat should be -90 to 90, lng should be -180 to 180
            if not (-90 <= min_lat <= 90 and -90 <= max_lat <= 90):
                return False
            if not (-180 <= min_lng <= 180 and -180 <= max_lng <= 180):
                return False
            
            # Min should be less than max
            if min_lng >= max_lng or min_lat >= max_lat:
                return False
            
            return True
        except (ValueError, TypeError):
            return False
    
    def _test_api_accessibility(self):
        """Test API connectivity using helper health check"""
        from .utils.opencage_helpers import is_opencage_available
        return is_opencage_available()
    
    def _compute_rate_limit_delay(self):
        """Compute rate limit delay - call within lock, return sleep time"""
        if self.request_interval <= 0:
            return 0
            
        current_time = time.monotonic()
        time_since_last = current_time - self._last_request_time
        
        if time_since_last < self.request_interval:
            return self.request_interval - time_since_last
        return 0
    
    def _update_last_request_time(self):
        """Update last request time - call within lock after request"""
        self._last_request_time = time.monotonic()
    
    def _rate_limit(self):
        """Apply rate limiting with thread safety"""
        delay = 0
        
        with self._rate_lock:
            current_time = time.monotonic()
            
            # Compute next allowed request time
            next_allowed = self._last_request_time + self.request_interval
            
            if current_time < next_allowed:
                delay = next_allowed - current_time
            
            # Update last request time to the computed next allowed time
            # This ensures proper spacing even if we sleep
            self._last_request_time = max(current_time, next_allowed)
        
        # Sleep outside the lock to avoid blocking other threads
        if delay > 0:
            time.sleep(delay)
        
        return delay

    
    def _get_rate_limit_delay_from_headers(self) -> Optional[float]:
        """Extract rate limit delay from OpenCage response headers"""
        try:
            if not self._client or not hasattr(self._client, 'last_response'):
                return None
                
            response = self._client.last_response
            if not response or not hasattr(response, 'headers'):
                return None
                
            headers = response.headers
            reset_header = headers.get('X-RateLimit-Reset')
            
            if not reset_header:
                return None
            
            # Parse X-RateLimit-Reset header
            # OpenCage typically uses UNIX timestamp format
            try:
                reset_timestamp = int(reset_header)
                current_timestamp = int(time.time())
                
                # Calculate delay until reset time
                delay = max(0, reset_timestamp - current_timestamp)
                
                # Cap delay at reasonable maximum (e.g., 1 hour)
                return min(delay, 3600)
                
            except ValueError:
                # Some APIs use seconds-until-reset format instead
                try:
                    delay = int(reset_header)
                    return min(max(0, delay), 3600)
                except ValueError:
                    logger.warning(f"Unable to parse X-RateLimit-Reset header: {reset_header}")
                    return None
                    
        except Exception as e:
            logger.debug(f"Error extracting rate limit delay from headers: {e}")
            return None
    
    def geocode(self, query: str, **kwargs) -> Optional[GeocodeResult]:
        """
        Geocode a query using OpenCage Geocoder.
        Returns single GeocodeResult or None.
        """
        start_time = time.time()
        
        # Extract kwargs parameters
        country_code = kwargs.get('country_code')
        language = kwargs.get('language')
        region_bounds = kwargs.get('region_bounds')
        min_confidence = kwargs.get('min_confidence')
        confidence_threshold = kwargs.get('confidence_threshold')
        timeout = kwargs.get('timeout', self.timeout)
        
        # Support both parameter names for backward compatibility
        if confidence_threshold is not None and min_confidence is None:
            min_confidence = confidence_threshold
        
        if not self._opencage_available:
            logger.error("OpenCage package not available")
            return None
        
        # Validate API key
        if not self.api_key or self.api_key == 'your_opencage_api_key_here':
            logger.error("OpenCage API key is missing or using default placeholder")
            return None

        try:
            # Apply rate limiting
            delay = self._rate_limit()
            if delay > 0:
                time.sleep(delay)

            # Build parameters for the request
            params = {}
            
            # Set confidence threshold - prefer method parameter over instance setting
            effective_min_confidence = min_confidence if min_confidence is not None else self.min_confidence
            
            # Only set min_confidence if it's meaningful (> 0)
            if effective_min_confidence > 0:
                # Convert confidence scale: normalize [0-1] to OpenCage's [1-10] integer scale
                # Handle cases where caller might pass [1-10] already (fallback compatibility)
                if effective_min_confidence <= 1.0:
                    # Normalized [0-1] scale - convert to [1-10] integer
                    opencage_confidence = max(1, min(10, round(effective_min_confidence * 10)))
                elif effective_min_confidence <= 10.0:
                    # Caller passed [1-10] scale - clamp and convert to integer
                    opencage_confidence = max(1, min(10, round(effective_min_confidence)))
                else:
                    # Invalid value - clamp to maximum
                    opencage_confidence = 10
                    logger.warning(f"min_confidence value {effective_min_confidence} is out of range, clamping to 10")
                
                params['min_confidence'] = opencage_confidence
            
            # Add no_record=1 by default to avoid generating usage log entries
            # Can be disabled with future OPENCAGE_DISABLE_NO_RECORD setting if needed
            if not getattr(settings, 'OPENCAGE_DISABLE_NO_RECORD', False):
                params['no_record'] = 1
            
            # Language preference (prioritize method parameter over instance setting)
            if language:
                params['language'] = language
            elif self.language:
                params['language'] = self.language
                
            # Country bias (validate format)
            if country_code:
                # Normalize to uppercase for validation, lowercase for API
                country_upper = country_code.upper()
                if not self._is_valid_country_code(country_upper):
                    logger.warning(f"Invalid country code: {country_code}")
                else:
                    params['countrycode'] = country_code.lower()
            
            # Region bias for geographic restriction
            if region_bounds:
                min_lng, min_lat, max_lng, max_lat = region_bounds
                params['bounds'] = f"{min_lng},{min_lat},{max_lng},{max_lat}"
            elif self.region_bias:
                params['bounds'] = self.region_bias

            # Store current params before potential fallback
            current_params = params.copy()
            
            # Retry logic with exponential backoff
            last_exception = None
            for attempt in range(self.max_retries + 1):
                try:
                    logger.debug(f"OpenCage geocoding query: '{query}' with params: {current_params} (attempt {attempt + 1})")
                    
                    # Use custom timeout client if timeout differs from default
                    if timeout != self.timeout:
                        from opencage.geocoder import OpenCageGeocode
                        temp_client = OpenCageGeocode(self.api_key, timeout=timeout)
                        results = temp_client.geocode(query, **current_params)
                    else:
                        results = self._client.geocode(query, **current_params)
                    break  # Success, exit retry loop
                    
                except Exception as e:
                    last_exception = e
                    
                    # Special case: retry without min_confidence if it's causing issues
                    if attempt == 0 and 'min_confidence' in current_params and ('invalid' in str(e).lower() or 'error' in str(e).lower()):
                        logger.debug(f"Retrying OpenCage request without min_confidence due to: {e}")
                        current_params = {k: v for k, v in current_params.items() if k != 'min_confidence'}
                        continue
                    
                    # Check if we should retry based on error type
                    if attempt < self.max_retries:
                        from .utils.opencage_helpers import should_retry_opencage_request, get_opencage_retry_delay
                        
                        if should_retry_opencage_request(e, attempt + 1, self.max_retries):
                            # Check if this is a rate limit error and try to extract delay from headers
                            retry_delay = None
                            
                            # Check for rate limit exceptions (OpenCage specific)
                            if 'rate limit' in str(e).lower() or 'quota' in str(e).lower() or '429' in str(e):
                                header_delay = self._get_rate_limit_delay_from_headers()
                                if header_delay is not None:
                                    retry_delay = header_delay
                                    logger.debug(f"Using rate limit header delay: {retry_delay}s")
                            
                            # Fall back to helper-based delay calculation if no header delay
                            if retry_delay is None:
                                retry_delay = get_opencage_retry_delay(e, attempt + 1)
                            
                            logger.debug(f"Retrying OpenCage request in {retry_delay}s due to: {e}")
                            time.sleep(retry_delay)
                            continue
                    
                    # Don't retry or max retries reached
                    raise e
            else:
                # All retries exhausted
                raise last_exception
            
            # Process results
            processed_results = []
            for result in results:
                try:
                    processed_result = self._process_result(result, query)
                    if processed_result:
                        processed_results.append(processed_result)
                except Exception as e:
                    logger.warning(f"Error processing OpenCage result: {e}")
                    continue
            
            # Sort by confidence score (descending) and return top result
            if processed_results:
                processed_results.sort(key=lambda r: r.confidence_score, reverse=True)
                return processed_results[0]
            else:
                return None
            
        except Exception as e:
            error_msg = f"OpenCage geocoding error: {str(e)}"
            logger.error(error_msg)
            return None
    
    def _process_result(self, result: Dict[str, Any], query: str) -> GeocodeResult:
        """Process OpenCage API result into standardized GeocodeResult"""
        geometry = result.get('geometry', {})
        components = result.get('components', {})
        annotations = result.get('annotations', {})
        
        # Extract coordinates
        lat_raw, lng_raw = geometry.get('lat'), geometry.get('lng')
        if lat_raw is None or lng_raw is None:
            logger.warning("OpenCage result missing geometry; discarding")
            return None
        lat, lon = float(lat_raw), float(lng_raw)
        
        # Extract confidence score
        confidence_score = self._calculate_confidence(result, annotations)
        
        # Extract administrative hierarchy
        admin_hierarchy = self._extract_admin_hierarchy(components)
        
        # Calculate buffer size
        buffer_km = self._get_location_buffer(components, annotations, confidence_score)
        
        # Extract other metadata
        display_name = result.get('formatted', query.title())
        place_type = self._determine_place_type(components, annotations)
        place_class = components.get('_type') or components.get('type') or place_type
        raw_conf = result.get('confidence') or annotations.get('confidence')
        importance = (float(raw_conf) / 10.0) if raw_conf is not None else 0.5
        country_code = components.get('country_code', '').upper() or None
        country_name = components.get('country', '')
        external_id = annotations.get('wikidata') or components.get('wikidata')
        
        return GeocodeResult(
            lat=lat,
            lon=lon,
            display_name=display_name,
            place_type=place_type,
            place_class=place_class,
            confidence_score=confidence_score,
            provider_name=self.get_name(),
            importance=importance,
            buffer_km=buffer_km,
            country_code=country_code,
            country_name=country_name,
            admin_hierarchy=admin_hierarchy,
            external_id=external_id
        )
    
    def _calculate_confidence(self, result: Dict[str, Any], annotations: Dict[str, Any]) -> float:
        """
        Calculate normalized confidence score from OpenCage metrics
        
        OpenCage provides confidence (0-10) and other quality indicators.
        We normalize to 0.0-1.0 range with reduced quality bonuses to prevent inflation.
        """
        # Base confidence from OpenCage (0-10 scale) - check top-level result first
        base_confidence = result.get('confidence', annotations.get('confidence', 5))
        
        # Normalize to 0.0-1.0 scale
        normalized_confidence = min(base_confidence / 10.0, 1.0)
        
        # Quality adjustments based on OpenCage annotations (reduced bonuses)
        quality_factors = []
        
        # Road distance (lower is better for exact matches)
        roadinfo = annotations.get('roadinfo', {})
        road_distance = roadinfo.get('distance')
        if road_distance is None:
            road_distance = roadinfo.get('distance_m')
        if isinstance(road_distance, (int, float)):
            if road_distance < 100:
                quality_factors.append(0.05)
            elif road_distance < 1000:
                quality_factors.append(0.02)
        
        # Timezone match indicates good geographic accuracy
        if annotations.get('timezone'):
            quality_factors.append(0.02)  # Reduced bonus
        
        # Currency match indicates good country-level accuracy
        if annotations.get('currency'):
            quality_factors.append(0.015)  # Reduced bonus
        
        # What3Words availability indicates precise location
        if annotations.get('what3words'):
            quality_factors.append(0.01)  # Reduced bonus
        
        # Apply quality bonuses (capped at 0.1 total bonus to prevent inflation)
        quality_bonus = min(sum(quality_factors), 0.1)
        final_confidence = min(normalized_confidence + quality_bonus, 1.0)
        
        # Apply provider-specific normalization
        return normalize_confidence_score(round(final_confidence, 3), self.get_name())
    
    def _extract_admin_hierarchy(self, components: Dict[str, Any]) -> Dict[str, str]:
        """Extract administrative hierarchy from OpenCage address components"""
        from .utils.opencage_helpers import extract_opencage_hierarchy
        return extract_opencage_hierarchy(components)
    
    def _determine_place_type(self, components: Dict[str, Any], annotations: Dict[str, Any]) -> str:
        """Determine place type from OpenCage components"""
        # Check for specific place types in order of specificity
        if components.get('house_number') and components.get('road'):
            return 'address'
        elif components.get('postcode') or components.get('postal_code'):
            return 'postcode'  
        elif components.get('city'):
            return 'city'
        elif components.get('town'):
            return 'town'
        elif components.get('village'):
            return 'village'
        elif components.get('county'):
            return 'county'
        elif components.get('state') or components.get('province'):
            return 'state'
        elif components.get('country'):
            return 'country'
        else:
            # Fallback to OpenCage category
            return components.get('_category', 'place')
    
    def _get_location_buffer(self, components: Dict[str, Any], annotations: Dict[str, Any], confidence: float) -> float:
        """Calculate appropriate buffer size based on place type and confidence"""
        from .utils.opencage_helpers import calculate_opencage_buffer
        return calculate_opencage_buffer(components, annotations, confidence)
    
    def get_name(self) -> str:
        """Return provider name"""
        return 'opencage'
    
    def get_confidence_threshold(self) -> float:
        """Return confidence threshold for accepting results"""
        return getattr(settings, 'OPENCAGE_MIN_CONFIDENCE', 0.8)


class GlobalGeocodingService:
    """
    Intelligent geocoding service with provider cascading, caching, and confidence scoring.
    Replaces the hardcoded geocoding implementations in search_views.py and datasets_views.py.
    
    Thread-safe singleton pattern for efficient reuse across requests.
    """
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls, providers: Optional[List[BaseProvider]] = None):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance
    
    def __init__(self, providers: Optional[List[BaseProvider]] = None):
        # Prevent re-initialization of the singleton
        if hasattr(self, '_initialized') and self._initialized:
            return
            
        self.providers = providers  # Allow explicit providers
        self.cache_ttl_days = getattr(settings, 'GEOCODING_CACHE_TTL_DAYS', 30)
        self._providers_initialized = False
        self._initialized = True
    
    def _initialize_providers(self) -> None:
        """Initialize providers based on configuration (lazy loading)"""
        if self.providers is not None:
            # Use explicitly provided providers
            self._providers_initialized = True
            return
        
        # Initialize providers from settings
        provider_names = getattr(settings, 'GEOCODING_PROVIDERS', ['nominatim'])
        self.providers = []
        
        for provider_name in provider_names:
            provider_name = provider_name.strip().lower()
            try:
                if provider_name == 'nominatim':
                    self.providers.append(NominatimProvider())
                elif provider_name == 'opencage':
                    # Check for API key before initializing OpenCage
                    opencage_api_key = getattr(settings, 'OPENCAGE_API_KEY', None)
                    if opencage_api_key:
                        self.providers.append(OpenCageProvider())
                    else:
                        logger.warning("OpenCage provider requested but OPENCAGE_API_KEY not configured, skipping")
                else:
                    logger.warning(f"Unknown geocoding provider: {provider_name}")
            except Exception as e:
                logger.error(f"Failed to initialize {provider_name} provider: {e}")
        
        if not self.providers:
            # Fallback to default provider if none initialized successfully
            logger.warning("No geocoding providers initialized successfully, using default NominatimProvider")
            self.providers = [NominatimProvider()]
        
        self._providers_initialized = True
        logger.info(f"Initialized {len(self.providers)} geocoding providers: {[p.get_name() for p in self.providers]}")
    
    def geocode(
        self, 
        query: str, 
        country_code: Optional[str] = None, 
        use_cache: bool = True, 
        min_confidence: float = 0.7,
        bbox: Optional[List[float]] = None,
        timeout: Optional[float] = None
    ) -> Optional[GeocodeResult]:
        """
        Geocode a location query with intelligent caching and provider fallback
        
        Args:
            query: Location query string
            country_code: Optional ISO country code filter
            use_cache: Whether to use cached results
            min_confidence: Minimum acceptable confidence score (final threshold is max(min_confidence, provider.floor))
            bbox: Optional bounding box as [west, south, east, north]
            timeout: Optional timeout in seconds for this request
            
        Returns:
            GeocodeResult object or None if geocoding failed
            
        Note:
            The effective confidence threshold used is max(min_confidence, provider.floor)
            where provider.floor is the provider-specific minimum confidence threshold.
            This ensures each provider's quality standards are respected while allowing
            the caller to set higher standards when needed.
        """
        if not query or not query.strip():
            logger.warning("Empty geocoding query provided")
            return None
            
        # Early bbox format validation
        if bbox is not None:
            if not _validate_bbox_format(bbox):
                logger.warning(f"Invalid bbox format provided: {bbox}, expected [west,south,east,north]. Setting bbox=None.")
                bbox = None
        
        # Initialize providers on first geocode call if not already done
        if not self._providers_initialized:
            self._initialize_providers()
        
        query_lower = query.lower().strip()
        
        # Normalize country_code to 2-letter format and validate
        normalized_country_code = None
        if country_code:
            normalized_country_code = normalize_country_code(country_code) if country_code else None
            if not normalized_country_code:
                logger.warning(f"Invalid country code provided: {country_code}")
                # Continue with no country restriction instead of failing
        
        # Check cache first if enabled
        if use_cache:
            # Check negative cache first to avoid unnecessary API calls
            if self._check_negative_cache(query_lower, normalized_country_code, bbox):
                logger.debug(f"Query '{query}' found in negative cache, skipping geocoding")
                return None
                
            # Check positive cache
            cached_result = self._check_cache(query_lower, normalized_country_code, bbox)
            if cached_result:
                self._increment_cache_hit(query_lower, normalized_country_code)
                logger.debug(f"Geocoding cache hit for '{query}' with country '{normalized_country_code}'")
                return cached_result
        
        # Try each provider in order until we get an acceptable result
        for provider in self.providers:
            try:
                logger.debug(f"Trying {provider.get_name()} provider for '{query}'")
                
                # Pass parameters to all providers with provider-specific bbox handling
                # Forward timeout parameter to each provider call
                if bbox and provider.get_name() == 'opencage':
                    # Convert [W,S,E,N] to (W,S,E,N) tuple for OpenCage region_bounds
                    west, south, east, north = bbox
                    region_bounds = (west, south, east, north)
                    result = provider.geocode(query, country_code=normalized_country_code, min_confidence=min_confidence, region_bounds=region_bounds, timeout=timeout)
                elif bbox and provider.get_name() == 'nominatim':
                    # Pass bbox directly to Nominatim
                    result = provider.geocode(query, country_code=normalized_country_code, min_confidence=min_confidence, bbox=bbox, timeout=timeout)
                else:
                    # No bbox support or no bbox provided
                    result = provider.geocode(query, country_code=normalized_country_code, min_confidence=min_confidence, timeout=timeout)
                
                # Compute effective threshold using provider-specific minimum
                effective_threshold = max(min_confidence, provider.get_confidence_threshold())
                
                if result and result.confidence_score >= effective_threshold:
                    logger.debug(f"Geocoding successful with {provider.get_name()}: '{query}' -> {result.display_name} (confidence: {result.confidence_score:.2f}, threshold: {effective_threshold:.2f})")
                    
                    # Save to cache if caching is enabled
                    if use_cache:
                        self._save_to_cache(query, query_lower, normalized_country_code, result, bbox)
                    
                    # Optionally cache in GlobalGazetteer for backward compatibility
                    if result.country_code == 'GB':
                        self._cache_in_gazetteer(query, result)
                    
                    return result
                elif result:
                    logger.debug(f"{provider.get_name()} returned low confidence result: {result.confidence_score:.2f} (required: {effective_threshold:.2f})")
                
            except NotImplementedError as e:
                logger.debug(f"Skipping {provider.get_name()} provider: {e}")
                continue
            except Exception as e:
                logger.error(f"Error with {provider.get_name()} provider for '{query}': {e}")
                continue
        
        logger.warning(f"All geocoding providers failed for '{query}' with min_confidence {min_confidence}")
        
        # Save failed attempt to negative cache if caching is enabled
        if use_cache:
            self._save_to_negative_cache(query, query_lower, normalized_country_code, bbox)
        
        return None
    
    def in_negative_cache(self, query: str, country_code: Optional[str] = None, bbox: Optional[List[float]] = None) -> bool:
        """
        Public method to check if query is in negative cache.
        
        Args:
            query: Location query string
            country_code: Optional ISO country code filter
            bbox: Optional bounding box as [west, south, east, north]
            
        Returns:
            True if query is in negative cache, False otherwise
        """
        if not query or not query.strip():
            return False
        
        query_lower = query.lower().strip()
        return self._check_negative_cache(query_lower, country_code, bbox)
    
    
    @staticmethod
    def _generate_cache_key(query_lower: str, country_code: Optional[str], bbox: Optional[List[float]] = None) -> tuple:
        """Generate cache key tuple including query, country_code, and bbox with rounding"""
        normalized_country = normalize_country_code(country_code) if country_code else None
        
        # Round bbox coordinates to reduce cache fragmentation (3 decimal places ~= 100m precision)
        bbox_tuple = None
        if bbox and len(bbox) == 4:
            rounded_bbox = tuple(round(coord, 3) for coord in bbox)
            bbox_tuple = rounded_bbox
        elif bbox:
            bbox_tuple = tuple(bbox)  # Keep original if not standard 4-coordinate format
            
        return (query_lower, normalized_country, bbox_tuple)
    
    def _check_cache(self, query_lower: str, country_code: Optional[str], bbox: Optional[List[float]] = None) -> Optional[GeocodeResult]:
        """Check cache for existing geocoding result with bbox support"""
        try:
            from .models import GeocodingCache
            import hashlib
            
            # Generate cache key including bbox
            cache_key = self._generate_cache_key(query_lower, country_code, bbox)
            cache_key_str = str(cache_key)
            bbox_hash = hashlib.md5(cache_key_str.encode()).hexdigest()[:8]  # Short hash for bbox+country
            
            # Normalize country_code for consistent cache lookup
            normalized_country_code = normalize_country_code(country_code) if country_code else None
            
            # For backward compatibility, if no bbox provided, use original lookup
            if bbox is None:
                qs = GeocodingCache.objects.filter(
                    query_lower=query_lower,
                    country_code=normalized_country_code
                )
            else:
                # Use external_id field to store bbox hash for enhanced cache keys
                # Namespace bbox hashes with "bbox:" prefix to avoid collisions with provider IDs
                # Guard for backward compatibility with models lacking external_id field
                fields = {f.name for f in GeocodingCache._meta.get_fields()}
                has_ext_id = 'external_id' in fields
                if has_ext_id:
                    qs = GeocodingCache.objects.filter(
                        query_lower=query_lower,
                        country_code=normalized_country_code,
                        external_id=f"bbox:{bbox_hash}"
                    )
                else:
                    # Fallback to basic query without external_id for backward compatibility
                    qs = GeocodingCache.objects.filter(
                        query_lower=query_lower,
                        country_code=normalized_country_code
                    )
            
            cache_entry = qs.order_by('-last_accessed', '-confidence_score', '-importance').first()
            
            if cache_entry:
                if cache_entry.is_expired:
                    logger.debug(f"Cache entry expired for '{query_lower}', removing")
                    cache_entry.delete()
                    return None
                
                return cache_entry.to_geocode_result()
                
        except Exception as e:
            logger.error(f"Cache lookup error for '{query_lower}': {e}")
        
        return None
    
    def _save_to_cache(
        self, 
        query: str, 
        query_lower: str, 
        country_code: Optional[str], 
        result: GeocodeResult,
        bbox: Optional[List[float]] = None
    ) -> None:
        """Save geocoding result to cache with bbox support"""
        try:
            from .models import GeocodingCache
            import hashlib
            
            # Generate cache key including bbox
            cache_key = self._generate_cache_key(query_lower, country_code, bbox)
            cache_key_str = str(cache_key)
            bbox_hash = hashlib.md5(cache_key_str.encode()).hexdigest()[:8]  # Short hash for bbox+country
            
            # Normalize country_code for consistent cache storage
            normalized_country_code = normalize_country_code(country_code) if country_code else None
            
            expires_at = timezone.now() + timedelta(days=self.cache_ttl_days) if self.cache_ttl_days > 0 else None
            
            # Use external_id to store bbox hash for enhanced cache keys
            # Namespace bbox hashes with "bbox:" prefix to avoid collisions with provider IDs
            # Guard for backward compatibility with models lacking external_id field
            cache_kwargs = {
                'query_lower': query_lower,
                'country_code': normalized_country_code,
            }
            fields = {f.name for f in GeocodingCache._meta.get_fields()}
            has_ext_id = 'external_id' in fields
            if has_ext_id:
                cache_kwargs['external_id'] = f"bbox:{bbox_hash}" if bbox else result.external_id  # Use bbox hash or original external_id
            
            cache_entry, created = GeocodingCache.objects.update_or_create(
                **cache_kwargs,
                defaults={
                    'query_text': query,
                    'coordinates': Point(result.lon, result.lat, srid=4326),
                    'display_name': result.display_name,
                    'place_type': result.place_type,
                    'place_class': result.place_class,
                    'confidence_score': result.confidence_score,
                    'provider_name': result.provider_name,
                    'importance': result.importance,
                    'buffer_km': result.buffer_km,
                    'expires_at': expires_at
                }
            )
            
            action = "Created" if created else "Updated"
            logger.debug(f"{action} cache entry for '{query}' from {result.provider_name}")
            
        except Exception as e:
            logger.error(f"Cache save error for '{query}': {e}")
    
    def _increment_cache_hit(self, query_lower: str, country_code: Optional[str]) -> None:
        """Increment hit count for cache analytics"""
        try:
            from .models import GeocodingCache
            from django.utils import timezone
            
            from django.db import models as django_models
            
            # Normalize country_code for consistent cache lookup
            normalized_country_code = normalize_country_code(country_code) if country_code else None
            
            GeocodingCache.objects.filter(
                query_lower=query_lower,
                country_code=normalized_country_code
            ).update(
                hit_count=django_models.F('hit_count') + 1,
                last_accessed=timezone.now()
            )
            
        except Exception as e:
            logger.error(f"Cache hit increment error: {e}")

    def _check_negative_cache(self, query_lower: str, country_code: Optional[str], bbox: Optional[List[float]] = None) -> bool:
        """Check if this query is in the negative cache (failed previously) with bbox support"""
        if not getattr(settings, 'GEOCODING_CACHE_NEGATIVE_RESULTS', True):
            return False
            
        try:
            from .models import NegativeGeocodingCache
            import hashlib
            
            # Generate cache key including bbox
            cache_key = self._generate_cache_key(query_lower, country_code, bbox)
            cache_key_str = str(cache_key)
            bbox_hash = hashlib.md5(cache_key_str.encode()).hexdigest()[:8]  # Short hash for bbox+country
            
            # Normalize country_code for consistent cache lookup
            normalized_country_code = normalize_country_code(country_code) if country_code else None
            
            # For backward compatibility, if no bbox provided, use original lookup
            if bbox is None:
                cache_entry = NegativeGeocodingCache.objects.filter(
                    query_lower=query_lower,
                    country_code=normalized_country_code
                ).first()
            else:
                # Use external_id field to store bbox hash for enhanced cache keys
                # Namespace bbox hashes with "bbox:" prefix to avoid collisions with provider IDs
                # Guard for backward compatibility with models lacking external_id field
                fields = {f.name for f in NegativeGeocodingCache._meta.get_fields()}
                has_ext_id = 'external_id' in fields
                if has_ext_id:
                    cache_entry = NegativeGeocodingCache.objects.filter(
                        query_lower=query_lower,
                        country_code=normalized_country_code,
                        external_id=f"bbox:{bbox_hash}"
                    ).first()
                else:
                    # Fallback to basic query without external_id for backward compatibility
                    cache_entry = NegativeGeocodingCache.objects.filter(
                        query_lower=query_lower,
                        country_code=normalized_country_code
                    ).first()
            
            if cache_entry:
                if cache_entry.is_expired:
                    logger.debug(f"Negative cache entry expired for '{query_lower}', removing")
                    cache_entry.delete()
                    return False
                else:
                    logger.debug(f"Negative cache hit for '{query_lower}' with country '{country_code}'")
                    # Increment hit count for analytics
                    cache_entry.hit_count += 1
                    cache_entry.save(update_fields=['hit_count', 'last_accessed'])
                    return True
                    
        except ImportError:
            # NegativeGeocodingCache model doesn't exist yet, skip negative caching
            logger.debug("NegativeGeocodingCache model not available, skipping negative cache check")
        except Exception as e:
            logger.error(f"Negative cache lookup error for '{query_lower}': {e}")
        
        return False
    
    def _save_to_negative_cache(
        self, 
        query: str, 
        query_lower: str, 
        country_code: Optional[str],
        bbox: Optional[List[float]] = None
    ) -> None:
        """Save failed geocoding attempt to negative cache with bbox support"""
        if not getattr(settings, 'GEOCODING_CACHE_NEGATIVE_RESULTS', True):
            return
            
        try:
            from .models import NegativeGeocodingCache
            import hashlib
            
            # Generate cache key including bbox
            cache_key = self._generate_cache_key(query_lower, country_code, bbox)
            cache_key_str = str(cache_key)
            bbox_hash = hashlib.md5(cache_key_str.encode()).hexdigest()[:8]  # Short hash for bbox+country
            
            # Normalize country_code for consistent cache storage
            normalized_country_code = normalize_country_code(country_code) if country_code else None
            
            # Calculate expiry time
            ttl_hours = getattr(settings, 'GEOCODING_NEGATIVE_CACHE_TTL_HOURS', 24)
            expires_at = timezone.now() + timedelta(hours=ttl_hours) if ttl_hours > 0 else None
            
            # Use external_id to store bbox hash for enhanced cache keys
            # Namespace bbox hashes with "bbox:" prefix to avoid collisions with provider IDs
            # Guard for backward compatibility with models lacking external_id field
            cache_kwargs = {
                'query_lower': query_lower,
                'country_code': normalized_country_code,
            }
            fields = {f.name for f in NegativeGeocodingCache._meta.get_fields()}
            has_ext_id = 'external_id' in fields
            if has_ext_id:
                cache_kwargs['external_id'] = f"bbox:{bbox_hash}" if bbox else None  # Use bbox hash or None for backward compatibility
            
            cache_entry, created = NegativeGeocodingCache.objects.update_or_create(
                **cache_kwargs,
                defaults={
                    'query_text': query,
                    'expires_at': expires_at,
                    'hit_count': 0
                }
            )
            
            action = "Created" if created else "Updated"
            logger.debug(f"{action} negative cache entry for '{query}'")
            
        except ImportError:
            # NegativeGeocodingCache model doesn't exist yet, skip negative caching
            logger.debug("NegativeGeocodingCache model not available, skipping negative cache save")
        except Exception as e:
            logger.error(f"Negative cache save error for '{query}': {e}")
    
    def _cache_in_gazetteer(self, query: str, result: GeocodeResult) -> None:
        """Cache successful results in GlobalGazetteer for backward compatibility with deduplication"""
        try:
            from datasets.models import GlobalGazetteer
            from django.contrib.gis.measure import Distance
            from django.contrib.gis.geos import Point as GEOSPoint
            
            # Don't cache if result already exists by name
            if GlobalGazetteer.objects.filter(name_lower=query.lower()).exists():
                return
            
            # Check for existing entries within ~200m of coordinates to avoid duplicates
            search_point = GEOSPoint(result.lon, result.lat, srid=4326)
            nearby_entries = GlobalGazetteer.objects.filter(
                coordinates__distance_lt=(search_point, Distance(m=getattr(settings, 'GAZETTEER_PROXIMITY_VALIDATION_DISTANCE_M', 200)))
            ).exists()
            
            if nearby_entries:
                logger.debug(f"Nearby entry exists within 200m of '{query}', skipping duplicate")
                return
                
            # Check for duplicate by display_name and country_code combination
            existing_by_name = GlobalGazetteer.objects.filter(
                display_name=result.display_name
            )
            if hasattr(GlobalGazetteer, 'country_code') and result.country_code:
                existing_by_name = existing_by_name.filter(country_code=result.country_code)
            
            if existing_by_name.exists():
                logger.debug(f"Entry with same display_name already exists for '{query}', skipping duplicate")
                return
            
            # Inspect available fields and build kwargs conditionally
            available_fields = {f.name for f in GlobalGazetteer._meta.get_fields()}
            
            # Required fields that should always be present
            kwargs = {
                'name': query.title(),
                'display_name': result.display_name,
                'place_type': result.place_type,
                'place_class': result.place_class,
                'coordinates': Point(result.lon, result.lat, srid=4326),
                'buffer_km': result.buffer_km,
                'importance': result.importance,
                'is_active': True,
            }
            
            # Global fields - add if available
            global_fields = {
                'country_code': result.country_code,
                'country_name': result.country_name,
                'admin_level_1': result.admin_hierarchy.get('level_1'),
                'admin_level_2': result.admin_hierarchy.get('level_2'), 
                'admin_level_3': result.admin_hierarchy.get('level_3'),
                'confidence_score': result.confidence_score,
                'external_id': result.external_id,
            }
            
            for field_name, field_value in global_fields.items():
                if field_name in available_fields:
                    kwargs[field_name] = field_value
                elif field_value is not None:
                    logger.debug(f"GlobalGazetteer field '{field_name}' not available, skipping (value: {field_value})")
            
            # Create gazetteer entry with validated fields
            GlobalGazetteer.objects.create(**kwargs)
            
            logger.debug(f"Cached geocoding result for '{query}' in GlobalGazetteer")
            
        except Exception as e:
            logger.error(f"Failed to cache geocoding result in GlobalGazetteer for '{query}': {e}")


def normalize_confidence_score(confidence: float, provider: str) -> float:
    """
    Normalize confidence scores across different providers for consistent comparison.
    
    Different providers use different confidence scoring systems:
    - OpenCage: 0-10 scale
    - Nominatim: 0-1 scale (sometimes 0-100)
    - Local gazetteer: 0-1 scale with different thresholds
    
    Args:
        confidence: Original confidence score from provider
        provider: Provider name ('OpenCage', 'Nominatim', 'local_gazetteer', etc.)
        
    Returns:
        Normalized confidence score in 0-1 range
    """
    if confidence is None:
        return 0.5  # Default neutral confidence
    
    try:
        provider_lower = provider.lower() if provider else 'unknown'
        
        if 'opencage' in provider_lower:
            # OpenCage uses 1-10 scale, normalize to 0-1
            # High quality results are typically 8-10
            normalized = max(0.0, min(1.0, confidence / 10.0))
            # Apply provider-specific curve adjustment
            # OpenCage tends to be conservative, so boost slightly
            if normalized > 0.6:
                normalized = normalized * 0.9 + 0.1  # Slight boost for good results
            return normalized
            
        elif 'nominatim' in provider_lower:
            # Nominatim can use 0-1 or 0-100 scale
            if confidence > 1.0:
                # Likely 0-100 scale, convert to 0-1
                normalized = max(0.0, min(1.0, confidence / 100.0))
            else:
                normalized = max(0.0, min(1.0, confidence))
            
            # Nominatim tends to be optimistic, apply slight reduction
            if normalized > 0.8:
                normalized = normalized * 0.95  # Slight reduction for very high scores
            return normalized
            
        elif 'gazetteer' in provider_lower or 'local' in provider_lower:
            # Local gazetteer uses 0-1 scale but with different characteristics
            normalized = max(0.0, min(1.0, confidence))
            # Local results are typically high quality when found
            # Apply conservative scaling to align with global providers
            if normalized > 0.7:
                normalized = normalized * 1.05  # Slight boost for local precision
                normalized = min(1.0, normalized)  # Ensure we don't exceed 1.0
            return normalized
            
        else:
            # Unknown provider, assume 0-1 scale and apply minimal processing
            return max(0.0, min(1.0, confidence))
            
    except (TypeError, ValueError) as e:
        logger.warning(f"Failed to normalize confidence score {confidence} for provider {provider}: {e}")
        return 0.5  # Safe default


# Shared singleton instance for efficient reuse
_shared_geocoding_service = None

def get_geocoding_service() -> GlobalGeocodingService:
    """Get the shared GlobalGeocodingService singleton instance"""
    global _shared_geocoding_service
    if _shared_geocoding_service is None:
        _shared_geocoding_service = GlobalGeocodingService()
    return _shared_geocoding_service
