"""
Tests for encryption utilities and database routing functionality.

This module contains comprehensive tests for the multi-database architecture
components including PII encryption utilities and database routing logic.
"""

import base64
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.test import TestCase, SimpleTestCase, override_settings
from django.db import models
from django.conf import settings

from .encryption import (
    get_encryption_key, get_cipher, encrypt_value, decrypt_value, EncryptedCharField, refresh_ciphers
)
from .db_routers import MultiDBRouter


class MockModel:
    """Mock model for testing database routing."""
    
    def __init__(self, app_label):
        self._meta = type('Meta', (), {'app_label': app_label})()


class EncryptionUtilsTests(SimpleTestCase):
    """Test cases for encryption utility functions."""
    
    def setUp(self):
        """Set up test encryption keys."""
        self.test_key = Fernet.generate_key()
        self.test_settings = {
            'ENCRYPTION_KEYS': {
                'PII': self.test_key.decode(),
                'TEST': 'dev-insecure-key-change-in-production'
            },
            'DEBUG': True
        }
    
    def test_get_encryption_key_success(self):
        """Test successful encryption key retrieval and Fernet construction."""
        valid_key = Fernet.generate_key().decode()
        with override_settings(ENCRYPTION_KEYS={'PII': valid_key}):
            key = get_encryption_key('PII')
            self.assertIsInstance(key, bytes)
            self.assertEqual(len(valid_key), 44)  # Fernet key is 44 chars when base64 encoded
            
            # Test that Fernet can be constructed from the key
            cipher = Fernet(key)
            
            # Test encrypt/decrypt round-trip
            test_data = "test encryption data"
            encrypted = cipher.encrypt(test_data.encode('utf-8'))
            decrypted = cipher.decrypt(encrypted).decode('utf-8')
            self.assertEqual(test_data, decrypted)
    
    @override_settings(ENCRYPTION_KEYS={}, DEBUG=True, SECRET_KEY='test-secret-key')
    def test_get_encryption_key_missing_debug(self):
        """Test encryption key retrieval in debug mode with missing key."""
        # Should generate a fallback key in debug mode
        key = get_encryption_key('MISSING')
        self.assertIsInstance(key, bytes)
        self.assertEqual(len(key), 44)  # base64 encoded key length
    
    @override_settings(ENCRYPTION_KEYS={}, DEBUG=False)
    def test_get_encryption_key_missing_production(self):
        """Test encryption key retrieval in production with missing key."""
        with self.assertRaises(ValueError):
            get_encryption_key('MISSING')
    
    @override_settings(ENCRYPTION_KEYS={'PII': None}, DEBUG=True, SECRET_KEY='test-secret-key')
    def test_get_encryption_key_none_debug(self):
        """Test encryption key retrieval in debug mode with None key."""
        # Should generate a fallback key in debug mode
        key = get_encryption_key('PII')
        self.assertIsInstance(key, bytes)
        self.assertEqual(len(key), 44)  # base64 encoded key length
    
    @override_settings(ENCRYPTION_KEYS={'PII': None}, DEBUG=False)
    def test_get_encryption_key_none_production(self):
        """Test encryption key retrieval in production with None key."""
        with self.assertRaises(ValueError) as cm:
            get_encryption_key('PII')
        self.assertIn("not configured", str(cm.exception))
    
    @override_settings(ENCRYPTION_KEYS={'PII': ''}, DEBUG=False)
    def test_get_encryption_key_empty_production(self):
        """Test encryption key retrieval with empty string key."""
        with self.assertRaises(ValueError) as cm:
            get_encryption_key('PII')
        self.assertIn("Empty key", str(cm.exception))
    
    @override_settings(ENCRYPTION_KEYS={'PII': 'dev-insecure-key-change-in-production'}, DEBUG=False)
    def test_get_encryption_key_insecure_production(self):
        """Test error when using insecure key in production."""
        with self.assertRaises(ValueError):
            get_encryption_key('PII')
    
    def test_encrypt_decrypt_roundtrip(self):
        """Test encryption and decryption round trip."""
        with override_settings(**self.test_settings):
            original = "Sensitive PII data"
            encrypted = encrypt_value(original, 'PII')
            decrypted = decrypt_value(encrypted, 'PII')
            
            self.assertNotEqual(original, encrypted)
            self.assertEqual(original, decrypted)
    
    def test_encrypt_decrypt_none_values(self):
        """Test handling of None values."""
        with override_settings(**self.test_settings):
            self.assertIsNone(encrypt_value(None))
            self.assertIsNone(decrypt_value(None))
    
    def test_encrypt_decrypt_empty_string(self):
        """Test handling of empty strings."""
        with override_settings(**self.test_settings):
            self.assertEqual(encrypt_value(""), "")
            self.assertEqual(decrypt_value(""), "")
    
    def test_decrypt_invalid_ciphertext(self):
        """Test handling of invalid ciphertext."""
        with override_settings(**self.test_settings):
            invalid_cipher = "invalid-base64-data"
            # Should return the original value on decryption failure
            result = decrypt_value(invalid_cipher, 'PII')
            self.assertEqual(result, invalid_cipher)
    
    def test_key_rotation(self):
        """Test that key rotation works correctly with multiple keys."""
        # Generate two test keys
        key1 = Fernet.generate_key().decode()
        key2 = Fernet.generate_key().decode()
        
        # Set up rotation with two keys (comma-separated)
        rotation_keys = f"{key1},{key2}"
        
        with override_settings(ENCRYPTION_KEYS={'PII': rotation_keys}, DEBUG=True):
            # Test that encryption/decryption still round-trip with rotation
            test_data = "test rotation data"
            encrypted = encrypt_value(test_data, 'PII')
            decrypted = decrypt_value(encrypted, 'PII')
            
            self.assertNotEqual(test_data, encrypted)
            self.assertEqual(test_data, decrypted)

    def test_decryption_fail_strategies(self):
        """Test different decryption failure handling strategies."""
        with override_settings(**self.test_settings):
            invalid_cipher = "invalid-base64-data"
            
            # Test 'return_cipher' strategy (default)
            with override_settings(ENCRYPTION_FAIL_STRATEGY='return_cipher'):
                result = decrypt_value(invalid_cipher, 'PII')
                self.assertEqual(result, invalid_cipher)
            
            # Test 'return_none' strategy
            with override_settings(ENCRYPTION_FAIL_STRATEGY='return_none'):
                result = decrypt_value(invalid_cipher, 'PII')
                self.assertIsNone(result)
            
            # Test 'raise' strategy
            with override_settings(ENCRYPTION_FAIL_STRATEGY='raise'):
                with self.assertRaises(Exception):
                    decrypt_value(invalid_cipher, 'PII')

    def test_cipher_cache_refresh(self):
        """Test that cipher cache refresh works correctly with key updates."""
        # Generate two different keys
        key_a = Fernet.generate_key().decode()
        key_b = Fernet.generate_key().decode()
        
        # Start with key A
        with override_settings(ENCRYPTION_KEYS={'TEST_KEY': key_a}, DEBUG=True):
            test_data = "cache refresh test"
            
            # Encrypt data with key A
            encrypted_with_a = encrypt_value(test_data, 'TEST_KEY')
            
            # Verify it decrypts correctly with key A
            decrypted_a = decrypt_value(encrypted_with_a, 'TEST_KEY')
            self.assertEqual(test_data, decrypted_a)
            
            # Now simulate key rotation by changing settings to include both keys
            rotation_keys = f"{key_b},{key_a}"  # B is new primary, A is for old data
            
            # Update settings and refresh cache
            with override_settings(ENCRYPTION_KEYS={'TEST_KEY': rotation_keys}, DEBUG=True):
                refresh_ciphers()
                
                # New encryptions should use key B (first in rotation)
                encrypted_with_b = encrypt_value(test_data, 'TEST_KEY')
                
                # Both old and new ciphertext should decrypt correctly
                decrypted_old = decrypt_value(encrypted_with_a, 'TEST_KEY')
                decrypted_new = decrypt_value(encrypted_with_b, 'TEST_KEY')
                
                self.assertEqual(test_data, decrypted_old)  # Old data still works
                self.assertEqual(test_data, decrypted_new)  # New data works
                
                # The encrypted values should be different (different keys used)
                self.assertNotEqual(encrypted_with_a, encrypted_with_b)


