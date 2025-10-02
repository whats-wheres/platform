"""
Auto-classification utilities based on GlobalGazetteer geographic features.

This module provides utilities for automatically classifying datasets based on
geographic features within their coverage areas, leveraging the rich GlobalGazetteer
feature data to suggest appropriate classifications.
"""

import logging
import math
from typing import Dict, List, Any, Optional, Tuple
from decimal import Decimal
from django.contrib.gis.geos import GEOSGeometry
from django.contrib.gis.measure import D
from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from collections import defaultdict, Counter

from ..models.normalized_schema import (
    Dataset, DatasetClassification, Classification, Country
)
from ..datasets_models import GlobalGazetteer

logger = logging.getLogger(__name__)


class GeographicFeatureAnalyzer:
    """
    Main class for analyzing dataset coverage against GlobalGazetteer features
    to suggest appropriate classifications.
    """
    
    def __init__(self, 
                 confidence_threshold: float = 0.6,
                 min_feature_count: int = 3):
        """
        Initialize the Geographic Feature Analyzer.
        
        Args:
            confidence_threshold: Minimum confidence score for suggestions
            min_feature_count: Minimum number of features required for classification
        """
        self.confidence_threshold = confidence_threshold
        self.min_feature_count = min_feature_count
        
        # Classification mapping based on GlobalGazetteer feature types
        self.feature_to_classification_map = {
            'populated_place': {
                'scheme': 'iso_19115',
                'code': 'society',
                'label': 'Society',
                'weight': 0.8
            },
            'administrative': {
                'scheme': 'iso_19115', 
                'code': 'boundaries',
                'label': 'Boundaries',
                'weight': 0.9
            },
            'hydrographic': {
                'scheme': 'iso_19115',
                'code': 'inlandWaters',
                'label': 'Inland Waters',
                'weight': 0.85
            },
            'orographic': {
                'scheme': 'iso_19115',
                'code': 'elevation',
                'label': 'Elevation',
                'weight': 0.8
            },
            'transportation': {
                'scheme': 'iso_19115',
                'code': 'transportation',
                'label': 'Transportation',
                'weight': 0.9
            },
            'vegetation': {
                'scheme': 'iso_19115',
                'code': 'biota',
                'label': 'Biota',
                'weight': 0.75
            },
            'undersea': {
                'scheme': 'iso_19115',
                'code': 'oceans',
                'label': 'Oceans',
                'weight': 0.8
            }
        }
        
        logger.info(f"Initialized GeographicFeatureAnalyzer with confidence_threshold={confidence_threshold}")
    
    def analyze_populated_places(self, geometry: GEOSGeometry) -> Dict[str, Any]:
        """
        Analyze populated places within dataset coverage.
        
        Args:
            geometry: Dataset coverage geometry
            
        Returns:
            Dictionary with populated place analysis results
        """
        try:
            # Query populated places within geometry
            places = GlobalGazetteer.objects.filter(
                place_type__in=['city', 'town', 'village', 'hamlet'],
                geometry__within=geometry
            ).select_related()
            
            if not places.exists():
                # Try intersection if within returns no results
                places = GlobalGazetteer.objects.filter(
                    place_type__in=['city', 'town', 'village', 'hamlet'],
                    geometry__intersects=geometry
                )[:100]  # Limit for performance
            
            place_analysis = {
                'total_places': places.count(),
                'cities': places.filter(place_type='city').count(),
                'towns': places.filter(place_type='town').count(),
                'villages': places.filter(place_type='village').count(),
                'urban_ratio': 0.0,
                'density_score': 0.0
            }
            
            if place_analysis['total_places'] > 0:
                urban_count = place_analysis['cities'] + place_analysis['towns']
                place_analysis['urban_ratio'] = urban_count / place_analysis['total_places']
                
                # Calculate density based on geometry area
                if geometry.area > 0:
                    # Transform to equal-area projection for accurate area calculation
                    area_geom = geometry.clone()
                    area_geom.transform(6933)  # World Cylindrical Equal Area
                    area_km2 = area_geom.area / 1_000_000  # Convert m² to km²
                    
                    if area_km2 > 0:
                        place_analysis['density_score'] = min(1.0, place_analysis['total_places'] / area_km2 * 100)
            
            logger.debug(f"Analyzed {place_analysis['total_places']} populated places")
            return place_analysis
            
        except Exception as e:
            logger.error(f"Error analyzing populated places: {e}")
            return {'total_places': 0, 'density_score': 0.0}
    
    def analyze_natural_features(self, geometry: GEOSGeometry) -> Dict[str, Any]:
        """
        Analyze natural features (water bodies, forests, mountains) within coverage.
        
        Args:
            geometry: Dataset coverage geometry
            
        Returns:
            Dictionary with natural feature analysis results
        """
        try:
            # Query natural features
            natural_features = GlobalGazetteer.objects.filter(
                feature_class__in=['H', 'T', 'L', 'V'],  # Hydrographic, Terrain, Land use, Vegetation
                geometry__intersects=geometry
            ).values('feature_class', 'feature_code').annotate(
                count=Count('id')
            )
            
            feature_analysis = {
                'water_features': 0,
                'terrain_features': 0,
                'land_features': 0,
                'vegetation_features': 0,
                'dominant_type': None,
                'diversity_score': 0.0
            }
            
            feature_counts = {}
            total_features = 0
            
            for feature in natural_features:
                count = feature['count']
                total_features += count
                
                if feature['feature_class'] == 'H':
                    feature_analysis['water_features'] += count
                    feature_counts['water'] = feature_counts.get('water', 0) + count
                elif feature['feature_class'] == 'T':
                    feature_analysis['terrain_features'] += count
                    feature_counts['terrain'] = feature_counts.get('terrain', 0) + count
                elif feature['feature_class'] == 'L':
                    feature_analysis['land_features'] += count
                    feature_counts['land'] = feature_counts.get('land', 0) + count
                elif feature['feature_class'] == 'V':
                    feature_analysis['vegetation_features'] += count
                    feature_counts['vegetation'] = feature_counts.get('vegetation', 0) + count
            
            if feature_counts:
                # Determine dominant feature type
                feature_analysis['dominant_type'] = max(feature_counts.items(), key=lambda x: x[1])[0]
                
                # Calculate diversity score (Shannon-like)
                if total_features > 0:
                    diversity = 0.0
                    for count in feature_counts.values():
                        if count > 0:
                            proportion = count / total_features
                            diversity -= proportion * math.log(proportion, 2)
                    feature_analysis['diversity_score'] = min(1.0, diversity / 2.0)  # Normalize
            
            logger.debug(f"Analyzed {total_features} natural features")
            return feature_analysis
            
        except Exception as e:
            logger.error(f"Error analyzing natural features: {e}")
            return {'dominant_type': None, 'diversity_score': 0.0}
    
    def analyze_administrative_boundaries(self, geometry: GEOSGeometry) -> Dict[str, Any]:
        """
        Analyze administrative boundary coverage levels.
        
        Args:
            geometry: Dataset coverage geometry
            
        Returns:
            Dictionary with administrative boundary analysis
        """
        try:
            # Query administrative features
            admin_features = GlobalGazetteer.objects.filter(
                feature_class='A',  # Administrative
                geometry__intersects=geometry
            ).values('feature_code').annotate(count=Count('id'))
            
            admin_analysis = {
                'country_level': False,
                'regional_level': False,
                'local_level': False,
                'administrative_coverage': 0.0,
                'primary_level': None
            }
            
            admin_counts = {}
            
            for feature in admin_features:
                code = feature['feature_code']
                count = feature['count']
                
                if code in ['PCL', 'PCLI']:  # Country level
                    admin_analysis['country_level'] = True
                    admin_counts['country'] = admin_counts.get('country', 0) + count
                elif code in ['ADM1', 'ADMD']:  # First-order administrative division
                    admin_analysis['regional_level'] = True
                    admin_counts['regional'] = admin_counts.get('regional', 0) + count
                elif code in ['ADM2', 'ADM3', 'PPLA', 'PPLA2']:  # Lower-order divisions
                    admin_analysis['local_level'] = True
                    admin_counts['local'] = admin_counts.get('local', 0) + count
            
            if admin_counts:
                # Determine primary administrative level
                admin_analysis['primary_level'] = max(admin_counts.items(), key=lambda x: x[1])[0]
                
                # Calculate coverage score
                total_admin = sum(admin_counts.values())
                admin_analysis['administrative_coverage'] = min(1.0, total_admin / 10.0)  # Normalize
            
            logger.debug(f"Analyzed administrative boundaries: {admin_analysis}")
            return admin_analysis
            
        except Exception as e:
            logger.error(f"Error analyzing administrative boundaries: {e}")
            return {'primary_level': None, 'administrative_coverage': 0.0}
    
    def analyze_infrastructure(self, geometry: GEOSGeometry) -> Dict[str, Any]:
        """
        Analyze infrastructure features (transportation, utilities, facilities).
        
        Args:
            geometry: Dataset coverage geometry
            
        Returns:
            Dictionary with infrastructure analysis
        """
        try:
            # Query infrastructure features
            infra_features = GlobalGazetteer.objects.filter(
                feature_class__in=['R', 'S'],  # Roads/Transportation, Facilities
                geometry__intersects=geometry
            ).values('feature_class', 'feature_code').annotate(count=Count('id'))
            
            infra_analysis = {
                'transportation_features': 0,
                'facility_features': 0,
                'infrastructure_density': 0.0,
                'dominant_infrastructure': None
            }
            
            transport_count = 0
            facility_count = 0
            
            for feature in infra_features:
                count = feature['count']
                
                if feature['feature_class'] == 'R':
                    transport_count += count
                elif feature['feature_class'] == 'S':
                    facility_count += count
            
            infra_analysis['transportation_features'] = transport_count
            infra_analysis['facility_features'] = facility_count
            
            total_infra = transport_count + facility_count
            if total_infra > 0:
                if transport_count > facility_count:
                    infra_analysis['dominant_infrastructure'] = 'transportation'
                else:
                    infra_analysis['dominant_infrastructure'] = 'facilities'
                
                # Calculate infrastructure density
                if geometry.area > 0:
                    area_geom = geometry.clone()
                    area_geom.transform(6933)
                    area_km2 = area_geom.area / 1_000_000
                    if area_km2 > 0:
                        infra_analysis['infrastructure_density'] = min(1.0, total_infra / area_km2 * 10)
            
            logger.debug(f"Analyzed infrastructure: {infra_analysis}")
            return infra_analysis
            
        except Exception as e:
            logger.error(f"Error analyzing infrastructure: {e}")
            return {'dominant_infrastructure': None, 'infrastructure_density': 0.0}
    
    def analyze_terrain_types(self, geometry: GEOSGeometry) -> Dict[str, Any]:
        """
        Analyze topographic characteristics (coastal, mountainous, plains).
        
        Args:
            geometry: Dataset coverage geometry
            
        Returns:
            Dictionary with terrain analysis
        """
        try:
            # Query terrain features
            terrain_features = GlobalGazetteer.objects.filter(
                feature_class='T',  # Terrain
                geometry__intersects=geometry
            ).values('feature_code').annotate(count=Count('id'))
            
            terrain_analysis = {
                'coastal': False,
                'mountainous': False,
                'plains': False,
                'terrain_variety': 0.0,
                'dominant_terrain': None
            }
            
            terrain_counts = defaultdict(int)
            
            for feature in terrain_features:
                code = feature['feature_code']
                count = feature['count']
                
                if code in ['CST', 'BCH', 'BAY', 'CV']:  # Coastal features
                    terrain_analysis['coastal'] = True
                    terrain_counts['coastal'] += count
                elif code in ['MT', 'PK', 'RDGE', 'HLL']:  # Mountain features
                    terrain_analysis['mountainous'] = True
                    terrain_counts['mountainous'] += count
                elif code in ['PLN', 'FLD', 'VAL']:  # Plain features
                    terrain_analysis['plains'] = True
                    terrain_counts['plains'] += count
            
            if terrain_counts:
                # Determine dominant terrain
                terrain_analysis['dominant_terrain'] = max(terrain_counts.items(), key=lambda x: x[1])[0]
                
                # Calculate variety score
                terrain_types = len(terrain_counts)
                terrain_analysis['terrain_variety'] = min(1.0, terrain_types / 3.0)  # Normalize by max types
            
            logger.debug(f"Analyzed terrain types: {terrain_analysis}")
            return terrain_analysis
            
        except Exception as e:
            logger.error(f"Error analyzing terrain types: {e}")
            return {'dominant_terrain': None, 'terrain_variety': 0.0}
    
    def suggest_classifications_for_dataset(self, dataset: Dataset) -> List[Dict[str, Any]]:
        """
        Generate classification suggestions for a dataset based on geographic analysis.
        
        Args:
            dataset: Dataset instance to analyze
            
        Returns:
            List of classification suggestions with confidence scores
        """
        if not hasattr(dataset, 'coverage') or not dataset.coverage or not dataset.coverage.geometry:
            logger.warning(f"Dataset {dataset.id} has no spatial coverage, cannot suggest classifications")
            return []
        
        try:
            geometry = dataset.coverage.geometry
            suggestions = []
            
            # Analyze different geographic aspects
            populated_analysis = self.analyze_populated_places(geometry)
            natural_analysis = self.analyze_natural_features(geometry)
            admin_analysis = self.analyze_administrative_boundaries(geometry)
            infra_analysis = self.analyze_infrastructure(geometry)
            terrain_analysis = self.analyze_terrain_types(geometry)
            
            # Generate suggestions based on analysis
            
            # Society classification based on populated places
            if populated_analysis['total_places'] >= self.min_feature_count:
                confidence = min(0.95, 0.4 + (populated_analysis['density_score'] * 0.5) + 
                               (populated_analysis['urban_ratio'] * 0.1))
                
                if confidence >= self.confidence_threshold:
                    suggestions.append({
                        'scheme': 'iso_19115',
                        'code': 'society',
                        'label': 'Society',
                        'confidence': float(confidence),
                        'reasoning': f"Dataset covers {populated_analysis['total_places']} populated places "
                                   f"with {populated_analysis['urban_ratio']:.1%} urban areas"
                    })
            
            # Boundaries classification based on administrative features
            if admin_analysis['administrative_coverage'] > 0.3:
                confidence = min(0.9, 0.5 + (admin_analysis['administrative_coverage'] * 0.4))
                
                if confidence >= self.confidence_threshold:
                    suggestions.append({
                        'scheme': 'iso_19115',
                        'code': 'boundaries',
                        'label': 'Boundaries',
                        'confidence': float(confidence),
                        'reasoning': f"Dataset shows {admin_analysis['primary_level']} administrative coverage"
                    })
            
            # Natural feature classifications
            if natural_analysis['dominant_type']:
                base_confidence = 0.6
                type_bonus = {
                    'water': 0.2,
                    'terrain': 0.15,
                    'vegetation': 0.1,
                    'land': 0.1
                }
                
                dominant_type = natural_analysis['dominant_type']
                confidence = min(0.9, base_confidence + type_bonus.get(dominant_type, 0) + 
                               (natural_analysis['diversity_score'] * 0.1))
                
                if confidence >= self.confidence_threshold:
                    classification_map = {
                        'water': ('inlandWaters', 'Inland Waters'),
                        'terrain': ('elevation', 'Elevation'), 
                        'vegetation': ('biota', 'Biota'),
                        'land': ('planningCadastre', 'Planning Cadastre')
                    }
                    
                    if dominant_type in classification_map:
                        code, label = classification_map[dominant_type]
                        suggestions.append({
                            'scheme': 'iso_19115',
                            'code': code,
                            'label': label,
                            'confidence': float(confidence),
                            'reasoning': f"Dataset dominated by {dominant_type} features "
                                       f"(diversity: {natural_analysis['diversity_score']:.2f})"
                        })
            
            # Transportation classification
            if infra_analysis['dominant_infrastructure'] == 'transportation':
                confidence = min(0.85, 0.6 + (infra_analysis['infrastructure_density'] * 0.25))
                
                if confidence >= self.confidence_threshold:
                    suggestions.append({
                        'scheme': 'iso_19115',
                        'code': 'transportation',
                        'label': 'Transportation',
                        'confidence': float(confidence),
                        'reasoning': f"Dataset shows significant transportation infrastructure "
                                   f"(density: {infra_analysis['infrastructure_density']:.2f})"
                    })
            
            # Terrain-based classifications
            if terrain_analysis['dominant_terrain']:
                confidence = 0.65 + (terrain_analysis['terrain_variety'] * 0.2)
                
                if confidence >= self.confidence_threshold:
                    if terrain_analysis['coastal']:
                        suggestions.append({
                            'scheme': 'iso_19115',
                            'code': 'oceans',
                            'label': 'Oceans',
                            'confidence': float(confidence),
                            'reasoning': "Dataset includes coastal terrain features"
                        })
                    elif terrain_analysis['mountainous']:
                        suggestions.append({
                            'scheme': 'iso_19115',
                            'code': 'elevation',
                            'label': 'Elevation',
                            'confidence': float(confidence),
                            'reasoning': "Dataset includes mountainous terrain features"
                        })
            
            # Sort by confidence score
            suggestions.sort(key=lambda x: x['confidence'], reverse=True)
            
            logger.info(f"Generated {len(suggestions)} classification suggestions for dataset {dataset.id}")
            return suggestions
            
        except Exception as e:
            logger.error(f"Error generating classification suggestions for dataset {dataset.id}: {e}")
            return []
    
    def calculate_confidence_score(self, 
                                 feature_density: float,
                                 coverage_percentage: float,
                                 feature_importance: float,
                                 spatial_relationship: str) -> float:
        """
        Calculate confidence score based on multiple factors.
        
        Args:
            feature_density: Density of features within coverage
            coverage_percentage: Percentage of coverage area with features
            feature_importance: Importance score of features (from tier calculations)
            spatial_relationship: Type of spatial relationship ('contains', 'intersects')
            
        Returns:
            Confidence score between 0.0 and 1.0
        """
        # Base score from density (0.0-0.4)
        density_score = min(0.4, feature_density / 100.0 * 0.4)
        
        # Coverage score (0.0-0.3) 
        coverage_score = min(0.3, coverage_percentage * 0.3)
        
        # Importance score (0.0-0.2)
        importance_score = min(0.2, feature_importance * 0.2)
        
        # Spatial relationship bonus (0.0-0.1)
        spatial_bonus = 0.1 if spatial_relationship == 'contains' else 0.05
        
        total_confidence = density_score + coverage_score + importance_score + spatial_bonus
        
        return min(1.0, total_confidence)


