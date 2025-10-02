"""
Tests for HarvestMonitor utility class
"""

import time
import pytest
from unittest.mock import patch, MagicMock
from django.test import TestCase
from io import StringIO
import sys

from ..utils.harvest_monitor import HarvestMonitor


class HarvestMonitorTest(TestCase):
    """Test the HarvestMonitor utility class"""
    
    def test_basic_initialization(self):
        """Test basic monitor initialization"""
        monitor = HarvestMonitor("test_operation")
        
        self.assertEqual(monitor.operation_name, "test_operation")
        self.assertFalse(monitor.enhanced_monitoring)
        self.assertIsNone(monitor.start_time)
        self.assertIsNone(monitor.end_time)
        self.assertEqual(monitor.metrics, {})
        self.assertEqual(monitor.timing_metrics, {})
        self.assertEqual(monitor.custom_metrics, {})
    
    def test_enhanced_monitoring_initialization(self):
        """Test initialization with enhanced monitoring"""
        monitor = HarvestMonitor("test_op", enhanced_monitoring=True)
        
        self.assertTrue(monitor.enhanced_monitoring)
        self.assertEqual(monitor.memory_samples, [])
        self.assertEqual(monitor.rate_samples, [])
    
    @patch('datasets.utils.harvest_monitor.time')
    def test_start_end_timing(self, mock_time):
        """Test basic start/end timing"""
        mock_time.time.side_effect = [1000.0, 1000.1]  # Start, end
        
        monitor = HarvestMonitor("test_operation")
        
        monitor.start()
        self.assertIsNotNone(monitor.start_time)
        self.assertIsNone(monitor.end_time)
        
        monitor.end()
        
        self.assertIsNotNone(monitor.end_time)
        duration = monitor.get_duration()
        self.assertEqual(duration, 0.1)  # Exactly 0.1 seconds
    
    def test_context_manager(self):
        """Test context manager functionality"""
        with HarvestMonitor("context_test") as monitor:
            self.assertIsNotNone(monitor.start_time)
            monitor.increment('test_metric')
        
        self.assertIsNotNone(monitor.end_time)
        self.assertEqual(monitor.metrics['test_metric'], 1)
    
    def test_context_manager_with_exception(self):
        """Test context manager handles exceptions"""
        try:
            with HarvestMonitor("exception_test") as monitor:
                monitor.increment('before_error')
                raise ValueError("Test error")
        except ValueError:
            pass
        
        # Monitor should record the error
        self.assertEqual(monitor.metrics['errors'], 1)
        self.assertEqual(len(monitor.errors), 1)
        self.assertIn('ValueError', monitor.errors[0]['message'])
    
    def test_increment_metrics(self):
        """Test metric incrementing"""
        monitor = HarvestMonitor("metric_test")
        
        monitor.increment('counter1')
        monitor.increment('counter1')
        monitor.increment('counter2', 5)
        
        self.assertEqual(monitor.metrics['counter1'], 2)
        self.assertEqual(monitor.metrics['counter2'], 5)
    
    def test_custom_metrics(self):
        """Test custom metric storage"""
        monitor = HarvestMonitor("custom_test")
        
        monitor.add_metric('total_size', 1024)
        monitor.add_metric('status', 'processing')
        monitor.add_metric('config', {'batch_size': 100})
        
        self.assertEqual(monitor.custom_metrics['total_size'], 1024)
        self.assertEqual(monitor.custom_metrics['status'], 'processing')
        self.assertEqual(monitor.custom_metrics['config']['batch_size'], 100)
    
    def test_timing_metrics(self):
        """Test timing metric storage"""
        monitor = HarvestMonitor("timing_test")
        
        monitor.add_timing('operation1', 1.5)
        monitor.add_timing('operation2', 0.25)
        
        self.assertEqual(monitor.timing_metrics['operation1'], 1.5)
        self.assertEqual(monitor.timing_metrics['operation2'], 0.25)
    
    @patch('datasets.utils.harvest_monitor.time')
    def test_timed_operation_context(self, mock_time):
        """Test timed operation context manager"""
        mock_time.time.side_effect = [1000.0, 1000.05]  # Start, end
        
        monitor = HarvestMonitor("timed_test")
        
        with monitor.timed_operation('slow_operation'):
            pass  # No actual sleep needed with mocked time
        
        self.assertIn('slow_operation', monitor.timing_metrics)
        self.assertEqual(monitor.timing_metrics['slow_operation'], 0.05)
    
    def test_error_tracking(self):
        """Test error tracking functionality"""
        monitor = HarvestMonitor("error_test")
        
        monitor.add_error("First error")
        monitor.add_error("Second error", "validation")
        
        self.assertEqual(len(monitor.errors), 2)
        self.assertEqual(monitor.errors[0]['type'], 'general')
        self.assertEqual(monitor.errors[0]['message'], 'First error')
        self.assertEqual(monitor.errors[1]['type'], 'validation')
        self.assertEqual(monitor.errors[1]['message'], 'Second error')
        
        # Check timestamp format
        self.assertIn('T', monitor.errors[0]['timestamp'])
    
    @patch('datasets.utils.harvest_monitor.time')
    def test_batch_tracking(self, mock_time):
        """Test batch operation tracking"""
        mock_time.time.side_effect = [1000.0, 1000.05]  # Start, end
        
        monitor = HarvestMonitor("batch_test")
        
        monitor.start_batch(1, 10)
        self.assertEqual(monitor.current_batch, 1)
        self.assertIsNotNone(monitor.batch_start_time)
        
        monitor.end_batch(8, 2)
        
        self.assertIsNone(monitor.current_batch)
        self.assertIsNone(monitor.batch_start_time)
        self.assertEqual(len(monitor.batch_metrics), 1)
        
        batch_info = monitor.batch_metrics[0]
        self.assertEqual(batch_info['batch_number'], 1)
        self.assertEqual(batch_info['processed_count'], 8)
        self.assertEqual(batch_info['error_count'], 2)
        self.assertEqual(batch_info['duration'], 0.05)
        self.assertEqual(batch_info['rate'], 160.0)  # 8 items / 0.05 seconds
    
    @patch('datasets.utils.harvest_monitor.time')
    def test_processing_rate_calculation(self, mock_time):
        """Test processing rate calculations"""
        mock_time.time.side_effect = [1000.0, 1000.1]  # Start, end
        
        monitor = HarvestMonitor("rate_test")
        monitor.start()
        
        # Add some processed items
        monitor.increment('datasets_processed', 100)
        
        monitor.end()
        
        rate = monitor.get_processing_rate()
        self.assertEqual(rate, 1000.0)  # 100 items / 0.1 seconds = 1000 items/sec
    
    @patch('datasets.utils.harvest_monitor.time')
    def test_processing_rate_from_batches(self, mock_time):
        """Test processing rate calculated from batch metrics"""
        mock_time.time.side_effect = [1000.0, 1000.05, 1000.05, 1000.08, 1000.08, 1000.1]  # Start, batch1 start/end, batch2 start/end, final end
        
        monitor = HarvestMonitor("batch_rate_test")
        monitor.start()
        
        # Simulate batches without using datasets_processed counter
        monitor.start_batch(1, 50)
        monitor.end_batch(50, 0)
        
        monitor.start_batch(2, 30)
        monitor.end_batch(30, 0)
        
        monitor.end()
        
        rate = monitor.get_processing_rate()
        self.assertEqual(rate, 800.0)  # 80 items / 0.1 seconds = 800 items/sec
    
    def test_metrics_summary(self):
        """Test comprehensive metrics summary"""
        monitor = HarvestMonitor("summary_test")
        monitor.start()
        
        monitor.increment('processed', 50)
        monitor.increment('errors', 2)
        monitor.add_metric('source', 'test_api')
        monitor.add_timing('setup', 0.5)
        monitor.add_error("Test error")
        
        monitor.start_batch(1, 25)
        time.sleep(0.02)
        monitor.end_batch(25, 1)
        
        time.sleep(0.02)
        monitor.end()
        
        summary = monitor.get_metrics_summary()
        
        # Check basic fields
        self.assertEqual(summary['operation'], 'summary_test')
        self.assertGreater(summary['duration'], 0.02)
        self.assertEqual(summary['counters']['processed'], 50)
        self.assertEqual(summary['counters']['errors'], 2)
        self.assertEqual(summary['custom_metrics']['source'], 'test_api')
        self.assertEqual(summary['timing_metrics']['setup'], 0.5)
        self.assertEqual(summary['batch_count'], 1)
        self.assertEqual(summary['error_count'], 1)
        self.assertEqual(summary['status'], 'completed')
        
        # Check batch stats
        batch_stats = summary['batch_stats']
        self.assertEqual(batch_stats['total_processed'], 25)
        self.assertEqual(batch_stats['total_errors'], 1)
        self.assertGreater(batch_stats['avg_batch_duration'], 0.01)
        self.assertGreater(batch_stats['avg_batch_rate'], 500)
    
    def test_print_summary_basic(self):
        """Test basic summary printing"""
        monitor = HarvestMonitor("print_test")
        monitor.start()
        monitor.increment('processed', 10)
        monitor.end()
        
        # Capture stdout
        captured_output = StringIO()
        old_stdout = sys.stdout
        sys.stdout = captured_output
        
        try:
            monitor.print_summary()
            output = captured_output.getvalue()
            
            self.assertIn('PRINT_TEST MONITORING SUMMARY', output)
            self.assertIn('Duration:', output)
            self.assertIn('processed: 10', output)
            self.assertIn('Status: Completed', output)
            
        finally:
            sys.stdout = old_stdout
    
    def test_print_summary_with_batches(self):
        """Test summary printing with batch information"""
        monitor = HarvestMonitor("batch_print_test")
        monitor.start()
        
        monitor.start_batch(1, 10)
        monitor.end_batch(10, 0)
        monitor.start_batch(2, 5)  
        monitor.end_batch(5, 1)
        
        monitor.end()
        
        # Capture stdout
        captured_output = StringIO()
        old_stdout = sys.stdout
        sys.stdout = captured_output
        
        try:
            monitor.print_summary(show_batches=True)
            output = captured_output.getvalue()
            
            self.assertIn('Batch Summary:', output)
            self.assertIn('Total Batches: 2', output)
            self.assertIn('Total Processed: 15', output)
            self.assertIn('Total Errors: 1', output)
            self.assertIn('Batch Details:', output)
            self.assertIn('Batch 1:', output)
            self.assertIn('Batch 2:', output)
            
        finally:
            sys.stdout = old_stdout
    
    def test_print_summary_with_errors(self):
        """Test summary printing with error information"""
        monitor = HarvestMonitor("error_print_test")
        
        monitor.add_error("First error", "network")
        monitor.add_error("Second error", "validation")
        
        # Capture stdout
        captured_output = StringIO()
        old_stdout = sys.stdout
        sys.stdout = captured_output
        
        try:
            monitor.print_summary(show_errors=True)
            output = captured_output.getvalue()
            
            self.assertIn('Errors (2):', output)
            self.assertIn('[network] First error', output)
            self.assertIn('[validation] Second error', output)
            
        finally:
            sys.stdout = old_stdout
    
    @patch('datasets.utils.harvest_monitor.psutil')
    def test_enhanced_monitoring_system_metrics(self, mock_psutil):
        """Test enhanced monitoring with system metrics"""
        # Mock psutil
        mock_process = MagicMock()
        mock_process.memory_info.return_value = MagicMock(rss=1024*1024*50, vms=1024*1024*100)
        mock_process.cpu_percent.return_value = 25.5
        mock_psutil.Process.return_value = mock_process
        
        monitor = HarvestMonitor("enhanced_test", enhanced_monitoring=True)
        monitor.start()
        
        # Should have sampled system metrics
        self.assertEqual(len(monitor.memory_samples), 1)
        sample = monitor.memory_samples[0]
        self.assertEqual(sample['memory_rss_mb'], 50.0)
        self.assertEqual(sample['memory_vms_mb'], 100.0)
        self.assertEqual(sample['cpu_percent'], 25.5)
        
        monitor.end()
        
        # Should have sampled again on end
        self.assertEqual(len(monitor.memory_samples), 2)
    
    def test_enhanced_monitoring_without_psutil(self):
        """Test enhanced monitoring gracefully handles missing psutil"""
        with patch('datasets.utils.harvest_monitor.psutil', side_effect=ImportError()):
            monitor = HarvestMonitor("no_psutil_test", enhanced_monitoring=True)
            monitor.start()
            
            # Should not crash, but no samples collected
            self.assertEqual(len(monitor.memory_samples), 0)
    
    def test_sample_history_limits(self):
        """Test that sample history is limited to prevent memory growth"""
        monitor = HarvestMonitor("limit_test", enhanced_monitoring=True)
        
        # Simulate many rate samples
        for i in range(1200):
            monitor._sample_processing_rate(float(i))
        
        # Should be limited to 500 after pruning
        self.assertEqual(len(monitor.rate_samples), 500)
        
        # Should keep the most recent samples
        self.assertEqual(monitor.rate_samples[-1]['rate'], 1199.0)
    
    def test_json_export(self):
        """Test JSON metrics export"""
        monitor = HarvestMonitor("export_test")
        monitor.start()
        monitor.increment('exported', 5)
        monitor.add_metric('format', 'json')
        monitor.end()
        
        json_output = monitor.export_metrics('json')
        
        self.assertIn('export_test', json_output)
        self.assertIn('"exported": 5', json_output)
        self.assertIn('"format": "json"', json_output)
    
    def test_csv_export(self):
        """Test CSV metrics export"""
        monitor = HarvestMonitor("csv_test")
        monitor.start()
        monitor.increment('rows', 100)
        monitor.add_metric('columns', 5)
        monitor.add_timing('parse_time', 1.5)
        monitor.end()
        
        csv_output = monitor.export_metrics('csv')
        
        self.assertIn('metric_type,metric_name,value', csv_output)
        self.assertIn('basic,operation,csv_test', csv_output)
        self.assertIn('counter,rows,100', csv_output)
        self.assertIn('custom,columns,5', csv_output)
        self.assertIn('timing,parse_time,1.5', csv_output)
    
    def test_unsupported_export_format(self):
        """Test error handling for unsupported export formats"""
        monitor = HarvestMonitor("format_test")
        
        with self.assertRaises(ValueError) as cm:
            monitor.export_metrics('xml')
        
        self.assertIn('Unsupported export format: xml', str(cm.exception))
    
    def test_end_batch_without_start(self):
        """Test end_batch warning when called without start_batch"""
        monitor = HarvestMonitor("batch_error_test")
        
        with self.assertLogs('datasets.utils.harvest_monitor', level='WARNING') as cm:
            monitor.end_batch(10, 0)
        
        self.assertIn('end_batch() called without corresponding start_batch()', cm.output[0])
    
    def test_get_duration_before_start(self):
        """Test duration calculation before starting"""
        monitor = HarvestMonitor("duration_test")
        
        duration = monitor.get_duration()
        self.assertEqual(duration, 0.0)
    
    def test_get_duration_while_running(self):
        """Test duration calculation while operation is running"""
        monitor = HarvestMonitor("running_test")
        monitor.start()
        
        time.sleep(0.05)
        duration = monitor.get_duration()
        
        self.assertGreater(duration, 0.02)
        self.assertIsNone(monitor.end_time)  # Should still be running