"""
Celery background tasks for harvest operations

Provides async task execution for harvest operations triggered from
both CLI and Django admin interfaces.

Tasks:
- harvest_region_task: Execute harvest for specific region/countries
- harvest_cleanup_task: Clean up old harvest logs and temporary data

Usage from Django admin:
    from datasets.tasks import harvest_region_task
    
    task = harvest_region_task.delay(
        region_id=region.id,
        harvester_codes=['usgs', 'os'],
        operation_type='full_harvest',
        max_results=1000,
        initiated_by='admin_user'
    )

Usage from CLI:
    # Tasks are automatically used when running harvest operations
    # through the management command system
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from django.utils import timezone
from django.core.management import call_command
from django.db import transaction

# Celery imports with fallback for development
try:
    from celery import shared_task
    CELERY_AVAILABLE = True
except ImportError:
    # Fallback decorator for development without Celery
    def shared_task(func):
        """Fallback decorator when Celery is not available"""
        func.delay = lambda *args, **kwargs: func(*args, **kwargs)
        return func
    CELERY_AVAILABLE = False

from .models import HarvestRegion, RegionalHarvestLog
from .models.normalized_schema import DatasetEndpoint
from .harvesters.registry import get_harvester_registry
from .utils.format_verifier import verify_endpoint_formats, VerificationConfig

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def harvest_region_task(
    self, 
    region_id: Optional[int] = None,
    countries: Optional[List[str]] = None,
    harvester_codes: List[str] = None,
    operation_type: str = 'full_harvest',
    max_results: int = 1000,
    initiated_by: str = 'system'
):
    """
    Execute harvest operation for specified region or countries
    
    Args:
        region_id: ID of HarvestRegion to harvest (mutually exclusive with countries)
        countries: List of country codes to harvest (mutually exclusive with region_id)
        harvester_codes: List of harvester codes to use
        operation_type: Type of harvest ('full_harvest', 'incremental_harvest', 'metadata_refresh')
        max_results: Maximum results per harvester
        initiated_by: Username or system identifier who initiated the harvest
        
    Returns:
        Dictionary with harvest results and statistics
    """
    start_time = timezone.now()
    task_id = self.request.id if hasattr(self, 'request') else 'manual'
    
    logger.info(f"Starting harvest task {task_id}")
    
    try:
        # Validate inputs
        if region_id and countries:
            raise ValueError("Cannot specify both region_id and countries")
        if not region_id and not countries:
            raise ValueError("Must specify either region_id or countries")
        
        # Determine target countries
        if region_id:
            try:
                region = HarvestRegion.objects.get(id=region_id)
                if not region.is_active:
                    raise ValueError(f"Region {region.name} is not active")
                target_countries = region.get_all_countries()
                region_name = region.name
            except HarvestRegion.DoesNotExist:
                raise ValueError(f"HarvestRegion with ID {region_id} does not exist")
        else:
            target_countries = countries
            region_name = f"Custom ({len(countries)} countries)"
            region = None
        
        if not target_countries:
            raise ValueError("No target countries resolved")
        
        # Initialize registry and validate harvesters
        registry = get_harvester_registry()
        if not harvester_codes:
            harvester_codes = registry.get_harvester_codes()
        
        available_codes = registry.get_harvester_codes()
        invalid_codes = [code for code in harvester_codes if code not in available_codes]
        if invalid_codes:
            raise ValueError(f"Invalid harvester codes: {', '.join(invalid_codes)}")
        
        # Create harvest log entry
        log_entry = RegionalHarvestLog.objects.create(
            region=region,
            harvester_type=','.join(harvester_codes),
            operation_type=operation_type,
            status='running',
            initiated_by=initiated_by,
            task_id=task_id,
            countries_processed=target_countries
        )
        
        logger.info(f"Created harvest log entry {log_entry.id}")
        
        # Execute harvest for each harvester
        total_results = {
            'discovered': 0,
            'updated': 0, 
            'failed': 0,
            'harvesters_run': len(harvester_codes),
            'errors': []
        }
        
        for harvester_code in harvester_codes:
            try:
                logger.info(f"Running harvester: {harvester_code}")
                
                # Get harvester instance
                harvester_config = {
                    'geo_mode': 'regional',
                    'allowed_countries': target_countries,
                    'enable_regional_filtering': True
                }
                
                harvester = registry.get_harvester_instance(harvester_code, harvester_config)
                if not harvester:
                    error_msg = f"Failed to create harvester instance: {harvester_code}"
                    total_results['errors'].append(error_msg)
                    continue
                
                # Run harvest
                if operation_type == 'metadata_refresh':
                    results = harvester.harvest(max_results=max_results, dry_run=False, refresh_only=True)
                else:
                    results = harvester.harvest(max_results=max_results, dry_run=False)
                
                # Aggregate results
                total_results['discovered'] += results.get('total_found', 0)
                total_results['updated'] += results.get('created', 0) + results.get('updated', 0)
                total_results['failed'] += results.get('errors', 0)
                
                logger.info(f"Harvester {harvester_code} completed: {results}")
                
            except Exception as e:
                error_msg = f"Harvester {harvester_code} failed: {str(e)}"
                logger.error(error_msg)
                total_results['errors'].append(error_msg)
                total_results['failed'] += 1
        
        # Update harvest log with results
        duration = (timezone.now() - start_time).total_seconds()
        status = 'completed' if not total_results['errors'] else 'completed_with_errors'
        
        log_entry.status = status
        log_entry.completed_at = timezone.now()
        log_entry.duration_seconds = int(duration)
        log_entry.datasets_discovered = total_results['discovered']
        log_entry.datasets_updated = total_results['updated']
        log_entry.datasets_failed = total_results['failed']
        
        if total_results['errors']:
            log_entry.error_details = '\n'.join(total_results['errors'][:10])  # Limit error details
        
        log_entry.save()
        
        logger.info(f"Harvest task {task_id} completed successfully")
        
        # Prepare return value
        result = {
            'task_id': task_id,
            'status': status,
            'region_name': region_name,
            'countries_processed': len(target_countries),
            'harvesters_run': total_results['harvesters_run'],
            'duration_seconds': int(duration),
            'results': total_results,
            'log_id': log_entry.id
        }
        
        return result
        
    except Exception as e:
        # Update log entry with error
        if 'log_entry' in locals():
            log_entry.status = 'failed'
            log_entry.completed_at = timezone.now()
            log_entry.error_details = str(e)
            log_entry.save()
        
        logger.error(f"Harvest task {task_id} failed: {str(e)}")
        
        # Retry logic for transient errors
        if self.request.retries < self.max_retries:
            logger.info(f"Retrying harvest task {task_id} (attempt {self.request.retries + 1})")
            raise self.retry(countdown=60 * (self.request.retries + 1), exc=e)
        
        # Final failure
        return {
            'task_id': task_id,
            'status': 'failed',
            'error': str(e),
            'retries': self.request.retries if hasattr(self, 'request') else 0
        }


@shared_task
def harvest_cleanup_task(days_to_keep: int = 30):
    """
    Clean up old harvest logs and temporary data
    
    Args:
        days_to_keep: Number of days of harvest logs to retain
        
    Returns:
        Dictionary with cleanup statistics
    """
    logger.info(f"Starting harvest cleanup task (keeping {days_to_keep} days)")
    
    cutoff_date = timezone.now() - timedelta(days=days_to_keep)
    
    # Delete old harvest logs
    old_logs = RegionalHarvestLog.objects.filter(
        started_at__lt=cutoff_date,
        status__in=['completed', 'failed', 'completed_with_errors']
    )
    
    deleted_count = old_logs.count()
    old_logs.delete()
    
    logger.info(f"Deleted {deleted_count} old harvest logs")
    
    return {
        'deleted_logs': deleted_count,
        'cutoff_date': cutoff_date.isoformat(),
        'days_kept': days_to_keep
    }


@shared_task
def harvest_status_check_task():
    """
    Check for stalled harvest operations and mark them as failed
    
    Returns:
        Dictionary with status check results
    """
    logger.info("Starting harvest status check task")
    
    # Find harvests that have been running for more than 4 hours
    stall_threshold = timezone.now() - timedelta(hours=4)
    
    stalled_harvests = RegionalHarvestLog.objects.filter(
        status='running',
        started_at__lt=stall_threshold
    )
    
    stalled_count = 0
    for harvest_log in stalled_harvests:
        harvest_log.status = 'failed'
        harvest_log.completed_at = timezone.now()
        harvest_log.error_details = 'Harvest operation stalled - marked as failed by status check'
        harvest_log.save()
        stalled_count += 1
        
        logger.warning(f"Marked stalled harvest {harvest_log.id} as failed")
    
    logger.info(f"Status check completed - marked {stalled_count} stalled harvests as failed")
    
    return {
        'stalled_harvests_found': stalled_count,
        'check_time': timezone.now().isoformat()
    }


# Utility functions for admin interface
def start_harvest_task(region=None, countries=None, harvesters=None, initiated_by='admin'):
    """
    Convenience function to start a harvest task from admin interface
    
    Args:
        region: HarvestRegion instance or ID
        countries: List of country codes
        harvesters: List of harvester codes (if None, uses all available)
        initiated_by: Username who initiated the harvest
        
    Returns:
        Task result or immediate execution result if Celery not available
    """
    # Handle region parameter
    region_id = None
    if region:
        if isinstance(region, int):
            region_id = region
        else:
            region_id = region.id if hasattr(region, 'id') else None
    
    # Use all harvesters if none specified
    if not harvesters:
        registry = get_harvester_registry()
        harvesters = registry.get_harvester_codes()
    
    # Start the task
    if CELERY_AVAILABLE:
        return harvest_region_task.delay(
            region_id=region_id,
            countries=countries,
            harvester_codes=harvesters,
            operation_type='full_harvest',
            max_results=1000,
            initiated_by=initiated_by
        )
    else:
        # Direct execution for development
        return harvest_region_task(
            region_id=region_id,
            countries=countries,
            harvester_codes=harvesters,
            operation_type='full_harvest',
            max_results=1000,
            initiated_by=initiated_by
        )


def get_task_status(task_id: str) -> Optional[Dict[str, Any]]:
    """
    Get status of a harvest task
    
    Args:
        task_id: Celery task ID
        
    Returns:
        Dictionary with task status information
    """
    try:
        # Try to get from harvest log first
        harvest_log = RegionalHarvestLog.objects.filter(task_id=task_id).first()
        if harvest_log:
            return {
                'task_id': task_id,
                'status': harvest_log.status,
                'started_at': harvest_log.started_at,
                'completed_at': harvest_log.completed_at,
                'duration_seconds': harvest_log.duration_seconds,
                'datasets_discovered': harvest_log.datasets_discovered,
                'datasets_updated': harvest_log.datasets_updated,
                'datasets_failed': harvest_log.datasets_failed,
                'error_details': harvest_log.error_details
            }
        
        return None
        
    except Exception as e:
        logger.error(f"Failed to get task status for {task_id}: {e}")
        return None


# Format Verification Tasks

@shared_task(bind=True, max_retries=2)
def verify_endpoint_formats_task(self, endpoint_id: int):
    """
    Verify formats for a single endpoint asynchronously.

    Args:
        endpoint_id: ID of DatasetEndpoint to verify

    Returns:
        Dictionary with verification results
    """
    task_id = self.request.id if hasattr(self, 'request') else 'manual'
    logger.info(f"Starting format verification task {task_id} for endpoint {endpoint_id}")

    try:
        endpoint = DatasetEndpoint.objects.get(id=endpoint_id)

        # Verify the endpoint formats
        verification_result = verify_endpoint_formats(
            endpoint_url=endpoint.url,
            endpoint_method=endpoint.method,
            claimed_formats=endpoint.formats_available,
            layer_name=endpoint.layer_name,
            config=VerificationConfig(timeout_seconds=30)
        )

        # Update endpoint with verification results
        endpoint.update_verification_status(verification_result)

        logger.info(f"Verification completed for endpoint {endpoint_id}: {verification_result.success}")

        return {
            'task_id': task_id,
            'endpoint_id': endpoint_id,
            'success': verification_result.success,
            'verified_formats': verification_result.verified_formats,
            'error_message': verification_result.error_message,
            'response_time_ms': verification_result.response_time_ms
        }

    except DatasetEndpoint.DoesNotExist:
        error_msg = f"DatasetEndpoint {endpoint_id} does not exist"
        logger.error(error_msg)
        return {
            'task_id': task_id,
            'endpoint_id': endpoint_id,
            'success': False,
            'error_message': error_msg
        }

    except Exception as e:
        error_msg = f"Verification failed for endpoint {endpoint_id}: {str(e)}"
        logger.error(error_msg)

        # Update endpoint status to failed
        try:
            endpoint = DatasetEndpoint.objects.get(id=endpoint_id)
            endpoint.verification_status = 'failed'
            endpoint.verification_error = str(e)
            endpoint.last_verified = timezone.now()
            endpoint.save(update_fields=['verification_status', 'verification_error', 'last_verified'])
        except:
            pass

        # Retry logic for transient errors
        if hasattr(self, 'request') and self.request.retries < self.max_retries:
            logger.info(f"Retrying verification for endpoint {endpoint_id} (attempt {self.request.retries + 1})")
            raise self.retry(countdown=60 * (self.request.retries + 1), exc=e)

        return {
            'task_id': task_id,
            'endpoint_id': endpoint_id,
            'success': False,
            'error_message': error_msg,
            'retries': self.request.retries if hasattr(self, 'request') else 0
        }


@shared_task
def verify_dataset_endpoints_task(dataset_id: int):
    """
    Verify formats for all endpoints of a dataset.

    Args:
        dataset_id: ID of Dataset whose endpoints to verify

    Returns:
        Dictionary with verification results for all endpoints
    """
    logger.info(f"Starting dataset endpoints verification for dataset {dataset_id}")

    try:
        endpoints = DatasetEndpoint.objects.filter(dataset_id=dataset_id)
        results = []

        for endpoint in endpoints:
            # Start verification task for each endpoint
            if CELERY_AVAILABLE:
                task_result = verify_endpoint_formats_task.delay(endpoint.id)
                results.append({
                    'endpoint_id': endpoint.id,
                    'task_id': task_result.id,
                    'method': endpoint.method,
                    'url': endpoint.url
                })
            else:
                # Direct execution for development
                result = verify_endpoint_formats_task(endpoint.id)
                results.append(result)

        logger.info(f"Started verification for {len(results)} endpoints of dataset {dataset_id}")

        return {
            'dataset_id': dataset_id,
            'endpoints_processed': len(results),
            'results': results
        }

    except Exception as e:
        error_msg = f"Failed to start verification for dataset {dataset_id}: {str(e)}"
        logger.error(error_msg)
        return {
            'dataset_id': dataset_id,
            'success': False,
            'error_message': error_msg
        }


@shared_task
def bulk_verify_endpoints_task(
    endpoint_ids: List[int] = None,
    verification_status: str = 'pending',
    batch_size: int = 50,
    delay_between_batches: int = 10
):
    """
    Verify formats for multiple endpoints in batches.

    Args:
        endpoint_ids: List of specific endpoint IDs to verify (if None, filters by status)
        verification_status: Only verify endpoints with this status (default: 'pending')
        batch_size: Number of endpoints to process per batch
        delay_between_batches: Delay in seconds between batches

    Returns:
        Dictionary with bulk verification results
    """
    logger.info(f"Starting bulk endpoint verification")

    try:
        # Get endpoints to verify
        if endpoint_ids:
            endpoints = DatasetEndpoint.objects.filter(id__in=endpoint_ids)
            logger.info(f"Verifying {len(endpoint_ids)} specific endpoints")
        else:
            endpoints = DatasetEndpoint.objects.filter(verification_status=verification_status)
            logger.info(f"Verifying endpoints with status '{verification_status}'")

        total_endpoints = endpoints.count()
        if total_endpoints == 0:
            return {
                'total_endpoints': 0,
                'message': 'No endpoints found to verify'
            }

        # Process in batches
        batch_results = []
        processed_count = 0

        for batch_start in range(0, total_endpoints, batch_size):
            batch_endpoints = endpoints[batch_start:batch_start + batch_size]
            batch_tasks = []

            logger.info(f"Processing batch {batch_start // batch_size + 1} "
                       f"({len(batch_endpoints)} endpoints)")

            for endpoint in batch_endpoints:
                if CELERY_AVAILABLE:
                    task_result = verify_endpoint_formats_task.delay(endpoint.id)
                    batch_tasks.append({
                        'endpoint_id': endpoint.id,
                        'task_id': task_result.id
                    })
                else:
                    # Direct execution for development
                    result = verify_endpoint_formats_task(endpoint.id)
                    batch_tasks.append(result)

                processed_count += 1

            batch_results.append({
                'batch_number': batch_start // batch_size + 1,
                'endpoints_in_batch': len(batch_endpoints),
                'tasks': batch_tasks
            })

            # Delay between batches to avoid overwhelming the system
            if delay_between_batches > 0 and batch_start + batch_size < total_endpoints:
                import time
                time.sleep(delay_between_batches)

        logger.info(f"Bulk verification started for {processed_count} endpoints in {len(batch_results)} batches")

        return {
            'total_endpoints': total_endpoints,
            'processed_endpoints': processed_count,
            'total_batches': len(batch_results),
            'batch_size': batch_size,
            'batch_results': batch_results
        }

    except Exception as e:
        error_msg = f"Bulk verification failed: {str(e)}"
        logger.error(error_msg)
        return {
            'success': False,
            'error_message': error_msg
        }


@shared_task
def verification_cleanup_task(days_to_keep: int = 90):
    """
    Clean up old verification data and reset stale verifications.

    Args:
        days_to_keep: Number of days to keep verification history

    Returns:
        Dictionary with cleanup statistics
    """
    logger.info(f"Starting verification cleanup task")

    try:
        cutoff_date = timezone.now() - timedelta(days=days_to_keep)

        # Reset very old failed verifications to pending for retry
        old_failed = DatasetEndpoint.objects.filter(
            verification_status='failed',
            last_verified__lt=cutoff_date
        )

        reset_count = old_failed.update(
            verification_status='pending',
            verification_error='',
            verified_formats=[],
            verification_response_time_ms=None
        )

        logger.info(f"Reset {reset_count} old failed verifications to pending")

        return {
            'reset_failed_count': reset_count,
            'cutoff_date': cutoff_date.isoformat(),
            'days_kept': days_to_keep
        }

    except Exception as e:
        error_msg = f"Verification cleanup failed: {str(e)}"
        logger.error(error_msg)
        return {
            'success': False,
            'error_message': error_msg
        }


# Utility functions for verification management

def start_endpoint_verification(endpoint_id: int):
    """
    Start verification for a single endpoint.

    Args:
        endpoint_id: ID of DatasetEndpoint to verify

    Returns:
        Task result or immediate execution result if Celery not available
    """
    if CELERY_AVAILABLE:
        return verify_endpoint_formats_task.delay(endpoint_id)
    else:
        return verify_endpoint_formats_task(endpoint_id)


def start_dataset_verification(dataset_id: int):
    """
    Start verification for all endpoints of a dataset.

    Args:
        dataset_id: ID of Dataset whose endpoints to verify

    Returns:
        Task result or immediate execution result if Celery not available
    """
    if CELERY_AVAILABLE:
        return verify_dataset_endpoints_task.delay(dataset_id)
    else:
        return verify_dataset_endpoints_task(dataset_id)


def start_bulk_verification(
    endpoint_ids: List[int] = None,
    verification_status: str = 'pending',
    batch_size: int = 50
):
    """
    Start bulk verification for multiple endpoints.

    Args:
        endpoint_ids: List of specific endpoint IDs to verify
        verification_status: Only verify endpoints with this status
        batch_size: Number of endpoints to process per batch

    Returns:
        Task result or immediate execution result if Celery not available
    """
    if CELERY_AVAILABLE:
        return bulk_verify_endpoints_task.delay(
            endpoint_ids=endpoint_ids,
            verification_status=verification_status,
            batch_size=batch_size
        )
    else:
        return bulk_verify_endpoints_task(
            endpoint_ids=endpoint_ids,
            verification_status=verification_status,
            batch_size=batch_size
        )