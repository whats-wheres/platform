"""
Discovery Scheduler Service

Manages automated scheduling and execution of CSW discovery tasks.
Provides continuous discovery operations with configurable intervals,
batch processing, and error handling.

Features:
- Automated domain discovery scheduling
- Endpoint validation scheduling
- Harvester configuration generation
- Task queuing and batch processing
- Progress monitoring and reporting
"""
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from threading import Thread, Event
from concurrent.futures import ThreadPoolExecutor

from django.utils import timezone
from django.db import transaction
from django.conf import settings

from .csw_discovery_engine import CSWDiscoveryEngine
from ..harvesters.auto_harvester_factory import AutoHarvesterFactory
from ...core.models import DataSource, HarvestJob, HarvestJobLog

logger = logging.getLogger(__name__)


@dataclass
class ScheduleConfig:
    """Configuration for discovery scheduling operations"""
    discovery_interval_hours: int = 24  # How often to run discovery
    validation_interval_hours: int = 6   # How often to re-validate endpoints
    config_generation_interval_hours: int = 12  # How often to generate new configs
    max_concurrent_tasks: int = 3
    domains_per_batch: int = 10
    quality_threshold: int = 50
    enabled: bool = True
    discovery_domains: List[str] = field(default_factory=lambda: [
        'geoportal', 'geonetwork', 'inspire', 'csw', 'catalogue',
        'spatial', 'gis', 'environmental', 'climate', 'mapping'
    ])


@dataclass
class TaskStatus:
    """Status information for scheduled tasks"""
    task_type: str
    status: str  # pending, running, completed, failed
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    progress: int = 0
    total_items: int = 0
    success_count: int = 0
    error_count: int = 0
    last_error: Optional[str] = None


