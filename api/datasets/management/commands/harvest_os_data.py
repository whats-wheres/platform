"""
Django management command to harvest Ordnance Survey open data
Usage: python manage.py harvest_os_data
"""
from django.core.management.base import BaseCommand, CommandError
from datasets.harvesters.os_harvester import OSHarvester


class Command(BaseCommand):
    help = 'Harvest Ordnance Survey open datasets and populate the database with metadata'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--api-key',
            type=str,
            help='OS Data Hub API key (optional for open data)',
        )
        
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be harvested without making changes',
        )
    
    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS('Starting Ordnance Survey data harvest...')
        )
        
        try:
            # Initialize OS harvester
            api_key = options.get('api_key')
            harvester = OSHarvester(api_key=api_key)
            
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
                    f'Successfully harvested {processed_count} OS datasets'
                )
            )
            
            if processed_count > 0:
                self.stdout.write(
                    'You can now view these datasets on the interactive map!'
                )
            
        except Exception as e:
            raise CommandError(f'Harvest failed: {str(e)}')