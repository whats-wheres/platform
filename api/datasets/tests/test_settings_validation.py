"""
Unit tests for settings validation.
"""

import unittest
from django.test import TestCase, override_settings
import logging
from io import StringIO


class SettingsValidationTests(TestCase):
    """Test settings validation runs without NameError and logs warnings correctly."""

    def setUp(self):
        # Create a string stream to capture log messages
        self.log_stream = StringIO()
        self.handler = logging.StreamHandler(self.log_stream)
        self.logger = logging.getLogger('globalgazetteer_config')
        self.logger.addHandler(self.handler)
        self.logger.setLevel(logging.WARNING)

    def tearDown(self):
        self.logger.removeHandler(self.handler)
        self.handler.close()

    def test_validator_runs_without_nameerror(self):
        """Test that validator runs without NameError."""
        from gis_data_platform.settings import validate_globalgazetteer_config
        
        try:
            validate_globalgazetteer_config()
        except NameError as e:
            self.fail(f"Settings validator should not raise NameError: {e}")
        except Exception:
            # Other exceptions are acceptable (e.g., if settings are out of range)
            pass

    def test_validator_logs_warnings_for_out_of_range_values(self):
        """Test that validator logs warnings for invalid values."""
        # Test with invalid batch size
        with override_settings(GLOBALGAZETTEER_IMPORT_BATCH_SIZE=50):  # Too small
            from gis_data_platform.settings import validate_globalgazetteer_config
            
            # Clear any existing log messages
            self.log_stream.truncate(0)
            self.log_stream.seek(0)
            
            validate_globalgazetteer_config()
            
            log_contents = self.log_stream.getvalue()
            self.assertIn("GLOBALGAZETTEER_IMPORT_BATCH_SIZE", log_contents)
            self.assertIn("should be between 100 and 10000", log_contents)

    def test_validator_logs_warnings_for_invalid_memory_setting(self):
        """Test validator warns about insufficient memory."""
        with override_settings(GLOBALGAZETTEER_MAX_MEMORY_MB=512):  # Too small
            from gis_data_platform.settings import validate_globalgazetteer_config
            
            # Clear any existing log messages
            self.log_stream.truncate(0)
            self.log_stream.seek(0)
            
            validate_globalgazetteer_config()
            
            log_contents = self.log_stream.getvalue()
            self.assertIn("GLOBALGAZETTEER_MAX_MEMORY_MB", log_contents)
            self.assertIn("should be at least 1024 MB", log_contents)

    def test_validator_logs_warnings_for_invalid_search_tier(self):
        """Test validator warns about invalid search tier."""
        with override_settings(GAZETTEER_DEFAULT_SEARCH_TIER=4):  # Invalid tier
            from gis_data_platform.settings import validate_globalgazetteer_config
            
            # Clear any existing log messages
            self.log_stream.truncate(0)
            self.log_stream.seek(0)
            
            validate_globalgazetteer_config()
            
            log_contents = self.log_stream.getvalue()
            self.assertIn("GAZETTEER_DEFAULT_SEARCH_TIER", log_contents)
            self.assertIn("must be 1, 2, or 3", log_contents)

    def test_validator_logs_configuration_summary(self):
        """Test that validator logs configuration summary on successful validation."""
        # Clear any existing log messages and set to INFO level to capture summary
        self.logger.setLevel(logging.INFO)
        self.log_stream.truncate(0)
        self.log_stream.seek(0)
        
        from gis_data_platform.settings import validate_globalgazetteer_config
        validate_globalgazetteer_config()
        
        log_contents = self.log_stream.getvalue()
        self.assertIn("Global Gazetteer configuration loaded:", log_contents)
        self.assertIn("Import batch size:", log_contents)
        self.assertIn("Max memory:", log_contents)
        self.assertIn("Default search tier:", log_contents)

    def test_cache_ttl_relationship_validation(self):
        """Test that cache TTL relationships are validated."""
        with override_settings(
            GAZETTEER_TIER1_CACHE_TTL=1800,  # 30 minutes
            GAZETTEER_TIER2_CACHE_TTL=3600,  # 1 hour (higher than tier 1, invalid)
        ):
            from gis_data_platform.settings import validate_globalgazetteer_config
            
            # Clear any existing log messages
            self.log_stream.truncate(0)
            self.log_stream.seek(0)
            
            validate_globalgazetteer_config()
            
            log_contents = self.log_stream.getvalue()
            self.assertIn("GAZETTEER_TIER1_CACHE_TTL", log_contents)
            self.assertIn("should be >= GAZETTEER_TIER2_CACHE_TTL", log_contents)