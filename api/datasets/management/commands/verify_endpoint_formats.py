"""
Django management command to verify endpoint formats.

This command provides manual verification of dataset endpoint formats,
allowing administrators to verify specific endpoints, datasets, or bulk verify
endpoints by status.

Usage examples:
    python manage.py verify_endpoint_formats --endpoint-id 123
    python manage.py verify_endpoint_formats --dataset-id 456
    python manage.py verify_endpoint_formats --status pending --batch-size 10
    python manage.py verify_endpoint_formats --all --limit 100
    python manage.py verify_endpoint_formats --failed-only --retry
"""

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.db import models
from typing import List, Dict, Any, Optional
import logging
import time

from datasets.models.normalized_schema import DatasetEndpoint, Dataset
from datasets.tasks import (
    start_endpoint_verification,
    start_dataset_verification,
    start_bulk_verification
)
from datasets.utils.format_verifier import verify_endpoint_formats, VerificationConfig

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = """
    Verify formats for dataset endpoints.

    Supports:
    - Single endpoint verification by ID
    - All endpoints for a specific dataset
    - Bulk verification by status (pending, failed, verified)
    - Manual synchronous verification without Celery

    Results are stored in the DatasetEndpoint verification fields.
    """

    def add_arguments(self, parser):
        # Target specification (mutually exclusive)
        target_group = parser.add_mutually_exclusive_group(required=True)
        target_group.add_argument(
            '--endpoint-id',
            type=int,
            help='Verify specific endpoint by ID'
        )
        target_group.add_argument(
            '--dataset-id',
            type=int,
            help='Verify all endpoints for specific dataset'
        )
        target_group.add_argument(
            '--status',
            choices=['pending', 'verified', 'failed', 'skipped'],
            help='Verify endpoints with specific verification status'
        )
        target_group.add_argument(
            '--all',
            action='store_true',
            help='Verify all endpoints'
        )
        target_group.add_argument(
            '--failed-only',
            action='store_true',
            help='Verify only failed endpoints'
        )

        # Processing options
        parser.add_argument(
            '--sync',
            action='store_true',
            help='Run verification synchronously (without Celery)'
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=50,
            help='Batch size for bulk operations (default: 50)'
        )
        parser.add_argument(
            '--limit',
            type=int,
            help='Limit number of endpoints to process'
        )
        parser.add_argument(
            '--timeout',
            type=int,
            default=30,
            help='Timeout for verification requests in seconds (default: 30)'
        )
        parser.add_argument(
            '--delay',
            type=int,
            default=1,
            help='Delay between verification requests in seconds (default: 1)'
        )
        parser.add_argument(
            '--retry',
            action='store_true',
            help='Reset failed endpoints to pending before verification'
        )

        # Output options
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Show detailed verification results'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be verified without actually running verification'
        )

    def handle(self, *args, **options):
        start_time = timezone.now()

        try:
            if options['endpoint_id']:
                return self._verify_single_endpoint(options)
            elif options['dataset_id']:
                return self._verify_dataset_endpoints(options)
            elif options['status']:
                return self._verify_by_status(options)
            elif options['all']:
                return self._verify_all_endpoints(options)
            elif options['failed_only']:
                return self._verify_failed_endpoints(options)

        except Exception as e:
            logger.exception(f"Verification command failed: {e}")
            raise CommandError(f"Verification failed: {e}")
        finally:
            duration = (timezone.now() - start_time).total_seconds()
            self.stdout.write(f"Command completed in {duration:.2f} seconds")

    def _verify_single_endpoint(self, options):
        """Verify a single endpoint by ID."""
        endpoint_id = options['endpoint_id']

        try:
            endpoint = DatasetEndpoint.objects.get(id=endpoint_id)
        except DatasetEndpoint.DoesNotExist:
            raise CommandError(f"Endpoint {endpoint_id} not found")

        self.stdout.write(f"Verifying endpoint {endpoint_id}: {endpoint.method} - {endpoint.url}")

        if options['dry_run']:
            self.stdout.write("DRY RUN: Would verify this endpoint")
            return

        if options['sync']:
            result = self._verify_endpoint_sync(endpoint, options)
            self._display_verification_result(endpoint, result)
        else:
            task = start_endpoint_verification(endpoint_id)
            self.stdout.write(f"Verification task started: {getattr(task, 'id', 'N/A')}")

    def _verify_dataset_endpoints(self, options):
        """Verify all endpoints for a specific dataset."""
        dataset_id = options['dataset_id']

        try:
            dataset = Dataset.objects.get(id=dataset_id)
        except Dataset.DoesNotExist:
            raise CommandError(f"Dataset {dataset_id} not found")

        endpoints = DatasetEndpoint.objects.filter(dataset=dataset)
        endpoint_count = endpoints.count()

        self.stdout.write(f"Verifying {endpoint_count} endpoints for dataset: {dataset.title}")

        if options['dry_run']:
            for endpoint in endpoints:
                self.stdout.write(f"  - {endpoint.method}: {endpoint.url}")
            return

        if options['sync']:
            results = []
            for endpoint in endpoints:
                result = self._verify_endpoint_sync(endpoint, options)
                results.append((endpoint, result))
                if options['verbose']:
                    self._display_verification_result(endpoint, result)
                if options['delay'] > 0:
                    time.sleep(options['delay'])

            self._display_summary(results)
        else:
            task = start_dataset_verification(dataset_id)
            self.stdout.write(f"Dataset verification task started: {getattr(task, 'id', 'N/A')}")

    def _verify_by_status(self, options):
        """Verify endpoints with specific status."""
        status = options['status']

        queryset = DatasetEndpoint.objects.filter(verification_status=status)

        if options['limit']:
            queryset = queryset[:options['limit']]

        endpoint_count = queryset.count()
        self.stdout.write(f"Found {endpoint_count} endpoints with status '{status}'")

        if options['dry_run']:
            for endpoint in queryset[:10]:  # Show first 10
                self.stdout.write(f"  - {endpoint.id}: {endpoint.method} - {endpoint.url}")
            if endpoint_count > 10:
                self.stdout.write(f"  ... and {endpoint_count - 10} more")
            return

        if options['sync']:
            self._verify_endpoints_sync(queryset, options)
        else:
            endpoint_ids = list(queryset.values_list('id', flat=True))
            task = start_bulk_verification(
                endpoint_ids=endpoint_ids,
                batch_size=options['batch_size']
            )
            self.stdout.write(f"Bulk verification task started: {getattr(task, 'id', 'N/A')}")

    def _verify_all_endpoints(self, options):
        """Verify all endpoints."""
        queryset = DatasetEndpoint.objects.all()

        if options['limit']:
            queryset = queryset[:options['limit']]

        endpoint_count = queryset.count()
        self.stdout.write(f"Verifying all {endpoint_count} endpoints")

        if options['dry_run']:
            self.stdout.write(f"DRY RUN: Would verify {endpoint_count} endpoints")
            return

        if options['sync']:
            self._verify_endpoints_sync(queryset, options)
        else:
            endpoint_ids = list(queryset.values_list('id', flat=True))
            task = start_bulk_verification(
                endpoint_ids=endpoint_ids,
                batch_size=options['batch_size']
            )
            self.stdout.write(f"Bulk verification task started: {getattr(task, 'id', 'N/A')}")

    def _verify_failed_endpoints(self, options):
        """Verify only failed endpoints."""
        queryset = DatasetEndpoint.objects.filter(verification_status='failed')

        if options['retry']:
            # Reset failed endpoints to pending
            reset_count = queryset.update(
                verification_status='pending',
                verification_error='',
                verified_formats=[],
                verification_response_time_ms=None
            )
            self.stdout.write(f"Reset {reset_count} failed endpoints to pending")

        if options['limit']:
            queryset = queryset[:options['limit']]

        endpoint_count = queryset.count()
        self.stdout.write(f"Verifying {endpoint_count} failed endpoints")

        if options['dry_run']:
            for endpoint in queryset[:10]:  # Show first 10
                self.stdout.write(f"  - {endpoint.id}: {endpoint.method} - {endpoint.url}")
                if endpoint.verification_error:
                    self.stdout.write(f"    Error: {endpoint.verification_error}")
            if endpoint_count > 10:
                self.stdout.write(f"  ... and {endpoint_count - 10} more")
            return

        if options['sync']:
            self._verify_endpoints_sync(queryset, options)
        else:
            endpoint_ids = list(queryset.values_list('id', flat=True))
            task = start_bulk_verification(
                endpoint_ids=endpoint_ids,
                batch_size=options['batch_size']
            )
            self.stdout.write(f"Failed endpoints verification task started: {getattr(task, 'id', 'N/A')}")

    def _verify_endpoints_sync(self, queryset, options):
        """Verify endpoints synchronously."""
        total_count = queryset.count()
        results = []

        self.stdout.write(f"Starting synchronous verification of {total_count} endpoints...")

        for i, endpoint in enumerate(queryset, 1):
            if options['verbose']:
                self.stdout.write(f"[{i}/{total_count}] Verifying {endpoint.method}: {endpoint.url}")

            result = self._verify_endpoint_sync(endpoint, options)
            results.append((endpoint, result))

            if options['verbose']:
                self._display_verification_result(endpoint, result)

            # Add delay between requests to avoid overwhelming servers
            if options['delay'] > 0 and i < total_count:
                time.sleep(options['delay'])

        self._display_summary(results)

    def _verify_endpoint_sync(self, endpoint, options):
        """Verify a single endpoint synchronously."""
        config = VerificationConfig(
            timeout_seconds=options['timeout'],
            max_retries=1,
            user_agent="GISDataPlatform-ManualVerification/1.0"
        )

        try:
            result = verify_endpoint_formats(
                endpoint_url=endpoint.url,
                endpoint_method=endpoint.method,
                claimed_formats=endpoint.formats_available,
                layer_name=endpoint.layer_name,
                config=config
            )

            # Update endpoint with results
            endpoint.update_verification_status(result)

            return result

        except Exception as e:
            # Create a failed result
            from datasets.utils.format_verifier import VerificationResult
            result = VerificationResult(
                success=False,
                verified_formats=[],
                error_message=str(e)
            )
            endpoint.update_verification_status(result)
            return result

    def _display_verification_result(self, endpoint, result):
        """Display verification result for a single endpoint."""
        if result.success:
            self.stdout.write(
                self.style.SUCCESS(
                    f"  ✓ Success: {len(result.verified_formats)} formats verified"
                )
            )
            if result.verified_formats:
                self.stdout.write(f"    Formats: {', '.join(result.verified_formats)}")
            if result.response_time_ms:
                self.stdout.write(f"    Response time: {result.response_time_ms}ms")
        else:
            self.stdout.write(
                self.style.ERROR(f"  ✗ Failed: {result.error_message}")
            )

    def _display_summary(self, results):
        """Display summary of verification results."""
        total = len(results)
        successful = sum(1 for _, result in results if result.success)
        failed = total - successful

        self.stdout.write("\n" + "="*50)
        self.stdout.write("VERIFICATION SUMMARY")
        self.stdout.write("="*50)
        self.stdout.write(f"Total endpoints: {total}")
        self.stdout.write(
            self.style.SUCCESS(f"Successful: {successful}")
        )
        if failed > 0:
            self.stdout.write(
                self.style.ERROR(f"Failed: {failed}")
            )

        # Show format statistics
        all_verified_formats = []
        for _, result in results:
            if result.success:
                all_verified_formats.extend(result.verified_formats)

        if all_verified_formats:
            from collections import Counter
            format_counts = Counter(all_verified_formats)
            self.stdout.write("\nVerified formats:")
            for format_name, count in format_counts.most_common():
                self.stdout.write(f"  {format_name}: {count}")