class EncryptedCharFieldTests(SimpleTestCase):
    """Test cases for EncryptedCharField."""
    
    def setUp(self):
        """Set up test field and settings."""
        self.test_key = Fernet.generate_key()
        self.test_settings = {
            'ENCRYPTION_KEYS': {'PII': self.test_key.decode()},
            'DEBUG': True
        }
        self.field = EncryptedCharField(key_name='PII')
    
    def test_field_initialization(self):
        """Test field initialization with custom key name."""
        field = EncryptedCharField(key_name='CUSTOM')
        self.assertEqual(field.key_name, 'CUSTOM')
        
        default_field = EncryptedCharField()
        self.assertEqual(default_field.key_name, 'PII')
    
    def test_get_prep_value(self):
        """Test value preparation for database storage."""
        with override_settings(**self.test_settings):
            original = "test data"
            prepared = self.field.get_prep_value(original)
            
            self.assertNotEqual(original, prepared)
            self.assertIsInstance(prepared, str)
            
            # Should handle None values
            self.assertIsNone(self.field.get_prep_value(None))
    
    def test_from_db_value(self):
        """Test value conversion from database."""
        with override_settings(**self.test_settings):
            original = "test data"
            encrypted = encrypt_value(original, 'PII')
            
            result = self.field.from_db_value(encrypted, None, None)
            self.assertEqual(result, original)
            
            # Should handle None values
            self.assertIsNone(self.field.from_db_value(None, None, None))
    
    def test_to_python(self):
        """Test value conversion to Python type."""
        with override_settings(**self.test_settings):
            # Test with plain string (form input)
            plain = "form input"
            result = self.field.to_python(plain)
            self.assertEqual(result, plain)
            
            # Test with encrypted string
            original = "encrypted data"
            encrypted = encrypt_value(original, 'PII')
            result = self.field.to_python(encrypted)
            self.assertEqual(result, original)
            
            # Should handle None values
            self.assertIsNone(self.field.to_python(None))
    
    def test_looks_encrypted_heuristic(self):
        """Test the heuristic for detecting encrypted values."""
        with override_settings(**self.test_settings):
            # Plain text should not look encrypted
            self.assertFalse(self.field._looks_encrypted("plain text"))
            
            # Empty strings should not look encrypted
            self.assertFalse(self.field._looks_encrypted(""))
            
            # Short strings should not look encrypted
            self.assertFalse(self.field._looks_encrypted("short"))
            
            # Actually encrypted data should look encrypted
            encrypted = encrypt_value("test data", 'PII')
            self.assertTrue(self.field._looks_encrypted(encrypted))
    
    def test_looks_encrypted_strict_mode(self):
        """Test strict mode detection with gAAAAA prefix that isn't actually encrypted."""
        with override_settings(**self.test_settings):
            # Create a base64-valid, ≥57-byte-decoding fake token
            fake_encrypted = 'gAAAAA' + 'A' * 86
            
            # Non-strict mode: should return True based on heuristic
            with override_settings(ENABLE_STRICT_ENCRYPTED_DETECTION=False):
                # This should return True in non-strict mode (heuristic-based)
                result = self.field._looks_encrypted(fake_encrypted, strict_mode=False)
                self.assertTrue(result)  # Heuristic thinks it's encrypted
            
            # Strict mode: should return False because decryption fails
            with override_settings(ENABLE_STRICT_ENCRYPTED_DETECTION=True):
                result = self.field._looks_encrypted(fake_encrypted, strict_mode=True)
                self.assertFalse(result)  # Strict mode detects it's not actually encrypted
            
            # Test with actually encrypted data in strict mode
            real_encrypted = encrypt_value("test data", 'PII')
            with override_settings(ENABLE_STRICT_ENCRYPTED_DETECTION=True):
                result = self.field._looks_encrypted(real_encrypted, strict_mode=True)
                self.assertTrue(result)  # Should correctly identify as encrypted
    
    def test_deconstruct(self):
        """Test field deconstruction for migrations."""
        # Test default key name
        default_field = EncryptedCharField()
        name, path, args, kwargs = default_field.deconstruct()
        self.assertNotIn('key_name', kwargs)
        
        # Test custom key name
        custom_field = EncryptedCharField(key_name='CUSTOM')
        name, path, args, kwargs = custom_field.deconstruct()
        self.assertEqual(kwargs['key_name'], 'CUSTOM')


