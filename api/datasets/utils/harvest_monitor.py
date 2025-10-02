"""
Lightweight performance monitoring for harvest operations
Provides timing, metrics collection, and reporting capabilities
"""

import time
import logging
import sys
import threading
from typing import Dict, Any, Optional, List, Callable, TextIO
from datetime import datetime, timedelta
from contextlib import contextmanager

logger = logging.getLogger(__name__)


class HarvestMonitor:
    """
    Lightweight monitoring class for harvest operations
    
    Tracks performance metrics, timing, and provides reporting capabilities
    Supports both programmatic access and human-readable output
    """
    
    def __init__(self, operation_name: str = "harvest", enhanced_monitoring: bool = False, processed_counter_name: str = 'datasets_processed'):
        """
        Initialize monitoring for a harvest operation
        
        Args:
            operation_name: Name of the operation being monitored
            enhanced_monitoring: Enable detailed performance tracking
            processed_counter_name: Name of the counter to use for processing rate calculations
        """
        self.operation_name = operation_name
        self.enhanced_monitoring = enhanced_monitoring
        self.processed_counter_name = processed_counter_name
        
        # Thread safety lock
        self._lock = threading.Lock()
        
        # Core timing
        self.start_time: Optional[float] = None
        self.end_time: Optional[float] = None
        
        # Metrics storage
        self.metrics: Dict[str, int] = {}
        self.timing_metrics: Dict[str, float] = {}
        self.custom_metrics: Dict[str, Any] = {}
        
        # Batch tracking
        self.current_batch: Optional[int] = None
        self.batch_start_time: Optional[float] = None
        self.batch_metrics: List[Dict[str, Any]] = []
        
        # Error tracking
        self.errors: List[Dict[str, Any]] = []
        
        # Enhanced monitoring data
        self.memory_samples: List[Dict[str, Any]] = []
        self.rate_samples: List[Dict[str, float]] = []
        
        logger.info(f"Initialized HarvestMonitor for '{operation_name}' (enhanced: {enhanced_monitoring})")
    
    def start(self):
        """Start monitoring the operation"""
        self.start_time = time.time()
        logger.info(f"Started monitoring operation: {self.operation_name}")
        
        if self.enhanced_monitoring:
            self._sample_system_metrics()
    
    def end(self):
        """End monitoring the operation"""
        self.end_time = time.time()
        
        if self.enhanced_monitoring:
            self._sample_system_metrics()
        
        duration = self.get_duration()
        logger.info(f"Completed monitoring operation: {self.operation_name} (duration: {duration:.2f}s)")
    
    def __enter__(self):
        """Context manager entry"""
        self.start()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        if exc_type is not None:
            self.increment('errors')
            self.add_error(f"{exc_type.__name__}: {exc_val}")
        
        self.end()
        return False
    
    def increment(self, metric_name: str, count: int = 1):
        """Increment a counter metric (thread-safe)"""
        with self._lock:
            self.metrics[metric_name] = self.metrics.get(metric_name, 0) + count
    
    def add_custom_metric(self, name: str, value: Any):
        """Add a custom metric value"""
        self.custom_metrics[name] = value
    
    def add_metric(self, name: str, value: Any):
        """Add a custom metric value (alias for add_custom_metric for backward compatibility)"""
        self.add_custom_metric(name, value)
    
    def add_timing(self, name: str, duration: float):
        """Add a timing measurement"""
        self.timing_metrics[name] = duration
    
    def add_error(self, error_message: str, error_type: str = "general"):
        """Add an error to the error log"""
        error_entry = {
            'timestamp': datetime.now().isoformat(),
            'type': error_type,
            'message': str(error_message)
        }
        self.errors.append(error_entry)
        logger.warning(f"Error logged: {error_message}")
    
    @contextmanager
    def timed_operation(self, operation_name: str):
        """Context manager for timing specific operations"""
        start = time.time()
        try:
            yield
        finally:
            duration = time.time() - start
            self.add_timing(operation_name, duration)
    
    def start_batch(self, batch_number: int, batch_size: int):
        """Start monitoring a batch operation (thread-safe)"""
        with self._lock:
            self.current_batch = batch_number
            self.batch_start_time = time.time()
        
        logger.debug(f"Started batch {batch_number} (size: {batch_size})")
        
        if self.enhanced_monitoring:
            self._sample_system_metrics()
    
    def end_batch(self, processed_count: int = 0, error_count: int = 0):
        """End monitoring a batch operation (thread-safe)"""
        with self._lock:
            if self.batch_start_time is None:
                logger.warning("end_batch() called without corresponding start_batch()")
                return
            
            batch_duration = time.time() - self.batch_start_time
            
            batch_info = {
                'batch_number': self.current_batch,
                'duration': batch_duration,
                'processed_count': processed_count,
                'error_count': error_count,
                'rate': processed_count / batch_duration if batch_duration > 0 else 0.0,
                'timestamp': datetime.now().isoformat()
            }
            
            self.batch_metrics.append(batch_info)
            
            logger.debug(f"Completed batch {self.current_batch}: {processed_count} processed, {error_count} errors, {batch_duration:.2f}s")
            
            # Reset batch state
            self.current_batch = None
            self.batch_start_time = None
        
        if self.enhanced_monitoring:
            self._sample_system_metrics()
            self._sample_processing_rate(batch_info['rate'])
    
    def get_duration(self) -> float:
        """Get total operation duration"""
        if self.start_time is None:
            return 0.0
        
        end_time = self.end_time or time.time()
        return end_time - self.start_time
    
    def get_processing_rate(self) -> float:
        """Calculate overall processing rate (items/second)"""
        duration = self.get_duration()
        if duration <= 0:
            return 0.0
        
        # Use the configured counter name first, then fallbacks
        with self._lock:
            processed = self.metrics.get(self.processed_counter_name, 0)
            if processed == 0:
                processed = self.metrics.get('processed', 0)
            if processed == 0:
                processed = sum(batch['processed_count'] for batch in self.batch_metrics)
        
        return processed / duration if duration > 0 else 0.0
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get complete metrics summary (thread-safe)"""
        with self._lock:
            summary = {
                'operation': self.operation_name,
                'duration': self.get_duration(),
                'processing_rate': self.get_processing_rate(),
                'counters': self.metrics.copy(),
                'custom_metrics': self.custom_metrics.copy(),
                'timing_metrics': self.timing_metrics.copy(),
                'batch_count': len(self.batch_metrics),
                'error_count': len(self.errors),
                'status': 'completed' if self.end_time else 'running'
            }
        
        if self.batch_metrics:
            summary['batch_stats'] = {
                'total_processed': sum(b['processed_count'] for b in self.batch_metrics),
                'total_errors': sum(b['error_count'] for b in self.batch_metrics),
                'avg_batch_duration': sum(b['duration'] for b in self.batch_metrics) / len(self.batch_metrics),
                'avg_batch_rate': sum(b['rate'] for b in self.batch_metrics) / len(self.batch_metrics)
            }
        
        if self.enhanced_monitoring:
            summary['enhanced_metrics'] = {
                'memory_samples': len(self.memory_samples),
                'rate_samples': len(self.rate_samples)
            }
        
        return summary
    
    def print_summary(self, out: TextIO = sys.stdout, show_errors: bool = True, show_batches: bool = False):
        """Print human-readable summary to specified output stream"""
        print(f"\n=== {self.operation_name.upper()} MONITORING SUMMARY ===", file=out)
        print(f"Duration: {self.get_duration():.2f} seconds", file=out)
        print(f"Status: {'Completed' if self.end_time else 'Running'}", file=out)
        
        if self.metrics:
            print(f"\nCounter Metrics:", file=out)
            for name, value in sorted(self.metrics.items()):
                print(f"  {name}: {value:,}", file=out)
        
        if self.custom_metrics:
            print(f"\nCustom Metrics:", file=out)
            for name, value in sorted(self.custom_metrics.items()):
                print(f"  {name}: {value}", file=out)
        
        if self.timing_metrics:
            print(f"\nTiming Metrics:", file=out)
            for name, duration in sorted(self.timing_metrics.items()):
                print(f"  {name}: {duration:.3f}s", file=out)
        
        processing_rate = self.get_processing_rate()
        if processing_rate > 0:
            print(f"\nProcessing Rate: {processing_rate:.2f} items/second", file=out)
        
        if self.batch_metrics:
            print(f"\nBatch Summary:", file=out)
            print(f"  Total Batches: {len(self.batch_metrics)}", file=out)
            total_processed = sum(b['processed_count'] for b in self.batch_metrics)
            total_errors = sum(b['error_count'] for b in self.batch_metrics)
            print(f"  Total Processed: {total_processed:,}", file=out)
            print(f"  Total Errors: {total_errors:,}", file=out)
            
            if show_batches:
                print(f"\nBatch Details:", file=out)
                for batch in self.batch_metrics:
                    print(f"  Batch {batch['batch_number']}: {batch['processed_count']} processed, "
                          f"{batch['error_count']} errors, {batch['duration']:.2f}s, "
                          f"{batch['rate']:.1f} items/sec", file=out)
        
        if self.errors and show_errors:
            print(f"\nErrors ({len(self.errors)}):", file=out)
            for i, error in enumerate(self.errors[-10:], 1):  # Show last 10 errors
                print(f"  {i}. [{error['type']}] {error['message']}", file=out)
            
            if len(self.errors) > 10:
                print(f"  ... and {len(self.errors) - 10} more errors", file=out)
        
        print("=" * 50, file=out)
    
    def _sample_system_metrics(self):
        """Sample system metrics if enhanced monitoring is enabled"""
        if not self.enhanced_monitoring:
            return
        
        try:
            import psutil
            
            # Memory usage
            process = psutil.Process()
            memory_info = process.memory_info()
            
            sample = {
                'timestamp': datetime.now().isoformat(),
                'memory_rss_mb': memory_info.rss / 1024 / 1024,
                'memory_vms_mb': memory_info.vms / 1024 / 1024,
                'cpu_percent': process.cpu_percent()
            }
            
            self.memory_samples.append(sample)
            
            # Limit sample history to prevent memory growth
            if len(self.memory_samples) > 1000:
                self.memory_samples = self.memory_samples[-500:]
                
        except ImportError:
            # psutil not available, skip enhanced monitoring
            pass
        except Exception as e:
            logger.debug(f"Failed to sample system metrics: {e}")
    
    def _sample_processing_rate(self, rate: float):
        """Sample processing rate for trend analysis"""
        if not self.enhanced_monitoring:
            return
        
        sample = {
            'timestamp': time.time(),
            'rate': rate
        }
        
        self.rate_samples.append(sample)
        
        # Limit sample history
        if len(self.rate_samples) > 1000:
            self.rate_samples = self.rate_samples[-500:]
    
    def export_metrics(self, format_type: str = "json") -> str:
        """Export metrics in specified format"""
        import json
        
        summary = self.get_metrics_summary()
        
        if format_type.lower() == "json":
            return json.dumps(summary, indent=2, default=str)
        elif format_type.lower() == "csv":
            return self._export_as_csv(summary)
        else:
            raise ValueError(f"Unsupported export format: {format_type}")
    
    def _export_as_csv(self, summary: Dict[str, Any]) -> str:
        """Export summary as CSV format with proper escaping"""
        import csv
        import io
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(["metric_type", "metric_name", "value"])
        
        # Basic metrics
        writer.writerow(["basic", "operation", summary['operation']])
        writer.writerow(["basic", "duration", summary['duration']])
        writer.writerow(["basic", "processing_rate", summary['processing_rate']])
        
        # Counter metrics
        for name, value in summary['counters'].items():
            writer.writerow(["counter", name, value])
        
        # Custom metrics
        for name, value in summary['custom_metrics'].items():
            writer.writerow(["custom", name, value])
        
        # Timing metrics
        for name, value in summary['timing_metrics'].items():
            writer.writerow(["timing", name, value])
        
        return output.getvalue()