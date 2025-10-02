"""
Django management command to harvest OpenStreetMap UK data
Usage: python manage.py harvest_osm
"""
from django.core.management.base import BaseCommand, CommandError
from datasets.harvesters.osm_harvester import OSMHarvester


class Command(BaseCommand):
    help = 'Harvest OpenStreetMap UK datasets and populate the database with metadata'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be harvested without making changes',
        )
    
    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS('Starting OpenStreetMap UK data harvest...')
        )
        
        try:
            # Initialize OSM harvester
            harvester = OSMHarvester()
            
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
                    f'Successfully harvested {processed_count} OpenStreetMap UK datasets'
                )
            )
            
            if processed_count > 0:
                self.stdout.write(
                    'You can now view these datasets on the interactive map!'
                )
            
        except Exception as e:
            raise CommandError(f'Harvest failed: {str(e)}')