import logging
from typing import List, Dict, Set
from decimal import Decimal
from django.db import transaction

from ..models.normalized_schema import Classification
from .normalized_dataset_parts import DatasetClassificationData

logger = logging.getLogger(__name__)


class ClassificationMapper:
    """Utilities to map legacy ArrayField vocabularies to the new Classification system."""
    
    # ISO 19115 Topic Categories mapping
    ISO_19115_TOPICS = {
        'farming': 'farming',
        'biota': 'biota',
        'boundaries': 'boundaries',
        'climatologyMeteorologyAtmosphere': 'climatologyMeteorologyAtmosphere',
        'economy': 'economy',
        'elevation': 'elevation',
        'environment': 'environment',
        'geoscientificInformation': 'geoscientificInformation',
        'health': 'health',
        'imageryBaseMapsEarthCover': 'imageryBaseMapsEarthCover',
        'intelligenceMilitary': 'intelligenceMilitary',
        'inlandWaters': 'inlandWaters',
        'location': 'location',
        'oceans': 'oceans',
        'planningCadastre': 'planningCadastre',
        'society': 'society',
        'structure': 'structure',
        'transportation': 'transportation',
        'utilitiesCommunication': 'utilitiesCommunication',
    }
    
    # INSPIRE Themes mapping
    INSPIRE_THEMES = {
        'addresses': 'Addresses',
        'administrative_units': 'Administrative units',
        'agricultural_facilities': 'Agricultural and aquaculture facilities',
        'area_management': 'Area management/restriction/regulation zones and reporting units',
        'atmospheric_conditions': 'Atmospheric conditions',
        'bio_geographical_regions': 'Bio-geographical regions',
        'buildings': 'Buildings',
        'cadastral_parcels': 'Cadastral parcels',
        'coordinate_reference_systems': 'Coordinate reference systems',
        'elevation': 'Elevation',
        'energy_resources': 'Energy resources',
        'environmental_facilities': 'Environmental monitoring facilities',
        'geographical_grid_systems': 'Geographical grid systems',
        'geographical_names': 'Geographical names',
        'geology': 'Geology',
        'habitats_biotopes': 'Habitats and biotopes',
        'human_health_safety': 'Human health and safety',
        'hydrography': 'Hydrography',
        'land_cover': 'Land cover',
        'land_use': 'Land use',
        'meteorological_conditions': 'Meteorological geographical features',
        'mineral_resources': 'Mineral resources',
        'natural_risk_zones': 'Natural risk zones',
        'oceanographic_conditions': 'Oceanographic geographical features',
        'orthoimagery': 'Orthoimagery',
        'population_distribution': 'Population distribution — demography',
        'production_facilities': 'Production and industrial facilities',
        'protected_sites': 'Protected sites',
        'sea_regions': 'Sea regions',
        'soil': 'Soil',
        'species_distribution': 'Species distribution',
        'statistical_units': 'Statistical units',
        'transport_networks': 'Transport networks',
        'utility_services': 'Utility and governmental services',
    }
    
    def __init__(self):
        self._classification_cache: Dict[str, Classification] = {}
    
    def map_topic_categories(self, topic_categories: List[str]) -> List[DatasetClassificationData]:
        """Convert topic_categories array to ISO 19115 classifications."""
        if not topic_categories:
            return []
        
        classifications = []
        primary_set = len(topic_categories) == 1  # Single category is primary
        
        for i, category in enumerate(topic_categories):
            if category in self.ISO_19115_TOPICS:
                code = self.ISO_19115_TOPICS[category]
                classification = self._get_or_create_classification(
                    scheme='iso_19115',  # Fixed scheme name to match model choices
                    code=code,
                    label=code.replace('_', ' ').title()
                )
                
                classifications.append(DatasetClassificationData(
                    scheme='iso_19115',  # Fixed scheme name to match model choices
                    code=code,
                    label=classification.label,
                    confidence=Decimal('1.0'),  # High confidence for ISO standards
                    is_primary=primary_set or i == 0  # First one is primary if multiple
                ))
        
        return classifications
    
    def map_inspire_themes(self, inspire_themes: List[str]) -> List[DatasetClassificationData]:
        """Convert inspire_themes array to INSPIRE classifications."""
        if not inspire_themes:
            return []
        
        classifications = []
        primary_set = len(inspire_themes) == 1
        
        for i, theme in enumerate(inspire_themes):
            theme_key = theme.lower().replace(' ', '_').replace('/', '_')
            if theme_key in self.INSPIRE_THEMES:
                label = self.INSPIRE_THEMES[theme_key]
                classification = self._get_or_create_classification(
                    scheme='inspire',
                    code=theme_key,
                    label=label
                )
                
                classifications.append(DatasetClassificationData(
                    scheme='inspire',
                    code=theme_key,
                    label=classification.label,
                    confidence=Decimal('1.0'),  # High confidence for INSPIRE themes
                    is_primary=primary_set or i == 0
                ))
        
        return classifications
    
    def map_themes(self, themes: List[str]) -> List[DatasetClassificationData]:
        """Convert themes array to semantic theme classifications."""
        if not themes:
            return []
        
        classifications = []
        primary_set = len(themes) == 1
        
        for i, theme in enumerate(themes):
            code = theme.lower().replace(' ', '_').replace('-', '_')
            classification = self._get_or_create_classification(
                scheme='theme',  # Fixed scheme name to match model choices
                code=code,
                label=theme.title()
            )
            
            classifications.append(DatasetClassificationData(
                scheme='theme',  # Fixed scheme name to match model choices
                code=code,
                label=classification.label,
                confidence=Decimal('0.8'),  # Medium-high confidence for themes
                is_primary=primary_set or i == 0
            ))
        
        return classifications
    
    def map_keywords(self, keywords: List[str]) -> List[DatasetClassificationData]:
        """Convert keywords array to tag classifications with confidence scoring."""
        if not keywords:
            return []
        
        classifications = []
        # Filter out very common/generic keywords
        filtered_keywords = self._filter_generic_keywords(keywords)
        
        for i, keyword in enumerate(filtered_keywords[:10]):  # Limit to 10 most relevant
            code = keyword.lower().replace(' ', '_').replace('-', '_')
            classification = self._get_or_create_classification(
                scheme='tag',  # Fixed scheme name to match model choices
                code=code,
                label=keyword.title()
            )
            
            # Score based on keyword characteristics
            confidence = self._calculate_keyword_confidence(keyword)
            
            classifications.append(DatasetClassificationData(
                scheme='tag',  # Fixed scheme name to match model choices
                code=code,
                label=classification.label,
                confidence=confidence,
                is_primary=i == 0 and confidence > Decimal('0.7')  # Only high-confidence first keyword
            ))
        
        return classifications
    
    def map_semantic_tags(self, semantic_tags: List[str]) -> List[DatasetClassificationData]:
        """Convert semantic_tags array to domain-specific classifications."""
        if not semantic_tags:
            return []
        
        classifications = []
        primary_set = len(semantic_tags) == 1
        
        for i, tag in enumerate(semantic_tags):
            code = tag.lower().replace(' ', '_').replace('-', '_')
            classification = self._get_or_create_classification(
                scheme='tag',  # Fixed scheme name to match model choices
                code=code,
                label=tag.title()
            )
            
            classifications.append(DatasetClassificationData(
                scheme='tag',  # Fixed scheme name to match model choices
                code=code,
                label=classification.label,
                confidence=Decimal('0.9'),  # High confidence for semantic tags
                is_primary=primary_set or i == 0
            ))
        
        return classifications
    
    def map_feature_types(self, feature_types: List[str]) -> List[DatasetClassificationData]:
        """Convert feature_types array to appropriate classifications."""
        if not feature_types:
            return []
        
        classifications = []
        primary_set = len(feature_types) == 1
        
        for i, feature_type in enumerate(feature_types):
            code = feature_type.lower().replace(' ', '_').replace('-', '_')
            classification = self._get_or_create_classification(
                scheme='domain',  # Fixed scheme name to match model choices
                code=code,
                label=feature_type.title()
            )
            
            classifications.append(DatasetClassificationData(
                scheme='domain',  # Fixed scheme name to match model choices
                code=code,
                label=classification.label,
                confidence=Decimal('0.8'),  # Good confidence for feature types
                is_primary=primary_set or i == 0
            ))
        
        return classifications
    
    def map_all_classifications(self, metadata: Dict) -> List[DatasetClassificationData]:
        """Map all classification fields from metadata dict."""
        all_classifications = []
        
        # Map each type of classification
        all_classifications.extend(self.map_topic_categories(metadata.get('topic_categories', [])))
        all_classifications.extend(self.map_inspire_themes(metadata.get('inspire_themes', [])))
        all_classifications.extend(self.map_themes(metadata.get('themes', [])))
        all_classifications.extend(self.map_keywords(metadata.get('keywords', [])))
        all_classifications.extend(self.map_semantic_tags(metadata.get('semantic_tags', [])))
        all_classifications.extend(self.map_feature_types(metadata.get('feature_types', [])))
        
        # Ensure we have at least one primary classification
        if all_classifications and not any(c.is_primary for c in all_classifications):
            # Set highest confidence classification as primary
            all_classifications.sort(key=lambda c: c.confidence or Decimal('0'), reverse=True)
            all_classifications[0].is_primary = True
        
        return all_classifications
    
    def _get_or_create_classification(self, scheme: str, code: str, label: str) -> Classification:
        """Get or create a Classification record."""
        cache_key = f"{scheme}:{code}"
        
        if cache_key in self._classification_cache:
            return self._classification_cache[cache_key]
        
        try:
            classification, created = Classification.objects.get_or_create(
                scheme=scheme,
                code=code,
                defaults={'label': label}
            )
            
            if created:
                logger.debug(f"Created new classification: {scheme}:{code} - {label}")
            
            self._classification_cache[cache_key] = classification
            return classification
            
        except Exception as e:
            logger.error(f"Error creating classification {scheme}:{code}: {e}")
            # Return a temporary object to avoid breaking the flow
            classification = Classification(scheme=scheme, code=code, label=label)
            self._classification_cache[cache_key] = classification
            return classification
    
    def _filter_generic_keywords(self, keywords: List[str]) -> List[str]:
        """Filter out overly generic or common keywords."""
        generic_terms = {
            'data', 'dataset', 'information', 'service', 'map', 'layer',
            'gis', 'geographic', 'spatial', 'geospatial', 'earth', 'global',
            'national', 'regional', 'local', 'public', 'open', 'free',
            'online', 'digital', 'electronic', 'web', 'internet'
        }
        
        return [kw for kw in keywords if kw.lower() not in generic_terms and len(kw) > 2]
    
    def _calculate_keyword_confidence(self, keyword: str) -> Decimal:
        """Calculate confidence score for a keyword based on its characteristics."""
        confidence = Decimal('0.6')  # Base confidence
        
        # Longer keywords tend to be more specific
        if len(keyword) > 15:
            confidence += Decimal('0.1')
        elif len(keyword) > 10:
            confidence += Decimal('0.05')
        
        # Keywords with numbers or technical terms
        if any(char.isdigit() for char in keyword):
            confidence += Decimal('0.1')
        
        # Compound keywords (with spaces or hyphens) are often more specific
        if ' ' in keyword or '-' in keyword or '_' in keyword:
            confidence += Decimal('0.1')
        
        # Cap at 0.9 for keywords (never 1.0 as they're less controlled than standards)
        return min(confidence, Decimal('0.9'))
    
    @transaction.atomic
    def bulk_create_classifications(self, classifications_data: List[DatasetClassificationData]) -> List[Classification]:
        """Efficiently create multiple classifications in bulk."""
        unique_classifications = {}
        
        for cls_data in classifications_data:
            key = (cls_data.scheme, cls_data.code)
            if key not in unique_classifications:
                unique_classifications[key] = cls_data
        
        created_classifications = []
        for cls_data in unique_classifications.values():
            classification = self._get_or_create_classification(
                cls_data.scheme, cls_data.code, cls_data.label
            )
            created_classifications.append(classification)
        
        return created_classifications