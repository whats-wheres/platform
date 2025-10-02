# Harvester System Updates for Database Normalisation

## Overview

The harvester system has been comprehensively updated to work with the normalised database schema whilst maintaining backward compatibility and improving data quality validation. The updates include enhanced data mapping, relationship management, and sophisticated error handling.

## Architecture Changes

### New Data Flow Architecture

#### Before Normalisation
```
Raw Data → Simple Mapping → Single Wide Table Insert
```

#### After Normalisation  
```
Raw Data → HarvestedDatasetParts → Multi-Table Population → Validation → Transaction Commit
```

### Core Components

#### HarvestedDatasetParts Container
```python
class HarvestedDatasetParts:
    """Container for all components of a normalised dataset"""
    
    def __init__(self):
        self.dataset_data = {}           # Core dataset fields
        self.coverage_data = {}          # Spatial coverage information
        self.endpoints = []              # Access endpoints (1:N)
        self.countries = []              # Country relationships with coverage %
        self.classifications = []        # Classifications with confidence scores
        self.usage_data = {}            # Usage statistics
        self.metadata = {}              # Provider-specific JSONB data
        self.validation_errors = []     # Validation issues
    
    def validate(self):
        """Comprehensive validation of all components"""
        errors = []
        
        # Core dataset validation
        if not self.dataset_data.get('title'):
            errors.append("Dataset title is required")
        if not self.dataset_data.get('source_id'):
            errors.append("Dataset source_id is required")
            
        # Country code validation
        valid_countries = Country.get_valid_alpha3_codes()
        for country in self.countries:
            if country.get('alpha_3') not in valid_countries:
                errors.append(f"Invalid country code: {country.get('alpha_3')}")
        
        # Endpoint validation
        valid_endpoint_types = ['WMS', 'WFS', 'WCS', 'WMTS', 'API', 'DOWNLOAD', 'PORTAL']
        for endpoint in self.endpoints:
            if endpoint.get('endpoint_type') not in valid_endpoint_types:
                errors.append(f"Invalid endpoint type: {endpoint.get('endpoint_type')}")
            if not endpoint.get('url'):
                errors.append("Endpoint URL is required")
        
        # Coverage percentage validation
        for country in self.countries:
            coverage = country.get('coverage_percentage', 0)
            if not 0 <= coverage <= 100:
                errors.append(f"Invalid coverage percentage: {coverage}")
        
        self.validation_errors = errors
        return len(errors) == 0
    
    def get_summary(self):
        """Return summary of harvested components"""
        return {
            'has_dataset_data': bool(self.dataset_data),
            'has_spatial_data': bool(self.coverage_data),
            'endpoint_count': len(self.endpoints),
            'country_count': len(self.countries),
            'classification_count': len(self.classifications),
            'validation_errors': len(self.validation_errors)
        }
```

## BaseHarvester Updates

