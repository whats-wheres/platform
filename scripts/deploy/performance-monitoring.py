#!/usr/bin/env python3
"""
Performance Monitoring Script for Database Normalisation Deployment
References: docs/database-normalization/performance-analysis.md
Purpose: Monitor performance during and after deployment
"""

import os
import sys
import time
import json
import logging
import statistics
import psutil
import psycopg2
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Any, Tuple, Optional
from dataclasses import dataclass, asdict
from psycopg2.extras import RealDictCursor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.environ.get('DEPLOY_LOG_DIR', '/var/log/deployment') + '/performance-monitoring.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

@dataclass
class PerformanceMetric:
    """Performance metric data structure"""
    name: str
    value: float
    unit: str
    timestamp: str
    category: str
    baseline_value: Optional[float] = None
    threshold_value: Optional[float] = None
    status: str = "OK"  # OK, WARNING, CRITICAL
    
    def __post_init__(self):
        if self.baseline_value and self.threshold_value:
            # Calculate performance change
            change = ((self.value - self.baseline_value) / self.baseline_value) * 100
            if abs(change) > self.threshold_value:
                self.status = "CRITICAL" if abs(change) > self.threshold_value * 2 else "WARNING"

@dataclass
class PerformanceReport:
    """Performance monitoring report"""
    timestamp: str
    duration_minutes: int
    metrics: List[PerformanceMetric]
    summary: Dict[str, Any]
    alerts: List[str]
    recommendations: List[str]

