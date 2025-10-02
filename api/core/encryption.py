"""
PII encryption utilities for secure data storage.

This module provides comprehensive encryption functionality for protecting
personally identifiable information (PII) in the database using Fernet
symmetric encryption from the cryptography library.
"""

import base64
import hashlib
import logging
from functools import lru_cache
from typing import Optional

from cryptography.fernet import Fernet, MultiFernet
from django.conf import settings
from django.db import models
from django import forms
from django.core.validators import MaxLengthValidator

logger = logging.getLogger(__name__)


def _dev_fallback_key(key_name: str) -> bytes:
    """
    Generate a deterministic fallback key for development environments.
    
    Args:
        key_name: Name of the encryption key
        
    Returns:
        Deterministic Fernet key as bytes
    """
    hash_input = f"{settings.SECRET_KEY}-{key_name}".encode('utf-8')
    key_hash = hashlib.sha256(hash_input).digest()
    return base64.urlsafe_b64encode(key_hash)


def get_encryption_key(key_name: str = 'PII') -> bytes:
    """
    Retrieve encryption key from Django settings.
    
    Args:
        key_name: Name of the encryption key to retrieve
        
    Returns:
        Encryption key as bytes
        
    Raises:
        ValueError: If key is missing in production environment
    """
    try:
        key_string = settings.ENCRYPTION_KEYS.get(key_name)
        if key_string is None:
            if settings.DEBUG:
                logger.warning(f"Encryption key '{key_name}' is None; using dev fallback")
                return _dev_fallback_key(key_name)
            raise ValueError(f"Encryption key '{key_name}' not configured")
        if isinstance(key_string, str):
            key_string = key_string.strip()
            if not key_string:
                raise ValueError(f"Empty key for '{key_name}'")
        # continue with existing logic
        if key_string == 'dev-insecure-key-change-in-production':
            if not settings.DEBUG:
                raise ValueError(f"Insecure development key used in production for {key_name}")
            logger.warning(f"Using development encryption key for {key_name}. Change in production!")
            # Return a deterministic development key
            return _dev_fallback_key(key_name)
        
        # Handle both string and bytes keys
        if isinstance(key_string, str):
            if len(key_string) == 44:
                # Fernet key is 44 characters when base64 encoded - use directly as ASCII bytes
                return key_string.encode('ascii')
            else:
                raise ValueError(f"Invalid key format for '{key_name}': expected 44-character base64 string")
        return key_string
    except KeyError:
        if settings.DEBUG:
            logger.warning(f"Encryption key '{key_name}' not found. Using deterministic development fallback.")
            return _dev_fallback_key(key_name)
        raise ValueError(f"Encryption key '{key_name}' not configured")


def _get_cipher_cache_key(key_name: str) -> str:
    """
    Generate cache key that includes the resolved encryption key bytes
    to ensure cache invalidation when keys change, including SECRET_KEY changes
    that affect dev sentinel keys.
    
    Args:
        key_name: Name of the encryption key
        
    Returns:
        Cache key string
    """
    try:
        key_bytes = get_encryption_key(key_name)
        return f"{key_name}:{hashlib.sha256(key_bytes).hexdigest()}"
    except Exception:
        return key_name


@lru_cache(maxsize=10)
def _get_cipher_cached(cache_key: str, key_name: str):
    """
    Internal cached cipher implementation.
    
    Args:
        cache_key: Cache key that includes key value hash
        key_name: Name of the encryption key(s) to use
        
    Returns:
        Fernet or MultiFernet cipher instance
    """
    try:
        key_string = settings.ENCRYPTION_KEYS[key_name]
        # Handle None values before calling .strip()
        if not key_string:
            # If falsy, obtain a normalized key via get_encryption_key
            key = get_encryption_key(key_name)
            return Fernet(key)
        
        # Normalize whitespace to prevent invalid key errors
        key_string = key_string.strip()
        
        # Handle multiple keys for rotation (comma-separated)
        if isinstance(key_string, str) and ',' in key_string:
            key_list = [k.strip() for k in key_string.split(',') if k.strip()]
            keys = []
            for k in key_list:
                if k == 'dev-insecure-key-change-in-production':
                    if not settings.DEBUG:
                        raise ValueError(f"Insecure development key used in production for {key_name}")
                    logger.warning(f"Using development encryption key in rotation list for {key_name}")
                    keys.append(_dev_fallback_key(key_name))
                else:
                    if len(k) == 44:
                        # Use key directly as ASCII bytes, not base64 decoded
                        keys.append(k.encode('ascii'))
                    else:
                        raise ValueError(f"Invalid key format in rotation list for '{key_name}': expected 44-character base64 string")
            
            if len(keys) == 1:
                return Fernet(keys[0])
            else:
                return MultiFernet([Fernet(k) for k in keys])
        else:
            # Single key - use existing logic
            key = get_encryption_key(key_name)
            return Fernet(key)
    except KeyError:
        # Fallback to single key logic
        key = get_encryption_key(key_name)
        return Fernet(key)