### Enhanced Base Class
```python
class BaseHarvester:
    """Enhanced base harvester with normalised schema support"""
    
    def __init__(self, provider_name):
        self.provider_name = provider_name
        self.country_mapper = CountryMapper()
        self.classification_mapper = ClassificationMapper()
        self.endpoint_extractor = EndpointExtractor()
        self.spatial_processor = SpatialDataProcessor()
        
        # Statistics tracking
        self.stats = {
            'processed': 0,
            'created': 0,
            'updated': 0,
            'errors': 0,
            'warnings': 0,
            'skipped': 0
        }
        
        # Configuration
        self.batch_size = getattr(settings, 'HARVESTER_BATCH_SIZE', 100)
        self.validation_level = getattr(settings, 'HARVESTER_VALIDATION_LEVEL', 'strict')
    
    def harvest_datasets(self, raw_datasets):
        """Main harvesting method with comprehensive error handling"""
        logger.info(f"Starting harvest of {len(raw_datasets)} datasets from {self.provider_name}")
        
        successful_parts = []
        
        for raw_data in raw_datasets:
            try:
                # Process raw data into normalised components
                parts = self.process_dataset(raw_data)
                
                # Validate components
                if parts.validate():
                    successful_parts.append(parts)
                    
                    # Batch processing
                    if len(successful_parts) >= self.batch_size:
                        self._save_batch(successful_parts)
                        successful_parts = []
                        
                else:
                    self._handle_validation_errors(raw_data, parts)
                    
            except Exception as e:
                self._handle_processing_error(raw_data, e)
        
        # Save remaining datasets
        if successful_parts:
            self._save_batch(successful_parts)
        
        logger.info(f"Harvest completed: {self.stats}")
        return self.stats
    
    def process_dataset(self, raw_data):
        """Process raw data into HarvestedDatasetParts"""
        parts = HarvestedDatasetParts()
        
        # Extract core dataset information
        parts.dataset_data = self.extract_dataset_data(raw_data)
        
        # Extract spatial coverage with validation
        parts.coverage_data = self.extract_spatial_data(raw_data)
        
        # Extract and validate endpoints
        parts.endpoints = self.extract_endpoints(raw_data)
        
        # Map countries with spatial detection
        parts.countries = self.map_countries(raw_data, parts.coverage_data)
        
        # Map classifications with confidence scoring
        parts.classifications = self.map_classifications(raw_data)
        
        # Extract usage data
        parts.usage_data = self.extract_usage_data(raw_data)
        
        # Extract provider-specific metadata
        parts.metadata = self.extract_metadata(raw_data)
        
        return parts
    
    def _save_batch(self, parts_list):
        """Save a batch of dataset parts in a single transaction"""
        with transaction.atomic():
            for parts in parts_list:
                try:
                    dataset, created = self._save_dataset_parts(parts)
                    
                    if created:
                        self.stats['created'] += 1
                    else:
                        self.stats['updated'] += 1
                    
                    self.stats['processed'] += 1
                    
                except Exception as e:
                    logger.error(f"Error saving dataset: {e}")
                    self.stats['errors'] += 1
    
    def _save_dataset_parts(self, parts):
        """Save individual dataset parts to database"""
        # Create or update core dataset
        dataset, created = Dataset.objects.update_or_create(
            provider=self.provider_name,
            source_id=parts.dataset_data['source_id'],
            defaults=parts.dataset_data
        )
        
        # Save related components
        self._save_coverage_data(dataset, parts.coverage_data)
        self._save_usage_data(dataset, parts.usage_data)
        self._save_metadata(dataset, parts.metadata)
        self._update_endpoints(dataset, parts.endpoints)
        self._update_country_relationships(dataset, parts.countries)
        self._update_classification_relationships(dataset, parts.classifications)
        
        return dataset, created
    
    def _save_coverage_data(self, dataset, coverage_data):
        """Save or update spatial coverage data"""
        if coverage_data:
            DatasetCoverage.objects.update_or_create(
                dataset=dataset,
                defaults=coverage_data
            )
    
    def _update_endpoints(self, dataset, endpoint_data):
        """Update dataset endpoints with change detection"""
        if not endpoint_data:
            return
        
        # Get existing endpoint URLs
        existing_urls = set(dataset.endpoints.values_list('url', flat=True))
        new_urls = set(ep['url'] for ep in endpoint_data)
        
        # Remove endpoints no longer present
        removed_urls = existing_urls - new_urls
        if removed_urls:
            dataset.endpoints.filter(url__in=removed_urls).delete()
            logger.info(f"Removed {len(removed_urls)} endpoints for dataset {dataset.id}")
        
        # Create or update endpoints
        for ep_data in endpoint_data:
            endpoint, created = DatasetEndpoint.objects.update_or_create(
                dataset=dataset,
                url=ep_data['url'],
                defaults=ep_data
            )
            if created:
                logger.debug(f"Created new endpoint: {ep_data['url']}")
    
    def _update_country_relationships(self, dataset, country_data):
        """Update country relationships with coverage tracking"""
        if not country_data:
            return
        
        # Get existing country relationships
        existing_countries = set(
            dataset.countries.values_list('country__alpha_3', flat=True)
        )
        new_countries = set(c['alpha_3'] for c in country_data)
        
        # Remove countries no longer present
        removed_countries = existing_countries - new_countries
        if removed_countries:
            DatasetCountry.objects.filter(
                dataset=dataset,
                country__alpha_3__in=removed_countries
            ).delete()
        
        # Update or create country relationships
        for country_info in country_data:
            try:
                country = Country.objects.get(alpha_3=country_info['alpha_3'])
                
                relationship, created = DatasetCountry.objects.update_or_create(
                    dataset=dataset,
                    country=country,
                    defaults={
                        'coverage_percentage': country_info.get('coverage_percentage', 100.0),
                        'auto_detected': country_info.get('auto_detected', False),
                        'detection_confidence': country_info.get('detection_confidence', 1.0)
                    }
                )
                
                if created:
                    logger.debug(f"Created country relationship: {dataset.id} -> {country.alpha_3}")
                    
            except Country.DoesNotExist:
                logger.warning(f"Country not found: {country_info['alpha_3']}")
                self.stats['warnings'] += 1
    
    def _update_classification_relationships(self, dataset, classification_data):
        """Update classification relationships with confidence scoring"""
        if not classification_data:
            return
        
        # Remove existing auto-assigned classifications
        DatasetClassification.objects.filter(
            dataset=dataset,
            auto_assigned=True
        ).delete()
        
        # Create new classification relationships
        for class_info in classification_data:
            try:
                classification = Classification.objects.get(
                    scheme=class_info['scheme'],
                    code=class_info['code']
                )
                
                DatasetClassification.objects.create(
                    dataset=dataset,
                    classification=classification,
                    confidence_score=class_info.get('confidence_score', 1.0),
                    auto_assigned=class_info.get('auto_assigned', True)
                )
                
            except Classification.DoesNotExist:
                # Create missing classification
                classification = Classification.objects.create(
                    scheme=class_info['scheme'],
                    code=class_info['code'],
                    label=class_info.get('label', class_info['code'].title()),
                    description=f"Auto-created from {self.provider_name} harvest"
                )
                
                DatasetClassification.objects.create(
                    dataset=dataset,
                    classification=classification,
                    confidence_score=class_info.get('confidence_score', 0.7),  # Lower confidence for new classifications
                    auto_assigned=True
                )
                
                logger.info(f"Created new classification: {class_info['scheme']} - {class_info['code']}")
```

