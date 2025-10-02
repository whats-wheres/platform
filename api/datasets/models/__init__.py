# Models package for datasets app
# Import all models so they can be imported from datasets.models

# =====================================================================================
# WARNING: LegacyDataset is for MIGRATION PURPOSES ONLY
# =====================================================================================
# LegacyDataset should NOT be used in new code. It is preserved only for data
# migration and will be removed in a future version.
#
# For all development, use the normalized Dataset model:
#   from datasets.models import Dataset  # This is the normalized model
#
# DO NOT import LegacyDataset unless you are working on migration scripts.
# =====================================================================================

# Import legacy models (Dataset renamed to LegacyDataset)
from ..datasets_models import (
    LegacyDataset, GlobalGazetteer, DatasetAsset, DatasetCollection,
    OSDataPackage, OSDataPackageVersion, OSDownloadRequest, DatasetViewHistory
)

# Import gazetteer extensions
from .gazetteer_extensions import SearchPerformanceLog, PopularSearchTerms

# Import regional harvesting models
from .regional_harvesting import HarvestRegion, RegionalHarvestLog

# CSW discovery models removed - now using existing DataSource and HarvestJob models

# Import normalized schema models - these are now the primary models
import logging
logger = logging.getLogger(__name__)

try:
    from .normalized_schema import (
        Dataset, Country, DatasetCoverage, DatasetEndpoint,
        DatasetCountry, Classification, DatasetClassification, 
        DatasetUsage, DatasetMetadata, ProcessingLog
    )
    logger.debug("✓ Normalized schema models imported successfully")
    _normalized_models_available = True
except ImportError as e:
    # Handle case where normalized schema hasn't been migrated yet
    logger.warning(f"Normalized schema models not available: {e}")
    logger.debug("Available modules in datasets.models:")
    try:
        import os
        current_dir = os.path.dirname(__file__)
        for file in os.listdir(current_dir):
            if file.endswith('.py') and not file.startswith('__'):
                logger.debug(f"  - {file}")
    except Exception as debug_e:
        logger.debug(f"Could not list modules: {debug_e}")
    
    # Fallback: explicit error proxies for missing normalized models
    class _MissingModel:
        def __getattr__(self, name):
            raise ImportError("Normalized models unavailable. Apply migrations 0010-0018.")
        
        def __call__(self, *args, **kwargs):
            raise ImportError("Normalized models unavailable. Apply migrations 0010-0018.")
    
    Dataset = LegacyDataset  # Keep legacy Dataset alias during migration
    Country = _MissingModel()
    DatasetCoverage = _MissingModel()
    DatasetEndpoint = _MissingModel()
    DatasetCountry = _MissingModel()
    Classification = _MissingModel()
    DatasetClassification = _MissingModel()
    DatasetUsage = _MissingModel()
    DatasetMetadata = _MissingModel()
    ProcessingLog = _MissingModel()
    _normalized_models_available = False
    logger.warning("Using legacy models as fallback with explicit error proxies")

# Add backward compatibility for datasets.models.core imports
import sys
current_module = sys.modules[__name__]
sys.modules[f"{__name__}.core"] = current_module
logger.debug("✓ Added backward compatibility for datasets.models.core imports")

# Ensure all models are available for Django discovery
__all__ = [
    # Legacy models
    'LegacyDataset',
    'GlobalGazetteer', 
    'DatasetAsset',
    'DatasetCollection',
    'OSDataPackage',
    'OSDataPackageVersion', 
    'OSDownloadRequest',
    'DatasetViewHistory',
    
    # Gazetteer extensions
    'SearchPerformanceLog',
    'PopularSearchTerms',
    
    # Regional harvesting models
    'HarvestRegion',
    'RegionalHarvestLog',

    # CSW discovery models removed - using existing DataSource and HarvestJob models
    
    # Normalized schema models (primary)
    'Dataset',
    'Country',
    'DatasetCoverage',
    'DatasetEndpoint', 
    'DatasetCountry',
    'Classification',
    'DatasetClassification',
    'DatasetUsage',
    'DatasetMetadata',
    'ProcessingLog',
]