class DatabaseRouterTests(SimpleTestCase):
    """Test cases for multi-database routing."""
    
    def setUp(self):
        """Set up router and mock models."""
        self.router = MultiDBRouter()
        self.users_model = MockModel('users')
        self.billing_model = MockModel('billing')
        self.platform_model = MockModel('datasets')
        self.auth_model = MockModel('auth')
    
    def test_db_for_read_users(self):
        """Test routing users app models to default database."""
        result = self.router.db_for_read(self.users_model)
        self.assertIsNone(result)  # Users app now uses default database
    
    def test_db_for_read_billing(self):
        """Test routing billing app models to billing database."""
        result = self.router.db_for_read(self.billing_model)
        self.assertEqual(result, 'billing')
    
    def test_db_for_read_platform(self):
        """Test routing platform app models returns None for default behavior."""
        result = self.router.db_for_read(self.platform_model)
        self.assertIsNone(result)
    
    def test_db_for_read_auth(self):
        """Test routing auth app models returns None for default behavior."""
        result = self.router.db_for_read(self.auth_model)
        self.assertIsNone(result)
    
    def test_db_for_write_users(self):
        """Test routing users app writes to default database."""
        result = self.router.db_for_write(self.users_model)
        self.assertIsNone(result)  # Users app now uses default database
    
    def test_db_for_write_billing(self):
        """Test routing billing app writes to billing database."""
        result = self.router.db_for_write(self.billing_model)
        self.assertEqual(result, 'billing')
    
    def test_db_for_write_platform(self):
        """Test routing platform app writes returns None for default behavior."""
        result = self.router.db_for_write(self.platform_model)
        self.assertIsNone(result)
    
    def test_allow_relation(self):
        """Test that all cross-database relations are allowed."""
        # Mock objects for relation testing
        obj1 = type('TestObj1', (), {})()
        obj2 = type('TestObj2', (), {})()
        
        result = self.router.allow_relation(obj1, obj2)
        self.assertTrue(result)
    
    def test_allow_migrate_users_app(self):
        """Test migration control for users app."""
        # Users app should now migrate on default database
        self.assertTrue(self.router.allow_migrate('default', 'users'))
        self.assertFalse(self.router.allow_migrate('billing', 'users'))
    
    def test_allow_migrate_billing_app(self):
        """Test migration control for billing app."""
        # Billing app should only migrate on billing database
        self.assertTrue(self.router.allow_migrate('billing', 'billing'))
        self.assertFalse(self.router.allow_migrate('default', 'billing'))
        self.assertFalse(self.router.allow_migrate('users', 'billing'))
    
    def test_allow_migrate_platform_apps(self):
        """Test migration control for platform apps."""
        # Platform apps (including users) should only migrate on default database
        for app_label in ['datasets', 'search', 'auth', 'contenttypes', 'admin', 'sessions', 'users']:
            self.assertTrue(self.router.allow_migrate('default', app_label))
            self.assertFalse(self.router.allow_migrate('billing', app_label))

    def test_hinted_routing_for_target_apps(self):
        """Test that hinted routing works for target apps (billing only)."""
        # Create fake state and instance for hints
        class FakeState:
            db = 'billing'
        
        class FakeInstance:
            _state = FakeState()
        
        fake_instance = FakeInstance()
        
        # Test hinted routing for billing app (target app) 
        result = self.router.db_for_write(self.billing_model, instance=fake_instance)
        self.assertEqual(result, 'billing')  # Should use expected billing DB
        
        result = self.router.db_for_read(self.billing_model, instance=fake_instance)
        self.assertEqual(result, 'billing')  # Should use expected billing DB
        
        # Test that users app (no longer target app) ignores hints
        result = self.router.db_for_write(self.users_model, instance=fake_instance)
        self.assertIsNone(result)  # Should ignore hint and use default routing
        
        result = self.router.db_for_read(self.users_model, instance=fake_instance)
        self.assertIsNone(result)  # Should ignore hint and use default routing

    def test_hinted_routing_ignored_for_non_target_apps(self):
        """Test that hints are ignored for non-target apps (platform and users apps)."""
        # Create fake state and instance for hints
        class FakeState:
            db = 'billing'
        
        class FakeInstance:
            _state = FakeState()
        
        fake_instance = FakeInstance()
        
        # Test that platform apps ignore hints for security
        result = self.router.db_for_write(self.platform_model, instance=fake_instance)
        self.assertIsNone(result)  # Should ignore hint and use default routing
        
        result = self.router.db_for_read(self.platform_model, instance=fake_instance)
        self.assertIsNone(result)  # Should ignore hint and use default routing
        
        result = self.router.db_for_write(self.auth_model, instance=fake_instance)
        self.assertIsNone(result)  # Should ignore hint and use default routing
        
        # Test that users app also ignores hints (no longer a target app)
        result = self.router.db_for_write(self.users_model, instance=fake_instance)
        self.assertIsNone(result)  # Should ignore hint and use default routing

    def test_billing_hints_ignored_for_non_billing_apps(self):
        """Test that providing billing instance hints does not affect routing of non-billing models."""
        # Create fake billing instance with state pointing to billing database
        class FakeBillingState:
            db = 'billing'
        
        class FakeBillingInstance:
            _state = FakeBillingState()
            
            # Mock the _meta attribute for billing app
            class _BillingMeta:
                app_label = 'billing'
            _meta = _BillingMeta()
        
        fake_billing_instance = FakeBillingInstance()
        
        # Test that datasets model (non-billing) ignores the billing hint
        result = self.router.db_for_read(self.platform_model, instance=fake_billing_instance)
        self.assertIsNone(result)  # Should ignore billing hint and use default routing
        
        result = self.router.db_for_write(self.platform_model, instance=fake_billing_instance)  
        self.assertIsNone(result)  # Should ignore billing hint and use default routing
        
        # Test that users model (non-billing) ignores the billing hint
        result = self.router.db_for_read(self.users_model, instance=fake_billing_instance)
        self.assertIsNone(result)  # Should ignore billing hint and use default routing
        
        result = self.router.db_for_write(self.users_model, instance=fake_billing_instance)
        self.assertIsNone(result)  # Should ignore billing hint and use default routing
        
        # Test that auth model (non-billing) ignores the billing hint
        result = self.router.db_for_read(self.auth_model, instance=fake_billing_instance)
        self.assertIsNone(result)  # Should ignore billing hint and use default routing
        
        # Verify that billing models still respect the hint (sanity check)
        result = self.router.db_for_read(self.billing_model, instance=fake_billing_instance)
        self.assertEqual(result, 'billing')  # Should use the billing DB via hint

    def test_orm_using_clause_routing(self):
        """Test routing with ORM using() clause instead of non-standard hints."""
        # Note: This test verifies normal routing behavior since Django's using() 
        # method doesn't pass hints to the router - it directly specifies the database
        
        # Test that models route to their expected databases normally
        result = self.router.db_for_write(self.users_model)
        self.assertIsNone(result)  # Users models now use default DB
        
        result = self.router.db_for_read(self.billing_model) 
        self.assertEqual(result, 'billing')  # Billing models go to billing DB
        
        # Test that non-target apps use default routing
        result = self.router.db_for_write(self.platform_model)
        self.assertIsNone(result)  # Platform models use default DB


