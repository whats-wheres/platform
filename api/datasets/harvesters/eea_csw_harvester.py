"""
European Environment Agency (EEA) CSW Harvester

Harvests environmental and climate data from the European Environment Agency's
CSW catalogue. The EEA provides authoritative environmental data for Europe
with focus on environmental monitoring, climate change, and sustainability.

This harvester is optimised for EEA's data themes and metadata structure,
providing enhanced categorisation for environmental datasets.
"""
import logging
from typing import Any, Dict, List, Optional

from .csw_base_harvester import CSWBaseHarvester
from .normalized_dataset_parts import DatasetEndpointData

logger = logging.getLogger(__name__)


class EEACSWHarvester(CSWBaseHarvester):
    """
    Harvester for European Environment Agency CSW endpoint

    The EEA maintains comprehensive environmental data for Europe with
    standardised metadata following INSPIRE and environmental reporting
    requirements. This harvester provides specialised processing for EEA
    environmental themes and data quality indicators.
    """

    # EEA environmental themes for enhanced categorisation
    EEA_THEMES = {
        'air': ['Air quality', 'Air pollution', 'Atmospheric composition'],
        'climate': ['Climate change', 'Climate adaptation', 'Climate mitigation', 'Temperature', 'Precipitation'],
        'water': ['Water quality', 'Water resources', 'Marine environment', 'Rivers', 'Lakes'],
        'biodiversity': ['Biodiversity', 'Ecosystems', 'Species', 'Habitats', 'Nature protection'],
        'land': ['Land use', 'Land cover', 'Soil', 'Agriculture', 'Forestry'],
        'waste': ['Waste management', 'Circular economy', 'Resource efficiency'],
        'energy': ['Energy consumption', 'Renewable energy', 'Energy efficiency'],
        'transport': ['Transport emissions', 'Sustainable transport', 'Urban mobility'],
        'urban': ['Urban environment', 'Green infrastructure', 'Urban planning'],
        'health': ['Environmental health', 'Pollution effects', 'Environmental risks'],
        'economy': ['Green economy', 'Environmental economics', 'Sustainable development']
    }

    # EEA data quality indicators
    EEA_QUALITY_INDICATORS = [
        'official_statistics', 'peer_reviewed', 'quality_assured',
        'real_time_monitoring', 'validated_data', 'uncertainty_assessment'
    ]

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        runtime_config = config or {}

        # Set EEA-specific defaults
        eea_defaults = {
            'output_schema': 'http://www.isotc211.org/2005/gmd',  # EEA uses ISO 19139
            'max_records_per_request': 25,  # Conservative for EEA endpoint
            'max_total_records': 1500,  # EEA has comprehensive but manageable catalogue
            'csw_endpoint': 'https://sdi.eea.europa.eu/catalogue/srv/eng/csw'
        }

        # Merge with runtime config
        merged_config = {**eea_defaults, **runtime_config}

        # Call parent constructor
        super().__init__(merged_config)

        # EEA-specific settings
        self.eea_endpoint = self.config.get('csw_endpoint')
        self.include_draft_data = self.config.get('include_draft_data', False)
        self.focus_themes = self.config.get('eea_themes', [])  # Specific EEA themes to focus on

        # Update session headers for EEA compliance
        self.session.headers.update({
            'User-Agent': 'GISDataPlatform-EEAHarvester/1.0 (Environmental Data Access)',
            'Accept-Language': 'en-US,en;q=0.9'
        })

    @property
    def source_name(self) -> str:
        return "European Environment Agency"

    @property
    def source_description(self) -> str:
        return "European Environment Agency - authoritative environmental and climate data for Europe"

    @property
    def csw_endpoint_url(self) -> str:
        return self.eea_endpoint

    @property
    def base_url(self) -> str:
        return "https://www.eea.europa.eu"

    # Extensibility metadata properties
    @property
    def supported_regions(self) -> List[str]:
        return ['EU', 'EUROPE']  # EEA covers European Union and EEA member countries

    @property
    def data_categories(self) -> List[str]:
        return [
            'environmental', 'climate', 'air_quality', 'water_quality', 'biodiversity',
            'land_use', 'waste_management', 'energy', 'transport', 'urban_environment',
            'environmental_health', 'sustainability', 'monitoring', 'indicators'
        ]

    @property
    def requires_auth(self) -> bool:
        return False  # EEA data is publicly accessible

    @property
    def rate_limits(self) -> Dict[str, Any]:
        return {
            'requests_per_minute': 20,  # Conservative for public EEA service
            'concurrent_requests': 2,
            'timeout_seconds': 60  # EEA queries can be slow due to complex data processing
        }

    @property
    def update_frequency(self) -> str:
        return 'monthly'  # EEA updates data regularly but not daily

    def _build_get_records_request(self, start_position: int, max_records: int) -> str:
        """
        Build EEA-optimised GetRecords XML request

        Adds constraints for environmental data themes and EEA-specific
        metadata quality requirements.
        """
        output_schema = 'http://www.isotc211.org/2005/gmd'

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

        # Build EEA-specific constraints
        constraint = self._build_eea_constraint()

        return xml_template.format(
            result_type=self.result_type,
            start_position=start_position,
            max_records=max_records,
            output_schema=output_schema,
            constraint=constraint
        )

    def _build_eea_constraint(self) -> str:
        """
        Build EEA-specific constraints for GetRecords request

        Combines geographic filtering with environmental theme filtering
        and data quality constraints.
        """
        constraints = []

        # Geographic constraint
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

        # EEA theme constraints
        if self.focus_themes:
            theme_constraints = []
            for theme in self.focus_themes:
                if theme in self.EEA_THEMES:
                    for keyword in self.EEA_THEMES[theme]:
                        theme_constraint = f'''
                        <ogc:PropertyIsLike wildCard="%" singleChar="_" escapeChar="\\">
                            <ogc:PropertyName>apiso:Subject</ogc:PropertyName>
                            <ogc:Literal>%{keyword}%</ogc:Literal>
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

        # Exclude draft data unless specifically requested
        if not self.include_draft_data:
            quality_constraint = '''
            <ogc:Not>
                <ogc:PropertyIsLike wildCard="%" singleChar="_" escapeChar="\\">
                    <ogc:PropertyName>apiso:Subject</ogc:PropertyName>
                    <ogc:Literal>%draft%</ogc:Literal>
                </ogc:PropertyIsLike>
            </ogc:Not>'''
            constraints.append(quality_constraint)

        # Organisation constraint to focus on EEA data
        eea_org_constraint = '''
        <ogc:PropertyIsLike wildCard="%" singleChar="_" escapeChar="\\">
            <ogc:PropertyName>apiso:OrganisationName</ogc:PropertyName>
            <ogc:Literal>%European Environment Agency%</ogc:Literal>
        </ogc:PropertyIsLike>'''
        constraints.append(eea_org_constraint)

        # Combine constraints
        if not constraints:
            return ""

        if len(constraints) == 1:
            constraint_content = constraints[0]
        else:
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
        Enhanced ISO metadata parsing for EEA environmental data

        EEA metadata includes specific environmental indicators, data quality
        assessments, and environmental reporting requirements.
        """
        # Get base metadata from parent class
        metadata = super()._parse_iso_metadata(record)
        if not metadata:
            return None

        try:
            # EEA-specific enhancements
            self._enhance_with_eea_metadata(record, metadata)

            # Enhanced quality assessment for environmental data
            self._assess_environmental_quality(record, metadata)

            # EEA data service endpoint extraction
            eea_endpoints = self._extract_eea_endpoints(record)
            if eea_endpoints:
                metadata['endpoints'].extend(eea_endpoints)

            # Set EEA-specific defaults
            metadata['themes'] = metadata.get('themes', []) + ['Environmental Data', 'European Environment Agency']
            metadata['coordinate_system'] = metadata.get('coordinate_system') or 'EPSG:4326'

            # Enhanced licensing for EEA data
            if not metadata.get('licensing') or metadata['licensing'] == 'unknown':
                metadata['licensing'] = 'open'  # EEA data is typically open access
                metadata['license_url'] = 'https://www.eea.europa.eu/legal/copyright'

            return metadata

        except Exception as e:
            logger.warning(f"Error enhancing EEA metadata: {e}")
            return metadata  # Return basic metadata if enhancement fails

    def _enhance_with_eea_metadata(self, record, metadata: Dict[str, Any]):
        """Extract EEA-specific environmental metadata elements"""
        try:
            # Classify by EEA environmental themes
            eea_themes = self._classify_eea_themes(metadata.get('keywords', []))
            if eea_themes:
                metadata['eea_themes'] = eea_themes
                metadata['themes'] = list(set(metadata.get('themes', []) + eea_themes))

            # Extract environmental indicators
            indicators = self._extract_environmental_indicators(record, metadata)
            if indicators:
                metadata['environmental_indicators'] = indicators

            # Extract temporal coverage information (important for environmental monitoring)
            temporal_info = self._extract_enhanced_temporal_info(record)
            if temporal_info:
                metadata.update(temporal_info)

            # Extract data quality information specific to environmental monitoring
            quality_info = self._extract_environmental_quality_info(record)
            if quality_info:
                metadata.update(quality_info)

            # Extract monitoring frequency and update patterns
            monitoring_info = self._extract_monitoring_info(record)
            if monitoring_info:
                metadata.update(monitoring_info)

        except Exception as e:
            logger.debug(f"Error extracting EEA-specific metadata: {e}")

    def _classify_eea_themes(self, keywords: List[str]) -> List[str]:
        """Classify dataset into EEA environmental themes"""
        themes = set()
        keywords_text = ' '.join(keywords).lower()

        for theme, theme_keywords in self.EEA_THEMES.items():
            for theme_keyword in theme_keywords:
                if theme_keyword.lower() in keywords_text:
                    themes.add(theme)
                    break

        return list(themes)

    def _extract_environmental_indicators(self, record, metadata: Dict[str, Any]) -> List[str]:
        """Extract environmental indicators from metadata"""
        indicators = []

        # Look for EEA indicator codes in keywords
        keywords = metadata.get('keywords', [])
        for keyword in keywords:
            keyword_lower = keyword.lower()
            # EEA indicators often have specific patterns
            if any(pattern in keyword_lower for pattern in ['indicator', 'index', 'assessment', 'monitoring']):
                indicators.append(keyword)

        return indicators

    def _extract_enhanced_temporal_info(self, record) -> Dict[str, Any]:
        """Extract enhanced temporal information for environmental data"""
        temporal_info = {}

        try:
            # Look for monitoring frequency
            freq_elem = record.find('.//gmd:maintenanceAndUpdateFrequency/gmd:MD_MaintenanceFrequencyCode', self.CSW_NAMESPACES)
            if freq_elem is not None and hasattr(freq_elem, 'get'):
                frequency_code = freq_elem.get('codeListValue')
                if frequency_code:
                    temporal_info['update_frequency'] = self._map_frequency_code(frequency_code)

            # Look for temporal resolution
            temp_res_elem = record.find('.//gmd:temporalResolution/gco:CharacterString', self.CSW_NAMESPACES)
            if temp_res_elem is not None and temp_res_elem.text:
                temporal_info['temporal_resolution'] = temp_res_elem.text.strip()

        except Exception as e:
            logger.debug(f"Error extracting enhanced temporal info: {e}")

        return temporal_info

    def _extract_environmental_quality_info(self, record) -> Dict[str, Any]:
        """Extract environmental data quality information"""
        quality_info = {}

        try:
            # Look for data quality statements
            quality_elem = record.find('.//gmd:dataQualityInfo/gmd:DQ_DataQuality/gmd:report/gmd:DQ_CompletenessCommission/gmd:result/gmd:DQ_QuantitativeResult/gmd:value/gco:Record', self.CSW_NAMESPACES)
            if quality_elem is not None and quality_elem.text:
                quality_info['data_completeness'] = quality_elem.text.strip()

            # Look for uncertainty information
            uncertainty_elem = record.find('.//gmd:report/gmd:DQ_AccuracyOfATimeMeasurement/gmd:result/gmd:DQ_QuantitativeResult/gmd:value/gco:Record', self.CSW_NAMESPACES)
            if uncertainty_elem is not None and uncertainty_elem.text:
                quality_info['measurement_uncertainty'] = uncertainty_elem.text.strip()

        except Exception as e:
            logger.debug(f"Error extracting environmental quality info: {e}")

        return quality_info

    def _extract_monitoring_info(self, record) -> Dict[str, Any]:
        """Extract environmental monitoring information"""
        monitoring_info = {}

        try:
            # Look for monitoring network information
            network_elem = record.find('.//gmd:extent/gmd:EX_Extent/gmd:description/gco:CharacterString', self.CSW_NAMESPACES)
            if network_elem is not None and network_elem.text:
                description = network_elem.text.lower()
                if any(term in description for term in ['network', 'station', 'monitoring', 'observation']):
                    monitoring_info['monitoring_network'] = network_elem.text.strip()

        except Exception as e:
            logger.debug(f"Error extracting monitoring info: {e}")

        return monitoring_info

    def _map_frequency_code(self, code: str) -> str:
        """Map ISO frequency codes to readable descriptions"""
        frequency_mapping = {
            'continual': 'continuous',
            'daily': 'daily',
            'weekly': 'weekly',
            'fortnightly': 'biweekly',
            'monthly': 'monthly',
            'quarterly': 'quarterly',
            'biannually': 'biannual',
            'annually': 'annual',
            'asNeeded': 'as needed',
            'irregular': 'irregular'
        }
        return frequency_mapping.get(code, code)

    def _assess_environmental_quality(self, record, metadata: Dict[str, Any]):
        """
        Assess metadata quality for environmental data standards

        Environmental data has specific quality requirements for monitoring,
        reporting, and policy applications.
        """
        base_score = metadata.get('quality_score', 70.0)
        environmental_bonus = 0

        # Bonus for environmental theme classification
        if metadata.get('eea_themes'):
            environmental_bonus += 10

        # Bonus for environmental indicators
        if metadata.get('environmental_indicators'):
            environmental_bonus += 8

        # Bonus for temporal resolution information
        if metadata.get('temporal_resolution') or metadata.get('update_frequency'):
            environmental_bonus += 7

        # Bonus for data quality information
        if metadata.get('data_completeness') or metadata.get('measurement_uncertainty'):
            environmental_bonus += 10

        # Bonus for monitoring network information
        if metadata.get('monitoring_network'):
            environmental_bonus += 5

        # Update quality score
        metadata['quality_score'] = min(100.0, base_score + environmental_bonus)

    def _extract_eea_endpoints(self, record) -> List[DatasetEndpointData]:
        """
        Extract EEA-specific service endpoints

        EEA often provides data through various environmental data portals
        and web services beyond standard OGC services.
        """
        eea_endpoints = []

        try:
            # Look for EEA data portals and environmental services
            for resource in record.findall('.//gmd:onLine/gmd:CI_OnlineResource', self.CSW_NAMESPACES):
                url = self._get_text_content(resource, './/gmd:linkage/gmd:URL')
                protocol = self._get_text_content(resource, './/gmd:protocol/gco:CharacterString')
                description = self._get_text_content(resource, './/gmd:description/gco:CharacterString')

                if url:
                    # Check for EEA-specific service patterns
                    if 'eea.europa.eu' in url.lower():
                        method = self._determine_eea_service_type(url, protocol, description)
                        formats = self._determine_eea_formats(url, protocol)

                        eea_endpoints.append(DatasetEndpointData(
                            method=method,
                            url=url.strip(),
                            formats_available=formats,
                            is_primary=False
                        ))

        except Exception as e:
            logger.debug(f"Error extracting EEA endpoints: {e}")

        return eea_endpoints

    def _determine_eea_service_type(self, url: str, protocol: Optional[str], description: Optional[str]) -> str:
        """Determine service type for EEA endpoints"""
        url_lower = url.lower()
        protocol_lower = (protocol or '').lower()
        description_lower = (description or '').lower()

        # EEA-specific service patterns
        if 'discomap' in url_lower or 'map' in description_lower:
            return 'wms'
        elif 'download' in url_lower or 'download' in description_lower:
            return 'download'
        elif 'api' in url_lower:
            return 'api'
        elif any(ogc in protocol_lower for ogc in ['wms', 'wfs', 'wcs']):
            return protocol_lower.split(':')[-1] if ':' in protocol_lower else 'api'
        else:
            return 'download'  # Default for EEA data portals

    def _determine_eea_formats(self, url: str, protocol: Optional[str]) -> List[str]:
        """Determine available formats for EEA endpoints"""
        url_lower = url.lower()
        protocol_lower = (protocol or '').lower()

        # Common EEA data formats
        if 'wms' in protocol_lower:
            return ['image/png', 'image/jpeg']
        elif 'wfs' in protocol_lower:
            return ['application/gml+xml', 'application/json']
        elif any(ext in url_lower for ext in ['.csv', 'csv']):
            return ['text/csv']
        elif any(ext in url_lower for ext in ['.xlsx', '.xls', 'excel']):
            return ['application/vnd.openxmlformats-officedocument.spreadsheetml.sheet']
        elif any(ext in url_lower for ext in ['.zip', 'zip']):
            return ['application/zip']
        else:
            return ['application/octet-stream']

    def get_environmental_themes_config(self, themes: List[str]) -> Dict[str, Any]:
        """
        Get configuration for filtering by environmental themes

        Args:
            themes: List of EEA themes to focus on

        Returns:
            Configuration dict for theme filtering
        """
        valid_themes = [theme for theme in themes if theme in self.EEA_THEMES]

        return {
            'eea_themes': valid_themes,
            'max_total_records': len(valid_themes) * 200,  # More focused search
            'max_records_per_request': 30
        }

    def get_monitoring_data_config(self) -> Dict[str, Any]:
        """
        Get configuration optimised for environmental monitoring data

        Returns:
            Configuration for monitoring and real-time data
        """
        return {
            'eea_themes': ['air', 'water', 'climate'],
            'max_total_records': 500,
            'max_records_per_request': 20,
            'include_draft_data': False  # Exclude draft monitoring data
        }