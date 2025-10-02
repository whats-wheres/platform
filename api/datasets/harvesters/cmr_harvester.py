"""
NASA Common Metadata Repository (CMR) harvester implementation
Integrates with NASA's CMR API to harvest Earth science data metadata
"""
<<<<<<< HEAD
import requests
from typing import Dict, List, Optional, Any
from .base_harvester import BaseHarvester
import logging
=======
import logging
from typing import Any, Dict, List, Optional

from .base_harvester import BaseHarvester
from .normalized_dataset_parts import DatasetEndpointData
>>>>>>> origin/main

logger = logging.getLogger(__name__)


class CMRHarvester(BaseHarvester):
    """
    Harvester for NASA Common Metadata Repository (CMR)
    Discovers and harvests Earth observation datasets from NASA's data catalog
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
<<<<<<< HEAD
        config = config or {}
        super().__init__(config)
        
        # CMR API configuration
        self.cmr_base_url = config.get('cmr_base_url', 'https://cmr.earthdata.nasa.gov')
        self.max_results = config.get('max_results', 100)
        self.providers = config.get('providers', ['ORNL_CLOUD', 'POCLOUD', 'LPCLOUD', 'NSIDC_CPRD'])
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'GISDataPlatform/1.0',
            'Accept': 'application/json'
=======
        runtime_config = config or {}
        
        # Call parent constructor first to set up session and configuration
        super().__init__(runtime_config)

        # CMR-specific configuration with merged config support
        self.cmr_base_url = self.config.get('cmr_base_url', 'https://cmr.earthdata.nasa.gov')
        self.max_results = self.config.get('max_results', 100)
        self.providers = self.config.get('providers', ['ORNL_CLOUD', 'POCLOUD', 'LPCLOUD', 'NSIDC_CPRD'])

        # Initialize geographic filtering counters
        self.filtered_in = 0
        self.filtered_out = 0

        # Update session headers for CMR API - session is already created by BaseHarvester
        self.session.headers.update({
            'User-Agent': 'GISDataPlatform/1.0',
            'Accept': 'application/json',
            'Client-Id': 'GISDataPlatform'
>>>>>>> origin/main
        })
    
    @property
    def source_name(self) -> str:
        return "NASA CMR"
    
    @property
    def source_description(self) -> str:
        return "NASA's Common Metadata Repository - comprehensive catalog of Earth science data from NASA missions"
    
    @property
    def source_type(self) -> str:
        return "API"
    
    @property
    def base_url(self) -> str:
        return self.cmr_base_url
<<<<<<< HEAD
=======

    
    @property
    def dataset_coverage(self) -> str:
        """Return the effective coverage area based on configuration"""
        if self.geo_mode == 'uk_only':
            return "United Kingdom"
        elif self.geo_mode == 'global':
            return "Global"
        else:
            return "Configured Region"
>>>>>>> origin/main
    
    def discover_datasets(self) -> List[Dict[str, Any]]:
        """
        Discover datasets from NASA CMR
        Returns list of dataset metadata
        """
        datasets = []
        
        for provider in self.providers:
            try:
                provider_datasets = self._fetch_collections_for_provider(provider)
                datasets.extend(provider_datasets)
                logger.info(f"Discovered {len(provider_datasets)} collections from provider {provider}")
            except Exception as e:
<<<<<<< HEAD
                logger.error(f"Error fetching collections for provider {provider}: {e}")
=======
                logger.exception(f"Error fetching collections for provider {provider}: {e}")
>>>>>>> origin/main
                continue
        
        logger.info(f"Total discovered datasets: {len(datasets)}")
        return datasets
    
    def _fetch_collections_for_provider(self, provider: str) -> List[Dict[str, Any]]:
        """Fetch collections for a specific data provider"""
<<<<<<< HEAD
        collections = []
        page_size = 20
        page_num = 1
        
=======
        collections: List[Dict[str, Any]] = []
        page_size = 20
        search_after = None  # CMR-Search-After token for deep pagination

>>>>>>> origin/main
        while len(collections) < self.max_results:
            url = f"{self.cmr_base_url}/search/collections.json"
            params = {
                'provider': provider,
                'page_size': page_size,
<<<<<<< HEAD
                'page_num': page_num,
                'has_granules': 'true',  # Only collections with actual data
                'downloadable': 'true',   # Only downloadable data
                'bounding_box': '-8.74,49.84,1.96,60.9'  # UK bounding box: west,south,east,north
            }
            
            try:
                response = self.session.get(url, params=params, timeout=30)
                response.raise_for_status()
                
                data = response.json()
                feed_entries = data.get('feed', {}).get('entry', [])
                
                if not feed_entries:
                    break
                
=======
                'has_granules': 'true',
                'downloadable': 'true',
            }
            
            # Add bounding box parameter conditionally based on geo_mode
            if self.geo_mode != 'global' and isinstance(self.allowed_bbox, (list, tuple)) and len(self.allowed_bbox) == 4:
                try:
                    params['bounding_box'] = self._format_bbox_query(self.allowed_bbox)
                except Exception:
                    logger.warning('Skipping bounding_box due to invalid allowed_bbox: %s', self.allowed_bbox)

            headers = {}
            if search_after:
                headers['CMR-Search-After'] = search_after

            try:
                response = self.session.get(url, params=params, headers=headers, timeout=self.performance_config['timeout_seconds'])
                response.raise_for_status()

                # Capture search-after for next request
                search_after = response.headers.get('CMR-Search-After', search_after)

                data = response.json()
                feed_entries = data.get('feed', {}).get('entry', [])

                if not feed_entries:
                    break

>>>>>>> origin/main
                for entry in feed_entries:
                    collection_metadata = self._parse_cmr_collection(entry, provider)
                    if collection_metadata:
                        collections.append(collection_metadata)
<<<<<<< HEAD
                
                page_num += 1
                
                # Break if we got fewer results than page_size (last page)
                if len(feed_entries) < page_size:
                    break
                    
            except Exception as e:
                logger.error(f"Error fetching page {page_num} for provider {provider}: {e}")
                break
        
        return collections[:self.max_results]
=======

                if len(feed_entries) < page_size:
                    break

            except Exception as e:
                logger.exception(f"Error fetching collections for provider {provider}: {e}")
                break

        return collections[: self.max_results]
>>>>>>> origin/main
    
    def _parse_cmr_collection(self, entry: Dict[str, Any], provider: str) -> Optional[Dict[str, Any]]:
        """Parse CMR collection entry into standardized metadata"""
        try:
            # Handle different entry formats from CMR API
<<<<<<< HEAD
            if isinstance(entry, str):
                logger.warning(f"Received string entry instead of dict: {entry}")
=======
            if not isinstance(entry, dict):
                logger.warning(f"Received non-dict entry instead of dict: {type(entry).__name__} - {entry}")
>>>>>>> origin/main
                return None
            
            # Basic metadata
            concept_id = entry.get('id', '')
            title = entry.get('title', 'Unknown Dataset')
            summary = entry.get('summary', '')
            
            # Get detailed metadata if available
            time_start = None
            time_end = None
            if 'time_start' in entry:
                time_start = entry['time_start']
            if 'time_end' in entry:
                time_end = entry['time_end']
            
<<<<<<< HEAD
            # Spatial extent - only process if intersects with UK
            bbox = None
            geometry = None
            uk_bounds = [-8.74, 49.84, 1.96, 60.9]  # UK bounding box
            
            if 'boxes' in entry and entry['boxes']:
                # CMR boxes format: [south, west, north, east]
                box = entry['boxes'][0].split()
                if len(box) == 4:
                    south, west, north, east = map(float, box)
                    
                    # Check if dataset intersects with UK bounds
                    if not self._intersects_uk(west, south, east, north, uk_bounds):
                        return None  # Skip datasets that don't cover UK
                    
                    bbox = [west, south, east, north]  # Convert to our format
=======
            # Spatial extent processing
            bbox = None
            geometry = None
            
            if 'boxes' in entry and entry['boxes']:
                boxes = entry['boxes']
                if isinstance(boxes, list) and boxes:
                    try:
                        # CMR boxes format: [south, west, north, east]
                        if isinstance(boxes[0], str):
                            box = boxes[0].split()
                            if len(box) == 4:
                                south, west, north, east = map(float, box)
                                bbox = [west, south, east, north]  # Convert to our format
                    except (ValueError, TypeError) as e:
                        logger.warning(f"Failed to parse bbox from entry {entry.get('id', 'unknown')}: {e}")
                        # Continue without bbox
>>>>>>> origin/main
            
            # Data characteristics
            processing_level = None
            platform = None
            instruments = []
            
            if 'processing_level_id' in entry:
                processing_level = entry['processing_level_id']
            
            if 'platforms' in entry:
                platforms = entry['platforms']
                if platforms and isinstance(platforms, list):
<<<<<<< HEAD
                    platform = platforms[0].get('short_name', '')
                    for p in platforms:
                        if 'instruments' in p:
                            for inst in p['instruments']:
                                if 'short_name' in inst:
                                    instruments.append(inst['short_name'])
=======
                    for p in platforms:
                        if isinstance(p, dict):  # Validate platform is dict
                            if not platform:  # Set platform from first valid entry
                                platform = p.get('short_name', '')
                            if 'instruments' in p and isinstance(p['instruments'], list):
                                for inst in p['instruments']:
                                    if isinstance(inst, dict) and 'short_name' in inst:  # Validate instrument is dict
                                        instruments.append(inst['short_name'])
>>>>>>> origin/main
            
            # Keywords and themes
            keywords = []
            science_keywords = entry.get('science_keywords', [])
<<<<<<< HEAD
            for keyword_group in science_keywords:
                if isinstance(keyword_group, dict):
                    for key in ['category', 'topic', 'term', 'variable_level_1']:
                        if key in keyword_group and keyword_group[key]:
                            keywords.append(keyword_group[key])
=======
            if isinstance(science_keywords, list):  # Ensure it's a list
                for keyword_group in science_keywords:
                    if isinstance(keyword_group, dict):  # Validate each keyword_group is dict
                        for key in ['category', 'topic', 'term', 'variable_level_1']:
                            val = keyword_group.get(key)
                            if isinstance(val, str) and val:
                                keywords.append(val)
>>>>>>> origin/main
            
            # Determine data type from keywords and processing level
            data_type = self._determine_data_type(keywords, processing_level)
            
            # Topic categories based on science keywords
<<<<<<< HEAD
            topic_categories = self._map_science_keywords_to_topics(science_keywords)
            
            # Format information
            formats_available = ['NetCDF', 'HDF5', 'GeoTIFF']  # Common NASA formats
            
            # Build standardized metadata
=======
            topic_categories = self._map_science_keywords_to_topics(science_keywords if isinstance(science_keywords, list) else [])
            
            # Extract endpoint information from CMR metadata
            endpoints = self._extract_cmr_endpoints(entry, concept_id)
            
            # Format information (legacy)
            formats_available = ['NetCDF', 'HDF5', 'GeoTIFF']  # Common NASA formats
            
            # Build standardized metadata for geographic filtering
>>>>>>> origin/main
            metadata = {
                'external_id': concept_id,
                'title': title,
                'description': summary,
                'data_type': data_type,
                'keywords': keywords,
                'topic_categories': topic_categories,
                'themes': ['Earth Science', 'Remote Sensing', 'NASA'],
                'semantic_tags': self._generate_semantic_tags(keywords, platform, instruments),
<<<<<<< HEAD
=======
                'endpoints': endpoints,
>>>>>>> origin/main
                'formats_available': formats_available,
                'licensing': 'open',  # NASA data is generally open
                'license_url': 'https://earthdata.nasa.gov/earth-observation-data/data-use-policy',
                'access_methods': ['download', 'api'],
<<<<<<< HEAD
                'source_url': f"https://cmr.earthdata.nasa.gov/search/concepts/{concept_id}",
=======
                'source_url': f"{self.cmr_base_url}/search/concepts/{concept_id}",
>>>>>>> origin/main
                'coordinate_system': 'EPSG:4326',  # Most NASA data uses WGS84
                'processing_level': processing_level,
                'platform': platform,
                'instruments': instruments,
                'contact_organization': f'NASA - {provider}',
                'contact_role': 'distributor',
                'lineage_statement': f'NASA Earth science data product from {provider} provider',
                'purpose': 'Earth science research and applications',
                'temporal_start': time_start,
                'temporal_end': time_end,
                'bbox': bbox,
                'geometry': self._create_geometry_from_bbox(bbox) if bbox else None,
                'quality_score': 90.0,  # NASA data generally high quality
                'is_public': True,
                'is_available': True
            }
            
<<<<<<< HEAD
            return metadata
            
        except Exception as e:
            logger.error(f"Error parsing CMR collection {entry.get('id', 'unknown')}: {e}")
=======
            # Use BaseHarvester's standardized geographic filtering
            if not self.passes_geographic_filter(metadata):
                logger.debug(f"Dataset {concept_id} filtered out - does not match geographic criteria")
                self.filtered_out += 1
                return None
            
            self.filtered_in += 1
            return metadata
            
        except Exception as e:
            entry_id = entry.get('id', 'unknown') if isinstance(entry, dict) else 'unknown'
            logger.exception(f"Error parsing CMR collection {entry_id}: {e}")
            logger.debug(f"Failed entry type: {type(entry).__name__}, content: {str(entry)[:200]}")
>>>>>>> origin/main
            return None
    
    def _determine_data_type(self, keywords: List[str], processing_level: str) -> str:
        """Determine data type from keywords and processing level"""
        keywords_lower = [k.lower() for k in keywords]
        
        # Check for raster/grid data indicators
        raster_indicators = ['grid', 'image', 'raster', 'satellite', 'modis', 'landsat', 'radar']
        if any(indicator in ' '.join(keywords_lower) for indicator in raster_indicators):
            return 'raster'
        
        # Check for vector data indicators
        vector_indicators = ['vector', 'point', 'station', 'track', 'trajectory']
        if any(indicator in ' '.join(keywords_lower) for indicator in vector_indicators):
            return 'vector'
        
        # Check for time series indicators
        timeseries_indicators = ['time series', 'temporal', 'daily', 'monthly', 'yearly']
        if any(indicator in ' '.join(keywords_lower) for indicator in timeseries_indicators):
            return 'timeseries'
        
        # Default to raster for most NASA remote sensing data
        return 'raster'
    
    def _map_science_keywords_to_topics(self, science_keywords: List[Dict]) -> List[str]:
        """Map NASA science keywords to ISO topic categories"""
        topic_mapping = {
            'atmosphere': 'climatologyMeteorologyAtmosphere',
            'climate': 'climatologyMeteorologyAtmosphere',
            'weather': 'climatologyMeteorologyAtmosphere',
            'ocean': 'oceans',
            'land surface': 'imageryBaseMapsEarthCover',
            'vegetation': 'biota',
            'agriculture': 'farming',
            'cryosphere': 'climatologyMeteorologyAtmosphere',
            'human dimensions': 'society',
            'solid earth': 'geoscientificInformation',
            'paleoclimate': 'geoscientificInformation'
        }
        
        topics = set()
        for keyword_group in science_keywords:
            if isinstance(keyword_group, dict):
                category = keyword_group.get('category', '').lower()
                topic = keyword_group.get('topic', '').lower()
                
                # Map category
                if category in topic_mapping:
                    topics.add(topic_mapping[category])
                
                # Map topic
                for key_phrase, iso_topic in topic_mapping.items():
                    if key_phrase in topic:
                        topics.add(iso_topic)
        
        return list(topics)
    
    def _generate_semantic_tags(self, keywords: List[str], platform: str, instruments: List[str]) -> List[str]:
        """Generate semantic tags from various metadata fields"""
        tags = set()
        
        # Add processed keywords
        for keyword in keywords:
            if keyword and len(keyword) > 2:
                tags.add(keyword.lower().replace(' ', '_'))
        
        # Add platform and instruments
        if platform:
            tags.add(platform.lower())
        
        for instrument in instruments:
            if instrument:
                tags.add(instrument.lower())
        
        # Add common NASA/Earth science tags
        tags.update(['nasa', 'earth_science', 'remote_sensing', 'satellite'])
        
        return list(tags)[:20]  # Limit to 20 tags
    
<<<<<<< HEAD
    def _create_geometry_from_bbox(self, bbox: List[float]) -> str:
=======
    def _create_geometry_from_bbox(self, bbox: List[float]) -> Optional[str]:
>>>>>>> origin/main
        """Create WKT polygon from bounding box"""
        if not bbox or len(bbox) != 4:
            return None
        
        west, south, east, north = bbox
        
        # Create polygon coordinates
        coords = [
            [west, south],   # SW
            [east, south],   # SE
            [east, north],   # NE
            [west, north],   # NW
            [west, south]    # Close polygon
        ]
        
        coords_str = ', '.join([f'{lon} {lat}' for lon, lat in coords])
        return f"POLYGON(({coords_str}))"
    
<<<<<<< HEAD
    def _intersects_uk(self, west: float, south: float, east: float, north: float, uk_bounds: List[float]) -> bool:
        """Check if bounding box intersects with UK bounds"""
        uk_west, uk_south, uk_east, uk_north = uk_bounds
        
        # Check if bounding boxes intersect
        return not (east < uk_west or west > uk_east or north < uk_south or south > uk_north)
=======
    def _format_bbox_query(self, bbox: List[float]) -> str:
        """Format bbox list [W,S,E,N] into CMR 'bounding_box' string."""
        west, south, east, north = bbox
        return f"{west},{south},{east},{north}"
    
    def _extract_cmr_endpoints(self, entry: Dict[str, Any], concept_id: str) -> List[DatasetEndpointData]:
        """Extract endpoint information from CMR collection metadata."""
        endpoints = []
        
        try:
            # 1. Data granule access URLs
            if 'links' in entry:
                for link in entry['links']:
                    if isinstance(link, dict):
                        href = link.get('href', '')
                        rel = link.get('rel', '')
                        title = link.get('title', '')
                        
                        # Determine endpoint type from relationship
                        if rel == 'http://esipfed.org/ns/fedsearch/1.1/data#':
                            # Direct data access
                            formats = self._extract_formats_from_url(href)
                            endpoints.append(DatasetEndpointData(
                                method='download',
                                url=href,
                                formats_available=formats,
                                is_primary=True
                            ))
                        elif rel == 'http://esipfed.org/ns/fedsearch/1.1/service#':
                            # Service endpoint (OGC services)
                            service_type = self._determine_service_type(href, title)
                            endpoints.append(DatasetEndpointData(
                                method=service_type,
                                url=href,
                                formats_available=[],
                                is_primary=False
                            ))
                        elif rel == 'http://esipfed.org/ns/fedsearch/1.1/browse#':
                            # Browse/preview endpoint
                            endpoints.append(DatasetEndpointData(
                                method='api',  # Map preview to api (valid choice)
                                url=href,
                                formats_available=['image/png', 'image/jpeg'],
                                is_primary=False
                            ))
            
            # 2. NASA Earthdata API endpoints
            earthdata_api_url = f"https://cmr.earthdata.nasa.gov/search/granules.json?collection_concept_id={concept_id}"
            endpoints.append(DatasetEndpointData(
                method='api',
                url=earthdata_api_url,
                formats_available=['application/json', 'application/xml'],
                is_primary=len(endpoints) == 0  # Primary if no other endpoints
            ))
            
            # 3. OPeNDAP endpoints (common for NASA data)
            opendap_patterns = ['opendap', 'dods', 'thredds']
            for link in entry.get('links', []):
                if isinstance(link, dict):
                    href = link.get('href', '').lower()
                    title = link.get('title', '').lower()
                    
                    if any(pattern in href or pattern in title for pattern in opendap_patterns):
                        endpoints.append(DatasetEndpointData(
                            method='api',  # Map opendap to api (valid choice)
                            url=link.get('href', ''),
                            formats_available=['application/x-netcdf'],
                            is_primary=False
                        ))
                        break
            
            # 4. WMS/WCS services if available
            wms_patterns = ['wms', 'getcapabilities']
            for link in entry.get('links', []):
                if isinstance(link, dict):
                    href = link.get('href', '').lower()
                    title = link.get('title', '').lower()
                    
                    if any(pattern in href or pattern in title for pattern in wms_patterns):
                        service_type = 'wms' if 'wms' in href or 'wms' in title else 'wcs'
                        endpoints.append(DatasetEndpointData(
                            method=service_type,
                            url=link.get('href', ''),
                            formats_available=['image/png', 'image/jpeg'] if service_type == 'wms' else ['image/tiff'],
                            is_primary=False
                        ))
            
            # Ensure we have at least one endpoint
            if not endpoints:
                # Fallback to CMR concept URL
                fallback_url = f"{self.cmr_base_url}/search/concepts/{concept_id}"
                endpoints.append(DatasetEndpointData(
                    method='api',  # Map metadata to api (valid choice)
                    url=fallback_url,
                    formats_available=['application/json', 'application/xml'],
                    is_primary=True
                ))
            
        except Exception as e:
            logger.warning(f"Error extracting endpoints from CMR entry {concept_id}: {e}")
            # Return minimal endpoint on error
            fallback_url = f"{self.cmr_base_url}/search/concepts/{concept_id}"
            endpoints = [DatasetEndpointData(
                method='api',  # Map metadata to api (valid choice)
                url=fallback_url,
                formats_available=['application/json'],
                is_primary=True
            )]
        
        return endpoints
    
    def _extract_formats_from_url(self, url: str) -> List[str]:
        """Extract likely file formats from URL patterns."""
        formats = []
        url_lower = url.lower()
        
        if '.nc' in url_lower or 'netcdf' in url_lower:
            formats.append('application/x-netcdf')
        if '.hdf' in url_lower or '.h5' in url_lower:
            formats.append('application/x-hdf')
        if '.tif' in url_lower or 'geotiff' in url_lower:
            formats.append('image/tiff')
        if '.zip' in url_lower:
            formats.append('application/zip')
        if '.xml' in url_lower:
            formats.append('application/xml')
        
        # Default formats if none detected
        if not formats:
            formats = ['application/octet-stream']
        
        return formats
    
    def _determine_service_type(self, url: str, title: str) -> str:
        """Determine service type from URL and title."""
        url_lower = url.lower()
        title_lower = title.lower()
        
        if 'wms' in url_lower or 'wms' in title_lower:
            return 'wms'
        elif 'wfs' in url_lower or 'wfs' in title_lower:
            return 'wfs'
        elif 'wcs' in url_lower or 'wcs' in title_lower:
            return 'wcs'
        elif 'opendap' in url_lower or 'opendap' in title_lower:
            return 'api'  # Map opendap to api (valid choice)
        elif 'thredds' in url_lower or 'thredds' in title_lower:
            return 'api'  # Map thredds to api (valid choice)
        else:
            return 'api'  # Map generic service to api (valid choice)  # Generic service
>>>>>>> origin/main
