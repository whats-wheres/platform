from django.apps import AppConfig


class SemanticSearchConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'semantic_search'
    verbose_name = 'Semantic Search'
    
    def ready(self):
        """Initialize semantic search components when Django starts"""
        # Import signal handlers if any
        try:
            from . import signals
        except ImportError:
            pass
