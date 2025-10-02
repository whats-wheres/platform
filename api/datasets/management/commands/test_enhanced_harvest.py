"""
Management command to test the enhanced harvesting system
Demonstrates Phase 1.3 bulk processing capabilities
"""
from django.core.management.base import BaseCommand, CommandError
from datasets.harvesters.enhanced_os_harvester import EnhancedOSHarvester
from core.models import HarvestJob, DataSource
import time


class Command(BaseCommand):
    help = 'Test enhanced harvesting system with bulk processing capabilities'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--batch-size',
            type=int,
            default=100,
            help='Batch size for processing (default: 100)',
        )
        
        parser.add_argument(
            '--max-memory-mb',
            type=int,
            default=512,
            help='Maximum memory usage in MB (default: 512)',
        )
        
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be harvested without making changes',
        )
        
        parser.add_argument(
            '--use-legacy',
            action='store_true',
            help='Use legacy harvester instead of enhanced version',
        )
    
    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS('Testing Enhanced Harvesting System (Phase 1.3)...')
        )
        
        # Configure enhanced harvester
        config = {
            'batch_size': options['batch_size'],
            'max_memory_mb': options['max_memory_mb'],
            'enable_progress_tracking': True,
            'max_retries': 2,
            'retry_delay_seconds': 2
        }
        
        harvester = EnhancedOSHarvester(config=config)
        
        start_time = time.time()
        
        try:
            if options['use_legacy']:
                # Test legacy method
                self.stdout.write("Using legacy harvest_datasets method...")
                count = harvester.harvest_datasets(dry_run=options['dry_run'])
            else:
                # Test enhanced method
                self.stdout.write("Using enhanced harvest_datasets_bulk method...")
                count = harvester.harvest_datasets_bulk(dry_run=options['dry_run'])
            
            end_time = time.time()
            duration = end_time - start_time
            
            # Display results
            self.stdout.write(f"\n{'-'*60}")
            self.stdout.write(self.style.SUCCESS('HARVEST TEST RESULTS'))
            self.stdout.write(f"{'-'*60}")
            
            if options['dry_run']:
                self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes were made'))
            
            self.stdout.write(f"Total datasets processed: {count}")
            self.stdout.write(f"Processing time: {duration:.2f} seconds")
            self.stdout.write(f"Processing rate: {count/duration:.1f} datasets/second")
            self.stdout.write(f"Batch size used: {options['batch_size']}")
            self.stdout.write(f"Memory limit: {options['max_memory_mb']} MB")
            
            # Show harvest job details if available
            if not options['dry_run'] and hasattr(harvester, 'current_harvest_job') and harvester.current_harvest_job:
                job = harvester.current_harvest_job
                self.stdout.write(f"\nHarvest Job Details:")
                self.stdout.write(f"  Job ID: {job.id}")
                self.stdout.write(f"  Status: {job.status}")
                self.stdout.write(f"  Batches processed: {job.current_batch}/{job.total_batches}")
                self.stdout.write(f"  Records processed: {job.records_processed}")
                self.stdout.write(f"  Records created: {job.records_created}")
                self.stdout.write(f"  Records updated: {job.records_updated}")
                self.stdout.write(f"  Records failed: {job.records_failed}")
                self.stdout.write(f"  Progress: {job.progress_percentage:.1f}%")
                if job.processing_rate_per_second:
                    self.stdout.write(f"  Rate: {job.processing_rate_per_second:.1f} records/sec")
                if job.memory_usage_mb:
                    self.stdout.write(f"  Peak memory: {job.memory_usage_mb:.1f} MB")
                
                # Show recent logs
                recent_logs = job.logs.order_by('-timestamp')[:5]
                if recent_logs:
                    self.stdout.write(f"\nRecent Log Messages:")
                    for log in recent_logs:
                        level_style = self.style.ERROR if log.level == 'ERROR' else self.style.WARNING if log.level == 'WARNING' else None
                        message = f"  [{log.level}] {log.message}"
                        if level_style:
                            self.stdout.write(level_style(message))
                        else:
                            self.stdout.write(message)
            
            # Performance analysis
            self.stdout.write(f"\nPerformance Analysis:")
            if duration > 0:
                records_per_second = count / duration
                if records_per_second > 100:
                    self.stdout.write(self.style.SUCCESS(f"✓ Excellent performance: {records_per_second:.1f} records/sec"))
                elif records_per_second > 50:
                    self.stdout.write(self.style.WARNING(f"⚠ Good performance: {records_per_second:.1f} records/sec"))
                else:
                    self.stdout.write(self.style.ERROR(f"⚠ Consider optimization: {records_per_second:.1f} records/sec"))
            
            # Scaling projections
            if count > 0 and duration > 0:
                self.stdout.write(f"\nScaling Projections:")
                rate = count / duration
                for scale in [1000, 10000, 100000, 1000000]:
                    projected_time = scale / rate
                    if projected_time < 60:
                        time_str = f"{projected_time:.1f} seconds"
                    elif projected_time < 3600:
                        time_str = f"{projected_time/60:.1f} minutes"
                    else:
                        time_str = f"{projected_time/3600:.1f} hours"
                    self.stdout.write(f"  {scale:,} datasets: ~{time_str}")
            
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Harvest test failed: {str(e)}"))
            
            # Show harvest job error if available
            if hasattr(harvester, 'current_harvest_job') and harvester.current_harvest_job:
                job = harvester.current_harvest_job
                if job.status == 'FAILED' and job.error_message:
                    self.stdout.write(f"Harvest job error: {job.error_message}")
            
            raise CommandError(f"Enhanced harvest test failed: {str(e)}")
        
        self.stdout.write(f"\n{self.style.SUCCESS('Enhanced harvesting test completed!')}")
        
        if not options['dry_run']:
            # Show final dataset count
            from datasets.models import Dataset
            total_datasets = Dataset.objects.count()
            self.stdout.write(f"Total datasets in system: {total_datasets}")
            
            # Show data source stats
            data_sources = DataSource.objects.all()
            if data_sources:
                self.stdout.write(f"\nData Source Summary:")
                for ds in data_sources:
                    dataset_count = ds.datasets.count()
                    self.stdout.write(f"  {ds.name}: {dataset_count} datasets")