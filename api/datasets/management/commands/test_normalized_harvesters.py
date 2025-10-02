"""
Management command to test and validate the normalized harvester system.

This command provides comprehensive testing and validation of the updated
harvester system working with the normalized schema, including performance
benchmarks and data quality validation.
"""

import time
import logging
from typing import Dict, List, Any, Optional
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.conf import settings

from ...models.normalized_schema import (
    Dataset, DatasetCoverage, DatasetEndpoint, DatasetCountry,
    DatasetClassification, DatasetUsage, DatasetMetadata, Classification, Country
)
from ...harvesters.base_harvester import BaseHarvester
from ...harvesters.cmr_harvester import CMRHarvester
from ...harvesters.os_harvester import OSHarvester
from ...harvesters.usgs_harvester import USGSHarvester
from ...harvesters.normalized_dataset_parts import HarvestedDatasetParts
from ...harvesters.classification_mapper import ClassificationMapper
from ...harvesters.country_mapper import CountryMapper
from core.models import DataSource

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Test and validate the normalized harvester system'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--harvester',
            choices=['cmr', 'os', 'usgs', 'all'],
            default='all',
            help='Specific harvester to test (default: all)'
        )
        
        parser.add_argument(
            '--max-datasets',
            type=int,
            default=5,
            help='Maximum datasets to process per harvester (default: 5)'
        )
        
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Run tests without persisting to database'
        )
        
        parser.add_argument(
            '--performance-benchmark',
            action='store_true',
            help='Run performance benchmarks'
        )
        
        parser.add_argument(
            '--data-quality-check',
            action='store_true',
            help='Run data quality validation'
        )
        
        parser.add_argument(
            '--backward-compatibility',
            action='store_true',
            help='Test backward compatibility with existing system'
        )
    
    def handle(self, *args, **options):
        """Main command handler."""
        self.verbose = options['verbosity'] >= 2
        
        self.stdout.write(
            self.style.SUCCESS('Starting normalized harvester validation...')
        )
        
        try:
            # Run harvester tests
            results = self._run_harvester_tests(options)
            
            # Run optional tests
            if options['performance_benchmark']:
                self._run_performance_benchmarks(results, options)
            
            if options['data_quality_check']:
                self._validate_data_quality(results, options)
            
            if options['backward_compatibility']:
                self._test_backward_compatibility(results, options)
            
            # Generate final report
            self._generate_final_report(results, options)
            
        except Exception as e:
            logger.exception(f"Error during harvester validation: {e}")
            raise CommandError(f'Validation failed: {e}')
    
    def _get_test_configuration(self, options: Dict[str, Any]) -> Dict[str, Any]:
        """Get test configuration based on options."""
        return {
            'geo_mode': 'uk_only',
            'allowed_countries': ['GBR'],
            'allowed_bbox': [-8.74, 49.84, 1.96, 60.9],
            'max_results': options['max_datasets']
        }
    
    def _run_harvester_tests(self, options: Dict[str, Any]) -> Dict[str, Any]:
        """Run tests for selected harvesters."""
        results = {}
        test_config = self._get_test_configuration(options)
        
        # Define available harvesters
        harvesters = {
            'cmr': CMRHarvester,
            'os': OSHarvester,
            'usgs': USGSHarvester
        }
        
        # Determine which harvesters to test
        if options['harvester'] == 'all':
            test_harvesters = harvesters.items()
        else:
            test_harvesters = [(options['harvester'], harvesters[options['harvester']])]
        
        # Run tests for each harvester
        for name, harvester_class in test_harvesters:
            results[name] = self._test_harvester(name, harvester_class, test_config, options)
        
        return results
    
    def _test_harvester(self, name: str, harvester_class, config: Dict[str, Any], options: Dict[str, Any]) -> Dict[str, Any]:
        """Test a specific harvester."""
        self.stdout.write(f"\n{'='*50}")
        self.stdout.write(self.style.NOTICE(f'Testing {name} Harvester'))
        self.stdout.write(f"{'='*50}")
        
        results = {
            'harvester': name,
            'success': False,
            'datasets_discovered': 0,
            'datasets_processed': 0,
            'normalized_parts_created': 0,
            'errors': [],
            'warnings': [],
            'performance': {},
            'data_quality': {}
        }
        
        try:
            # Initialize harvester
            start_time = time.time()
            harvester = harvester_class(config)
            init_time = time.time() - start_time
            
            self.stdout.write(f"Initialized {name} harvester ({init_time:.3f}s)")
            
            # Test dataset discovery
            discovery_start = time.time()
            datasets = harvester.discover_datasets()
            discovery_time = time.time() - discovery_start
            
            results['datasets_discovered'] = len(datasets)
            results['performance']['discovery_time'] = discovery_time
            
            self.stdout.write(f"Discovered {len(datasets)} datasets ({discovery_time:.3f}s)")
            
            if not datasets:
                results['warnings'].append('No datasets discovered')
                return results
            
            # Test normalization process
            normalization_start = time.time()
            normalized_datasets = []
            
            for i, raw_metadata in enumerate(datasets[:options['max_datasets']]):
                try:
                    # Test new normalization method
                    parts = harvester.standardize_to_normalized_parts(raw_metadata)
                    normalized_datasets.append(parts)
                    
                    # Validate normalized parts
                    validation_errors = self._validate_normalized_parts(parts)
                    if validation_errors:
                        results['warnings'].extend(validation_errors)
                    
                    if self.verbose:
                        self.stdout.write(f"  Normalized dataset {i+1}: {parts.core_dataset.title}")
                        
                except Exception as e:
                    error_msg = f"Error normalizing dataset {i+1}: {e}"
                    results['errors'].append(error_msg)
                    logger.error(error_msg)
                    continue
            
            normalization_time = time.time() - normalization_start
            results['normalized_parts_created'] = len(normalized_datasets)
            results['performance']['normalization_time'] = normalization_time
            
            self.stdout.write(f"Created {len(normalized_datasets)} normalized dataset parts ({normalization_time:.3f}s)")
            
            # Test database operations (if not dry run)
            if not options['dry_run'] and normalized_datasets:
                db_start = time.time()
                processed_count = self._test_database_operations(harvester, normalized_datasets, results)
                db_time = time.time() - db_start
                
                results['datasets_processed'] = processed_count
                results['performance']['database_time'] = db_time
                
                self.stdout.write(f"Processed {processed_count} datasets in database ({db_time:.3f}s)")
            
            # Test endpoint generation
            self._test_endpoint_generation(normalized_datasets, results)
            
            # Test classification and country mapping
            self._test_classification_mapping(normalized_datasets, results)
            self._test_country_mapping(normalized_datasets, results)
            
            results['success'] = True
            self.stdout.write(self.style.SUCCESS(f"{name} harvester validation completed successfully"))
            
        except Exception as e:
            error_msg = f"Error testing {name} harvester: {e}"
            results['errors'].append(error_msg)
            logger.exception(error_msg)
            self.stdout.write(self.style.ERROR(error_msg))
        
        return results
    
    def _validate_normalized_parts(self, parts: HarvestedDatasetParts) -> List[str]:
        """Validate normalized dataset parts."""
        errors = []
        
        # Validate core dataset
        if not parts.core_dataset.title:
            errors.append("Missing dataset title")
        
        if not parts.core_dataset.external_id:
            errors.append("Missing external ID")
        
        # Validate endpoints
        if not parts.endpoints:
            errors.append("No endpoints defined")
        else:
            primary_endpoints = [e for e in parts.endpoints if e.is_primary]
            if len(primary_endpoints) != 1:
                errors.append(f"Expected exactly 1 primary endpoint, got {len(primary_endpoints)}")
            
            for i, endpoint in enumerate(parts.endpoints):
                if not endpoint.url:
                    errors.append(f"Endpoint {i+1} missing URL")
                if not endpoint.method:
                    errors.append(f"Endpoint {i+1} missing method")
        
        # Validate countries
        for i, country in enumerate(parts.countries):
            if not country.country_code or len(country.country_code) != 3:
                errors.append(f"Country {i+1} invalid country code: {country.country_code}")
        
        # Validate classifications
        for i, classification in enumerate(parts.classifications):
            if not classification.scheme:
                errors.append(f"Classification {i+1} missing scheme")
            if not classification.code:
                errors.append(f"Classification {i+1} missing code")
        
        return errors
    
    def _test_database_operations(self, harvester: BaseHarvester, normalized_datasets: List[HarvestedDatasetParts], results: Dict[str, Any]) -> int:
        """Test database operations with normalized datasets."""
        processed_count = 0
        data_source = harvester.get_or_create_data_source()
        
        for parts in normalized_datasets[:3]:  # Test first 3 datasets
            try:
                with transaction.atomic():
                    dataset, created = harvester._upsert_normalized_dataset(data_source, parts)
                    
                    # Verify all related objects were created
                    self._verify_dataset_relations(dataset, parts, results)
                    
                    processed_count += 1
                    
                    if self.verbose:
                        action = "Created" if created else "Updated"
                        self.stdout.write(f"  {action} dataset: {dataset.title}")
                        
            except Exception as e:
                error_msg = f"Database operation failed for {parts.core_dataset.title}: {e}"
                results['errors'].append(error_msg)
                logger.error(error_msg)
                continue
        
        return processed_count
    
    def _verify_dataset_relations(self, dataset: Dataset, parts: HarvestedDatasetParts, results: Dict[str, Any]):
        """Verify that all expected related objects were created."""
        # Check endpoints
        endpoint_count = DatasetEndpoint.objects.filter(dataset=dataset).count()
        expected_endpoints = len(parts.endpoints)
        
        if endpoint_count != expected_endpoints:
            results['warnings'].append(
                f"Expected {expected_endpoints} endpoints, found {endpoint_count} for dataset {dataset.title}"
            )
        
        # Check countries
        country_count = DatasetCountry.objects.filter(dataset=dataset).count()
        expected_countries = len(parts.countries)
        
        if country_count != expected_countries:
            results['warnings'].append(
                f"Expected {expected_countries} countries, found {country_count} for dataset {dataset.title}"
            )
        
        # Check classifications
        classification_count = DatasetClassification.objects.filter(dataset=dataset).count()
        expected_classifications = len(parts.classifications)
        
        if classification_count != expected_classifications:
            results['warnings'].append(
                f"Expected {expected_classifications} classifications, found {classification_count} for dataset {dataset.title}"
            )
        
        # Check required one-to-one relationships
        if not hasattr(dataset, 'usage'):
            results['errors'].append(f"Missing DatasetUsage for dataset {dataset.title}")
        
        if not hasattr(dataset, 'metadata'):
            results['errors'].append(f"Missing DatasetMetadata for dataset {dataset.title}")
    
    def _test_endpoint_generation(self, normalized_datasets: List[HarvestedDatasetParts], results: Dict[str, Any]):
        """Test endpoint generation quality."""
        total_endpoints = 0
        primary_endpoints = 0
        method_counts = {}
        
        for parts in normalized_datasets:
            total_endpoints += len(parts.endpoints)
            
            for endpoint in parts.endpoints:
                if endpoint.is_primary:
                    primary_endpoints += 1
                
                method_counts[endpoint.method] = method_counts.get(endpoint.method, 0) + 1
        
        results['data_quality']['endpoints'] = {
            'total_endpoints': total_endpoints,
            'primary_endpoints': primary_endpoints,
            'method_distribution': method_counts,
            'avg_endpoints_per_dataset': total_endpoints / len(normalized_datasets) if normalized_datasets else 0
        }
        
        self.stdout.write(f"  Endpoints: {total_endpoints} total, {primary_endpoints} primary")
        if self.verbose:
            for method, count in method_counts.items():
                self.stdout.write(f"    {method}: {count}")
    
    def _test_classification_mapping(self, normalized_datasets: List[HarvestedDatasetParts], results: Dict[str, Any]):
        """Test classification mapping quality."""
        total_classifications = 0
        scheme_counts = {}
        confidence_scores = []
        
        for parts in normalized_datasets:
            total_classifications += len(parts.classifications)
            
            for classification in parts.classifications:
                scheme_counts[classification.scheme] = scheme_counts.get(classification.scheme, 0) + 1
                
                if classification.confidence:
                    confidence_scores.append(float(classification.confidence))
        
        avg_confidence = sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0
        
        results['data_quality']['classifications'] = {
            'total_classifications': total_classifications,
            'scheme_distribution': scheme_counts,
            'average_confidence': avg_confidence,
            'avg_classifications_per_dataset': total_classifications / len(normalized_datasets) if normalized_datasets else 0
        }
        
        self.stdout.write(f"  Classifications: {total_classifications} total, avg confidence: {avg_confidence:.2f}")
    
    def _test_country_mapping(self, normalized_datasets: List[HarvestedDatasetParts], results: Dict[str, Any]):
        """Test country mapping quality."""
        total_countries = 0
        country_codes = set()
        coverage_percentages = []
        
        for parts in normalized_datasets:
            total_countries += len(parts.countries)
            
            for country in parts.countries:
                country_codes.add(country.country_code)
                
                if country.coverage_percent:
                    coverage_percentages.append(float(country.coverage_percent))
        
        avg_coverage = sum(coverage_percentages) / len(coverage_percentages) if coverage_percentages else 0
        
        results['data_quality']['countries'] = {
            'total_country_relations': total_countries,
            'unique_countries': len(country_codes),
            'country_codes': list(country_codes),
            'average_coverage_percent': avg_coverage,
            'avg_countries_per_dataset': total_countries / len(normalized_datasets) if normalized_datasets else 0
        }
        
        self.stdout.write(f"  Countries: {total_countries} relations, {len(country_codes)} unique countries")
    
    def _run_performance_benchmarks(self, results: Dict[str, Any], options: Dict[str, Any]):
        """Run performance benchmarks."""
        self.stdout.write(f"\n{'='*50}")
        self.stdout.write(self.style.NOTICE('Performance Benchmarks'))
        self.stdout.write(f"{'='*50}")
        
        for harvester_name, result in results.items():
            if 'performance' in result:
                perf = result['performance']
                self.stdout.write(f"\n{harvester_name.upper()} Performance:")
                
                if 'discovery_time' in perf:
                    datasets_per_sec = result['datasets_discovered'] / perf['discovery_time'] if perf['discovery_time'] > 0 else 0
                    self.stdout.write(f"  Discovery: {perf['discovery_time']:.3f}s ({datasets_per_sec:.1f} datasets/sec)")
                
                if 'normalization_time' in perf:
                    norm_per_sec = result['normalized_parts_created'] / perf['normalization_time'] if perf['normalization_time'] > 0 else 0
                    self.stdout.write(f"  Normalization: {perf['normalization_time']:.3f}s ({norm_per_sec:.1f} datasets/sec)")
                
                if 'database_time' in perf:
                    db_per_sec = result['datasets_processed'] / perf['database_time'] if perf['database_time'] > 0 else 0
                    self.stdout.write(f"  Database ops: {perf['database_time']:.3f}s ({db_per_sec:.1f} datasets/sec)")
    
    def _validate_data_quality(self, results: Dict[str, Any], options: Dict[str, Any]):
        """Run comprehensive data validation checks."""
        self.stdout.write(f"\n{'='*50}")
        self.stdout.write(self.style.NOTICE('Data Quality Validation'))
        self.stdout.write(f"{'='*50}")
        
        for harvester_name, result in results.items():
            if 'data_quality' in result:
                quality = result['data_quality']
                self.stdout.write(f"\n{harvester_name.upper()} Data Quality:")
                
                if 'endpoints' in quality:
                    ep = quality['endpoints']
                    self.stdout.write(f"  Endpoints: {ep['avg_endpoints_per_dataset']:.1f} avg per dataset")
                    
                    if ep['primary_endpoints'] != result['normalized_parts_created']:
                        self.stdout.write(self.style.WARNING("    Warning: Not all datasets have exactly one primary endpoint"))
                
                if 'classifications' in quality:
                    cls = quality['classifications']
                    self.stdout.write(f"  Classifications: {cls['avg_classifications_per_dataset']:.1f} avg per dataset")
                    self.stdout.write(f"    Confidence score: {cls['average_confidence']:.2f}")
                
                if 'countries' in quality:
                    co = quality['countries']
                    self.stdout.write(f"  Countries: {co['avg_countries_per_dataset']:.1f} avg per dataset")
                    if co['average_coverage_percent'] > 0:
                        self.stdout.write(f"    Avg coverage: {co['average_coverage_percent']:.1f}%")
    
    def _test_backward_compatibility(self, results: Dict[str, Any], options: Dict[str, Any]):
        """Test backward compatibility with existing system."""
        self.stdout.write(f"\n{'='*50}")
        self.stdout.write(self.style.NOTICE('Backward Compatibility Test'))
        self.stdout.write(f"{'='*50}")
        
        # Test that old standardize_metadata method still works
        test_config = self._get_test_configuration(options)
        
        harvesters = [
            ('OS', OSHarvester(test_config)),
            ('CMR', CMRHarvester(test_config)),
            ('USGS', USGSHarvester(test_config))
        ]
        
        for name, harvester in harvesters:
            try:
                # Get sample dataset
                datasets = harvester.discover_datasets()
                if not datasets:
                    continue
                
                sample_dataset = datasets[0]
                
                # Test old method
                old_metadata = harvester.standardize_metadata(sample_dataset)
                
                # Test new method
                new_parts = harvester.standardize_to_normalized_parts(sample_dataset)
                
                # Verify compatibility
                compatibility_issues = []
                
                # Check that core fields match
                if old_metadata.get('title') != new_parts.core_dataset.title:
                    compatibility_issues.append("Title mismatch")
                
                if old_metadata.get('external_id') != new_parts.core_dataset.external_id:
                    compatibility_issues.append("External ID mismatch")
                
                if compatibility_issues:
                    self.stdout.write(self.style.WARNING(f"  {name}: {', '.join(compatibility_issues)}"))
                else:
                    self.stdout.write(self.style.SUCCESS(f"  {name}: Compatible"))
                    
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"  {name}: Error testing compatibility: {e}"))
    
    def _generate_final_report(self, results: Dict[str, Any], options: Dict[str, Any]):
        """Generate final validation report."""
        self.stdout.write(f"\n{'='*50}")
        self.stdout.write(self.style.SUCCESS('VALIDATION SUMMARY'))
        self.stdout.write(f"{'='*50}")
        
        total_datasets_discovered = 0
        total_datasets_processed = 0
        total_errors = 0
        total_warnings = 0
        successful_harvesters = 0
        
        for harvester_name, result in results.items():
            self.stdout.write(f"\n{harvester_name.upper()}:")
            
            if result['success']:
                self.stdout.write(self.style.SUCCESS("  Status: PASSED"))
                successful_harvesters += 1
            else:
                self.stdout.write(self.style.ERROR("  Status: FAILED"))
            
            self.stdout.write(f"  Datasets discovered: {result['datasets_discovered']}")
            self.stdout.write(f"  Datasets processed: {result['datasets_processed']}")
            self.stdout.write(f"  Normalized parts created: {result['normalized_parts_created']}")
            
            if result['errors']:
                self.stdout.write(self.style.ERROR(f"  Errors: {len(result['errors'])}"))
                for error in result['errors'][:3]:  # Show first 3 errors
                    self.stdout.write(f"    - {error}")
                if len(result['errors']) > 3:
                    self.stdout.write(f"    ... and {len(result['errors']) - 3} more")
            
            if result['warnings']:
                self.stdout.write(self.style.WARNING(f"  Warnings: {len(result['warnings'])}"))
            
            total_datasets_discovered += result['datasets_discovered']
            total_datasets_processed += result['datasets_processed']
            total_errors += len(result['errors'])
            total_warnings += len(result['warnings'])
        
        # Overall summary
        self.stdout.write(f"\nOVERALL RESULTS:")
        self.stdout.write(f"  Harvesters tested: {len(results)}")
        self.stdout.write(f"  Successful: {successful_harvesters}")
        self.stdout.write(f"  Total datasets discovered: {total_datasets_discovered}")
        self.stdout.write(f"  Total datasets processed: {total_datasets_processed}")
        self.stdout.write(f"  Total errors: {total_errors}")
        self.stdout.write(f"  Total warnings: {total_warnings}")
        
        if successful_harvesters == len(results) and total_errors == 0:
            self.stdout.write(self.style.SUCCESS('\nAll tests passed! Normalized harvester system is ready for deployment.'))
        elif successful_harvesters > 0:
            self.stdout.write(self.style.WARNING('\nSome tests passed with warnings. Review issues before deployment.'))
        else:
            self.stdout.write(self.style.ERROR('\nValidation failed. Critical issues need to be resolved.'))
            
        if options['dry_run']:
            self.stdout.write(self.style.NOTICE('\nNote: This was a dry run. No data was persisted to the database.'))