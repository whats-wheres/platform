"""
Custom database managers for user models.

These managers provide enhanced error handling, logging, and convenient methods
for common operations across user models. Database routing is handled by Django's
routing system (no longer hardcoded to users database).
"""

import logging
from django.db import models
from django.contrib.auth.models import User
from django.db import transaction, DatabaseError
from django.utils import timezone
import uuid

logger = logging.getLogger(__name__)


class BaseUserManager(models.Manager):
    """
    Base manager for user-related models with error handling and logging.
    Uses default database routing (no longer hardcoded to users database).
    """
    
    def get_queryset(self):
        """Override to provide enhanced logging and error handling."""
        queryset = super().get_queryset()
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f"Query for {self.model.__name__} using default database routing")
        return queryset
    
    def using_db(self, db_alias):
        """Explicitly specify database for operations."""
        return super().get_queryset().using(db_alias)
    
    def create(self, **kwargs):
        """Override create with enhanced error handling."""
        try:
            return super().create(**kwargs)
        except DatabaseError as e:
            logger.error(f"Database error creating {self.model.__name__}: {e}")
            raise
    
    def bulk_create(self, objs, **kwargs):
        """Override bulk_create with enhanced error handling."""
        try:
            return super().bulk_create(objs, **kwargs)
        except DatabaseError as e:
            logger.error(f"Database error bulk creating {self.model.__name__}: {e}")
            raise


# Phase 3 managers removed as they are not used in the current architecture
# These managers were designed for the abandoned Phase 3 multi-schema approach
# and are not compatible with the current Supabase migration strategy.
# If needed in the future, they can be restored from git history.

# Compatibility alias for renamed manager to avoid downstream breakage
UsersDBManager = BaseUserManager