"""
Django management command to fix datasets with invalid coordinates using GlobalGazetteer data.

This command identifies datasets with invalid coordinates (e.g., POINT(0 0)) and attempts to derive
proper coordinates using GlobalGazetteer entries based on title, coverage area, and location keywords.

Usage:
    python manage.py fix_invalid_dataset_coordinates
    python manage.py fix_invalid_dataset_coordinates --dry-run
    python manage.py fix_invalid_dataset_coordinates --sources=os,usgs --batch-size=100
"""

import logging
import time
import csv
import os
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db.models import Q
from django.utils import timezone

from datasets.models import GlobalGazetteer
from datasets.datasets_models import LegacyDataset
from core.models import DataSource

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Fix datasets with invalid coordinates using GlobalGazetteer data'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be fixed without making changes'
        )

        parser.add_argument(
            '--sources',
            type=str,
            nargs='+',
            help='Data sources to process (e.g., os, usgs, cmr)'
        )

        parser.add_argument(
            '--batch-size',
            type=int,
            default=50,
            help='Number of datasets to process per batch (default: 50)'
        )

        parser.add_argument(
            '--max-datasets',
            type=int,
            help='Maximum number of datasets to process (for testing)'
        )

        parser.add_argument(
            '--output-csv',
            type=str,
            help='Output CSV file for coordinate fixes (optional)'
        )

        parser.add_argument(
            '--confidence-threshold',
            type=float,
            default=0.7,
            help='Minimum confidence score for coordinate fixes (default: 0.7)'
        )

    def handle(self, *args, **options):
        """Main command execution"""
        self.dry_run = options['dry_run']
        self.batch_size = options['batch_size']
        self.max_datasets = options['max_datasets']
        self.confidence_threshold = options['confidence_threshold']

        # Setup CSV output if requested
        self.csv_writer = None
        if options['output_csv']:
            csv_file = open(options['output_csv'], 'w', newline='', encoding='utf-8')
            self.csv_writer = csv.writer(csv_file)
            self.csv_writer.writerow([
                'dataset_id', 'title', 'source', 'original_coords', 'new_coords',
                'match_type', 'confidence_score', 'gazetteer_entry', 'status'
            ])

        try:
            # Get datasets with invalid coordinates
            invalid_datasets = self.find_datasets_with_invalid_coordinates(options.get('sources'))

            if not invalid_datasets:
                self.stdout.write(self.style.SUCCESS('No datasets with invalid coordinates found.'))
                return

            self.stdout.write(f'Found {len(invalid_datasets)} datasets with invalid coordinates')

            # Process datasets in batches
            total_fixed = 0
            total_failed = 0

            for i in range(0, len(invalid_datasets), self.batch_size):
                batch = invalid_datasets[i:i + self.batch_size]
                batch_fixed, batch_failed = self.process_batch(batch)
                total_fixed += batch_fixed
                total_failed += batch_failed

                self.stdout.write(
                    f'Processed batch {i//self.batch_size + 1}: '
                    f'{batch_fixed} fixed, {batch_failed} failed'
                )

                # Check if we've reached the maximum
                if self.max_datasets and total_fixed >= self.max_datasets:
                    break

            # Summary
            action = "Would fix" if self.dry_run else "Fixed"
            self.stdout.write(
                self.style.SUCCESS(
                    f'\nSummary:\n'
                    f'  {action}: {total_fixed} datasets\n'
                    f'  Failed: {total_failed} datasets\n'
                    f'  Total processed: {total_fixed + total_failed}'
                )
            )

        finally:
            if self.csv_writer:
                csv_file.close()

    def find_datasets_with_invalid_coordinates(self, source_names: Optional[List[str]]) -> List[LegacyDataset]:
        """Find datasets with invalid coordinates"""
        self.stdout.write('Identifying datasets with invalid coordinates...')

        # Base query for datasets with geometry
        query = LegacyDataset.objects.filter(geometry__isnull=False)

        # Filter by sources if specified
        if source_names:
            query = query.filter(data_source__name__in=source_names)

        invalid_datasets = []

        # Check for POINT(0 0) coordinates
        for dataset in query.iterator(chunk_size=1000):
            if self.has_invalid_coordinates(dataset.geometry):
                invalid_datasets.append(dataset)

        return invalid_datasets

    def has_invalid_coordinates(self, geometry) -> bool:
        """Check if geometry has invalid coordinates"""
        if not geometry:
            return True

        try:
            # Check for POINT(0 0)
            if hasattr(geometry, 'x') and hasattr(geometry, 'y'):
                if geometry.x == 0.0 and geometry.y == 0.0:
                    return True

            # Check for other invalid coordinate patterns
            if hasattr(geometry, 'coords'):
                coords = geometry.coords
                if coords and len(coords) > 0:
                    x, y = coords[0][:2]
                    if x == 0.0 and y == 0.0:
                        return True

            # Check for invalid extent
            if hasattr(geometry, 'extent'):
                extent = geometry.extent
                if extent and all(coord == 0.0 for coord in extent):
                    return True

            return False

        except Exception:
            return True

    def process_batch(self, datasets: List[LegacyDataset]) -> Tuple[int, int]:
        """Process a batch of datasets"""
        fixed_count = 0
        failed_count = 0

        for dataset in datasets:
            try:
                coordinate_fix = self.find_coordinate_fix(dataset)

                if coordinate_fix:
                    if coordinate_fix['confidence_score'] >= self.confidence_threshold:
                        if not self.dry_run:
                            self.apply_coordinate_fix(dataset, coordinate_fix)

                        self.log_coordinate_fix(dataset, coordinate_fix, 'fixed')
                        fixed_count += 1
                    else:
                        self.log_coordinate_fix(dataset, coordinate_fix, 'low_confidence')
                        failed_count += 1
                else:
                    self.log_coordinate_fix(dataset, None, 'no_match')
                    failed_count += 1

            except Exception as e:
                logger.error(f'Error processing dataset {dataset.id}: {e}')
                self.log_coordinate_fix(dataset, None, f'error: {str(e)}')
                failed_count += 1

        return fixed_count, failed_count

    def find_coordinate_fix(self, dataset: LegacyDataset) -> Optional[Dict]:
        """Find coordinate fix for a dataset using GlobalGazetteer"""
        search_terms = self.extract_location_terms(dataset)

        for term in search_terms:
            gazetteer_matches = self.search_gazetteer(term, dataset)

            if gazetteer_matches:
                best_match = self.select_best_match(gazetteer_matches, dataset, term)
                if best_match:
                    return {
                        'coordinates': best_match['coordinates'],
                        'match_type': best_match['match_type'],
                        'confidence_score': best_match['confidence_score'],
                        'gazetteer_entry': best_match['gazetteer_entry'],
                        'search_term': term
                    }

        return None

    def extract_location_terms(self, dataset: LegacyDataset) -> List[str]:
        """Extract potential location terms from dataset metadata"""
        terms = []

        # Title-based extraction
        if dataset.title:
            title = dataset.title.lower()

            # Extract location names from common patterns
            location_patterns = [
                r'(\w+)\s+(?:area|region|district|county|city|town)',
                r'(?:area|region|district|county|city|town)\s+of\s+(\w+)',
                r'(\w+)\s+(?:uk|england|scotland|wales|ireland)',
                r'(?:uk|england|scotland|wales|ireland)\s+(\w+)',
            ]

            import re
            for pattern in location_patterns:
                matches = re.findall(pattern, title)
                terms.extend(matches)

        # Coverage area
        if hasattr(dataset, 'coverage_area') and dataset.coverage_area:
            terms.append(dataset.coverage_area.strip())

        # Keywords
        if dataset.keywords:
            for keyword in dataset.keywords:
                if len(keyword) > 3 and keyword.lower() not in ['data', 'map', 'layer']:
                    terms.append(keyword.strip())

        # Clean and deduplicate terms
        clean_terms = []
        for term in terms:
            clean_term = term.strip().title()
            if len(clean_term) >= 3 and clean_term not in clean_terms:
                clean_terms.append(clean_term)

        return clean_terms[:5]  # Limit to top 5 terms

    def search_gazetteer(self, search_term: str, dataset: LegacyDataset) -> List[Dict]:
        """Search GlobalGazetteer for matches"""
        matches = []

        # Search by name
        name_matches = GlobalGazetteer.objects.filter(
            Q(name__icontains=search_term) |
            Q(display_name__icontains=search_term) |
            Q(alternate_names__icontains=search_term)
        ).filter(
            coordinates__isnull=False,
            search_tier__lte=2  # Focus on high-quality entries
        ).order_by('-confidence_score', '-population')[:10]

        for match in name_matches:
            matches.append({
                'gazetteer_entry': match,
                'coordinates': match.coordinates,
                'match_type': 'name_match',
                'confidence_score': self.calculate_confidence(match, search_term, dataset)
            })

        return matches

    def select_best_match(self, matches: List[Dict], dataset: LegacyDataset, search_term: str) -> Optional[Dict]:
        """Select the best match from gazetteer results"""
        if not matches:
            return None

        # Sort by confidence score
        matches.sort(key=lambda x: x['confidence_score'], reverse=True)

        best_match = matches[0]

        # Additional validation
        if best_match['confidence_score'] >= self.confidence_threshold:
            return best_match

        return None

    def calculate_confidence(self, gazetteer_entry: GlobalGazetteer, search_term: str, dataset: LegacyDataset) -> float:
        """Calculate confidence score for a gazetteer match"""
        confidence = 0.0

        # Base confidence from gazetteer entry
        confidence += gazetteer_entry.confidence_score * 0.4

        # Name similarity
        name_similarity = self.calculate_string_similarity(search_term.lower(), gazetteer_entry.name.lower())
        confidence += name_similarity * 0.3

        # Population boost (indicates importance)
        if gazetteer_entry.population:
            population_score = min(1.0, gazetteer_entry.population / 100000)  # Normalize to 100k
            confidence += population_score * 0.1

        # Search tier boost (higher tier = more important)
        tier_score = (3 - gazetteer_entry.search_tier) / 2  # Convert 1-3 to 1-0
        confidence += tier_score * 0.1

        # Feature type relevance
        if gazetteer_entry.place_type in ['city', 'town', 'village', 'region', 'county']:
            confidence += 0.1

        return min(1.0, confidence)

    def calculate_string_similarity(self, str1: str, str2: str) -> float:
        """Calculate string similarity using simple ratio"""
        from difflib import SequenceMatcher
        return SequenceMatcher(None, str1, str2).ratio()

    def apply_coordinate_fix(self, dataset: LegacyDataset, coordinate_fix: Dict):
        """Apply coordinate fix to dataset"""
        with transaction.atomic():
            dataset.geometry = coordinate_fix['coordinates']
            dataset.updated_at = timezone.now()
            dataset.save(update_fields=['geometry', 'updated_at'])

    def log_coordinate_fix(self, dataset: LegacyDataset, coordinate_fix: Optional[Dict], status: str):
        """Log coordinate fix to CSV and console"""
        original_coords = 'POINT(0 0)'
        if dataset.geometry:
            try:
                original_coords = f'POINT({dataset.geometry.x} {dataset.geometry.y})'
            except:
                original_coords = str(dataset.geometry)

        new_coords = ''
        match_type = ''
        confidence_score = ''
        gazetteer_entry = ''

        if coordinate_fix:
            try:
                coords = coordinate_fix['coordinates']
                new_coords = f'POINT({coords.x} {coords.y})'
                match_type = coordinate_fix['match_type']
                confidence_score = f"{coordinate_fix['confidence_score']:.3f}"
                gazetteer_entry = coordinate_fix['gazetteer_entry'].name
            except:
                new_coords = str(coordinate_fix.get('coordinates', ''))

        # CSV logging
        if self.csv_writer:
            self.csv_writer.writerow([
                dataset.id,
                dataset.title[:100],  # Truncate long titles
                dataset.data_source.name,
                original_coords,
                new_coords,
                match_type,
                confidence_score,
                gazetteer_entry,
                status
            ])

        # Console logging for significant fixes
        if status == 'fixed':
            self.stdout.write(
                f'Fixed dataset {dataset.id}: "{dataset.title[:50]}" -> {gazetteer_entry}'
            )