class DiscoveryScheduler:
    """
    Automated scheduler for CSW discovery operations

    Manages continuous discovery, validation, and configuration generation
    tasks with configurable scheduling and monitoring capabilities.
    """

    def __init__(self, config: Optional[ScheduleConfig] = None):
        self.config = config or ScheduleConfig()
        self.discovery_engine = CSWDiscoveryEngine()
        self.auto_factory = AutoHarvesterFactory()

        self._running = False
        self._stop_event = Event()
        self._scheduler_thread = None
        self._task_executor = ThreadPoolExecutor(max_workers=self.config.max_concurrent_tasks)

        # Task tracking
        self._active_tasks: Dict[str, TaskStatus] = {}
        self._last_run_times: Dict[str, datetime] = {}

        logger.info(f"Initialized DiscoveryScheduler with config: {self.config}")

    def start(self) -> bool:
        """Start the continuous discovery scheduler"""
        if self._running:
            logger.warning("Discovery scheduler is already running")
            return False

        if not self.config.enabled:
            logger.info("Discovery scheduler is disabled in configuration")
            return False

        logger.info("Starting continuous discovery scheduler...")

        self._running = True
        self._stop_event.clear()

        # Start scheduler thread
        self._scheduler_thread = Thread(target=self._run_scheduler, daemon=True)
        self._scheduler_thread.start()

        logger.info("Discovery scheduler started successfully")
        return True

    def stop(self, timeout: int = 30) -> bool:
        """Stop the continuous discovery scheduler"""
        if not self._running:
            return True

        logger.info("Stopping discovery scheduler...")

        self._running = False
        self._stop_event.set()

        # Wait for scheduler thread to finish
        if self._scheduler_thread and self._scheduler_thread.is_alive():
            self._scheduler_thread.join(timeout=timeout)

        # Cancel pending tasks
        self._task_executor.shutdown(wait=True, timeout=timeout)

        logger.info("Discovery scheduler stopped")
        return True

    def is_running(self) -> bool:
        """Check if the scheduler is currently running"""
        return self._running

    def get_status(self) -> Dict[str, any]:
        """Get current status of the scheduler"""
        return {
            'running': self._running,
            'config': self.config,
            'active_tasks': dict(self._active_tasks),
            'last_run_times': dict(self._last_run_times),
            'pending_task_count': len([t for t in self._active_tasks.values() if t.status == 'pending']),
            'running_task_count': len([t for t in self._active_tasks.values() if t.status == 'running'])
        }

    def schedule_discovery_task(self, domains: List[str], priority: str = 'normal') -> str:
        """Schedule a manual discovery task"""
        task_id = f"manual_discovery_{int(time.time())}"

        task_status = TaskStatus(
            task_type='domain_discovery',
            status='pending',
            total_items=len(domains)
        )

        self._active_tasks[task_id] = task_status

        # Submit task to executor
        future = self._task_executor.submit(self._run_discovery_task, task_id, domains)
        future.add_done_callback(lambda f: self._handle_task_completion(task_id, f))

        logger.info(f"Scheduled manual discovery task {task_id} for {len(domains)} domains")
        return task_id

    def schedule_validation_task(self, endpoint_ids: Optional[List[int]] = None) -> str:
        """Schedule a manual validation task"""
        task_id = f"manual_validation_{int(time.time())}"

        # Get endpoints to validate
        if endpoint_ids:
            endpoints = DiscoveredCSWEndpoint.objects.filter(id__in=endpoint_ids)
        else:
            # Validate stale endpoints
            cutoff_time = timezone.now() - timedelta(hours=self.config.validation_interval_hours)
            endpoints = DiscoveredCSWEndpoint.objects.filter(
                last_validated_at__lt=cutoff_time
            ).order_by('last_validated_at')[:50]  # Limit batch size

        endpoint_list = list(endpoints)

        task_status = TaskStatus(
            task_type='endpoint_validation',
            status='pending',
            total_items=len(endpoint_list)
        )

        self._active_tasks[task_id] = task_status

        # Submit task to executor
        future = self._task_executor.submit(self._run_validation_task, task_id, endpoint_list)
        future.add_done_callback(lambda f: self._handle_task_completion(task_id, f))

        logger.info(f"Scheduled manual validation task {task_id} for {len(endpoint_list)} endpoints")
        return task_id

    def schedule_config_generation_task(self, endpoint_ids: Optional[List[int]] = None) -> str:
        """Schedule a manual configuration generation task"""
        task_id = f"manual_config_gen_{int(time.time())}"

        # Get endpoints needing configuration
        if endpoint_ids:
            endpoints = DiscoveredCSWEndpoint.objects.filter(id__in=endpoint_ids)
        else:
            endpoints = DiscoveredCSWEndpoint.objects.filter(
                status='valid',
                quality_score__gte=self.config.quality_threshold,
                harvester_config__isnull=True
            )[:20]  # Limit batch size

        endpoint_list = list(endpoints)

        task_status = TaskStatus(
            task_type='config_generation',
            status='pending',
            total_items=len(endpoint_list)
        )

        self._active_tasks[task_id] = task_status

        # Submit task to executor
        future = self._task_executor.submit(self._run_config_generation_task, task_id, endpoint_list)
        future.add_done_callback(lambda f: self._handle_task_completion(task_id, f))

        logger.info(f"Scheduled manual config generation task {task_id} for {len(endpoint_list)} endpoints")
        return task_id

    def _run_scheduler(self):
        """Main scheduler loop"""
        logger.info("Discovery scheduler loop started")

        while self._running and not self._stop_event.is_set():
            try:
                current_time = timezone.now()

                # Check if we should run domain discovery
                if self._should_run_task('domain_discovery', current_time, self.config.discovery_interval_hours):
                    self._schedule_automatic_discovery()

                # Check if we should run endpoint validation
                if self._should_run_task('endpoint_validation', current_time, self.config.validation_interval_hours):
                    self._schedule_automatic_validation()

                # Check if we should run configuration generation
                if self._should_run_task('config_generation', current_time, self.config.config_generation_interval_hours):
                    self._schedule_automatic_config_generation()

                # Clean up completed tasks older than 1 hour
                self._cleanup_old_tasks(hours=1)

                # Sleep for 5 minutes before checking again
                if not self._stop_event.wait(300):  # 5 minutes
                    continue
                else:
                    break

            except Exception as e:
                logger.error(f"Error in scheduler loop: {e}", exc_info=True)
                # Sleep for 30 seconds on error
                if not self._stop_event.wait(30):
                    continue
                else:
                    break

        logger.info("Discovery scheduler loop ended")

    def _should_run_task(self, task_type: str, current_time: datetime, interval_hours: int) -> bool:
        """Check if a task type should be run based on schedule"""
        if task_type not in self._last_run_times:
            return True

        last_run = self._last_run_times[task_type]
        next_run = last_run + timedelta(hours=interval_hours)

        return current_time >= next_run

    def _schedule_automatic_discovery(self):
        """Schedule automatic domain discovery"""
        task_id = f"auto_discovery_{int(time.time())}"

        # Use configured discovery domains
        domains = self.config.discovery_domains.copy()

        task_status = TaskStatus(
            task_type='domain_discovery',
            status='pending',
            total_items=len(domains)
        )

        self._active_tasks[task_id] = task_status

        # Submit task to executor
        future = self._task_executor.submit(self._run_discovery_task, task_id, domains)
        future.add_done_callback(lambda f: self._handle_task_completion(task_id, f))

        # Update last run time
        self._last_run_times['domain_discovery'] = timezone.now()

        logger.info(f"Scheduled automatic discovery task {task_id}")

    def _schedule_automatic_validation(self):
        """Schedule automatic endpoint validation"""
        task_id = f"auto_validation_{int(time.time())}"

        # Get stale endpoints
        cutoff_time = timezone.now() - timedelta(hours=self.config.validation_interval_hours)
        endpoints = list(DiscoveredCSWEndpoint.objects.filter(
            last_validated_at__lt=cutoff_time
        ).order_by('last_validated_at')[:50])  # Limit batch size

        if not endpoints:
            logger.debug("No endpoints need validation at this time")
            self._last_run_times['endpoint_validation'] = timezone.now()
            return

        task_status = TaskStatus(
            task_type='endpoint_validation',
            status='pending',
            total_items=len(endpoints)
        )

        self._active_tasks[task_id] = task_status

        # Submit task to executor
        future = self._task_executor.submit(self._run_validation_task, task_id, endpoints)
        future.add_done_callback(lambda f: self._handle_task_completion(task_id, f))

        # Update last run time
        self._last_run_times['endpoint_validation'] = timezone.now()

        logger.info(f"Scheduled automatic validation task {task_id} for {len(endpoints)} endpoints")

    def _schedule_automatic_config_generation(self):
        """Schedule automatic configuration generation"""
        task_id = f"auto_config_gen_{int(time.time())}"

        # Get valid endpoints without configurations
        endpoints = list(DiscoveredCSWEndpoint.objects.filter(
            status='valid',
            quality_score__gte=self.config.quality_threshold,
            harvester_config__isnull=True
        )[:20])  # Limit batch size

        if not endpoints:
            logger.debug("No endpoints need configuration generation at this time")
            self._last_run_times['config_generation'] = timezone.now()
            return

        task_status = TaskStatus(
            task_type='config_generation',
            status='pending',
            total_items=len(endpoints)
        )

        self._active_tasks[task_id] = task_status

        # Submit task to executor
        future = self._task_executor.submit(self._run_config_generation_task, task_id, endpoints)
        future.add_done_callback(lambda f: self._handle_task_completion(task_id, f))

        # Update last run time
        self._last_run_times['config_generation'] = timezone.now()

        logger.info(f"Scheduled automatic config generation task {task_id} for {len(endpoints)} endpoints")

    def _run_discovery_task(self, task_id: str, domains: List[str]) -> Tuple[int, int]:
        """Execute a domain discovery task"""
        task_status = self._active_tasks[task_id]
        task_status.status = 'running'
        task_status.started_at = timezone.now()

        logger.info(f"Starting discovery task {task_id} for domains: {domains}")

        total_discovered = 0
        error_count = 0

        try:
            for i, domain in enumerate(domains):
                if self._stop_event.is_set():
                    break

                try:
                    # Discover endpoints for this domain
                    discovered_endpoints = self.discovery_engine.discover_domain_csw_endpoints(
                        domain, max_results=50
                    )

                    total_discovered += len(discovered_endpoints)
                    task_status.success_count = total_discovered
                    task_status.progress = i + 1

                    logger.debug(f"Discovered {len(discovered_endpoints)} endpoints for domain '{domain}'")

                except Exception as e:
                    error_count += 1
                    task_status.error_count = error_count
                    task_status.last_error = str(e)
                    logger.error(f"Error discovering domain '{domain}': {e}")

            task_status.status = 'completed'
            task_status.completed_at = timezone.now()

            logger.info(f"Completed discovery task {task_id}: {total_discovered} endpoints discovered, {error_count} errors")

        except Exception as e:
            task_status.status = 'failed'
            task_status.completed_at = timezone.now()
            task_status.last_error = str(e)
            logger.error(f"Discovery task {task_id} failed: {e}", exc_info=True)

        return total_discovered, error_count

    def _run_validation_task(self, task_id: str, endpoints: List[DiscoveredCSWEndpoint]) -> Tuple[int, int]:
        """Execute an endpoint validation task"""
        task_status = self._active_tasks[task_id]
        task_status.status = 'running'
        task_status.started_at = timezone.now()

        logger.info(f"Starting validation task {task_id} for {len(endpoints)} endpoints")

        success_count = 0
        error_count = 0

        try:
            for i, endpoint in enumerate(endpoints):
                if self._stop_event.is_set():
                    break

                try:
                    # Validate endpoint
                    validation_result = self.discovery_engine.validate_endpoint(endpoint.endpoint_url)

                    if validation_result and validation_result.get('status') == 'valid':
                        success_count += 1
                        task_status.success_count = success_count
                    else:
                        error_count += 1
                        task_status.error_count = error_count

                    task_status.progress = i + 1

                except Exception as e:
                    error_count += 1
                    task_status.error_count = error_count
                    task_status.last_error = str(e)
                    logger.error(f"Error validating endpoint {endpoint.endpoint_url}: {e}")

            task_status.status = 'completed'
            task_status.completed_at = timezone.now()

            logger.info(f"Completed validation task {task_id}: {success_count} valid, {error_count} errors")

        except Exception as e:
            task_status.status = 'failed'
            task_status.completed_at = timezone.now()
            task_status.last_error = str(e)
            logger.error(f"Validation task {task_id} failed: {e}", exc_info=True)

        return success_count, error_count

    def _run_config_generation_task(self, task_id: str, endpoints: List[DiscoveredCSWEndpoint]) -> Tuple[int, int]:
        """Execute a configuration generation task"""
        task_status = self._active_tasks[task_id]
        task_status.status = 'running'
        task_status.started_at = timezone.now()

        logger.info(f"Starting config generation task {task_id} for {len(endpoints)} endpoints")

        success_count = 0
        error_count = 0

        try:
            for i, endpoint in enumerate(endpoints):
                if self._stop_event.is_set():
                    break

                try:
                    # Generate harvester configuration
                    config = self.auto_factory.generate_harvester_config(endpoint)

                    if config:
                        success_count += 1
                        task_status.success_count = success_count
                    else:
                        error_count += 1
                        task_status.error_count = error_count

                    task_status.progress = i + 1

                except Exception as e:
                    error_count += 1
                    task_status.error_count = error_count
                    task_status.last_error = str(e)
                    logger.error(f"Error generating config for endpoint {endpoint.endpoint_url}: {e}")

            task_status.status = 'completed'
            task_status.completed_at = timezone.now()

            logger.info(f"Completed config generation task {task_id}: {success_count} generated, {error_count} errors")

        except Exception as e:
            task_status.status = 'failed'
            task_status.completed_at = timezone.now()
            task_status.last_error = str(e)
            logger.error(f"Config generation task {task_id} failed: {e}", exc_info=True)

        return success_count, error_count

    def _handle_task_completion(self, task_id: str, future):
        """Handle completion of a scheduled task"""
        try:
            result = future.result()
            logger.debug(f"Task {task_id} completed with result: {result}")
        except Exception as e:
            logger.error(f"Task {task_id} failed with exception: {e}", exc_info=True)

            if task_id in self._active_tasks:
                self._active_tasks[task_id].status = 'failed'
                self._active_tasks[task_id].last_error = str(e)
                self._active_tasks[task_id].completed_at = timezone.now()

    def _cleanup_old_tasks(self, hours: int = 1):
        """Clean up completed task records older than specified hours"""
        cutoff_time = timezone.now() - timedelta(hours=hours)

        completed_tasks = [
            task_id for task_id, task in self._active_tasks.items()
            if task.status in ['completed', 'failed'] and
            task.completed_at and task.completed_at < cutoff_time
        ]

        for task_id in completed_tasks:
            del self._active_tasks[task_id]

        if completed_tasks:
            logger.debug(f"Cleaned up {len(completed_tasks)} old task records")

    def get_task_status(self, task_id: str) -> Optional[TaskStatus]:
        """Get status of a specific task"""
        return self._active_tasks.get(task_id)

    def cancel_task(self, task_id: str) -> bool:
        """Cancel a pending or running task"""
        if task_id not in self._active_tasks:
            return False

        task = self._active_tasks[task_id]
        if task.status in ['completed', 'failed']:
            return False

        # Mark as cancelled (the task will check _stop_event)
        task.status = 'cancelled'
        task.completed_at = timezone.now()

        logger.info(f"Cancelled task {task_id}")
        return True


# Global scheduler instance
_scheduler = None

def get_discovery_scheduler() -> DiscoveryScheduler:
    """Get the global discovery scheduler instance"""
    global _scheduler
    if _scheduler is None:
        _scheduler = DiscoveryScheduler()
    return _scheduler