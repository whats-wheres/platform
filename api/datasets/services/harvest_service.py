"""
Unified Harvest Service Layer

Provides a centralized interface for harvest operations across all interfaces
(CLI, Django admin, API endpoints, etc.) with consistent configuration and
error handling.

This service layer abstracts harvest operations and provides:
- Unified configuration management
- Consistent validation and error handling
- Progress tracking and logging
- Integration with Celery background tasks
- Support for both synchronous and asynchronous execution
"""

import logging
from typing import Dict, List, Optional, Any, Union, TYPE_CHECKING

# Registry imports moved to runtime to avoid circular imports
from datetime import datetime
from enum import Enum

from django.core.exceptions import ValidationError
from django.utils import timezone

from ..models.regional_harvesting import HarvestRegion, RegionalHarvestLog
# Import registry at runtime to avoid circular imports
from ..tasks import harvest_region_task, get_task_status

logger = logging.getLogger(__name__)


class HarvestOperationType(Enum):
    """Enumeration of available harvest operation types."""
    FULL_HARVEST = 'full_harvest'
    INCREMENTAL_HARVEST = 'incremental_harvest'
    METADATA_REFRESH = 'metadata_refresh'
    VALIDATION = 'validation'
    CLEANUP = 'cleanup'


class HarvestExecutionMode(Enum):
    """Enumeration of harvest execution modes."""
    SYNCHRONOUS = 'sync'      # Direct execution (CLI, testing)
    ASYNCHRONOUS = 'async'    # Celery background tasks (admin, API)
    DRY_RUN = 'dry_run'      # Validation only, no actual harvest


class HarvestRequest:
    """
    Structured harvest request containing all parameters and validation.
    """
    
    def __init__(
        self,
        region_id: Optional[int] = None,
        countries: Optional[List[str]] = None,
        harvester_codes: Optional[List[str]] = None,
        operation_type: HarvestOperationType = HarvestOperationType.FULL_HARVEST,
        execution_mode: HarvestExecutionMode = HarvestExecutionMode.ASYNCHRONOUS,
        max_results: int = 1000,
        initiated_by: str = 'system',
        config_overrides: Optional[Dict[str, Any]] = None
    ):
        self.region_id = region_id
        self.countries = countries or []
        self.harvester_codes = harvester_codes or []
        self.operation_type = operation_type
        self.execution_mode = execution_mode
        self.max_results = max_results
        self.initiated_by = initiated_by
        self.config_overrides = config_overrides or {}
        
        # Set during validation
        self.region: Optional[HarvestRegion] = None
        self.target_countries: List[str] = []
        self.validated_harvesters: List[Any] = []
        
        self._validate()
    
    def _validate(self):
        """Validate and resolve all harvest request parameters."""
        
        # Import registry at runtime to avoid circular imports
        from ..harvesters.registry import get_harvester_registry
        
        # Validate mutually exclusive parameters
        if self.region_id and self.countries:
            raise ValidationError("Cannot specify both region_id and countries")
        if not self.region_id and not self.countries:
            raise ValidationError("Must specify either region_id or countries")
        
        # Resolve region and countries
        if self.region_id:
            try:
                self.region = HarvestRegion.objects.get(id=self.region_id)
                if not self.region.is_active:
                    raise ValidationError(f"Region '{self.region.name}' is not active")
                if not self.region.enable_harvesting:
                    raise ValidationError(f"Harvesting is disabled for region '{self.region.name}'")
                self.target_countries = self.region.get_all_countries()
            except HarvestRegion.DoesNotExist:
                raise ValidationError(f"HarvestRegion with ID {self.region_id} does not exist")
        else:
            self.target_countries = [c.upper() for c in self.countries]
        
        if not self.target_countries:
            raise ValidationError("No target countries resolved")
        
        # Validate and resolve harvesters
        registry = get_harvester_registry()
        available_codes = registry.get_harvester_codes()
        
        # Use all harvesters if none specified
        if not self.harvester_codes:
            self.harvester_codes = available_codes
        
        # Validate harvester codes
        invalid_codes = [code for code in self.harvester_codes if code not in available_codes]
        if invalid_codes:
            raise ValidationError(f"Invalid harvester codes: {', '.join(invalid_codes)}")
        
        # Get harvester info objects
        self.validated_harvesters = [
            registry.get_harvester_info(code) 
            for code in self.harvester_codes
        ]
        
        # Validate max_results
        if not (1 <= self.max_results <= 10000):
            raise ValidationError("max_results must be between 1 and 10000")
    
    def get_summary(self) -> str:
        """Get human-readable summary of the harvest request."""
        region_desc = f"region '{self.region.name}'" if self.region else f"{len(self.target_countries)} countries"
        harvester_desc = f"{len(self.validated_harvesters)} harvesters ({', '.join(self.harvester_codes)})"
        return f"{self.operation_type.value.replace('_', ' ')} for {region_desc} using {harvester_desc}"


