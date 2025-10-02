"""
Coordinate Quality Service

This service provides comprehensive coordinate quality monitoring and improvement
capabilities for the GIS Data Platform. It handles:

- Coordinate validation and quality assessment
- Automatic coordinate derivation using GlobalGazetteer
- Quality monitoring and reporting
- Dataset coordinate enhancement workflows
"""

import logging
import re
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from decimal import Decimal

from django.contrib.gis.geos import Point, GEOSGeometry
from django.contrib.gis.measure import D
from django.db.models import Q, Count, Avg
from django.utils import timezone
from django.core.cache import cache

from datasets.models import GlobalGazetteer
from datasets.datasets_models import LegacyDataset
from core.models import DataSource

logger = logging.getLogger(__name__)


class CoordinateQualityService:
    """Service for managing coordinate quality across the platform"""

    def __init__(self):
        self.cache_timeout = 3600  # 1 hour cache

    def assess_coordinate_quality(self, geometry: GEOSGeometry) -> Dict[str, Any]:
        """
        Assess the quality of coordinates in a geometry

        Args:
            geometry: Django GEOSGeometry object

        Returns:
            Dictionary with quality assessment results
        """
        if not geometry:
            return {
                'is_valid': False,
                'quality_score': 0.0,
                'issues': ['missing_geometry'],
                'confidence': 'none'
            }

        issues = []
        quality_score = 1.0

        try:
            # Check for null island (0,0) coordinates
            if hasattr(geometry, 'x') and hasattr(geometry, 'y'):
                if geometry.x == 0.0 and geometry.y == 0.0:
                    issues.append('null_island_coordinates')
                    quality_score -= 0.8

            # Check for invalid coordinate ranges
            if hasattr(geometry, 'extent'):
                extent = geometry.extent
                if extent:
                    west, south, east, north = extent

                    # Check latitude bounds
                    if south < -90 or north > 90:
                        issues.append('invalid_latitude_range')
                        quality_score -= 0.6

                    # Check longitude bounds
                    if west < -180 or east > 180:
                        issues.append('invalid_longitude_range')
                        quality_score -= 0.6

                    # Check for impossible geometry (north < south, etc.)
                    if north <= south or east <= west:
                        issues.append('invalid_geometry_bounds')
                        quality_score -= 0.7

                    # Check for suspiciously large geometries (potential errors)
                    lat_span = north - south
                    lon_span = east - west
                    if lat_span > 180 or lon_span > 360:
                        issues.append('suspiciously_large_geometry')
                        quality_score -= 0.4

            # Check for degenerate geometries
            if hasattr(geometry, 'area') and geometry.area == 0:
                issues.append('zero_area_geometry')
                quality_score -= 0.3

            # Ensure minimum quality score
            quality_score = max(0.0, quality_score)

            # Determine confidence level
            if quality_score >= 0.8:
                confidence = 'high'
            elif quality_score >= 0.5:
                confidence = 'medium'
            elif quality_score >= 0.2:
                confidence = 'low'
            else:
                confidence = 'very_low'

            return {
                'is_valid': len(issues) == 0,
                'quality_score': quality_score,
                'issues': issues,
                'confidence': confidence,
                'geometry_type': geometry.geom_type if hasattr(geometry, 'geom_type') else 'unknown'
            }

        except Exception as e:
            logger.error(f'Error assessing coordinate quality: {e}')
            return {
                'is_valid': False,
                'quality_score': 0.0,
                'issues': ['assessment_error'],
                'confidence': 'none',
                'error': str(e)
            }

    def derive_coordinates_from_metadata(self, dataset: LegacyDataset) -> Optional[Dict[str, Any]]:
        """
        Derive coordinates for a dataset using its metadata and GlobalGazetteer

        Args:
            dataset: Dataset to derive coordinates for

        Returns:
            Dictionary with derived coordinates and metadata, or None if unsuccessful
        """
        try:
            # Extract location terms from dataset metadata
            location_terms = self._extract_location_terms(dataset)

            if not location_terms:
                return None

            # Search for matches in GlobalGazetteer
            best_match = None
            highest_confidence = 0.0

            for term in location_terms:
                matches = self._search_gazetteer_for_term(term)

                for match in matches:
                    confidence = self._calculate_match_confidence(match, term, dataset)

                    if confidence > highest_confidence:
                        highest_confidence = confidence
                        best_match = {
                            'coordinates': match.coordinates,
                            'confidence_score': confidence,
                            'gazetteer_entry': match,
                            'search_term': term,
                            'match_type': 'metadata_derived'
                        }

            # Only return matches above minimum confidence threshold
            if best_match and highest_confidence >= 0.6:
                return best_match

            return None

        except Exception as e:
            logger.error(f'Error deriving coordinates for dataset {dataset.id}: {e}')
            return None

    def get_coordinate_quality_report(self, source_names: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Generate a comprehensive coordinate quality report

        Args:
            source_names: Optional list of data source names to filter by

        Returns:
            Dictionary with quality statistics and recommendations
        """
        cache_key = f"coord_quality_report_{'_'.join(source_names or ['all'])}"
        cached_report = cache.get(cache_key)

        if cached_report:
            return cached_report

        try:
            # Base query
            query = LegacyDataset.objects.all()
            if source_names:
                query = query.filter(data_source__name__in=source_names)

            total_datasets = query.count()

            # Assess coordinate quality for datasets
            quality_stats = {
                'total_datasets': total_datasets,
                'datasets_with_geometry': 0,
                'datasets_without_geometry': 0,
                'high_quality_coordinates': 0,
                'medium_quality_coordinates': 0,
                'low_quality_coordinates': 0,
                'invalid_coordinates': 0,
                'null_island_coordinates': 0,
                'quality_by_source': {},
                'common_issues': {},
                'average_quality_score': 0.0
            }

            total_quality_score = 0.0
            datasets_assessed = 0

            # Process datasets in batches to avoid memory issues
            for dataset in query.iterator(chunk_size=1000):
                if dataset.geometry:
                    quality_stats['datasets_with_geometry'] += 1

                    assessment = self.assess_coordinate_quality(dataset.geometry)
                    total_quality_score += assessment['quality_score']
                    datasets_assessed += 1

                    # Categorise by quality
                    if assessment['confidence'] == 'high':
                        quality_stats['high_quality_coordinates'] += 1
                    elif assessment['confidence'] == 'medium':
                        quality_stats['medium_quality_coordinates'] += 1
                    elif assessment['confidence'] == 'low':
                        quality_stats['low_quality_coordinates'] += 1
                    else:
                        quality_stats['invalid_coordinates'] += 1

                    # Check for null island
                    if 'null_island_coordinates' in assessment['issues']:
                        quality_stats['null_island_coordinates'] += 1

                    # Track issues
                    for issue in assessment['issues']:
                        quality_stats['common_issues'][issue] = quality_stats['common_issues'].get(issue, 0) + 1

                    # Track by source
                    source_name = dataset.data_source.name
                    if source_name not in quality_stats['quality_by_source']:
                        quality_stats['quality_by_source'][source_name] = {
                            'total': 0,
                            'high_quality': 0,
                            'medium_quality': 0,
                            'low_quality': 0,
                            'invalid': 0
                        }

                    source_stats = quality_stats['quality_by_source'][source_name]
                    source_stats['total'] += 1

                    if assessment['confidence'] == 'high':
                        source_stats['high_quality'] += 1
                    elif assessment['confidence'] == 'medium':
                        source_stats['medium_quality'] += 1
                    elif assessment['confidence'] == 'low':
                        source_stats['low_quality'] += 1
                    else:
                        source_stats['invalid'] += 1

                else:
                    quality_stats['datasets_without_geometry'] += 1

            # Calculate average quality score
            if datasets_assessed > 0:
                quality_stats['average_quality_score'] = total_quality_score / datasets_assessed

            # Generate recommendations
            recommendations = self._generate_quality_recommendations(quality_stats)

            report = {
                'generated_at': timezone.now().isoformat(),
                'statistics': quality_stats,
                'recommendations': recommendations,
                'summary': {
                    'overall_quality': self._categorise_overall_quality(quality_stats['average_quality_score']),
                    'datasets_needing_attention': quality_stats['invalid_coordinates'] + quality_stats['low_quality_coordinates'],
                    'null_island_percentage': (quality_stats['null_island_coordinates'] / max(1, total_datasets)) * 100
                }
            }

            # Cache the report
            cache.set(cache_key, report, self.cache_timeout)

            return report

        except Exception as e:
            logger.error(f'Error generating coordinate quality report: {e}')
            return {
                'error': str(e),
                'generated_at': timezone.now().isoformat()
            }

    def fix_dataset_coordinates(self, dataset: LegacyDataset, dry_run: bool = True) -> Dict[str, Any]:
        """
        Attempt to fix invalid coordinates for a specific dataset

        Args:
            dataset: Dataset to fix
            dry_run: If True, only return what would be changed without modifying data

        Returns:
            Dictionary with fix results
        """
        current_quality = self.assess_coordinate_quality(dataset.geometry)

        if current_quality['is_valid']:
            return {
                'status': 'no_fix_needed',
                'current_quality': current_quality,
                'message': 'Dataset coordinates are already valid'
            }

        # Attempt to derive new coordinates
        coordinate_fix = self.derive_coordinates_from_metadata(dataset)

        if not coordinate_fix:
            return {
                'status': 'fix_failed',
                'current_quality': current_quality,
                'message': 'Unable to derive valid coordinates from metadata'
            }

        if dry_run:
            return {
                'status': 'fix_available',
                'current_quality': current_quality,
                'proposed_fix': coordinate_fix,
                'message': f'Can fix using {coordinate_fix["search_term"]} (confidence: {coordinate_fix["confidence_score"]:.3f})'
            }

        # Apply the fix
        try:
            dataset.geometry = coordinate_fix['coordinates']
            dataset.updated_at = timezone.now()
            dataset.save(update_fields=['geometry', 'updated_at'])

            # Assess new quality
            new_quality = self.assess_coordinate_quality(dataset.geometry)

            return {
                'status': 'fixed',
                'current_quality': current_quality,
                'new_quality': new_quality,
                'applied_fix': coordinate_fix,
                'message': f'Successfully fixed coordinates using {coordinate_fix["search_term"]}'
            }

        except Exception as e:
            logger.error(f'Error applying coordinate fix to dataset {dataset.id}: {e}')
            return {
                'status': 'fix_error',
                'current_quality': current_quality,
                'proposed_fix': coordinate_fix,
                'error': str(e),
                'message': 'Error occurred while applying coordinate fix'
            }

    # Private helper methods

    def _extract_location_terms(self, dataset: LegacyDataset) -> List[str]:
        """Extract potential location terms from dataset metadata"""
        terms = []

        # Extract from title
        if dataset.title:
            title_terms = self._extract_terms_from_text(dataset.title)
            terms.extend(title_terms)

        # Extract from coverage area if available
        if hasattr(dataset, 'coverage_area') and dataset.coverage_area:
            terms.append(dataset.coverage_area.strip())

        # Extract from keywords
        if dataset.keywords:
            for keyword in dataset.keywords:
                if len(keyword) > 2 and keyword.lower() not in ['data', 'map', 'layer', 'gis']:
                    terms.append(keyword.strip())

        # Clean and deduplicate
        clean_terms = []
        for term in terms:
            clean_term = term.strip().title()
            if len(clean_term) >= 3 and clean_term not in clean_terms:
                clean_terms.append(clean_term)

        return clean_terms[:5]  # Limit to top 5 most relevant terms

    def _extract_terms_from_text(self, text: str) -> List[str]:
        """Extract location terms from text using patterns"""
        terms = []
        text_lower = text.lower()

        # Common location patterns
        patterns = [
            r'(\w+)\s+(?:area|region|district|county|city|town|village)',
            r'(?:area|region|district|county|city|town|village)\s+of\s+(\w+)',
            r'(\w+)\s+(?:uk|england|scotland|wales|ireland|britain)',
            r'(?:uk|england|scotland|wales|ireland|britain)\s+(\w+)',
            r'(\w+)\s+(?:council|authority|borough)',
            r'(?:council|authority|borough)\s+of\s+(\w+)',
        ]

        for pattern in patterns:
            matches = re.findall(pattern, text_lower)
            terms.extend(matches)

        return terms

    def _search_gazetteer_for_term(self, search_term: str) -> List[GlobalGazetteer]:
        """Search GlobalGazetteer for a specific term, prioritising valid coordinates"""
        from django.db import connection

        # Use raw SQL to prioritise entries with valid coordinates (not 0,0)
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id FROM datasets_globalgazetteer
                WHERE (
                    name ILIKE %s OR
                    display_name ILIKE %s OR
                    alternate_names::text ILIKE %s
                )
                AND coordinates IS NOT NULL
                AND search_tier <= 2
                ORDER BY
                    CASE WHEN ST_X(coordinates) = 0 AND ST_Y(coordinates) = 0 THEN 1 ELSE 0 END,
                    confidence_score DESC,
                    population DESC NULLS LAST
                LIMIT 10
            """, [f'%{search_term}%', f'%{search_term}%', f'%{search_term}%'])

            ids = [row[0] for row in cursor.fetchall()]

        # Get the actual objects maintaining the order
        if not ids:
            return []

        # Create a mapping to maintain order
        objects = GlobalGazetteer.objects.filter(id__in=ids)
        object_map = {obj.id: obj for obj in objects}

        return [object_map[id] for id in ids if id in object_map]

    def _calculate_match_confidence(self, gazetteer_entry: GlobalGazetteer, search_term: str, dataset: LegacyDataset) -> float:
        """Calculate confidence score for a gazetteer match"""
        confidence = 0.0

        # Heavily penalise null island coordinates (0,0)
        if gazetteer_entry.coordinates and gazetteer_entry.coordinates.x == 0.0 and gazetteer_entry.coordinates.y == 0.0:
            # Return very low confidence for null island coordinates
            return 0.1

        # Base confidence from gazetteer entry
        confidence += gazetteer_entry.confidence_score * 0.4

        # Name similarity
        from difflib import SequenceMatcher
        name_similarity = SequenceMatcher(None, search_term.lower(), gazetteer_entry.name.lower()).ratio()
        confidence += name_similarity * 0.3

        # Population boost (indicates importance)
        if gazetteer_entry.population:
            population_score = min(1.0, gazetteer_entry.population / 100000)
            confidence += population_score * 0.1

        # Search tier boost
        tier_score = (3 - gazetteer_entry.search_tier) / 2
        confidence += tier_score * 0.1

        # Feature type relevance
        if gazetteer_entry.place_type in ['city', 'town', 'village', 'region', 'county']:
            confidence += 0.1

        # Bonus for valid coordinates
        if gazetteer_entry.coordinates and not (gazetteer_entry.coordinates.x == 0.0 and gazetteer_entry.coordinates.y == 0.0):
            confidence += 0.2

        return min(1.0, confidence)

    def _generate_quality_recommendations(self, stats: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on quality statistics"""
        recommendations = []

        # High percentage of null island coordinates
        if stats['null_island_coordinates'] / max(1, stats['total_datasets']) > 0.1:
            recommendations.append(
                f"High number of null island coordinates ({stats['null_island_coordinates']}). "
                "Consider running coordinate fix command to improve data quality."
            )

        # Low overall quality
        if stats['average_quality_score'] < 0.5:
            recommendations.append(
                f"Low average coordinate quality ({stats['average_quality_score']:.2f}). "
                "Review data sources and harvesting processes."
            )

        # High percentage without geometry
        no_geometry_pct = stats['datasets_without_geometry'] / max(1, stats['total_datasets'])
        if no_geometry_pct > 0.2:
            recommendations.append(
                f"High percentage of datasets without geometry ({no_geometry_pct:.1%}). "
                "Consider implementing geometry derivation for these datasets."
            )

        # Source-specific recommendations
        for source_name, source_stats in stats['quality_by_source'].items():
            invalid_pct = source_stats['invalid'] / max(1, source_stats['total'])
            if invalid_pct > 0.3:
                recommendations.append(
                    f"Source '{source_name}' has high invalid coordinate rate ({invalid_pct:.1%}). "
                    "Review harvesting configuration for this source."
                )

        return recommendations

    def _categorise_overall_quality(self, average_score: float) -> str:
        """Categorise overall quality based on average score"""
        if average_score >= 0.8:
            return 'excellent'
        elif average_score >= 0.6:
            return 'good'
        elif average_score >= 0.4:
            return 'fair'
        elif average_score >= 0.2:
            return 'poor'
        else:
            return 'very_poor'