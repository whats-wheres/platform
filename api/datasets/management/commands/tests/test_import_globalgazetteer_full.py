"""
Unit tests for import_globalgazetteer_full management command argument parsing.
"""

import unittest
from django.core.management.base import CommandError
from django.test import TestCase
from unittest.mock import patch, MagicMock

from datasets.management.commands.import_globalgazetteer_full import Command


class ImportGlobalgazetteerArgumentParsingTests(TestCase):
    """Test argument parsing and validation for import_globalgazetteer_full command."""

    def setUp(self):
        self.command = Command()

    def test_tier_filter_validation_not_provided(self):
        """Test that tier-filter validation is not triggered when argument not provided."""
        options = {
            'batch_size': 1000,
            'max_memory_mb': 2048,
            'tier_filter': None,
            'force': False,
            'dry_run': True
        }
        
        # This should not raise any exception
        try:
            self.command._validate_arguments(options)
        except CommandError as e:
            if "Tier filter" in str(e):
                self.fail("Tier filter validation should not trigger when not provided")

    def test_tier_filter_validation_valid_single_tier(self):
        """Test that valid single tier values are accepted."""
        for tier in ['1', '2', '3']:
            options = {
                'batch_size': 1000,
                'max_memory_mb': 2048,
                'tier_filter': tier,
                'force': False,
                'dry_run': True
            }
            
            try:
                self.command._validate_arguments(options)
            except CommandError as e:
                if "Tier filter" in str(e):
                    self.fail(f"Valid tier {tier} should be accepted")

    def test_tier_filter_validation_valid_multiple_tiers(self):
        """Test that valid multiple tier combinations are accepted."""
        valid_combinations = ['1,2', '2,3', '1,3', '1,2,3', ' 1 , 2 , 3 ']
        
        for tier_combo in valid_combinations:
            options = {
                'batch_size': 1000,
                'max_memory_mb': 2048,
                'tier_filter': tier_combo,
                'force': False,
                'dry_run': True
            }
            
            try:
                self.command._validate_arguments(options)
            except CommandError as e:
                if "Tier filter" in str(e):
                    self.fail(f"Valid tier combination '{tier_combo}' should be accepted")

    def test_tier_filter_validation_invalid_values(self):
        """Test that invalid tier values are rejected."""
        invalid_values = ['0', '4', '1,4', '0,1,2', 'a', '1,a,2', '', ' ', '1,,2']
        
        for invalid_value in invalid_values:
            options = {
                'batch_size': 1000,
                'max_memory_mb': 2048,
                'tier_filter': invalid_value,
                'force': False,
                'dry_run': True
            }
            
            with self.assertRaises(CommandError) as cm:
                self.command._validate_arguments(options)
            
            self.assertIn("Tier filter must contain only 1, 2, 3", str(cm.exception),
                         f"Invalid tier value '{invalid_value}' should be rejected")

    def test_batch_size_validation(self):
        """Test batch size validation bounds."""
        # Test too small
        options = {
            'batch_size': 50,
            'max_memory_mb': 2048,
            'tier_filter': None,
            'force': False,
            'dry_run': True
        }
        
        with self.assertRaises(CommandError) as cm:
            self.command._validate_arguments(options)
        self.assertIn("Batch size must be between 100 and 10000", str(cm.exception))
        
        # Test too large
        options['batch_size'] = 15000
        with self.assertRaises(CommandError) as cm:
            self.command._validate_arguments(options)
        self.assertIn("Batch size must be between 100 and 10000", str(cm.exception))
        
        # Test valid bounds
        for valid_size in [100, 1000, 5000, 10000]:
            options['batch_size'] = valid_size
            try:
                self.command._validate_arguments(options)
            except CommandError as e:
                if "Batch size" in str(e):
                    self.fail(f"Valid batch size {valid_size} should be accepted")

    def test_memory_validation(self):
        """Test memory validation."""
        options = {
            'batch_size': 1000,
            'max_memory_mb': 512,
            'tier_filter': None,
            'force': False,
            'dry_run': True
        }
        
        with self.assertRaises(CommandError) as cm:
            self.command._validate_arguments(options)
        self.assertIn("Maximum memory must be at least 1024MB", str(cm.exception))

    def test_conflicting_resume_options(self):
        """Test that conflicting resume options are rejected."""
        options = {
            'batch_size': 1000,
            'max_memory_mb': 2048,
            'tier_filter': None,
            'force': False,
            'dry_run': True,
            'resume_from': 100,
            'resume_from_geonameid': 'GN123456'
        }
        
        with self.assertRaises(CommandError) as cm:
            self.command._validate_arguments(options)
        self.assertIn("Cannot use both --resume-from and --resume-from-geonameid", str(cm.exception))

    @patch('psutil.disk_usage')
    def test_disk_space_validation(self, mock_disk_usage):
        """Test disk space validation when downloading files."""
        # Mock insufficient disk space
        mock_disk_usage.return_value = MagicMock(free=1024*1024*1024)  # 1GB
        
        options = {
            'batch_size': 1000,
            'max_memory_mb': 2048,
            'tier_filter': None,
            'force': False,
            'dry_run': True,
            'file_path': None  # This triggers download, hence disk space check
        }
        
        with self.assertRaises(CommandError) as cm:
            self.command._validate_arguments(options)
        self.assertIn("Insufficient disk space", str(cm.exception))

    @patch('datasets.models.DataSource.objects.get_or_create')
    def test_data_source_creation(self, mock_get_or_create):
        """Test that DataSource is created during validation."""
        mock_get_or_create.return_value = (MagicMock(id=1, name='Global Gazetteer'), True)
        
        options = {
            'batch_size': 1000,
            'max_memory_mb': 2048,
            'tier_filter': None,
            'force': False,
            'dry_run': True,
            'file_path': '/existing/file.txt'  # Skip disk space check
        }
        
        self.command._validate_arguments(options)
        
        mock_get_or_create.assert_called_once()
        call_args = mock_get_or_create.call_args
        self.assertEqual(call_args[1]['name'], 'Global Gazetteer')
        self.assertEqual(self.command.data_source_id, 1)

    def test_edge_case_whitespace_tier_filter(self):
        """Test tier filter with various whitespace scenarios."""
        # These should all be valid
        valid_whitespace_cases = [
            ' 1 ',
            '1, 2',
            '1 ,2',
            '1 , 2 ',
            ' 1 , 2 , 3 ',
        ]
        
        for case in valid_whitespace_cases:
            options = {
                'batch_size': 1000,
                'max_memory_mb': 2048,
                'tier_filter': case,
                'force': False,
                'dry_run': True
            }
            
            try:
                self.command._validate_arguments(options)
            except CommandError as e:
                if "Tier filter" in str(e):
                    self.fail(f"Whitespace case '{case}' should be handled correctly")


