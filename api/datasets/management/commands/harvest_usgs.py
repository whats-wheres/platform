"""
Django management command to harvest USGS data covering the United Kingdom
Usage: python manage.py harvest_usgs
"""
from django.core.management.base import BaseCommand, CommandError
from datasets.harvesters.usgs_harvester import USGSHarvester


class Command(BaseCommand):
    help = 'Harvest USGS datasets covering the United Kingdom and populate the database with metadata'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be harvested without making changes',
        )
    
    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS('Starting USGS data harvest (UK coverage only)...')
        )
        
        try:
            # Initialize USGS harvester
            harvester = USGSHarvester()
            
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
                    f'Successfully harvested {processed_count} USGS datasets covering UK'
                )
            )
            
            if processed_count > 0:
                self.stdout.write(
                    'You can now view these datasets on the interactive map!'
                )
            
        except Exception as e:
            raise CommandError(f'Harvest failed: {str(e)}')