### Abstract Methods for Provider Implementation
```python
# Abstract methods that each harvester must implement
def extract_dataset_data(self, raw_data):
    """Extract core dataset information"""
    raise NotImplementedError("Subclasses must implement extract_dataset_data")

def extract_spatial_data(self, raw_data):
    """Extract spatial coverage information"""
    return {}  # Default: no spatial data

def extract_endpoints(self, raw_data):
    """Extract access endpoints"""
    return []  # Default: no endpoints

def extract_metadata(self, raw_data):
    """Extract provider-specific metadata"""
    return {}  # Default: no additional metadata

def map_countries(self, raw_data, spatial_data=None):
    """Map country coverage using various sources"""
    countries = []
    
    # Use country mapper for keyword-based detection
    keyword_countries = self.country_mapper.map_country_codes(
        self._extract_location_keywords(raw_data)
    )
    countries.extend(keyword_countries)
    
    # Use spatial detection if geometry available
    if spatial_data and spatial_data.get('geometry'):
        spatial_countries = self.country_mapper.detect_countries_spatially(
            spatial_data['geometry']
        )
        
        # Merge results, preferring spatial detection for coverage percentages
        existing_codes = {c['alpha_3'] for c in countries}
        for spatial_country in spatial_countries:
            if spatial_country['alpha_3'] not in existing_codes:
                countries.append(spatial_country)
            else:
                # Update existing with spatial data
                for country in countries:
                    if country['alpha_3'] == spatial_country['alpha_3']:
                        country.update(spatial_country)
                        break
    
    return countries

def map_classifications(self, raw_data):
    """Map metadata to classifications"""
    keywords = self._extract_keywords(raw_data)
    themes = self._extract_themes(raw_data)
    
    return self.classification_mapper.map_keywords_to_classifications(
        keywords, themes
    )
```

## Data Mapping Utilities