class DatabasePersistenceTests(TestCase):
    """Test cases for database persistence of encrypted data."""
    
    @override_settings(
        DATABASES={
            'default': {
                'ENGINE': 'django.db.backends.sqlite3',
                'NAME': ':memory:',
            }
        },
        ENCRYPTION_KEYS={'PII': Fernet.generate_key().decode()},
        DEBUG=True
    )
    def test_ciphertext_stored_not_plaintext(self):
        """Test that encrypted data is stored as ciphertext, not plaintext."""
        from django.db import connection
        
        # Create a temporary test model with EncryptedCharField
        class TestModel(models.Model):
            name = models.CharField(max_length=100)
            encrypted_field = EncryptedCharField(key_name='PII')
            
            class Meta:
                app_label = 'core'
        
        # Create table dynamically
        with connection.schema_editor() as schema_editor:
            schema_editor.create_model(TestModel)
        
        # Test data
        plaintext_value = "Sensitive PII data"
        
        # Create and save instance
        instance = TestModel(name="test", encrypted_field=plaintext_value)
        instance.save()
        
        # Verify the instance retrieves correctly
        retrieved = TestModel.objects.get(name="test")
        self.assertEqual(retrieved.encrypted_field, plaintext_value)
        
        # Check raw database storage via cursor
        with connection.cursor() as cursor:
            # Use vendor-aware placeholder for SQL parameters
            param = '%s' if connection.vendor == 'postgresql' else '?'
            cursor.execute(f"SELECT encrypted_field FROM core_testmodel WHERE name = {param}", ["test"])
            raw_value = cursor.fetchone()[0]
        
        # Verify stored value is different from plaintext (encrypted)
        self.assertNotEqual(raw_value, plaintext_value)
        self.assertIsInstance(raw_value, str)
        self.assertGreater(len(raw_value), len(plaintext_value))  # Encrypted data is longer


