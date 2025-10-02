"""
Auto Harvester Factory

Factory for automatically generating harvester classes from discovered CSW endpoints.
Integrates with existing DataSource model and harvester configuration system.
"""
import logging
import re
from typing import Any, Dict, List, Optional, Type
from urllib.parse import urlparse

from django.utils import timezone
from django.db import transaction
from django.conf import settings

from .csw_base_harvester import CSWBaseHarvester
from .base_harvester import BaseHarvester
from core.models import DataSource, HarvestJob
from datasets.models.normalized_schema import ProcessingLog

logger = logging.getLogger(__name__)


class AutoHarvesterFactory:
    """
    Factory for generating harvester classes from discovered CSW endpoints

    This factory analyses discovered CSW endpoints stored as DataSource objects
    and generates appropriate harvester configurations using the existing
    harvester configuration system.
    """

    # Harvester templates based on endpoint characteristics
    HARVESTER_TEMPLATES = {
        'inspire_compliant': {
            'base_class': 'INSPIRECSWHarvester',
            'config_template': {
                'geo_mode': 'regional_europe',  # INSPIRE is European
                'output_schema': 'http://www.isotc211.org/2005/gmd',
                'max_records_per_request': 50,
                'max_total_records': 2000,
                'result_type': 'results',
                'batch_size': 500,
                'request_timeout': 45,
                # Quality scoring configuration for INSPIRE compliance
                'quality_config': {
                    'default_accuracy_score': 85.0,  # INSPIRE has high metadata standards
                    'metadata_completeness_boost': 15.0,  # Boost for INSPIRE mandatory fields
                    'temporal_currency_threshold_days': 365,  # INSPIRE updates annually
                    'coordinate_system_bonus': 10.0  # INSPIRE uses standardised CRS
                }
            }
        },
        'geonetwork_standard': {
            'base_class': 'CSWBaseHarvester',
            'config_template': {
                'geo_mode': 'global',  # GeoNetwork can be anywhere
                'output_schema': 'http://www.isotc211.org/2005/gmd',
                'max_records_per_request': 20,
                'max_total_records': 1000,
                'result_type': 'results',
                'batch_size': 200,
                'request_timeout': 30,
                # Quality scoring configuration for GeoNetwork standard
                'quality_config': {
                    'default_accuracy_score': 75.0,  # GeoNetwork has good metadata standards
                    'metadata_completeness_boost': 10.0,  # Standard GeoNetwork fields
                    'temporal_currency_threshold_days': 730,  # GeoNetwork updates vary
                    'coordinate_system_bonus': 5.0  # Variable CRS quality
                }
            }
        },
        'dublin_core_basic': {
            'base_class': 'CSWBaseHarvester',
            'config_template': {
                'geo_mode': 'global',
                'output_schema': 'http://purl.org/dc/elements/1.1/',
                'max_records_per_request': 10,
                'max_total_records': 500,
                'result_type': 'results',
                'batch_size': 100,
                'request_timeout': 20,
                # Quality scoring configuration for Dublin Core basic
                'quality_config': {
                    'default_accuracy_score': 60.0,  # Dublin Core has limited metadata fields
                    'metadata_completeness_boost': 5.0,  # Basic Dublin Core fields only
                    'temporal_currency_threshold_days': 1095,  # Dublin Core updates less frequent
                    'coordinate_system_bonus': 0.0  # Dublin Core lacks spatial precision
                }
            }
        },
        'generic_csw': {
            'base_class': 'CSWBaseHarvester',
            'config_template': {
                'geo_mode': 'global',
                'output_schema': 'http://www.opengis.net/cat/csw/2.0.2',
                'max_records_per_request': 10,
                'max_total_records': 200,
                'result_type': 'results',
                'batch_size': 50,
                'request_timeout': 15,
                # Quality scoring configuration for generic CSW
                'quality_config': {
                    'default_accuracy_score': 50.0,  # Generic CSW has unknown metadata quality
                    'metadata_completeness_boost': 0.0,  # No assumptions about completeness
                    'temporal_currency_threshold_days': 1825,  # Unknown update frequency
                    'coordinate_system_bonus': 0.0  # Unknown spatial precision
                }
            }
        }
    }

    def __init__(self):
        """Initialize the auto harvester factory"""
        self.generated_classes = {}  # Cache for generated classes

    def generate_harvester_config(self, data_source: DataSource) -> Optional[Dict[str, Any]]:
        """
        Generate a harvester configuration for a discovered CSW data source

        Args:
            data_source: DataSource object representing a CSW endpoint

        Returns:
            Configuration dictionary compatible with existing harvester system
        """
        if data_source.source_type != 'CSW':
            logger.warning(f"DataSource {data_source.name} is not a CSW endpoint")
            return None

        logger.info(f"Generating harvester config for CSW endpoint: {data_source.base_url}")

        try:
            # Determine best template for this endpoint
            template_name = self._select_harvester_template(data_source)
            template = self.HARVESTER_TEMPLATES[template_name]

            # Build configuration using existing harvester config patterns
            config = self._build_harvester_config(data_source, template)

            # Log configuration generation
            ProcessingLog.objects.create(
                operation='auto_harvester_config_generation',
                message=f"Generated {template_name} configuration for CSW: {data_source.name}"
            )

            return config

        except Exception as e:
            logger.error(f"Error generating harvester config for {data_source.base_url}: {e}")
            return None

    def create_dynamic_harvester_class(self, data_source: DataSource, config: Dict[str, Any]) -> Optional[Type[CSWBaseHarvester]]:
        """
        Create a dynamic harvester class from DataSource and configuration

        Args:
            data_source: DataSource object representing CSW endpoint
            config: Harvester configuration dictionary

        Returns:
            Dynamically created harvester class
        """
        try:
            # Check cache first
            cache_key = f"csw_{data_source.id}"
            if cache_key in self.generated_classes:
                return self.generated_classes[cache_key]

            # Create dynamic class
            class_name = self._to_class_name(data_source.name)

            # Create class attributes and methods
            class_attrs = {
                '_data_source': data_source,
                '_harvester_config': config,
                '_auto_generated': True
            }

            # Add property methods
            class_attrs.update(self._create_property_methods(data_source, config))

            # Add CSW-specific methods
            class_attrs.update(self._create_csw_methods(data_source, config))

            # For now, all dynamic harvesters inherit from CSWBaseHarvester
            base_class = CSWBaseHarvester

            # Create the dynamic class
            dynamic_class = type(class_name, (base_class,), class_attrs)

            # Cache the class
            self.generated_classes[cache_key] = dynamic_class

            logger.debug(f"Created dynamic harvester class: {class_name}")
            return dynamic_class

        except Exception as e:
            logger.error(f"Error creating dynamic harvester class for {data_source.name}: {e}")
            return None

    def batch_generate_configs(self, data_sources: List[DataSource],
                             quality_threshold: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Generate harvester configurations for multiple CSW data sources

        Args:
            data_sources: List of DataSource objects (CSW type)
            quality_threshold: Minimum quality score for config generation

        Returns:
            List of generated configuration dictionaries
        """
        logger.info(f"Batch generating harvester configs for {len(data_sources)} CSW endpoints")

        # Create tracking job
        harvest_job = HarvestJob.objects.create(
            data_source=None,
            status='RUNNING',
            started_at=timezone.now(),
            harvest_config={
                'operation_type': 'batch_config_generation',
                'endpoint_count': len(data_sources),
                'quality_threshold': quality_threshold or 0
            }
        )

        generated_configs = []
        quality_threshold = quality_threshold or 50

        try:
            for data_source in data_sources:
                try:
                    # Skip if not CSW
                    if data_source.source_type != 'CSW':
                        continue

                    # Note: Quality filtering removed - Dataset quality is calculated post-harvest
                    # using existing quality_completeness, quality_accuracy, quality_currentness fields

                    # Generate config
                    config = self.generate_harvester_config(data_source)
                    if config:
                        config['data_source_id'] = data_source.id
                        generated_configs.append(config)

                except Exception as e:
                    logger.error(f"Error in batch generation for {data_source.base_url}: {e}")
                    continue

            # Update harvest job
            harvest_job.status = 'COMPLETED'
            harvest_job.completed_at = timezone.now()
            harvest_job.records_processed = len(data_sources)
            harvest_job.records_created = len(generated_configs)
            harvest_job.save()

            logger.info(f"Generated {len(generated_configs)} harvester configurations")
            return generated_configs

        except Exception as e:
            harvest_job.status = 'FAILED'
            harvest_job.completed_at = timezone.now()
            harvest_job.error_message = str(e)
            harvest_job.save()
            logger.error(f"Batch config generation failed: {e}")
            return generated_configs

    def validate_generated_config(self, data_source: DataSource, config: Dict[str, Any]) -> bool:
        """
        Validate a generated harvester configuration

        Args:
            data_source: DataSource object
            config: Configuration to validate

        Returns:
            True if configuration is valid and ready for use
        """
        try:
            # Create harvester class
            harvester_class = self.create_dynamic_harvester_class(data_source, config)
            if not harvester_class:
                return False

            # Test instantiation
            test_instance = harvester_class(config)

            # Test basic operations
            if not hasattr(test_instance, 'discover_datasets'):
                return False

            logger.info(f"Validated harvester config for: {data_source.name}")
            return True

        except Exception as e:
            logger.error(f"Error validating harvester config for {data_source.name}: {e}")
            return False

    def _select_harvester_template(self, data_source: DataSource) -> str:
        """Select the best harvester template for a data source"""

        url = data_source.base_url.lower()
        name = data_source.name.lower()
        description = (data_source.description or '').lower()

        # Check for INSPIRE compliance indicators
        if self._is_inspire_compliant(data_source):
            return 'inspire_compliant'

        # Check for GeoNetwork indicators
        if self._is_geonetwork_based(data_source):
            return 'geonetwork_standard'

        # Check for quality indicators in metadata
        combined_text = f"{url} {name} {description}"

        # Look for metadata quality indicators
        if 'iso' in combined_text or 'metadata' in combined_text:
            return 'geonetwork_standard'

        # Fall back to Dublin Core for simple endpoints
        if 'simple' in combined_text or 'basic' in combined_text:
            return 'dublin_core_basic'

        # Generic CSW fallback
        return 'generic_csw'

    def _is_inspire_compliant(self, data_source: DataSource) -> bool:
        """Check if data source appears to be INSPIRE compliant"""
        url = data_source.base_url.lower()
        name = data_source.name.lower()
        description = (data_source.description or '').lower()

        inspire_indicators = [
            'inspire', 'european', 'directive', 'spatial information',
            'infrastructure', 'geoportal.eu', 'inspire.ec.europa.eu'
        ]

        combined_text = f"{url} {name} {description}"
        return any(indicator in combined_text for indicator in inspire_indicators)

    def _is_geonetwork_based(self, data_source: DataSource) -> bool:
        """Check if data source appears to be GeoNetwork based"""
        url = data_source.base_url.lower()

        geonetwork_indicators = [
            'geonetwork', '/srv/', '/csw', 'catalogue'
        ]

        return any(indicator in url for indicator in geonetwork_indicators)

    def _build_harvester_config(self, data_source: DataSource, template: Dict) -> Dict[str, Any]:
        """Build complete harvester configuration from template and data source"""
        config = template['config_template'].copy()

        # Add data source specific configuration
        config.update({
            'csw_endpoint': data_source.base_url,
            'csw_version': '2.0.2',  # Default, could be extracted from validation
            'data_source_name': data_source.name,
            'data_source_id': str(data_source.id),
            'auto_generated': True,
            'template_used': template.get('base_class', 'CSWBaseHarvester')
        })

        # Adjust timeout based on data source reliability (if we have metrics)
        if hasattr(data_source, 'average_response_time'):
            # If we have response time data, adjust timeout accordingly
            avg_time = getattr(data_source, 'average_response_time', 30)
            config['timeout_seconds'] = min(60, max(15, int(avg_time * 2)))

        # Use existing harvester configuration patterns
        # Integrate with HARVESTER_CONFIGS from your configuration system
        try:
            from django.conf import settings
            default_config = getattr(settings, 'HARVESTER_CONFIGS', {}).get('default', {})

            # Apply defaults where not specified
            for key, value in default_config.items():
                if key not in config and value is not None:
                    config[key] = value

        except (ImportError, AttributeError):
            logger.debug("Could not load default harvester configuration")

        return config

    def _create_property_methods(self, data_source: DataSource, config: Dict) -> Dict[str, Any]:
        """Create property methods for dynamic class"""
        parsed_url = urlparse(data_source.base_url)

        return {
            'source_name': property(lambda self: data_source.name),
            'source_description': property(lambda self: data_source.description or f"CSW endpoint at {parsed_url.netloc}"),
            'source_type': property(lambda self: 'CSW'),
            'base_url': property(lambda self: f"{parsed_url.scheme}://{parsed_url.netloc}"),
            'csw_endpoint_url': property(lambda self: data_source.base_url),
            'data_source_id': property(lambda self: data_source.id),
            'is_auto_generated': property(lambda self: True),
            'requires_auth': property(lambda self: bool(data_source.api_key)),
            'harvest_frequency': property(lambda self: data_source.harvest_frequency or 'daily')
        }

    def _create_csw_methods(self, data_source: DataSource, config: Dict) -> Dict[str, Any]:
        """Create CSW-specific methods for dynamic class"""
        def __init__(self, runtime_config=None):
            """Custom init for dynamic harvester"""
            merged_config = {**config, **(runtime_config or {})}
            super(self.__class__, self).__init__(merged_config)

            # Store references to data source
            self._data_source = data_source
            self._auto_generated = True

        return {
            '__init__': __init__
        }

    def _to_class_name(self, name: str) -> str:
        """Convert data source name to class name"""
        # Clean name and convert to PascalCase
        clean_name = re.sub(r'[^\w\s]', '', name)
        parts = clean_name.split()
        class_name = ''.join(part.capitalize() for part in parts if part)

        # Ensure it ends with Harvester
        if not class_name.endswith('Harvester'):
            class_name += 'CSWHarvester'

        # Ensure it starts with a letter
        if not class_name[0].isalpha():
            class_name = 'Auto' + class_name

        return class_name


    def get_active_csw_harvesters(self) -> List[DataSource]:
        """Get all active CSW data sources that can be used for harvesting"""
        return DataSource.objects.filter(
            source_type='CSW',
            is_active=True
        ).order_by('-last_harvested', 'name')

    def refresh_all_configs(self, force_regenerate: bool = False) -> int:
        """
        Refresh all auto-generated harvester configurations

        Args:
            force_regenerate: Whether to regenerate even existing configs

        Returns:
            Number of configurations refreshed
        """
        logger.info("Refreshing all auto-generated harvester configurations")

        # Create tracking job
        harvest_job = HarvestJob.objects.create(
            data_source=None,
            status='RUNNING',
            started_at=timezone.now(),
            harvest_config={
                'operation_type': 'refresh_all_csw_configs',
                'force_regenerate': force_regenerate
            }
        )

        refreshed_count = 0

        try:
            # Get all active CSW data sources
            csw_sources = DataSource.objects.filter(
                source_type='CSW',
                is_active=True
            )

            for data_source in csw_sources:
                try:
                    # Generate/refresh configuration
                    config = self.generate_harvester_config(data_source)
                    if config:
                        refreshed_count += 1

                        # Store configuration in data source description or custom field
                        # (You might want to add a config field to DataSource model)
                        logger.debug(f"Refreshed config for {data_source.name}")

                except Exception as e:
                    logger.error(f"Error refreshing config for {data_source.base_url}: {e}")
                    continue

            # Update harvest job
            harvest_job.status = 'COMPLETED'
            harvest_job.completed_at = timezone.now()
            harvest_job.records_processed = len(csw_sources)
            harvest_job.records_created = refreshed_count
            harvest_job.save()

            logger.info(f"Refreshed {refreshed_count} harvester configurations")
            return refreshed_count

        except Exception as e:
            harvest_job.status = 'FAILED'
            harvest_job.completed_at = timezone.now()
            harvest_job.error_message = str(e)
            harvest_job.save()
            logger.error(f"Config refresh failed: {e}")
            return refreshed_count