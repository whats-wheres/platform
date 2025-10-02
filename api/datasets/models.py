<<<<<<< HEAD
# Import all models from datasets_models.py for Django discovery
from .datasets_models import *
=======
# =====================================================================================
# LEGACY COMPATIBILITY FILE - INTENTIONALLY UNUSED WHEN datasets/models/ PACKAGE EXISTS
# =====================================================================================
# This file exists for backward compatibility and is intentionally unused when the
# datasets/models/ package is available. Import resolution should pick up the package
# at datasets/models/__init__.py instead of this file.
#
# This file will be removed in a future version once full migration is complete.
# =====================================================================================

# Import all models from datasets_models.py for Django discovery
from .datasets_models import *

# Import monitoring models from gazetteer_extensions for Django discovery
from .models.gazetteer_extensions import SearchPerformanceLog, PopularSearchTerms
>>>>>>> origin/main