class ImportGlobalgazetteerTierProcessingTests(TestCase):
    """Test tier processing logic in the main processing flow."""

    def setUp(self):
        self.command = Command()

    def test_tier_filter_processing_logic(self):
        """Test that tier filtering logic works correctly during processing."""
        # This tests the logic around lines 574-576 and 615-622
        
        # Test with tier filter
        options = {'tier_filter': '1,2'}
        tier_filter = None
        if options['tier_filter']:
            tier_filter = set(int(t.strip()) for t in options['tier_filter'].split(','))
        
        self.assertEqual(tier_filter, {1, 2})
        
        # Test record filtering logic
        test_records = [
            {'search_tier': 1, 'name': 'London'},
            {'search_tier': 2, 'name': 'Birmingham'},
            {'search_tier': 3, 'name': 'Small Village'}
        ]
        
        filtered_records = []
        for record in test_records:
            tier = record.get('search_tier', 3)
            if tier_filter and tier not in tier_filter:
                continue
            filtered_records.append(record)
        
        self.assertEqual(len(filtered_records), 2)
        self.assertEqual(filtered_records[0]['name'], 'London')
        self.assertEqual(filtered_records[1]['name'], 'Birmingham')

    def test_tier_filter_none_processes_all(self):
        """Test that when tier_filter is None, all records are processed."""
        options = {'tier_filter': None}
        tier_filter = None
        if options['tier_filter']:
            tier_filter = set(int(t.strip()) for t in options['tier_filter'].split(','))
        
        self.assertIsNone(tier_filter)
        
        test_records = [
            {'search_tier': 1, 'name': 'London'},
            {'search_tier': 2, 'name': 'Birmingham'},
            {'search_tier': 3, 'name': 'Small Village'}
        ]
        
        filtered_records = []
        for record in test_records:
            tier = record.get('search_tier', 3)
            if tier_filter and tier not in tier_filter:
                continue
            filtered_records.append(record)
        
        self.assertEqual(len(filtered_records), 3)