### CountryMapper Enhancement
```python
class CountryMapper:
    """Enhanced country mapping with spatial detection"""
    
    def __init__(self):
        self.country_cache = self._load_country_cache()
        self.geocoder = GeocodingService()
    
    def _load_country_cache(self):
        """Load and cache country data for efficient lookups"""
        cache = {}
        
        for country in Country.objects.all():
            # Multiple lookup keys
            cache[country.alpha_3.upper()] = country
            if country.alpha_2:
                cache[country.alpha_2.upper()] = country
            cache[country.name.lower()] = country
            
            # Common name variations
            if country.name == "United Kingdom":
                cache["uk"] = country
                cache["great britain"] = country
            elif country.name == "United States":
                cache["usa"] = country
                cache["us"] = country
        
        return cache
    
    def map_country_codes(self, country_input):
        """Map various country representations to standardised format"""
        if not country_input:
            return []
        
        if isinstance(country_input, str):
            country_input = [country_input]
        
        mapped_countries = []
        
        for country_str in country_input:
            country_str = country_str.strip()
            country = self._resolve_country(country_str)
            
            if country:
                mapped_countries.append({
                    'alpha_3': country.alpha_3,
                    'coverage_percentage': 100.0,  # Default, refined by spatial analysis
                    'auto_detected': False,
                    'detection_confidence': 0.9,
                    'detection_method': 'keyword'
                })
            else:
                # Try geocoding for location names
                geocoded = self.geocoder.geocode(country_str)
                if geocoded and geocoded.get('country_code'):
                    resolved = self._resolve_country(geocoded['country_code'])
                    if resolved:
                        mapped_countries.append({
                            'alpha_3': resolved.alpha_3,
                            'coverage_percentage': 50.0,  # Lower default for geocoded
                            'auto_detected': True,
                            'detection_confidence': 0.7,
                            'detection_method': 'geocoding'
                        })
        
        return mapped_countries
    
    def detect_countries_spatially(self, geometry):
        """Detect countries using spatial intersection analysis"""
        if not geometry:
            return []
        
        # Query for intersecting countries with coverage calculation
        query = """
        WITH country_intersections AS (
            SELECT 
                c.alpha_3,
                c.name,
                ST_Area(ST_Intersection(%s, c.geometry)) as intersection_area,
                ST_Area(%s) as total_area,
                ST_Area(c.geometry) as country_area
            FROM datasets_country c
            WHERE ST_Intersects(%s, c.geometry)
              AND c.is_active = TRUE
        )
        SELECT 
            alpha_3,
            name,
            LEAST(100.0, (intersection_area / NULLIF(total_area, 0)) * 100) as coverage_percentage,
            (intersection_area / NULLIF(country_area, 0)) * 100 as dataset_coverage_of_country
        FROM country_intersections
        WHERE (intersection_area / NULLIF(total_area, 0)) > 0.001  -- Minimum 0.1% coverage
        ORDER BY coverage_percentage DESC;
        """
        
        with connection.cursor() as cursor:
            cursor.execute(query, [geometry, geometry, geometry])
            results = cursor.fetchall()
        
        countries = []
        for alpha_3, name, coverage_pct, dataset_coverage in results:
            # Calculate confidence based on coverage
            confidence = min(1.0, (coverage_pct / 100.0) + 0.5)
            
            countries.append({
                'alpha_3': alpha_3,
                'coverage_percentage': float(coverage_pct),
                'auto_detected': True,
                'detection_confidence': confidence,
                'detection_method': 'spatial',
                'metadata': {
                    'dataset_coverage_of_country': float(dataset_coverage),
                    'country_name': name
                }
            })
        
        return countries
    
    def _resolve_country(self, country_value):
        """Resolve country value to Country object"""
        # Direct lookup
        country_key = country_value.lower().strip()
        if country_key in self.country_cache:
            return self.country_cache[country_key]
        
        # Try uppercase for codes
        country_key_upper = country_value.upper().strip()
        if country_key_upper in self.country_cache:
            return self.country_cache[country_key_upper]
        
        # Fuzzy matching for names
        for key, country in self.country_cache.items():
            if country_key in key or key in country_key:
                if len(country_key) > 2:  # Avoid false positives with short strings
                    return country
        
        return None
```

