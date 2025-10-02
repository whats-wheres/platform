"""
Django management command to generate coordinate quality reports.

This command provides comprehensive analysis of coordinate quality across datasets,
including statistics, visualisations, and actionable recommendations.

Usage:
    python manage.py coordinate_quality_report
    python manage.py coordinate_quality_report --sources=os,usgs --output=report.json
    python manage.py coordinate_quality_report --detailed --export-csv
"""

import json
import csv
import logging
from typing import Dict, List, Optional
from datetime import datetime

from django.core.management.base import BaseCommand
from django.utils import timezone

from datasets.services.coordinate_quality_service import CoordinateQualityService
from core.models import DataSource

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Generate comprehensive coordinate quality reports'

    def add_arguments(self, parser):
        parser.add_argument(
            '--sources',
            type=str,
            nargs='+',
            help='Data sources to analyse (e.g., os, usgs, cmr)'
        )

        parser.add_argument(
            '--output',
            type=str,
            help='Output file path for JSON report'
        )

        parser.add_argument(
            '--export-csv',
            action='store_true',
            help='Export detailed dataset analysis to CSV'
        )

        parser.add_argument(
            '--detailed',
            action='store_true',
            help='Include detailed per-dataset analysis'
        )

        parser.add_argument(
            '--format',
            choices=['json', 'yaml', 'table'],
            default='table',
            help='Output format (default: table)'
        )

    def handle(self, *args, **options):
        """Main command execution"""
        self.quality_service = CoordinateQualityService()

        # Generate the report
        self.stdout.write('Generating coordinate quality report...')
        report = self.quality_service.get_coordinate_quality_report(options.get('sources'))

        if 'error' in report:
            self.stdout.write(
                self.style.ERROR(f'Error generating report: {report["error"]}')
            )
            return

        # Display report based on format
        if options['format'] == 'table':
            self.display_table_report(report)
        elif options['format'] == 'json':
            self.display_json_report(report)
        elif options['format'] == 'yaml':
            self.display_yaml_report(report)

        # Save to file if requested
        if options['output']:
            self.save_report_to_file(report, options['output'])

        # Export detailed CSV if requested
        if options['export_csv']:
            self.export_detailed_csv(options.get('sources'))

        # Display recommendations
        self.display_recommendations(report)

    def display_table_report(self, report: Dict):
        """Display report in table format"""
        stats = report['statistics']
        summary = report['summary']

        self.stdout.write('\n' + '=' * 80)
        self.stdout.write(self.style.SUCCESS('COORDINATE QUALITY REPORT'))
        self.stdout.write('=' * 80)

        # Summary statistics
        self.stdout.write('\nSUMMARY STATISTICS:')
        self.stdout.write(f'  Total Datasets: {stats["total_datasets"]:,}')
        self.stdout.write(f'  Datasets with Geometry: {stats["datasets_with_geometry"]:,}')
        self.stdout.write(f'  Datasets without Geometry: {stats["datasets_without_geometry"]:,}')
        self.stdout.write(f'  Average Quality Score: {stats["average_quality_score"]:.3f}')
        self.stdout.write(f'  Overall Quality: {summary["overall_quality"].title()}')

        # Quality breakdown
        self.stdout.write('\nQUALITY BREAKDOWN:')
        self.stdout.write(f'  High Quality: {stats["high_quality_coordinates"]:,}')
        self.stdout.write(f'  Medium Quality: {stats["medium_quality_coordinates"]:,}')
        self.stdout.write(f'  Low Quality: {stats["low_quality_coordinates"]:,}')
        self.stdout.write(f'  Invalid: {stats["invalid_coordinates"]:,}')

        # Specific issues
        self.stdout.write('\nSPECIFIC ISSUES:')
        self.stdout.write(f'  Null Island Coordinates: {stats["null_island_coordinates"]:,} ({summary["null_island_percentage"]:.1f}%)')
        self.stdout.write(f'  Datasets Needing Attention: {summary["datasets_needing_attention"]:,}')

        # Quality by source
        if stats['quality_by_source']:
            self.stdout.write('\nQUALITY BY DATA SOURCE:')
            for source_name, source_stats in stats['quality_by_source'].items():
                total = source_stats['total']
                invalid_pct = (source_stats['invalid'] / max(1, total)) * 100
                high_pct = (source_stats['high_quality'] / max(1, total)) * 100

                status_colour = self.style.SUCCESS if invalid_pct < 10 else \
                               self.style.WARNING if invalid_pct < 30 else \
                               self.style.ERROR

                self.stdout.write(
                    f'  {source_name}: {total:,} datasets, '
                    f'{high_pct:.1f}% high quality, '
                    + status_colour(f'{invalid_pct:.1f}% invalid')
                )

        # Common issues
        if stats['common_issues']:
            self.stdout.write('\nCOMMON ISSUES:')
            sorted_issues = sorted(stats['common_issues'].items(), key=lambda x: x[1], reverse=True)
            for issue, count in sorted_issues[:10]:  # Top 10 issues
                self.stdout.write(f'  {issue}: {count:,} datasets')

    def display_json_report(self, report: Dict):
        """Display report in JSON format"""
        self.stdout.write(json.dumps(report, indent=2, default=str))

    def display_yaml_report(self, report: Dict):
        """Display report in YAML format"""
        try:
            import yaml
            self.stdout.write(yaml.dump(report, default_flow_style=False))
        except ImportError:
            self.stdout.write(
                self.style.WARNING('PyYAML not installed. Falling back to JSON format.')
            )
            self.display_json_report(report)

    def save_report_to_file(self, report: Dict, file_path: str):
        """Save report to file"""
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, default=str)
            self.stdout.write(
                self.style.SUCCESS(f'Report saved to: {file_path}')
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error saving report: {e}')
            )

    def export_detailed_csv(self, source_names: Optional[List[str]]):
        """Export detailed dataset analysis to CSV"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        sources_suffix = '_' + '_'.join(source_names) if source_names else '_all'
        csv_file = f'coordinate_quality_detailed_{timestamp}{sources_suffix}.csv'

        try:
            from datasets.datasets_models import LegacyDataset

            # Build query
            query = LegacyDataset.objects.all()
            if source_names:
                query = query.filter(data_source__name__in=source_names)

            with open(csv_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'dataset_id', 'title', 'source', 'has_geometry',
                    'geometry_type', 'quality_score', 'confidence',
                    'issues', 'coordinates', 'area'
                ])

                processed = 0
                for dataset in query.iterator(chunk_size=1000):
                    # Assess coordinate quality
                    if dataset.geometry:
                        assessment = self.quality_service.assess_coordinate_quality(dataset.geometry)
                        has_geometry = True
                        geometry_type = assessment.get('geometry_type', 'unknown')
                        quality_score = assessment['quality_score']
                        confidence = assessment['confidence']
                        issues = ', '.join(assessment['issues'])

                        try:
                            if hasattr(dataset.geometry, 'x') and hasattr(dataset.geometry, 'y'):
                                coordinates = f'POINT({dataset.geometry.x} {dataset.geometry.y})'
                            else:
                                coordinates = str(dataset.geometry)[:100]  # Truncate long geometries

                            area = getattr(dataset.geometry, 'area', 0) if hasattr(dataset.geometry, 'area') else 0
                        except:
                            coordinates = 'ERROR'
                            area = 0
                    else:
                        has_geometry = False
                        geometry_type = 'none'
                        quality_score = 0.0
                        confidence = 'none'
                        issues = 'missing_geometry'
                        coordinates = 'none'
                        area = 0

                    writer.writerow([
                        dataset.id,
                        dataset.title[:100],  # Truncate long titles
                        dataset.data_source.name,
                        has_geometry,
                        geometry_type,
                        f'{quality_score:.3f}',
                        confidence,
                        issues,
                        coordinates,
                        area
                    ])

                    processed += 1
                    if processed % 1000 == 0:
                        self.stdout.write(f'Processed {processed} datasets...')

            self.stdout.write(
                self.style.SUCCESS(f'Detailed CSV exported to: {csv_file}')
            )

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error exporting CSV: {e}')
            )

    def display_recommendations(self, report: Dict):
        """Display recommendations"""
        recommendations = report.get('recommendations', [])

        if recommendations:
            self.stdout.write('\n' + '=' * 80)
            self.stdout.write(self.style.WARNING('RECOMMENDATIONS:'))
            self.stdout.write('=' * 80)

            for i, recommendation in enumerate(recommendations, 1):
                self.stdout.write(f'{i}. {recommendation}')
        else:
            self.stdout.write('\n' + self.style.SUCCESS('No specific recommendations - coordinate quality looks good!'))

        self.stdout.write('\n' + '=' * 80)