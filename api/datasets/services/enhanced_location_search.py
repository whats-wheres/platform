"""
Enhanced Location Search Service - Advanced location-based dataset search functionality

This service extends the basic LocationSearchService with advanced capabilities that fully
leverage the normalized schema and GlobalGazetteer integration, while maintaining backward
compatibility with the existing API.
"""

import logging
from typing import Dict, List, Optional, Any, Tuple
from django.contrib.gis.geos import Point, GEOSGeometry
from django.contrib.gis.measure import D
from django.db.models import QuerySet, Q, Count, Avg, Max
from django.contrib.postgres.search import SearchRank, SearchQuery
from django.core.cache import cache
from django.utils import timezone
from decimal import Decimal
from collections import defaultdict

from .location_search import LocationSearchService
from ..utils.auto_classification import GeographicFeatureAnalyzer
from ..utils.search_helpers import (
    apply_spatial_filter, perform_text_search, generate_facets,
    apply_metric_dwithin, search_by_classifications
)
from ..models.normalized_schema import Dataset, Classification, Country
from ..datasets_models import GlobalGazetteer

logger = logging.getLogger(__name__)


class EnhancedLocationSearchService(LocationSearchService):
    """
    Enhanced location search service that fully leverages the normalized schema
    and GlobalGazetteer integration while maintaining backward compatibility.
    """
    
    def __init__(self, **kwargs):
        """
        Initialize Enhanced Location Search Service with additional capabilities.
        """
        super().__init__(**kwargs)
        self.feature_analyzer = GeographicFeatureAnalyzer()
        self.cache_timeout = 300  # 5 minutes default cache
        
        logger.info("Initialized EnhancedLocationSearchService with advanced capabilities")
    
    def search_with_text_ranking(self, 
                                text_query: str,
                                location_context: Optional[Dict[str, Any]] = None,
                                classification_boost: bool = True,
                                **filters) -> QuerySet:
        """
        Advanced text search that combines search_vector with location and classification context.
        
        Args:
            text_query: Text to search for
            location_context: Optional location context for geographic boosting
            classification_boost: Whether to boost results based on classification relevance
            **filters: Additional filters to apply
            
        Returns:
            QuerySet with enhanced relevance ranking
        """
        if not text_query or not text_query.strip():
            return Dataset.objects.public().with_related()
        
        try:
            # Start with basic text search
            queryset = super().search_with_text_ranking(text_query.strip(), **filters)
            
            # Apply location-based boosting if location context provided
            if location_context and 'lat' in location_context and 'lon' in location_context:
                point = self._create_spatial_point(location_context['lat'], location_context['lon'])
                
                # Add proximity scoring - closer datasets get higher scores
                if 'buffer_km' in location_context:
                    buffer_km = location_context['buffer_km']
                    # Apply spatial filter and add distance-based ranking
                    queryset = apply_spatial_filter(queryset, point, buffer_km)
                    
                    # Add distance annotation for ranking (requires complex raw SQL or custom function)
                    # For now, prioritize spatially filtered results
                    logger.debug(f"Applied location context boost with {buffer_km}km buffer")
            
            # Apply classification-based boosting if enabled
            if classification_boost and hasattr(self, '_boost_by_classification'):
                queryset = self._boost_by_classification(queryset, text_query)
            
            return queryset.distinct()
            
        except Exception as e:
            logger.error(f"Error in enhanced text search: {e}")
            return Dataset.objects.none()
    
    def search_by_location_and_classification(self, 
                                           location_query: str,
                                           classification_filters: Dict[str, Any],
                                           radius_km: Optional[int] = None,
                                           logic: str = 'AND') -> QuerySet:
        """
        Multi-modal search combining spatial filtering with classification-based filtering.
        
        Args:
            location_query: Place name or location identifier
            classification_filters: Classification filters (scheme, code, label)
            radius_km: Search radius in kilometres
            logic: Logic for combining classification filters ('AND' or 'OR')
            
        Returns:
            QuerySet of datasets matching both location and classification criteria
        """
        try:
            # Resolve location
            location = self.resolve_place(location_query)
            if not location:
                logger.warning(f"Could not resolve location '{location_query}'")
                return Dataset.objects.none()
            
            # Start with location-based search
            search_radius = radius_km if radius_km is not None else location['buffer_km']
            point = self._create_spatial_point(location['lat'], location['lon'])
            
            queryset = Dataset.objects.public().with_related()
            queryset = apply_spatial_filter(queryset, point, search_radius)
            
            # Apply classification filters
            cf = {**classification_filters, 'logic': logic}
            queryset = search_by_classifications(queryset, cf)
            
            logger.info(f"Combined location '{location_query}' with classification search, "
                       f"found {queryset.count()} results")
            
            return queryset.distinct()
            
        except Exception as e:
            logger.error(f"Error in location+classification search: {e}")
            return Dataset.objects.none()
    
    def get_location_facets(self, 
                          base_queryset: QuerySet,
                          include_administrative: bool = True,
                          include_geographic: bool = True) -> Dict[str, List[Dict[str, Any]]]:
        """
        Generate geographic facets based on current search results.
        
        Args:
            base_queryset: Current search results
            include_administrative: Include administrative facets (countries, regions)
            include_geographic: Include geographic feature facets
            
        Returns:
            Dictionary of geographic facet data
        """
        try:
            facets = {}
            
            if include_administrative:
                # Country facets
                facets['countries'] = list(
                    base_queryset.values('country_links__country__name', 'country_links__country__code')
                    .annotate(count=Count('id', distinct=True))
                    .filter(country_links__country__name__isnull=False)
                    .order_by('-count')[:20]
                )
                
                # Administrative level analysis
                admin_levels = self._analyze_administrative_levels(base_queryset)
                if admin_levels:
                    facets['administrative_levels'] = admin_levels
            
            if include_geographic:
                # Geographic feature facets based on coverage analysis
                geographic_facets = self._analyze_geographic_features(base_queryset)
                if geographic_facets:
                    facets.update(geographic_facets)
            
            logger.debug(f"Generated location facets with {len(facets)} categories")
            return facets
            
        except Exception as e:
            logger.error(f"Error generating location facets: {e}")
            return {}
    
    def enrich_with_geographic_classifications(self, 
                                             dataset_ids: List[int],
                                             confidence_threshold: float = 0.6,
                                             dry_run: bool = False) -> Dict[str, Any]:
        """
        Enrich datasets with geographic classifications using auto-classification utilities.
        
        Args:
            dataset_ids: List of dataset IDs to enrich
            confidence_threshold: Minimum confidence threshold for suggestions
            dry_run: If True, return suggestions without creating records
            
        Returns:
            Dictionary with enrichment results and statistics
        """
        try:
            from ..utils.auto_classification import auto_classify_datasets_batch
            
            # Configure analyzer with specified threshold
            self.feature_analyzer.confidence_threshold = confidence_threshold
            
            # Process datasets
            results = auto_classify_datasets_batch(
                dataset_ids=dataset_ids,
                batch_size=50,  # Smaller batches for better error handling
                dry_run=dry_run
            )
            
            logger.info(f"Geographic enrichment complete: {results}")
            return results
            
        except Exception as e:
            logger.error(f"Error in geographic enrichment: {e}")
            return {'error': str(e)}
    
    def rank_by_proximity_to_features(self, 
                                    queryset: QuerySet,
                                    feature_types: List[str],
                                    weight_by_importance: bool = True) -> QuerySet:
        """
        Rank datasets by proximity to important geographic features.
        
        Args:
            queryset: Base queryset to rank
            feature_types: Types of features to consider (e.g., ['city', 'town', 'landmark'])
            weight_by_importance: Whether to weight by feature importance/tier
            
        Returns:
            QuerySet ranked by proximity to features
        """
        try:
            from django.db.models import Case, When, Value, DecimalField
            
            # Get datasets with coverage
            datasets_with_coverage = queryset.filter(
                coverage__geometry__isnull=False
            ).select_related('coverage')
            
            proximity_scores = {}
            
            for dataset in datasets_with_coverage[:100]:  # Limit for performance
                geometry = dataset.coverage.geometry
                if not geometry:
                    continue
                
                # Find nearby features of specified types
                try:
                    nearby_features = GlobalGazetteer.objects.filter(
                        place_type__in=feature_types,
                        geometry__dwithin=(geometry, D(km=10))  # 10km proximity
                    ).values('place_type', 'tier', 'population')[:20]  # Top 20 nearby
                    
                    # Calculate proximity score
                    score = 0.0
                    for feature in nearby_features:
                        base_score = 1.0
                        
                        # Weight by tier if importance weighting enabled
                        if weight_by_importance and feature.get('tier'):
                            tier_weight = {1: 1.0, 2: 0.8, 3: 0.6, 4: 0.4}.get(feature['tier'], 0.2)
                            base_score *= tier_weight
                        
                        # Weight by population for populated places
                        if feature['place_type'] in ['city', 'town'] and feature.get('population'):
                            pop_weight = min(2.0, feature['population'] / 100000)  # Cities > 100k get max weight
                            base_score *= pop_weight
                        
                        score += base_score
                    
                    proximity_scores[dataset.id] = score
                    
                except Exception as feature_error:
                    logger.warning(f"Error calculating proximity for dataset {dataset.id}: {feature_error}")
                    proximity_scores[dataset.id] = 0.0
            
            # Create Case/When conditions for ordering by computed scores
            if proximity_scores:
                when_conditions = [
                    When(id=dataset_id, then=Value(score, output_field=DecimalField()))
                    for dataset_id, score in proximity_scores.items()
                ]
                
                # Annotate with proximity score and order by it
                ranked_queryset = queryset.annotate(
                    proximity_score=Case(
                        *when_conditions,
                        default=Value(0.0, output_field=DecimalField())
                    )
                ).order_by('-proximity_score')
                
                logger.debug(f"Calculated proximity scores for {len(proximity_scores)} datasets")
                return ranked_queryset
            else:
                logger.debug("No proximity scores calculated, returning original queryset")
                return queryset
            
        except Exception as e:
            logger.error(f"Error ranking by proximity to features: {e}")
            return queryset
    
    def add_geographic_context(self, 
                             datasets: List[Dict[str, Any]],
                             include_nearby_places: bool = True,
                             include_administrative_context: bool = True) -> List[Dict[str, Any]]:
        """
        Enrich dataset results with nearby geographic context.
        
        Args:
            datasets: List of dataset dictionaries to enrich
            include_nearby_places: Add nearby cities/towns/landmarks
            include_administrative_context: Add administrative region context
            
        Returns:
            List of enriched dataset dictionaries
        """
        try:
            enriched_datasets = []
            
            for dataset_data in datasets:
                enriched = dataset_data.copy()
                
                # Get dataset geometry if available
                dataset_id = dataset_data.get('id')
                if not dataset_id:
                    enriched_datasets.append(enriched)
                    continue
                
                try:
                    dataset = Dataset.objects.select_related('coverage').get(id=dataset_id)
                    geometry = dataset.coverage.geometry if dataset.coverage else None
                    
                    if geometry:
                        geographic_context = {}
                        
                        if include_nearby_places:
                            # Find nearby populated places
                            nearby_places = self._get_nearby_places(geometry, limit=5)
                            if nearby_places:
                                geographic_context['nearby_places'] = nearby_places
                        
                        if include_administrative_context:
                            # Find administrative context
                            admin_context = self._get_administrative_context(geometry)
                            if admin_context:
                                geographic_context['administrative_context'] = admin_context
                        
                        if geographic_context:
                            enriched['geographic_context'] = geographic_context
                
                except Dataset.DoesNotExist:
                    logger.warning(f"Dataset {dataset_id} not found for context enrichment")
                except Exception as e:
                    logger.error(f"Error adding context to dataset {dataset_id}: {e}")
                
                enriched_datasets.append(enriched)
            
            logger.debug(f"Added geographic context to {len(enriched_datasets)} datasets")
            return enriched_datasets
            
        except Exception as e:
            logger.error(f"Error adding geographic context: {e}")
            return datasets
    
    def calculate_adaptive_buffer(self, 
                                location: Dict[str, Any],
                                dataset_density: Optional[float] = None) -> int:
        """
        Calculate optimal search radius based on location characteristics and dataset density.
        
        Args:
            location: Location dictionary with place_type, coordinates, etc.
            dataset_density: Optional pre-calculated dataset density in area
            
        Returns:
            Adaptive buffer distance in kilometres
        """
        try:
            # Start with base buffer from location type
            base_buffer = self._get_default_buffer(location.get('place_type', ''))
            
            # Adjust based on location characteristics
            place_type = location.get('place_type', '').lower()
            
            # Urban areas typically need smaller buffers due to higher dataset density
            if 'city' in place_type:
                multiplier = 0.8
            elif 'town' in place_type:
                multiplier = 1.0
            elif 'village' in place_type:
                multiplier = 1.2
            elif 'country' in place_type:
                multiplier = 2.0
            else:
                multiplier = 1.0
            
            # Adjust based on dataset density if provided
            if dataset_density is not None:
                if dataset_density > 10:  # High density
                    multiplier *= 0.7
                elif dataset_density < 2:  # Low density  
                    multiplier *= 1.5
            
            adaptive_buffer = max(1, min(100, int(base_buffer * multiplier)))
            
            logger.debug(f"Calculated adaptive buffer: {adaptive_buffer}km for {place_type}")
            return adaptive_buffer
            
        except Exception as e:
            logger.error(f"Error calculating adaptive buffer: {e}")
            return self.default_buffer_km
    
    def get_enhanced_location_suggestions(self, 
                                        query: str,
                                        limit: int = 5,
                                        include_feature_types: bool = True,
                                        include_population_data: bool = True) -> List[Dict[str, Any]]:
        """
        Enhanced location suggestions with richer metadata.
        
        Args:
            query: Partial place name
            limit: Maximum number of suggestions
            include_feature_types: Include feature type classifications
            include_population_data: Include population data where available
            
        Returns:
            List of enhanced suggestion dictionaries
        """
        try:
            # Get basic suggestions from parent class
            basic_suggestions = super().get_location_suggestions(query, limit)
            
            enhanced_suggestions = []
            
            for suggestion in basic_suggestions:
                enhanced = suggestion.copy()
                
                # Add feature type details if requested
                if include_feature_types:
                    place_type = suggestion.get('place_type', '')
                    enhanced['feature_category'] = self._categorize_place_type(place_type)
                    enhanced['administrative_level'] = self._get_administrative_level(place_type)
                
                # Add population data if available and requested
                if include_population_data and suggestion.get('name'):
                    population_data = self._get_population_data(suggestion['name'], 
                                                              suggestion.get('country_code'))
                    if population_data:
                        enhanced['population'] = population_data
                
                # Add buffer recommendation
                enhanced['recommended_buffer_km'] = self.calculate_adaptive_buffer(enhanced)
                
                enhanced_suggestions.append(enhanced)
            
            return enhanced_suggestions
            
        except Exception as e:
            logger.error(f"Error getting enhanced location suggestions: {e}")
            return []
    
    # Private helper methods
    
    def _analyze_administrative_levels(self, queryset: QuerySet) -> List[Dict[str, Any]]:
        """Analyze administrative levels covered by the queryset."""
        try:
            # This would analyze the administrative boundaries covered by datasets
            # Implementation would depend on how administrative data is stored
            return []
        except Exception as e:
            logger.error(f"Error analyzing administrative levels: {e}")
            return []
    
    def _analyze_geographic_features(self, queryset: QuerySet) -> Dict[str, List[Dict[str, Any]]]:
        """Analyze geographic features within dataset coverage areas."""
        try:
            # This would analyze geographic features using the auto-classification utilities
            # Implementation would aggregate feature analysis across all datasets in queryset
            return {}
        except Exception as e:
            logger.error(f"Error analyzing geographic features: {e}")
            return {}
    
    def _get_nearby_places(self, geometry: GEOSGeometry, limit: int = 5) -> List[Dict[str, Any]]:
        """Get nearby populated places for a given geometry."""
        try:
            # Try ordering by tier and population with graceful fallback
            try:
                nearby = GlobalGazetteer.objects.filter(
                    place_type__in=['city', 'town', 'village'],
                    geometry__dwithin=(geometry, D(km=50))
                ).order_by('tier', '-population')[:limit]
            except Exception:
                # Fallback if tier or population fields don't exist
                nearby = GlobalGazetteer.objects.filter(
                    place_type__in=['city', 'town', 'village'],
                    geometry__dwithin=(geometry, D(km=50))
                )[:limit]
            
            return [
                {
                    'name': place.name,
                    'place_type': place.place_type,
                    'distance_km': None,  # Would need to calculate
                    'population': getattr(place, 'population', None)
                }
                for place in nearby
            ]
        except Exception as e:
            logger.error(f"Error getting nearby places: {e}")
            return []
    
    def _get_administrative_context(self, geometry: GEOSGeometry) -> Dict[str, Any]:
        """Get administrative context for a given geometry."""
        try:
            # Find administrative boundaries that contain or intersect the geometry
            admin_features = GlobalGazetteer.objects.filter(
                feature_class='A',  # Administrative
                geometry__intersects=geometry
            ).values('name', 'feature_code', 'country_code')[:10]
            
            context = {}
            for feature in admin_features:
                if feature['feature_code'] in ['PCLI', 'PCL']:
                    context['country'] = feature['name']
                elif feature['feature_code'] == 'ADM1':
                    context['region'] = feature['name']
                elif feature['feature_code'] == 'ADM2':
                    context['subregion'] = feature['name']
            
            return context
        except Exception as e:
            logger.error(f"Error getting administrative context: {e}")
            return {}
    
    def _categorize_place_type(self, place_type: str) -> str:
        """Categorize place type into broader categories."""
        place_type_lower = place_type.lower()
        
        if any(t in place_type_lower for t in ['city', 'town', 'village']):
            return 'populated_place'
        elif any(t in place_type_lower for t in ['country', 'state', 'region']):
            return 'administrative'
        elif any(t in place_type_lower for t in ['mountain', 'hill', 'peak']):
            return 'terrain'
        elif any(t in place_type_lower for t in ['river', 'lake', 'sea']):
            return 'hydrographic'
        else:
            return 'other'
    
    def _get_administrative_level(self, place_type: str) -> Optional[int]:
        """Get administrative level for place type."""
        place_type_lower = place_type.lower()
        
        if 'country' in place_type_lower:
            return 0
        elif any(t in place_type_lower for t in ['state', 'province', 'region']):
            return 1
        elif any(t in place_type_lower for t in ['county', 'district']):
            return 2
        elif any(t in place_type_lower for t in ['city', 'town', 'municipality']):
            return 3
        else:
            return None
    
    def _get_population_data(self, place_name: str, country_code: Optional[str]) -> Optional[int]:
        """Get population data for a place."""
        try:
            filters = {'name__iexact': place_name}
            if country_code:
                filters['country_code'] = country_code
            
            place = GlobalGazetteer.objects.filter(**filters).first()
            return getattr(place, 'population', None) if place else None
            
        except Exception as e:
            logger.debug(f"Could not get population data for {place_name}: {e}")
            return None