### ClassificationMapper Enhancement  
```python
class ClassificationMapper:
    """Enhanced classification mapping with confidence scoring"""
    
    def __init__(self):
        self.classification_cache = self._build_classification_cache()
        self.keyword_patterns = self._load_keyword_patterns()
        self.theme_hierarchy = self._build_theme_hierarchy()
    
    def map_keywords_to_classifications(self, keywords, themes=None):
        """Map keywords and themes to classifications with confidence scores"""
        all_terms = []
        if keywords:
            all_terms.extend(keywords if isinstance(keywords, list) else [keywords])
        if themes:
            all_terms.extend(themes if isinstance(themes, list) else [themes])
        
        if not all_terms:
            return []
        
        classifications = []
        
        for term in all_terms:
            term_clean = self._clean_term(term)
            
            # Direct mapping to existing classifications
            mappings = self._find_classification_mappings(term_clean)
            classifications.extend(mappings)
            
            # Pattern-based mapping
            pattern_mappings = self._apply_pattern_mapping(term_clean)
            classifications.extend(pattern_mappings)
        
        # Remove duplicates and sort by confidence
        unique_classifications = self._deduplicate_classifications(classifications)
        
        # Limit to top classifications
        return sorted(unique_classifications, key=lambda x: x['confidence_score'], reverse=True)[:10]
    
    def _find_classification_mappings(self, term):
        """Find direct mappings in classification cache"""
        mappings = []
        term_lower = term.lower()
        
        for scheme, scheme_cache in self.classification_cache.items():
            # Direct match
            if term_lower in scheme_cache:
                classification = scheme_cache[term_lower]
                mappings.append({
                    'scheme': scheme,
                    'code': classification.code,
                    'label': classification.label,
                    'confidence_score': 0.95,  # High confidence for direct match
                    'auto_assigned': True,
                    'match_type': 'direct'
                })
                continue
            
            # Partial matches
            for key, classification in scheme_cache.items():
                similarity = self._calculate_similarity(term_lower, key)
                if similarity > 0.8:
                    mappings.append({
                        'scheme': scheme,
                        'code': classification.code,
                        'label': classification.label,
                        'confidence_score': similarity * 0.8,  # Adjusted for partial match
                        'auto_assigned': True,
                        'match_type': 'partial'
                    })
        
        return mappings
    
    def _apply_pattern_mapping(self, term):
        """Apply pattern-based mapping for complex terms"""
        mappings = []
        term_lower = term.lower()
        
        for pattern, pattern_config in self.keyword_patterns.items():
            if re.search(pattern, term_lower, re.IGNORECASE):
                for mapping in pattern_config['classifications']:
                    mappings.append({
                        'scheme': mapping['scheme'],
                        'code': mapping['code'],
                        'label': mapping.get('label', mapping['code']),
                        'confidence_score': pattern_config['base_confidence'] * mapping.get('weight', 1.0),
                        'auto_assigned': True,
                        'match_type': 'pattern',
                        'matched_pattern': pattern
                    })
        
        return mappings
    
    def _load_keyword_patterns(self):
        """Load keyword patterns for classification mapping"""
        return {
            r'\b(?:ocean|marine|sea|coastal|maritime)\b': {
                'base_confidence': 0.85,
                'classifications': [
                    {'scheme': 'ISO_19115', 'code': 'oceans', 'weight': 1.0},
                    {'scheme': 'INSPIRE', 'code': 'HY', 'weight': 0.8},
                ]
            },
            r'\b(?:forest|tree|woodland|timber|deforestation)\b': {
                'base_confidence': 0.8,
                'classifications': [
                    {'scheme': 'ISO_19115', 'code': 'environment', 'weight': 0.9},
                    {'scheme': 'INSPIRE', 'code': 'LC', 'weight': 1.0},
                ]
            },
            r'\b(?:transport|road|railway|airport|infrastructure)\b': {
                'base_confidence': 0.9,
                'classifications': [
                    {'scheme': 'ISO_19115', 'code': 'transportation', 'weight': 1.0},
                    {'scheme': 'INSPIRE', 'code': 'TN', 'weight': 1.0},
                ]
            },
            r'\b(?:population|demographic|census|social|society)\b': {
                'base_confidence': 0.75,
                'classifications': [
                    {'scheme': 'ISO_19115', 'code': 'society', 'weight': 1.0},
                    {'scheme': 'INSPIRE', 'code': 'PD', 'weight': 0.8},
                ]
            }
        }
    
    def _deduplicate_classifications(self, classifications):
        """Remove duplicate classifications, keeping highest confidence"""
        seen = {}
        
        for classification in classifications:
            key = (classification['scheme'], classification['code'])
            
            if key not in seen or seen[key]['confidence_score'] < classification['confidence_score']:
                seen[key] = classification
        
        return list(seen.values())
    
    def _calculate_similarity(self, term1, term2):
        """Calculate similarity between terms using various methods"""
        # Simple Levenshtein-like similarity
        if term1 == term2:
            return 1.0
        
        # Jaccard similarity for word sets
        words1 = set(term1.split())
        words2 = set(term2.split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = len(words1.intersection(words2))
        union = len(words1.union(words2))
        
        return intersection / union if union > 0 else 0.0
```

