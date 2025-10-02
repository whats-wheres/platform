"""
Django management command to harvest from all data sources
Usage: python manage.py harvest_all
"""
from django.core.management.base import BaseCommand, CommandError
from datasets.harvesters import OSHarvester, CMRHarvester, USGSHarvester, OSMHarvester


class Command(BaseCommand):
    help = 'Harvest datasets from all configured data sources (UK coverage only)'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--sources',
            type=str,
            nargs='+',
            choices=['os', 'cmr', 'usgs', 'osm'],
            default=['os', 'usgs', 'osm'],  # Exclude CMR by default due to API issues
            help='Data sources to harvest from (default: os, usgs, osm)',
        )
        
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be harvested without making changes',
        )
        
        parser.add_argument(
            '--max-cmr-results',
            type=int,
            default=10,
            help='Maximum CMR results per provider (default: 10)',
        )
    
    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS('Starting multi-source data harvest (UK coverage only)...')
        )
        
        # Initialize harvesters based on selected sources
        harvesters = []
        
        if 'os' in options['sources']:
            harvesters.append(('Ordnance Survey', OSHarvester()))
        
        if 'cmr' in options['sources']:
            cmr_config = {
                'max_results': options['max_cmr_results'],
                'providers': ['ORNL_CLOUD']  # Single provider to avoid API issues
            }
            harvesters.append(('NASA CMR', CMRHarvester(cmr_config)))
        
        if 'usgs' in options['sources']:
            harvesters.append(('USGS', USGSHarvester()))
        
        if 'osm' in options['sources']:
            harvesters.append(('OpenStreetMap UK', OSMHarvester()))
        
        total_processed = 0
        successful_sources = []
        failed_sources = []
        
        for source_name, harvester in harvesters:
            try:
                self.stdout.write(f"\n{'-'*50}")
                self.stdout.write(f"Harvesting from {source_name}...")
                self.stdout.write(f"{'-'*50}")
                
                if options['dry_run']:
                    count = harvester.harvest_datasets(dry_run=True)
                    self.stdout.write(
                        self.style.WARNING(f'DRY RUN: Would harvest {count} datasets from {source_name}')
                    )
                else:
                    count = harvester.harvest_datasets()
                    self.stdout.write(
                        self.style.SUCCESS(f'Successfully harvested {count} datasets from {source_name}')
                    )
                
                total_processed += count
                successful_sources.append(f"{source_name} ({count} datasets)")
                
            except Exception as e:
                error_msg = f'Failed to harvest from {source_name}: {str(e)}'
                self.stdout.write(self.style.ERROR(error_msg))
                failed_sources.append(f"{source_name}: {str(e)}")
                continue
        
        # Summary report
        self.stdout.write(f"\n{'='*60}")
        self.stdout.write(self.style.SUCCESS('HARVEST SUMMARY'))
        self.stdout.write(f"{'='*60}")
        
        if options['dry_run']:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes were made'))
        
        self.stdout.write(f"Total datasets processed: {total_processed}")
        
        if successful_sources:
            self.stdout.write(f"\nSuccessful sources:")
            for source in successful_sources:
                self.stdout.write(f"  ✓ {source}")
        
        if failed_sources:
            self.stdout.write(f"\nFailed sources:")
            for source in failed_sources:
                self.stdout.write(f"  ✗ {source}")
        
        if total_processed > 0 and not options['dry_run']:
            self.stdout.write(f"\nYou can now view these datasets on the interactive map!")
            self.stdout.write(f"Geographic coverage: United Kingdom only")
        
        if failed_sources:
            raise CommandError(f"Some harvests failed. Check logs for details.")