def get_cipher(key_name: str = 'PII'):
    """
    Get a cached Fernet or MultiFernet cipher instance for the specified key.
    
    Supports key rotation by accepting multiple keys as a comma-separated list.
    The first key is used for encryption, all keys are tried for decryption.
    
    Args:
        key_name: Name of the encryption key(s) to use
        
    Returns:
        Fernet or MultiFernet cipher instance
    """
    cache_key = _get_cipher_cache_key(key_name)
    return _get_cipher_cached(cache_key, key_name)


def refresh_ciphers():
    """
    Clear cipher cache to force reload of encryption keys.
    
    Call this function after updating ENCRYPTION_KEYS to ensure
    the new keys are used immediately.
    """
    _get_cipher_cached.cache_clear()


def encrypt_value(plaintext: Optional[str], key_name: str = 'PII') -> Optional[str]:
    """
    Encrypt a string value for database storage.
    
    Args:
        plaintext: The string to encrypt
        key_name: Name of the encryption key to use
        
    Returns:
        Fernet token as string, or None if input was None
    """
    if plaintext is None:
        return None
    
    if plaintext == '':
        return ''  # Don't encrypt empty strings
    
    try:
        cipher = get_cipher(key_name)
        encrypted_bytes = cipher.encrypt(plaintext.encode('utf-8'))
        return encrypted_bytes.decode('ascii')  # Fernet tokens are already base64 encoded
    except Exception as e:
        logger.error(f"Encryption failed for key {key_name}: {type(e).__name__}")
        raise


def decrypt_value(ciphertext: Optional[str], key_name: str = 'PII') -> Optional[str]:
    """
    Decrypt a string value from database storage with backward compatibility.
    
    Args:
        ciphertext: The Fernet token string to decrypt
        key_name: Name of the encryption key to use
        
    Returns:
        Decrypted plaintext string, or None if input was None
    """
    if ciphertext is None:
        return None
    
    if ciphertext == '':
        return ''  # Empty strings are not encrypted
    
    try:
        cipher = get_cipher(key_name)
        decrypted_bytes = cipher.decrypt(ciphertext.encode('ascii'))
        return decrypted_bytes.decode('utf-8')
    except Exception as e:
        logger.error(f"Decryption failed for key {key_name}: {type(e).__name__}")
        
        # Handle failure based on configured strategy
        fail_strategy = getattr(settings, 'ENCRYPTION_FAIL_STRATEGY', 'return_cipher')
        if fail_strategy == 'raise':
            raise
        elif fail_strategy == 'return_none':
            return None
        else:  # fail_strategy == 'return_cipher' or any other value
            # Return the ciphertext as-is to avoid data loss
            return ciphertext


