"""
CSW Base Harvester - Abstract base class for Catalog Service for Web (CSW) harvesters

Provides common functionality for harvesting geospatial metadata from OGC CSW endpoints.
Handles CSW-specific operations like GetCapabilities, GetRecords, and metadata parsing.

This base class extends BaseHarvester with CSW-specific methods and standardises
the approach for harvesting from geoportals and metadata catalogues.
"""
import logging
import xml.etree.ElementTree as ET
from abc import abstractmethod
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse
import re

from .base_harvester import BaseHarvester
from .normalized_dataset_parts import DatasetEndpointData

logger = logging.getLogger(__name__)


class CSWBaseHarvester(BaseHarvester):
    """
    Abstract base class for CSW (Catalog Service for Web) harvesters

    Provides common CSW functionality:
    - GetCapabilities parsing
    - GetRecords requests with pagination
    - Metadata record parsing (ISO 19139, Dublin Core)
    - Geographic filtering for CSW responses
    - OGC service endpoint detection
    """

    # CSW XML namespaces - commonly used across CSW implementations
    CSW_NAMESPACES = {
        'csw': 'http://www.opengis.net/cat/csw/2.0.2',
        'gmd': 'http://www.isotc211.org/2005/gmd',
        'gco': 'http://www.isotc211.org/2005/gco',
        'gml': 'http://www.opengis.net/gml',
        'gml32': 'http://www.opengis.net/gml/3.2',
        'dc': 'http://purl.org/dc/elements/1.1/',
        'dct': 'http://purl.org/dc/terms/',
        'ows': 'http://www.opengis.net/ows',
        'xlink': 'http://www.w3.org/1999/xlink'
    }

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        runtime_config = config or {}

        # Call parent constructor first
        super().__init__(runtime_config)

        # CSW-specific configuration
        self.csw_endpoint = self.config.get('csw_endpoint', self.base_url)
        self.max_records_per_request = self.config.get('max_records_per_request', 20)
        self.output_schema = self.config.get('output_schema', 'http://www.isotc211.org/2005/gmd')
        self.result_type = self.config.get('result_type', 'results')

        # CSW capabilities - will be populated by _get_capabilities
        self.capabilities = None
        self.supported_output_schemas = []
        self.supported_operations = []

        # Update session headers for CSW requests
        self.session.headers.update({
            'Accept': 'application/xml, text/xml',
            'Content-Type': 'application/xml'
        })

    @property
    def source_type(self) -> str:
        """CSW harvesters are OGC service type"""
        return "CSW"

    @property
    @abstractmethod
    def csw_endpoint_url(self) -> str:
        """Return the CSW endpoint URL for GetRecords requests"""
        pass

    def discover_datasets(self) -> List[Dict[str, Any]]:
        """
        Discover datasets from CSW endpoint

        Returns:
            List of standardised dataset metadata
        """
        datasets = []

        # First, get CSW capabilities to understand the service
        if not self._get_capabilities():
            logger.error(f"Failed to get capabilities from CSW endpoint: {self.csw_endpoint_url}")
            return datasets

        # Perform GetRecords requests to harvest metadata
        datasets = self._harvest_all_records()

        # Apply geographic filtering
        filtered_datasets = []
        for dataset in datasets:
            if self.passes_geographic_filter(dataset):
                filtered_datasets.append(dataset)
            else:
                logger.debug(f"Filtered out dataset {dataset.get('external_id', 'Unknown')} - does not match geographic criteria")

        logger.info(f"Discovered {len(datasets)} total records, {len(filtered_datasets)} passed geographic filtering")
        return filtered_datasets

    def _get_capabilities(self) -> bool:
        """
        Perform GetCapabilities request to understand CSW service

        Returns:
            True if capabilities retrieved successfully, False otherwise
        """
        try:
            params = {
                'service': 'CSW',
                'version': '2.0.2',
                'request': 'GetCapabilities'
            }

            response = self.session.get(self.csw_endpoint_url, params=params)
            response.raise_for_status()

            # Parse capabilities XML
            root = ET.fromstring(response.content)

            # Extract supported operations
            self.supported_operations = self._extract_supported_operations(root)

            # Extract supported output schemas
            self.supported_output_schemas = self._extract_output_schemas(root)

            # Store capabilities for reference
            self.capabilities = root

            logger.info(f"Retrieved capabilities from {self.csw_endpoint_url}")
            logger.debug(f"Supported operations: {self.supported_operations}")
            logger.debug(f"Supported schemas: {self.supported_output_schemas}")

            return True

        except Exception as e:
            logger.error(f"Error getting capabilities from {self.csw_endpoint_url}: {e}")
            return False

    def _extract_supported_operations(self, capabilities_root: ET.Element) -> List[str]:
        """Extract supported operations from GetCapabilities response"""
        operations = []

        try:
            # Look for OperationsMetadata section
            for op in capabilities_root.findall('.//ows:Operation', self.CSW_NAMESPACES):
                name = op.get('name')
                if name:
                    operations.append(name)
        except Exception as e:
            logger.debug(f"Could not extract operations from capabilities: {e}")
            # Default operations for CSW
            operations = ['GetCapabilities', 'GetRecords', 'GetRecordById']

        return operations

    def _extract_output_schemas(self, capabilities_root: ET.Element) -> List[str]:
        """Extract supported output schemas from GetCapabilities response"""
        schemas = []

        try:
            # Look for supported output schemas in GetRecords operation
            for param in capabilities_root.findall('.//ows:Operation[@name="GetRecords"]//ows:Parameter[@name="outputSchema"]//ows:Value', self.CSW_NAMESPACES):
                schema = param.text
                if schema:
                    schemas.append(schema.strip())
        except Exception as e:
            logger.debug(f"Could not extract output schemas from capabilities: {e}")
            # Default schemas
            schemas = [
                'http://www.isotc211.org/2005/gmd',
                'http://www.opengis.net/cat/csw/2.0.2',
                'http://purl.org/dc/elements/1.1/'
            ]

        return schemas

    def _harvest_all_records(self) -> List[Dict[str, Any]]:
        """
        Harvest all records from CSW using paginated GetRecords requests

        Returns:
            List of parsed dataset metadata
        """
        datasets = []
        start_position = 1
        max_records = self.config.get('max_total_records', 1000)

        while len(datasets) < max_records:
            # Calculate how many records to request this time
            records_to_request = min(self.max_records_per_request, max_records - len(datasets))

            batch_datasets = self._get_records_batch(start_position, records_to_request)

            if not batch_datasets:
                # No more records available
                break

            datasets.extend(batch_datasets)

            # Move to next batch
            start_position += len(batch_datasets)

            # If we got fewer records than requested, we've reached the end
            if len(batch_datasets) < records_to_request:
                break

        return datasets[:max_records]  # Ensure we don't exceed max_records

    def _get_records_batch(self, start_position: int, max_records: int) -> List[Dict[str, Any]]:
        """
        Get a batch of records using GetRecords request

        Args:
            start_position: Starting record position (1-based)
            max_records: Maximum number of records to retrieve

        Returns:
            List of parsed dataset metadata for this batch
        """
        try:
            # Build GetRecords request
            get_records_xml = self._build_get_records_request(start_position, max_records)

            # Make POST request with XML body
            response = self.session.post(
                self.csw_endpoint_url,
                data=get_records_xml,
                headers={'Content-Type': 'application/xml'}
            )
            response.raise_for_status()

            # Parse response
            return self._parse_get_records_response(response.content)

        except Exception as e:
            logger.error(f"Error getting records batch from {self.csw_endpoint_url}: {e}")
            return []

    def _build_get_records_request(self, start_position: int, max_records: int) -> str:
        """
        Build GetRecords XML request

        Args:
            start_position: Starting position for records
            max_records: Maximum records to retrieve

        Returns:
            XML request string
        """
        # Choose output schema - prefer ISO 19139 if available
        preferred_schemas = [
            'http://www.isotc211.org/2005/gmd',  # ISO 19139
            'http://purl.org/dc/elements/1.1/',  # Dublin Core
            'http://www.opengis.net/cat/csw/2.0.2'  # CSW
        ]

        output_schema = self.output_schema
        for schema in preferred_schemas:
            if schema in self.supported_output_schemas:
                output_schema = schema
                break

        # Build basic GetRecords request
        xml_template = '''<?xml version="1.0" encoding="UTF-8"?>
<csw:GetRecords
    xmlns:csw="http://www.opengis.net/cat/csw/2.0.2"
    xmlns:ogc="http://www.opengis.net/ogc"
    xmlns:gml="http://www.opengis.net/gml"
    service="CSW"
    version="2.0.2"
    resultType="{result_type}"
    startPosition="{start_position}"
    maxRecords="{max_records}"
    outputSchema="{output_schema}">
    <csw:Query typeNames="gmd:MD_Metadata">
        <csw:ElementSetName>full</csw:ElementSetName>
        {constraint}
    </csw:Query>
</csw:GetRecords>'''

        # Add geographic constraint if configured
        constraint = self._build_geographic_constraint()

        return xml_template.format(
            result_type=self.result_type,
            start_position=start_position,
            max_records=max_records,
            output_schema=output_schema,
            constraint=constraint
        )

    def _build_geographic_constraint(self) -> str:
        """
        Build geographic constraint for GetRecords request

        Returns:
            XML constraint fragment or empty string
        """
        if self.geo_mode == 'global' or not self.allowed_bbox:
            return ""

        # Build bbox constraint
        west, south, east, north = self.allowed_bbox

        constraint_template = '''
        <csw:Constraint version="1.1.0">
            <ogc:Filter xmlns:ogc="http://www.opengis.net/ogc">
                <ogc:BBOX>
                    <ogc:PropertyName>ows:BoundingBox</ogc:PropertyName>
                    <gml:Envelope xmlns:gml="http://www.opengis.net/gml">
                        <gml:lowerCorner>{west} {south}</gml:lowerCorner>
                        <gml:upperCorner>{east} {north}</gml:upperCorner>
                    </gml:Envelope>
                </ogc:BBOX>
            </ogc:Filter>
        </csw:Constraint>'''

        return constraint_template.format(west=west, south=south, east=east, north=north)

    def _parse_get_records_response(self, response_content: bytes) -> List[Dict[str, Any]]:
        """
        Parse GetRecords response and extract dataset metadata

        Args:
            response_content: Raw XML response content

        Returns:
            List of parsed dataset metadata
        """
        try:
            root = ET.fromstring(response_content)
            datasets = []

            # Find all metadata records in the response
            # Handle both ISO 19139 and Dublin Core responses
            iso_records = root.findall('.//gmd:MD_Metadata', self.CSW_NAMESPACES)
            dc_records = root.findall('.//csw:Record', self.CSW_NAMESPACES)

            # Process ISO 19139 records
            for record in iso_records:
                dataset = self._parse_iso_metadata(record)
                if dataset:
                    datasets.append(dataset)

            # Process Dublin Core records
            for record in dc_records:
                dataset = self._parse_dublin_core_metadata(record)
                if dataset:
                    datasets.append(dataset)

            logger.debug(f"Parsed {len(datasets)} records from GetRecords response")
            return datasets

        except Exception as e:
            logger.error(f"Error parsing GetRecords response: {e}")
            return []

    def _parse_iso_metadata(self, record: ET.Element) -> Optional[Dict[str, Any]]:
        """
        Parse ISO 19139 metadata record

        Args:
            record: ISO metadata XML element

        Returns:
            Standardised dataset metadata or None if parsing fails
        """
        try:
            metadata = {}

            # Basic identification
            file_identifier = self._get_text_content(record, './/gmd:fileIdentifier/gco:CharacterString')
            metadata['external_id'] = file_identifier or f"iso_{hash(ET.tostring(record))}"

            # Title and description
            metadata['title'] = self._get_text_content(record, './/gmd:title/gco:CharacterString') or 'Unknown Dataset'
            metadata['description'] = self._get_text_content(record, './/gmd:abstract/gco:CharacterString') or ''

            # Keywords
            keywords = []
            for keyword in record.findall('.//gmd:keyword/gco:CharacterString', self.CSW_NAMESPACES):
                if keyword.text:
                    keywords.append(keyword.text.strip())
            metadata['keywords'] = keywords

            # Topic categories
            topic_categories = []
            for topic in record.findall('.//gmd:topicCategory/gmd:MD_TopicCategoryCode', self.CSW_NAMESPACES):
                if topic.text:
                    topic_categories.append(topic.text.strip())
            metadata['topic_categories'] = topic_categories

            # Geographic extent
            bbox = self._extract_iso_bbox(record)
            if bbox:
                metadata['bbox'] = bbox
                metadata['geometry'] = self._create_geometry_from_bbox(bbox)

            # Temporal extent
            temporal_start, temporal_end = self._extract_iso_temporal_extent(record)
            if temporal_start:
                metadata['temporal_start'] = temporal_start
            if temporal_end:
                metadata['temporal_end'] = temporal_end

            # Distribution/access information
            endpoints = self._extract_iso_endpoints(record)
            metadata['endpoints'] = endpoints

            # Contact information
            contact_org = self._get_text_content(record, './/gmd:organisationName/gco:CharacterString')
            contact_email = self._get_text_content(record, './/gmd:electronicMailAddress/gco:CharacterString')

            metadata.update({
                'contact_organization': contact_org or '',
                'contact_email': contact_email or '',
                'contact_role': 'distributor',
                'coordinate_system': 'EPSG:4326',  # Default assumption
                'data_type': self._infer_data_type_from_iso(record),
                'licensing': 'unknown',  # CSW often lacks detailed licensing info
                'themes': self._extract_iso_themes(record),
                'semantic_tags': keywords[:10] if keywords else [],  # Use keywords as tags
                'is_public': True,
                'is_available': True,
                'quality_score': 70.0  # Default for CSW metadata
            })

            return metadata

        except Exception as e:
            logger.warning(f"Error parsing ISO metadata record: {e}")
            return None

    def _parse_dublin_core_metadata(self, record: ET.Element) -> Optional[Dict[str, Any]]:
        """
        Parse Dublin Core metadata record

        Args:
            record: Dublin Core XML element

        Returns:
            Standardised dataset metadata or None if parsing fails
        """
        try:
            metadata = {}

            # Basic identification
            identifier = self._get_text_content(record, './/dc:identifier')
            metadata['external_id'] = identifier or f"dc_{hash(ET.tostring(record))}"

            # Title and description
            metadata['title'] = self._get_text_content(record, './/dc:title') or 'Unknown Dataset'
            metadata['description'] = self._get_text_content(record, './/dc:description') or ''

            # Keywords from subject
            subjects = []
            for subject in record.findall('.//dc:subject', self.CSW_NAMESPACES):
                if subject.text:
                    subjects.append(subject.text.strip())
            metadata['keywords'] = subjects

            # Try to extract bounding box from coverage or spatial elements
            bbox = self._extract_dc_bbox(record)
            if bbox:
                metadata['bbox'] = bbox
                metadata['geometry'] = self._create_geometry_from_bbox(bbox)

            # Basic metadata
            metadata.update({
                'contact_organization': self._get_text_content(record, './/dc:creator') or '',
                'contact_email': '',
                'contact_role': 'creator',
                'coordinate_system': 'EPSG:4326',
                'data_type': 'other',  # Dublin Core doesn't specify data types well
                'licensing': 'unknown',
                'themes': ['General'],
                'semantic_tags': subjects[:10] if subjects else [],
                'endpoints': [],  # Dublin Core rarely has detailed access info
                'topic_categories': [],
                'is_public': True,
                'is_available': True,
                'quality_score': 50.0  # Lower score for Dublin Core due to less detail
            })

            return metadata

        except Exception as e:
            logger.warning(f"Error parsing Dublin Core metadata record: {e}")
            return None

    def _get_text_content(self, parent: ET.Element, xpath: str) -> Optional[str]:
        """Helper method to safely extract text content from XML"""
        try:
            element = parent.find(xpath, self.CSW_NAMESPACES)
            return element.text.strip() if element is not None and element.text else None
        except Exception:
            return None

    def _extract_iso_bbox(self, record: ET.Element) -> Optional[List[float]]:
        """Extract bounding box from ISO 19139 metadata"""
        try:
            # Look for geographic bounding box
            west = self._get_text_content(record, './/gmd:westBoundLongitude/gco:Decimal')
            east = self._get_text_content(record, './/gmd:eastBoundLongitude/gco:Decimal')
            south = self._get_text_content(record, './/gmd:southBoundLatitude/gco:Decimal')
            north = self._get_text_content(record, './/gmd:northBoundLatitude/gco:Decimal')

            if all(coord is not None for coord in [west, east, south, north]):
                return [float(west), float(south), float(east), float(north)]

            return None
        except (ValueError, TypeError):
            return None

    def _extract_dc_bbox(self, record: ET.Element) -> Optional[List[float]]:
        """Extract bounding box from Dublin Core metadata"""
        try:
            # Dublin Core often has spatial coverage in various formats
            coverage = self._get_text_content(record, './/dc:coverage')
            if coverage:
                # Try to parse bbox from coverage text
                # Common formats: "west,south,east,north" or "ENVELOPE(west,east,north,south)"
                bbox_match = re.search(r'(-?\d+\.?\d*)[,\s]+(-?\d+\.?\d*)[,\s]+(-?\d+\.?\d*)[,\s]+(-?\d+\.?\d*)', coverage)
                if bbox_match:
                    coords = [float(x) for x in bbox_match.groups()]
                    # Assume west,south,east,north order
                    return coords

            return None
        except (ValueError, TypeError):
            return None

    def _extract_iso_temporal_extent(self, record: ET.Element) -> Tuple[Optional[str], Optional[str]]:
        """Extract temporal extent from ISO 19139 metadata"""
        try:
            # Look for temporal extent
            begin = self._get_text_content(record, './/gml:beginPosition') or \
                    self._get_text_content(record, './/gml32:beginPosition')
            end = self._get_text_content(record, './/gml:endPosition') or \
                  self._get_text_content(record, './/gml32:endPosition')

            return begin, end
        except Exception:
            return None, None

    def _extract_iso_endpoints(self, record: ET.Element) -> List[DatasetEndpointData]:
        """Extract service endpoints from ISO 19139 metadata"""
        endpoints = []

        try:
            # Look for online resources
            for resource in record.findall('.//gmd:onLine/gmd:CI_OnlineResource', self.CSW_NAMESPACES):
                url = self._get_text_content(resource, './/gmd:linkage/gmd:URL')
                protocol = self._get_text_content(resource, './/gmd:protocol/gco:CharacterString')
                description = self._get_text_content(resource, './/gmd:description/gco:CharacterString')

                if url:
                    # Determine method from protocol
                    method = self._map_protocol_to_method(protocol)
                    formats = self._infer_formats_from_protocol(protocol)

                    endpoints.append(DatasetEndpointData(
                        method=method,
                        url=url.strip(),
                        formats_available=formats,
                        is_primary=len(endpoints) == 0  # First endpoint is primary
                    ))
        except Exception as e:
            logger.debug(f"Error extracting endpoints from ISO metadata: {e}")

        return endpoints

    def _map_protocol_to_method(self, protocol: Optional[str]) -> str:
        """Map ISO protocol to our endpoint method"""
        if not protocol:
            return 'download'

        protocol_lower = protocol.lower()

        if 'wms' in protocol_lower:
            return 'wms'
        elif 'wfs' in protocol_lower:
            return 'wfs'
        elif 'wcs' in protocol_lower:
            return 'wcs'
        elif 'wmts' in protocol_lower:
            return 'wmts'
        elif 'ogc' in protocol_lower or 'ows' in protocol_lower:
            return 'api'
        else:
            return 'download'

    def _infer_formats_from_protocol(self, protocol: Optional[str]) -> List[str]:
        """Infer available formats from protocol"""
        if not protocol:
            return ['application/octet-stream']

        protocol_lower = protocol.lower()

        if 'wms' in protocol_lower:
            return ['image/png', 'image/jpeg']
        elif 'wfs' in protocol_lower:
            return ['application/gml+xml', 'application/json']
        elif 'wcs' in protocol_lower:
            return ['image/tiff', 'application/x-netcdf']
        else:
            return ['application/octet-stream']

    def _infer_data_type_from_iso(self, record: ET.Element) -> str:
        """Infer data type from ISO metadata"""
        # Look at keywords and description to infer data type
        keywords_text = ' '.join([
            kw.text.lower() for kw in record.findall('.//gmd:keyword/gco:CharacterString', self.CSW_NAMESPACES)
            if kw.text
        ])

        description_text = (self._get_text_content(record, './/gmd:abstract/gco:CharacterString') or '').lower()

        combined_text = keywords_text + ' ' + description_text

        if any(term in combined_text for term in ['vector', 'point', 'line', 'polygon', 'feature']):
            return 'vector'
        elif any(term in combined_text for term in ['raster', 'grid', 'image', 'dem', 'elevation']):
            return 'raster'
        elif any(term in combined_text for term in ['time series', 'temporal', 'timeseries']):
            return 'timeseries'
        else:
            return 'other'

    def _extract_iso_themes(self, record: ET.Element) -> List[str]:
        """Extract themes from ISO metadata"""
        themes = []

        # Add topic categories as themes
        for topic in record.findall('.//gmd:topicCategory/gmd:MD_TopicCategoryCode', self.CSW_NAMESPACES):
            if topic.text:
                themes.append(topic.text.strip())

        # Add some keywords as themes (first few)
        keywords = []
        for keyword in record.findall('.//gmd:keyword/gco:CharacterString', self.CSW_NAMESPACES):
            if keyword.text and len(keywords) < 3:
                keywords.append(keyword.text.strip())

        themes.extend(keywords)

        return themes if themes else ['Geospatial Data']

    def _create_geometry_from_bbox(self, bbox: List[float]) -> Optional[str]:
        """Create WKT geometry from bounding box - inherited from parent but may need CSW-specific handling"""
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