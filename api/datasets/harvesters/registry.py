"""
Dynamic Harvester Registry System

Provides auto-discovery and management of data source harvesters.
Supports both CLI and Django admin interfaces with infinite extensibility.

Features:
- Auto-discovers harvester classes from harvesters directory
- Extracts metadata from each harvester (name, description, capabilities)
- Provides unified API for both CLI and admin interface
- Supports future data sources without code changes

Usage:
    from datasets.harvesters.registry import HarvesterRegistry
    
    registry = HarvesterRegistry()
    available = registry.get_available_harvesters()
    harvester = registry.get_harvester_instance('usgs', config={})
"""

import os
import importlib
import inspect
import logging
from typing import Dict, List, Optional, Type, Any
from dataclasses import dataclass
from pathlib import Path

from .base_harvester import BaseHarvester

logger = logging.getLogger(__name__)


@dataclass
class HarvesterInfo:
    """Metadata about an available harvester"""
    code: str
    name: str
    description: str
    source_type: str
    base_url: str
    harvester_class: Type[BaseHarvester]
    supported_regions: List[str]
    data_categories: List[str]
    requires_auth: bool
    rate_limits: Dict[str, Any]
    update_frequency: str


class HarvesterRegistry:
    """
    Registry for auto-discovering and managing data source harvesters
    
    Scans the harvesters directory for harvester classes and provides
    a unified interface for accessing them from both CLI and web admin.
    """
    
    def __init__(self):
        self._harvesters: Dict[str, HarvesterInfo] = {}
        self._loaded = False
    
    def _ensure_loaded(self):
        """Ensure harvesters have been discovered and loaded"""
        if not self._loaded:
            self._discover_harvesters()
            self._load_auto_discovered_harvesters()
            self._loaded = True
    
    def _discover_harvesters(self):
        """Auto-discover harvester classes in the harvesters directory"""
        logger.info("Discovering available harvesters...")
        
        # Get the harvesters directory path
        harvesters_dir = Path(__file__).parent
        
        # Scan for Python files (excluding __init__.py, base_harvester.py, registry.py)
        exclude_files = {'__init__.py', 'base_harvester.py', 'registry.py',
                        'classification_mapper.py', 'country_mapper.py',
                        'normalized_dataset_parts.py', 'csw_base_harvester.py',
                        'auto_harvester_factory.py'}
        
        for py_file in harvesters_dir.glob('*.py'):
            if py_file.name in exclude_files:
                continue
                
            try:
                # Import the module
                module_name = f"datasets.harvesters.{py_file.stem}"
                module = importlib.import_module(module_name)
                
                # Find harvester classes in the module
                for name, obj in inspect.getmembers(module, inspect.isclass):
                    if (obj != BaseHarvester and 
                        issubclass(obj, BaseHarvester) and 
                        not inspect.isabstract(obj)):
                        
                        self._register_harvester(obj)
                        
            except Exception as e:
                logger.warning(f"Failed to load harvester from {py_file.name}: {e}")
        
        logger.info(f"Discovered {len(self._harvesters)} static harvesters: {list(self._harvesters.keys())}")

    def _load_auto_discovered_harvesters(self):
        """Load auto-discovered harvesters from DataSource model"""
        try:
            from ...core.models import DataSource
            from .auto_harvester_factory import AutoHarvesterFactory

            # Get active CSW data sources
            csw_sources = DataSource.objects.filter(
                source_type='CSW',
                is_active=True
            )

            factory = AutoHarvesterFactory()
            auto_count = 0

            for data_source in csw_sources:
                try:
                    # Generate harvester configuration
                    config = factory.generate_harvester_config(data_source)
                    if not config:
                        continue

                    # Create dynamic harvester class
                    harvester_class = factory.create_dynamic_harvester_class(data_source, config)
                    if harvester_class:
                        self._register_auto_harvester(data_source, harvester_class)
                        auto_count += 1
                except Exception as e:
                    logger.warning(f"Failed to load auto-harvester for {data_source.name}: {e}")
                    continue

            logger.info(f"Loaded {auto_count} auto-discovered harvesters")

        except ImportError:
            # Models may not be available during migrations
            logger.debug("DataSource model not available - skipping auto-discovered harvesters")
        except Exception as e:
            logger.warning(f"Error loading auto-discovered harvesters: {e}")

    def _register_harvester(self, harvester_class: Type[BaseHarvester]):
        """Register a harvester class in the registry"""
        try:
            # Create temporary instance to extract metadata
            temp_instance = harvester_class({})
            
            # Extract basic metadata
            code = self._generate_code(temp_instance.source_name)
            
            # Get extended metadata with safe defaults
            supported_regions = getattr(temp_instance, 'supported_regions', ['GLOBAL'])
            data_categories = getattr(temp_instance, 'data_categories', ['general'])
            requires_auth = getattr(temp_instance, 'requires_auth', False)
            rate_limits = getattr(temp_instance, 'rate_limits', {})
            update_frequency = getattr(temp_instance, 'update_frequency', 'unknown')
            
            harvester_info = HarvesterInfo(
                code=code,
                name=temp_instance.source_name,
                description=temp_instance.source_description,
                source_type=temp_instance.source_type,
                base_url=temp_instance.base_url,
                harvester_class=harvester_class,
                supported_regions=supported_regions,
                data_categories=data_categories,
                requires_auth=requires_auth,
                rate_limits=rate_limits,
                update_frequency=update_frequency
            )
            
            self._harvesters[code] = harvester_info
            logger.debug(f"Registered harvester: {code} ({temp_instance.source_name})")
            
        except Exception as e:
            logger.error(f"Failed to register harvester {harvester_class.__name__}: {e}")

    def _register_auto_harvester(self, data_source, harvester_class: Type[BaseHarvester]):
        """Register an auto-discovered harvester from DataSource"""
        try:
            from urllib.parse import urlparse

            # Generate code for this data source
            harvester_code = self._generate_auto_harvester_code(data_source)
            parsed_url = urlparse(data_source.base_url)

            harvester_info = HarvesterInfo(
                code=harvester_code,
                name=data_source.name,
                description=data_source.description or f"Auto-discovered CSW endpoint at {parsed_url.netloc}",
                source_type='CSW',
                base_url=data_source.base_url,
                harvester_class=harvester_class,
                supported_regions=['GLOBAL'],  # Can be refined based on data_source metadata
                data_categories=['general'],   # Can be refined based on data_source metadata
                requires_auth=bool(data_source.api_key),
                rate_limits={
                    'requests_per_minute': 30,
                    'concurrent_requests': 2,
                    'timeout_seconds': 30
                },
                update_frequency=str(data_source.harvest_frequency) if data_source.harvest_frequency else 'daily'
            )

            self._harvesters[harvester_code] = harvester_info
            logger.debug(f"Registered auto-harvester: {harvester_code} ({data_source.name})")

        except Exception as e:
            logger.error(f"Failed to register auto-harvester for {data_source.name}: {e}")

    def _generate_code(self, source_name: str) -> str:
        """Generate a code from the source name"""
        # Convert source name to lowercase code
        # "USGS" -> "usgs", "Ordnance Survey" -> "os", "OpenStreetMap" -> "osm"
        code_mapping = {
            'USGS': 'usgs',
            'Ordnance Survey': 'os',
            'OpenStreetMap': 'osm',
            'NASA CMR': 'nasa_cmr',
            'NASA Common Metadata Repository': 'nasa_cmr'
        }

        if source_name in code_mapping:
            return code_mapping[source_name]

        # Generate from name: "My Data Source" -> "my_data_source"
        return source_name.lower().replace(' ', '_').replace('-', '_')

    def _generate_auto_harvester_code(self, data_source) -> str:
        """Generate a code for an auto-discovered harvester from DataSource"""
        from urllib.parse import urlparse
        import re

        # Use domain and name to create readable code
        parsed_url = urlparse(data_source.base_url)
        domain_parts = parsed_url.netloc.split('.')

        # Use meaningful domain parts
        code_parts = []
        for part in domain_parts:
            if part not in ['www', 'com', 'org', 'gov', 'eu', 'uk', 'de', 'fr']:
                code_parts.append(part)

        if not code_parts:
            code_parts = [domain_parts[0]]

        # Add source name if it's meaningful and different
        if data_source.name:
            clean_name = re.sub(r'[^\w\s]', '', data_source.name.lower())
            name_parts = clean_name.split()[:2]  # Take first 2 words
            for part in name_parts:
                if part not in code_parts and len(part) > 2:
                    code_parts.append(part)

        # Create base code
        base_code = '_'.join(code_parts[:3])  # Limit length
        base_code = re.sub(r'[^a-z0-9_]', '', base_code)

        # Ensure uniqueness by adding csw suffix and counter if needed
        unique_code = f"auto_{base_code}_csw"

        # If it conflicts with existing codes, add a counter
        counter = 1
        while unique_code in self._harvesters:
            unique_code = f"auto_{base_code}_csw_{counter}"
            counter += 1

        return unique_code
    
    def get_available_harvesters(self) -> Dict[str, HarvesterInfo]:
        """Get all available harvesters"""
        self._ensure_loaded()
        return self._harvesters.copy()
    
    def get_harvester_codes(self) -> List[str]:
        """Get list of available harvester codes"""
        self._ensure_loaded()
        return list(self._harvesters.keys())
    
    def get_harvester_info(self, code: str) -> Optional[HarvesterInfo]:
        """Get information about a specific harvester"""
        self._ensure_loaded()
        return self._harvesters.get(code)
    
    def get_harvester_instance(self, code: str, config: Optional[Dict[str, Any]] = None) -> Optional[BaseHarvester]:
        """Create an instance of the specified harvester"""
        self._ensure_loaded()
        
        harvester_info = self._harvesters.get(code)
        if not harvester_info:
            logger.error(f"Unknown harvester code: {code}")
            return None
        
        try:
            return harvester_info.harvester_class(config or {})
        except Exception as e:
            logger.error(f"Failed to create harvester instance for {code}: {e}")
            return None
    
    def get_compatible_harvesters(self, countries: List[str]) -> List[str]:
        """Get harvesters that support the specified countries"""
        self._ensure_loaded()
        compatible = []
        
        for code, info in self._harvesters.items():
            if self.supports_region(code, countries):
                compatible.append(code)
        
        return compatible
    
    def supports_region(self, harvester_code: str, countries: List[str]) -> bool:
        """Check if a harvester supports the specified countries"""
        self._ensure_loaded()
        
        harvester_info = self._harvesters.get(harvester_code)
        if not harvester_info:
            return False
        
        # If harvester supports global, it supports any region
        if 'GLOBAL' in harvester_info.supported_regions:
            return True
        
        # Check if any of the countries match supported regions
        for country in countries:
            # For now, basic support - can be enhanced with proper region mapping
            if country in harvester_info.supported_regions:
                return True
        
        return True  # Default to true for backward compatibility
    
    def get_harvesters_by_category(self, category: str) -> List[str]:
        """Get harvesters that provide specific data categories"""
        self._ensure_loaded()
        matching = []

        for code, info in self._harvesters.items():
            if category.lower() in [cat.lower() for cat in info.data_categories]:
                matching.append(code)

        return matching

    def get_auto_discovered_harvesters(self) -> Dict[str, HarvesterInfo]:
        """Get only auto-discovered harvesters"""
        self._ensure_loaded()
        auto_harvesters = {}

        for code, info in self._harvesters.items():
            # Auto-discovered harvesters have codes starting with 'auto_'
            if code.startswith('auto_'):
                auto_harvesters[code] = info

        return auto_harvesters

    def get_static_harvesters(self) -> Dict[str, HarvesterInfo]:
        """Get only static (pre-defined) harvesters"""
        self._ensure_loaded()
        static_harvesters = {}

        for code, info in self._harvesters.items():
            # Static harvesters don't have codes starting with 'auto_'
            if not code.startswith('auto_'):
                static_harvesters[code] = info

        return static_harvesters

    def refresh_auto_discovered_harvesters(self):
        """Refresh auto-discovered harvesters from database"""
        logger.info("Refreshing auto-discovered harvesters...")

        # Remove existing auto-discovered harvesters
        auto_codes = [code for code in self._harvesters.keys() if code.startswith('auto_')]
        for code in auto_codes:
            del self._harvesters[code]

        # Reload auto-discovered harvesters
        self._load_auto_discovered_harvesters()

        logger.info(f"Refreshed auto-discovered harvesters: {len(auto_codes)} removed, {len([c for c in self._harvesters.keys() if c.startswith('auto_')])} loaded")

    def is_auto_discovered_harvester(self, code: str) -> bool:
        """Check if a harvester is auto-discovered"""
        return code.startswith('auto_')

    def get_harvester_status(self, code: str) -> Optional[str]:
        """Get the status of a harvester (static, auto-active, auto-inactive, unknown)"""
        self._ensure_loaded()

        if code not in self._harvesters:
            return None

        if not self.is_auto_discovered_harvester(code):
            return 'static'

        # Check database status for auto-discovered harvester
        try:
            from ..models.csw_discovery import AutoHarvesterConfig

            config = AutoHarvesterConfig.objects.filter(harvester_code=code).first()
            if config and config.endpoint.harvest_enabled and config.endpoint.status == 'valid':
                return 'auto-active'
            else:
                return 'auto-inactive'

        except Exception:
            return 'unknown'

    def enable_auto_harvester(self, code: str) -> bool:
        """Enable an auto-discovered harvester"""
        if not self.is_auto_discovered_harvester(code):
            logger.error(f"Cannot enable non-auto harvester: {code}")
            return False

        try:
            from ..models.csw_discovery import AutoHarvesterConfig

            config = AutoHarvesterConfig.objects.filter(harvester_code=code).first()
            if config:
                config.endpoint.harvest_enabled = True
                config.endpoint.save()
                config.config_status = 'active'
                config.save()

                # Refresh registry to include this harvester
                self.refresh_auto_discovered_harvesters()

                logger.info(f"Enabled auto-harvester: {code}")
                return True
            else:
                logger.error(f"Auto-harvester config not found: {code}")
                return False

        except Exception as e:
            logger.error(f"Error enabling auto-harvester {code}: {e}")
            return False

    def disable_auto_harvester(self, code: str) -> bool:
        """Disable an auto-discovered harvester"""
        if not self.is_auto_discovered_harvester(code):
            logger.error(f"Cannot disable non-auto harvester: {code}")
            return False

        try:
            from ..models.csw_discovery import AutoHarvesterConfig

            config = AutoHarvesterConfig.objects.filter(harvester_code=code).first()
            if config:
                config.endpoint.harvest_enabled = False
                config.endpoint.save()
                config.config_status = 'deprecated'
                config.save()

                # Remove from registry
                if code in self._harvesters:
                    del self._harvesters[code]

                logger.info(f"Disabled auto-harvester: {code}")
                return True
            else:
                logger.error(f"Auto-harvester config not found: {code}")
                return False

        except Exception as e:
            logger.error(f"Error disabling auto-harvester {code}: {e}")
            return False


# Global registry instance
_registry = None

def get_harvester_registry() -> HarvesterRegistry:
    """Get the global harvester registry instance"""
    global _registry
    if _registry is None:
        _registry = HarvesterRegistry()
    return _registry