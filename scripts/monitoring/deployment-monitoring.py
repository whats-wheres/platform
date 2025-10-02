#!/usr/bin/env python3
"""
Real-time Deployment Monitoring Script
Provides comprehensive monitoring throughout the deployment process
References: docs/database-normalization/sql/monitoring-views.sql
"""

import os
import sys
import json
import time
import psutil
import psycopg2
import requests
import threading
import signal
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any
import subprocess
from collections import defaultdict, deque

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

class DeploymentMonitor:
    def __init__(self):
        self.project_root = project_root
        self.monitoring = True
        self.metrics_history = defaultdict(deque)
        self.alerts = []
        self.thresholds = {
            'cpu_percent': 80.0,
            'memory_percent': 85.0,
            'disk_percent': 90.0,
            'api_response_time': 5.0,
            'database_connections': 80,
            'error_rate': 5.0
        }
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
        
    def signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        print(f"\nReceived signal {signum}, shutting down monitoring...")
        self.monitoring = False
        
    def log_metric(self, category: str, metric: str, value: Any, timestamp: datetime = None):
        """Log a metric with timestamp"""
        if timestamp is None:
            timestamp = datetime.now()
            
        metric_data = {
            'timestamp': timestamp.isoformat(),
            'category': category,
            'metric': metric,
            'value': value
        }
        
        # Add to history (keep last 100 entries)
        key = f"{category}.{metric}"
        self.metrics_history[key].append(metric_data)
        if len(self.metrics_history[key]) > 100:
            self.metrics_history[key].popleft()
            
        # Check thresholds and generate alerts
        self.check_threshold(category, metric, value, timestamp)
        
        return metric_data
    
    def check_threshold(self, category: str, metric: str, value: Any, timestamp: datetime):
        """Check if metric exceeds threshold and generate alert"""
        threshold_key = f"{metric}"
        if threshold_key in self.thresholds:
            threshold = self.thresholds[threshold_key]
            
            if isinstance(value, (int, float)) and value > threshold:
                alert = {
                    'timestamp': timestamp.isoformat(),
                    'level': 'WARNING' if value > threshold else 'CRITICAL',
                    'category': category,
                    'metric': metric,
                    'value': value,
                    'threshold': threshold,
                    'message': f"{category}.{metric} ({value}) exceeded threshold ({threshold})"
                }
                
                self.alerts.append(alert)
                print(f"🚨 ALERT: {alert['message']}")
                
                # Keep only last 50 alerts
                if len(self.alerts) > 50:
                    self.alerts.pop(0)
    
    def monitor_database_performance(self) -> Dict[str, Any]:
        """Monitor database performance and health"""
        try:
            db_params = {
                'host': 'localhost',
                'port': 5432,
                'database': 'gis_platform',
                'user': 'postgres',
                'password': 'postgres'
            }
            
            conn = psycopg2.connect(**db_params)
            cursor = conn.cursor()
            
            metrics = {}
            
            # Active connections
            cursor.execute("""
                SELECT count(*) FROM pg_stat_activity 
                WHERE state = 'active' AND datname = 'gis_platform'
            """)
            active_connections = cursor.fetchone()[0]
            metrics['active_connections'] = active_connections
            self.log_metric('database', 'connections', active_connections)
            
            # Database size
            cursor.execute("""
                SELECT pg_size_pretty(pg_database_size('gis_platform')) as size,
                       pg_database_size('gis_platform') as size_bytes
            """)
            size_data = cursor.fetchone()
            metrics['database_size'] = size_data[0]
            metrics['database_size_bytes'] = size_data[1]
            
            # Query performance
            start_time = time.time()
            cursor.execute('SELECT COUNT(*) FROM datasets_dataset;')
            dataset_count = cursor.fetchone()[0]
            query_time = time.time() - start_time
            
            metrics['query_response_time'] = query_time
            metrics['dataset_count'] = dataset_count
            self.log_metric('database', 'query_time', query_time)
            
            # Check for long-running queries
            cursor.execute("""
                SELECT count(*) FROM pg_stat_activity 
                WHERE state = 'active' 
                AND query_start < now() - interval '30 seconds'
                AND datname = 'gis_platform'
            """)
            long_queries = cursor.fetchone()[0]
            metrics['long_running_queries'] = long_queries
            
            if long_queries > 0:
                self.log_metric('database', 'long_queries', long_queries)
                
            # Check for locks
            cursor.execute("""
                SELECT count(*) FROM pg_locks 
                WHERE NOT granted AND locktype = 'relation'
            """)
            blocked_queries = cursor.fetchone()[0]
            metrics['blocked_queries'] = blocked_queries
            
            # Migration progress (if migration table exists)
            try:
                cursor.execute("""
                    SELECT step_name, status, records_processed, 
                           start_time, end_time 
                    FROM migration_progress 
                    ORDER BY start_time DESC LIMIT 10
                """)
                migration_progress = cursor.fetchall()
                metrics['migration_progress'] = [
                    {
                        'step': row[0],
                        'status': row[1], 
                        'records': row[2],
                        'start_time': row[3].isoformat() if row[3] else None,
                        'end_time': row[4].isoformat() if row[4] else None
                    }
                    for row in migration_progress
                ]
            except psycopg2.Error:
                # Migration table doesn't exist yet
                metrics['migration_progress'] = []
                
            conn.close()
            return metrics
            
        except Exception as e:
            print(f"Database monitoring error: {e}")
            return {'error': str(e)}
    
    def monitor_application_performance(self) -> Dict[str, Any]:
        """Monitor application performance and health"""
        try:
            metrics = {}
            
            # API health check
            start_time = time.time()
            try:
                response = requests.get('http://localhost:8000/health/', timeout=10)
                api_response_time = time.time() - start_time
                
                metrics['api_status'] = response.status_code
                metrics['api_response_time'] = api_response_time
                metrics['api_healthy'] = response.status_code == 200
                
                self.log_metric('application', 'api_response_time', api_response_time)
                
            except requests.RequestException as e:
                metrics['api_error'] = str(e)
                metrics['api_healthy'] = False
                
            # API endpoint tests
            endpoints_to_test = [
                '/api/datasets/datasets/',
                '/api/datasets/datasets/statistics/',
            ]
            
            endpoint_metrics = {}
            for endpoint in endpoints_to_test:
                try:
                    start_time = time.time()
                    response = requests.get(f'http://localhost:8000{endpoint}', timeout=15)
                    response_time = time.time() - start_time
                    
                    endpoint_metrics[endpoint] = {
                        'status': response.status_code,
                        'response_time': response_time,
                        'healthy': response.status_code == 200
                    }
                    
                    if response.status_code == 200:
                        try:
                            data = response.json()
                            if 'results' in data:
                                endpoint_metrics[endpoint]['result_count'] = len(data['results'])
                        except:
                            pass
                            
                except requests.RequestException as e:
                    endpoint_metrics[endpoint] = {
                        'error': str(e),
                        'healthy': False
                    }
                    
            metrics['endpoints'] = endpoint_metrics
            
            # Frontend health check
            try:
                start_time = time.time()
                response = requests.get('http://localhost:3000/', timeout=10)
                frontend_response_time = time.time() - start_time
                
                metrics['frontend_status'] = response.status_code
                metrics['frontend_response_time'] = frontend_response_time
                metrics['frontend_healthy'] = response.status_code == 200
                
            except requests.RequestException as e:
                metrics['frontend_error'] = str(e)
                metrics['frontend_healthy'] = False
                
            return metrics
            
        except Exception as e:
            print(f"Application monitoring error: {e}")
            return {'error': str(e)}
    
    def monitor_system_resources(self) -> Dict[str, Any]:
        """Monitor system resource usage"""
        try:
            metrics = {}
            
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            metrics['cpu_percent'] = cpu_percent
            self.log_metric('system', 'cpu_percent', cpu_percent)
            
            # Memory usage
            memory = psutil.virtual_memory()
            metrics['memory_percent'] = memory.percent
            metrics['memory_available_gb'] = memory.available / (1024**3)
            metrics['memory_used_gb'] = memory.used / (1024**3)
            self.log_metric('system', 'memory_percent', memory.percent)
            
            # Disk usage
            disk = psutil.disk_usage('/')
            disk_percent = (disk.used / disk.total) * 100
            metrics['disk_percent'] = disk_percent
            metrics['disk_free_gb'] = disk.free / (1024**3)
            metrics['disk_used_gb'] = disk.used / (1024**3)
            self.log_metric('system', 'disk_percent', disk_percent)
            
            # Network I/O
            network = psutil.net_io_counters()
            metrics['network_bytes_sent'] = network.bytes_sent
            metrics['network_bytes_recv'] = network.bytes_recv
            
            # Load average (Linux/Unix only)
            try:
                load_avg = os.getloadavg()
                metrics['load_average'] = {
                    '1min': load_avg[0],
                    '5min': load_avg[1],
                    '15min': load_avg[2]
                }
            except AttributeError:
                # Not available on Windows
                pass
                
            return metrics
            
        except Exception as e:
            print(f"System monitoring error: {e}")
            return {'error': str(e)}
    
    def monitor_docker_containers(self) -> Dict[str, Any]:
        """Monitor Docker container health and resource usage"""
        try:
            metrics = {}
            
            # Get container status
            result = subprocess.run(
                ['docker-compose', 'ps', '--format', 'json'],
                capture_output=True, text=True, timeout=30,
                cwd=self.project_root
            )
            
            if result.returncode == 0:
                try:
                    # Parse docker-compose ps output
                    containers = []
                    for line in result.stdout.strip().split('\n'):
                        if line.strip():
                            try:
                                container_data = json.loads(line)
                                containers.append(container_data)
                            except json.JSONDecodeError:
                                # Fallback to parsing text output
                                pass
                                
                    metrics['containers'] = containers
                    
                    # Count healthy containers
                    healthy_containers = sum(1 for c in containers 
                                           if c.get('State', '').lower() == 'running')
                    metrics['healthy_containers'] = healthy_containers
                    metrics['total_containers'] = len(containers)
                    
                except Exception as e:
                    # Fallback: just check if containers are running
                    running_containers = result.stdout.count('Up')
                    metrics['healthy_containers'] = running_containers
                    
            # Get resource usage for specific containers
            container_names = ['gis_data_platform-api-1', 'gis_data_platform-db-1', 'gis_data_platform-frontend-1']
            container_stats = {}
            
            for container in container_names:
                try:
                    stats_result = subprocess.run(
                        ['docker', 'stats', container, '--no-stream', '--format', 
                         'table {{.Container}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}'],
                        capture_output=True, text=True, timeout=10
                    )
                    
                    if stats_result.returncode == 0 and stats_result.stdout:
                        lines = stats_result.stdout.strip().split('\n')
                        if len(lines) > 1:  # Skip header
                            parts = lines[1].split('\t')
                            if len(parts) >= 4:
                                container_stats[container] = {
                                    'cpu_percent': parts[1].replace('%', ''),
                                    'memory_usage': parts[2],
                                    'memory_percent': parts[3].replace('%', '')
                                }
                                
                except Exception as e:
                    container_stats[container] = {'error': str(e)}
                    
            metrics['container_stats'] = container_stats
            
            return metrics
            
        except Exception as e:
            print(f"Docker monitoring error: {e}")
            return {'error': str(e)}
    
    def monitor_deployment_progress(self) -> Dict[str, Any]:
        """Monitor deployment progress and status"""
        try:
            metrics = {}
            
            # Check for deployment log files
            log_dir = self.project_root / 'logs'
            if log_dir.exists():
                log_files = list(log_dir.glob('*deployment*.log'))
                if log_files:
                    latest_log = max(log_files, key=lambda x: x.stat().st_mtime)
                    
                    # Read last few lines of deployment log
                    try:
                        with open(latest_log, 'r') as f:
                            lines = f.readlines()
                            recent_lines = lines[-10:] if len(lines) > 10 else lines
                            
                        metrics['latest_log_file'] = str(latest_log)
                        metrics['recent_log_entries'] = [line.strip() for line in recent_lines]
                        
                        # Count errors and warnings in recent entries
                        error_count = sum(1 for line in recent_lines if 'ERROR' in line)
                        warning_count = sum(1 for line in recent_lines if 'WARNING' in line)
                        
                        metrics['recent_errors'] = error_count
                        metrics['recent_warnings'] = warning_count
                        
                    except Exception as e:
                        metrics['log_read_error'] = str(e)
                        
            # Check maintenance mode
            maintenance_file = self.project_root / 'maintenance.flag'
            metrics['maintenance_mode'] = maintenance_file.exists()
            
            # Check deployment scripts status
            scripts_dir = self.project_root / 'scripts' / 'deploy'
            if scripts_dir.exists():
                script_files = [
                    'production-deployment.sh',
                    'pre-deployment-validation.py',
                    'post-deployment-validation.py',
                    'rollback-procedures.sh'
                ]
                
                existing_scripts = []
                for script in script_files:
                    script_path = scripts_dir / script
                    if script_path.exists():
                        existing_scripts.append(script)
                        
                metrics['deployment_scripts_ready'] = len(existing_scripts) == len(script_files)
                metrics['existing_scripts'] = existing_scripts
                
            return metrics
            
        except Exception as e:
            print(f"Deployment progress monitoring error: {e}")
            return {'error': str(e)}
    
    def generate_dashboard_update(self) -> Dict[str, Any]:
        """Generate dashboard update with all current metrics"""
        timestamp = datetime.now()
        
        dashboard_data = {
            'timestamp': timestamp.isoformat(),
            'database': self.monitor_database_performance(),
            'application': self.monitor_application_performance(),
            'system': self.monitor_system_resources(),
            'docker': self.monitor_docker_containers(),
            'deployment': self.monitor_deployment_progress(),
            'alerts': self.alerts[-10:],  # Last 10 alerts
            'monitoring_status': 'active' if self.monitoring else 'stopped'
        }
        
        return dashboard_data
    
    def save_metrics(self, dashboard_data: Dict[str, Any]):
        """Save metrics to file"""
        try:
            metrics_dir = self.project_root / 'logs' / 'metrics'
            metrics_dir.mkdir(parents=True, exist_ok=True)
            
            # Save latest metrics
            latest_file = metrics_dir / 'latest_metrics.json'
            with open(latest_file, 'w') as f:
                json.dump(dashboard_data, f, indent=2, default=str)
                
            # Save historical metrics (one file per hour)
            hour_file = metrics_dir / f"metrics_{datetime.now().strftime('%Y%m%d_%H')}.json"
            
            # Load existing hourly data or create new
            hourly_data = []
            if hour_file.exists():
                try:
                    with open(hour_file, 'r') as f:
                        hourly_data = json.load(f)
                except:
                    hourly_data = []
                    
            hourly_data.append(dashboard_data)
            
            # Keep only last 60 entries per hour (1 per minute max)
            if len(hourly_data) > 60:
                hourly_data = hourly_data[-60:]
                
            with open(hour_file, 'w') as f:
                json.dump(hourly_data, f, indent=2, default=str)
                
        except Exception as e:
            print(f"Error saving metrics: {e}")
    
    def print_dashboard(self, dashboard_data: Dict[str, Any]):
        """Print real-time dashboard to console"""
        os.system('clear' if os.name == 'posix' else 'cls')
        
        print("=" * 80)
        print(f"🚀 DEPLOYMENT MONITORING DASHBOARD - {dashboard_data['timestamp']}")
        print("=" * 80)
        
        # System Resources
        system = dashboard_data.get('system', {})
        if not system.get('error'):
            print(f"\n📊 SYSTEM RESOURCES:")
            print(f"   CPU: {system.get('cpu_percent', 0):.1f}% | " +
                  f"Memory: {system.get('memory_percent', 0):.1f}% | " +
                  f"Disk: {system.get('disk_percent', 0):.1f}%")
            print(f"   Memory: {system.get('memory_used_gb', 0):.1f}GB used, " +
                  f"{system.get('memory_available_gb', 0):.1f}GB available")
        
        # Database
        database = dashboard_data.get('database', {})
        if not database.get('error'):
            print(f"\n🗄️  DATABASE:")
            print(f"   Connections: {database.get('active_connections', 0)} active")
            print(f"   Query Time: {database.get('query_response_time', 0):.3f}s")
            print(f"   Dataset Count: {database.get('dataset_count', 0)}")
            print(f"   Size: {database.get('database_size', 'Unknown')}")
            
            if database.get('long_running_queries', 0) > 0:
                print(f"   ⚠️  Long Queries: {database['long_running_queries']}")
        
        # Application
        application = dashboard_data.get('application', {})
        if not application.get('error'):
            print(f"\n🌐 APPLICATION:")
            api_status = "✅ Healthy" if application.get('api_healthy') else "❌ Unhealthy"
            print(f"   API: {api_status} ({application.get('api_response_time', 0):.3f}s)")
            
            frontend_status = "✅ Healthy" if application.get('frontend_healthy') else "❌ Unhealthy"
            print(f"   Frontend: {frontend_status}")
            
            # Show endpoint health
            endpoints = application.get('endpoints', {})
            healthy_endpoints = sum(1 for ep in endpoints.values() if ep.get('healthy', False))
            print(f"   Endpoints: {healthy_endpoints}/{len(endpoints)} healthy")
        
        # Docker
        docker = dashboard_data.get('docker', {})
        if not docker.get('error'):
            print(f"\n🐳 DOCKER:")
            healthy = docker.get('healthy_containers', 0)
            total = docker.get('total_containers', 0)
            print(f"   Containers: {healthy}/{total} running")
        
        # Deployment
        deployment = dashboard_data.get('deployment', {})
        if not deployment.get('error'):
            print(f"\n🚀 DEPLOYMENT:")
            maintenance = "Yes" if deployment.get('maintenance_mode') else "No"
            print(f"   Maintenance Mode: {maintenance}")
            print(f"   Scripts Ready: {deployment.get('deployment_scripts_ready', False)}")
            
            recent_errors = deployment.get('recent_errors', 0)
            recent_warnings = deployment.get('recent_warnings', 0)
            if recent_errors > 0 or recent_warnings > 0:
                print(f"   Recent Issues: {recent_errors} errors, {recent_warnings} warnings")
        
        # Alerts
        alerts = dashboard_data.get('alerts', [])
        if alerts:
            print(f"\n🚨 RECENT ALERTS ({len(alerts)}):")
            for alert in alerts[-5:]:  # Show last 5 alerts
                timestamp = alert['timestamp'][:19]  # Remove microseconds
                print(f"   {timestamp}: {alert['message']}")
        
        print(f"\n⏱️  Monitoring since: {datetime.now().strftime('%H:%M:%S')}")
        print("   Press Ctrl+C to stop monitoring")
        print("=" * 80)
    
    def run_monitoring(self, update_interval: int = 30, dashboard_mode: bool = True):
        """Run continuous monitoring"""
        print(f"🚀 Starting deployment monitoring (update every {update_interval}s)...")
        
        try:
            while self.monitoring:
                dashboard_data = self.generate_dashboard_update()
                
                # Save metrics
                self.save_metrics(dashboard_data)
                
                # Display dashboard
                if dashboard_mode:
                    self.print_dashboard(dashboard_data)
                else:
                    # Just print summary
                    timestamp = dashboard_data['timestamp'][:19]
                    system = dashboard_data.get('system', {})
                    database = dashboard_data.get('database', {})
                    application = dashboard_data.get('application', {})
                    
                    print(f"[{timestamp}] CPU: {system.get('cpu_percent', 0):.1f}% | " +
                          f"Memory: {system.get('memory_percent', 0):.1f}% | " +
                          f"API: {application.get('api_response_time', 0):.3f}s | " +
                          f"DB: {database.get('query_response_time', 0):.3f}s")
                
                # Sleep until next update
                time.sleep(update_interval)
                
        except KeyboardInterrupt:
            print("\n\n🛑 Monitoring stopped by user")
        except Exception as e:
            print(f"\n\n❌ Monitoring error: {e}")
        finally:
            self.monitoring = False
            
            # Save final metrics
            final_data = self.generate_dashboard_update()
            self.save_metrics(final_data)
            
            print("📊 Final metrics saved")
            print("✅ Monitoring shutdown complete")

def main():
    """Main monitoring function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Deployment Monitoring Dashboard')
    parser.add_argument('--interval', type=int, default=30, 
                       help='Update interval in seconds (default: 30)')
    parser.add_argument('--no-dashboard', action='store_true',
                       help='Disable dashboard mode (summary only)')
    parser.add_argument('--save-only', action='store_true',
                       help='Save metrics to file without display')
    
    args = parser.parse_args()
    
    monitor = DeploymentMonitor()
    
    if args.save_only:
        # Just save one snapshot and exit
        dashboard_data = monitor.generate_dashboard_update()
        monitor.save_metrics(dashboard_data)
        print("📊 Metrics snapshot saved")
    else:
        # Run continuous monitoring
        monitor.run_monitoring(
            update_interval=args.interval,
            dashboard_mode=not args.no_dashboard
        )

if __name__ == '__main__':
    main()