class DatabaseConfigurationTests(SimpleTestCase):
    """Test cases for database configuration loading."""
    
    def test_database_settings_structure(self):
        """Test that database settings have correct structure."""
        # Check that both databases are configured (users database removed)
        self.assertIn('default', settings.DATABASES)
        self.assertIn('billing', settings.DATABASES)
        # Users database should no longer be configured
        self.assertNotIn('users', settings.DATABASES)
        
        # Check database engines - default must be PostGIS, billing can be overridden
        allowed_engines = {'django.contrib.gis.db.backends.postgis', 'django.db.backends.postgresql'}
        for alias, db_config in settings.DATABASES.items():
            if alias == 'default':
                # Platform database must use PostGIS for spatial features
                self.assertEqual(db_config['ENGINE'], 'django.contrib.gis.db.backends.postgis')
            else:
                # Billing database can use either PostGIS or regular PostgreSQL
                self.assertIn(db_config['ENGINE'], allowed_engines)
    
    def test_database_routers_configured(self):
        """Test that database routers are configured."""
        self.assertIn('api.core.db_routers.MultiDBRouter', settings.DATABASE_ROUTERS)
    
    def test_encryption_keys_configured(self):
        """Test that encryption keys are configured."""
        self.assertIn('ENCRYPTION_KEYS', dir(settings))
        self.assertIn('PII', settings.ENCRYPTION_KEYS)