## Harvester-Specific Implementations

### CMR Harvester Updates
```python
class CMRHarvester(BaseHarvester):
    """NASA CMR harvester with enhanced data extraction"""
    
    def __init__(self):
        super().__init__('CMR')
        self.cmr_client = CMRClient()
    
    def extract_dataset_data(self, cmr_record):
        """Extract core dataset information from CMR record"""
        return {
            'title': cmr_record.get('title', '').strip(),
            'description': self._clean_description(cmr_record.get('summary', '')),
            'source_id': cmr_record['concept_id'],
            'is_active': True,
            'provider_metadata': {
                'cmr_concept_id': cmr_record['concept_id'],
                'revision_id': cmr_record.get('revision_id'),
                'collection_data_type': cmr_record.get('collection_data_type'),
                'processing_level': cmr_record.get('processing_level'),
                'version_id': cmr_record.get('version_id')
            }
        }
    
    def extract_spatial_data(self, cmr_record):
        """Extract spatial data with enhanced geometry processing"""
        spatial_data = {}
        
        # Extract bounding box
        bbox = cmr_record.get('boxes')
        if bbox and len(bbox) > 0:
            box = bbox[0]  # Use first bounding box
            try:
                # CMR format: [south, west, north, east]
                south, west, north, east = map(float, box.split())
                
                # Validate coordinates
                if self._validate_coordinates(west, south, east, north):
                    # Create geometry
                    geometry = Polygon.from_bbox([west, south, east, north])
                    
                    spatial_data.update({
                        'geometry': geometry,
                        'bbox': geometry,
                        'centroid': geometry.centroid,
                        'spatial_precision': 'approximate'
                    })
                    
                    # Calculate area using geodesic calculations
                    area_km2 = self._calculate_geodesic_area(geometry)
                    spatial_data['area_km2'] = area_km2
                    
            except (ValueError, GEOSException) as e:
                logger.warning(f"Invalid bounding box in CMR record {cmr_record['concept_id']}: {e}")
        
        # Extract polygon data if available
        polygons = cmr_record.get('polygons')
        if polygons and not spatial_data.get('geometry'):
            try:
                # Process first polygon
                polygon_coords = self._parse_cmr_polygon(polygons[0])
                if polygon_coords:
                    geometry = Polygon(polygon_coords)
                    if geometry.valid:
                        spatial_data.update({
                            'geometry': geometry,
                            'bbox': geometry.envelope,
                            'centroid': geometry.centroid,
                            'spatial_precision': 'precise'
                        })
                        spatial_data['area_km2'] = self._calculate_geodesic_area(geometry)
                        
            except (ValueError, GEOSException) as e:
                logger.warning(f"Invalid polygon in CMR record {cmr_record['concept_id']}: {e}")
        
        return spatial_data
    
    def extract_endpoints(self, cmr_record):
        """Extract access endpoints with enhanced metadata"""
        endpoints = []
        
        # OPeNDAP endpoints
        opendap_urls = cmr_record.get('opendap_urls', [])
        for i, url in enumerate(opendap_urls):
            endpoints.append({
                'endpoint_type': 'API',
                'url': url.strip(),
                'format_type': 'NetCDF',
                'access_method': 'OPeNDAP',
                'is_primary': i == 0,
                'metadata': {
                    'protocol': 'OPeNDAP',
                    'supports_subsetting': True
                }
            })
        
        # HTTP download URLs
        download_urls = cmr_record.get('download_urls', [])
        for i, url in enumerate(download_urls):
            format_type = self._detect_format_from_url(url)
            endpoints.append({
                'endpoint_type': 'DOWNLOAD',
                'url': url.strip(),
                'format_type': format_type,
                'access_method': 'HTTP',
                'is_primary': len(opendap_urls) == 0 and i == 0,
                'metadata': {
                    'direct_download': True,
                    'estimated_format': format_type
                }
            })
        
        # Service endpoints
        services = cmr_record.get('services', [])
        for service in services:
            service_type = service.get('type', '').upper()
            if service_type in ['WMS', 'WFS', 'WCS']:
                endpoints.append({
                    'endpoint_type': service_type,
                    'url': service.get('url', '').strip(),
                    'format_type': 'XML',
                    'access_method': f'OGC_{service_type}',
                    'metadata': {
                        'service_version': service.get('version'),
                        'service_title': service.get('title')
                    }
                })
        
        return endpoints
    
    def _extract_location_keywords(self, cmr_record):
        """Extract location keywords from CMR record"""
        locations = []
        
        # Location keywords
        location_keywords = cmr_record.get('location_keywords', [])
        if location_keywords:
            locations.extend(location_keywords)
        
        # Spatial keywords
        spatial_keywords = cmr_record.get('spatial_keywords', [])
        if spatial_keywords:
            locations.extend(spatial_keywords)
        
        return locations
    
    def _extract_keywords(self, cmr_record):
        """Extract science and general keywords"""
        keywords = []
        
        # Science keywords (hierarchical structure)
        science_keywords = cmr_record.get('science_keywords', [])
        for keyword_group in science_keywords:
            if isinstance(keyword_group, dict):
                # Extract from hierarchical structure
                category = keyword_group.get('category')
                topic = keyword_group.get('topic')
                term = keyword_group.get('term')
                
                for kw in [category, topic, term]:
                    if kw and kw not in keywords:
                        keywords.append(kw)
            else:
                keywords.append(str(keyword_group))
        
        # Platform keywords
        platforms = cmr_record.get('platforms', [])
        for platform in platforms:
            if isinstance(platform, dict):
                platform_name = platform.get('short_name') or platform.get('long_name')
                if platform_name:
                    keywords.append(platform_name)
        
        return keywords
    
    def _detect_format_from_url(self, url):
        """Detect file format from URL"""
        url_lower = url.lower()
        
        format_patterns = {
            'NetCDF': ['.nc', '.nc4', 'netcdf'],
            'GeoTIFF': ['.tif', '.tiff', 'geotiff'],
            'HDF': ['.hdf', '.hdf5', '.he5'],
            'CSV': ['.csv'],
            'JSON': ['.json', 'json'],
            'XML': ['.xml', 'xml'],
            'KML': ['.kml'],
            'SHP': ['.zip', 'shapefile']  # Often zipped shapefiles
        }
        
        for format_type, patterns in format_patterns.items():
            if any(pattern in url_lower for pattern in patterns):
                return format_type
        
        return 'Unknown'
    
    def _calculate_geodesic_area(self, geometry):
        """Calculate area using geodesic methods for accuracy"""
        try:
            # Transform to an appropriate equal-area projection for calculation
            # Using Mollweide as a reasonable global equal-area projection
            geometry_mollweide = geometry.transform(54009, clone=True)  # Mollweide
            area_m2 = geometry_mollweide.area
            return area_m2 / 1_000_000  # Convert to km²
        except Exception:
            # Fallback to simple area calculation
            return geometry.area * 111.32 ** 2  # Rough km² conversion
```