class PerformanceMonitor:
    """Comprehensive performance monitoring for deployment"""
    
    def __init__(self):
        self.db_connection = None
        self.api_base_url = os.getenv('API_BASE_URL', 'http://localhost:8000')
        self.baseline_file = '/tmp/performance_baseline.json'
        self.alert_thresholds = self._load_alert_thresholds()
        self.metrics_history = []
        
    def _load_alert_thresholds(self) -> Dict[str, float]:
        """Load performance alert thresholds"""
        return {
            'query_response_time_ms': 1000,  # Max 1 second
            'api_response_time_ms': 2000,    # Max 2 seconds
            'cpu_usage_percent': 80,         # Max 80% CPU
            'memory_usage_percent': 85,      # Max 85% memory
            'disk_usage_percent': 90,        # Max 90% disk
            'database_connections': 150,     # Max 150 connections
            'error_rate_percent': 5,         # Max 5% error rate
        }
    
    def setup_database_connection(self):
        """Setup database connection for monitoring"""
        try:
            db_url = os.getenv('DATABASE_URL')
            if not db_url:
                raise ValueError("DATABASE_URL environment variable not set")
                
            self.db_connection = psycopg2.connect(
                db_url,
                cursor_factory=RealDictCursor
            )
            logger.info("Database connection established for monitoring")
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            raise
    
    def teardown_database_connection(self):
        """Close database connection"""
        if self.db_connection:
            self.db_connection.close()
            logger.info("Database connection closed")
    
    def load_baseline_metrics(self) -> Dict[str, float]:
        """Load baseline performance metrics"""
        if os.path.exists(self.baseline_file):
            try:
                with open(self.baseline_file, 'r') as f:
                    baseline = json.load(f)
                logger.info("Baseline metrics loaded from file")
                return baseline
            except Exception as e:
                logger.warning(f"Failed to load baseline metrics: {e}")
        
        # Default baseline values if no file exists
        return {
            'query_response_time_ms': 250,
            'api_response_time_ms': 500,
            'database_connections': 20,
            'cpu_usage_percent': 40,
            'memory_usage_percent': 60,
        }
    
    def save_baseline_metrics(self, metrics: Dict[str, float]):
        """Save current metrics as baseline"""
        try:
            os.makedirs(os.path.dirname(self.baseline_file), exist_ok=True)
            with open(self.baseline_file, 'w') as f:
                json.dump(metrics, f, indent=2)
            logger.info(f"Baseline metrics saved to {self.baseline_file}")
        except Exception as e:
            logger.error(f"Failed to save baseline metrics: {e}")
    
    def monitor_database_performance(self) -> List[PerformanceMetric]:
        """Monitor database query performance"""
        metrics = []
        cursor = self.db_connection.cursor()
        
        try:
            # Test normalised schema query performance
            start_time = time.time()
            cursor.execute("""
                SELECT COUNT(*) as count
                FROM datasets_dataset nd
                JOIN datasets_geographiccoverage gc ON nd.geographic_coverage_id = gc.id
                JOIN datasets_temporalcoverage tc ON nd.temporal_coverage_id = tc.id
                LIMIT 1000
            """)
            result = cursor.fetchone()
            join_query_time = (time.time() - start_time) * 1000  # Convert to ms
            
            metrics.append(PerformanceMetric(
                name="normalised_join_query_time",
                value=join_query_time,
                unit="ms",
                timestamp=datetime.now().isoformat(),
                category="database",
                threshold_value=self.alert_thresholds.get('query_response_time_ms', 1000)
            ))
            
            # Test search query performance
            start_time = time.time()
            cursor.execute("""
                SELECT COUNT(*)
                FROM datasets_dataset
                WHERE title ILIKE '%geospatial%'
                OR description ILIKE '%geospatial%'
            """)
            search_query_time = (time.time() - start_time) * 1000
            
            metrics.append(PerformanceMetric(
                name="text_search_query_time",
                value=search_query_time,
                unit="ms",
                timestamp=datetime.now().isoformat(),
                category="database",
                threshold_value=self.alert_thresholds.get('query_response_time_ms', 1000)
            ))
            
            # Test spatial query performance
            start_time = time.time()
            cursor.execute("""
                SELECT COUNT(*)
                FROM datasets_geographiccoverage
                WHERE bounding_box IS NOT NULL
                AND ST_Area(bounding_box) > 1000
            """)
            spatial_query_time = (time.time() - start_time) * 1000
            
            metrics.append(PerformanceMetric(
                name="spatial_query_time",
                value=spatial_query_time,
                unit="ms",
                timestamp=datetime.now().isoformat(),
                category="database",
                threshold_value=self.alert_thresholds.get('query_response_time_ms', 1000)
            ))
            
            # Monitor database connections
            cursor.execute("""
                SELECT COUNT(*) as active_connections
                FROM pg_stat_activity
                WHERE state = 'active'
            """)
            active_connections = cursor.fetchone()['active_connections']
            
            metrics.append(PerformanceMetric(
                name="active_database_connections",
                value=active_connections,
                unit="count",
                timestamp=datetime.now().isoformat(),
                category="database",
                threshold_value=self.alert_thresholds.get('database_connections', 150)
            ))
            
            # Monitor database size and growth
            cursor.execute("""
                SELECT 
                    pg_size_pretty(pg_database_size(current_database())) as size,
                    pg_database_size(current_database()) as size_bytes
            """)
            db_size = cursor.fetchone()
            
            metrics.append(PerformanceMetric(
                name="database_size",
                value=db_size['size_bytes'] / 1024 / 1024,  # MB
                unit="MB",
                timestamp=datetime.now().isoformat(),
                category="database"
            ))
            
            # Monitor slow queries
            cursor.execute("""
                SELECT COUNT(*) as slow_queries
                FROM pg_stat_statements
                WHERE mean_exec_time > 1000  -- Queries slower than 1 second
            """)
            try:
                slow_queries = cursor.fetchone()['slow_queries']
                metrics.append(PerformanceMetric(
                    name="slow_queries_count",
                    value=slow_queries,
                    unit="count",
                    timestamp=datetime.now().isoformat(),
                    category="database"
                ))
            except:
                # pg_stat_statements might not be available
                pass
                
        finally:
            cursor.close()
        
        return metrics
    
    def monitor_api_performance(self) -> List[PerformanceMetric]:
        """Monitor API endpoint performance"""
        metrics = []
        
        endpoints_to_test = [
            ('/health/', 'health_check'),
            ('/api/datasets/datasets/', 'datasets_list'),
            ('/api/datasets/datasets/statistics/', 'dataset_statistics'),
            ('/api/search/?q=geospatial', 'search_endpoint'),
        ]
        
        for endpoint, metric_name in endpoints_to_test:
            try:
                start_time = time.time()
                url = f"{self.api_base_url}{endpoint}"
                response = requests.get(url, timeout=10)
                response_time = (time.time() - start_time) * 1000  # Convert to ms
                
                # Record response time
                metrics.append(PerformanceMetric(
                    name=f"{metric_name}_response_time",
                    value=response_time,
                    unit="ms",
                    timestamp=datetime.now().isoformat(),
                    category="api",
                    threshold_value=self.alert_thresholds.get('api_response_time_ms', 2000)
                ))
                
                # Record status code
                status_ok = 1 if response.status_code == 200 else 0
                metrics.append(PerformanceMetric(
                    name=f"{metric_name}_status_ok",
                    value=status_ok,
                    unit="boolean",
                    timestamp=datetime.now().isoformat(),
                    category="api"
                ))
                
                # For endpoints that return JSON, check response size
                if response.status_code == 200 and 'application/json' in response.headers.get('content-type', ''):
                    try:
                        data = response.json()
                        if 'results' in data:
                            metrics.append(PerformanceMetric(
                                name=f"{metric_name}_results_count",
                                value=len(data['results']),
                                unit="count",
                                timestamp=datetime.now().isoformat(),
                                category="api"
                            ))
                    except:
                        pass
                
            except Exception as e:
                logger.error(f"Failed to test endpoint {endpoint}: {e}")
                metrics.append(PerformanceMetric(
                    name=f"{metric_name}_error",
                    value=1,
                    unit="boolean",
                    timestamp=datetime.now().isoformat(),
                    category="api"
                ))
        
        return metrics
    
    def monitor_system_resources(self) -> List[PerformanceMetric]:
        """Monitor system resource utilisation"""
        metrics = []
        
        # CPU usage
        cpu_percent = psutil.cpu_percent(interval=1)
        metrics.append(PerformanceMetric(
            name="cpu_usage",
            value=cpu_percent,
            unit="percent",
            timestamp=datetime.now().isoformat(),
            category="system",
            threshold_value=self.alert_thresholds.get('cpu_usage_percent', 80)
        ))
        
        # Memory usage
        memory = psutil.virtual_memory()
        metrics.append(PerformanceMetric(
            name="memory_usage",
            value=memory.percent,
            unit="percent",
            timestamp=datetime.now().isoformat(),
            category="system",
            threshold_value=self.alert_thresholds.get('memory_usage_percent', 85)
        ))
        
        metrics.append(PerformanceMetric(
            name="memory_available",
            value=memory.available / 1024 / 1024,  # MB
            unit="MB",
            timestamp=datetime.now().isoformat(),
            category="system"
        ))
        
        # Disk usage
        disk = psutil.disk_usage('/')
        metrics.append(PerformanceMetric(
            name="disk_usage",
            value=(disk.used / disk.total) * 100,
            unit="percent",
            timestamp=datetime.now().isoformat(),
            category="system",
            threshold_value=self.alert_thresholds.get('disk_usage_percent', 90)
        ))
        
        metrics.append(PerformanceMetric(
            name="disk_free",
            value=disk.free / 1024 / 1024 / 1024,  # GB
            unit="GB",
            timestamp=datetime.now().isoformat(),
            category="system"
        ))
        
        # Network I/O
        network = psutil.net_io_counters()
        metrics.append(PerformanceMetric(
            name="network_bytes_sent",
            value=network.bytes_sent / 1024 / 1024,  # MB
            unit="MB",
            timestamp=datetime.now().isoformat(),
            category="system"
        ))
        
        metrics.append(PerformanceMetric(
            name="network_bytes_received",
            value=network.bytes_recv / 1024 / 1024,  # MB
            unit="MB",
            timestamp=datetime.now().isoformat(),
            category="system"
        ))
        
        # Load average
        load_avg = os.getloadavg()
        metrics.append(PerformanceMetric(
            name="load_average_1min",
            value=load_avg[0],
            unit="count",
            timestamp=datetime.now().isoformat(),
            category="system"
        ))
        
        return metrics
    
    def monitor_search_performance(self) -> List[PerformanceMetric]:
        """Monitor search functionality performance"""
        metrics = []
        
        search_queries = [
            'geospatial',
            'environment',
            'climate',
            'satellite',
            'mapping'
        ]
        
        response_times = []
        error_count = 0
        
        for query in search_queries:
            try:
                start_time = time.time()
                response = requests.get(
                    f"{self.api_base_url}/api/search/",
                    params={'q': query},
                    timeout=10
                )
                response_time = (time.time() - start_time) * 1000
                response_times.append(response_time)
                
                if response.status_code != 200:
                    error_count += 1
                    
            except Exception as e:
                logger.error(f"Search query '{query}' failed: {e}")
                error_count += 1
        
        if response_times:
            metrics.append(PerformanceMetric(
                name="search_average_response_time",
                value=statistics.mean(response_times),
                unit="ms",
                timestamp=datetime.now().isoformat(),
                category="search",
                threshold_value=self.alert_thresholds.get('api_response_time_ms', 2000)
            ))
            
            metrics.append(PerformanceMetric(
                name="search_max_response_time",
                value=max(response_times),
                unit="ms",
                timestamp=datetime.now().isoformat(),
                category="search"
            ))
        
        error_rate = (error_count / len(search_queries)) * 100
        metrics.append(PerformanceMetric(
            name="search_error_rate",
            value=error_rate,
            unit="percent",
            timestamp=datetime.now().isoformat(),
            category="search",
            threshold_value=self.alert_thresholds.get('error_rate_percent', 5)
        ))
        
        return metrics
    
    def compare_with_baseline(self, current_metrics: List[PerformanceMetric]) -> List[str]:
        """Compare current metrics with baseline and generate alerts"""
        baseline = self.load_baseline_metrics()
        alerts = []
        
        for metric in current_metrics:
            baseline_value = baseline.get(metric.name)
            if baseline_value:
                change_percent = ((metric.value - baseline_value) / baseline_value) * 100
                
                # Check for significant performance degradation
                if change_percent > 50:  # 50% worse than baseline
                    alerts.append(
                        f"CRITICAL: {metric.name} degraded by {change_percent:.1f}% "
                        f"(baseline: {baseline_value}, current: {metric.value})"
                    )
                elif change_percent > 25:  # 25% worse than baseline
                    alerts.append(
                        f"WARNING: {metric.name} degraded by {change_percent:.1f}% "
                        f"(baseline: {baseline_value}, current: {metric.value})"
                    )
                elif change_percent < -25:  # 25% better than baseline
                    alerts.append(
                        f"INFO: {metric.name} improved by {abs(change_percent):.1f}% "
                        f"(baseline: {baseline_value}, current: {metric.value})"
                    )
        
        return alerts
    
    def generate_recommendations(self, metrics: List[PerformanceMetric], alerts: List[str]) -> List[str]:
        """Generate performance optimisation recommendations"""
        recommendations = []
        
        # Analyse metrics for recommendations
        high_cpu = any(m.name == 'cpu_usage' and m.value > 70 for m in metrics)
        high_memory = any(m.name == 'memory_usage' and m.value > 75 for m in metrics)
        slow_queries = any(m.name.endswith('_query_time') and m.value > 500 for m in metrics)
        slow_api = any(m.name.endswith('_response_time') and m.value > 1500 for m in metrics)
        
        if high_cpu:
            recommendations.append("Consider optimising CPU-intensive database queries or adding more CPU resources")
        
        if high_memory:
            recommendations.append("Monitor memory usage - consider increasing memory or optimising query caching")
        
        if slow_queries:
            recommendations.append("Database queries are slow - review indexes on normalised tables and query optimisation")
        
        if slow_api:
            recommendations.append("API responses are slow - consider implementing caching or optimising database queries")
        
        # Check for critical alerts
        critical_alerts = [alert for alert in alerts if 'CRITICAL' in alert]
        if critical_alerts:
            recommendations.append("URGENT: Critical performance issues detected - immediate investigation required")
        
        # Normalised schema specific recommendations
        join_queries_slow = any(
            m.name == 'normalised_join_query_time' and m.value > 800 
            for m in metrics
        )
        if join_queries_slow:
            recommendations.append("Normalised schema joins are slow - verify foreign key indexes are in place")
        
        return recommendations
    
    def collect_all_metrics(self) -> List[PerformanceMetric]:
        """Collect all performance metrics"""
        all_metrics = []
        
        logger.info("Collecting database performance metrics...")
        all_metrics.extend(self.monitor_database_performance())
        
        logger.info("Collecting API performance metrics...")
        all_metrics.extend(self.monitor_api_performance())
        
        logger.info("Collecting system resource metrics...")
        all_metrics.extend(self.monitor_system_resources())
        
        logger.info("Collecting search performance metrics...")
        all_metrics.extend(self.monitor_search_performance())
        
        return all_metrics
    
    def continuous_monitoring(self, duration_minutes: int = 60, interval_seconds: int = 60) -> PerformanceReport:
        """Run continuous performance monitoring"""
        logger.info(f"Starting continuous monitoring for {duration_minutes} minutes")
        
        start_time = datetime.now()
        all_metrics = []
        all_alerts = []
        
        # Setup database connection
        self.setup_database_connection()
        
        try:
            end_time = start_time + timedelta(minutes=duration_minutes)
            
            while datetime.now() < end_time:
                logger.info(f"Collecting metrics at {datetime.now().isoformat()}")
                
                # Collect current metrics
                current_metrics = self.collect_all_metrics()
                all_metrics.extend(current_metrics)
                
                # Compare with baseline and generate alerts
                alerts = self.compare_with_baseline(current_metrics)
                all_alerts.extend(alerts)
                
                # Log any critical alerts immediately
                for alert in alerts:
                    if 'CRITICAL' in alert:
                        logger.error(alert)
                    elif 'WARNING' in alert:
                        logger.warning(alert)
                    else:
                        logger.info(alert)
                
                # Wait for next interval
                if datetime.now() < end_time:
                    time.sleep(interval_seconds)
            
        finally:
            self.teardown_database_connection()
        
        # Generate summary statistics
        summary = self._generate_summary(all_metrics)
        
        # Generate recommendations
        recommendations = self.generate_recommendations(all_metrics, all_alerts)
        
        # Create final report
        report = PerformanceReport(
            timestamp=datetime.now().isoformat(),
            duration_minutes=duration_minutes,
            metrics=all_metrics,
            summary=summary,
            alerts=list(set(all_alerts)),  # Remove duplicates
            recommendations=recommendations
        )
        
        return report
    
    def _generate_summary(self, metrics: List[PerformanceMetric]) -> Dict[str, Any]:
        """Generate summary statistics from metrics"""
        summary = {
            'total_metrics': len(metrics),
            'categories': {},
            'alerts': {'critical': 0, 'warning': 0, 'ok': 0},
            'averages': {}
        }
        
        # Group metrics by category
        by_category = {}
        for metric in metrics:
            if metric.category not in by_category:
                by_category[metric.category] = []
            by_category[metric.category].append(metric)
        
        # Calculate category summaries
        for category, category_metrics in by_category.items():
            summary['categories'][category] = {
                'count': len(category_metrics),
                'avg_value': statistics.mean([m.value for m in category_metrics if isinstance(m.value, (int, float))]),
                'status_distribution': {
                    'ok': len([m for m in category_metrics if m.status == 'OK']),
                    'warning': len([m for m in category_metrics if m.status == 'WARNING']),
                    'critical': len([m for m in category_metrics if m.status == 'CRITICAL'])
                }
            }
        
        # Count alert statuses
        for metric in metrics:
            summary['alerts'][metric.status.lower()] += 1
        
        # Calculate key performance averages
        key_metrics = [
            'normalised_join_query_time',
            'api_response_time',
            'cpu_usage',
            'memory_usage'
        ]
        
        for key_metric in key_metrics:
            matching_metrics = [m.value for m in metrics if key_metric in m.name and isinstance(m.value, (int, float))]
            if matching_metrics:
                summary['averages'][key_metric] = {
                    'average': statistics.mean(matching_metrics),
                    'min': min(matching_metrics),
                    'max': max(matching_metrics),
                    'count': len(matching_metrics)
                }
        
        return summary
    
    def save_report(self, report: PerformanceReport, filename: str = None) -> str:
        """Save performance report to file"""
        if not filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"{os.environ.get('DEPLOY_LOG_DIR', '/var/log/deployment')}/performance_report_{timestamp}.json"
        
        # Create directory if it doesn't exist
        os.makedirs(os.path.dirname(filename), exist_ok=True)
        
        # Convert report to dictionary for JSON serialisation
        report_dict = asdict(report)
        
        with open(filename, 'w') as f:
            json.dump(report_dict, f, indent=2)
        
        logger.info(f"Performance report saved to {filename}")
        return filename
    
    def print_report_summary(self, report: PerformanceReport):
        """Print a summary of the performance report"""
        print("\n" + "="*80)
        print("PERFORMANCE MONITORING REPORT")
        print("="*80)
        print(f"Duration: {report.duration_minutes} minutes")
        print(f"Total Metrics: {report.summary['total_metrics']}")
        print(f"Timestamp: {report.timestamp}")
        print()
        
        # Print summary by category
        print("PERFORMANCE BY CATEGORY:")
        print("-" * 40)
        for category, data in report.summary['categories'].items():
            print(f"{category.upper():12}: {data['count']:3} metrics, "
                  f"OK: {data['status_distribution']['ok']:2}, "
                  f"WARN: {data['status_distribution']['warning']:2}, "
                  f"CRIT: {data['status_distribution']['critical']:2}")
        
        # Print key averages
        if report.summary['averages']:
            print("\nKEY PERFORMANCE AVERAGES:")
            print("-" * 40)
            for metric, data in report.summary['averages'].items():
                print(f"{metric:30}: {data['average']:8.2f} (min: {data['min']:6.2f}, max: {data['max']:8.2f})")
        
        # Print alerts
        if report.alerts:
            print("\nALERTS:")
            print("-" * 40)
            for alert in report.alerts[:10]:  # Show first 10 alerts
                print(f"  • {alert}")
            if len(report.alerts) > 10:
                print(f"  ... and {len(report.alerts) - 10} more alerts")
        
        # Print recommendations
        if report.recommendations:
            print("\nRECOMMENDATIONS:")
            print("-" * 40)
            for i, recommendation in enumerate(report.recommendations, 1):
                print(f"  {i}. {recommendation}")
        
        print("="*80)