def auto_classify_datasets_batch(dataset_ids: Optional[List[int]] = None,
                               batch_size: int = 100,
                               dry_run: bool = False) -> Dict[str, int]:
    """
    Auto-classify datasets in batches based on geographic feature analysis.
    
    Args:
        dataset_ids: Specific dataset IDs to process (None for all)
        batch_size: Number of datasets to process per batch
        dry_run: If True, only generate suggestions without saving
        
    Returns:
        Dictionary with processing statistics
    """
    analyzer = GeographicFeatureAnalyzer()
    stats = {
        'processed': 0,
        'suggestions_generated': 0,
        'classifications_added': 0,
        'errors': 0
    }
    
    try:
        # Build queryset
        queryset = Dataset.objects.select_related('coverage').filter(
            coverage__geometry__isnull=False
        )
        
        if dataset_ids:
            queryset = queryset.filter(id__in=dataset_ids)
        
        total_datasets = queryset.count()
        logger.info(f"Starting batch auto-classification for {total_datasets} datasets")
        
        # Process in batches
        for offset in range(0, total_datasets, batch_size):
            batch = queryset[offset:offset + batch_size]
            
            for dataset in batch:
                try:
                    suggestions = analyzer.suggest_classifications_for_dataset(dataset)
                    stats['processed'] += 1
                    stats['suggestions_generated'] += len(suggestions)
                    
                    if not dry_run:
                        # Create classification records
                        for suggestion in suggestions:
                            # Get or create classification
                            classification, created = Classification.objects.get_or_create(
                                scheme=suggestion['scheme'],
                                code=suggestion['code'],
                                defaults={'label': suggestion['label']}
                            )
                            
                            # Create dataset-classification link if not exists
                            link, created = DatasetClassification.objects.get_or_create(
                                dataset=dataset,
                                classification=classification,
                                defaults={
                                    'confidence': Decimal(str(suggestion['confidence'])),
                                    'is_primary': False,
                                }
                            )
                            
                            if created:
                                stats['classifications_added'] += 1
                    
                except Exception as e:
                    logger.error(f"Error processing dataset {dataset.id}: {e}")
                    stats['errors'] += 1
                    continue
            
            logger.info(f"Processed batch {offset//batch_size + 1}/{(total_datasets-1)//batch_size + 1}")
    
    except Exception as e:
        logger.error(f"Error in batch auto-classification: {e}")
        stats['errors'] += 1
    
    logger.info(f"Batch auto-classification complete: {stats}")
    return stats