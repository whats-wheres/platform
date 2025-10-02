"""
INSPIRE CSW Harvester

Harvests metadata from INSPIRE-compliant CSW endpoints.
INSPIRE (Infrastructure for Spatial Information in the European Community)
provides standardised access to European geospatial data.

This harvester specifically targets INSPIRE metadata profiles and themes,
optimising for the rich metadata available through INSPIRE catalogues.
"""
import logging
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

from .csw_base_harvester import CSWBaseHarvester
from .normalized_dataset_parts import DatasetEndpointData

logger = logging.getLogger(__name__)


class INSPIRECSWHarvester(CSWBaseHarvester):
    """
    Harvester for INSPIRE-compliant CSW endpoints

    INSPIRE provides high-quality, standardised metadata for European
    geospatial data with specific themes, data quality indicators,
    and comprehensive geographic coverage information.
    """

    # INSPIRE data themes for classification
    INSPIRE_THEMES = [
        'Addresses',
        'Administrative units',
        'Agricultural and aquaculture facilities',
        'Area management/restriction/regulation zones and reporting units',
        'Atmospheric conditions',
        'Bio-geographical regions',
        'Buildings',
        'Cadastral parcels',
        'Coordinate reference systems',
        'Elevation',
        'Energy resources',
        'Environmental monitoring facilities',
        'Geographical grid systems',
        'Geographical names',
        'Geology',
        'Habitats and biotopes',
        'Human health and safety',
        'Hydrography',
        'Land cover',
        'Land use',
        'Meteorological geographical features',
        'Mineral resources',
        'Natural risk zones',
        'Oceanographic geographical features',
        'Orthoimagery',
        'Population distribution and demography',
        'Production and industrial facilities',
        'Protected sites',
        'Sea regions',
        'Soil',
        'Species distribution',
        'Statistical units',
        'Transport networks',
        'Utility and governmental services'
    ]

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        runtime_config = config or {}

        # Set INSPIRE-specific defaults
        inspire_defaults = {
            'output_schema': 'http://www.isotc211.org/2005/gmd',  # Prefer ISO 19139
            'max_records_per_request': 50,  # INSPIRE endpoints often handle larger batches
            'max_total_records': 2000,  # INSPIRE catalogues can be quite large
            'csw_endpoint': runtime_config.get('csw_endpoint', self._get_default_inspire_endpoint())
        }

        # Merge with runtime config
        merged_config = {**inspire_defaults, **runtime_config}

        # Call parent constructor
        super().__init__(merged_config)

        # INSPIRE-specific settings
        self.inspire_endpoint = self.config.get('csw_endpoint')
        self.language_preference = self.config.get('language', 'eng')  # English by default
        self.spatial_scope = self.config.get('spatial_scope', 'europe')

        # Update session headers for INSPIRE compliance
        self.session.headers.update({
            'Accept-Language': f'{self.language_preference},en;q=0.8',
            'User-Agent': 'GISDataPlatform-INSPIREHarvester/1.0 (INSPIRE-compliant)'
        })

    def _get_default_inspire_endpoint(self) -> str:
        """Get default INSPIRE CSW endpoint"""
        # Default to European INSPIRE geoportal
        return "https://inspire-geoportal.ec.europa.eu/GeoportalProxyWebServices/resources/CSW"

    @property
    def source_name(self) -> str:
        return "INSPIRE Geoportal"

    @property
    def source_description(self) -> str:
        return "Infrastructure for Spatial Information in the European Community - standardised European geospatial metadata"

    @property
    def csw_endpoint_url(self) -> str:
        return self.inspire_endpoint

    @property
    def base_url(self) -> str:
        return "https://inspire.ec.europa.eu"

    # Extensibility metadata properties
    @property
    def supported_regions(self) -> List[str]:
        return ['EU', 'EUROPE']  # INSPIRE covers European Union

    @property
    def data_categories(self) -> List[str]:
        return [
            'administrative', 'environmental', 'infrastructure', 'natural_resources',
            'population', 'transport', 'utilities', 'reference_data', 'elevation',
            'land_cover', 'hydrography', 'protected_areas'
        ]

    @property
    def requires_auth(self) -> bool:
        return False  # INSPIRE data is open access

    @property
    def rate_limits(self) -> Dict[str, Any]:
        return {
            'requests_per_minute': 30,  # Conservative for public INSPIRE services
            'concurrent_requests': 2,
            'timeout_seconds': 45  # INSPIRE requests can be slower
        }

    @property
    def update_frequency(self) -> str:
        return 'continuous'  # INSPIRE metadata is continuously updated

    def _build_get_records_request(self, start_position: int, max_records: int) -> str:
        """
        Build INSPIRE-optimised GetRecords XML request

        Adds INSPIRE-specific constraints and filters for better targeting
        of European geospatial data.
        """
        # Choose output schema - prefer ISO 19139 for INSPIRE
        output_schema = 'http://www.isotc211.org/2005/gmd'

        # Build INSPIRE-specific request with theme filtering
        xml_template = '''<?xml version="1.0" encoding="UTF-8"?>
<csw:GetRecords
    xmlns:csw="http://www.opengis.net/cat/csw/2.0.2"
    xmlns:ogc="http://www.opengis.net/ogc"
    xmlns:gmd="http://www.isotc211.org/2005/gmd"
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

        # Build INSPIRE-specific constraints
        constraint = self._build_inspire_constraint()

        return xml_template.format(
            result_type=self.result_type,
            start_position=start_position,
            max_records=max_records,
            output_schema=output_schema,
            constraint=constraint
        )

    def _build_inspire_constraint(self) -> str:
        """
        Build INSPIRE-specific constraint for GetRecords request

        Combines geographic filtering with INSPIRE theme filtering
        """
        constraints = []

        # Geographic constraint if configured
        if self.geo_mode != 'global' and self.allowed_bbox:
            west, south, east, north = self.allowed_bbox
            geographic_constraint = f'''
            <ogc:BBOX>
                <ogc:PropertyName>ows:BoundingBox</ogc:PropertyName>
                <gml:Envelope xmlns:gml="http://www.opengis.net/gml">
                    <gml:lowerCorner>{west} {south}</gml:lowerCorner>
                    <gml:upperCorner>{east} {north}</gml:upperCorner>
                </gml:Envelope>
            </ogc:BBOX>'''
            constraints.append(geographic_constraint)

        # INSPIRE theme constraint (if specific themes requested)
        inspire_themes = self.config.get('inspire_themes', [])
        if inspire_themes:
            theme_constraints = []
            for theme in inspire_themes:
                if theme in self.INSPIRE_THEMES:
                    theme_constraint = f'''
                    <ogc:PropertyIsLike wildCard="%" singleChar="_" escapeChar="\\">
                        <ogc:PropertyName>apiso:Subject</ogc:PropertyName>
                        <ogc:Literal>%{theme}%</ogc:Literal>
                    </ogc:PropertyIsLike>'''
                    theme_constraints.append(theme_constraint)

            if theme_constraints:
                if len(theme_constraints) == 1:
                    constraints.extend(theme_constraints)
                else:
                    # Multiple themes - use OR
                    or_constraint = f'''
                    <ogc:Or>
                        {''.join(theme_constraints)}
                    </ogc:Or>'''
                    constraints.append(or_constraint)

        # Language constraint for metadata language
        if self.language_preference and self.language_preference != 'eng':
            language_constraint = f'''
            <ogc:PropertyIsEqualTo>
                <ogc:PropertyName>apiso:Language</ogc:PropertyName>
                <ogc:Literal>{self.language_preference}</ogc:Literal>
            </ogc:PropertyIsEqualTo>'''
            constraints.append(language_constraint)

        # Combine constraints
        if not constraints:
            return ""

        if len(constraints) == 1:
            constraint_content = constraints[0]
        else:
            # Multiple constraints - use AND
            constraint_content = f'''
            <ogc:And>
                {''.join(constraints)}
            </ogc:And>'''

        return f'''
        <csw:Constraint version="1.1.0">
            <ogc:Filter xmlns:ogc="http://www.opengis.net/ogc">
                {constraint_content}
            </ogc:Filter>
        </csw:Constraint>'''

    def _parse_iso_metadata(self, record) -> Optional[Dict[str, Any]]:
        """
        Enhanced ISO metadata parsing for INSPIRE records

        INSPIRE metadata includes additional elements like data quality,
        conformity information, and specific INSPIRE themes.
        """
        # Get base metadata from parent class
        metadata = super()._parse_iso_metadata(record)
        if not metadata:
            return None

        try:
            # INSPIRE-specific enhancements
            self._enhance_with_inspire_metadata(record, metadata)

            # Enhanced quality assessment for INSPIRE
            self._assess_inspire_quality(record, metadata)

            # INSPIRE service endpoint extraction
            inspire_endpoints = self._extract_inspire_endpoints(record)
            if inspire_endpoints:
                metadata['endpoints'].extend(inspire_endpoints)

            # Set INSPIRE-specific defaults
            metadata['themes'] = metadata.get('themes', []) + ['INSPIRE', 'European Geospatial Data']
            metadata['coordinate_system'] = metadata.get('coordinate_system') or 'EPSG:4258'  # ETRS89

            return metadata

        except Exception as e:
            logger.warning(f"Error enhancing INSPIRE metadata: {e}")
            return metadata  # Return basic metadata if enhancement fails

    def _enhance_with_inspire_metadata(self, record, metadata: Dict[str, Any]):
        """Extract INSPIRE-specific metadata elements"""
        try:
            # Extract INSPIRE themes from keywords
            inspire_themes = []
            for keyword in metadata.get('keywords', []):
                for theme in self.INSPIRE_THEMES:
                    if theme.lower() in keyword.lower():
                        inspire_themes.append(theme)

            if inspire_themes:
                metadata['inspire_themes'] = inspire_themes
                metadata['themes'] = list(set(metadata.get('themes', []) + inspire_themes))

            # Extract spatial resolution
            resolution_elem = record.find('.//gmd:equivalentScale/gmd:MD_RepresentativeFraction/gmd:denominator/gco:Integer',
                                        self.CSW_NAMESPACES)
            if resolution_elem is not None and resolution_elem.text:
                try:
                    scale_denominator = int(resolution_elem.text)
                    metadata['scale_denominator'] = scale_denominator
                    # Approximate resolution from scale (very rough estimate)
                    if scale_denominator:
                        approx_resolution = scale_denominator * 0.00028  # meters per scale unit
                        metadata['resolution_meters'] = approx_resolution
                except (ValueError, TypeError):
                    pass

            # Extract lineage information
            lineage_elem = record.find('.//gmd:lineage/gmd:LI_Lineage/gmd:statement/gco:CharacterString',
                                     self.CSW_NAMESPACES)
            if lineage_elem is not None and lineage_elem.text:
                metadata['lineage_statement'] = lineage_elem.text.strip()

            # Extract data quality information
            quality_elem = record.find('.//gmd:report/gmd:DQ_DomainConsistency/gmd:result/gmd:DQ_ConformanceResult/gmd:pass/gco:Boolean',
                                     self.CSW_NAMESPACES)
            if quality_elem is not None and quality_elem.text:
                conformance_pass = quality_elem.text.lower() == 'true'
                if conformance_pass:
                    metadata['quality_score'] = max(metadata.get('quality_score', 70.0), 85.0)

        except Exception as e:
            logger.debug(f"Error extracting INSPIRE-specific metadata: {e}")

    def _assess_inspire_quality(self, record, metadata: Dict[str, Any]):
        """
        Assess metadata quality specifically for INSPIRE compliance

        INSPIRE has higher quality standards, so we can be more demanding
        """
        base_score = metadata.get('quality_score', 70.0)
        inspire_bonus = 0

        # Bonus for INSPIRE theme classification
        if metadata.get('inspire_themes'):
            inspire_bonus += 10

        # Bonus for proper geographic reference system
        coord_sys = metadata.get('coordinate_system', '')
        if any(crs in coord_sys for crs in ['4258', '3035', '4326']):  # INSPIRE-preferred CRS
            inspire_bonus += 5

        # Bonus for scale/resolution information
        if metadata.get('scale_denominator') or metadata.get('resolution_meters'):
            inspire_bonus += 5

        # Bonus for lineage information
        if metadata.get('lineage_statement'):
            inspire_bonus += 5

        # Update quality score
        metadata['quality_score'] = min(100.0, base_score + inspire_bonus)

    def _extract_inspire_endpoints(self, record) -> List[DatasetEndpointData]:
        """
        Extract INSPIRE-specific service endpoints

        INSPIRE metadata often contains view and download service links
        """
        inspire_endpoints = []

        try:
            # Look for INSPIRE view services (WMS)
            view_services = record.findall('.//gmd:onLine/gmd:CI_OnlineResource[contains(gmd:protocol/gco:CharacterString, "OGC:WMS")]',
                                         self.CSW_NAMESPACES)

            for service in view_services:
                url = self._get_text_content(service, './/gmd:linkage/gmd:URL')
                if url:
                    inspire_endpoints.append(DatasetEndpointData(
                        method='wms',
                        url=url.strip(),
                        formats_available=['image/png', 'image/jpeg'],
                        layer_name=None,
                        is_primary=False
                    ))

            # Look for INSPIRE download services (WFS, Atom feeds)
            download_services = record.findall('.//gmd:onLine/gmd:CI_OnlineResource[contains(gmd:protocol/gco:CharacterString, "OGC:WFS") or contains(gmd:protocol/gco:CharacterString, "ATOM")]',
                                             self.CSW_NAMESPACES)

            for service in download_services:
                url = self._get_text_content(service, './/gmd:linkage/gmd:URL')
                protocol = self._get_text_content(service, './/gmd:protocol/gco:CharacterString')

                if url and protocol:
                    if 'WFS' in protocol.upper():
                        inspire_endpoints.append(DatasetEndpointData(
                            method='wfs',
                            url=url.strip(),
                            formats_available=['application/gml+xml', 'application/json'],
                            is_primary=False
                        ))
                    elif 'ATOM' in protocol.upper():
                        inspire_endpoints.append(DatasetEndpointData(
                            method='download',
                            url=url.strip(),
                            formats_available=['application/xml', 'application/atom+xml'],
                            is_primary=False
                        ))

        except Exception as e:
            logger.debug(f"Error extracting INSPIRE endpoints: {e}")

        return inspire_endpoints

    def _infer_data_type_from_iso(self, record) -> str:
        """
        Enhanced data type inference for INSPIRE metadata

        INSPIRE themes can help us better classify data types
        """
        # First try parent class inference
        base_type = super()._infer_data_type_from_iso(record)

        # Enhance with INSPIRE theme-based inference
        keywords_text = ' '.join([
            kw.text.lower() for kw in record.findall('.//gmd:keyword/gco:CharacterString', self.CSW_NAMESPACES)
            if kw.text
        ])

        # INSPIRE theme-based data type mapping
        if any(theme in keywords_text for theme in [
            'orthoimagery', 'elevation', 'land cover', 'geology'
        ]):
            return 'raster'
        elif any(theme in keywords_text for theme in [
            'addresses', 'administrative units', 'transport networks',
            'hydrography', 'protected sites', 'cadastral parcels'
        ]):
            return 'vector'
        elif any(theme in keywords_text for theme in [
            'atmospheric conditions', 'meteorological', 'monitoring'
        ]):
            return 'timeseries'

        return base_type

    def get_inspire_themes_filter(self, themes: List[str]) -> Dict[str, Any]:
        """
        Get configuration for filtering by INSPIRE themes

        Args:
            themes: List of INSPIRE themes to filter by

        Returns:
            Configuration dict for theme filtering
        """
        valid_themes = [theme for theme in themes if theme in self.INSPIRE_THEMES]

        return {
            'inspire_themes': valid_themes,
            'max_total_records': len(valid_themes) * 500  # More records per theme
        }

    def get_country_specific_config(self, country_code: str) -> Dict[str, Any]:
        """
        Get configuration optimised for a specific European country

        Args:
            country_code: ISO 3166-1 alpha-3 country code

        Returns:
            Country-specific configuration
        """
        # Country-specific INSPIRE endpoints (if known)
        country_endpoints = {
            'GBR': 'https://inspire.gov.uk/csw',
            'IRL': 'https://data.gov.ie/csw',
            'FRA': 'https://catalogue.geo-ide.developpement-durable.gouv.fr/catalogue/srv/fre/csw',
            'DEU': 'https://geonetwork.dcat-ap.de/geonetwork/srv/ger/csw-DCAT-AP.de',
            'NLD': 'https://www.nationaalgeoregister.nl/geonetwork/srv/dut/csw',
            'BEL': 'https://metadata.geo.be/geoportal/csw'
        }

        config = {}

        if country_code in country_endpoints:
            config['csw_endpoint'] = country_endpoints[country_code]

        # Country-specific language preferences
        language_mapping = {
            'GBR': 'eng',
            'IRL': 'eng',
            'FRA': 'fre',
            'DEU': 'ger',
            'NLD': 'dut',
            'BEL': 'fre'  # Belgium is complex, defaulting to French
        }

        if country_code in language_mapping:
            config['language'] = language_mapping[country_code]

        return config