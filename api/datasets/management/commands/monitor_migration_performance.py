"""
Django management command to monitor migration performance and database health.
Provides comprehensive monitoring, alerting, and performance analysis capabilities.
"""

from django.core.management.base import BaseCommand
from django.db import connection
from django.core.mail import send_mail
from django.conf import settings
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
import psutil
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('migration_monitoring.log')
    ]
)
logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Monitor migration performance and database health with alerting capabilities'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--continuous',
            action='store_true',
            help='Run continuous monitoring (checks every 30 seconds)'
        )
        parser.add_argument(
            '--interval',
            type=int,
            default=30,
            help='Monitoring interval in seconds (default: 30)'
        )
        parser.add_argument(
            '--alert-email',
            type=str,
            help='Email address for critical alerts'
        )
        parser.add_argument(
            '--report-only',
            action='store_true',
            help='Generate performance report only (no monitoring)'
        )
        parser.add_argument(
            '--export-metrics',
            type=str,
            help='Export metrics to JSON file'
        )
        parser.add_argument(
            '--check-locks',
            action='store_true',
            help='Check for database locks and blocking queries'
        )
        parser.add_argument(
            '--vacuum-analyze',
            action='store_true',
            help='Run VACUUM ANALYZE on migration tables'
        )
        parser.add_argument(
            '--refresh-stats',
            action='store_true',
            help='Refresh materialized view statistics'
        )

    def handle(self, *args, **options):
        """Main command handler"""
        
        self.options = options
        
        try:
            if options['vacuum_analyze']:
                return self.run_vacuum_analyze()
            
            if options['refresh_stats']:
                return self.refresh_materialized_view_stats()
            
            if options['check_locks']:
                return self.check_database_locks()
            
            if options['report_only']:
                return self.generate_performance_report()
            
            if options['continuous']:
                return self.run_continuous_monitoring()
            
            # Default: single monitoring check
            return self.run_single_monitoring_check()
            
        except KeyboardInterrupt:
            self.stdout.write('\nMonitoring stopped by user.')
        except Exception as e:
            logger.error(f"Monitoring failed: {str(e)}")
            self.stdout.write(self.style.ERROR(f"Monitoring failed: {str(e)}"))

    def run_continuous_monitoring(self):
        """Run continuous monitoring with specified interval"""
        
        self.stdout.write(self.style.SUCCESS('Starting Continuous Migration Monitoring'))
        self.stdout.write(f"Monitoring interval: {self.options['interval']} seconds")
        self.stdout.write('Press Ctrl+C to stop monitoring\n')
        
        check_count = 0
        alert_history = []
        
        while True:
            try:
                check_count += 1
                timestamp = datetime.now()
                
                self.stdout.write(f"[{timestamp.strftime('%Y-%m-%d %H:%M:%S')}] Check #{check_count}")
                self.stdout.write('-' * 60)
                
                # Perform monitoring checks
                metrics = self.collect_performance_metrics()
                alerts = self.analyze_metrics_for_alerts(metrics)
                
                # Display current status
                self.display_monitoring_summary(metrics)
                
                # Handle alerts
                if alerts:
                    self.handle_alerts(alerts, alert_history)
                
                # Export metrics if requested
                if self.options['export_metrics']:
                    self.export_metrics_to_file(metrics, timestamp)
                
                self.stdout.write('')  # Empty line for readability
                time.sleep(self.options['interval'])
                
            except KeyboardInterrupt:
                raise
            except Exception as e:
                logger.error(f"Monitoring check failed: {str(e)}")
                self.stdout.write(self.style.ERROR(f"Check failed: {str(e)}"))
                time.sleep(self.options['interval'])

    def run_single_monitoring_check(self):
        """Run a single monitoring check and display results"""
        
        self.stdout.write(self.style.SUCCESS('Migration Performance Monitor'))
        self.stdout.write('=' * 60)
        
        timestamp = datetime.now()
        metrics = self.collect_performance_metrics()
        
        self.display_detailed_metrics(metrics)
        
        alerts = self.analyze_metrics_for_alerts(metrics)
        if alerts:
            self.stdout.write(self.style.WARNING('\n⚠️  ALERTS DETECTED:'))
            for alert in alerts:
                self.stdout.write(f"  • {alert['severity']}: {alert['message']}")
        
        if self.options['export_metrics']:
            self.export_metrics_to_file(metrics, timestamp)

    def collect_performance_metrics(self):
        """Collect comprehensive performance metrics"""
        
        metrics = {
            'timestamp': datetime.now().isoformat(),
            'database': self.collect_database_metrics(),
            'migration': self.collect_migration_metrics(),
            'system': self.collect_system_metrics(),
            'materialized_views': self.collect_materialized_view_metrics(),
            'spatial': self.collect_spatial_performance_metrics()
        }
        
        return metrics

    def collect_database_metrics(self):
        """Collect database-level performance metrics"""
        
        db_metrics = {}
        
        with connection.cursor() as cursor:
            # Database size and growth
            cursor.execute("""
                SELECT 
                    pg_size_pretty(pg_database_size(current_database())) as db_size,
                    pg_database_size(current_database()) as db_size_bytes
            """)
            size_info = cursor.fetchone()
            db_metrics['database_size'] = {
                'pretty': size_info[0],
                'bytes': size_info[1]
            }
            
            # Active connections and locks
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_connections,
                    COUNT(*) FILTER (WHERE state = 'active') as active_connections,
                    COUNT(*) FILTER (WHERE state = 'idle') as idle_connections,
                    COUNT(*) FILTER (WHERE wait_event IS NOT NULL) as waiting_connections
                FROM pg_stat_activity
                WHERE datname = current_database()
            """)
            conn_info = cursor.fetchone()
            db_metrics['connections'] = {
                'total': conn_info[0],
                'active': conn_info[1],
                'idle': conn_info[2],
                'waiting': conn_info[3]
            }
            
            # Query performance statistics (with pg_stat_statements guard)
            try:
                cursor.execute("""
                    SELECT 
                        ROUND(AVG(mean_exec_time)::numeric, 2) as avg_query_time_ms,
                        ROUND(MAX(mean_exec_time)::numeric, 2) as max_query_time_ms,
                        SUM(calls) as total_calls,
                        COUNT(*) as unique_queries
                    FROM pg_stat_statements
                    WHERE dbid = (SELECT oid FROM pg_database WHERE datname = current_database())
                    AND calls > 0
                """)
                
                query_stats = cursor.fetchone()
                if query_stats and query_stats[0]:
                    db_metrics['query_performance'] = {
                        'avg_exec_time_ms': float(query_stats[0]),
                        'max_exec_time_ms': float(query_stats[1]),
                        'total_calls': query_stats[2],
                        'unique_queries': query_stats[3]
                    }
                else:
                    db_metrics['query_performance'] = {'available': False}
            except Exception as e:
                db_metrics['query_performance'] = {
                    'available': False, 
                    'error': str(e)
                }
            
            # Lock information
            cursor.execute("""
                SELECT 
                    mode,
                    COUNT(*) as count
                FROM pg_locks
                WHERE database = (SELECT oid FROM pg_database WHERE datname = current_database())
                GROUP BY mode
                ORDER BY count DESC
            """)
            
            locks = cursor.fetchall()
            db_metrics['locks'] = {lock[0]: lock[1] for lock in locks}
            
            # Index usage statistics for migration tables
            cursor.execute("""
                SELECT 
                    schemaname,
                    tablename,
                    indexname,
                    idx_tup_read,
                    idx_tup_fetch,
                    idx_scan
                FROM pg_stat_user_indexes 
                WHERE tablename IN ('dataset', 'dataset_coverage', 'dataset_country', 'dataset_classification')
                ORDER BY idx_tup_read DESC
                LIMIT 10
            """)
            
            index_stats = cursor.fetchall()
            db_metrics['index_usage'] = [
                {
                    'table': row[1],
                    'index': row[2],
                    'tuples_read': row[3],
                    'tuples_fetched': row[4],
                    'scans': row[5]
                }
                for row in index_stats
            ]
        
        return db_metrics

    def collect_migration_metrics(self):
        """Collect migration-specific metrics"""
        
        migration_metrics = {}
        
        with connection.cursor() as cursor:
            # Table row counts and sizes
            migration_tables = [
                'dataset', 'dataset_coverage', 'dataset_country', 
                'dataset_classification', 'dataset_endpoint', 'dataset_usage',
                'country', 'classification'
            ]
            
            table_stats = []
            for table in migration_tables:
                try:
                    cursor.execute(f"""
                        SELECT 
                            '{table}' as table_name,
                            COUNT(*) as row_count,
                            pg_size_pretty(pg_total_relation_size('{table}')) as size_pretty,
                            pg_total_relation_size('{table}') as size_bytes
                        FROM {table}
                    """)
                    
                    stats = cursor.fetchone()
                    table_stats.append({
                        'table_name': stats[0],
                        'row_count': stats[1],
                        'size_pretty': stats[2],
                        'size_bytes': stats[3]
                    })
                except Exception as e:
                    table_stats.append({
                        'table_name': table,
                        'error': str(e)
                    })
            
            migration_metrics['table_statistics'] = table_stats
            
            # Migration completeness check
            try:
                cursor.execute("SELECT * FROM validate_dataset_migration()")
                validation_results = cursor.fetchall()
                
                migration_metrics['completeness'] = [
                    {
                        'validation_type': row[0],
                        'total_original': row[1],
                        'total_migrated': row[2],
                        'missing_count': row[3],
                        'migration_percent': float(row[4]) if row[4] else 0.0,
                        'validation_status': row[5]
                    }
                    for row in validation_results
                ]
            except Exception as e:
                migration_metrics['completeness'] = {'error': str(e)}
            
            # Country detection statistics
            try:
                cursor.execute("SELECT * FROM get_country_detection_stats()")
                country_stats = cursor.fetchone()
                
                if country_stats:
                    migration_metrics['country_detection'] = {
                        'total_datasets': country_stats[0],
                        'datasets_with_geometry': country_stats[1],
                        'datasets_with_countries': country_stats[2],
                        'avg_countries_per_dataset': float(country_stats[3]) if country_stats[3] else 0.0,
                        'coverage_distribution': country_stats[4]
                    }
            except Exception as e:
                migration_metrics['country_detection'] = {'error': str(e)}
            
            # Classification statistics
            try:
                cursor.execute("SELECT * FROM get_classification_statistics()")
                classification_stats = cursor.fetchall()
                
                migration_metrics['classification_statistics'] = [
                    {
                        'type': row[0],
                        'unique_classifications': row[1],
                        'total_relationships': row[2],
                        'avg_per_dataset': float(row[3]) if row[3] else 0.0,
                        'most_common': row[4]
                    }
                    for row in classification_stats
                ]
            except Exception as e:
                migration_metrics['classification_statistics'] = {'error': str(e)}
        
        return migration_metrics

    def collect_system_metrics(self):
        """Collect system-level performance metrics"""
        
        system_metrics = {}
        
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            system_metrics['cpu'] = {
                'usage_percent': cpu_percent,
                'core_count': psutil.cpu_count()
            }
            
            # Memory usage
            memory = psutil.virtual_memory()
            system_metrics['memory'] = {
                'total_gb': round(memory.total / (1024**3), 2),
                'available_gb': round(memory.available / (1024**3), 2),
                'used_percent': memory.percent,
                'used_gb': round(memory.used / (1024**3), 2)
            }
            
            # Disk usage (for database directory if possible)
            disk = psutil.disk_usage('/')
            system_metrics['disk'] = {
                'total_gb': round(disk.total / (1024**3), 2),
                'free_gb': round(disk.free / (1024**3), 2),
                'used_percent': round((disk.used / disk.total) * 100, 1)
            }
            
            # Load average (Unix-like systems)
            if hasattr(psutil, 'getloadavg'):
                load_avg = psutil.getloadavg()
                system_metrics['load_average'] = {
                    '1_min': load_avg[0],
                    '5_min': load_avg[1],
                    '15_min': load_avg[2]
                }
        
        except Exception as e:
            system_metrics['error'] = str(e)
        
        return system_metrics

    def collect_materialized_view_metrics(self):
        """Collect materialized view performance metrics"""
        
        mv_metrics = {}
        
        with connection.cursor() as cursor:
            try:
                # Get materialized view statistics
                cursor.execute("SELECT * FROM get_materialized_view_stats()")
                stats = cursor.fetchall()
                
                mv_metrics['statistics'] = [
                    {
                        'view_name': row[0],
                        'row_count': row[1],
                        'size_bytes': row[2],
                        'size_pretty': row[3],
                        'refresh_info': row[4]
                    }
                    for row in stats
                ]
                
                # Check materialized view staleness
                cursor.execute("SELECT * FROM materialized_view_status")
                status_info = cursor.fetchall()
                
                mv_metrics['status'] = [
                    {
                        'schema': row[0],
                        'view_name': row[1],
                        'has_indexes': row[2],
                        'is_populated': row[3],
                        'estimated_staleness_hours': float(row[4]) if row[4] else None,
                        'size': row[5]
                    }
                    for row in status_info
                ]
                
            except Exception as e:
                mv_metrics['error'] = str(e)
        
        return mv_metrics

    def collect_spatial_performance_metrics(self):
        """Collect spatial query performance metrics"""
        
        spatial_metrics = {}
        
        with connection.cursor() as cursor:
            try:
                # Spatial index effectiveness
                cursor.execute("""
                    SELECT 
                        tablename,
                        indexname,
                        idx_scan,
                        idx_tup_read,
                        idx_tup_fetch
                    FROM pg_stat_user_indexes 
                    WHERE indexname LIKE '%_gist' OR indexname LIKE '%geometry%'
                    ORDER BY idx_scan DESC
                """)
                
                spatial_indexes = cursor.fetchall()
                spatial_metrics['index_usage'] = [
                    {
                        'table': row[0],
                        'index': row[1],
                        'scans': row[2],
                        'tuples_read': row[3],
                        'tuples_fetched': row[4]
                    }
                    for row in spatial_indexes
                ]
                
                # Geometry complexity statistics
                cursor.execute("""
                    SELECT 
                        COUNT(*) as total_geometries,
                        AVG(ST_NPoints(geometry)) as avg_points,
                        MAX(ST_NPoints(geometry)) as max_points,
                        COUNT(*) FILTER (WHERE ST_NPoints(geometry) > 1000) as complex_geometries,
                        COUNT(*) FILTER (WHERE NOT ST_IsValid(geometry)) as invalid_geometries
                    FROM dataset_coverage 
                    WHERE geometry IS NOT NULL
                """)
                
                geom_stats = cursor.fetchone()
                if geom_stats:
                    spatial_metrics['geometry_complexity'] = {
                        'total_geometries': geom_stats[0],
                        'avg_points': float(geom_stats[1]) if geom_stats[1] else 0.0,
                        'max_points': geom_stats[2],
                        'complex_geometries': geom_stats[3],
                        'invalid_geometries': geom_stats[4]
                    }
                
            except Exception as e:
                spatial_metrics['error'] = str(e)
        
        return spatial_metrics

    def analyze_metrics_for_alerts(self, metrics):
        """Analyze metrics and generate alerts for issues"""
        
        alerts = []
        
        # Database connection alerts
        if 'database' in metrics and 'connections' in metrics['database']:
            conn = metrics['database']['connections']
            if conn['waiting'] > 5:
                alerts.append({
                    'severity': 'WARNING',
                    'category': 'DATABASE',
                    'message': f"{conn['waiting']} connections waiting (possible deadlock)"
                })
            
            if conn['active'] > 50:
                alerts.append({
                    'severity': 'WARNING',
                    'category': 'DATABASE',
                    'message': f"{conn['active']} active connections (high load)"
                })
        
        # Migration completeness alerts
        if 'migration' in metrics and 'completeness' in metrics['migration']:
            for comp in metrics['migration']['completeness']:
                if comp.get('validation_status') == 'FAIL':
                    alerts.append({
                        'severity': 'CRITICAL',
                        'category': 'MIGRATION',
                        'message': f"Migration incomplete: {comp['validation_type']} - {comp['missing_count']} missing records"
                    })
        
        # System resource alerts
        if 'system' in metrics:
            sys_metrics = metrics['system']
            
            if 'memory' in sys_metrics and sys_metrics['memory']['used_percent'] > 90:
                alerts.append({
                    'severity': 'CRITICAL',
                    'category': 'SYSTEM',
                    'message': f"High memory usage: {sys_metrics['memory']['used_percent']}%"
                })
            
            if 'disk' in sys_metrics and sys_metrics['disk']['used_percent'] > 90:
                alerts.append({
                    'severity': 'CRITICAL',
                    'category': 'SYSTEM',
                    'message': f"Low disk space: {sys_metrics['disk']['used_percent']}% used"
                })
            
            if 'cpu' in sys_metrics and sys_metrics['cpu']['usage_percent'] > 90:
                alerts.append({
                    'severity': 'WARNING',
                    'category': 'SYSTEM',
                    'message': f"High CPU usage: {sys_metrics['cpu']['usage_percent']}%"
                })
        
        # Materialized view staleness alerts
        if 'materialized_views' in metrics and 'status' in metrics['materialized_views']:
            for mv in metrics['materialized_views']['status']:
                if mv.get('estimated_staleness_hours') and mv['estimated_staleness_hours'] > 24:
                    alerts.append({
                        'severity': 'WARNING',
                        'category': 'MATERIALIZED_VIEWS',
                        'message': f"Stale materialized view: {mv['view_name']} ({mv['estimated_staleness_hours']:.1f} hours)"
                    })
        
        # Spatial data quality alerts
        if 'spatial' in metrics and 'geometry_complexity' in metrics['spatial']:
            spatial = metrics['spatial']['geometry_complexity']
            
            if spatial.get('invalid_geometries', 0) > 0:
                alerts.append({
                    'severity': 'WARNING',
                    'category': 'SPATIAL',
                    'message': f"{spatial['invalid_geometries']} invalid geometries found"
                })
        
        return alerts

    def display_monitoring_summary(self, metrics):
        """Display a concise monitoring summary"""
        
        # Database status
        if 'database' in metrics and 'connections' in metrics['database']:
            conn = metrics['database']['connections']
            self.stdout.write(f"DB Connections: {conn['active']} active, {conn['waiting']} waiting")
        
        # System resources
        if 'system' in metrics:
            sys_m = metrics['system']
            if 'cpu' in sys_m and 'memory' in sys_m:
                self.stdout.write(f"System: CPU {sys_m['cpu']['usage_percent']}%, "
                                f"Memory {sys_m['memory']['used_percent']}%")
        
        # Migration status
        if 'migration' in metrics and 'table_statistics' in metrics['migration']:
            total_rows = sum(t['row_count'] for t in metrics['migration']['table_statistics'] 
                           if 'row_count' in t)
            self.stdout.write(f"Migration Data: {total_rows:,} total rows across tables")

    def display_detailed_metrics(self, metrics):
        """Display detailed metrics information"""
        
        # Database metrics
        if 'database' in metrics:
            self.stdout.write(self.style.SUCCESS('\n📊 DATABASE METRICS:'))
            db = metrics['database']
            
            if 'database_size' in db:
                self.stdout.write(f"  Database Size: {db['database_size']['pretty']}")
            
            if 'connections' in db:
                conn = db['connections']
                self.stdout.write(f"  Connections: {conn['total']} total "
                                f"({conn['active']} active, {conn['idle']} idle, {conn['waiting']} waiting)")
            
            if 'query_performance' in db and db['query_performance'].get('available', True):
                qp = db['query_performance']
                self.stdout.write(f"  Query Performance: {qp['avg_exec_time_ms']:.2f}ms avg, "
                                f"{qp['total_calls']:,} total calls")
        
        # System metrics
        if 'system' in metrics and 'error' not in metrics['system']:
            self.stdout.write(self.style.SUCCESS('\n💻 SYSTEM METRICS:'))
            sys_m = metrics['system']
            
            if 'cpu' in sys_m:
                self.stdout.write(f"  CPU: {sys_m['cpu']['usage_percent']}% "
                                f"({sys_m['cpu']['core_count']} cores)")
            
            if 'memory' in sys_m:
                mem = sys_m['memory']
                self.stdout.write(f"  Memory: {mem['used_gb']:.1f}/{mem['total_gb']:.1f} GB "
                                f"({mem['used_percent']}% used)")
            
            if 'disk' in sys_m:
                disk = sys_m['disk']
                self.stdout.write(f"  Disk: {disk['free_gb']:.1f}/{disk['total_gb']:.1f} GB free "
                                f"({disk['used_percent']}% used)")
        
        # Migration metrics
        if 'migration' in metrics:
            self.stdout.write(self.style.SUCCESS('\n🔄 MIGRATION METRICS:'))
            mig = metrics['migration']
            
            if 'table_statistics' in mig:
                self.stdout.write('  Table Statistics:')
                for table in mig['table_statistics']:
                    if 'row_count' in table:
                        self.stdout.write(f"    {table['table_name']}: {table['row_count']:,} rows, "
                                        f"{table['size_pretty']}")
            
            if 'completeness' in mig and isinstance(mig['completeness'], list):
                self.stdout.write('  Migration Completeness:')
                for comp in mig['completeness']:
                    status_style = self.style.SUCCESS if comp['validation_status'] == 'PASS' else \
                                  self.style.WARNING
                    self.stdout.write(f"    {comp['validation_type']}: "
                                    f"{status_style(comp['validation_status'])} "
                                    f"({comp['migration_percent']:.1f}%)")
        
        # Materialized views
        if 'materialized_views' in metrics and 'statistics' in metrics['materialized_views']:
            self.stdout.write(self.style.SUCCESS('\n📈 MATERIALIZED VIEWS:'))
            for mv in metrics['materialized_views']['statistics']:
                self.stdout.write(f"  {mv['view_name']}: {mv['row_count']:,} rows, {mv['size_pretty']}")

    def handle_alerts(self, alerts, alert_history):
        """Handle alerts including email notifications"""
        
        critical_alerts = [a for a in alerts if a['severity'] == 'CRITICAL']
        
        if critical_alerts:
            self.stdout.write(self.style.ERROR('🚨 CRITICAL ALERTS:'))
            for alert in critical_alerts:
                self.stdout.write(f"  • {alert['category']}: {alert['message']}")
            
            # Send email if configured
            if self.options.get('alert_email'):
                self.send_alert_email(critical_alerts)
        
        warning_alerts = [a for a in alerts if a['severity'] == 'WARNING']
        if warning_alerts:
            self.stdout.write(self.style.WARNING('⚠️  WARNINGS:'))
            for alert in warning_alerts:
                self.stdout.write(f"  • {alert['category']}: {alert['message']}")
        
        # Track alert history to avoid spam
        alert_history.extend(alerts)
        if len(alert_history) > 100:
            alert_history[:] = alert_history[-50:]  # Keep last 50 alerts

    def send_alert_email(self, alerts):
        """Send email notification for critical alerts"""
        
        try:
            subject = f"[GIS Platform] Critical Migration Alerts - {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            
            message_lines = [
                "Critical alerts detected during migration monitoring:",
                "",
            ]
            
            for alert in alerts:
                message_lines.append(f"• {alert['category']}: {alert['message']}")
            
            message_lines.extend([
                "",
                f"Server: {settings.ALLOWED_HOSTS[0] if settings.ALLOWED_HOSTS else 'localhost'}",
                f"Time: {datetime.now().isoformat()}",
                "",
                "Please investigate immediately."
            ])
            
            message = "\n".join(message_lines)
            
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[self.options['alert_email']],
                fail_silently=False
            )
            
            logger.info(f"Alert email sent to {self.options['alert_email']}")
            
        except Exception as e:
            logger.error(f"Failed to send alert email: {str(e)}")

    def export_metrics_to_file(self, metrics, timestamp):
        """Export metrics to JSON file"""
        
        export_path = Path(self.options['export_metrics'])
        
        # If file exists, load and append, otherwise create new
        if export_path.exists():
            with open(export_path, 'r') as f:
                existing_data = json.load(f)
            
            if not isinstance(existing_data, list):
                existing_data = [existing_data]
        else:
            existing_data = []
        
        existing_data.append(metrics)
        
        # Keep only last 100 entries to prevent file from growing too large
        if len(existing_data) > 100:
            existing_data = existing_data[-100:]
        
        with open(export_path, 'w') as f:
            json.dump(existing_data, f, indent=2, default=str)
        
        logger.info(f"Metrics exported to {export_path}")

    def generate_performance_report(self):
        """Generate a comprehensive performance report"""
        
        self.stdout.write(self.style.SUCCESS('📋 GENERATING PERFORMANCE REPORT'))
        self.stdout.write('=' * 80)
        
        metrics = self.collect_performance_metrics()
        
        # Display all metrics in detail
        self.display_detailed_metrics(metrics)
        
        # Generate recommendations
        recommendations = self.generate_recommendations(metrics)
        
        if recommendations:
            self.stdout.write(self.style.SUCCESS('\n💡 RECOMMENDATIONS:'))
            for i, rec in enumerate(recommendations, 1):
                self.stdout.write(f"  {i}. {rec}")
        
        # Save report to file
        report_path = Path(f"migration_performance_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        
        with open(report_path, 'w') as f:
            json.dump({
                'timestamp': datetime.now().isoformat(),
                'metrics': metrics,
                'recommendations': recommendations
            }, f, indent=2, default=str)
        
        self.stdout.write(f'\n📄 Full report saved to: {report_path.absolute()}')

    def generate_recommendations(self, metrics):
        """Generate performance recommendations based on metrics"""
        
        recommendations = []
        
        # Database recommendations
        if 'database' in metrics:
            db = metrics['database']
            
            if 'connections' in db and db['connections']['waiting'] > 2:
                recommendations.append(
                    "Consider optimising slow queries causing connection waits"
                )
            
            if 'query_performance' in db and db['query_performance'].get('avg_exec_time_ms', 0) > 100:
                recommendations.append(
                    f"Average query time is {db['query_performance']['avg_exec_time_ms']:.1f}ms - "
                    "consider adding indexes or optimising queries"
                )
        
        # System recommendations
        if 'system' in metrics and 'error' not in metrics['system']:
            sys_m = metrics['system']
            
            if 'memory' in sys_m and sys_m['memory']['used_percent'] > 80:
                recommendations.append(
                    f"High memory usage ({sys_m['memory']['used_percent']}%) - "
                    "consider increasing available memory"
                )
            
            if 'disk' in sys_m and sys_m['disk']['used_percent'] > 80:
                recommendations.append(
                    f"High disk usage ({sys_m['disk']['used_percent']}%) - "
                    "consider cleaning up old data or adding storage"
                )
        
        # Migration-specific recommendations
        if 'migration' in metrics:
            mig = metrics['migration']
            
            if 'completeness' in mig and isinstance(mig['completeness'], list):
                for comp in mig['completeness']:
                    if comp['validation_status'] != 'PASS':
                        recommendations.append(
                            f"Complete migration for {comp['validation_type']} - "
                            f"{comp['missing_count']} records missing"
                        )
        
        # Spatial recommendations
        if 'spatial' in metrics and 'geometry_complexity' in metrics['spatial']:
            spatial = metrics['spatial']['geometry_complexity']
            
            if spatial.get('invalid_geometries', 0) > 0:
                recommendations.append(
                    f"Fix {spatial['invalid_geometries']} invalid geometries using ST_MakeValid()"
                )
            
            if spatial.get('complex_geometries', 0) > 10:
                recommendations.append(
                    f"Consider simplifying {spatial['complex_geometries']} complex geometries "
                    "for better performance"
                )
        
        return recommendations

    def check_database_locks(self):
        """Check for database locks and blocking queries"""
        
        self.stdout.write(self.style.SUCCESS('🔒 DATABASE LOCK ANALYSIS'))
        self.stdout.write('=' * 50)
        
        with connection.cursor() as cursor:
            # Check for blocking queries
            cursor.execute("""
                SELECT 
                    blocked.pid AS blocked_pid,
                    blocked.usename AS blocked_user,
                    blocked.query AS blocked_query,
                    blocking.pid AS blocking_pid,
                    blocking.usename AS blocking_user,
                    blocking.query AS blocking_query,
                    blocked.wait_event,
                    EXTRACT(EPOCH FROM (now() - blocked.query_start)) AS blocked_duration_seconds
                FROM pg_stat_activity blocked
                LEFT JOIN pg_locks bl ON blocked.pid = bl.pid
                LEFT JOIN pg_locks bgl ON bl.transactionid = bgl.transactionid AND bl.pid != bgl.pid
                LEFT JOIN pg_stat_activity blocking ON bgl.pid = blocking.pid
                WHERE NOT blocked.granted
                AND blocked.datname = current_database()
                ORDER BY blocked_duration_seconds DESC
            """)
            
            blocked_queries = cursor.fetchall()
            
            if blocked_queries:
                self.stdout.write(self.style.ERROR('🚫 BLOCKED QUERIES DETECTED:'))
                for query in blocked_queries:
                    self.stdout.write(f"  Blocked PID {query[0]} by PID {query[4]} "
                                    f"for {query[7]:.1f} seconds")
                    self.stdout.write(f"    Wait Event: {query[6]}")
                    self.stdout.write(f"    Blocked Query: {query[2][:100]}...")
                    self.stdout.write('')
            else:
                self.stdout.write(self.style.SUCCESS('✅ No blocked queries detected'))
            
            # Check lock counts by type
            cursor.execute("""
                SELECT mode, COUNT(*) as count
                FROM pg_locks
                WHERE database = (SELECT oid FROM pg_database WHERE datname = current_database())
                GROUP BY mode
                ORDER BY count DESC
            """)
            
            lock_counts = cursor.fetchall()
            
            if lock_counts:
                self.stdout.write('\n🔐 LOCK DISTRIBUTION:')
                for lock in lock_counts:
                    self.stdout.write(f"  {lock[0]}: {lock[1]} locks")

    def run_vacuum_analyze(self):
        """Run VACUUM ANALYZE on migration tables"""
        
        self.stdout.write(self.style.SUCCESS('🧹 RUNNING VACUUM ANALYZE'))
        self.stdout.write('=' * 50)
        
        migration_tables = [
            'dataset', 'dataset_coverage', 'dataset_country',
            'dataset_classification', 'dataset_endpoint',
            'country', 'classification'
        ]
        
        with connection.cursor() as cursor:
            for table in migration_tables:
                try:
                    start_time = time.time()
                    cursor.execute(f'VACUUM ANALYZE {table}')
                    duration = time.time() - start_time
                    
                    self.stdout.write(f'  ✅ {table}: completed in {duration:.1f}s')
                    
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f'  ❌ {table}: {str(e)}'))
        
        self.stdout.write(self.style.SUCCESS('\n✅ VACUUM ANALYZE completed'))

    def refresh_materialized_view_stats(self):
        """Refresh materialized view statistics"""
        
        self.stdout.write(self.style.SUCCESS('📊 REFRESHING MATERIALIZED VIEW STATS'))
        self.stdout.write('=' * 60)
        
        with connection.cursor() as cursor:
            try:
                cursor.execute("SELECT * FROM refresh_all_materialized_views(false)")
                results = cursor.fetchall()
                
                for result in results:
                    view_name, start_time, duration, status = result
                    
                    if status == 'SUCCESS':
                        self.stdout.write(f'  ✅ {view_name}: refreshed in {duration}')
                    else:
                        self.stdout.write(self.style.ERROR(f'  ❌ {view_name}: {status}'))
                
                self.stdout.write(self.style.SUCCESS('\n✅ All materialized views refreshed'))
                
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'❌ Refresh failed: {str(e)}'))