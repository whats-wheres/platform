"""
Django management command to harvest NASA CMR data
Usage: python manage.py harvest_nasa_cmr
"""
from django.core.management.base import BaseCommand, CommandError
from datasets.harvesters.cmr_harvester import CMRHarvester


class Command(BaseCommand):
    help = 'Harvest NASA CMR datasets and populate the database with metadata'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--max-results',
            type=int,
            default=50,
            help='Maximum number of datasets to harvest per provider (default: 50)',
        )
        
        parser.add_argument(
            '--providers',
            type=str,
            nargs='+',
            default=['ORNL_CLOUD', 'POCLOUD', 'LPCLOUD'],
            help='CMR providers to harvest from',
        )
        
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be harvested without making changes',
        )
    
    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS('Starting NASA CMR data harvest...')
        )
        
        try:
            # Initialize CMR harvester
            config = {
                'max_results': options['max_results'],
                'providers': options['providers']
            }
            harvester = CMRHarvester(config)
            
            if options['dry_run']:
                # Dry run - just show what would be discovered
                processed_count = harvester.harvest_datasets(dry_run=True)
                self.stdout.write(
                    self.style.WARNING('DRY RUN MODE - No changes will be made')
                )
                return
            
            # Actual harvest
            processed_count = harvester.harvest_datasets()
            
            self.stdout.write(
                self.style.SUCCESS(
                    f'Successfully harvested {processed_count} NASA CMR datasets'
                )
            )
            
            if processed_count > 0:
                self.stdout.write(
                    'You can now view these datasets on the interactive map!'
                )
            
        except Exception as e:
            raise CommandError(f'Harvest failed: {str(e)}')