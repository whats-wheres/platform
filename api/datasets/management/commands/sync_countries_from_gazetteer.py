"""
Management command to sync Country table with GlobalGazetteer data.

This command finds missing countries in the Country reference table by comparing
with the GlobalGazetteer data source and populates them with proper alpha-2/alpha-3 codes.
"""

import logging
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from datasets.models.normalized_schema import Country
from datasets.models import GlobalGazetteer
from datasets.services.global_country_detection import get_country_detection_service

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Sync Country table with GlobalGazetteer data to populate missing countries'

    def add_arguments(self, parser):
        """Add command arguments."""
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be added without making changes',
        )

        parser.add_argument(
            '--force',
            action='store_true',
            help='Update existing countries with new data from GlobalGazetteer',
        )

    def handle(self, *args, **options):
        """Main command handler."""
        self.dry_run = options['dry_run']
        self.force = options['force']

        self.stdout.write("Starting country synchronisation...")

        # Get country data from GlobalGazetteer
        try:
            country_service = get_country_detection_service()
            gazetteer_countries = country_service.get_available_countries()
            self.stdout.write(f"✓ Found {len(gazetteer_countries)} countries in GlobalGazetteer")
        except Exception as e:
            raise CommandError(f"Failed to get countries from GlobalGazetteer: {e}")

        # Get existing countries from Country table
        existing_countries = set(Country.objects.values_list('alpha_2', flat=True))
        self.stdout.write(f"✓ Found {len(existing_countries)} countries in Country table")

        # Find missing countries
        gazetteer_codes = {c['country_code'] for c in gazetteer_countries}
        missing_codes = gazetteer_codes - existing_countries

        if not missing_codes:
            self.stdout.write(self.style.SUCCESS("✓ No missing countries found - Country table is up to date"))
            return

        self.stdout.write(f"Found {len(missing_codes)} missing countries: {sorted(missing_codes)}")

        if self.dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN MODE - No changes will be made"))
            self._show_missing_countries(gazetteer_countries, missing_codes)
            return

        # Create missing countries
        created_count = 0
        updated_count = 0
        errors = 0

        with transaction.atomic():
            for country_data in gazetteer_countries:
                country_code = country_data['country_code']

                if country_code in missing_codes or self.force:
                    try:
                        alpha_3 = self._get_alpha_3_code(country_code)

                        if country_code in missing_codes:
                            # Create new country
                            country = Country.objects.create(
                                alpha_2=country_code,
                                alpha_3=alpha_3,
                                name=country_data['country_name']
                            )
                            created_count += 1
                            logger.info(f"Created country: {country_code} - {country_data['country_name']}")
                        elif self.force:
                            # Update existing country
                            country, created = Country.objects.update_or_create(
                                alpha_2=country_code,
                                defaults={
                                    'alpha_3': alpha_3,
                                    'name': country_data['country_name']
                                }
                            )
                            if not created:
                                updated_count += 1
                                logger.info(f"Updated country: {country_code} - {country_data['country_name']}")
                            else:
                                created_count += 1

                    except Exception as e:
                        errors += 1
                        logger.error(f"Error processing country {country_code}: {e}")
                        self.stdout.write(
                            self.style.WARNING(f"  Error processing {country_code}: {e}")
                        )

        # Summary
        self.stdout.write("\n" + "="*50)
        self.stdout.write(self.style.SUCCESS("✓ Country synchronisation completed"))
        self.stdout.write(f"  Countries created: {created_count}")
        if self.force:
            self.stdout.write(f"  Countries updated: {updated_count}")
        self.stdout.write(f"  Errors: {errors}")

        # Verify final state
        final_count = Country.objects.count()
        self.stdout.write(f"  Total countries in table: {final_count}")

    def _show_missing_countries(self, gazetteer_countries, missing_codes):
        """Show analysis of missing countries in dry run mode."""
        self.stdout.write("\nMissing countries that would be added:")
        self.stdout.write("-" * 60)

        missing_countries = [c for c in gazetteer_countries if c['country_code'] in missing_codes]
        for country in sorted(missing_countries, key=lambda x: x['country_name']):
            alpha_3 = self._get_alpha_3_code(country['country_code'])
            self.stdout.write(
                f"  {country['country_code']:3} | {alpha_3:3} | {country['country_name']}"
            )

    def _get_alpha_3_code(self, alpha_2_code):
        """
        Convert alpha-2 code to alpha-3 code using ISO 3166-1 standard.

        This is a basic mapping for common countries. For production,
        you might want to use a more comprehensive library like pycountry.
        """
        # Common country code mappings
        alpha_2_to_3 = {
            'AD': 'AND', 'AE': 'ARE', 'AF': 'AFG', 'AG': 'ATG', 'AI': 'AIA',
            'AL': 'ALB', 'AM': 'ARM', 'AO': 'AGO', 'AQ': 'ATA', 'AR': 'ARG',
            'AS': 'ASM', 'AT': 'AUT', 'AU': 'AUS', 'AW': 'ABW', 'AX': 'ALA',
            'AZ': 'AZE', 'BA': 'BIH', 'BB': 'BRB', 'BD': 'BGD', 'BE': 'BEL',
            'BF': 'BFA', 'BG': 'BGR', 'BH': 'BHR', 'BI': 'BDI', 'BJ': 'BEN',
            'BL': 'BLM', 'BM': 'BMU', 'BN': 'BRN', 'BO': 'BOL', 'BQ': 'BES',
            'BR': 'BRA', 'BS': 'BHS', 'BT': 'BTN', 'BV': 'BVT', 'BW': 'BWA',
            'BY': 'BLR', 'BZ': 'BLZ', 'CA': 'CAN', 'CC': 'CCK', 'CD': 'COD',
            'CF': 'CAF', 'CG': 'COG', 'CH': 'CHE', 'CI': 'CIV', 'CK': 'COK',
            'CL': 'CHL', 'CM': 'CMR', 'CN': 'CHN', 'CO': 'COL', 'CR': 'CRI',
            'CU': 'CUB', 'CV': 'CPV', 'CW': 'CUW', 'CX': 'CXR', 'CY': 'CYP',
            'CZ': 'CZE', 'DE': 'DEU', 'DJ': 'DJI', 'DK': 'DNK', 'DM': 'DMA',
            'DO': 'DOM', 'DZ': 'DZA', 'EC': 'ECU', 'EE': 'EST', 'EG': 'EGY',
            'EH': 'ESH', 'ER': 'ERI', 'ES': 'ESP', 'ET': 'ETH', 'FI': 'FIN',
            'FJ': 'FJI', 'FK': 'FLK', 'FM': 'FSM', 'FO': 'FRO', 'FR': 'FRA',
            'GA': 'GAB', 'GB': 'GBR', 'GD': 'GRD', 'GE': 'GEO', 'GF': 'GUF',
            'GG': 'GGY', 'GH': 'GHA', 'GI': 'GIB', 'GL': 'GRL', 'GM': 'GMB',
            'GN': 'GIN', 'GP': 'GLP', 'GQ': 'GNQ', 'GR': 'GRC', 'GS': 'SGS',
            'GT': 'GTM', 'GU': 'GUM', 'GW': 'GNB', 'GY': 'GUY', 'HK': 'HKG',
            'HM': 'HMD', 'HN': 'HND', 'HR': 'HRV', 'HT': 'HTI', 'HU': 'HUN',
            'ID': 'IDN', 'IE': 'IRL', 'IL': 'ISR', 'IM': 'IMN', 'IN': 'IND',
            'IO': 'IOT', 'IQ': 'IRQ', 'IR': 'IRN', 'IS': 'ISL', 'IT': 'ITA',
            'JE': 'JEY', 'JM': 'JAM', 'JO': 'JOR', 'JP': 'JPN', 'KE': 'KEN',
            'KG': 'KGZ', 'KH': 'KHM', 'KI': 'KIR', 'KM': 'COM', 'KN': 'KNA',
            'KP': 'PRK', 'KR': 'KOR', 'KW': 'KWT', 'KY': 'CYM', 'KZ': 'KAZ',
            'LA': 'LAO', 'LB': 'LBN', 'LC': 'LCA', 'LI': 'LIE', 'LK': 'LKA',
            'LR': 'LBR', 'LS': 'LSO', 'LT': 'LTU', 'LU': 'LUX', 'LV': 'LVA',
            'LY': 'LBY', 'MA': 'MAR', 'MC': 'MCO', 'MD': 'MDA', 'ME': 'MNE',
            'MF': 'MAF', 'MG': 'MDG', 'MH': 'MHL', 'MK': 'MKD', 'ML': 'MLI',
            'MM': 'MMR', 'MN': 'MNG', 'MO': 'MAC', 'MP': 'MNP', 'MQ': 'MTQ',
            'MR': 'MRT', 'MS': 'MSR', 'MT': 'MLT', 'MU': 'MUS', 'MV': 'MDV',
            'MW': 'MWI', 'MX': 'MEX', 'MY': 'MYS', 'MZ': 'MOZ', 'NA': 'NAM',
            'NC': 'NCL', 'NE': 'NER', 'NF': 'NFK', 'NG': 'NGA', 'NI': 'NIC',
            'NL': 'NLD', 'NO': 'NOR', 'NP': 'NPL', 'NR': 'NRU', 'NU': 'NIU',
            'NZ': 'NZL', 'OM': 'OMN', 'PA': 'PAN', 'PE': 'PER', 'PF': 'PYF',
            'PG': 'PNG', 'PH': 'PHL', 'PK': 'PAK', 'PL': 'POL', 'PM': 'SPM',
            'PN': 'PCN', 'PR': 'PRI', 'PS': 'PSE', 'PT': 'PRT', 'PW': 'PLW',
            'PY': 'PRY', 'QA': 'QAT', 'RE': 'REU', 'RO': 'ROU', 'RS': 'SRB',
            'RU': 'RUS', 'RW': 'RWA', 'SA': 'SAU', 'SB': 'SLB', 'SC': 'SYC',
            'SD': 'SDN', 'SE': 'SWE', 'SG': 'SGP', 'SH': 'SHN', 'SI': 'SVN',
            'SJ': 'SJM', 'SK': 'SVK', 'SL': 'SLE', 'SM': 'SMR', 'SN': 'SEN',
            'SO': 'SOM', 'SR': 'SUR', 'SS': 'SSD', 'ST': 'STP', 'SV': 'SLV',
            'SX': 'SXM', 'SY': 'SYR', 'SZ': 'SWZ', 'TC': 'TCA', 'TD': 'TCD',
            'TF': 'ATF', 'TG': 'TGO', 'TH': 'THA', 'TJ': 'TJK', 'TK': 'TKL',
            'TL': 'TLS', 'TM': 'TKM', 'TN': 'TUN', 'TO': 'TON', 'TR': 'TUR',
            'TT': 'TTO', 'TV': 'TUV', 'TW': 'TWN', 'TZ': 'TZA', 'UA': 'UKR',
            'UG': 'UGA', 'UM': 'UMI', 'US': 'USA', 'UY': 'URY', 'UZ': 'UZB',
            'VA': 'VAT', 'VC': 'VCT', 'VE': 'VEN', 'VG': 'VGB', 'VI': 'VIR',
            'VN': 'VNM', 'VU': 'VUT', 'WF': 'WLF', 'WS': 'WSM', 'XK': 'XKX',
            'YE': 'YEM', 'YT': 'MYT', 'ZA': 'ZAF', 'ZM': 'ZMB', 'ZW': 'ZWE'
        }

        return alpha_2_to_3.get(alpha_2_code, alpha_2_code + '?')  # Fallback for unknown codes