### OS Harvester Updates
```python
class OSHarvester(BaseHarvester):
    """Ordnance Survey harvester with API integration"""
    
    def __init__(self):
        super().__init__('OS')
        self.os_api_key = settings.OS_API_KEY
        self.base_urls = {
            'wms': 'https://osdatahubapi.os.uk/OSMapsAPI/wms/v1',
            'wfs': 'https://osdatahubapi.os.uk/OSFeaturesAPI/wfs/v1',
            'download': 'https://osdatahub.os.uk/downloads'
        }
    
    def extract_endpoints(self, os_record):
        """Generate OS-specific endpoints"""
        endpoints = []
        dataset_name = os_record.get('dataset_name', '')
        
        # WMS endpoint
        wms_url = f"{self.base_urls['wms']}?service=WMS&request=GetCapabilities&version=1.3.0&key={self.os_api_key}"
        endpoints.append({
            'endpoint_type': 'WMS',
            'url': wms_url,
            'format_type': 'XML',
            'access_method': 'OGC_WMS',
            'is_primary': True,
            'metadata': {
                'requires_api_key': True,
                'layer_name': dataset_name
            }
        })
        
        # WFS endpoint if vector data
        if os_record.get('data_type') == 'vector':
            wfs_url = f"{self.base_urls['wfs']}?service=WFS&request=GetCapabilities&version=2.0.0&key={self.os_api_key}"
            endpoints.append({
                'endpoint_type': 'WFS',
                'url': wfs_url,
                'format_type': 'GML',
                'access_method': 'OGC_WFS',
                'metadata': {
                    'requires_api_key': True,
                    'feature_type': dataset_name
                }
            })
        
        # Download portal link
        download_url = f"{self.base_urls['download']}/open/{dataset_name}"
        endpoints.append({
            'endpoint_type': 'PORTAL',
            'url': download_url,
            'format_type': 'Various',
            'access_method': 'HTTP',
            'metadata': {
                'download_page': True,
                'multiple_formats': True
            }
        })
        
        return endpoints
```