class EncryptedCharField(models.TextField):
    """
    A Django field that automatically encrypts data before storing in database
    and decrypts when loading from database.
    
    This extends TextField (not CharField) to accommodate the expansion
    of encrypted data, which is longer than the original plaintext.
    """
    
    description = "A field that encrypts data before database storage"
    
    def __init__(self, key_name: str = 'PII', *args, **kwargs):
        """
        Initialize the encrypted field.
        
        Args:
            key_name: Name of the encryption key to use
        """
        self.key_name = key_name
        
        # Add MaxLengthValidator if max_length is specified
        max_length = kwargs.get('max_length')
        if max_length is not None:
            validators = list(kwargs.get('validators', []))
            validators.append(MaxLengthValidator(max_length))
            kwargs['validators'] = validators
        
        super().__init__(*args, **kwargs)
    
    def get_prep_value(self, value):
        """
        Encrypt the value before saving to database.
        
        Uses heuristic check first for performance, with fallback to actual
        decryption for strict validation when needed.
        
        Args:
            value: The plaintext value to encrypt
            
        Returns:
            Encrypted value ready for database storage
        """
        if value is None:
            return value
        
        # Handle migration scenarios where value might already be encrypted
        if isinstance(value, str) and self._looks_encrypted(value, strict_mode=True):
            return value
        
        # Handle bytes by decoding with UTF-8, fall back to str() for other types
        if isinstance(value, bytes):
            value_str = value.decode('utf-8')
        else:
            value_str = str(value)
        
        return encrypt_value(value_str, self.key_name)
    
    def from_db_value(self, value, expression, connection):
        """
        Decrypt the value when loading from database.
        
        Args:
            value: The encrypted value from database
            expression: Query expression (unused)
            connection: Database connection (unused)
            
        Returns:
            Decrypted plaintext value
        """
        if value is None:
            return value
        
        return decrypt_value(value, self.key_name)
    
    def to_python(self, value):
        """
        Convert the value to Python type (for forms and validation).
        
        Args:
            value: The value to convert
            
        Returns:
            Python string value
        """
        if value is None:
            return value
        
        # If it looks encrypted, decrypt it
        if isinstance(value, str) and self._looks_encrypted(value):
            return decrypt_value(value, self.key_name)
        
        # Otherwise, return as-is (handles form input, etc.)
        return str(value)
    
    def _looks_encrypted(self, value: str, strict_mode: bool = None) -> bool:
        """
        Heuristic to determine if a value appears to be encrypted.
        
        Args:
            value: String value to check
            strict_mode: Enable strict detection mode (attempt decryption)
                        If None, uses ENABLE_STRICT_ENCRYPTED_DETECTION setting
            
        Returns:
            True if value appears to be encrypted
        """
        if not value or len(value) < 10:
            return False
        
        # Check for Fernet token prefix to reduce false positives
        if value.startswith('gAAAAA'):
            # If strict mode is enabled, verify by attempting decryption
            if strict_mode is None:
                strict_mode = getattr(settings, 'ENABLE_STRICT_ENCRYPTED_DETECTION', False)
            
            if strict_mode:
                try:
                    # Attempt decryption to verify if it's actually encrypted
                    cipher = get_cipher(self.key_name)
                    cipher.decrypt(value.encode('ascii'))
                    return True  # Decryption succeeded, it was encrypted
                except Exception:
                    # Decryption failed, not actually encrypted despite gAAAAA prefix
                    return False
            
            # Non-strict mode: trust the prefix heuristic
            try:
                # Try to decode as base64 - encrypted values should be valid base64
                decoded = base64.urlsafe_b64decode(value.encode('ascii'))
                # Fernet tokens have a specific structure and minimum length
                return len(decoded) >= 57  # Minimum Fernet token length
            except Exception:
                return False
        else:
            # No gAAAAA prefix - not a Fernet token
            return False
    
    def deconstruct(self):
        """
        Return details for migrations.
        
        Returns:
            Tuple of (name, path, args, kwargs) for field reconstruction
        """
        name, path, args, kwargs = super().deconstruct()
        if self.key_name != 'PII':
            kwargs['key_name'] = self.key_name
        return name, path, args, kwargs
    
    def formfield(self, **kwargs):
        """
        Return a CharField for forms to enforce max_length validation.
        
        Since EncryptedCharField extends TextField, it lacks CharField validation
        semantics for forms and admin. This override ensures proper form validation
        by returning a CharField with max_length enforcement.
        
        Args:
            **kwargs: Additional form field arguments
            
        Returns:
            forms.CharField instance with proper max_length validation
        """
        defaults = {
            'form_class': forms.CharField,
        }
        
        # Honor max_length if set on the model field
        if hasattr(self, 'max_length') and self.max_length is not None:
            defaults['max_length'] = self.max_length
        
        defaults.update(kwargs)
        return super().formfield(**defaults)