def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Performance Monitoring for Database Normalisation Deployment')
    parser.add_argument('--duration', type=int, default=60, help='Monitoring duration in minutes')
    parser.add_argument('--interval', type=int, default=60, help='Collection interval in seconds')
    parser.add_argument('--baseline', action='store_true', help='Save current metrics as baseline')
    parser.add_argument('--api-url', default='http://localhost:8000', help='API base URL')
    parser.add_argument('--output', help='Output file for report')
    parser.add_argument('--quiet', action='store_true', help='Suppress console output')
    
    args = parser.parse_args()
    
    # Set API URL
    os.environ['API_BASE_URL'] = args.api_url
    
    # Configure logging
    if args.quiet:
        logging.getLogger().setLevel(logging.ERROR)
    
    monitor = PerformanceMonitor()
    
    try:
        if args.baseline:
            # Collect current metrics and save as baseline
            logger.info("Collecting baseline metrics...")
            monitor.setup_database_connection()
            metrics = monitor.collect_all_metrics()
            monitor.teardown_database_connection()
            
            baseline = {}
            for metric in metrics:
                baseline[metric.name] = metric.value
            
            monitor.save_baseline_metrics(baseline)
            print(f"Baseline metrics saved with {len(baseline)} metrics")
            
        else:
            # Run continuous monitoring
            report = monitor.continuous_monitoring(args.duration, args.interval)
            
            # Save report
            report_file = monitor.save_report(report, args.output)
            
            # Print summary unless quiet mode
            if not args.quiet:
                monitor.print_report_summary(report)
            
            # Check for critical issues
            critical_alerts = [alert for alert in report.alerts if 'CRITICAL' in alert]
            if critical_alerts:
                logger.error(f"Found {len(critical_alerts)} critical performance issues!")
                sys.exit(1)
            
            print(f"\nPerformance monitoring completed. Report saved to: {report_file}")
            
    except Exception as e:
        logger.error(f"Performance monitoring failed: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()