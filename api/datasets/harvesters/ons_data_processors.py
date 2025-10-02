#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ONS Data Processing Enhancement Functions

Implements enhanced data processing capabilities for ONS harvester:
- Geometry transformation from GeoJSON to PostGIS MultiPolygon
- Temporal coverage extraction from text descriptions and titles
- Enhanced distribution metadata processing
- Spatial coverage text generation
"""

import re
import json
import logging
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime, date
from shapely.geometry import shape, MultiPolygon, Polygon
from shapely import wkt

logger = logging.getLogger(__name__)


class ONSDataProcessor:
    """Enhanced data processing for ONS datasets"""

    def __init__(self):
        self.temporal_patterns = self._init_temporal_patterns()
        self.spatial_patterns = self._init_spatial_patterns()
        self.format_patterns = self._init_format_patterns()

    def _init_temporal_patterns(self) -> Dict[str, re.Pattern]:
        """Initialise temporal extraction patterns"""
        return {
            # Full date patterns
            'month_year': re.compile(r'\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(19|20)\d{2}\b', re.IGNORECASE),
            'month_year_abbrev': re.compile(r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[_\s-]+(19|20)\d{2}\b', re.IGNORECASE),

            # Year patterns
            'single_year': re.compile(r'\b(19|20)\d{2}\b'),
            'year_range': re.compile(r'\b(19|20)\d{2}[-–—]\s*((19|20)?\d{2})\b'),
            'multiple_years': re.compile(r'\b(19|20)\d{2}(?:\s*,\s*(19|20)\d{2})+\b'),

            # Census and survey years
            'census_year': re.compile(r'\b(19|20)\d{2}\s+Census\b', re.IGNORECASE),
            'census_reference': re.compile(r'\bCensus\s+(19|20)\d{2}\b', re.IGNORECASE),

            # Frequency indicators
            'quarterly': re.compile(r'\b(quarterly|quarter|Q[1-4])\b', re.IGNORECASE),
            'annual': re.compile(r'\b(annual|annually|yearly|year)\b', re.IGNORECASE),
            'monthly': re.compile(r'\b(monthly|month)\b', re.IGNORECASE),
            'weekly': re.compile(r'\b(weekly|week)\b', re.IGNORECASE),

            # Currency indicators
            'as_at': re.compile(r'\bas\s+at\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(19|20)\d{2}\b', re.IGNORECASE),
            'current_as_of': re.compile(r'\bcurrent\s+as\s+of\s+(19|20)\d{2}\b', re.IGNORECASE),
        }

    def _init_spatial_patterns(self) -> Dict[str, re.Pattern]:
        """Initialise spatial coverage patterns"""
        return {
            'countries': re.compile(r'\b(England|Wales|Scotland|Northern Ireland|United Kingdom|UK|GB|Great Britain)\b', re.IGNORECASE),
            'regions': re.compile(r'\b(North East|North West|Yorkshire|East Midlands|West Midlands|East of England|London|South East|South West)\b', re.IGNORECASE),
            'administrative': re.compile(r'\b(Local Authority|District|County|Ward|Parish|Borough|City|Council|Authority)\b', re.IGNORECASE),
            'postcodes': re.compile(r'\b(Postcode|Postal|Address|UPRN)\b', re.IGNORECASE),
            'boundaries': re.compile(r'\b(Boundary|Boundaries|Area|Areas|Geography|Geographical|Electoral)\b', re.IGNORECASE),
            'parliamentary': re.compile(r'\b(Parliamentary|Constituency|Constituencies|Westminster)\b', re.IGNORECASE),
        }

    def _init_format_patterns(self) -> Dict[str, re.Pattern]:
        """Initialise format detection patterns"""
        return {
            'file_formats': re.compile(r'\b(CSV|PDF|XLS|XLSX|SHP|GeoPackage|JSON|XML|ZIP|TXT)\b', re.IGNORECASE),
            'file_sizes': re.compile(r'\(File size[s]?\s*[-–—]?\s*(\d+(?:\.\d+)?)\s*(MB|GB|KB)\)', re.IGNORECASE),
            'service_types': re.compile(r'\b(WFS|WMS|Feature Service|Map Service|REST|API)\b', re.IGNORECASE),
            'data_types': re.compile(r'\b(Lookup|Directory|Index|Classification|Hierarchy|Statistics|Census|Survey)\b', re.IGNORECASE),
        }

    def process_ons_geometry(self, geojson_geom: Dict[str, Any]) -> Optional[str]:
        """
        Convert GeoJSON geometry to WKT format for Django PostGIS

        Args:
            geojson_geom: GeoJSON geometry object from ONS API

        Returns:
            WKT string representation of MultiPolygon or None if conversion fails
        """
        if not geojson_geom:
            return None

        try:
            # Create Shapely geometry from GeoJSON
            geom = shape(geojson_geom)

            # Ensure it's a valid geometry
            if not geom.is_valid:
                geom = geom.buffer(0)  # Fix invalid geometries
                logger.debug("Fixed invalid geometry using buffer(0)")

            # Convert to MultiPolygon if it's a single Polygon
            if geom.geom_type == 'Polygon':
                geom = MultiPolygon([geom])
            elif geom.geom_type not in ['Polygon', 'MultiPolygon']:
                logger.warning(f"Unexpected geometry type: {geom.geom_type}")
                return None

            # Return as WKT string for Django GIS compatibility
            wkt_string = geom.wkt

            # Validate WKT string
            if not wkt_string or not wkt_string.startswith(('POLYGON', 'MULTIPOLYGON')):
                logger.warning("Generated WKT string is invalid")
                return None

            return wkt_string

        except Exception as e:
            logger.error(f"Failed to process geometry with Shapely: {e}")
            return None

    def extract_temporal_coverage(self, title: str, description: str) -> Dict[str, Any]:
        """
        Extract temporal coverage information from title and description

        Args:
            title: Dataset title
            description: Dataset description

        Returns:
            Dictionary containing temporal coverage information
        """
        result = {
            'temporal_start': None,
            'temporal_end': None,
            'temporal_text': None,
            'update_frequency': None,
            'currency_date': None,
            'confidence': 'none',
            'extracted_from': []
        }

        # Combine title and description for analysis
        combined_text = f"{title or ''} {description or ''}"
        if not combined_text.strip():
            return result

        temporal_info = []

        # Extract month-year combinations (highest confidence)
        month_year_matches = self.temporal_patterns['month_year'].findall(combined_text)
        if month_year_matches:
            for month, year in month_year_matches:
                try:
                    # Convert month name to number
                    month_num = datetime.strptime(month, '%B').month
                    date_obj = datetime(int(year), month_num, 1).date()
                    temporal_info.append({
                        'date': date_obj,
                        'text': f"{month} {year}",
                        'confidence': 'high'
                    })
                except (ValueError, TypeError):
                    pass

        # Extract abbreviated month-year
        month_abbrev_matches = self.temporal_patterns['month_year_abbrev'].findall(combined_text)
        if month_abbrev_matches:
            for month, year in month_abbrev_matches:
                try:
                    month_num = datetime.strptime(month, '%b').month
                    date_obj = datetime(int(year), month_num, 1).date()
                    temporal_info.append({
                        'date': date_obj,
                        'text': f"{month} {year}",
                        'confidence': 'high'
                    })
                except (ValueError, TypeError):
                    pass

        # Extract single years (medium confidence)
        year_matches = self.temporal_patterns['single_year'].findall(combined_text)
        if year_matches and not temporal_info:  # Only if no month-year found
            for year in set(year_matches):  # Remove duplicates
                try:
                    date_obj = datetime(int(year), 1, 1).date()
                    temporal_info.append({
                        'date': date_obj,
                        'text': year,
                        'confidence': 'medium'
                    })
                except (ValueError, TypeError):
                    pass

        # Extract year ranges
        range_matches = self.temporal_patterns['year_range'].findall(combined_text)
        if range_matches:
            for match in range_matches:
                start_year, end_year_full, end_century = match
                try:
                    start_date = datetime(int(start_year), 1, 1).date()

                    # Handle abbreviated end year (e.g., 2020-24)
                    if len(end_year_full) == 2 and end_century:
                        end_year = end_century + end_year_full
                    else:
                        end_year = end_year_full

                    end_date = datetime(int(end_year), 12, 31).date()

                    result['temporal_start'] = start_date
                    result['temporal_end'] = end_date
                    result['temporal_text'] = f"{start_year} to {end_year}"
                    result['confidence'] = 'high'
                    result['extracted_from'].append(f"year range: {start_year}-{end_year}")

                except (ValueError, TypeError):
                    pass

        # Process extracted temporal information
        if temporal_info:
            # Sort by date
            temporal_info.sort(key=lambda x: x['date'])

            # Use most recent high-confidence date
            high_conf_dates = [t for t in temporal_info if t['confidence'] == 'high']
            if high_conf_dates:
                latest = high_conf_dates[-1]
                result['currency_date'] = latest['date']
                result['temporal_text'] = latest['text']
                result['confidence'] = 'high'
                result['extracted_from'].append(f"month-year: {latest['text']}")
            elif temporal_info:
                latest = temporal_info[-1]
                result['currency_date'] = latest['date']
                result['temporal_text'] = latest['text']
                result['confidence'] = 'medium'
                result['extracted_from'].append(f"year: {latest['text']}")

        # Extract frequency information
        for freq_type, pattern in [
            ('quarterly', self.temporal_patterns['quarterly']),
            ('annual', self.temporal_patterns['annual']),
            ('monthly', self.temporal_patterns['monthly']),
            ('weekly', self.temporal_patterns['weekly'])
        ]:
            if pattern.search(combined_text):
                result['update_frequency'] = freq_type
                result['extracted_from'].append(f"frequency: {freq_type}")
                break

        # Extract "as at" dates
        as_at_matches = self.temporal_patterns['as_at'].findall(combined_text)
        if as_at_matches:
            month, year = as_at_matches[0]
            try:
                month_num = datetime.strptime(month, '%B').month
                as_at_date = datetime(int(year), month_num, 1).date()
                result['currency_date'] = as_at_date
                result['temporal_text'] = f"as at {month} {year}"
                result['confidence'] = 'high'
                result['extracted_from'].append(f"as at: {month} {year}")
            except (ValueError, TypeError):
                pass

        return result

    def extract_spatial_coverage_text(self, title: str, description: str,
                                      geometry: Optional[Dict] = None) -> str:
        """
        Extract spatial coverage description from text and geometry

        Args:
            title: Dataset title
            description: Dataset description
            geometry: GeoJSON geometry object

        Returns:
            Human-readable spatial coverage description
        """
        combined_text = f"{title or ''} {description or ''}"
        coverage_parts = []

        # Extract countries
        countries = set()
        for match in self.spatial_patterns['countries'].finditer(combined_text):
            countries.add(match.group().title())

        if countries:
            coverage_parts.append(', '.join(sorted(countries)))

        # Extract regions (if no countries found)
        if not countries:
            regions = set()
            for match in self.spatial_patterns['regions'].finditer(combined_text):
                regions.add(match.group())
            if regions:
                coverage_parts.append(', '.join(sorted(regions)))

        # Extract administrative levels
        admin_types = set()
        for match in self.spatial_patterns['administrative'].finditer(combined_text):
            admin_types.add(match.group().lower())

        # Extract boundary/geography types
        boundary_types = set()
        for match in self.spatial_patterns['boundaries'].finditer(combined_text):
            boundary_types.add(match.group().lower())

        # Extract parliamentary info
        parliamentary = bool(self.spatial_patterns['parliamentary'].search(combined_text))

        # Build descriptive text
        if admin_types:
            coverage_parts.append(f"Administrative: {', '.join(sorted(admin_types))}")

        if parliamentary:
            coverage_parts.append("Parliamentary constituencies")

        if boundary_types:
            coverage_parts.append(f"Boundaries: {', '.join(sorted(boundary_types))}")

        # Add geometry-based info if available
        if geometry and geometry.get('type') == 'Polygon':
            try:
                coords = geometry['coordinates'][0]  # Exterior ring
                if coords:
                    # Calculate rough bounds
                    lons = [coord[0] for coord in coords]
                    lats = [coord[1] for coord in coords]

                    min_lon, max_lon = min(lons), max(lons)
                    min_lat, max_lat = min(lats), max(lats)

                    coverage_parts.append(f"Bounds: {min_lat:.1f}°N-{max_lat:.1f}°N, {min_lon:.1f}°W-{max_lon:.1f}°W")
            except (KeyError, IndexError, TypeError):
                pass

        return ' | '.join(coverage_parts) if coverage_parts else 'Spatial coverage not specified'

    def process_distribution_metadata(self, links: List[Dict], properties: Dict) -> List[Dict]:
        """
        Extract enhanced endpoint metadata from links array and properties

        Args:
            links: Links array from ONS API response
            properties: Properties object from feature

        Returns:
            List of distribution/endpoint metadata dictionaries
        """
        distributions = []

        if not links:
            return distributions

        for link in links:
            if not isinstance(link, dict):
                continue

            # Basic link information
            dist_info = {
                'url': link.get('href', ''),
                'title': link.get('title', ''),
                'format': self._extract_format_from_link(link),
                'type': link.get('type', ''),
                'description': link.get('title', ''),
                'rel': link.get('rel', ''),
            }

            # Enhance with additional metadata
            if dist_info['url']:
                # Detect service type from URL
                url = dist_info['url']
                if 'FeatureServer' in url:
                    dist_info['service_type'] = 'Feature Service'
                elif 'MapServer' in url:
                    dist_info['service_type'] = 'Map Service'
                elif 'WFSServer' in url:
                    dist_info['service_type'] = 'WFS'
                elif url.endswith('.zip'):
                    dist_info['service_type'] = 'Download'
                elif '/items/' in url:
                    dist_info['service_type'] = 'API Item'
                else:
                    dist_info['service_type'] = 'Web Resource'

                # Extract format from URL if not already set
                if not dist_info['format']:
                    if url.endswith('.pdf'):
                        dist_info['format'] = 'PDF'
                    elif url.endswith('.zip'):
                        dist_info['format'] = 'ZIP'
                    elif url.endswith('.csv'):
                        dist_info['format'] = 'CSV'
                    elif 'FeatureServer' in url:
                        dist_info['format'] = 'Feature Service'
                    elif 'WFSServer' in url:
                        dist_info['format'] = 'WFS'

            distributions.append(dist_info)

        # Add main dataset information as a distribution if appropriate
        if properties:
            main_dist = self._create_main_distribution(properties)
            if main_dist:
                distributions.insert(0, main_dist)  # Primary distribution first

        return distributions

    def _extract_format_from_link(self, link: Dict) -> str:
        """Extract format information from link object"""
        # Check type field
        content_type = link.get('type', '')

        format_mapping = {
            'application/geo+json': 'GeoJSON',
            'application/json': 'JSON',
            'application/pdf': 'PDF',
            'text/csv': 'CSV',
            'application/zip': 'ZIP',
            'text/xml': 'XML',
        }

        return format_mapping.get(content_type, '')

    def _create_main_distribution(self, properties: Dict) -> Optional[Dict]:
        """Create distribution info for main dataset from properties"""
        dataset_type = properties.get('type', '')

        if not dataset_type:
            return None

        return {
            'url': properties.get('url', ''),  # FIXED: Map actual service URL from properties
            'title': properties.get('title', ''),
            'format': dataset_type,
            'type': dataset_type,
            'description': self._generate_accurate_description(properties, dataset_type),  # ENHANCED: Generate rich description
            'service_type': dataset_type,
            'rel': 'main',
            'size': properties.get('size'),
            'access': properties.get('access', ''),
        }

    def extract_enhanced_metadata(self, feature: Dict) -> Dict[str, Any]:
        """
        Extract all enhanced metadata from an ONS API feature

        Args:
            feature: GeoJSON feature from ONS API

        Returns:
            Dictionary with enhanced metadata
        """
        properties = feature.get('properties', {})
        geometry = feature.get('geometry')
        links = feature.get('links', [])

        title = properties.get('title', '')
        description = properties.get('description', '')

        result = {
            # Original fields
            'title': title,
            'description': description,
            'id': feature.get('id'),

            # Enhanced temporal information
            'temporal_coverage': self.extract_temporal_coverage(title, description),

            # Enhanced spatial information
            'spatial_text': self.extract_spatial_coverage_text(title, description, geometry),
            'geometry': self.process_ons_geometry(geometry) if geometry else None,

            # Enhanced distribution information
            'distributions': self.process_distribution_metadata(links, properties),

            # Enhanced contact/attribution
            'contact_organization': properties.get('source', properties.get('accessInformation', '')),
            'owner': properties.get('owner', ''),

            # Enhanced quality indicators
            'file_size': properties.get('size'),
            'last_modified': self._parse_timestamp(properties.get('modified')),
            'created': self._parse_timestamp(properties.get('created')),

            # Categories and keywords
            'categories': properties.get('categories', []),
            'keywords': properties.get('tags', []),

            # License information
            'license': properties.get('license', ''),
            'license_url': self._derive_license_url(properties.get('license')),
        }

        return result

    def _parse_timestamp(self, timestamp: Any) -> Optional[datetime]:
        """Parse timestamp from various formats"""
        if not timestamp:
            return None

        try:
            if isinstance(timestamp, (int, float)):
                # Unix timestamp in milliseconds
                return datetime.fromtimestamp(timestamp / 1000)
            elif isinstance(timestamp, str):
                # Try various string formats
                for fmt in ['%Y-%m-%dT%H:%M:%S', '%Y-%m-%d', '%d/%m/%Y']:
                    try:
                        return datetime.strptime(timestamp, fmt)
                    except ValueError:
                        continue
        except (ValueError, TypeError, OSError):
            pass

        return None

    def _derive_license_url(self, license_text: str) -> Optional[str]:
        """Derive license URL from license text"""
        if not license_text:
            return None

        # Common ONS license patterns
        if license_text.lower() in ['custom', 'ons']:
            return 'https://www.ons.gov.uk/methodology/geography/licences'
        elif 'crown copyright' in license_text.lower():
            return 'https://www.nationalarchives.gov.uk/information-management/re-using-public-sector-information/uk-government-licensing-framework/'
        elif 'open government' in license_text.lower():
            return 'https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/'

        return None

    def _generate_accurate_description(self, properties: Dict, dataset_type: str) -> str:
        """
        Generate accurate, context-rich endpoint descriptions

        Args:
            properties: Feature properties from ONS API
            dataset_type: Type of dataset/service

        Returns:
            Human-readable, informative description
        """
        # Extract key information
        title = properties.get('title', '')
        categories = properties.get('categories', [])
        keywords = properties.get('tags', [])
        size = properties.get('size', 0)
        description = properties.get('description', '')

        # Parse description for key facts (remove HTML)
        clean_desc = re.sub(r'<[^>]+>', '', description or '').strip()

        # Extract purpose from categories
        purpose_info = self._extract_purpose_from_categories(categories)

        # Extract data type from keywords
        data_type_info = self._extract_data_type_from_keywords(keywords)

        # Extract coverage from keywords and title
        coverage_info = self._extract_coverage_info(title, keywords)

        # Extract temporal info from title
        temporal_info = self._extract_simple_temporal_info(title)

        # Generate service-specific descriptions
        if dataset_type == 'Feature Service':
            return self._generate_feature_service_description(
                purpose_info, data_type_info, coverage_info, temporal_info
            )
        elif dataset_type == 'WFS':
            return self._generate_wfs_description(
                purpose_info, data_type_info, coverage_info, temporal_info
            )
        elif dataset_type == 'CSV Collection':
            return self._generate_csv_description(
                purpose_info, data_type_info, coverage_info, temporal_info, size
            )
        elif dataset_type in ['Microsoft Word', 'PDF']:
            return self._generate_document_description(
                purpose_info, data_type_info, size
            )
        else:
            return self._generate_generic_description(
                dataset_type, purpose_info, data_type_info, coverage_info
            )

    def _extract_purpose_from_categories(self, categories: List[str]) -> str:
        """Extract dataset purpose from category paths"""
        purpose_mapping = {
            'postcode': 'postcode and address data services',
            'uprn': 'unique property reference number lookups',
            'boundary': 'administrative boundary data',
            'census': 'census data and statistics',
            'rural': 'rural-urban classification data',
            'constituency': 'parliamentary constituency information',
            'classification': 'statistical classification data',
            'area measurement': 'standard area measurement data',
            'user guide': 'documentation and guidance',
            'latest': 'current reference data'
        }

        for category in categories:
            category_lower = category.lower()
            for key, purpose in purpose_mapping.items():
                if key in category_lower:
                    return purpose

        return 'statistical and geographic data'

    def _extract_data_type_from_keywords(self, keywords: List[str]) -> str:
        """Extract specific data type from keywords"""
        type_mapping = {
            'onspd': 'ONS Postcode Directory',
            'onsud': 'ONS UPRN Directory',
            'postcode': 'postcode data',
            'uprn': 'property reference data',
            'boundary': 'boundary data',
            'census': 'census statistics',
            'ruc': 'rural-urban classification',
            'constituency': 'constituency boundaries',
            'lad': 'local authority districts',
            'msoa': 'middle layer super output areas',
            'user guide': 'user documentation'
        }

        for keyword in keywords:
            keyword_lower = keyword.lower()
            for key, data_type in type_mapping.items():
                if key in keyword_lower:
                    return data_type

        return 'geographic data'

    def _extract_coverage_info(self, title: str, keywords: List[str]) -> str:
        """Extract geographic coverage information"""
        coverage_terms = []

        combined_text = f"{title} {' '.join(keywords)}".lower()

        if 'united kingdom' in combined_text or 'uk' in keywords:
            coverage_terms.append('United Kingdom')
        elif 'great britain' in combined_text or 'gb' in keywords:
            coverage_terms.append('Great Britain')
        else:
            if 'england' in combined_text:
                coverage_terms.append('England')
            if 'wales' in combined_text:
                coverage_terms.append('Wales')
            if 'scotland' in combined_text:
                coverage_terms.append('Scotland')
            if 'northern ireland' in combined_text:
                coverage_terms.append('Northern Ireland')

        return ', '.join(coverage_terms) if coverage_terms else 'specified geographic areas'

    def _extract_simple_temporal_info(self, title: str) -> str:
        """Extract simple temporal reference from title"""
        # Look for year patterns
        year_match = re.search(r'\b(20\d{2})\b', title)
        if year_match:
            return f"({year_match.group(1)})"

        # Look for month-year patterns
        month_year_match = re.search(r'\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(20\d{2})\b', title, re.IGNORECASE)
        if month_year_match:
            return f"({month_year_match.group(1)} {month_year_match.group(2)})"

        return ""

    def _generate_feature_service_description(self, purpose: str, data_type: str, coverage: str, temporal: str) -> str:
        """Generate description for Feature Service endpoints"""
        return f"Interactive geospatial service providing {data_type} for {coverage} {temporal}. Supports spatial queries and data visualization with programmatic access."

    def _generate_wfs_description(self, purpose: str, data_type: str, coverage: str, temporal: str) -> str:
        """Generate description for WFS endpoints"""
        return f"Web Feature Service delivering {data_type} for {coverage} {temporal}. Provides standards-based access to geographic features and attributes."

    def _generate_csv_description(self, purpose: str, data_type: str, coverage: str, temporal: str, size: int) -> str:
        """Generate description for CSV datasets"""
        size_text = ""
        if size and size > 1024 * 1024:  # > 1MB
            size_mb = size / (1024 * 1024)
            size_text = f" ({size_mb:.0f}MB download)"

        return f"Downloadable {data_type} dataset covering {coverage} {temporal}{size_text}. Provides comprehensive tabular data in CSV format."

    def _generate_document_description(self, purpose: str, data_type: str, size: int) -> str:
        """Generate description for document endpoints"""
        size_text = ""
        if size and size > 1024:  # > 1KB
            if size > 1024 * 1024:
                size_mb = size / (1024 * 1024)
                size_text = f" ({size_mb:.1f}MB)"
            else:
                size_kb = size / 1024
                size_text = f" ({size_kb:.0f}KB)"

        return f"Documentation and guidance for {data_type}{size_text}. Contains technical information, methodology, and usage instructions."

    def _generate_generic_description(self, dataset_type: str, purpose: str, data_type: str, coverage: str) -> str:
        """Generate generic description for other service types"""
        return f"{dataset_type} providing {data_type} for {coverage}. Official ONS data service with standardised access."


# Convenience function for standalone usage
def create_ons_processor() -> ONSDataProcessor:
    """Create a new ONS data processor instance"""
    return ONSDataProcessor()