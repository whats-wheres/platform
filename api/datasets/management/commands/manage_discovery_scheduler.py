"""
Management command for controlling the CSW Discovery Scheduler

Provides CLI interface for starting, stopping, and monitoring the automated
discovery scheduler service. Supports configuration management and task scheduling.

Usage:
    python manage.py manage_discovery_scheduler start
    python manage.py manage_discovery_scheduler stop
    python manage.py manage_discovery_scheduler status
    python manage.py manage_discovery_scheduler schedule-discovery --domains geoportal,inspire
"""
import time
import signal
import sys
from typing import Optional

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from ...services.discovery_scheduler import (
    get_discovery_scheduler, ScheduleConfig
)


class Command(BaseCommand):
    help = 'Manage the CSW Discovery Scheduler service'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._scheduler = None
        self._running_daemon = False

    def add_arguments(self, parser):
        subparsers = parser.add_subparsers(dest='action', help='Available actions')

        # Start command
        start_parser = subparsers.add_parser('start', help='Start the discovery scheduler')
        start_parser.add_argument('--daemon', action='store_true',
                                help='Run as daemon (keep process alive)')
        start_parser.add_argument('--discovery-interval', type=int, default=24,
                                help='Discovery interval in hours (default: 24)')
        start_parser.add_argument('--validation-interval', type=int, default=6,
                                help='Validation interval in hours (default: 6)')
        start_parser.add_argument('--config-interval', type=int, default=12,
                                help='Configuration generation interval in hours (default: 12)')
        start_parser.add_argument('--max-concurrent', type=int, default=3,
                                help='Maximum concurrent tasks (default: 3)')
        start_parser.add_argument('--quality-threshold', type=int, default=50,
                                help='Quality threshold for config generation (default: 50)')

        # Stop command
        subparsers.add_parser('stop', help='Stop the discovery scheduler')

        # Status command
        status_parser = subparsers.add_parser('status', help='Show scheduler status')
        status_parser.add_argument('--detail', action='store_true',
                                 help='Show detailed task information')

        # Schedule discovery command
        discovery_parser = subparsers.add_parser('schedule-discovery',
                                               help='Schedule a manual discovery task')
        discovery_parser.add_argument('--domains', required=True,
                                    help='Comma-separated list of domains to discover')
        discovery_parser.add_argument('--wait', action='store_true',
                                    help='Wait for task completion')

        # Schedule validation command
        validation_parser = subparsers.add_parser('schedule-validation',
                                                help='Schedule a manual validation task')
        validation_parser.add_argument('--endpoint-ids',
                                     help='Comma-separated list of endpoint IDs to validate')
        validation_parser.add_argument('--wait', action='store_true',
                                     help='Wait for task completion')

        # Schedule config generation command
        config_parser = subparsers.add_parser('schedule-config',
                                            help='Schedule a manual configuration generation task')
        config_parser.add_argument('--endpoint-ids',
                                 help='Comma-separated list of endpoint IDs')
        config_parser.add_argument('--wait', action='store_true',
                                 help='Wait for task completion')

        # Cancel task command
        cancel_parser = subparsers.add_parser('cancel-task', help='Cancel a running task')
        cancel_parser.add_argument('task_id', help='Task ID to cancel')

    def handle(self, *args, **options):
        action = options.get('action')

        if not action:
            self.print_help('manage.py', 'manage_discovery_scheduler')
            return

        # Set up signal handlers for daemon mode
        if action == 'start' and options.get('daemon'):
            signal.signal(signal.SIGINT, self._signal_handler)
            signal.signal(signal.SIGTERM, self._signal_handler)

        try:
            if action == 'start':
                self._start_scheduler(options)
            elif action == 'stop':
                self._stop_scheduler()
            elif action == 'status':
                self._show_status(options)
            elif action == 'schedule-discovery':
                self._schedule_discovery(options)
            elif action == 'schedule-validation':
                self._schedule_validation(options)
            elif action == 'schedule-config':
                self._schedule_config_generation(options)
            elif action == 'cancel-task':
                self._cancel_task(options)
            else:
                raise CommandError(f"Unknown action: {action}")

        except KeyboardInterrupt:
            if self._running_daemon:
                self.stdout.write("\nShutting down scheduler...")
                self._stop_scheduler()
            sys.exit(0)
        except Exception as e:
            raise CommandError(f"Command failed: {e}")

    def _start_scheduler(self, options):
        """Start the discovery scheduler"""
        # Create configuration
        config = ScheduleConfig(
            discovery_interval_hours=options['discovery_interval'],
            validation_interval_hours=options['validation_interval'],
            config_generation_interval_hours=options['config_interval'],
            max_concurrent_tasks=options['max_concurrent'],
            quality_threshold=options['quality_threshold'],
            enabled=True
        )

        self._scheduler = get_discovery_scheduler()
        self._scheduler.config = config

        # Start scheduler
        if self._scheduler.start():
            self.stdout.write(
                self.style.SUCCESS("✓ Discovery scheduler started successfully")
            )

            if options.get('daemon'):
                self._running_daemon = True
                self.stdout.write("Running in daemon mode. Press Ctrl+C to stop.")

                # Keep process alive
                try:
                    while self._running_daemon and self._scheduler.is_running():
                        time.sleep(10)
                except KeyboardInterrupt:
                    pass
                finally:
                    self._stop_scheduler()
            else:
                self.stdout.write("Scheduler is running in background.")
        else:
            raise CommandError("Failed to start discovery scheduler")

    def _stop_scheduler(self):
        """Stop the discovery scheduler"""
        scheduler = get_discovery_scheduler()

        if scheduler.is_running():
            if scheduler.stop(timeout=30):
                self.stdout.write(
                    self.style.SUCCESS("✓ Discovery scheduler stopped successfully")
                )
            else:
                self.stdout.write(
                    self.style.WARNING("⚠ Scheduler stop timed out")
                )
        else:
            self.stdout.write("Scheduler is not running")

        self._running_daemon = False

    def _show_status(self, options):
        """Show scheduler status"""
        scheduler = get_discovery_scheduler()
        status = scheduler.get_status()

        self.stdout.write(f"\n=== Discovery Scheduler Status ===")
        self.stdout.write(f"Running: {self._format_status(status['running'])}")
        self.stdout.write(f"Active Tasks: {status['running_task_count']}")
        self.stdout.write(f"Pending Tasks: {status['pending_task_count']}")

        # Show configuration
        config = status['config']
        self.stdout.write(f"\n--- Configuration ---")
        self.stdout.write(f"Discovery Interval: {config.discovery_interval_hours} hours")
        self.stdout.write(f"Validation Interval: {config.validation_interval_hours} hours")
        self.stdout.write(f"Config Generation Interval: {config.config_generation_interval_hours} hours")
        self.stdout.write(f"Max Concurrent Tasks: {config.max_concurrent_tasks}")
        self.stdout.write(f"Quality Threshold: {config.quality_threshold}")
        self.stdout.write(f"Enabled: {config.enabled}")

        # Show last run times
        if status['last_run_times']:
            self.stdout.write(f"\n--- Last Run Times ---")
            for task_type, last_run in status['last_run_times'].items():
                self.stdout.write(f"{task_type}: {last_run.strftime('%Y-%m-%d %H:%M:%S')}")

        # Show detailed task information if requested
        if options.get('detail') and status['active_tasks']:
            self.stdout.write(f"\n--- Active Tasks ---")
            for task_id, task in status['active_tasks'].items():
                self._show_task_detail(task_id, task)

    def _show_task_detail(self, task_id: str, task):
        """Show detailed task information"""
        self.stdout.write(f"\nTask ID: {task_id}")
        self.stdout.write(f"  Type: {task.task_type}")
        self.stdout.write(f"  Status: {self._format_status(task.status)}")
        self.stdout.write(f"  Progress: {task.progress}/{task.total_items}")

        if task.started_at:
            self.stdout.write(f"  Started: {task.started_at.strftime('%Y-%m-%d %H:%M:%S')}")

        if task.completed_at:
            self.stdout.write(f"  Completed: {task.completed_at.strftime('%Y-%m-%d %H:%M:%S')}")

        if task.success_count > 0:
            self.stdout.write(f"  Successes: {task.success_count}")

        if task.error_count > 0:
            self.stdout.write(f"  Errors: {task.error_count}")

        if task.last_error:
            self.stdout.write(f"  Last Error: {task.last_error}")

    def _schedule_discovery(self, options):
        """Schedule a manual discovery task"""
        domains = [d.strip() for d in options['domains'].split(',')]
        scheduler = get_discovery_scheduler()

        task_id = scheduler.schedule_discovery_task(domains)
        self.stdout.write(
            self.style.SUCCESS(f"✓ Scheduled discovery task: {task_id}")
        )

        if options.get('wait'):
            self._wait_for_task(scheduler, task_id)

    def _schedule_validation(self, options):
        """Schedule a manual validation task"""
        endpoint_ids = None
        if options.get('endpoint_ids'):
            endpoint_ids = [int(id.strip()) for id in options['endpoint_ids'].split(',')]

        scheduler = get_discovery_scheduler()
        task_id = scheduler.schedule_validation_task(endpoint_ids)

        self.stdout.write(
            self.style.SUCCESS(f"✓ Scheduled validation task: {task_id}")
        )

        if options.get('wait'):
            self._wait_for_task(scheduler, task_id)

    def _schedule_config_generation(self, options):
        """Schedule a manual configuration generation task"""
        endpoint_ids = None
        if options.get('endpoint_ids'):
            endpoint_ids = [int(id.strip()) for id in options['endpoint_ids'].split(',')]

        scheduler = get_discovery_scheduler()
        task_id = scheduler.schedule_config_generation_task(endpoint_ids)

        self.stdout.write(
            self.style.SUCCESS(f"✓ Scheduled config generation task: {task_id}")
        )

        if options.get('wait'):
            self._wait_for_task(scheduler, task_id)

    def _cancel_task(self, options):
        """Cancel a running task"""
        task_id = options['task_id']
        scheduler = get_discovery_scheduler()

        if scheduler.cancel_task(task_id):
            self.stdout.write(
                self.style.SUCCESS(f"✓ Cancelled task: {task_id}")
            )
        else:
            self.stdout.write(
                self.style.ERROR(f"✗ Failed to cancel task: {task_id}")
            )

    def _wait_for_task(self, scheduler, task_id: str, timeout_seconds: int = 600):
        """Wait for a task to complete"""
        self.stdout.write(f"Waiting for task {task_id} to complete...")

        start_time = time.time()
        last_progress = -1

        while time.time() - start_time < timeout_seconds:
            task_status = scheduler.get_task_status(task_id)

            if not task_status:
                self.stdout.write(self.style.ERROR(f"✗ Task {task_id} not found"))
                return

            # Show progress updates
            if task_status.progress != last_progress:
                self.stdout.write(f"Progress: {task_status.progress}/{task_status.total_items}")
                last_progress = task_status.progress

            # Check if completed
            if task_status.status in ['completed', 'failed', 'cancelled']:
                self._show_task_completion(task_id, task_status)
                return

            time.sleep(5)

        self.stdout.write(self.style.WARNING(f"⚠ Task {task_id} did not complete within timeout"))

    def _show_task_completion(self, task_id: str, task_status):
        """Show task completion information"""
        if task_status.status == 'completed':
            self.stdout.write(
                self.style.SUCCESS(f"✓ Task {task_id} completed successfully")
            )
            self.stdout.write(f"  Successes: {task_status.success_count}")
            if task_status.error_count > 0:
                self.stdout.write(f"  Errors: {task_status.error_count}")
        elif task_status.status == 'failed':
            self.stdout.write(
                self.style.ERROR(f"✗ Task {task_id} failed")
            )
            if task_status.last_error:
                self.stdout.write(f"  Error: {task_status.last_error}")
        elif task_status.status == 'cancelled':
            self.stdout.write(
                self.style.WARNING(f"⚠ Task {task_id} was cancelled")
            )

    def _format_status(self, status) -> str:
        """Format status with colour coding"""
        if status == 'completed' or status is True:
            return self.style.SUCCESS(str(status))
        elif status == 'failed':
            return self.style.ERROR(str(status))
        elif status == 'running':
            return self.style.WARNING(str(status))
        elif status is False:
            return self.style.ERROR(str(status))
        else:
            return str(status)

    def _signal_handler(self, signum, frame):
        """Handle system signals for graceful shutdown"""
        if self._running_daemon:
            self.stdout.write(f"\nReceived signal {signum}, shutting down...")
            self._running_daemon = False