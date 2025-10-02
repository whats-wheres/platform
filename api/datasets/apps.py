from django.apps import AppConfig

class DatasetsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'datasets'
<<<<<<< HEAD
=======
    
    def ready(self):
        """Initialize custom managers after all models are loaded."""
        try:
            from .models.gazetteer_extensions import GazetteerManager, CachedGazetteerManager
            from .datasets_models import GlobalGazetteer
            
            # Assign custom managers
            GlobalGazetteer.add_to_class('gazetteer_objects', GazetteerManager())
            GlobalGazetteer.add_to_class('cached_objects', CachedGazetteerManager())
            
        except ImportError:
            # Fallback if extensions not available
            pass
>>>>>>> origin/main
