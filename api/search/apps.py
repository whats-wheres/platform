from django.apps import AppConfig
<<<<<<< HEAD
=======
import logging

logger = logging.getLogger(__name__)
>>>>>>> origin/main

class SearchConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'search'
<<<<<<< HEAD
=======
    
    def ready(self):
        """Initialize search app and validate geocoding settings"""
        # Import here to avoid circular imports
        try:
            from django.conf import settings
            self._validate_geocoding_settings(settings)
        except Exception as e:
            # In production, raise validation errors to prevent misconfiguration
            # In debug mode, only warn to allow development flexibility
            if getattr(settings, 'DEBUG', False):
                logger.warning(f"Geocoding settings validation failed: {e}")
            else:
                logger.error(f"Geocoding settings validation failed: {e}")
                raise
    
    def _validate_geocoding_settings(self, settings):
        """
        Validate geocoding configuration settings.
        
        Raises:
            ValueError: If any setting is invalid
        """
        from .utils.validation import validate_geocoding_settings_from_module
        validate_geocoding_settings_from_module(settings)
>>>>>>> origin/main
