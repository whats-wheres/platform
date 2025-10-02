#!/usr/bin/env python
"""
Django management command for centralised maintenance mode control.

This command provides a single point of control for managing maintenance mode
across the GIS Data Platform, replacing scattered maintenance flag handling
across multiple deployment scripts.

Usage:
    python manage.py maintenance_mode enable --reason "Database normalisation"
    python manage.py maintenance_mode disable
    python manage.py maintenance_mode status
    python manage.py maintenance_mode check
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.utils import timezone


class Command(BaseCommand):
    """
    Centralised maintenance mode management command.
    
    Provides consistent maintenance mode control across deployment phases,
    with standardised flag file format and integration points for load balancers,
    user notifications, and monitoring systems.
    """
    
    help = 'Manage maintenance mode for the GIS Data Platform'
    
    def add_arguments(self, parser):
        """Add command line arguments."""
        parser.add_argument(
            'action',
            choices=['enable', 'disable', 'status', 'check'],
            help='Action to perform: enable/disable/status/check maintenance mode'
        )
        
        parser.add_argument(
            '--reason',
            type=str,
            help='Reason for enabling maintenance mode (required for enable action)'
        )
        
        parser.add_argument(
            '--duration',
            type=int,
            help='Expected duration in minutes (optional for enable action)'
        )
        
        parser.add_argument(
            '--contact',
            type=str,
            help='Contact information for maintenance (optional)'
        )
        
        parser.add_argument(
            '--notify-users',
            action='store_true',
            help='Send user notifications when enabling/disabling'
        )
        
        parser.add_argument(
            '--update-lb',
            action='store_true',
            help='Update load balancer maintenance endpoints'
        )
        
        parser.add_argument(
            '--quiet',
            action='store_true',
            help='Suppress output (for scripting)'
        )

    def __init__(self, *args, **kwargs):
        """Initialise command with configuration."""
        super().__init__(*args, **kwargs)
        
        # Determine project root (where manage.py is located)
        self.project_root = Path(settings.BASE_DIR).parent.parent
        self.maintenance_file = self.project_root / 'maintenance.flag'
        
        # Configuration for external integrations
        self.config = {
            'notifications_script': self.project_root / 'scripts' / 'deploy' / 'user-communication.py',
            'maintenance_endpoint': os.getenv('MAINTENANCE_ENDPOINT'),
            'status_page_url': os.getenv('STATUS_PAGE_URL'),
        }

    def handle(self, *args, **options):
        """Main command handler."""
        action = options['action']
        
        try:
            if action == 'enable':
                self._enable_maintenance_mode(options)
            elif action == 'disable':
                self._disable_maintenance_mode(options)
            elif action == 'status':
                self._show_status(options)
            elif action == 'check':
                self._check_status(options)
        except Exception as e:
            raise CommandError(f'Maintenance mode command failed: {e}')

    def _enable_maintenance_mode(self, options: Dict[str, Any]) -> None:
        """Enable maintenance mode with comprehensive integration."""
        reason = options.get('reason')
        if not reason:
            raise CommandError('--reason is required when enabling maintenance mode')
        
        duration = options.get('duration')
        contact = options.get('contact', 'support@gisdataplatform.com')
        
        # Create maintenance mode configuration
        maintenance_config = {
            'maintenance_mode': True,
            'start_time': timezone.now().isoformat(),
            'reason': reason,
            'contact': contact,
            'enabled_by': 'django_management_command',
            'expected_duration_minutes': duration,
            'status': 'active'
        }
        
        # Write maintenance flag file
        try:
            with open(self.maintenance_file, 'w') as f:
                json.dump(maintenance_config, f, indent=2)
            
            # Clear and set cache keys across all instances
            self._update_cache_keys(True, maintenance_config)
            
            if not options.get('quiet'):
                self.stdout.write(
                    self.style.WARNING(f'✓ Maintenance mode enabled')
                )
                self.stdout.write(f'  Reason: {reason}')
                if duration:
                    self.stdout.write(f'  Expected duration: {duration} minutes')
                self.stdout.write(f'  Flag file: {self.maintenance_file}')
        
        except IOError as e:
            raise CommandError(f'Failed to write maintenance flag file: {e}')
        
        # Send user notifications if requested
        if options.get('notify_users'):
            self._send_notifications('maintenance_start', maintenance_config, options)
        
        # Update load balancer if requested
        if options.get('update_lb'):
            self._update_load_balancer('enable', maintenance_config, options)
        
        if not options.get('quiet'):
            self.stdout.write(
                self.style.SUCCESS('Maintenance mode enabled successfully')
            )

    def _disable_maintenance_mode(self, options: Dict[str, Any]) -> None:
        """Disable maintenance mode and clean up integrations."""
        if not self.maintenance_file.exists():
            if not options.get('quiet'):
                self.stdout.write(
                    self.style.WARNING('Maintenance mode was not enabled')
                )
            return
        
        # Read existing configuration for notifications
        try:
            with open(self.maintenance_file, 'r') as f:
                maintenance_config = json.load(f)
        except (IOError, json.JSONDecodeError):
            maintenance_config = {}
        
        # Calculate actual duration
        if 'start_time' in maintenance_config:
            try:
                start_time = datetime.fromisoformat(maintenance_config['start_time'].replace('Z', '+00:00'))
                actual_duration = (timezone.now() - start_time).total_seconds() / 60
                maintenance_config['actual_duration_minutes'] = int(actual_duration)
            except ValueError:
                pass
        
        # Remove maintenance flag file
        try:
            self.maintenance_file.unlink()
            
            # Clear maintenance cache keys across all instances
            self._update_cache_keys(False, maintenance_config)
            
            if not options.get('quiet'):
                self.stdout.write(
                    self.style.SUCCESS('✓ Maintenance mode disabled')
                )
                if 'actual_duration_minutes' in maintenance_config:
                    self.stdout.write(f'  Duration: {maintenance_config["actual_duration_minutes"]} minutes')
                self.stdout.write(f'  Flag file removed: {self.maintenance_file}')
        
        except IOError as e:
            raise CommandError(f'Failed to remove maintenance flag file: {e}')
        
        # Send user notifications if requested  
        if options.get('notify_users'):
            self._send_notifications('maintenance_complete', maintenance_config, options)
        
        # Update load balancer if requested
        if options.get('update_lb'):
            self._update_load_balancer('disable', maintenance_config, options)
        
        if not options.get('quiet'):
            self.stdout.write(
                self.style.SUCCESS('Maintenance mode disabled successfully')
            )

    def _show_status(self, options: Dict[str, Any]) -> None:
        """Show detailed maintenance mode status."""
        if not self.maintenance_file.exists():
            self.stdout.write(
                self.style.SUCCESS('Maintenance mode: DISABLED')
            )
            return
        
        try:
            with open(self.maintenance_file, 'r') as f:
                config = json.load(f)
        except (IOError, json.JSONDecodeError) as e:
            self.stdout.write(
                self.style.ERROR(f'Error reading maintenance file: {e}')
            )
            return
        
        self.stdout.write(
            self.style.WARNING('Maintenance mode: ENABLED')
        )
        
        # Display configuration details
        if 'start_time' in config:
            self.stdout.write(f'  Start time: {config["start_time"]}')
        
        if 'reason' in config:
            self.stdout.write(f'  Reason: {config["reason"]}')
        
        if 'expected_duration_minutes' in config:
            self.stdout.write(f'  Expected duration: {config["expected_duration_minutes"]} minutes')
        
        if 'contact' in config:
            self.stdout.write(f'  Contact: {config["contact"]}')
        
        # Calculate elapsed time
        if 'start_time' in config:
            try:
                start_time = datetime.fromisoformat(config['start_time'].replace('Z', '+00:00'))
                elapsed = (timezone.now() - start_time).total_seconds() / 60
                self.stdout.write(f'  Elapsed time: {int(elapsed)} minutes')
            except ValueError:
                pass
        
        self.stdout.write(f'  Flag file: {self.maintenance_file}')

    def _check_status(self, options: Dict[str, Any]) -> None:
        """Check maintenance mode status (machine-readable)."""
        is_enabled = self.maintenance_file.exists()
        
        if options.get('quiet'):
            # Return exit code: 0 = enabled, 1 = disabled
            sys.exit(0 if is_enabled else 1)
        else:
            # Print simple status
            print('enabled' if is_enabled else 'disabled')

    def _send_notifications(self, event_type: str, config: Dict[str, Any], options: Dict[str, Any]) -> None:
        """Send user notifications via the communication script."""
        notifications_script = self.config['notifications_script']
        
        if not notifications_script.exists():
            if not options.get('quiet'):
                self.stdout.write(
                    self.style.WARNING('User notifications script not found')
                )
            return
        
        try:
            import subprocess
            result = subprocess.run([
                sys.executable, str(notifications_script), event_type
            ], capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0:
                if not options.get('quiet'):
                    self.stdout.write('✓ User notifications sent')
            else:
                if not options.get('quiet'):
                    self.stdout.write(
                        self.style.WARNING(f'User notifications failed: {result.stderr}')
                    )
        
        except Exception as e:
            if not options.get('quiet'):
                self.stdout.write(
                    self.style.WARNING(f'Failed to send notifications: {e}')
                )

    def _update_load_balancer(self, action: str, config: Dict[str, Any], options: Dict[str, Any]) -> None:
        """Update load balancer maintenance endpoints."""
        endpoint = self.config['maintenance_endpoint']
        
        if not endpoint:
            if not options.get('quiet'):
                self.stdout.write(
                    self.style.WARNING('Load balancer endpoint not configured')
                )
            return
        
        try:
            import requests
            
            url = f'{endpoint}/{action}'
            payload = {
                'maintenance': action == 'enable',
                'reason': config.get('reason', 'Maintenance in progress'),
                'timestamp': timezone.now().isoformat()
            }
            
            response = requests.post(url, json=payload, timeout=10)
            response.raise_for_status()
            
            if not options.get('quiet'):
                self.stdout.write(f'✓ Load balancer updated ({action})')
        
        except Exception as e:
            if not options.get('quiet'):
                self.stdout.write(
                    self.style.WARNING(f'Load balancer update failed: {e}')
                )

    def _update_cache_keys(self, enable: bool, config: Dict[str, Any]) -> None:
        """Update cache keys across all instances for maintenance mode."""
        try:
            from django.core.cache import cache
            
            if enable:
                # Set maintenance mode cache keys
                cache.set('maintenance_mode', True, timeout=None)
                cache.set('maintenance_start_time', config.get('start_time'), timeout=None)
                cache.set('maintenance_reason', config.get('reason'), timeout=None)
                cache.set('system_status', 'maintenance', timeout=None)
            else:
                # Clear maintenance mode cache keys
                cache.delete('maintenance_mode')
                cache.delete('maintenance_start_time')
                cache.delete('maintenance_reason')
                cache.set('system_status', 'operational', timeout=None)
            
        except Exception as e:
            # Log the error but don't fail the command
            self.stdout.write(
                self.style.WARNING(f'Cache update failed: {e}')
            )