class HarvestResult:
    """
    Structured result from harvest operations.
    """
    
    def __init__(
        self,
        success: bool,
        request: HarvestRequest,
        task_id: Optional[str] = None,
        log_entry_id: Optional[str] = None,
        datasets_discovered: int = 0,
        datasets_updated: int = 0,
        datasets_failed: int = 0,
        errors: Optional[List[str]] = None,
        duration_seconds: Optional[float] = None
    ):
        self.success = success
        self.request = request
        self.task_id = task_id
        self.log_entry_id = log_entry_id
        self.datasets_discovered = datasets_discovered
        self.datasets_updated = datasets_updated
        self.datasets_failed = datasets_failed
        self.errors = errors or []
        self.duration_seconds = duration_seconds
        self.completed_at = timezone.now()
    
    def get_summary(self) -> str:
        """Get human-readable summary of harvest results."""
        if not self.success:
            return f"Harvest failed: {'; '.join(self.errors)}"
        
        if self.request.execution_mode == HarvestExecutionMode.ASYNCHRONOUS:
            return f"Harvest started successfully (Task ID: {self.task_id})"
        
        return (
            f"Harvest completed: {self.datasets_discovered} discovered, "
            f"{self.datasets_updated} updated, {self.datasets_failed} failed"
        )


class HarvestService:
    """
    Unified harvest service providing consistent interface across all application components.
    """
    
    def __init__(self):
        pass  # Import registry methods at runtime to avoid circular imports
    
    def execute_harvest(self, request: HarvestRequest) -> HarvestResult:
        """
        Execute a harvest request with the specified parameters.
        
        Args:
            request: Validated HarvestRequest object
            
        Returns:
            HarvestResult with execution details
        """
        logger.info(f"Executing harvest: {request.get_summary()}")
        
        try:
            if request.execution_mode == HarvestExecutionMode.DRY_RUN:
                return self._execute_dry_run(request)
            elif request.execution_mode == HarvestExecutionMode.ASYNCHRONOUS:
                return self._execute_async(request)
            else:
                return self._execute_sync(request)
                
        except Exception as e:
            logger.error(f"Harvest execution failed: {e}")
            return HarvestResult(
                success=False,
                request=request,
                errors=[str(e)]
            )
    
    def _execute_dry_run(self, request: HarvestRequest) -> HarvestResult:
        """Execute a dry run validation of the harvest request."""
        
        logger.info(f"Executing dry run: {request.get_summary()}")
        
        # Validate harvester configurations
        config_errors = []
        for harvester_info in request.validated_harvesters:
            try:
                # Create configuration for this harvester
                regional_config = {
                    'geo_mode': 'regional',
                    'allowed_countries': request.target_countries,
                    'enable_regional_filtering': True,
                    **request.config_overrides
                }
                
                # Attempt to instantiate harvester
                from ..harvesters.registry import get_harvester_registry
                registry = get_harvester_registry()
                harvester = registry.get_harvester_instance(
                    harvester_info.code, 
                    regional_config
                )
                
                if not harvester:
                    config_errors.append(f"Failed to create {harvester_info.code} harvester instance")
                
            except Exception as e:
                config_errors.append(f"Configuration error for {harvester_info.code}: {str(e)}")
        
        return HarvestResult(
            success=len(config_errors) == 0,
            request=request,
            errors=config_errors
        )
    
    def _execute_async(self, request: HarvestRequest) -> HarvestResult:
        """Execute harvest asynchronously using Celery background tasks."""
        
        logger.info(f"Starting async harvest: {request.get_summary()}")
        
        try:
            # Start Celery task
            task_result = harvest_region_task.delay(
                region_id=request.region_id,
                countries=request.target_countries if not request.region_id else None,
                harvester_codes=request.harvester_codes,
                operation_type=request.operation_type.value,
                max_results=request.max_results,
                initiated_by=request.initiated_by
            )
            
            return HarvestResult(
                success=True,
                request=request,
                task_id=task_result.id
            )
            
        except Exception as e:
            logger.error(f"Failed to start async harvest: {e}")
            return HarvestResult(
                success=False,
                request=request,
                errors=[f"Failed to start background task: {str(e)}"]
            )
    
    def _execute_sync(self, request: HarvestRequest) -> HarvestResult:
        """Execute harvest synchronously (direct execution)."""
        
        logger.info(f"Starting sync harvest: {request.get_summary()}")
        start_time = timezone.now()
        
        # Create log entry
        log_entry = RegionalHarvestLog.objects.create(
            region=request.region,
            harvester_type=','.join(request.harvester_codes),
            operation_type=request.operation_type.value,
            status='running',
            initiated_by=request.initiated_by,
            countries_processed=request.target_countries
        )
        
        total_results = {
            'discovered': 0,
            'updated': 0,
            'failed': 0,
            'errors': []
        }
        
        # Execute each harvester
        for harvester_code in request.harvester_codes:
            try:
                logger.info(f"Running harvester: {harvester_code}")
                
                # Create regional configuration
                regional_config = {
                    'geo_mode': 'regional',
                    'allowed_countries': request.target_countries,
                    'enable_regional_filtering': True,
                    **request.config_overrides
                }
                
                # Get harvester instance
                from ..harvesters.registry import get_harvester_registry
                registry = get_harvester_registry()
                harvester = registry.get_harvester_instance(harvester_code, regional_config)
                if not harvester:
                    error_msg = f"Failed to create harvester instance: {harvester_code}"
                    total_results['errors'].append(error_msg)
                    continue
                
                # Run harvest based on operation type
                if request.operation_type == HarvestOperationType.METADATA_REFRESH:
                    results = harvester.harvest(
                        max_results=request.max_results, 
                        dry_run=False, 
                        refresh_only=True
                    )
                else:
                    results = harvester.harvest(
                        max_results=request.max_results, 
                        dry_run=False
                    )
                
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
        
        # Update log entry with results
        end_time = timezone.now()
        duration = (end_time - start_time).total_seconds()
        status = 'completed' if not total_results['errors'] else 'completed_with_errors'
        
        log_entry.status = status
        log_entry.completed_at = end_time
        log_entry.duration_seconds = duration
        log_entry.datasets_discovered = total_results['discovered']
        log_entry.datasets_updated = total_results['updated']
        log_entry.datasets_failed = total_results['failed']
        
        if total_results['errors']:
            log_entry.error_details = '\n'.join(total_results['errors'][:10])
        
        log_entry.save()
        
        return HarvestResult(
            success=len(total_results['errors']) == 0,
            request=request,
            log_entry_id=str(log_entry.id),
            datasets_discovered=total_results['discovered'],
            datasets_updated=total_results['updated'],
            datasets_failed=total_results['failed'],
            errors=total_results['errors'],
            duration_seconds=duration
        )
    
    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a background harvest task."""
        return get_task_status(task_id)
    
    def list_available_harvesters(self) -> List[Any]:
        """Get list of all available harvesters with metadata."""
        from ..harvesters.registry import get_harvester_registry
        registry = get_harvester_registry()
        return list(registry.get_available_harvesters().values())
    
    def get_harvester_info(self, harvester_code: str) -> Optional[Any]:
        """Get detailed information about a specific harvester."""
        from ..harvesters.registry import get_harvester_registry
        registry = get_harvester_registry()
        return registry.get_harvester_info(harvester_code)
    
    def validate_harvest_request(
        self, 
        region_id: Optional[int] = None,
        countries: Optional[List[str]] = None,
        harvester_codes: Optional[List[str]] = None,
        **kwargs
    ) -> List[str]:
        """
        Validate harvest request parameters without executing.
        
        Returns:
            List of validation errors (empty list if valid)
        """
        try:
            HarvestRequest(
                region_id=region_id,
                countries=countries,
                harvester_codes=harvester_codes,
                **kwargs
            )
            return []
        except ValidationError as e:
            return [str(e)]
        except Exception as e:
            return [f"Validation error: {str(e)}"]


# Global service instance
_harvest_service = None

def get_harvest_service() -> HarvestService:
    """Get the global harvest service instance."""
    global _harvest_service
    if _harvest_service is None:
        _harvest_service = HarvestService()
    return _harvest_service