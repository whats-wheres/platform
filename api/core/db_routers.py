"""
Database routing classes for multi-database architecture.

This module provides database routing functionality to direct Django models
to the appropriate databases based on their app labels. The routing system
supports the default platform database.
"""

import logging

logger = logging.getLogger(__name__)

# All apps go to the default (platform) database


class MultiDBRouter:
    """
    A router to control all database operations on models for different apps.
    
    This router directs all app models to the 'default' (platform) database.
    """
    
    
    def db_for_read(self, model, **hints):
        """
        Suggest the database to read from for objects of type model.
        All models use the default database.
        """
        return None  # Use default database
    
    def db_for_write(self, model, **hints):
        """
        Suggest the database to write to for objects of type model.
        All models use the default database.
        """
        return None  # Use default database
    
    def allow_relation(self, obj1, obj2, **hints):
        """
        Return True if a relation between obj1 and obj2 should be allowed.
        All relations are allowed since all models use the same database.
        """
        return True
    
    def allow_migrate(self, db, app_label, model_name=None, **hints):
        """
        Determine if the migration should be run on the given database.
        All migrations run on the default database.
        """
        return db == 'default'