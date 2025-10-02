"""
Django management command to discover and manage CSW endpoints.

This command provides comprehensive CSW endpoint discovery functionality
including domain scanning, validation, and harvester configuration generation.

Usage examples:
    python manage.py discover_csw_endpoints --domains "inspire.eu,data.gov.uk"
    python manage.py discover_csw_endpoints --geoportal-scan --countries "UK,DE,FR"
    python manage.py discover_csw_endpoints --validate-existing
    python manage.py discover_csw_endpoints --generate-configs --quality-threshold 60
"""

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.db import transaction
from typing import List, Dict, Any, Optional
import logging

from datasets.services.csw_discovery_engine import CSWDiscoveryEngine
from datasets.harvesters.auto_harvester_factory import AutoHarvesterFactory
from datasets.harvesters.registry import get_harvester_registry
from core.models import DataSource, HarvestJob, HarvestJobLog
from datasets.models.normalized_schema import ProcessingLog

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = """
    Discover and manage CSW (Catalog Service for Web) endpoints for automated harvesting.

    This command can:
    - Discover CSW endpoints by scanning domains
    - Scan known geoportal networks for CSW services
    - Validate discovered endpoints
    - Generate harvester configurations automatically
    - Manage existing discovered endpoints
    """

    def __init__(self):
        super().__init__()
        self.discovery_engine = CSWDiscoveryEngine()
        self.harvester_factory = AutoHarvesterFactory()

    def add_arguments(self, parser):
        # Discovery operations
        discovery_group = parser.add_argument_group('Discovery Operations')
        discovery_group.add_argument(
            '--domains',
            type=str,
            help='Comma-separated list of domains to scan for CSW endpoints'
        )
        discovery_group.add_argument(
            '--geoportal-scan',
            action='store_true',
            help='Scan known geoportal networks for CSW endpoints'
        )
        discovery_group.add_argument(
            '--countries',
            type=str,
            help='Comma-separated list of country codes for geoportal scanning (e.g., "UK,DE,FR")'
        )
        discovery_group.add_argument(
            '--deep-scan',
            action='store_true',
            help='Perform deep scanning beyond common CSW paths'
        )

        # Validation operations
        validation_group = parser.add_argument_group('Validation Operations')
        validation_group.add_argument(
            '--validate-existing',
            action='store_true',
            help='Re-validate all existing discovered endpoints'
        )
        validation_group.add_argument(
            '--validate-url',
            type=str,
            help='Validate a specific CSW endpoint URL'
        )

        # Configuration generation
        config_group = parser.add_argument_group('Configuration Generation')
        config_group.add_argument(
            '--generate-configs',
            action='store_true',
            help='Generate harvester configurations for valid endpoints'
        )
        config_group.add_argument(
            '--quality-threshold',
            type=int,
            default=50,
            help='Minimum quality score for configuration generation (default: 50)'
        )
        config_group.add_argument(
            '--force-regenerate',
            action='store_true',
            help='Force regeneration of existing configurations'
        )

        # Management operations
        management_group = parser.add_argument_group('Management Operations')
        management_group.add_argument(
            '--list-endpoints',
            action='store_true',
            help='List all discovered CSW endpoints'
        )
        management_group.add_argument(
            '--list-configs',
            action='store_true',
            help='List all generated harvester configurations'
        )
        management_group.add_argument(
            '--enable-harvest',
            type=str,
            help='Enable harvesting for endpoint (by domain or URL)'
        )
        management_group.add_argument(
            '--disable-harvest',
            type=str,
            help='Disable harvesting for endpoint (by domain or URL)'
        )

        # General options
        parser.add_argument(
            '--max-workers',
            type=int,
            default=5,
            help='Maximum concurrent workers for discovery operations (default: 5)'
        )
        parser.add_argument(
            '--timeout',
            type=int,
            default=30,
            help='Request timeout in seconds (default: 30)'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes'
        )

    def handle(self, *args, **options):
        # Configure discovery engine
        self.discovery_engine.max_workers = options['max_workers']
        self.discovery_engine.timeout_seconds = options['timeout']

        try:
            # Handle different operations
            if options['domains']:
                self._handle_domain_discovery(options)
            elif options['geoportal_scan']:
                self._handle_geoportal_discovery(options)
            elif options['validate_existing']:
                self._handle_existing_validation(options)
            elif options['validate_url']:
                self._handle_url_validation(options)
            elif options['generate_configs']:
                self._handle_config_generation(options)
            elif options['list_endpoints']:
                self._handle_list_endpoints(options)
            elif options['list_configs']:
                self._handle_list_configs(options)
            elif options['enable_harvest']:
                self._handle_enable_harvest(options)
            elif options['disable_harvest']:
                self._handle_disable_harvest(options)
            else:
                self.print_usage()

        except Exception as e:
            logger.exception("Error in CSW discovery command")
            raise CommandError(f"Command failed: {str(e)}")

    def _handle_domain_discovery(self, options):
        """Handle domain-based CSW discovery"""
        domains = [d.strip() for d in options['domains'].split(',')]
        deep_scan = options.get('deep_scan', False)
        dry_run = options.get('dry_run', False)

        self.stdout.write(f"Discovering CSW endpoints for domains: {', '.join(domains)}")
        if deep_scan:
            self.stdout.write("Deep scanning enabled")

        if dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN - No changes will be made"))
            # Show what would be discovered
            for domain in domains:
                self.stdout.write(f"  - Would scan domain: {domain}")
                self.stdout.write(f"    - Common CSW paths: {len(self.discovery_engine.COMMON_CSW_PATHS)} patterns")
                if deep_scan:
                    self.stdout.write(f"    - Deep scan: Additional path discovery enabled")
            return

        # Execute discovery for each domain
        all_discovered = []

        for domain in domains:
            self.stdout.write(f"\n🔍 Discovering CSW endpoints for: {domain}")
            try:
                discovered = self.discovery_engine.discover_domain_csw_endpoints(domain, deep_scan)
                all_discovered.extend(discovered)

                self.stdout.write(self.style.SUCCESS(
                    f"  ✅ Found {len(discovered)} valid CSW endpoints"
                ))

                for data_source in discovered:
                    self.stdout.write(f"    - {data_source.name}: {data_source.base_url}")

            except Exception as e:
                self.stdout.write(self.style.ERROR(f"  ❌ Error discovering {domain}: {e}"))
                logger.exception(f"Error discovering domain {domain}")

        # Summary
        self.stdout.write(f"\n📊 Discovery Summary:")
        self.stdout.write(f"  - Total domains scanned: {len(domains)}")
        self.stdout.write(f"  - Total CSW endpoints found: {len(all_discovered)}")

        # Group by template type for analysis
        if all_discovered:
            factory = AutoHarvesterFactory()
            templates = {}
            for ds in all_discovered:
                template = factory._select_harvester_template(ds)
                templates[template] = templates.get(template, 0) + 1

            self.stdout.write(f"  - Endpoint types:")
            for template, count in templates.items():
                self.stdout.write(f"    - {template}: {count}")

        # Generate configurations if requested
        if options.get('generate_configs') and all_discovered:
            self._generate_configs_for_data_sources(all_discovered, options)

    def _handle_geoportal_discovery(self, options):
        """Handle geoportal network discovery"""
        countries = None
        if options.get('countries'):
            countries = [c.strip().upper() for c in options['countries'].split(',')]

        dry_run = options.get('dry_run', False)

        self.stdout.write("Discovering CSW endpoints from geoportal networks")
        if countries:
            self.stdout.write(f"Focusing on countries: {', '.join(countries)}")

        if dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN - No changes will be made"))
            # Show what would be discovered
            known_networks = [
                'inspire-geoportal.ec.europa.eu',
                'data.gov.uk',
                'geonetwork.dcat-ap.de',
                'nationaalgeoregister.nl',
                'metadata.geo.be'
            ]
            self.stdout.write(f"  - Would scan {len(known_networks)} known geoportal networks")
            if countries:
                self.stdout.write(f"  - Filtered by countries: {', '.join(countries)}")
            return

        # Execute geoportal discovery
        try:
            data_sources = self.discovery_engine.discover_geoportal_networks(countries)

            self.stdout.write(self.style.SUCCESS(
                f"Discovered {len(data_sources)} CSW endpoints from geoportal networks"
            ))

            # List discovered endpoints
            for data_source in data_sources:
                self.stdout.write(f"  - {data_source.name}: {data_source.base_url}")

            # Generate configurations if requested
            if options.get('generate_configs') and data_sources:
                self._generate_configs_for_data_sources(data_sources, options)

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error in geoportal discovery: {e}"))
            logger.exception("Error in geoportal discovery")

    def _handle_existing_validation(self, options):
        """Handle validation of existing CSW endpoints"""
        dry_run = options.get('dry_run', False)

        # Get existing CSW DataSources
        csw_sources = DataSource.objects.filter(source_type='CSW')
        total_count = csw_sources.count()

        self.stdout.write(f"Re-validating {total_count} existing CSW DataSources")

        if dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN - No validation will be performed"))
            for data_source in csw_sources[:10]:  # Show first 10
                self.stdout.write(f"  - Would validate: {data_source.base_url} ({data_source.name})")
            if total_count > 10:
                self.stdout.write(f"  - ... and {total_count - 10} more")
            return

        if total_count == 0:
            self.stdout.write("No existing CSW endpoints found to validate")
            return

        # Validate endpoints
        validated_count = 0
        failed_count = 0

        with self.progress_bar(total_count) as progress:
            for data_source in csw_sources:
                try:
                    validation_result = self.discovery_engine.validate_endpoint(data_source.base_url)

                    if validation_result:
                        # Update DataSource with validation results
                        data_source.is_active = True
                        data_source.last_harvested = timezone.now()

                        # Update metadata if available
                        if validation_result.get('title'):
                            data_source.name = validation_result['title']
                        if validation_result.get('description'):
                            data_source.description = validation_result['description']

                        data_source.save()
                        validated_count += 1

                        # Log successful validation
                        ProcessingLog.objects.create(
                            operation='csw_endpoint_validation',
                            status='success',
                            details={
                                'endpoint_url': data_source.base_url,
                                'validation_details': validation_result
                            }
                        )

                    else:
                        data_source.is_active = False
                        data_source.save()
                        failed_count += 1

                        # Log failed validation
                        ProcessingLog.objects.create(
                            operation='csw_endpoint_validation',
                            status='error',
                            details={
                                'endpoint_url': data_source.base_url,
                                'error': 'Validation failed'
                            }
                        )

                except Exception as e:
                    logger.error(f"Error validating {data_source.base_url}: {e}")
                    failed_count += 1

                progress.update(1)

        self.stdout.write(self.style.SUCCESS(
            f"Validation complete: {validated_count} valid, {failed_count} failed"
        ))

    def _handle_url_validation(self, options):
        """Handle validation of a specific URL"""
        url = options['validate_url']
        dry_run = options.get('dry_run', False)

        self.stdout.write(f"Validating CSW endpoint: {url}")

        if dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN - No validation will be performed"))
            return

        try:
            validation_result = self.discovery_engine.validate_endpoint(url)

            if validation_result:
                self.stdout.write(self.style.SUCCESS("✅ Endpoint is valid"))

                # Display validation details
                self.stdout.write(f"  - Title: {validation_result.get('title', 'Unknown')}")
                self.stdout.write(f"  - Description: {validation_result.get('description', 'No description')}")
                self.stdout.write(f"  - Keywords: {', '.join(validation_result.get('keywords', []))}")
                self.stdout.write(f"  - Status: {validation_result.get('status', 'unknown')}")

                # Check if endpoint already exists as DataSource
                existing = DataSource.objects.filter(base_url=url, source_type='CSW').first()
                if existing:
                    self.stdout.write(f"\n📋 Endpoint exists in database as: {existing.name}")
                    self.stdout.write(f"   - Active: {existing.is_active}")
                    self.stdout.write(f"   - Last harvested: {existing.last_harvested or 'Never'}")
                else:
                    self.stdout.write("\n💡 Endpoint not in database. Run discovery to add it.")

                # Show what harvester template would be used
                factory = AutoHarvesterFactory()
                temp_source = DataSource(name=validation_result.get('title', 'Test'), base_url=url, source_type='CSW')
                template = factory._select_harvester_template(temp_source)
                self.stdout.write(f"   - Would use template: {template}")

            else:
                self.stdout.write(self.style.ERROR("❌ Endpoint is not valid"))

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"❌ Validation failed: {e}"))

    def _handle_config_generation(self, options):
        """Handle harvester configuration generation"""
        force_regenerate = options.get('force_regenerate', False)
        dry_run = options.get('dry_run', False)

        # Get CSW DataSources that are active
        csw_sources = DataSource.objects.filter(
            source_type='CSW',
            is_active=True
        )

        total_count = csw_sources.count()

        self.stdout.write(f"Generating harvester configurations for {total_count} CSW endpoints")

        if dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN - No configurations will be generated"))
            for data_source in csw_sources[:10]:  # Show first 10
                self.stdout.write(f"  - Would generate config for: {data_source.base_url} ({data_source.name})")
            if total_count > 10:
                self.stdout.write(f"  - ... and {total_count - 10} more")
            return

        if total_count == 0:
            self.stdout.write("No active CSW endpoints found for configuration generation")
            return

        # Generate configurations
        configs = self.harvester_factory.batch_generate_configs(list(csw_sources))

        self.stdout.write(self.style.SUCCESS(
            f"Generated {len(configs)} harvester configurations"
        ))

        # Show configuration summary by template type
        template_counts = {}
        for config in configs:
            template = config.get('template_used', 'unknown')
            template_counts[template] = template_counts.get(template, 0) + 1

        self.stdout.write("Configuration summary by template:")
        for template, count in template_counts.items():
            self.stdout.write(f"  - {template}: {count}")

    def _handle_list_endpoints(self, options):
        """Handle listing of CSW DataSources"""
        csw_sources = DataSource.objects.filter(source_type='CSW').order_by('-last_harvested', 'name')
        total_count = csw_sources.count()

        self.stdout.write(f"CSW DataSources ({total_count} total):")
        self.stdout.write("")

        if total_count == 0:
            self.stdout.write("No CSW endpoints found in database")
            return

        # Group by active status
        active_count = csw_sources.filter(is_active=True).count()
        inactive_count = total_count - active_count

        self.stdout.write("Status summary:")
        self.stdout.write(f"  - Active: {active_count}")
        self.stdout.write(f"  - Inactive: {inactive_count}")
        self.stdout.write("")

        # Show harvester registry integration
        registry = get_harvester_registry()
        auto_harvesters = registry.get_auto_discovered_harvesters()
        self.stdout.write(f"Auto-discovered harvesters in registry: {len(auto_harvesters)}")
        self.stdout.write("")

        # List endpoints
        self.stdout.write("CSW DataSources:")
        for data_source in csw_sources[:20]:
            status_symbol = "✅" if data_source.is_active else "❌"
            last_harvest = data_source.last_harvested.strftime('%Y-%m-%d') if data_source.last_harvested else "Never"

            self.stdout.write(f"  {status_symbol} {data_source.name}")
            self.stdout.write(f"      URL: {data_source.base_url}")
            self.stdout.write(f"      Last harvest: {last_harvest}")

            # Show what template would be used
            factory = AutoHarvesterFactory()
            template = factory._select_harvester_template(data_source)
            self.stdout.write(f"      Template: {template}")
            self.stdout.write("")

    def _handle_list_configs(self, options):
        """Handle listing of harvester configurations"""
        registry = get_harvester_registry()

        # Get all available harvesters
        all_harvesters = registry.get_available_harvesters()
        auto_harvesters = registry.get_auto_discovered_harvesters()
        static_harvesters = registry.get_static_harvesters()

        self.stdout.write(f"Harvester Registry Summary:")
        self.stdout.write(f"  - Total harvesters: {len(all_harvesters)}")
        self.stdout.write(f"  - Auto-discovered: {len(auto_harvesters)}")
        self.stdout.write(f"  - Static harvesters: {len(static_harvesters)}")
        self.stdout.write("")

        if auto_harvesters:
            self.stdout.write("Auto-discovered CSW harvesters:")
            for code, harvester_info in auto_harvesters.items():
                status_symbol = "✅" if code.startswith('auto_') else "🔧"

                self.stdout.write(f"  {status_symbol} {code}")
                self.stdout.write(f"      Name: {harvester_info.name}")
                self.stdout.write(f"      Type: {harvester_info.source_type}")
                self.stdout.write(f"      URL: {harvester_info.base_url}")
                self.stdout.write(f"      Regions: {', '.join(harvester_info.supported_regions)}")
                self.stdout.write("")
        else:
            self.stdout.write("No auto-discovered harvesters found")
            self.stdout.write("Run discovery commands to populate the registry")

    def _handle_enable_harvest(self, options):
        """Handle enabling harvest for a CSW DataSource"""
        identifier = options['enable_harvest']
        dry_run = options.get('dry_run', False)

        # Find DataSource by domain or URL
        data_source = self._find_data_source(identifier)
        if not data_source:
            raise CommandError(f"CSW DataSource not found: {identifier}")

        self.stdout.write(f"Enabling harvest for: {data_source.base_url} ({data_source.name})")

        if dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN - No changes will be made"))
            return

        data_source.is_active = True
        data_source.save()

        self.stdout.write(self.style.SUCCESS("✅ Harvest enabled"))

    def _handle_disable_harvest(self, options):
        """Handle disabling harvest for a CSW DataSource"""
        identifier = options['disable_harvest']
        dry_run = options.get('dry_run', False)

        # Find DataSource by domain or URL
        data_source = self._find_data_source(identifier)
        if not data_source:
            raise CommandError(f"CSW DataSource not found: {identifier}")

        self.stdout.write(f"Disabling harvest for: {data_source.base_url} ({data_source.name})")

        if dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN - No changes will be made"))
            return

        data_source.is_active = False
        data_source.save()

        self.stdout.write(self.style.SUCCESS("❌ Harvest disabled"))

    def _find_data_source(self, identifier: str) -> Optional[DataSource]:
        """Find CSW DataSource by domain or URL"""
        # Try exact URL match first
        data_source = DataSource.objects.filter(base_url=identifier, source_type='CSW').first()
        if data_source:
            return data_source

        # Try name match
        data_source = DataSource.objects.filter(name__icontains=identifier, source_type='CSW').first()
        if data_source:
            return data_source

        # Try domain match in URL
        csw_sources = DataSource.objects.filter(source_type='CSW')
        for ds in csw_sources:
            if identifier.lower() in ds.base_url.lower():
                return ds

        return None

    def _generate_configs_for_data_sources(self, data_sources, options):
        """Generate configurations for a list of DataSources"""
        if not data_sources:
            return

        try:
            configs = self.harvester_factory.batch_generate_configs(data_sources)

            self.stdout.write(self.style.SUCCESS(
                f"Generated {len(configs)} harvester configurations"
            ))

            # Show template distribution
            template_counts = {}
            for config in configs:
                template = config.get('template_used', 'unknown')
                template_counts[template] = template_counts.get(template, 0) + 1

            self.stdout.write("Template distribution:")
            for template, count in template_counts.items():
                self.stdout.write(f"  - {template}: {count}")

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error generating configurations: {e}"))


    def progress_bar(self, total):
        """Simple progress bar context manager"""
        class ProgressBar:
            def __init__(self, total, stdout):
                self.total = total
                self.current = 0
                self.stdout = stdout

            def update(self, increment=1):
                self.current += increment
                if self.current % 10 == 0 or self.current == self.total:
                    self.stdout.write(f"Progress: {self.current}/{self.total} ({100*self.current//self.total}%)")

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_val, exc_tb):
                if self.current < self.total:
                    self.stdout.write(f"Progress: {self.current}/{self.total} (incomplete)")

        return ProgressBar(total, self.stdout)

    def print_usage(self):
        """Print usage examples"""
        self.stdout.write("CSW Discovery Command Usage Examples:")
        self.stdout.write("")
        self.stdout.write("Discover endpoints by domain:")
        self.stdout.write("  python manage.py discover_csw_endpoints --domains 'inspire.eu,data.gov.uk'")
        self.stdout.write("")
        self.stdout.write("Scan geoportal networks:")
        self.stdout.write("  python manage.py discover_csw_endpoints --geoportal-scan --countries 'UK,DE,FR'")
        self.stdout.write("")
        self.stdout.write("Validate all existing endpoints:")
        self.stdout.write("  python manage.py discover_csw_endpoints --validate-existing")
        self.stdout.write("")
        self.stdout.write("Generate harvester configurations:")
        self.stdout.write("  python manage.py discover_csw_endpoints --generate-configs --quality-threshold 60")
        self.stdout.write("")
        self.stdout.write("List discovered endpoints:")
        self.stdout.write("  python manage.py discover_csw_endpoints --list-endpoints")
        self.stdout.write("")
        self.stdout.write("For more options, use: --help")