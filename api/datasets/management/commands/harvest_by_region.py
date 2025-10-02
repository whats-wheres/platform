"""
Django management command to harvest datasets by region or country.

This command provides flexible regional harvesting without container dependencies.
Supports UN M49 regional standards, country names/codes, and custom regions.

Usage examples:
    python manage.py harvest_by_region --region EU --harvesters usgs os
    python manage.py harvest_by_region --countries "UK,USA,Germany" --harvesters usgs
    python manage.py harvest_by_region --region GLOBAL --harvesters usgs --dry-run
    python manage.py harvest_by_region --countries "United Kingdom,France" --harvesters os
"""

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.db import transaction
from typing import List, Dict, Any, Optional
import logging
import time

from datasets.models import HarvestRegion, RegionalHarvestLog
from datasets.harvesters.registry import get_harvester_registry
from datasets.harvesters.country_mapper import CountryMapper
from datasets.harvesters.base_harvester import BaseHarvester
# Services can be imported at runtime if needed

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = """
    Harvest datasets by region, countries, or globally without container dependencies.
    
    Supports:
    - UN M49 regional codes (EU, AS, NA, SA, AF, OC, AN)
    - Country names and ISO codes (UK, USA, GBR, "United Kingdom")  
    - Custom regions defined in HarvestRegion model
    - Global harvesting (all countries)
    
    Auto-discovers available harvesters - use --list-harvesters to see all options.
    """
    
    def __init__(self):
        super().__init__()
        self.registry = get_harvester_registry()
    
    def add_arguments(self, parser):
        # Regional specification (mutually exclusive)
        region_group = parser.add_mutually_exclusive_group(required=True)
        
        region_group.add_argument(
            '--region',
            type=str,
            help='Regional code to harvest (e.g., EU, AS, NA, SA, AF, OC, AN, GLOBAL)',
        )
        
        region_group.add_argument(
            '--countries', 
            type=str,
            help='Comma-separated list of countries (names, alpha-2, or alpha-3 codes)',
        )
        
        region_group.add_argument(
            '--list-harvesters',
            action='store_true',
            help='List all available harvesters and exit',
        )
        
        # Get available harvester codes dynamically
        available_harvesters = self.registry.get_harvester_codes()
        default_harvesters = ['usgs', 'os'] if 'usgs' in available_harvesters and 'os' in available_harvesters else available_harvesters[:2]
        
        # Harvester selection
        parser.add_argument(
            '--harvesters',
            type=str,
            nargs='+',
            choices=available_harvesters,
            default=default_harvesters,
            help=f'Data harvesters to use (default: {", ".join(default_harvesters)}). Available: {", ".join(available_harvesters)}',
        )
        
        parser.add_argument(
            '--all-harvesters',
            action='store_true',
            help='Use all available harvesters',
        )
        
        # Operation options
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be harvested without making changes',
        )
        
        parser.add_argument(
            '--operation-type',
            choices=['full_harvest', 'incremental_harvest', 'metadata_refresh'],
            default='full_harvest',
            help='Type of harvest operation (default: full_harvest)',
        )
        
        # Performance options  
        parser.add_argument(
            '--max-results',
            type=int,
            default=1000,
            help='Maximum results per harvester (default: 1000)',
        )
        
        parser.add_argument(
            '--timeout',
            type=int, 
            default=3600,
            help='Operation timeout in seconds (default: 3600)',
        )
        
        # Logging options
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Enable verbose logging',
        )
        
        parser.add_argument(
            '--log-performance',
            action='store_true',
            help='Log detailed performance metrics',
        )
    
    def handle(self, *args, **options):
        """Main command handler."""
        
        # Handle list-harvesters command
        if options.get('list_harvesters'):
            self._list_available_harvesters()
            return
        
        # Handle all-harvesters option
        if options.get('all_harvesters'):
            options['harvesters'] = self.registry.get_harvester_codes()
        
        start_time = timezone.now()
        
        # Configure logging
        if options['verbose']:
            logging.getLogger('datasets.harvesters').setLevel(logging.DEBUG)
        
        try:
            # Resolve target countries
            target_countries = self._resolve_target_countries(options)
            
            if not target_countries:
                raise CommandError("No valid countries resolved from the provided region or country list")
            
            self.stdout.write(
                self.style.SUCCESS(
                    f"Regional harvest starting for {len(target_countries)} countries: "
                    f"{', '.join(target_countries[:5])}"
                    f"{'...' if len(target_countries) > 5 else ''}"
                )
            )
            
            # Initialize harvesters
            harvesters = self._initialize_harvesters(options['harvesters'], target_countries)
            
            if options['dry_run']:
                self._perform_dry_run(harvesters, target_countries, options)
                return
            
            # Perform actual harvest
            results = self._perform_harvest(harvesters, target_countries, options, start_time)
            
            # Display results summary
            self._display_results_summary(results, start_time)
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"Regional harvest failed: {str(e)}")
            )
            logger.exception("Regional harvest command failed")
            raise CommandError(f"Harvest failed: {str(e)}")
    
    def _resolve_target_countries(self, options: Dict[str, Any]) -> List[str]:
        """Resolve target countries from region or country list."""
        country_mapper = CountryMapper()
        
        if options.get('region'):
            return self._resolve_region_countries(options['region'])
        elif options.get('countries'):
            return self._resolve_country_list(options['countries'], country_mapper)
        else:
            raise CommandError("Either --region or --countries must be specified")
    
    def _resolve_region_countries(self, region_code: str) -> List[str]:
        """Resolve countries from a regional code."""
        region_code = region_code.upper()
        
        # Handle special case for global harvesting
        if region_code == 'GLOBAL':
            # Get all countries from HarvestRegion or fallback to all continents
            try:
                all_regions = HarvestRegion.objects.filter(
                    region_type='continent',
                    is_active=True,
                    enable_harvesting=True
                )
                all_countries = set()
                for region in all_regions:
                    all_countries.update(region.get_all_countries())
                
                if all_countries:
                    self.stdout.write(f"Global harvest: {len(all_countries)} countries from database")
                    return sorted(list(all_countries))
                else:
                    # Fallback to major regions
                    self.stdout.write("No regional data found, using major regions fallback")
                    return self._get_major_regions_countries()
                    
            except Exception as e:
                logger.warning(f"Error loading global regions from database: {e}")
                self.stdout.write(self.style.WARNING("Using hardcoded major regions fallback"))
                return self._get_major_regions_countries()
        
        # Look up specific region
        try:
            region = HarvestRegion.objects.get(
                code=region_code,
                is_active=True,
                enable_harvesting=True
            )
            countries = region.get_all_countries()
            
            if countries:
                self.stdout.write(f"Region {region.name}: {len(countries)} countries")
                return countries
            else:
                raise CommandError(f"No countries found for region {region_code}")
                
        except HarvestRegion.DoesNotExist:
            # Fallback to hardcoded regional mappings for common regions
            self.stdout.write(
                self.style.WARNING(f"Region {region_code} not found in database, using fallback")
            )
            return self._get_fallback_region_countries(region_code)
    
    def _get_fallback_region_countries(self, region_code: str) -> List[str]:
        """Fallback regional mappings when database regions are not available."""
        # Simplified fallback mappings for common regions
        FALLBACK_REGIONS = {
            'EU': ['GBR', 'DEU', 'FRA', 'ITA', 'ESP', 'NLD', 'BEL', 'POL', 'GRC', 'PRT'],
            'NA': ['USA', 'CAN', 'MEX'],
            'AS': ['CHN', 'IND', 'JPN', 'IDN', 'PAK', 'BGD', 'VNM', 'PHL', 'TUR', 'IRN'],
            'SA': ['BRA', 'ARG', 'COL', 'PER', 'VEN', 'CHL', 'ECU', 'BOL', 'PRY', 'URY'],
            'AF': ['NGA', 'ETH', 'EGY', 'ZAF', 'KEN', 'UGA', 'DZA', 'SDN', 'MAR', 'AGO'],
            'OC': ['AUS', 'PNG', 'NZL', 'FJI', 'NCL', 'SLB', 'VUT', 'WSM', 'KIR', 'TON'],
        }
        
        if region_code in FALLBACK_REGIONS:
            countries = FALLBACK_REGIONS[region_code]
            self.stdout.write(f"Fallback region {region_code}: {len(countries)} countries")
            return countries
        else:
            raise CommandError(f"Unknown region code: {region_code}")
    
    def _get_major_regions_countries(self) -> List[str]:
        """Get countries from all major regions for global harvesting."""
        all_countries = set()
        for region_countries in [
            ['GBR', 'DEU', 'FRA', 'ITA', 'ESP', 'NLD', 'BEL', 'POL', 'GRC', 'PRT'],  # EU sample
            ['USA', 'CAN', 'MEX'],  # NA
            ['CHN', 'IND', 'JPN', 'IDN', 'PAK', 'BGD'],  # AS sample  
            ['BRA', 'ARG', 'COL', 'PER'],  # SA sample
            ['NGA', 'ETH', 'EGY', 'ZAF', 'KEN'],  # AF sample
            ['AUS', 'PNG', 'NZL'],  # OC sample
        ]:
            all_countries.update(region_countries)
        
        return sorted(list(all_countries))
    
    def _resolve_country_list(self, countries_str: str, country_mapper: CountryMapper) -> List[str]:
        """Resolve comma-separated list of countries to alpha-3 codes."""
        countries = [c.strip() for c in countries_str.split(',') if c.strip()]
        resolved_countries = []
        
        for country in countries:
            alpha3_code = country_mapper.resolve_country_identifier(country)
            
            if alpha3_code:
                resolved_countries.append(alpha3_code)
                self.stdout.write(f"  ✓ {country} → {alpha3_code}")
            else:
                self.stdout.write(
                    self.style.WARNING(f"  ✗ Could not resolve country: {country}")
                )
        
        return resolved_countries
    
    def _list_available_harvesters(self):
        """List all available harvesters with detailed information."""
        harvesters = self.registry.get_available_harvesters()
        
        if not harvesters:
            self.stdout.write(self.style.ERROR("No harvesters found!"))
            return
        
        self.stdout.write(self.style.SUCCESS(f"\nAvailable Harvesters ({len(harvesters)}):"))
        self.stdout.write("=" * 60)
        
        for code, info in harvesters.items():
            self.stdout.write(f"\n{self.style.SUCCESS(f'{code}')} ({info.name})")
            self.stdout.write(f"  Description: {info.description}")
            self.stdout.write(f"  Type: {info.source_type}")
            self.stdout.write(f"  Regions: {', '.join(info.supported_regions)}")
            self.stdout.write(f"  Categories: {', '.join(info.data_categories)}")
            self.stdout.write(f"  Auth Required: {'Yes' if info.requires_auth else 'No'}")
            self.stdout.write(f"  Update Frequency: {info.update_frequency}")
            if info.rate_limits:
                rate_info = ', '.join(f"{k}: {v}" for k, v in info.rate_limits.items())
                self.stdout.write(f"  Rate Limits: {rate_info}")
        
        self.stdout.write(f"\nUsage examples:")
        self.stdout.write(f"  # Use specific harvesters")
        available_codes = list(harvesters.keys())[:2]
        self.stdout.write(f"  python manage.py harvest_by_region --region GLOBAL --harvesters {' '.join(available_codes)}")
        self.stdout.write(f"  # Use all harvesters")
        self.stdout.write(f"  python manage.py harvest_by_region --region EU --all-harvesters")
    
    def _initialize_harvesters(self, harvester_names: List[str], target_countries: List[str]) -> Dict[str, BaseHarvester]:
        """Initialize harvesters with regional configuration."""
        harvesters = {}
        
        # Configure geographic filtering for regional harvesting
        regional_config = {
            'geo_mode': 'regional',
            'allowed_countries': target_countries,
            'enable_regional_filtering': True,
        }
        
        for name in harvester_names:
            try:
                # Use dynamic registry to create harvester instance
                harvester = self.registry.get_harvester_instance(name, regional_config)
                if harvester:
                    harvesters[name] = harvester
                    self.stdout.write(f"✓ Initialized {name} harvester")
                else:
                    self.stdout.write(
                        self.style.WARNING(f"Failed to create harvester: {name}")
                    )
                    continue
                
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f"Failed to initialize {name} harvester: {e}")
                )
                logger.exception(f"Failed to initialize {name} harvester")
        
        if not harvesters:
            raise CommandError("No harvesters could be initialized")
        
        return harvesters
    
    def _perform_dry_run(self, harvesters: Dict[str, BaseHarvester], target_countries: List[str], options: Dict[str, Any]):
        """Perform a dry run showing what would be harvested."""
        self.stdout.write(self.style.SUCCESS("=== DRY RUN MODE ==="))
        self.stdout.write(f"Target countries: {', '.join(target_countries)}")
        self.stdout.write(f"Harvesters: {', '.join(harvesters.keys())}")
        self.stdout.write(f"Operation type: {options['operation_type']}")
        self.stdout.write(f"Max results per harvester: {options['max_results']}")
        
        # Simulate harvest for each harvester
        for name, harvester in harvesters.items():
            self.stdout.write(f"\n--- {name.upper()} Harvester Dry Run ---")
            try:
                # This would be harvester-specific dry run logic
                self.stdout.write(f"Would harvest from {harvester.source_name}")
                self.stdout.write(f"Geographic filtering: {len(target_countries)} countries")
                self.stdout.write(f"Estimated datasets: 50-500 (varies by harvester)")
                
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f"Dry run failed for {name}: {e}")
                )
        
        self.stdout.write(self.style.SUCCESS("\n=== DRY RUN COMPLETE ==="))
    
    def _perform_harvest(self, harvesters: Dict[str, BaseHarvester], target_countries: List[str], 
                        options: Dict[str, Any], start_time) -> Dict[str, Any]:
        """Perform the actual harvest operation."""
        results = {
            'total_datasets_discovered': 0,
            'total_datasets_updated': 0,
            'total_datasets_failed': 0,
            'harvester_results': {},
            'regional_logs': [],
        }
        
        # Get or create region for logging (if using --region)
        harvest_region = None
        if options.get('region'):
            harvest_region = self._get_or_create_harvest_region(options['region'], target_countries)
        
        for name, harvester in harvesters.items():
            self.stdout.write(f"\n--- Starting {name.upper()} Harvest ---")
            
            # Create regional harvest log
            regional_log = self._create_regional_log(
                harvest_region, name, options['operation_type'], target_countries
            )
            
            try:
                # Perform harvester-specific harvest
                harvester_results = self._run_harvester(harvester, options)
                
                # Update results
                results['harvester_results'][name] = harvester_results
                results['total_datasets_discovered'] += harvester_results.get('discovered', 0)
                results['total_datasets_updated'] += harvester_results.get('updated', 0)
                results['total_datasets_failed'] += harvester_results.get('failed', 0)
                
                # Mark harvest log as completed
                regional_log.mark_completed(
                    datasets_updated=harvester_results.get('updated', 0),
                    datasets_failed=harvester_results.get('failed', 0)
                )
                regional_log.datasets_discovered = harvester_results.get('discovered', 0)
                regional_log.countries_processed = target_countries
                regional_log.save()
                
                results['regional_logs'].append(regional_log)
                
                self.stdout.write(
                    self.style.SUCCESS(
                        f"✓ {name} harvest completed: "
                        f"{harvester_results.get('updated', 0)} updated, "
                        f"{harvester_results.get('failed', 0)} failed"
                    )
                )
                
            except Exception as e:
                # Mark harvest log as failed
                regional_log.mark_failed(str(e))
                regional_log.countries_processed = target_countries
                regional_log.save()
                
                results['regional_logs'].append(regional_log)
                
                self.stdout.write(
                    self.style.ERROR(f"✗ {name} harvest failed: {e}")
                )
                logger.exception(f"{name} harvester failed")
        
        return results
    
    def _run_harvester(self, harvester: BaseHarvester, options: Dict[str, Any]) -> Dict[str, int]:
        """Run a specific harvester and return results."""
        try:
            # Try harvest() method first (newer interface)
            if hasattr(harvester, 'harvest'):
                results = harvester.harvest(max_results=options['max_results'])
                return {
                    'discovered': results.get('total_found', 0),
                    'updated': results.get('created', 0) + results.get('updated', 0),
                    'failed': results.get('errors', 0),
                }
            # Try harvest_datasets() method (legacy interface)
            elif hasattr(harvester, 'harvest_datasets'):
                count = harvester.harvest_datasets()
                return {
                    'discovered': count,
                    'updated': count, 
                    'failed': 0,
                }
            else:
                # No compatible interface found
                self.stdout.write(
                    self.style.ERROR(f"Harvester {getattr(harvester, 'source_name', 'Unknown')} has no compatible harvest interface")
                )
                return {'discovered': 0, 'updated': 0, 'failed': 1}
                
        except Exception as e:
            logger.exception(f"Error running harvester {harvester.source_name}")
            return {'discovered': 0, 'updated': 0, 'failed': 1}
    
    def _get_or_create_harvest_region(self, region_code: str, countries: List[str]) -> Optional[HarvestRegion]:
        """Get or create HarvestRegion for logging purposes."""
        try:
            region = HarvestRegion.objects.get(code=region_code.upper())
            return region
        except HarvestRegion.DoesNotExist:
            # For custom regions, create a temporary region for logging
            if region_code.upper() == 'GLOBAL':
                region, created = HarvestRegion.objects.get_or_create(
                    code='GLOBAL',
                    defaults={
                        'name': 'Global Region',
                        'region_type': 'global',
                        'country_codes': countries,
                        'description': 'Auto-created region for global harvesting',
                    }
                )
                return region
        except Exception as e:
            logger.warning(f"Could not create harvest region {region_code}: {e}")
        
        return None
    
    def _create_regional_log(self, region: Optional[HarvestRegion], harvester_type: str, 
                           operation_type: str, countries: List[str]) -> RegionalHarvestLog:
        """Create a regional harvest log entry."""
        # Use a default region if none provided
        if not region:
            region, _ = HarvestRegion.objects.get_or_create(
                code='CUSTOM',
                defaults={
                    'name': 'Custom Harvest Region',
                    'region_type': 'custom',
                    'country_codes': countries,
                }
            )
        
        return RegionalHarvestLog.objects.create(
            region=region,
            harvester_type=harvester_type,
            operation_type=operation_type,
            status='running',
            countries_processed=countries,
            initiated_by='management_command',
        )
    
    def _display_results_summary(self, results: Dict[str, Any], start_time):
        """Display harvest results summary."""
        duration = timezone.now() - start_time
        
        self.stdout.write(self.style.SUCCESS("\n=== REGIONAL HARVEST COMPLETE ==="))
        self.stdout.write(f"Duration: {duration}")
        self.stdout.write(f"Total datasets discovered: {results['total_datasets_discovered']}")
        self.stdout.write(f"Total datasets updated: {results['total_datasets_updated']}")
        self.stdout.write(f"Total datasets failed: {results['total_datasets_failed']}")
        
        # Show per-harvester breakdown
        self.stdout.write("\nPer-harvester results:")
        for name, harvester_results in results['harvester_results'].items():
            self.stdout.write(
                f"  {name}: {harvester_results.get('updated', 0)} updated, "
                f"{harvester_results.get('failed', 0)} failed"
            )
        
        # Show regional logs info
        if results['regional_logs']:
            self.stdout.write(f"\nRegional harvest logs created: {len(results['regional_logs'])}")
            for log in results['regional_logs']:
                self.stdout.write(
                    f"  - {log.harvester_type}: {log.status} "
                    f"({log.get_duration_display() if log.duration_seconds else 'in progress'})"
                )