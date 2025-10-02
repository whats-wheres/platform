"""
Robust management command for importing complete global gazetteer allCountries dataset.

This command handles the full 11M record dataset with memory management,
progress tracking, resumability, and comprehensive error handling.
"""

import os
import sys
import time
import zipfile
import requests
import psutil
import gc
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set
from urllib.parse import urlparse
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction, connection
from django.conf import settings
from django.utils import timezone

from datasets.models import GlobalGazetteer
from datasets.utils.globalgazetteer_utils import (
    map_globalgazetteer_to_gazetteer,
    validate_and_clean_batch,
    find_potential_globalgazetteer_duplicates,
    stream_globalgazetteer_file,
    process_globalgazetteer_batch_with_memory_management
)
from core.models import HarvestJob, DataSource


class Command(BaseCommand):
    help = 'Import complete Global Gazetteer allCountries dataset with intelligent optimization'
    
    def add_arguments(self, parser):
        """Add command arguments."""
        parser.add_argument(
            '--url',
            type=str,
            default='http://download.geonames.org/export/dump/allCountries.zip',
            help='URL to Global Gazetteer allCountries.zip file'
        )
    
        parser.add_argument(
            '--file-path',
            type=str,
            help='Local path to allCountries.txt file (skips download)'
        )
        
        parser.add_argument(
            '--batch-size',
            type=int,
            default=5000,
            help='Number of records to process per batch (optimal: 5000)'
        )
        
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Process data without saving to database. Performs full validation including coordinate checks, '
                 'duplicate detection, and data transformation. Reports what would be imported without making changes.'
        )
    
        parser.add_argument(
            '--resume-from',
            type=int,
            help='Resume from specific record number'
        )
        
        parser.add_argument(
            '--resume-from-geonameid',
            type=str,
            help='Resume from specific geonameid (more reliable than line number)'
        )
        
        parser.add_argument(
            '--max-memory-mb',
            type=int,
            default=8192,
            help='Maximum memory usage in MB (optimal: 8192)'
        )
        
        parser.add_argument(
            '--tier-filter',
            type=str,
            help='Import only specific tiers (1,2,3) - comma separated'
        )
        
        parser.add_argument(
            '--feature-classes',
            type=str,
            default='P,A,H,T,V,L,R,S,U',
            help='Feature classes to import (P,A,H,T,V,L,R,S,U)'
        )
        
        parser.add_argument(
            '--progress-interval',
            type=int,
            default=10000,
            help='Progress reporting interval'
        )
        
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force import even if data exists'
        )
        
        parser.add_argument(
            '--keep-files',
            action='store_true',
            help='Keep downloaded/extracted files after import'
        )
        
        parser.add_argument(
            '--download-dir',
            type=str,
            default=getattr(settings, 'GLOBALGAZETTEER_DEFAULT_DOWNLOAD_DIR', '.'),
            help='Directory for downloaded files (default: from settings or current directory)'
        )
        
        parser.add_argument(
            '--cleanup-on-error',
            action='store_true',
            help='Clean up temporary files even if import fails'
        )
        
        parser.add_argument(
            '--use-copy',
            action='store_true',
            default=True,
            help='Use PostgreSQL COPY for faster bulk import (default: on)'
        )
        parser.add_argument(
            '--no-copy',
            action='store_false',
            dest='use_copy',
            help='Disable PostgreSQL COPY (fall back to execute_values/bulk_create)'
        )

        parser.add_argument(
            '--verify-every-n-batches',
            type=int,
            default=20,
            help='Verify inserts by sampling external_ids every N batches (0=disable)'
        )

        parser.add_argument(
            '--fast-commit',
            action='store_true',
            help='Set synchronous_commit=OFF within batch transactions to reduce fsync overhead'
        )

        parser.add_argument(
            '--proximity-dedup-interval',
            type=int,
            default=10,
            help='Run advanced proximity dedup every K batches (0=every batch, default: 10)'
        )
        parser.add_argument(
            '--dedup-timeout-seconds',
            type=int,
            default=90,
            help='Maximum wall-clock seconds allowed for advanced dedup per batch (default: 90)'
        )
        parser.add_argument(
            '--dedup-proximity-cap',
            type=int,
            default=500,
            help='Maximum records in batch to run proximity checks for (default: 500)'
        )

        parser.add_argument(
            '--copy-strict',
            action='store_true',
            default=True,
            help='Abort immediately on COPY errors (default: on)'
        )
        parser.add_argument(
            '--copy-fallback',
            action='store_false',
            dest='copy_strict',
            help='If COPY fails, fall back to slower save methods instead of aborting'
        )
        parser.add_argument(
            '--copy-timeout-seconds',
            type=int,
            default=180,
            help='Statement timeout for COPY operations (seconds) to avoid silent stalls'
        )

        # Database safety timeouts (applied per-batch inside the transaction)
        parser.add_argument(
            '--db-statement-timeout-seconds',
            type=int,
            default=180,
            help='SET LOCAL statement_timeout for all batch statements (seconds)'
        )
        parser.add_argument(
            '--db-lock-timeout-seconds',
            type=int,
            default=15,
            help='SET LOCAL lock_timeout for all batch statements (seconds)'
        )
        parser.add_argument(
            '--db-idle-tx-timeout-seconds',
            type=int,
            default=300,
            help='SET LOCAL idle_in_transaction_session_timeout for batch (seconds)'
        )
        
        parser.add_argument(
            '--no-resume-download',
            action='store_true',
            help='Disable download resume (start fresh download even if partial file exists)'
        )
        
        parser.add_argument(
            '--skip-proximity-dedup',
            action='store_true',
            help='Skip proximity-based duplicate detection (use only external_id checking)'
        )

        parser.add_argument(
            '--debug-coordinates',
            action='store_true',
            help='Enable detailed logging of coordinate processing to trace corruption'
        )

        parser.add_argument(
            '--max-records',
            type=int,
            help='Maximum number of records to process (for debugging/testing)'
        )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.harvest_job = None
        self.start_time = None
        self.processed_count = 0
        self.error_count = 0
        self.duplicate_count = 0
        self.existing_external_ids = set()
        self.resume_geonameid = None
        self.found_resume_point = False
        self.download_dir = '.'
        self.keep_files = False
        self.cleanup_on_error = False
        self.downloaded_files = []
        self.batch_index = 0
        
        # Setup persistent logging
        self.setup_persistent_logging()
    
    def setup_persistent_logging(self):
        """Setup persistent logging infrastructure for import tracking"""
        # Create persistent log directories
        self.log_base_dir = Path('/app/logs/gazetteer_imports')
        self.log_base_dir.mkdir(parents=True, exist_ok=True)
        
        # Create subdirectories
        self.imports_dir = self.log_base_dir / 'imports'
        self.coords_dir = self.log_base_dir / 'invalid_coordinates'
        self.checkpoints_dir = self.log_base_dir / 'checkpoints'
        
        for dir_path in [self.imports_dir, self.coords_dir, self.checkpoints_dir]:
            dir_path.mkdir(exist_ok=True)
        
        # Setup main import logger
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.log_filename = f'import_{timestamp}.log'
        self.log_filepath = self.imports_dir / self.log_filename
        
        # Configure logging
        self.logger = logging.getLogger('globalgazetteer.import')
        self.logger.setLevel(logging.INFO)
        
        # Remove existing handlers to avoid duplicates
        for handler in self.logger.handlers[:]:
            self.logger.removeHandler(handler)
        
        # File handler for detailed logs
        fh = logging.FileHandler(self.log_filepath)
        fh.setLevel(logging.DEBUG)
        
        # Console handler for important messages (already exists via self.stdout)
        # We'll use self.stdout.write for console output to maintain consistency
        
        # Formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        fh.setFormatter(formatter)
        
        self.logger.addHandler(fh)
        
        # Initialize import summary
        self.import_summary = {
            'start_time': None,  # Will be set in handle()
            'source': None,
            'options': {},
            'log_file': f'imports/{self.log_filename}'
        }
    
    def handle(self, *args, **options):
        """Main command handler with comprehensive logging."""
        self.start_time = timezone.now()
        
        # Initialize import summary
        self.import_summary.update({
            'start_time': self.start_time.isoformat(),
            'source': options.get('url') or options.get('file_path'),
            'options': {
                'batch_size': options.get('batch_size', 2500),
                'max_memory_mb': options.get('max_memory_mb', 4096),
                'tier_filter': options.get('tier_filter'),
                'dry_run': options.get('dry_run', False),
                'feature_classes': options.get('feature_classes', 'P,A,H,T,V,L,R,S,U')
            }
        })

        # Setup debugging flags
        self.debug_coordinates = options.get('debug_coordinates', False)
        self.max_records = options.get('max_records')

        if self.debug_coordinates:
            self.stdout.write(self.style.WARNING('DEBUG COORDINATES: Enabled - detailed coordinate logging active'))
        if self.max_records:
            self.stdout.write(self.style.WARNING(f'MAX RECORDS: Limited to {self.max_records} records for debugging'))
        
        # Initialize file management settings
        self.download_dir = options.get('download_dir', '.')
        self.keep_files = options.get('keep_files', False)
        self.cleanup_on_error = options.get('cleanup_on_error', False)
        
        # Initialize invalid coordinates logging system with persistent directories
        import csv
        
        invalid_coords_file = self.coords_dir / f'invalid_coordinates_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
        
        self.invalid_coords_file = open(invalid_coords_file, 'w', newline='', encoding='utf-8')
        self.invalid_coords_writer = csv.writer(self.invalid_coords_file)
        self.invalid_coords_writer.writerow([
            'geoname_id', 'name', 'country_code', 'latitude', 'longitude', 
            'error_type', 'error_details', 'feature_class', 'feature_code'
        ])
        self.invalid_coords_count = 0
        self.records_with_coords = 0
        self.records_without_coords = 0
        self.invalid_coords_log_path = invalid_coords_file
        
        # Log import start with comprehensive information
        self.logger.info("="*60)
        self.logger.info("GlobalGazetteer Import Started")
        self.logger.info(f"Source: {self.import_summary['source']}")
        self.logger.info(f"Options: {json.dumps(self.import_summary['options'], indent=2)}")
        self.logger.info(f"Invalid coordinates log: {self.invalid_coords_log_path}")
        self.logger.info("="*60)
        
        # Auto-resume from last checkpoint if no explicit resume provided
        if not options.get('resume_from_geonameid') and not options.get('resume_from'):
            # Try to find Global Gazetteer data source
            try:
                gaz_data_source = DataSource.objects.get(name='Global Gazetteer')
                existing_job = HarvestJob.objects.filter(
                    data_source=gaz_data_source,
                    status='RUNNING'
                ).order_by('-created_at').first()
            except DataSource.DoesNotExist:
                existing_job = None
            
            if existing_job and existing_job.harvest_config and existing_job.harvest_config.get('last_processed_geonameid'):
                last_geonameid = existing_job.harvest_config['last_processed_geonameid']
                if not options.get('force'):
                    self.stdout.write(
                        f"Found incomplete job with checkpoint at geonameid {last_geonameid}. "
                        f"Auto-resuming from this checkpoint. Use --force to start fresh."
                    )
                    options['resume_from_geonameid'] = last_geonameid
        
        try:
            # Validate arguments
            self._validate_arguments(options)
            # Validate recommended indexes once (logs guidance if missing)
            try:
                self._validate_recommended_indexes()
            except Exception as idx_e:
                # Do not fail the import; just log a warning
                self.logger.warning(f"Index validation encountered an issue: {idx_e}")
            
            # Initialize resume logic
            if options.get('resume_from_geonameid'):
                self.resume_geonameid = options['resume_from_geonameid']
                self.found_resume_point = False
                self.stdout.write(f"Will resume from geonameid: {self.resume_geonameid}")
            
            # Check existing data
            if not options['force'] and not options['dry_run']:
                existing_count = GlobalGazetteer.objects.count()
                if existing_count > 1000000:  # Assume large dataset already exists
                    raise CommandError(
                        f"Large dataset already exists ({existing_count:,} records). "
                        "Use --force to override or --dry-run to test."
                    )
            
            # Create harvest job
            self.harvest_job = self._create_harvest_job(options)
            
            # Get data file
            data_file_path = self._get_data_file(options)
            
            # Pre-load existing external IDs for duplicate detection
            self._load_existing_external_ids()
            
            # Process the data
            self._process_globalgazetteer_data(data_file_path, options)
            
            # Post-import optimizations
            if not options['dry_run']:
                self._post_import_optimizations()
            
            # Complete harvest job
            self._complete_harvest_job(True)
            
            # Close invalid coordinates log file and report statistics
            if hasattr(self, 'invalid_coords_file'):
                self.invalid_coords_file.close()
            
            # Final verification that import actually worked
            if not options['dry_run']:
                final_count = GlobalGazetteer.objects.filter(
                    data_source_id=self.data_source_id
                ).count()
                
                if self.processed_count > 0 and final_count == 0:
                    raise CommandError(
                        f"CRITICAL FAILURE: Import reported {self.processed_count} processed records "
                        f"but database contains 0 records. The import completely failed. "
                        f"Check database table names and migrations."
                    )
                
                self.stdout.write(
                    f"Verification: {final_count} records successfully saved to database"
                )
            
            # Update import summary with success data
            self.import_summary.update({
                'status': 'success',
                'end_time': timezone.now().isoformat(),
                'duration_seconds': (timezone.now() - self.start_time).total_seconds(),
                'records_processed': self.processed_count,
                'records_imported': self.processed_count - self.duplicate_count,
                'duplicates': self.duplicate_count,
                'errors': self.error_count,
                'invalid_coordinates': self.invalid_coords_count,
                'records_with_coords': self.records_with_coords,
                'records_without_coords': self.records_without_coords
            })
            
            # Log success
            self.logger.info("="*60)
            self.logger.info("Import SUCCESSFUL")
            self.logger.info(json.dumps(self.import_summary, indent=2, default=str))
            self.logger.info("="*60)
            
            # Print summary statistics
            self.stdout.write(
                self.style.SUCCESS(
                    f'Successfully imported {self.processed_count:,} records '
                    f'in {timezone.now() - self.start_time}'
                )
            )
            self.stdout.write(f"\nCoordinate Processing Summary:")
            self.stdout.write(f"Records with valid coordinates: {self.records_with_coords:,}")
            self.stdout.write(f"Records without coordinates: {self.records_without_coords:,}")
            self.stdout.write(f"Total invalid coordinates logged: {self.invalid_coords_count:,}")
            if self.invalid_coords_count > 0:
                self.stdout.write(f"Invalid coordinates log: {self.invalid_coords_log_path}")
            self.stdout.write("")
        
        except Exception as e:
            # Update import summary with error data
            self.import_summary.update({
                'status': 'failed',
                'error': str(e),
                'end_time': timezone.now().isoformat(),
                'duration_seconds': (timezone.now() - self.start_time).total_seconds() if self.start_time else 0,
                'records_processed': getattr(self, 'processed_count', 0),
                'errors': getattr(self, 'error_count', 0),
                'invalid_coordinates': getattr(self, 'invalid_coords_count', 0)
            })
            
            # Log error
            self.logger.error("="*60)
            self.logger.error("Import FAILED")
            self.logger.error(f"Error: {e}")
            self.logger.error(json.dumps(self.import_summary, indent=2, default=str))
            self.logger.error("="*60)
            
            self._complete_harvest_job(False, str(e))
            if self.cleanup_on_error:
                self._cleanup()
            raise CommandError(f'Import failed: {e}')
        
        finally:
            # Always update summary file
            self._update_import_summary()
            
            # Ensure CSV file is closed
            if hasattr(self, 'invalid_coords_file') and not self.invalid_coords_file.closed:
                self.invalid_coords_file.close()
            
            # Cleanup unless keeping files
            if not self.keep_files:
                self._cleanup()
    
    def _validate_arguments(self, options):
        """Validate command arguments."""
        if options['batch_size'] < 100 or options['batch_size'] > 10000:
            raise CommandError("Batch size must be between 100 and 10000")
        
        if options['max_memory_mb'] < 1024:
            raise CommandError("Maximum memory must be at least 1024MB")
        
        if options['tier_filter']:
            tiers = options['tier_filter'].split(',')
            if not all(tier.strip() in ['1', '2', '3'] for tier in tiers):
                raise CommandError("Tier filter must contain only 1, 2, 3")
        
        # Check for conflicting resume options
        if options.get('resume_from') and options.get('resume_from_geonameid'):
            raise CommandError("Cannot use both --resume-from and --resume-from-geonameid")
        
        # Check available disk space
        if not options['file_path']:
            free_space = psutil.disk_usage('.').free / 1024 / 1024 / 1024  # GB
            if free_space < 2:  # Need at least 2GB for download and processing
                raise CommandError(f"Insufficient disk space: {free_space:.1f}GB available, need 2GB+")
        
        # Get or create DataSource for Global Gazetteer
        data_source, created = DataSource.objects.get_or_create(
            name='Global Gazetteer',
            defaults={
                'description': 'Global Gazetteer geographical database with 11M+ place names',
                'source_type': 'CUSTOM',
                'base_url': 'http://download.geonames.org/',
                'is_active': True
            }
        )
        
        if created:
            self.stdout.write(f"Created DataSource: {data_source.name}")
        
        self.data_source_id = data_source.id
    
    def _create_harvest_job(self, options) -> HarvestJob:
        """Create harvest job for tracking progress."""
        # Get the data source
        data_source = DataSource.objects.get(name='Global Gazetteer')
        
        # Check for existing incomplete job if auto-resuming
        if not options.get('resume_from_geonameid') and not options.get('resume_from'):
            existing_job = HarvestJob.objects.filter(
                data_source=data_source,
                status='RUNNING'
            ).order_by('-created_at').first()
            
            if existing_job and existing_job.harvest_config and existing_job.harvest_config.get('last_processed_geonameid'):
                last_geonameid = existing_job.harvest_config['last_processed_geonameid']
                self.stdout.write(
                    f"Found incomplete job with checkpoint at geonameid {last_geonameid}. "
                    f"Use --resume-from-geonameid {last_geonameid} to resume or --force to start fresh."
                )
        
        return HarvestJob.objects.create(
            data_source=data_source,
            total_records_found=11000000,  # Approximate
            status='RUNNING',
            harvest_config={
                'batch_size': options['batch_size'],
                'max_memory_mb': options['max_memory_mb'],
                'tier_filter': options.get('tier_filter'),
                'feature_classes': options['feature_classes'],
                'dry_run': options['dry_run'],
                'resume_from_geonameid': options.get('resume_from_geonameid'),
                'last_processed_geonameid': None,
            }
        )
    
    def _get_data_file(self, options) -> str:
        """Download or locate the global gazetteer data file."""
        if options['file_path'] and os.path.exists(options['file_path']):
            self.stdout.write(f"Using local file: {options['file_path']}")
            return options['file_path']
        
        # Download the file to specified directory
        url = options['url']
        self.stdout.write(f"Downloading {url} to {self.download_dir}...")
        
        # Ensure download directory exists
        os.makedirs(self.download_dir, exist_ok=True)
        
        zip_filename = getattr(settings, 'GLOBALGAZETTEER_ZIP_FILENAME', 'allCountries.zip')
        txt_filename = getattr(settings, 'GLOBALGAZETTEER_TXT_FILENAME', 'allCountries.txt')
        download_path = os.path.join(self.download_dir, zip_filename)
        extract_path = os.path.join(self.download_dir, txt_filename)
        
        # Track files for cleanup
        self.downloaded_files.extend([download_path, extract_path])
        
        # Always download fresh copy to avoid range request issues
        if os.path.exists(download_path):
            self.stdout.write(f"Removing existing download to start fresh")
            os.remove(download_path)
        
        # Use request timeout from settings with retry logic
        timeout = getattr(settings, 'GLOBALGAZETTEER_DOWNLOAD_TIMEOUT', 
                         getattr(settings, 'GEOCODING_REQUEST_TIMEOUT', 30))
        
        max_retries = 3
        retry_delay = 5  # seconds
        
        for attempt in range(max_retries):
            try:
                response = requests.get(url, stream=True, timeout=timeout)
                response.raise_for_status()
                break
            except requests.exceptions.RequestException as e:
                if attempt == max_retries - 1:
                    raise CommandError(f'Download failed after {max_retries} attempts: {e}')
                else:
                    self.stdout.write(f"Download attempt {attempt + 1} failed: {e}. Retrying in {retry_delay} seconds...")
                    import time
                    time.sleep(retry_delay)
                    retry_delay *= 2  # Exponential backoff
        
        
        total_size = int(response.headers.get('content-length', 0))
        downloaded = 0
        
        try:
            with open(download_path, 'wb') as f:
                chunk_size = getattr(settings, 'GLOBALGAZETTEER_DOWNLOAD_CHUNK_SIZE', 8192)
                for chunk in response.iter_content(chunk_size=chunk_size):
                    if chunk:
                        try:
                            f.write(chunk)
                            downloaded += len(chunk)
                            if downloaded % (10 * 1024 * 1024) == 0:  # Every 10MB
                                percent = (downloaded / total_size) * 100 if total_size else 0
                                self.stdout.write(f"Downloaded: {downloaded / 1024 / 1024:.1f}MB ({percent:.1f}%)")
                        except IOError as write_error:
                            raise CommandError(f'Failed to write downloaded data: {write_error}. Check disk space and permissions.')
                            
        except IOError as file_error:
            raise CommandError(f'Failed to open download file for writing: {file_error}. Check path permissions: {download_path}')
        
        # Verify download completed successfully
        if total_size > 0 and downloaded < total_size:
            raise CommandError(f'Download incomplete: {downloaded}/{total_size} bytes. Check network connection and retry.')
        
        # Extract the file if not already extracted or if zip is newer
        if not os.path.exists(extract_path) or (
            os.path.exists(download_path) and 
            os.path.getmtime(download_path) > os.path.getmtime(extract_path)
        ):
            self.stdout.write("Extracting archive...")
            
            try:
                # Test if the ZIP file is valid before extracting
                with zipfile.ZipFile(download_path, 'r') as zip_ref:
                    # Test the zip file integrity
                    test_result = zip_ref.testzip()
                    if test_result:
                        raise CommandError(f'ZIP file is corrupted. Bad file: {test_result}')
                    
                    # Find the data file in the archive (flexible naming)
                    txt_files = [f for f in zip_ref.namelist() if f.endswith('.txt')]
                    data_file = None
                    
                    # Prefer allCountries.txt, then country codes, skip readme/info files
                    if 'allCountries.txt' in txt_files:
                        data_file = 'allCountries.txt'
                    else:
                        # Filter out non-data files (readme, info, etc.)
                        data_files = [f for f in txt_files if not any(
                            keyword in f.lower() for keyword in ['readme', 'info', 'license', 'copyright']
                        )]
                        
                        if data_files:
                            # Prioritise country codes (2-letter) or cities files
                            country_files = [f for f in data_files if len(f.replace('.txt', '')) == 2]
                            cities_files = [f for f in data_files if 'cities' in f.lower()]
                            
                            if country_files:
                                data_file = country_files[0]
                            elif cities_files:
                                data_file = cities_files[0]
                            else:
                                data_file = data_files[0]
                            
                            self.stdout.write(f"Using {data_file} from archive (allCountries.txt not found)")
                    
                    if not data_file:
                        available_files = ', '.join(zip_ref.namelist()[:10])
                        raise CommandError(f'No suitable data file found in archive. Available files: {available_files}...')
                    
                    # Get file info for progress tracking
                    file_info = zip_ref.getinfo(data_file)
                    uncompressed_size = file_info.file_size
                    self.stdout.write(f"Extracting {data_file} ({uncompressed_size / 1024 / 1024:.1f}MB uncompressed)...")
                    
                    # Extract the file and rename to expected name if needed
                    zip_ref.extract(data_file, self.download_dir)
                    extracted_file = os.path.join(self.download_dir, data_file)
                    
                    # Rename to expected filename if different
                    if data_file != txt_filename:
                        os.rename(extracted_file, extract_path)
                        self.stdout.write(f"Renamed {data_file} to {txt_filename}")
                    
                    self.stdout.write(f"Extraction completed successfully")
                    
            except zipfile.BadZipFile as e:
                raise CommandError(f'Invalid or corrupted ZIP file: {e}. Try deleting {download_path} and rerunning.')
            except zipfile.LargeZipFile as e:
                raise CommandError(f'ZIP file too large: {e}. ZIP64 support may be needed.')
            except IOError as e:
                raise CommandError(f'IO error during extraction: {e}. Check disk space and permissions.')
            except Exception as e:
                raise CommandError(f'Unexpected error during extraction: {e}')
        else:
            self.stdout.write("Using existing extracted file")
        
        # Verify extracted file exists and has non-zero size
        if not os.path.exists(extract_path):
            raise CommandError(f"Extracted file not found: {extract_path}")
        
        file_size = os.path.getsize(extract_path)
        if file_size == 0:
            raise CommandError(f"Extracted file is empty: {extract_path}")
        
        self.stdout.write(f"Verified extracted file: {file_size / 1024 / 1024:.1f}MB")
        return extract_path
    
    def _load_existing_external_ids(self):
        """Initialize memory-optimized duplicate detection."""
        self.stdout.write("Initializing memory-optimized duplicate detection...")
        
        # Instead of loading all IDs into memory, we'll use database queries
        # for duplicate checking. This saves significant memory for large datasets.
        
        existing_count = GlobalGazetteer.objects.exclude(external_id__isnull=True).exclude(external_id='').count()
        self.stdout.write(f"Will check duplicates against {existing_count:,} existing external IDs using database queries")

    def _check_batch_duplicates(self, batch: List[Dict]) -> Set[str]:
        """Memory-optimized duplicate detection using database queries."""
        if not batch:
            return set()
        
        # Extract external IDs from batch
        external_ids = [record.get('external_id') for record in batch if record.get('external_id')]
        
        if not external_ids:
            return set()
        
        # Query database for existing external IDs in this batch
        existing_in_db = set(
            GlobalGazetteer.objects.filter(external_id__in=external_ids)
            .values_list('external_id', flat=True)
        )
        
        return existing_in_db

    def _create_coordinate_point_wkt(self, record: Dict) -> str:
        """
        Create PostGIS POINT WKT from mapped record coordinates.

        Args:
            record: Mapped record from map_globalgazetteer_to_gazetteer

        Returns:
            WKT string for valid coordinates, or PostgreSQL NULL token for invalid/missing coordinates
        """
        NULL_TOKEN = '\\N'  # PostgreSQL NULL token for COPY operations
        coordinates = record.get('coordinates')

        # DEBUG COORDINATE SAVING: Log input to WKT creation
        debug_coords = getattr(self, 'debug_coordinates', False)
        if debug_coords and self.processed_count < 10:
            external_id = record.get('external_id', 'unknown')
            coord_str = f"Point({coordinates.x}, {coordinates.y})" if coordinates and hasattr(coordinates, 'x') else str(coordinates)
            self.stdout.write(f"DEBUG SAVE [{external_id}] WKT INPUT: coordinates={coord_str}")

        # Check if coordinates field exists and is valid
        if coordinates is None:
            if debug_coords and self.processed_count < 10:
                external_id = record.get('external_id', 'unknown')
                self.stdout.write(f"DEBUG SAVE [{external_id}] WKT OUTPUT: NULL (coordinates is None)")
            return NULL_TOKEN

        # Handle PostGIS Point object
        if hasattr(coordinates, 'x') and hasattr(coordinates, 'y'):
            try:
                lon = float(coordinates.x)
                lat = float(coordinates.y)

                # Use existing validation function
                from datasets.utils.globalgazetteer_utils import _is_valid_coordinate
                if _is_valid_coordinate(lat, lon):
                    wkt_result = f"SRID=4326;POINT({lon} {lat})"
                    if debug_coords and self.processed_count < 10:
                        external_id = record.get('external_id', 'unknown')
                        self.stdout.write(f"DEBUG SAVE [{external_id}] WKT OUTPUT: {wkt_result}")
                    return wkt_result
                else:
                    if debug_coords and self.processed_count < 10:
                        external_id = record.get('external_id', 'unknown')
                        self.stdout.write(f"DEBUG SAVE [{external_id}] WKT OUTPUT: NULL (coordinates invalid: {lat}, {lon})")
                    return NULL_TOKEN
            except (ValueError, TypeError, AttributeError):
                if debug_coords and self.processed_count < 10:
                    external_id = record.get('external_id', 'unknown')
                    self.stdout.write(f"DEBUG SAVE [{external_id}] WKT OUTPUT: NULL (conversion error)")
                return NULL_TOKEN

        # Handle WKT string format (fallback)
        if isinstance(coordinates, str) and 'POINT' in coordinates:
            try:
                # Validate the WKT string contains valid coordinates (not 0,0)
                import re
                match = re.search(r'POINT\s*\(\s*([+-]?\d*\.?\d+)\s+([+-]?\d*\.?\d+)\s*\)', coordinates)
                if match:
                    lon, lat = float(match.group(1)), float(match.group(2))
                    from datasets.utils.globalgazetteer_utils import _is_valid_coordinate
                    if _is_valid_coordinate(lat, lon):
                        if debug_coords and self.processed_count < 10:
                            external_id = record.get('external_id', 'unknown')
                            self.stdout.write(f"DEBUG SAVE [{external_id}] WKT OUTPUT: {coordinates}")
                        return coordinates
                if debug_coords and self.processed_count < 10:
                    external_id = record.get('external_id', 'unknown')
                    self.stdout.write(f"DEBUG SAVE [{external_id}] WKT OUTPUT: NULL (WKT string invalid)")
                return NULL_TOKEN
            except (ValueError, TypeError):
                if debug_coords and self.processed_count < 10:
                    external_id = record.get('external_id', 'unknown')
                    self.stdout.write(f"DEBUG SAVE [{external_id}] WKT OUTPUT: NULL (WKT parse error)")
                return NULL_TOKEN

        # Invalid or unexpected coordinate format
        if debug_coords and self.processed_count < 10:
            external_id = record.get('external_id', 'unknown')
            self.stdout.write(f"DEBUG SAVE [{external_id}] WKT OUTPUT: NULL (unexpected format)")
        return NULL_TOKEN

    def _save_batch_with_copy(self, batch: List[Dict], options: Dict):
        """Save batch using PostgreSQL COPY with CSV format and robust error handling."""
        if not batch:
            return
        
        try:
            from django.db import connection
            import io
            import csv
            from datetime import datetime
            import dateutil.parser
            
            # Verify table exists before attempting operations
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT EXISTS (
                        SELECT FROM information_schema.tables 
                        WHERE table_schema = 'public' 
                        AND table_name = 'datasets_globalgazetteer'
                    )
                """)
                if not cursor.fetchone()[0]:
                    raise CommandError(
                        "Table 'datasets_globalgazetteer' does not exist. "
                        "Please run migrations: python manage.py migrate datasets"
                    )
            
            # Verify table structure before COPY operation
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT column_name, data_type 
                    FROM information_schema.columns 
                    WHERE table_name = 'datasets_globalgazetteer' 
                    ORDER BY ordinal_position
                """)
                table_columns = [(row[0], row[1]) for row in cursor.fetchall()]
                
                expected_columns = [
                    'id', 'name', 'name_lower', 'display_name', 'place_type', 'place_class', 
                    'coordinates', 'bbox_west', 'bbox_south', 'bbox_east', 'bbox_north', 
                    'buffer_km', 'importance', 'population', 'geohash', 'postcode_area', 
                    'admin_level', 'country', 'region', 'county', 'local_authority', 
                    'country_code', 'country_name', 'admin_level_1', 'admin_level_2', 
                    'admin_level_3', 'alternate_names', 'alternate_names_text', 'language_codes', 'data_source_id', 
                    'external_id', 'confidence_score', 'feature_class', 'feature_code', 
                    'search_tier', 'elevation', 'timezone', 'modification_date', 'created_at', 
                    'updated_at', 'last_verified', 'is_active'
                ]
                
                actual_columns = [col[0] for col in table_columns]
                missing_columns = set(expected_columns) - set(actual_columns)
                if missing_columns:
                    raise RuntimeError(f"Missing table columns: {missing_columns}")
            
            # Create CSV data in memory.
            # Use QUOTE_MINIMAL and an explicit NULL token ("\\N") so we control
            # which fields become SQL NULL vs empty strings.
            output = io.StringIO()
            writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)
            
            import uuid as _uuid

            def to_uuid_str(value, default_value=None):
                """Return a canonical UUID string or default_value if invalid/missing."""
                try:
                    if value is None or (isinstance(value, str) and not value.strip()):
                        return default_value
                    if isinstance(value, _uuid.UUID):
                        return str(value)
                    # accept strings
                    return str(_uuid.UUID(str(value)))
                except Exception:
                    return default_value

            for record in batch:
                # Enhanced date parsing with dateutil fallback
                mod_date = record.get('modification_date')
                if mod_date:
                    try:
                        if isinstance(mod_date, str):
                            # Try built-in parser first
                            try:
                                parsed_date = datetime.fromisoformat(mod_date.replace('Z', '+00:00'))
                            except (ValueError, AttributeError):
                                # Fallback to dateutil parser for more flexible parsing
                                parsed_date = dateutil.parser.parse(mod_date)
                            mod_date = parsed_date.strftime('%Y-%m-%d')
                    except (ValueError, AttributeError, TypeError):
                        mod_date = None
                else:
                    mod_date = None
                
                # Ensure JSON fields are properly formatted with type casting
                def safe_json_dumps(value):
                    """Safely serialize to JSON with type validation."""
                    if value is None:
                        return json.dumps([])
                    if isinstance(value, (list, dict)):
                        return json.dumps(value)
                    if isinstance(value, str):
                        try:
                            # Try to parse as JSON first in case it's already serialized
                            parsed = json.loads(value)
                            return json.dumps(parsed)
                        except (json.JSONDecodeError, TypeError):
                            # Treat as single string value
                            return json.dumps([value] if value.strip() else [])
                    return json.dumps([str(value)] if str(value).strip() else [])
                
                # Generate alternate_names_text from alternate_names
                alternate_names_list = record.get('alternate_names', [])
                if isinstance(alternate_names_list, list):
                    alternate_names_text = ' '.join(str(name) for name in alternate_names_list if name).lower()
                else:
                    alternate_names_text = ''
                
                NULL_TOKEN = '\\N'

                # Helper casters that emit the explicit NULL token for invalid/empty values
                def to_float(v):
                    try:
                        if v is None:
                            return NULL_TOKEN
                        if isinstance(v, str) and v.strip() == '':
                            return NULL_TOKEN
                        return float(v)
                    except (ValueError, TypeError):
                        return NULL_TOKEN

                def to_int(v):
                    try:
                        if v is None:
                            return NULL_TOKEN
                        if isinstance(v, str) and v.strip() == '':
                            return NULL_TOKEN
                        return int(v)
                    except (ValueError, TypeError):
                        return NULL_TOKEN

                def to_text(v, fallback=''):
                    # For NOT NULL text columns where empty string is acceptable,
                    # return a non-null string (empty string is fine since NULL token is \N).
                    if v is None:
                        return fallback
                    if isinstance(v, str):
                        return v
                    return str(v)

                # Prepare row data with enhanced validation and type safety
                # Resolve stable data_source_id for this import; default to the command's data_source
                dsid = to_uuid_str(record.get('data_source_id'), default_value=str(self.data_source_id))

                row_values = [
                    to_text(record.get('name', '') or 'unknown'),
                    to_text(record.get('name_lower', '') or (record.get('name', '') or 'unknown').lower()),
                    to_text(record.get('display_name', '') or (record.get('name', '') or 'unknown')),
                    to_text(record.get('place_type', 'other') or 'other'),
                    to_text(record.get('place_class', '') or 'other'),
                    self._create_coordinate_point_wkt(record),
                    to_float(record.get('bbox_west')),
                    to_float(record.get('bbox_south')),
                    to_float(record.get('bbox_east')),
                    to_float(record.get('bbox_north')),
                    # Defaults applied if invalid
                    (lambda x: x if x != NULL_TOKEN else 10.0)(to_float(record.get('buffer_km'))),
                    (lambda x: x if x != NULL_TOKEN else 0.5)(to_float(record.get('importance'))),
                    to_int(record.get('population')),
                    to_text(record.get('geohash', '') or ''),
                    to_text(record.get('postcode_area', '') or ''),
                    to_int(record.get('admin_level')),
                    to_text(record.get('country', 'United Kingdom') or 'United Kingdom'),
                    to_text(record.get('region', '') or ''),
                    to_text(record.get('county', '') or ''),
                    to_text(record.get('local_authority', '') or ''),
                    record.get('country_code', '') or NULL_TOKEN,
                    record.get('country_name', '') or NULL_TOKEN,
                    record.get('admin_level_1', '') or NULL_TOKEN,
                    record.get('admin_level_2', '') or NULL_TOKEN,
                    record.get('admin_level_3', '') or NULL_TOKEN,
                    safe_json_dumps(record.get('alternate_names')),
                    to_text(alternate_names_text or ''),
                    safe_json_dumps(record.get('language_codes')),
                    dsid,
                    record.get('external_id', '') or '',
                    to_float(record.get('confidence_score')),
                    record.get('feature_class', '') or '',
                    record.get('feature_code', '') or '',
                    (lambda x: x if x != NULL_TOKEN else 3)(to_int(record.get('search_tier'))),
                    to_int(record.get('elevation')),
                    to_text(record.get('timezone', '') or ''),
                    (mod_date if mod_date else NULL_TOKEN),  # Normalized modification_date
                    timezone.now().isoformat(),  # created_at
                    timezone.now().isoformat(),  # updated_at
                    (record.get('last_verified') if record.get('last_verified') else NULL_TOKEN),
                    record.get('is_active', True)
                ]
                
                writer.writerow(row_values)
            
            # Get CSV data
            csv_data = output.getvalue()
            output.close()
            
            # Use COPY command with CSV format and proper quoting
            with connection.cursor() as cursor:
                # Apply statement timeout to avoid silent stalls
                try:
                    timeout_s = int(options.get('copy_timeout_seconds', 180) or 180)
                    cursor.execute(f"SET LOCAL statement_timeout = '{timeout_s}s'")
                except Exception:
                    pass
                # Create temporary table for UPSERT operation
                cursor.execute("""
                    CREATE TEMPORARY TABLE temp_globalgazetteer (
                        name VARCHAR(255),
                        name_lower VARCHAR(255),
                        display_name VARCHAR(255),
                        place_type VARCHAR(100),
                        place_class VARCHAR(100),
                        coordinates geometry(Point, 4326),
                        bbox_west DOUBLE PRECISION,
                        bbox_south DOUBLE PRECISION,
                        bbox_east DOUBLE PRECISION,
                        bbox_north DOUBLE PRECISION,
                        buffer_km DOUBLE PRECISION,
                        importance DOUBLE PRECISION,
                        population BIGINT,
                        geohash VARCHAR(32),
                        postcode_area VARCHAR(20),
                        admin_level INTEGER,
                        country VARCHAR(100),
                        region VARCHAR(100),
                        county VARCHAR(100),
                        local_authority VARCHAR(100),
                        country_code VARCHAR(2),
                        country_name VARCHAR(100),
                        admin_level_1 VARCHAR(100),
                        admin_level_2 VARCHAR(100),
                        admin_level_3 VARCHAR(100),
                        alternate_names JSONB,
                        alternate_names_text TEXT,
                        language_codes JSONB,
                        data_source_id UUID,
                        external_id VARCHAR(50),
                        confidence_score DOUBLE PRECISION,
                        feature_class VARCHAR(10),
                        feature_code VARCHAR(10),
                        search_tier INTEGER,
                        elevation INTEGER,
                        timezone VARCHAR(100),
                        modification_date TIMESTAMP WITH TIME ZONE,
                        created_at TIMESTAMP WITH TIME ZONE,
                        updated_at TIMESTAMP WITH TIME ZONE,
                        last_verified TIMESTAMP WITH TIME ZONE,
                        is_active BOOLEAN
                    )
                """)

                # Copy data to temporary table
                cursor.copy_expert(
                    """
                    COPY temp_globalgazetteer (
                        name, name_lower, display_name, place_type, place_class, coordinates,
                        bbox_west, bbox_south, bbox_east, bbox_north, buffer_km, importance,
                        population, geohash, postcode_area, admin_level, country, region,
                        county, local_authority, country_code, country_name, admin_level_1,
                        admin_level_2, admin_level_3, alternate_names, alternate_names_text, language_codes,
                        data_source_id, external_id, confidence_score, feature_class,
                        feature_code, search_tier, elevation, timezone, modification_date,
                        created_at, updated_at, last_verified, is_active
                    ) FROM STDIN WITH (FORMAT CSV, NULL '\\N')
                    """,
                    io.StringIO(csv_data)
                )

                # Perform UPSERT from temporary table (matching the WHERE clause in constraint)
                cursor.execute("""
                    INSERT INTO datasets_globalgazetteer (
                        name, name_lower, display_name, place_type, place_class, coordinates,
                        bbox_west, bbox_south, bbox_east, bbox_north, buffer_km, importance,
                        population, geohash, postcode_area, admin_level, country, region,
                        county, local_authority, country_code, country_name, admin_level_1,
                        admin_level_2, admin_level_3, alternate_names, alternate_names_text, language_codes,
                        data_source_id, external_id, confidence_score, feature_class,
                        feature_code, search_tier, elevation, timezone, modification_date,
                        created_at, updated_at, last_verified, is_active
                    )
                    SELECT
                        name, name_lower, display_name, place_type, place_class, coordinates,
                        bbox_west, bbox_south, bbox_east, bbox_north, buffer_km, importance,
                        population, geohash, postcode_area, admin_level, country, region,
                        county, local_authority, country_code, country_name, admin_level_1,
                        admin_level_2, admin_level_3, alternate_names, alternate_names_text, language_codes,
                        data_source_id, external_id, confidence_score, feature_class,
                        feature_code, search_tier, elevation, timezone, modification_date,
                        created_at, updated_at, last_verified, is_active
                    FROM temp_globalgazetteer
                    WHERE external_id IS NOT NULL AND data_source_id IS NOT NULL
                    ON CONFLICT (external_id, data_source_id) WHERE external_id IS NOT NULL AND data_source_id IS NOT NULL DO UPDATE SET
                        name = EXCLUDED.name,
                        name_lower = EXCLUDED.name_lower,
                        display_name = EXCLUDED.display_name,
                        place_type = EXCLUDED.place_type,
                        place_class = EXCLUDED.place_class,
                        coordinates = EXCLUDED.coordinates,
                        bbox_west = EXCLUDED.bbox_west,
                        bbox_south = EXCLUDED.bbox_south,
                        bbox_east = EXCLUDED.bbox_east,
                        bbox_north = EXCLUDED.bbox_north,
                        buffer_km = EXCLUDED.buffer_km,
                        importance = EXCLUDED.importance,
                        population = EXCLUDED.population,
                        geohash = EXCLUDED.geohash,
                        postcode_area = EXCLUDED.postcode_area,
                        admin_level = EXCLUDED.admin_level,
                        country = EXCLUDED.country,
                        region = EXCLUDED.region,
                        county = EXCLUDED.county,
                        local_authority = EXCLUDED.local_authority,
                        country_code = EXCLUDED.country_code,
                        country_name = EXCLUDED.country_name,
                        admin_level_1 = EXCLUDED.admin_level_1,
                        admin_level_2 = EXCLUDED.admin_level_2,
                        admin_level_3 = EXCLUDED.admin_level_3,
                        alternate_names = EXCLUDED.alternate_names,
                        alternate_names_text = EXCLUDED.alternate_names_text,
                        language_codes = EXCLUDED.language_codes,
                        confidence_score = EXCLUDED.confidence_score,
                        feature_class = EXCLUDED.feature_class,
                        feature_code = EXCLUDED.feature_code,
                        search_tier = EXCLUDED.search_tier,
                        elevation = EXCLUDED.elevation,
                        timezone = EXCLUDED.timezone,
                        modification_date = EXCLUDED.modification_date,
                        updated_at = EXCLUDED.updated_at,
                        last_verified = EXCLUDED.last_verified,
                        is_active = EXCLUDED.is_active
                """)

                # Drop temporary table
                cursor.execute("DROP TABLE temp_globalgazetteer")
                
        except Exception as e:
            import logging, sys
            logger = logging.getLogger('globalgazetteer.copy')
            # Include driver-provided details if available
            details = []
            for attr in ('pgerror', 'pgcode', 'diag'):
                val = getattr(e, attr, None)
                if val:
                    details.append(f"{attr}={val}")
            error_msg = f"COPY operation failed: {e} {'; '.join(details)}".strip()
            self.stdout.write(self.style.ERROR(error_msg))
            logger.exception(error_msg)
            try:
                sys.stdout.flush()
            except Exception:
                pass
            
            # Optionally abort immediately to surface the error
            if options.get('copy_strict', True):
                raise CommandError(error_msg)
            
            # Otherwise, continue with fallback but ensure error is logged
            self.stdout.write("Falling back to alternative save method...")
            self._save_batch_to_database(batch, logger)

    def _verify_batch_saved(self, batch_size, external_ids):
        """Verify that records were actually saved to database."""
        if not external_ids:
            return 0
        
        saved_count = GlobalGazetteer.objects.filter(
            external_id__in=external_ids[:10]  # Check sample
        ).count()
        
        if saved_count == 0:
            raise CommandError(
                f"Failed to save batch: No records found in database after insert. "
                f"Expected at least some of {len(external_ids)} records. "
                f"Check database logs for errors."
            )
        
        return saved_count
    
    def _save_checkpoint(self, geonameid: str):
        """Save checkpoint with current geonameid for resumability."""
        if self.harvest_job and geonameid:
            if not self.harvest_job.harvest_config:
                self.harvest_job.harvest_config = {}
            self.harvest_job.harvest_config['last_processed_geonameid'] = geonameid
            self.harvest_job.save(update_fields=['harvest_config', 'updated_at'])
            
            # Also save enhanced checkpoint to persistent logs
            self._save_checkpoint_enhanced(geonameid)
    
    def _process_globalgazetteer_data(self, file_path: str, options):
        """Process the Global Gazetteer data file."""
        self.stdout.write(f"Processing {file_path}...")
        
        # Log processing start
        self.logger.info(f"Starting data processing: {file_path}")
        self.logger.info(f"Batch size: {options['batch_size']}, Memory limit: {options['max_memory_mb']}MB")
        
        feature_classes = set(options['feature_classes'].split(','))
        self.logger.info(f"Feature classes filter: {feature_classes}")
        
        tier_filter = None
        if options['tier_filter']:
            tier_filter = set(int(t.strip()) for t in options['tier_filter'].split(','))
            self.logger.info(f"Tier filter: {tier_filter}")
        
        batch = []
        line_count = 0
        resume_from = options.get('resume_from') or 0
        
        # If resuming from geonameid, override line-based resume
        if self.resume_geonameid:
            resume_from = 0
            self.stdout.write(f"Scanning for resume point at geonameid: {self.resume_geonameid}")
        
        try:
            # Use enhanced Unicode handling from utils
            line_iterator = stream_globalgazetteer_file(file_path)
            
            for line_num, line in enumerate(line_iterator, 1):
                # Skip to resume point (line-based)
                if line_num < resume_from:
                    continue
                
                # Parse line
                try:
                    record = self._parse_globalgazetteer_line(line)
                    if not record:
                        continue
                    
                    # Handle geonameid-based resumption
                    if self.resume_geonameid and not self.found_resume_point:
                        if record.get('geonameid') == self.resume_geonameid:
                            self.found_resume_point = True
                            self.stdout.write(f"Found resume point at geonameid {self.resume_geonameid} (line {line_num})")
                        else:
                            continue  # Skip until we find the resume point
                    
                    # Apply feature class filter
                    if record.get('feature_class') not in feature_classes:
                        continue
                    
                    # Apply tier filter if specified
                    if tier_filter:
                        from datasets.utils.globalgazetteer_utils import get_search_tier
                        population_str = record.get('population', '0')
                        try:
                            population = int(population_str) if population_str and population_str.isdigit() else None
                        except (ValueError, TypeError):
                            population = None
                        
                        tier = get_search_tier(
                            record.get('feature_class', ''),
                            record.get('feature_code', ''),
                            population
                        )
                        if tier not in tier_filter:
                            continue
                    
                    batch.append(record)
                    line_count += 1

                    # Check max_records limit for debugging
                    if self.max_records and self.processed_count >= self.max_records:
                        if self.debug_coordinates:
                            self.stdout.write(f"DEBUG: Reached max_records limit ({self.max_records}), stopping import")
                        break

                    # Process batch when full
                    if len(batch) >= options['batch_size']:
                        try:
                            # Increment batch counter prior to processing
                            self.batch_index += 1
                            self._process_batch(batch, options)
                            
                            # Store checkpoint in harvest job every 10 batches
                            if len(batch) > 0 and line_count % (options['batch_size'] * 10) == 0:
                                self._save_checkpoint(batch[-1].get('geonameid'))
                            
                        except Exception as batch_error:
                            self.stdout.write(self.style.ERROR(f"Batch processing failed at line {line_count}: {batch_error}"))
                            self.error_count += len(batch)
                            
                            # If it's a critical error (database connection, etc.), re-raise
                            if 'connection' in str(batch_error).lower() or 'database' in str(batch_error).lower():
                                raise
                        
                        batch = []
                        
                        # Memory management
                        if line_count % 50000 == 0:
                            memory_usage = psutil.Process().memory_info().rss / 1024 / 1024
                            if memory_usage > options['max_memory_mb']:
                                self.stdout.write(f"Memory usage: {memory_usage:.1f}MB, collecting garbage...")
                                gc.collect()
                        
                        # Progress reporting
                        if line_count % options['progress_interval'] == 0:
                            elapsed = timezone.now() - self.start_time
                            rate = line_count / elapsed.total_seconds() if elapsed.total_seconds() > 0 else 0
                            eta = timedelta(seconds=(11000000 - line_count) / rate) if rate > 0 else None
                            
                            self.stdout.write(
                                f"Processed: {line_count:,} records, "
                                f"Rate: {rate:.0f}/sec, "
                                f"ETA: {eta}"
                            )
                            
                            # Update harvest job
                            if self.harvest_job:
                                self.harvest_job.processed_records = self.processed_count
                                self.harvest_job.save(update_fields=['processed_records', 'updated_at'])
                    
                except Exception as e:
                    self.error_count += 1
                    if self.error_count % 1000 == 0:
                        self.stdout.write(f"Errors encountered: {self.error_count}")
                    continue
            
            # Process remaining batch
            if batch:
                self.batch_index += 1
                self._process_batch(batch, options)
                
        except Exception as e:
            raise CommandError(f"Error processing file: {e}")
    
    def _parse_globalgazetteer_line(self, line: str) -> Optional[Dict]:
        """Parse a single line from global gazetteer file with Unicode handling."""
        try:
            import unicodedata
            import re

            # Normalize Unicode characters first
            try:
                line = unicodedata.normalize('NFKC', line)
            except Exception:
                pass  # Continue with original line if normalization fails

            # Clean up problematic characters that might cause parsing issues
            line = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x84\x86-\x9f]', '', line)

            fields = line.strip().split('\t')
            if len(fields) < 19:
                return None

            # Parse alternate names with Unicode safety
            alternate_names = []
            if fields[3]:
                try:
                    raw_names = fields[3].split(',')
                    for name in raw_names:
                        clean_name = name.strip()
                        if clean_name:
                            # Additional Unicode cleanup for place names
                            try:
                                clean_name = unicodedata.normalize('NFKC', clean_name)
                                # Remove control characters but preserve valid Unicode
                                clean_name = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', clean_name)
                            except Exception:
                                pass  # Use original name if cleanup fails

                            if clean_name:  # Only add non-empty names
                                alternate_names.append(clean_name)
                except Exception:
                    # If alternate names parsing fails, continue without them
                    alternate_names = []

            # Clean main name fields
            name = fields[1]
            asciiname = fields[2]

            try:
                name = unicodedata.normalize('NFKC', name)
                name = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', name)
            except Exception:
                pass

            try:
                asciiname = unicodedata.normalize('NFKC', asciiname)
                asciiname = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', asciiname)
            except Exception:
                pass

            # DEBUG COORDINATE PARSING: Log coordinate extraction
            debug_coords = getattr(self, 'debug_coordinates', False)
            if debug_coords and self.processed_count < 10:  # Debug first 10 records
                self.stdout.write(f"DEBUG PARSE [{fields[0]}] RAW: fields[4]='{fields[4]}', fields[5]='{fields[5]}'")

            parsed_record = {
                'geonameid': fields[0],
                'name': name,
                'asciiname': asciiname,
                'alternate_names': alternate_names,
                'latitude': fields[4],
                'longitude': fields[5],
                'feature_class': fields[6],
                'feature_code': fields[7],
                'country_code': fields[8],
                'cc2': fields[9],
                'admin1_code': fields[10],
                'admin2_code': fields[11],
                'admin3_code': fields[12],
                'admin4_code': fields[13],
                'population': fields[14],
                'elevation': fields[15] if fields[15] else None,
                'dem': fields[16],
                'timezone': fields[17],
                'modification_date': fields[18]
            }

            # DEBUG COORDINATE PARSING: Log parsed coordinates
            if debug_coords and self.processed_count < 10:
                self.stdout.write(f"DEBUG PARSE [{fields[0]}] PARSED: lat='{parsed_record['latitude']}', lon='{parsed_record['longitude']}'")

            return parsed_record

        except (IndexError, ValueError, UnicodeError) as e:
            # Log Unicode/encoding errors for monitoring
            if hasattr(self, 'error_count'):
                self.error_count += 1
            return None
        except Exception:
            return None
    
    def _process_batch(self, batch: List[Dict], options):
        """Process a batch of global gazetteer records with savepoint-based transaction control."""
        if not batch:
            return
        
        # Extract geonameid range for audit logging
        geonameids = [record.get('geonameid') for record in batch 
                      if record.get('geonameid') and record.get('geonameid') != '']
        # Filter out any None values and convert to integers for proper comparison
        valid_geonameids = []
        for gid in geonameids:
            try:
                valid_geonameids.append(int(gid))
            except (ValueError, TypeError):
                continue
        geonameid_range = f"{min(valid_geonameids)}-{max(valid_geonameids)}" if valid_geonameids else "unknown"
        
        import logging
        logger = logging.getLogger('globalgazetteer.batch')
        logger.info(f"Processing batch with geonameid range: {geonameid_range} ({len(batch)} records)")
        
        # Use database transaction with savepoint for atomicity
        try:
            with transaction.atomic():
                # Create savepoint for this batch
                savepoint_name = f"batch_{geonameid_range.replace('-', '_')}"
                
                # Optional fast commit to reduce fsync cost per batch
                if options.get('fast_commit'):
                    try:
                        with connection.cursor() as _cur:
                            _cur.execute("SET LOCAL synchronous_commit = OFF")
                    except Exception:
                        pass
                # Apply safety timeouts for the entire batch to avoid stalls
                try:
                    stmt_to = int(options.get('db_statement_timeout_seconds', 180) or 180)
                    lock_to = int(options.get('db_lock_timeout_seconds', 15) or 15)
                    idle_to = int(options.get('db_idle_tx_timeout_seconds', 300) or 300)
                    with connection.cursor() as _cur:
                        _cur.execute(f"SET LOCAL statement_timeout = '{stmt_to}s'")
                        _cur.execute(f"SET LOCAL lock_timeout = '{lock_to}s'")
                        _cur.execute(f"SET LOCAL idle_in_transaction_session_timeout = '{idle_to}s'")
                except Exception:
                    pass
                
                # Map to gazetteer format
                mapped_batch = []
                # Mapping phase heartbeat
                last_map_log = timezone.now()
                for idx, record in enumerate(batch, 1):
                    mapped = map_globalgazetteer_to_gazetteer(record, command_instance=self)
                    if mapped:
                        # Add DataSource integration
                        mapped['data_source_id'] = self.data_source_id
                        mapped_batch.append(mapped)
                        
                        # Track coordinate statistics
                        if mapped.get('coordinates'):
                            self.records_with_coords += 1
                        else:
                            self.records_without_coords += 1
                    # Heartbeat every 1000 records during mapping to avoid silent stalls
                    if idx % 1000 == 0:
                        now = timezone.now()
                        if (now - last_map_log).total_seconds() >= 5:
                            self.stdout.write(f"Mapping progress: {idx}/{len(batch)} in current batch {geonameid_range}")
                            last_map_log = now
                
                if not mapped_batch:
                    return
                
                # Validate and clean
                t0 = time.time()
                cleaned_batch = validate_and_clean_batch(mapped_batch)
                self.logger.info(f"Validation/cleaning completed in {time.time()-t0:.2f}s for {len(mapped_batch)} records -> {len(cleaned_batch)} valid")
                if not cleaned_batch:
                    return
                
                # Memory-optimized duplicate detection
                basic_duplicates = self._check_batch_duplicates(cleaned_batch)
                
                # Advanced proximity/name-based deduplication (interval-gated and skippable)
                dedup_interval = int(options.get('proximity_dedup_interval', 0) or 0)
                run_advanced_dedup = True
                if dedup_interval and dedup_interval > 0:
                    run_advanced_dedup = (self.batch_index % dedup_interval == 0)

                if options.get('skip_proximity_dedup'):
                    all_duplicates = basic_duplicates
                    if basic_duplicates:
                        self.stdout.write(f"Basic dedup found {len(basic_duplicates)} duplicates (proximity dedup skipped)")
                else:
                    # Only run advanced dedup for priority features (populated/admin or tier 1-2)
                    if run_advanced_dedup and self._batch_has_priority_features(cleaned_batch):
                        try:
                            # Provide timeout and cap to avoid long stalls, and pass a logger for heartbeat
                            import logging
                            dedup_logger = logging.getLogger('globalgazetteer.dedup')
                            t_dedup = time.time()
                            advanced_duplicates = find_potential_globalgazetteer_duplicates(
                                cleaned_batch,
                                basic_duplicates,
                                timeout_seconds=int(options.get('dedup_timeout_seconds', 90) or 90),
                                proximity_cap_override=int(options.get('dedup_proximity_cap', 500) or 500),
                                progress_logger=dedup_logger,
                            )
                            self.logger.info(f"Advanced dedup completed in {time.time()-t_dedup:.2f}s, found {len(advanced_duplicates)} additional duplicates")
                            all_duplicates = basic_duplicates.union(advanced_duplicates)
                            
                            # Log advanced dedup decisions for audit
                            advanced_only = advanced_duplicates - basic_duplicates
                            if advanced_only:
                                self.stdout.write(
                                    f"Advanced dedup found {len(advanced_only)} additional duplicates: "
                                    f"{', '.join(list(advanced_only)[:5])}{'...' if len(advanced_only) > 5 else ''}"
                                )
                        except Exception as e:
                            self.stdout.write(self.style.WARNING(f"Advanced dedup failed: {e}"))
                            all_duplicates = basic_duplicates
                    else:
                        all_duplicates = basic_duplicates
                
                self.duplicate_count += len(all_duplicates)
                
                # Process all records (don't skip duplicates - we'll use UPSERT)
                final_batch = cleaned_batch
                
                # Save to database within transaction using savepoint strategy
                if final_batch and not options['dry_run']:
                    self._save_batch_with_savepoints(final_batch, geonameid_range, options)
                
                # Update counters only after successful transaction
                self.processed_count += len(final_batch)
                
                # Removed expensive table-wide count checks; verification now handled in save strategy
                
        except Exception as e:
            # Transaction automatically rolls back on exception
            logger.error(f"Error processing batch {geonameid_range} (rolled back): {e}")
            self.stdout.write(self.style.ERROR(f"Error processing batch {geonameid_range} (rolled back): {e}"))
            self.error_count += len(batch)
            
            # Optional: Add retry logic for transient errors
            if 'connection' in str(e).lower() or 'timeout' in str(e).lower():
                self.stdout.write(self.style.WARNING("Detected potential transient error - batch will be retried on resume"))
            
            # Re-raise critical errors that should stop processing
            if 'out of memory' in str(e).lower() or 'disk full' in str(e).lower():
                raise

    def _save_batch_with_savepoints(self, batch: List[Dict], geonameid_range: str, options):
        """Save batch using savepoint-based transaction control with strategy fallback."""
        import logging
        from django.db import connection, transaction
        
        logger = logging.getLogger('globalgazetteer.batch')
        
        # Define save strategies in order of preference
        strategies = [
            ('COPY', self._strategy_copy),
            ('UNNEST', self._strategy_unnest),
            ('execute_values', self._strategy_execute_values),  
            ('bulk_create', self._strategy_bulk_create)
        ]
        
        if not options.get('use_copy', True):
            # Skip COPY if disabled
            strategies = strategies[1:]
        
        # Determine whether to verify this batch via sampling
        verify_every_n = int(options.get('verify_every_n_batches', 0) or 0)
        should_verify = verify_every_n > 0 and (self.batch_index % verify_every_n == 0)
        had_fallback = False
        
        # Prepare external_id sampling list
        batch_external_ids = [r.get('external_id') for r in batch if r.get('external_id')]
        
        for strategy_name, strategy_func in strategies:
            savepoint_name = f"batch_{geonameid_range.replace('-', '_')}_{strategy_name.lower()}"
            
            try:
                # Create savepoint
                with connection.cursor() as cursor:
                    cursor.execute(f"SAVEPOINT {savepoint_name}")
                
                logger.info(f"Trying {strategy_name} strategy for batch {geonameid_range}")
                
                # Attempt save with current strategy
                strategy_func(batch, options)
                
                # Optional lightweight verification
                if not options.get('dry_run') and (should_verify or had_fallback):
                    try:
                        verified = self._verify_batch_saved(len(batch_external_ids), batch_external_ids)
                        logger.info(f"Verified batch via sampling: {verified} records found from sample")
                    except Exception as verr:
                        logger.warning(f"Verification by sampling failed: {verr}")
                
                # Release savepoint on success
                with connection.cursor() as cursor:
                    cursor.execute(f"RELEASE SAVEPOINT {savepoint_name}")
                
                logger.info(f"Successfully saved batch {geonameid_range} using {strategy_name}")
                return
                
            except Exception as e:
                # Rollback to savepoint and try next strategy
                logger.warning(f"{strategy_name} strategy failed for batch {geonameid_range}: {e}")
                had_fallback = True
                
                # If COPY failed and strict mode is on, abort instead of falling back silently
                if strategy_name == 'COPY' and options.get('copy_strict', True):
                    logger.error("COPY failed with strict mode; aborting without fallback")
                    raise

                try:
                    with connection.cursor() as cursor:
                        cursor.execute(f"ROLLBACK TO SAVEPOINT {savepoint_name}")
                        cursor.execute(f"RELEASE SAVEPOINT {savepoint_name}")
                except Exception as rollback_error:
                    logger.error(f"Failed to rollback savepoint {savepoint_name}: {rollback_error}")
                
                # Continue to next strategy
                continue
        
        # All strategies failed
        logger.error(f"All save strategies failed for batch {geonameid_range}")
        raise RuntimeError(f"Failed to save batch {geonameid_range} with any strategy")
    
    def _strategy_copy(self, batch: List[Dict], options: Dict):
        """Save using PostgreSQL COPY strategy."""
        if options.get('dry_run'):
            import logging
            logger = logging.getLogger('globalgazetteer.batch')
            logger.info(f"DRY-RUN: Would save {len(batch)} records using PostgreSQL COPY strategy")
            # Validate data structure but don't save
            self._validate_batch_for_copy(batch)
        else:
            self._save_batch_with_copy(batch, options)
    
    def _strategy_execute_values(self, batch: List[Dict], options: Dict):
        """Save using psycopg2.extras.execute_values strategy."""
        import logging
        logger = logging.getLogger('globalgazetteer.batch')
        
        if options.get('dry_run'):
            logger.info(f"DRY-RUN: Would save {len(batch)} records using execute_values strategy")
            # Validate data structure but don't save
            self._validate_batch_for_execute_values(batch)
        else:
            self._save_batch_to_database(batch, logger)

    def _strategy_unnest(self, batch: List[Dict], options: Dict):
        """Save using UNNEST arrays to reduce planning overhead (faster than VALUES)."""
        import logging
        logger = logging.getLogger('globalgazetteer.batch')

        if options.get('dry_run'):
            logger.info(f"DRY-RUN: Would save {len(batch)} records using UNNEST strategy")
            # Reuse execute_values validation as it checks shapes and coordinate sanity
            self._validate_batch_for_execute_values(batch)
        else:
            self._save_batch_with_unnest(batch, logger)

    def _strategy_bulk_create(self, batch: List[Dict], options: Dict):
        """Save using Django bulk_create strategy as final fallback."""
        import logging
        logger = logging.getLogger('globalgazetteer.batch')
        
        is_dry_run = options.get('dry_run', False)
        if is_dry_run:
            logger.info(f"DRY-RUN: Would save {len(batch)} records using bulk_create strategy")
        
        # Convert to Django model instances
        instances = []
        for record in batch:
            try:
                # Handle coordinates
                lon = float(record.get('longitude', 0))
                lat = float(record.get('latitude', 0))
                
                if lon == 0 and lat == 0:
                    continue
                
                if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                    continue
                
                from django.contrib.gis.geos import Point
                coordinates = Point(lon, lat, srid=4326)
                
                # Parse modification date
                mod_date = record.get('modification_date')
                if mod_date and isinstance(mod_date, str):
                    from datetime import datetime
                    try:
                        mod_date = datetime.fromisoformat(mod_date.replace('Z', '+00:00')).date()
                    except (ValueError, AttributeError):
                        mod_date = None
                
                # Generate alternate_names_text from alternate_names  
                alternate_names_list = record.get('alternate_names', [])
                if isinstance(alternate_names_list, list):
                    alternate_names_text = ' '.join(str(name) for name in alternate_names_list if name).lower()
                else:
                    alternate_names_text = ''
                
                instance = GlobalGazetteer(
                    name=record.get('name', '')[:255],
                    name_lower=record.get('name_lower', '')[:255],
                    display_name=record.get('display_name', '')[:500],
                    place_type=record.get('place_type', 'other')[:100],
                    place_class=record.get('place_class', '')[:100],
                    coordinates=coordinates,
                    bbox_west=record.get('bbox_west'),
                    bbox_south=record.get('bbox_south'),
                    bbox_east=record.get('bbox_east'),
                    bbox_north=record.get('bbox_north'),
                    buffer_km=record.get('buffer_km', 10.0),
                    importance=record.get('importance', 0.5),
                    population=record.get('population'),
                    geohash=record.get('geohash', '')[:50],
                    postcode_area=record.get('postcode_area', '')[:20],
                    admin_level=record.get('admin_level'),
                    country=record.get('country', 'United Kingdom')[:100],
                    region=record.get('region', '')[:100],
                    county=record.get('county', '')[:100],
                    local_authority=record.get('local_authority', '')[:100],
                    country_code=record.get('country_code', '')[:3],
                    country_name=record.get('country_name', '')[:100],
                    admin_level_1=record.get('admin_level_1', '')[:100],
                    admin_level_2=record.get('admin_level_2', '')[:100],
                    admin_level_3=record.get('admin_level_3', '')[:100],
                    alternate_names=record.get('alternate_names', []),
                    alternate_names_text=alternate_names_text,
                    language_codes=record.get('language_codes', []),
                    data_source_id=record.get('data_source_id'),
                    external_id=record.get('external_id', '')[:100],
                    confidence_score=record.get('confidence_score'),
                    feature_class=record.get('feature_class', '')[:10],
                    feature_code=record.get('feature_code', '')[:10],
                    search_tier=record.get('search_tier', 3),
                    elevation=record.get('elevation'),
                    timezone=record.get('timezone', '')[:50],
                    modification_date=mod_date,
                    last_verified=record.get('last_verified'),
                    is_active=record.get('is_active', True)
                )
                instances.append(instance)
                
            except Exception as e:
                logger.warning(f"Skipping record in bulk_create: {e}")
                continue
        
        if instances:
            if not is_dry_run:
                # Use bulk_create with ignore_conflicts for final fallback
                GlobalGazetteer.objects.bulk_create(instances, ignore_conflicts=True, batch_size=1000)
                logger.info(f"Successfully created {len(instances)} records using bulk_create")
            else:
                logger.info(f"DRY-RUN: Validated {len(instances)} records for bulk_create - would save to database")
        else:
            logger.warning("No valid instances for bulk_create")
    
    @staticmethod
    def _clean_numeric_value(value):
        """Convert empty strings to None for numeric fields to prevent COPY operation failures"""
        if value == "" or value is None:
            return None
        return value
    
    def _save_batch_to_database(self, valid_records, logger):
        """
        Save a batch of records to the database using bulk operations.
        Enhanced with proper coordinate validation and multiple fallback strategies.
        """
        if not valid_records:
            logger.warning("No valid records to save")
            return

        # First try: Use UNNEST-based upsert (lower planning cost than VALUES)
        try:
            self._save_batch_with_unnest(valid_records, logger)
            return
        except Exception as e:
            logger.warning(f"UNNEST strategy failed: {e}")

        # Second try: Use execute_values with upsert (still efficient)
        try:
            self._save_batch_with_execute_values(valid_records, logger)
            return
        except Exception as e:
            logger.warning(f"execute_values strategy failed: {e}")

        # Third try: Use bulk_create with ignore_conflicts (medium efficiency)  
        try:
            self._save_batch_with_bulk_create(valid_records, logger)
            return
        except Exception as e:
            logger.warning(f"bulk_create strategy failed: {e}")
        
        # Final fallback: Individual saves (slowest but most reliable)
        try:
            self._save_batch_individual(valid_records, logger)
            return
        except Exception as e:
            logger.error(f"All save strategies failed: {e}")
            raise
    
    def _save_batch_with_execute_values(self, valid_records, logger):
        """Save batch using psycopg2 execute_values with optimisations for write-amplification and throughput."""
        try:
            from django.db import connection
            from django.contrib.gis.geos import Point
            import psycopg2.extras
            import json
            from collections import defaultdict
            import uuid as _uuid
            
            # Define explicit column list for upsert
            columns = [
                'name', 'name_lower', 'display_name', 'place_type', 'place_class', 'coordinates',
                'bbox_west', 'bbox_south', 'bbox_east', 'bbox_north', 'buffer_km', 'importance',
                'population', 'geohash', 'postcode_area', 'admin_level', 'country', 'region',
                'county', 'local_authority', 'country_code', 'country_name', 'admin_level_1',
                'admin_level_2', 'admin_level_3', 'alternate_names', 'alternate_names_text', 'language_codes',
                'data_source_id', 'external_id', 'confidence_score', 'feature_class',
                'feature_code', 'search_tier', 'elevation', 'timezone', 'modification_date',
                'created_at', 'updated_at', 'last_verified', 'is_active'
            ]
            
            # Step 1: Deduplicate records by (external_id, data_source_id) - keep newest by modification_date
            dedup_map = {}
            coordinate_errors = []
            skipped_null_keys = 0
            
            for record in valid_records:
                external_id = record.get('external_id')
                data_source_id = record.get('data_source_id')
                
                # Skip records with NULL keys as they can't participate in ON CONFLICT
                if not external_id or not data_source_id:
                    skipped_null_keys += 1
                    continue
                
                key = (external_id, data_source_id)
                
                # Keep the record with the latest modification_date (or first one if no date)
                if key not in dedup_map:
                    dedup_map[key] = record
                else:
                    existing_date = dedup_map[key].get('modification_date')
                    new_date = record.get('modification_date')
                    
                    # Replace if new record has a later modification date
                    if new_date and (not existing_date or new_date > existing_date):
                        dedup_map[key] = record
            
            if skipped_null_keys > 0:
                logger.warning(f"Skipped {skipped_null_keys} records with NULL external_id or data_source_id")
            
            logger.info(f"After deduplication: {len(dedup_map)} unique records from {len(valid_records)} input records")
            
            # Step 2: Prepare data tuples with proper coordinate handling
            data_tuples = []
            
            for record in dedup_map.values():
                try:
                    # Handle coordinates - check if we have a Point object or need to extract coordinates
                    coordinates_point = record.get('coordinates')
                    coordinates_wkt = None
                    
                    if coordinates_point is not None:
                        # We have a PostGIS Point object from mapping
                        if isinstance(coordinates_point, Point):
                            lon = coordinates_point.x
                            lat = coordinates_point.y
                            
                            # Validate coordinates
                            if not (-180 <= lon <= 180) or not (-90 <= lat <= 90):
                                raise ValueError(f"Invalid coordinates: lon={lon}, lat={lat}")
                            
                            # Create WKT format that PostgreSQL can understand
                            coordinates_wkt = f"SRID=4326;POINT({lon} {lat})"
                        else:
                            # Fallback: try to extract from other fields
                            lon = record.get('longitude') or record.get('lon')
                            lat = record.get('latitude') or record.get('lat')
                            
                            if lon is not None and lat is not None:
                                lon, lat = float(lon), float(lat)
                                if (-180 <= lon <= 180) and (-90 <= lat <= 90):
                                    coordinates_wkt = f"SRID=4326;POINT({lon} {lat})"
                                else:
                                    raise ValueError(f"Invalid coordinates: lon={lon}, lat={lat}")
                            else:
                                raise ValueError("No valid longitude/latitude found")
                    else:
                        # Try to get coordinates from direct fields
                        lon = record.get('longitude') or record.get('lon')
                        lat = record.get('latitude') or record.get('lat')
                        
                        if lon is not None and lat is not None:
                            lon, lat = float(lon), float(lat)
                            if (-180 <= lon <= 180) and (-90 <= lat <= 90):
                                coordinates_wkt = f"SRID=4326;POINT({lon} {lat})"
                            else:
                                raise ValueError(f"Invalid coordinates: lon={lon}, lat={lat}")
                                
                    # Skip records with no valid coordinates
                    if coordinates_wkt is None:
                        coordinate_errors.append({
                            'external_id': record.get('external_id'),
                            'name': record.get('name', 'unknown'),
                            'reason': 'No valid coordinates available'
                        })
                        continue
                    
                    # Generate alternate_names_text from alternate_names
                    alternate_names_list = record.get('alternate_names', [])
                    if isinstance(alternate_names_list, list):
                        alternate_names_text = ' '.join(str(name) for name in alternate_names_list if name).lower()
                    else:
                        alternate_names_text = ''
                    
                    # Ensure data_source_id is a valid UUID (fallback to this command's data_source)
                    dsid_val = record.get('data_source_id') or self.data_source_id
                    try:
                        if not isinstance(dsid_val, _uuid.UUID):
                            dsid_val = _uuid.UUID(str(dsid_val))
                    except Exception:
                        dsid_val = _uuid.UUID(str(self.data_source_id))

                    data_tuple = (
                        record.get('name', '')[:255],  # Ensure varchar limits
                        record.get('name_lower', '')[:255],
                        record.get('display_name', '')[:500],
                        record.get('place_type', 'other')[:100],
                        record.get('place_class', '')[:100],
                        coordinates_wkt,  # Use WKT format that PostgreSQL understands
                        self._clean_numeric_value(record.get('bbox_west')),
                        self._clean_numeric_value(record.get('bbox_south')),
                        self._clean_numeric_value(record.get('bbox_east')),
                        self._clean_numeric_value(record.get('bbox_north')),
                        record.get('buffer_km', 10.0),
                        record.get('importance', 0.5),
                        self._clean_numeric_value(record.get('population')),
                        record.get('geohash', '')[:50],
                        record.get('postcode_area', '')[:20],
                        self._clean_numeric_value(record.get('admin_level')),
                        record.get('country', 'United Kingdom')[:100],
                        record.get('region', '')[:100],
                        record.get('county', '')[:100],
                        record.get('local_authority', '')[:100],
                        record.get('country_code', '')[:10],
                        record.get('country_name', '')[:100],
                        record.get('admin_level_1', '')[:100],
                        record.get('admin_level_2', '')[:100],
                        record.get('admin_level_3', '')[:100],
                        json.dumps(record.get('alternate_names', [])),
                        alternate_names_text,
                        json.dumps(record.get('language_codes', [])),
                        dsid_val,
                        record.get('external_id', '')[:100],
                        self._clean_numeric_value(record.get('confidence_score')),
                        record.get('feature_class', '')[:10],
                        record.get('feature_code', '')[:10],
                        record.get('search_tier', 3),
                        self._clean_numeric_value(record.get('elevation')),
                        record.get('timezone', '')[:50],
                        record.get('modification_date'),
                        timezone.now(),
                        timezone.now(),
                        record.get('last_verified'),
                        record.get('is_active', True)
                    )
                    data_tuples.append(data_tuple)
                    
                except Exception as coord_error:
                    coordinate_errors.append({
                        'external_id': record.get('external_id'),
                        'name': record.get('name', 'unknown'),
                        'error': str(coord_error),
                        'reason': 'Coordinate processing error'
                    })
                    continue
            
            # Log coordinate errors
            if coordinate_errors:
                logger.warning(f"Skipping {len(coordinate_errors)} records with coordinate errors")
                for error in coordinate_errors[:5]:  # Log first 5 for debugging
                    logger.debug(f"Coordinate error: {error}")
            
            if not data_tuples:
                logger.warning("No valid records remaining after deduplication and coordinate validation")
                return
            
            # Step 3: Execute optimised upsert with timestamp gating
            with connection.cursor() as cursor:
                # Optimised upsert with timestamp gating to avoid no-op updates.
                # Uses geometry-safe comparison and assumes updated_at advances on content changes.
                upsert_sql = f"""
                    INSERT INTO datasets_globalgazetteer AS d ({', '.join(columns)})
                    VALUES %s
                    ON CONFLICT (external_id, data_source_id)
                    WHERE (external_id IS NOT NULL) AND (data_source_id IS NOT NULL)
                    DO UPDATE SET
                        name = EXCLUDED.name,
                        name_lower = EXCLUDED.name_lower,
                        display_name = EXCLUDED.display_name,
                        place_type = EXCLUDED.place_type,
                        place_class = EXCLUDED.place_class,
                        coordinates = EXCLUDED.coordinates,
                        bbox_west = EXCLUDED.bbox_west,
                        bbox_south = EXCLUDED.bbox_south,
                        bbox_east = EXCLUDED.bbox_east,
                        bbox_north = EXCLUDED.bbox_north,
                        buffer_km = EXCLUDED.buffer_km,
                        importance = EXCLUDED.importance,
                        population = EXCLUDED.population,
                        geohash = EXCLUDED.geohash,
                        postcode_area = EXCLUDED.postcode_area,
                        admin_level = EXCLUDED.admin_level,
                        country = EXCLUDED.country,
                        region = EXCLUDED.region,
                        county = EXCLUDED.county,
                        local_authority = EXCLUDED.local_authority,
                        country_code = EXCLUDED.country_code,
                        country_name = EXCLUDED.country_name,
                        admin_level_1 = EXCLUDED.admin_level_1,
                        admin_level_2 = EXCLUDED.admin_level_2,
                        admin_level_3 = EXCLUDED.admin_level_3,
                        alternate_names = EXCLUDED.alternate_names,
                        alternate_names_text = EXCLUDED.alternate_names_text,
                        language_codes = EXCLUDED.language_codes,
                        confidence_score = EXCLUDED.confidence_score,
                        feature_class = EXCLUDED.feature_class,
                        feature_code = EXCLUDED.feature_code,
                        search_tier = EXCLUDED.search_tier,
                        elevation = EXCLUDED.elevation,
                        timezone = EXCLUDED.timezone,
                        modification_date = EXCLUDED.modification_date,
                        updated_at = EXCLUDED.updated_at,
                        last_verified = EXCLUDED.last_verified,
                        is_active = EXCLUDED.is_active
                    WHERE
                        -- Timestamp gating: only update if incoming data is newer
                        -- This significantly reduces write amplification and index churn
                        EXCLUDED.updated_at >= d.updated_at
                        AND (
                            -- Geometry-safe change detection
                            ((d.coordinates IS NULL) <> (EXCLUDED.coordinates IS NULL))
                            OR (
                                d.coordinates IS NOT NULL AND EXCLUDED.coordinates IS NOT NULL
                                AND NOT ST_Equals(d.coordinates, EXCLUDED.coordinates)
                            )
                            OR (
                                -- Efficient row-wise comparison for scalar/JSON columns
                                ROW(
                                    d.name, d.name_lower, d.display_name, d.place_type, d.place_class,
                                    d.bbox_west, d.bbox_south, d.bbox_east, d.bbox_north, d.buffer_km,
                                    d.importance, d.population, d.geohash, d.postcode_area, d.admin_level,
                                    d.country, d.region, d.county, d.local_authority, d.country_code,
                                    d.country_name, d.admin_level_1, d.admin_level_2, d.admin_level_3,
                                    d.alternate_names, d.alternate_names_text, d.language_codes,
                                    d.confidence_score, d.feature_class, d.feature_code, d.search_tier,
                                    d.elevation, d.timezone, d.modification_date, d.last_verified, d.is_active
                                ) IS DISTINCT FROM ROW(
                                    EXCLUDED.name, EXCLUDED.name_lower, EXCLUDED.display_name, EXCLUDED.place_type, EXCLUDED.place_class,
                                    EXCLUDED.bbox_west, EXCLUDED.bbox_south, EXCLUDED.bbox_east, EXCLUDED.bbox_north, EXCLUDED.buffer_km,
                                    EXCLUDED.importance, EXCLUDED.population, EXCLUDED.geohash, EXCLUDED.postcode_area, EXCLUDED.admin_level,
                                    EXCLUDED.country, EXCLUDED.region, EXCLUDED.county, EXCLUDED.local_authority, EXCLUDED.country_code,
                                    EXCLUDED.country_name, EXCLUDED.admin_level_1, EXCLUDED.admin_level_2, EXCLUDED.admin_level_3,
                                    EXCLUDED.alternate_names, EXCLUDED.alternate_names_text, EXCLUDED.language_codes,
                                    EXCLUDED.confidence_score, EXCLUDED.feature_class, EXCLUDED.feature_code, EXCLUDED.search_tier,
                                    EXCLUDED.elevation, EXCLUDED.timezone, EXCLUDED.modification_date, EXCLUDED.last_verified, EXCLUDED.is_active
                                )
                            )
                        )
                """
                
                try:
                    # Use moderate page_size for balanced performance (recommended: 500-5000)
                    page_size = min(2000, len(data_tuples))
                    
                    # Use psycopg2's execute_values for better performance
                    psycopg2.extras.execute_values(
                        cursor, upsert_sql, data_tuples,
                        template=None, page_size=page_size
                    )
                    
                    logger.info(f"Successfully upserted {len(data_tuples)} deduplicated records using execute_values (page_size={page_size})")
                    
                except Exception as execute_error:
                    logger.error(f"execute_values failed: {execute_error}")
                    # Fallback to individual inserts with detailed error logging
                    self._fallback_individual_upserts(cursor, columns, data_tuples, logger)
                        
        except Exception as e:
            logger.error(f"Database upsert error: {e}")
            # Final fallback: try original bulk_create with ignore_conflicts
            raise
    
    def _fallback_individual_upserts(self, cursor, columns, data_tuples, logger):
        """Fallback to individual upserts with optimised logic identical to bulk upsert."""
        successful_upserts = 0
        failed_upserts = []
        
        # Use identical optimised upsert template with timestamp gating - maintains semantic consistency
        upsert_template = f"""
            INSERT INTO datasets_globalgazetteer AS d ({', '.join(columns)})
            VALUES ({', '.join(['%s'] * len(columns))})
            ON CONFLICT (external_id, data_source_id)
            WHERE (external_id IS NOT NULL) AND (data_source_id IS NOT NULL)
            DO UPDATE SET
                name = EXCLUDED.name,
                name_lower = EXCLUDED.name_lower,
                display_name = EXCLUDED.display_name,
                place_type = EXCLUDED.place_type,
                place_class = EXCLUDED.place_class,
                coordinates = EXCLUDED.coordinates,
                bbox_west = EXCLUDED.bbox_west,
                bbox_south = EXCLUDED.bbox_south,
                bbox_east = EXCLUDED.bbox_east,
                bbox_north = EXCLUDED.bbox_north,
                buffer_km = EXCLUDED.buffer_km,
                importance = EXCLUDED.importance,
                population = EXCLUDED.population,
                geohash = EXCLUDED.geohash,
                postcode_area = EXCLUDED.postcode_area,
                admin_level = EXCLUDED.admin_level,
                country = EXCLUDED.country,
                region = EXCLUDED.region,
                county = EXCLUDED.county,
                local_authority = EXCLUDED.local_authority,
                country_code = EXCLUDED.country_code,
                country_name = EXCLUDED.country_name,
                admin_level_1 = EXCLUDED.admin_level_1,
                admin_level_2 = EXCLUDED.admin_level_2,
                admin_level_3 = EXCLUDED.admin_level_3,
                alternate_names = EXCLUDED.alternate_names,
                alternate_names_text = EXCLUDED.alternate_names_text,
                language_codes = EXCLUDED.language_codes,
                confidence_score = EXCLUDED.confidence_score,
                feature_class = EXCLUDED.feature_class,
                feature_code = EXCLUDED.feature_code,
                search_tier = EXCLUDED.search_tier,
                elevation = EXCLUDED.elevation,
                timezone = EXCLUDED.timezone,
                modification_date = EXCLUDED.modification_date,
                updated_at = EXCLUDED.updated_at,
                last_verified = EXCLUDED.last_verified,
                is_active = EXCLUDED.is_active
            WHERE
                -- Identical timestamp gating and change detection to bulk upsert
                EXCLUDED.updated_at >= d.updated_at
                AND (
                    -- Geometry-safe change detection
                    ((d.coordinates IS NULL) <> (EXCLUDED.coordinates IS NULL))
                    OR (
                        d.coordinates IS NOT NULL AND EXCLUDED.coordinates IS NOT NULL
                        AND NOT ST_Equals(d.coordinates, EXCLUDED.coordinates)
                    )
                    OR (
                        -- Efficient row-wise comparison for scalar/JSON columns
                        ROW(
                            d.name, d.name_lower, d.display_name, d.place_type, d.place_class,
                            d.bbox_west, d.bbox_south, d.bbox_east, d.bbox_north, d.buffer_km,
                            d.importance, d.population, d.geohash, d.postcode_area, d.admin_level,
                            d.country, d.region, d.county, d.local_authority, d.country_code,
                            d.country_name, d.admin_level_1, d.admin_level_2, d.admin_level_3,
                            d.alternate_names, d.alternate_names_text, d.language_codes,
                            d.confidence_score, d.feature_class, d.feature_code, d.search_tier,
                            d.elevation, d.timezone, d.modification_date, d.last_verified, d.is_active
                        ) IS DISTINCT FROM ROW(
                            EXCLUDED.name, EXCLUDED.name_lower, EXCLUDED.display_name, EXCLUDED.place_type, EXCLUDED.place_class,
                            EXCLUDED.bbox_west, EXCLUDED.bbox_south, EXCLUDED.bbox_east, EXCLUDED.bbox_north, EXCLUDED.buffer_km,
                            EXCLUDED.importance, EXCLUDED.population, EXCLUDED.geohash, EXCLUDED.postcode_area, EXCLUDED.admin_level,
                            EXCLUDED.country, EXCLUDED.region, EXCLUDED.county, EXCLUDED.local_authority, EXCLUDED.country_code,
                            EXCLUDED.country_name, EXCLUDED.admin_level_1, EXCLUDED.admin_level_2, EXCLUDED.admin_level_3,
                            EXCLUDED.alternate_names, EXCLUDED.alternate_names_text, EXCLUDED.language_codes,
                            EXCLUDED.confidence_score, EXCLUDED.feature_class, EXCLUDED.feature_code, EXCLUDED.search_tier,
                            EXCLUDED.elevation, EXCLUDED.timezone, EXCLUDED.modification_date, EXCLUDED.last_verified, EXCLUDED.is_active
                        )
                    )
                )
        """
        
        for i, data_tuple in enumerate(data_tuples):
            try:
                cursor.execute(upsert_template, data_tuple)
                successful_upserts += 1
            except Exception as individual_error:
                failed_upserts.append({
                    'index': i,
                    'external_id': data_tuple[columns.index('external_id')] if 'external_id' in columns else 'unknown',
                    'error': str(individual_error)
                })
                
        logger.info(f"Individual upserts: {successful_upserts} successful, {len(failed_upserts)} failed")
        
        # Log detailed errors for failed upserts
        for failure in failed_upserts[:10]:  # Log first 10 failures
            logger.error(f"Individual upsert failed: {failure}")
    
    def _fallback_bulk_create(self, batch, logger):
        """Final fallback using Django's bulk_create."""
        try:
            gazetteer_instances = []
            for record in batch:
                # Handle coordinates properly
                if 'latitude' in record and 'longitude' in record:
                    from django.contrib.gis.geos import Point
                    try:
                        coords = Point(float(record['longitude']), float(record['latitude']), srid=4326)
                        record['coordinates'] = coords
                    except (ValueError, TypeError):
                        continue  # Skip records with invalid coordinates
                
                # Remove lat/lon to avoid field conflicts
                record_clean = {k: v for k, v in record.items() 
                               if k not in ['latitude', 'longitude']}
                
                try:
                    instance = GlobalGazetteer(**record_clean)
                    gazetteer_instances.append(instance)
                except Exception as instance_error:
                    logger.debug(f"Failed to create instance for {record.get('external_id', 'unknown')}: {instance_error}")
                    continue
            
            try:
                GlobalGazetteer.objects.bulk_create(
                    gazetteer_instances,
                    batch_size=1000,
                    ignore_conflicts=True
                )
                
                logger.info(f"Fallback bulk_create succeeded with {len(gazetteer_instances)} instances")

            except Exception as fallback_error:
                logger.error(f"Fallback bulk_create also failed: {fallback_error}")
                raise
                
        except Exception as outer_error:
            logger.error(f"Bulk create fallback completely failed: {outer_error}")
            raise

    def _save_batch_with_unnest(self, valid_records, logger):
        """Save batch using a single UNNEST-based INSERT .. ON CONFLICT with gating.

        This mirrors the execute_values upsert semantics but reduces query planning
        overhead by binding one array per column instead of N tuples of VALUES.
        """
        from django.db import connection
        from django.contrib.gis.geos import Point
        import json as _json
        import uuid as _uuid

        # Columns to insert/upsert (same ordering as execute_values path)
        columns = [
            'name', 'name_lower', 'display_name', 'place_type', 'place_class', 'coordinates',
            'bbox_west', 'bbox_south', 'bbox_east', 'bbox_north', 'buffer_km', 'importance',
            'population', 'geohash', 'postcode_area', 'admin_level', 'country', 'region',
            'county', 'local_authority', 'country_code', 'country_name', 'admin_level_1',
            'admin_level_2', 'admin_level_3', 'alternate_names', 'alternate_names_text', 'language_codes',
            'data_source_id', 'external_id', 'confidence_score', 'feature_class',
            'feature_code', 'search_tier', 'elevation', 'timezone', 'modification_date',
            'created_at', 'updated_at', 'last_verified', 'is_active'
        ]

        # Step 1: Deduplicate by (external_id, data_source_id) keeping newest modification_date
        dedup_map = {}
        skipped_null_keys = 0

        for record in valid_records:
            external_id = record.get('external_id')
            data_source_id = record.get('data_source_id')

            if not external_id or not data_source_id:
                skipped_null_keys += 1
                continue

            key = (external_id, data_source_id)
            if key not in dedup_map:
                dedup_map[key] = record
            else:
                existing_date = dedup_map[key].get('modification_date')
                new_date = record.get('modification_date')
                if new_date and (not existing_date or new_date > existing_date):
                    dedup_map[key] = record

        if skipped_null_keys > 0:
            logger.warning(f"Skipped {skipped_null_keys} records with NULL external_id or data_source_id")

        recs = list(dedup_map.values())
        if not recs:
            logger.warning("No valid records remaining after deduplication for UNNEST strategy")
            return

        # Step 2: Build one array per column (plus lon/lat) with casting done in SQL
        arr_name = []
        arr_name_lower = []
        arr_display_name = []
        arr_place_type = []
        arr_place_class = []
        arr_lon = []
        arr_lat = []
        arr_bbox_west = []
        arr_bbox_south = []
        arr_bbox_east = []
        arr_bbox_north = []
        arr_buffer_km = []
        arr_importance = []
        arr_population = []
        arr_geohash = []
        arr_postcode_area = []
        arr_admin_level = []
        arr_country = []
        arr_region = []
        arr_county = []
        arr_local_authority = []
        arr_country_code = []
        arr_country_name = []
        arr_admin_level_1 = []
        arr_admin_level_2 = []
        arr_admin_level_3 = []
        arr_alternate_names_json = []
        arr_alternate_names_text = []
        arr_language_codes_json = []
        arr_data_source_id = []
        arr_external_id = []
        arr_confidence_score = []
        arr_feature_class = []
        arr_feature_code = []
        arr_search_tier = []
        arr_elevation = []
        arr_timezone = []
        arr_modification_date = []
        arr_last_verified = []
        arr_is_active = []

        coordinate_errors = []

        for record in recs:
            try:
                # Resolve lon/lat from Point OR from raw fields
                lon_val = None
                lat_val = None
                coordinates_point = record.get('coordinates')
                if coordinates_point is not None and isinstance(coordinates_point, Point):
                    lon_val = float(coordinates_point.x)
                    lat_val = float(coordinates_point.y)
                else:
                    lon_field = record.get('longitude') or record.get('lon')
                    lat_field = record.get('latitude') or record.get('lat')
                    if lon_field is not None and lat_field is not None:
                        lon_val = float(lon_field)
                        lat_val = float(lat_field)

                # Validate lon/lat
                if lon_val is None or lat_val is None or not (-180 <= lon_val <= 180) or not (-90 <= lat_val <= 90):
                    raise ValueError("Invalid or missing coordinates")

                # JSON fields (store row-level JSON as JSON text, cast to jsonb in SQL)
                alt_names = record.get('alternate_names', [])
                lang_codes = record.get('language_codes', [])
                alt_names_json_text = _json.dumps(alt_names) if isinstance(alt_names, (list, dict)) else '[]'
                lang_codes_json_text = _json.dumps(lang_codes) if isinstance(lang_codes, (list, dict)) else '[]'

                # data_source_id as UUID string (cast in SQL)
                dsid_val = record.get('data_source_id') or self.data_source_id
                try:
                    if isinstance(dsid_val, _uuid.UUID):
                        dsid_str = str(dsid_val)
                    else:
                        dsid_str = str(_uuid.UUID(str(dsid_val)))
                except Exception:
                    dsid_str = str(self.data_source_id)

                # Append values for each column
                arr_name.append((record.get('name', '') or '')[:255])
                arr_name_lower.append((record.get('name_lower') or record.get('name', '') or '').lower()[:255])
                arr_display_name.append((record.get('display_name') or record.get('name', '') or '')[:500])
                arr_place_type.append((record.get('place_type', 'other') or 'other')[:100])
                arr_place_class.append((record.get('place_class', '') or '')[:100])
                arr_lon.append(lon_val)
                arr_lat.append(lat_val)
                arr_bbox_west.append(self._clean_numeric_value(record.get('bbox_west')))
                arr_bbox_south.append(self._clean_numeric_value(record.get('bbox_south')))
                arr_bbox_east.append(self._clean_numeric_value(record.get('bbox_east')))
                arr_bbox_north.append(self._clean_numeric_value(record.get('bbox_north')))
                arr_buffer_km.append(record.get('buffer_km', 10.0) if record.get('buffer_km') is not None else 10.0)
                arr_importance.append(record.get('importance', 0.5) if record.get('importance') is not None else 0.5)
                arr_population.append(self._clean_numeric_value(record.get('population')))
                arr_geohash.append((record.get('geohash', '') or '')[:50])
                arr_postcode_area.append((record.get('postcode_area', '') or '')[:20])
                arr_admin_level.append(self._clean_numeric_value(record.get('admin_level')))
                arr_country.append((record.get('country', 'United Kingdom') or 'United Kingdom')[:100])
                arr_region.append((record.get('region', '') or '')[:100])
                arr_county.append((record.get('county', '') or '')[:100])
                arr_local_authority.append((record.get('local_authority', '') or '')[:100])
                arr_country_code.append((record.get('country_code', '') or '')[:10])
                arr_country_name.append((record.get('country_name', '') or '')[:100])
                arr_admin_level_1.append((record.get('admin_level_1', '') or '')[:100])
                arr_admin_level_2.append((record.get('admin_level_2', '') or '')[:100])
                arr_admin_level_3.append((record.get('admin_level_3', '') or '')[:100])
                arr_alternate_names_json.append(alt_names_json_text)
                arr_alternate_names_text.append((record.get('alternate_names_text', '') or '').lower())
                arr_language_codes_json.append(lang_codes_json_text)
                arr_data_source_id.append(dsid_str)
                arr_external_id.append((record.get('external_id', '') or '')[:100])
                arr_confidence_score.append(self._clean_numeric_value(record.get('confidence_score')))
                arr_feature_class.append((record.get('feature_class', '') or '')[:10])
                arr_feature_code.append((record.get('feature_code', '') or '')[:10])
                try:
                    st_val = record.get('search_tier', 3)
                    st_val = 3 if st_val is None else st_val
                    arr_search_tier.append(int(st_val))
                except Exception:
                    arr_search_tier.append(3)
                arr_elevation.append(self._clean_numeric_value(record.get('elevation')))
                arr_timezone.append((record.get('timezone', '') or '')[:50])
                # modification_date can be date or string; send as text cast to date[] in SQL
                mod_date = record.get('modification_date')
                arr_modification_date.append(str(mod_date) if mod_date else None)
                # last_verified is timestamp or None
                last_ver = record.get('last_verified')
                arr_last_verified.append(last_ver.isoformat() if hasattr(last_ver, 'isoformat') else (str(last_ver) if last_ver else None))
                arr_is_active.append(bool(record.get('is_active', True)))

            except Exception as coord_error:
                coordinate_errors.append({
                    'external_id': record.get('external_id'),
                    'name': record.get('name', 'unknown'),
                    'error': str(coord_error),
                    'reason': 'Coordinate processing error'
                })
                continue

        if coordinate_errors:
            logger.warning(f"Skipping {len(coordinate_errors)} records with coordinate errors (UNNEST)")

        if not arr_name:
            logger.warning("No valid rows after coordinate validation for UNNEST strategy")
            return

        # Step 3: Execute UNNEST-based upsert with timestamp gating
        unnest_sql = f"""
            INSERT INTO datasets_globalgazetteer AS d ({', '.join(columns)})
            SELECT
              name,
              name_lower,
              display_name,
              place_type,
              place_class,
              ST_SetSRID(ST_Point(lon, lat), 4326) AS coordinates,
              bbox_west,
              bbox_south,
              bbox_east,
              bbox_north,
              buffer_km,
              importance,
              population,
              geohash,
              postcode_area,
              admin_level,
              country,
              region,
              county,
              local_authority,
              country_code,
              country_name,
              admin_level_1,
              admin_level_2,
              admin_level_3,
              alternate_names::jsonb,
              alternate_names_text,
              language_codes::jsonb,
              data_source_id::uuid,
              external_id,
              confidence_score,
              feature_class,
              feature_code,
              search_tier,
              elevation,
              timezone,
              modification_date::date,
              NOW(),
              NOW(),
              last_verified::timestamptz,
              is_active
            FROM unnest(
              %s::text[],   -- name
              %s::text[],   -- name_lower
              %s::text[],   -- display_name
              %s::text[],   -- place_type
              %s::text[],   -- place_class
              %s::float8[], -- lon
              %s::float8[], -- lat
              %s::float8[], -- bbox_west
              %s::float8[], -- bbox_south
              %s::float8[], -- bbox_east
              %s::float8[], -- bbox_north
              %s::float8[], -- buffer_km
              %s::float8[], -- importance
              %s::bigint[]    -- population
              %s::text[],   -- geohash
              %s::text[],   -- postcode_area
              %s::int[],    -- admin_level
              %s::text[],   -- country
              %s::text[],   -- region
              %s::text[],   -- county
              %s::text[],   -- local_authority
              %s::text[],   -- country_code
              %s::text[],   -- country_name
              %s::text[],   -- admin_level_1
              %s::text[],   -- admin_level_2
              %s::text[],   -- admin_level_3
              %s::text[],   -- alternate_names (JSON text)
              %s::text[],   -- alternate_names_text
              %s::text[],   -- language_codes (JSON text)
              %s::uuid[],   -- data_source_id
              %s::text[],   -- external_id
              %s::float8[], -- confidence_score
              %s::text[],   -- feature_class
              %s::text[],   -- feature_code
              %s::int[],    -- search_tier
              %s::int[],    -- elevation
              %s::text[],   -- timezone
              %s::text[],   -- modification_date (text -> date)
              %s::timestamptz[], -- last_verified
              %s::bool[]    -- is_active
            ) AS t(
              name, name_lower, display_name, place_type, place_class,
              lon, lat, bbox_west, bbox_south, bbox_east, bbox_north, buffer_km, importance, population,
              geohash, postcode_area, admin_level, country, region, county, local_authority, country_code,
              country_name, admin_level_1, admin_level_2, admin_level_3,
              alternate_names, alternate_names_text, language_codes, data_source_id, external_id,
              confidence_score, feature_class, feature_code, search_tier, elevation, timezone,
              modification_date, last_verified, is_active
            )
            ON CONFLICT (external_id, data_source_id)
            WHERE (external_id IS NOT NULL) AND (data_source_id IS NOT NULL)
            DO UPDATE SET
                name = EXCLUDED.name,
                name_lower = EXCLUDED.name_lower,
                display_name = EXCLUDED.display_name,
                place_type = EXCLUDED.place_type,
                place_class = EXCLUDED.place_class,
                coordinates = EXCLUDED.coordinates,
                bbox_west = EXCLUDED.bbox_west,
                bbox_south = EXCLUDED.bbox_south,
                bbox_east = EXCLUDED.bbox_east,
                bbox_north = EXCLUDED.bbox_north,
                buffer_km = EXCLUDED.buffer_km,
                importance = EXCLUDED.importance,
                population = EXCLUDED.population,
                geohash = EXCLUDED.geohash,
                postcode_area = EXCLUDED.postcode_area,
                admin_level = EXCLUDED.admin_level,
                country = EXCLUDED.country,
                region = EXCLUDED.region,
                county = EXCLUDED.county,
                local_authority = EXCLUDED.local_authority,
                country_code = EXCLUDED.country_code,
                country_name = EXCLUDED.country_name,
                admin_level_1 = EXCLUDED.admin_level_1,
                admin_level_2 = EXCLUDED.admin_level_2,
                admin_level_3 = EXCLUDED.admin_level_3,
                alternate_names = EXCLUDED.alternate_names,
                alternate_names_text = EXCLUDED.alternate_names_text,
                language_codes = EXCLUDED.language_codes,
                confidence_score = EXCLUDED.confidence_score,
                feature_class = EXCLUDED.feature_class,
                feature_code = EXCLUDED.feature_code,
                search_tier = EXCLUDED.search_tier,
                elevation = EXCLUDED.elevation,
                timezone = EXCLUDED.timezone,
                modification_date = EXCLUDED.modification_date,
                updated_at = NOW(),
                last_verified = EXCLUDED.last_verified,
                is_active = EXCLUDED.is_active
            WHERE
                EXCLUDED.updated_at >= d.updated_at
                AND (
                    ((d.coordinates IS NULL) <> (EXCLUDED.coordinates IS NULL))
                    OR (
                        d.coordinates IS NOT NULL AND EXCLUDED.coordinates IS NOT NULL
                        AND NOT ST_Equals(d.coordinates, EXCLUDED.coordinates)
                    )
                    OR (
                        ROW(
                            d.name, d.name_lower, d.display_name, d.place_type, d.place_class,
                            d.bbox_west, d.bbox_south, d.bbox_east, d.bbox_north, d.buffer_km,
                            d.importance, d.population, d.geohash, d.postcode_area, d.admin_level,
                            d.country, d.region, d.county, d.local_authority, d.country_code,
                            d.country_name, d.admin_level_1, d.admin_level_2, d.admin_level_3,
                            d.alternate_names, d.alternate_names_text, d.language_codes,
                            d.confidence_score, d.feature_class, d.feature_code, d.search_tier,
                            d.elevation, d.timezone, d.modification_date, d.last_verified, d.is_active
                        ) IS DISTINCT FROM ROW(
                            EXCLUDED.name, EXCLUDED.name_lower, EXCLUDED.display_name, EXCLUDED.place_type, EXCLUDED.place_class,
                            EXCLUDED.bbox_west, EXCLUDED.bbox_south, EXCLUDED.bbox_east, EXCLUDED.bbox_north, EXCLUDED.buffer_km,
                            EXCLUDED.importance, EXCLUDED.population, EXCLUDED.geohash, EXCLUDED.postcode_area, EXCLUDED.admin_level,
                            EXCLUDED.country, EXCLUDED.region, EXCLUDED.county, EXCLUDED.local_authority, EXCLUDED.country_code,
                            EXCLUDED.country_name, EXCLUDED.admin_level_1, EXCLUDED.admin_level_2, EXCLUDED.admin_level_3,
                            EXCLUDED.alternate_names, EXCLUDED.alternate_names_text, EXCLUDED.language_codes,
                            EXCLUDED.confidence_score, EXCLUDED.feature_class, EXCLUDED.feature_code, EXCLUDED.search_tier,
                            EXCLUDED.elevation, EXCLUDED.timezone, EXCLUDED.modification_date, EXCLUDED.last_verified, EXCLUDED.is_active
                        )
                    )
                )
        """

        params = [
            arr_name,
            arr_name_lower,
            arr_display_name,
            arr_place_type,
            arr_place_class,
            arr_lon,
            arr_lat,
            arr_bbox_west,
            arr_bbox_south,
            arr_bbox_east,
            arr_bbox_north,
            arr_buffer_km,
            arr_importance,
            arr_population,
            arr_geohash,
            arr_postcode_area,
            arr_admin_level,
            arr_country,
            arr_region,
            arr_county,
            arr_local_authority,
            arr_country_code,
            arr_country_name,
            arr_admin_level_1,
            arr_admin_level_2,
            arr_admin_level_3,
            arr_alternate_names_json,
            arr_alternate_names_text,
            arr_language_codes_json,
            arr_data_source_id,
            arr_external_id,
            arr_confidence_score,
            arr_feature_class,
            arr_feature_code,
            arr_search_tier,
            arr_elevation,
            arr_timezone,
            arr_modification_date,
            arr_last_verified,
            arr_is_active,
        ]

        with connection.cursor() as cursor:
            cursor.execute(unnest_sql, params)
            logger.info(f"Successfully upserted {len(arr_name)} records using UNNEST strategy")
    
    def _post_import_optimizations(self):
        """Run post-import database optimizations."""
        self.stdout.write("Running post-import optimizations...")
        
        with connection.cursor() as cursor:
            # Update database statistics
            cursor.execute("ANALYZE datasets_globalgazetteer;")
            
            # Refresh materialized views if they exist
            try:
                cursor.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY gazetteer_major_cities_view;")
            except Exception:
                pass  # View might not exist yet
            
            try:
                cursor.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY gazetteer_admin_boundaries_view;")
            except Exception:
                pass  # View might not exist yet
        
        self.stdout.write("Post-import optimizations complete")

    def _validate_recommended_indexes(self):
        """Validate presence of key indexes/constraints once and log guidance if missing."""
        import logging
        logger = logging.getLogger('globalgazetteer.indexes')
        
        with connection.cursor() as cursor:
            # Check unique constraint/index on (external_id, data_source_id)
            cursor.execute(
                """
                SELECT i.relname AS index_name, ix.indisunique,
                       array(SELECT a.attname FROM pg_attribute a
                             WHERE a.attrelid = ix.indrelid AND a.attnum = ANY(ix.indkey)) AS columns,
                       am.amname AS method
                FROM pg_class t
                JOIN pg_index ix ON t.oid = ix.indrelid
                JOIN pg_class i ON ix.indexrelid = i.oid
                JOIN pg_am am ON i.relam = am.oid
                WHERE t.relname = 'datasets_globalgazetteer';
                """
            )
            indexes = cursor.fetchall()
            # rows: (index_name, is_unique, columns[list], method)
            has_unique_external_source = False
            has_gist_coordinates = False
            has_btree_datasource = False
            for row in indexes:
                idx_name, is_unique, cols, method = row
                cols_lower = [c.lower() for c in cols] if cols else []
                if is_unique and set(cols_lower) == {'external_id', 'data_source_id'}:
                    has_unique_external_source = True
                if method in ('gist', 'spgist') and cols_lower == ['coordinates']:
                    has_gist_coordinates = True
                if method == 'btree' and cols_lower == ['data_source_id']:
                    has_btree_datasource = True

            # Log results and guidance
            if not has_unique_external_source:
                logger.warning(
                    "Missing UNIQUE index on (external_id, data_source_id). Upserts may fail. "
                    "Recommended: CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS "
                    "gaz_extid_source_unique ON public.datasets_globalgazetteer (external_id, data_source_id);"
                )
            else:
                logger.info("OK: UNIQUE index on (external_id, data_source_id) present")
            
            if not has_gist_coordinates:
                logger.warning(
                    "Missing GiST/SP-GiST index on coordinates. Spatial lookups may be slow. "
                    "Recommended: CREATE INDEX CONCURRENTLY IF NOT EXISTS "
                    "gaz_coordinates_gist ON public.datasets_globalgazetteer USING GIST (coordinates);"
                )
            else:
                logger.info("OK: Spatial index on coordinates present")
            
            if not has_btree_datasource:
                logger.info(
                    "No dedicated btree index on data_source_id detected (FK may still be indexed). "
                    "Optional: CREATE INDEX CONCURRENTLY IF NOT EXISTS "
                    "gaz_datasource_btree ON public.datasets_globalgazetteer (data_source_id);"
                )
            else:
                logger.info("OK: btree index on data_source_id present")

    def _batch_has_priority_features(self, records: List[Dict]) -> bool:
        """Return True if batch contains high-priority records for advanced dedup.

        Priority: feature_class in {'P','A'} (populated places, admin) or search_tier in {1,2}.
        """
        try:
            for r in records:
                fc = r.get('feature_class')
                tier = r.get('search_tier')
                if (fc in ('P', 'A')) or (tier in (1, 2)):
                    return True
        except Exception:
            pass
        return False
    
    def _complete_harvest_job(self, success: bool, error_message: str = None):
        """Complete the harvest job with final status."""
        if self.harvest_job:
            self.harvest_job.status = 'completed' if success else 'failed'
            self.harvest_job.processed_records = self.processed_count
            self.harvest_job.error_count = self.error_count
            if error_message:
                self.harvest_job.error_message = error_message
            self.harvest_job.completed_at = timezone.now()
            self.harvest_job.save()
    
    def _update_import_summary(self):
        """Update the persistent summary file with import results"""
        summary_file = self.log_base_dir / 'summary.json'
        
        try:
            # Load existing summary
            if summary_file.exists():
                with open(summary_file, 'r') as f:
                    all_imports = json.load(f)
            else:
                all_imports = {'imports': []}
            
            # Add current import
            all_imports['imports'].append(self.import_summary)
            
            # Keep only last 100 imports
            all_imports['imports'] = all_imports['imports'][-100:]
            
            # Save updated summary
            with open(summary_file, 'w') as f:
                json.dump(all_imports, f, indent=2, default=str)
            
            self.logger.info(f"Summary updated: {summary_file}")
        
        except Exception as e:
            self.logger.warning(f"Failed to update summary file: {e}")
    
    def _save_checkpoint_enhanced(self, last_geonameid):
        """Save enhanced checkpoint for resume capability"""
        checkpoint_file = self.checkpoints_dir / 'checkpoint_latest.json'
        checkpoint_data = {
            'timestamp': timezone.now().isoformat(),
            'last_geonameid': last_geonameid,
            'processed_count': self.processed_count,
            'duplicate_count': self.duplicate_count,
            'error_count': self.error_count,
            'invalid_coords_count': self.invalid_coords_count,
            'source': self.import_summary['source'],
            'batch_size': self.import_summary['options']['batch_size']
        }
        
        try:
            with open(checkpoint_file, 'w') as f:
                json.dump(checkpoint_data, f, indent=2)
            
            self.logger.debug(
                f"Checkpoint saved: geonameid={last_geonameid}, "
                f"processed={self.processed_count}"
            )
        except Exception as e:
            self.logger.warning(f"Failed to save checkpoint: {e}")

    def _cleanup(self):
        """Enhanced cleanup with better error handling and verification."""
        if self.keep_files:
            self.stdout.write(f"Keeping files as requested: {', '.join(self.downloaded_files)}")
            return
        
        cleanup_errors = []
        cleaned_files = []
        total_size_freed = 0
        
        # Clean up tracked downloaded files
        for temp_file in self.downloaded_files:
            if os.path.exists(temp_file):
                try:
                    # Get file size before deletion for reporting
                    file_size = os.path.getsize(temp_file)
                    
                    # Attempt to remove the file
                    os.remove(temp_file)
                    
                    # Verify file was actually deleted
                    if not os.path.exists(temp_file):
                        cleaned_files.append(temp_file)
                        total_size_freed += file_size
                        self.stdout.write(f"Cleaned up {temp_file} ({file_size / 1024 / 1024:.1f}MB)")
                    else:
                        cleanup_errors.append(f"File still exists after deletion: {temp_file}")
                        
                except PermissionError as e:
                    cleanup_errors.append(f"Permission denied removing {temp_file}: {e}")
                except OSError as e:
                    cleanup_errors.append(f"OS error removing {temp_file}: {e}")
                except Exception as e:
                    cleanup_errors.append(f"Unexpected error removing {temp_file}: {e}")
        
        # Also clean up legacy file paths (for backward compatibility)
        zip_filename = getattr(settings, 'GLOBALGAZETTEER_ZIP_FILENAME', 'allCountries.zip')
        txt_filename = getattr(settings, 'GLOBALGAZETTEER_TXT_FILENAME', 'allCountries.txt')
        legacy_files = [
            zip_filename, 
            txt_filename,
            os.path.join(self.download_dir, zip_filename),
            os.path.join(self.download_dir, txt_filename)
        ]
        
        for temp_file in legacy_files:
            if os.path.exists(temp_file) and temp_file not in self.downloaded_files:
                try:
                    file_size = os.path.getsize(temp_file)
                    os.remove(temp_file)
                    
                    if not os.path.exists(temp_file):
                        cleaned_files.append(temp_file)
                        total_size_freed += file_size
                        self.stdout.write(f"Cleaned up legacy file {temp_file} ({file_size / 1024 / 1024:.1f}MB)")
                    else:
                        cleanup_errors.append(f"Legacy file still exists after deletion: {temp_file}")
                        
                except Exception as e:
                    cleanup_errors.append(f"Could not remove legacy file {temp_file}: {e}")
        
        # Clean up download directory if it's empty and we created it
        try:
            if self.download_dir and self.download_dir != '.' and os.path.exists(self.download_dir):
                if not os.listdir(self.download_dir):  # Directory is empty
                    os.rmdir(self.download_dir)
                    self.stdout.write(f"Removed empty download directory: {self.download_dir}")
        except Exception as e:
            cleanup_errors.append(f"Could not remove download directory {self.download_dir}: {e}")
        
        # Report cleanup summary
        if cleaned_files:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Cleanup completed: {len(cleaned_files)} files removed, "
                    f"{total_size_freed / 1024 / 1024:.1f}MB freed"
                )
            )
        
        # Report any cleanup errors
        if cleanup_errors:
            self.stdout.write(self.style.WARNING(f"Cleanup warnings ({len(cleanup_errors)}):"))
            for error in cleanup_errors[:5]:  # Limit to first 5 errors
                self.stdout.write(f"  - {error}")
            if len(cleanup_errors) > 5:
                self.stdout.write(f"  - ... and {len(cleanup_errors) - 5} more errors")
        
        # Force garbage collection
        gc.collect()
        
        # Optional: Clean up any temporary Python cache files
        try:
            import tempfile
            temp_dir = tempfile.gettempdir()
            # Clean up any gazetteer-related temp files older than 1 day
            import glob
            import time
            current_time = time.time()
            temp_pattern = os.path.join(temp_dir, '*gazetteer*')
            old_temp_files = []
            
            for temp_file in glob.glob(temp_pattern):
                try:
                    if os.path.isfile(temp_file) and (current_time - os.path.getmtime(temp_file)) > 86400:  # 1 day
                        os.remove(temp_file)
                        old_temp_files.append(temp_file)
                except Exception:
                    pass  # Ignore errors for temp file cleanup
                    
            if old_temp_files:
                self.stdout.write(f"Cleaned up {len(old_temp_files)} old temporary files")
                
        except Exception:
            pass  # Ignore errors in optional temp cleanup
    
    def _validate_batch_for_copy(self, batch: List[Dict]):
        """Validate batch data for PostgreSQL COPY strategy without saving."""
        import logging
        logger = logging.getLogger('globalgazetteer.batch')
        
        valid_count = 0
        invalid_count = 0
        
        for record in batch:
            try:
                # Validate coordinates
                lon = float(record.get('longitude', 0))
                lat = float(record.get('latitude', 0))
                
                if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                    invalid_count += 1
                    continue
                
                # Validate required fields
                if not record.get('name') or not record.get('external_id'):
                    invalid_count += 1
                    continue
                
                valid_count += 1
                
            except (ValueError, TypeError):
                invalid_count += 1
                continue
        
        logger.info(f"DRY-RUN: COPY validation - {valid_count} valid, {invalid_count} invalid records")
    
    def _validate_batch_for_execute_values(self, batch: List[Dict]):
        """Validate batch data for execute_values strategy without saving."""
        import logging
        logger = logging.getLogger('globalgazetteer.batch')
        
        valid_count = 0
        invalid_count = 0
        coordinate_errors = 0
        
        for record in batch:
            try:
                # Validate coordinates
                lon = record.get('longitude')
                lat = record.get('latitude')
                
                if lon is None or lat is None:
                    invalid_count += 1
                    continue
                
                lon = float(lon)
                lat = float(lat)
                
                if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                    coordinate_errors += 1
                    continue
                
                # Validate string length constraints
                name = record.get('name', '')
                if len(name) > 255:
                    invalid_count += 1
                    continue
                
                valid_count += 1
                
            except (ValueError, TypeError):
                coordinate_errors += 1
                continue
        
        logger.info(f"DRY-RUN: execute_values validation - {valid_count} valid, {invalid_count} invalid, {coordinate_errors} coordinate errors")