## Performance Optimisation and Monitoring

### Batch Processing Optimisation
```python
class HarvestPerformanceOptimiser:
    """Optimise harvester performance for large datasets"""
    
    def __init__(self, harvester):
        self.harvester = harvester
        self.batch_size = 100
        self.parallel_workers = 4
    
    def optimise_batch_processing(self, raw_datasets):
        """Optimise processing using parallel workers and batching"""
        
        # Split datasets into chunks for parallel processing
        chunks = self._chunk_datasets(raw_datasets, self.batch_size)
        
        with ThreadPoolExecutor(max_workers=self.parallel_workers) as executor:
            # Process chunks in parallel
            futures = []
            for chunk in chunks:
                future = executor.submit(self._process_chunk, chunk)
                futures.append(future)
            
            # Collect results
            for future in as_completed(futures):
                try:
                    chunk_stats = future.result()
                    self._merge_stats(chunk_stats)
                except Exception as e:
                    logger.error(f"Error processing chunk: {e}")
    
    def _process_chunk(self, chunk):
        """Process a chunk of datasets"""
        chunk_stats = {'processed': 0, 'errors': 0}
        
        successful_parts = []
        
        for raw_data in chunk:
            try:
                parts = self.harvester.process_dataset(raw_data)
                if parts.validate():
                    successful_parts.append(parts)
                    chunk_stats['processed'] += 1
                else:
                    chunk_stats['errors'] += 1
            except Exception:
                chunk_stats['errors'] += 1
        
        # Save successful parts in batch
        if successful_parts:
            self.harvester._save_batch(successful_parts)
        
        return chunk_stats


class HarvestMonitor:
    """Monitor harvester performance and health"""
    
    def __init__(self, harvester_name):
        self.harvester_name = harvester_name
        self.start_time = None
        self.metrics = {
            'records_processed': 0,
            'records_per_second': 0,
            'error_rate': 0,
            'memory_usage_mb': 0
        }
    
    def start_monitoring(self):
        """Start monitoring harvest operation"""
        self.start_time = time.time()
        logger.info(f"Started monitoring {self.harvester_name} harvest")
    
    def update_metrics(self, stats):
        """Update performance metrics"""
        if not self.start_time:
            return
        
        elapsed_time = time.time() - self.start_time
        total_processed = stats['processed'] + stats['errors']
        
        self.metrics.update({
            'records_processed': total_processed,
            'records_per_second': total_processed / elapsed_time if elapsed_time > 0 else 0,
            'error_rate': stats['errors'] / total_processed if total_processed > 0 else 0,
            'memory_usage_mb': psutil.Process().memory_info().rss / 1024 / 1024
        })
        
        # Log metrics periodically
        if total_processed % 100 == 0:
            logger.info(f"Harvest progress: {self.metrics}")
    
    def generate_report(self, final_stats):
        """Generate final harvest report"""
        total_time = time.time() - self.start_time if self.start_time else 0
        
        report = {
            'harvester': self.harvester_name,
            'duration_seconds': total_time,
            'final_stats': final_stats,
            'performance_metrics': self.metrics,
            'timestamp': datetime.now().isoformat()
        }
        
        logger.info(f"Harvest completed: {report}")
        return report
```

This comprehensive harvester documentation covers all aspects of updating the harvester system for the normalised database schema, including enhanced data mapping, relationship management, error handling, and performance optimisation.