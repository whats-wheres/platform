"""
Management command to populate the Country table with ISO-3166-1 country data.
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from datasets.models.normalized_schema import Country
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Populate the Country table with ISO-3166-1 country data'

    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force recreation of all countries (will delete existing)',
        )

    def handle(self, *args, **options):
        """Execute the country population command."""
        self.stdout.write(self.style.SUCCESS('Starting country population...'))

        if options['force']:
            self.stdout.write(self.style.WARNING('Deleting existing countries...'))
            Country.objects.all().delete()

        # Check if countries already exist
        existing_count = Country.objects.count()
        if existing_count > 0 and not options['force']:
            self.stdout.write(
                self.style.WARNING(
                    f'Countries already exist ({existing_count} found). '
                    'Use --force to recreate them.'
                )
            )
            return

        # ISO-3166-1 country data (comprehensive list)
        countries_data = [
            # Europe
            ('GBR', 'GB', 'United Kingdom'),
            ('FRA', 'FR', 'France'),
            ('DEU', 'DE', 'Germany'),
            ('ITA', 'IT', 'Italy'),
            ('ESP', 'ES', 'Spain'),
            ('NLD', 'NL', 'Netherlands'),
            ('BEL', 'BE', 'Belgium'),
            ('CHE', 'CH', 'Switzerland'),
            ('AUT', 'AT', 'Austria'),
            ('IRL', 'IE', 'Ireland'),
            ('PRT', 'PT', 'Portugal'),
            ('POL', 'PL', 'Poland'),
            ('CZE', 'CZ', 'Czech Republic'),
            ('HUN', 'HU', 'Hungary'),
            ('SVK', 'SK', 'Slovakia'),
            ('SVN', 'SI', 'Slovenia'),
            ('HRV', 'HR', 'Croatia'),
            ('SRB', 'RS', 'Serbia'),
            ('BGR', 'BG', 'Bulgaria'),
            ('ROU', 'RO', 'Romania'),
            ('GRC', 'GR', 'Greece'),
            ('CYP', 'CY', 'Cyprus'),
            ('MLT', 'MT', 'Malta'),
            ('LUX', 'LU', 'Luxembourg'),
            ('DNK', 'DK', 'Denmark'),
            ('SWE', 'SE', 'Sweden'),
            ('NOR', 'NO', 'Norway'),
            ('FIN', 'FI', 'Finland'),
            ('EST', 'EE', 'Estonia'),
            ('LVA', 'LV', 'Latvia'),
            ('LTU', 'LT', 'Lithuania'),
            ('ISL', 'IS', 'Iceland'),

            # North America
            ('USA', 'US', 'United States'),
            ('CAN', 'CA', 'Canada'),
            ('MEX', 'MX', 'Mexico'),
            ('GTM', 'GT', 'Guatemala'),
            ('BLZ', 'BZ', 'Belize'),
            ('SLV', 'SV', 'El Salvador'),
            ('HND', 'HN', 'Honduras'),
            ('NIC', 'NI', 'Nicaragua'),
            ('CRI', 'CR', 'Costa Rica'),
            ('PAN', 'PA', 'Panama'),

            # Asia
            ('CHN', 'CN', 'China'),
            ('IND', 'IN', 'India'),
            ('JPN', 'JP', 'Japan'),
            ('KOR', 'KR', 'South Korea'),
            ('IDN', 'ID', 'Indonesia'),
            ('THA', 'TH', 'Thailand'),
            ('VNM', 'VN', 'Vietnam'),
            ('MYS', 'MY', 'Malaysia'),
            ('SGP', 'SG', 'Singapore'),
            ('PHL', 'PH', 'Philippines'),
            ('PRK', 'KP', 'North Korea'),
            ('MNG', 'MN', 'Mongolia'),
            ('KAZ', 'KZ', 'Kazakhstan'),
            ('UZB', 'UZ', 'Uzbekistan'),
            ('TKM', 'TM', 'Turkmenistan'),
            ('KGZ', 'KG', 'Kyrgyzstan'),
            ('TJK', 'TJ', 'Tajikistan'),
            ('AFG', 'AF', 'Afghanistan'),
            ('PAK', 'PK', 'Pakistan'),
            ('BGD', 'BD', 'Bangladesh'),
            ('LKA', 'LK', 'Sri Lanka'),
            ('MDV', 'MV', 'Maldives'),
            ('BTN', 'BT', 'Bhutan'),
            ('NPL', 'NP', 'Nepal'),
            ('MMR', 'MM', 'Myanmar'),
            ('LAO', 'LA', 'Laos'),
            ('KHM', 'KH', 'Cambodia'),
            ('BRN', 'BN', 'Brunei'),
            ('TWN', 'TW', 'Taiwan'),
            ('HKG', 'HK', 'Hong Kong'),
            ('MAC', 'MO', 'Macau'),

            # Oceania
            ('AUS', 'AU', 'Australia'),
            ('NZL', 'NZ', 'New Zealand'),
            ('FJI', 'FJ', 'Fiji'),
            ('PNG', 'PG', 'Papua New Guinea'),
            ('NCL', 'NC', 'New Caledonia'),
            ('VUT', 'VU', 'Vanuatu'),
            ('SLB', 'SB', 'Solomon Islands'),
            ('PLW', 'PW', 'Palau'),
            ('FSM', 'FM', 'Micronesia'),
            ('MHL', 'MH', 'Marshall Islands'),
            ('KIR', 'KI', 'Kiribati'),
            ('NRU', 'NR', 'Nauru'),
            ('TUV', 'TV', 'Tuvalu'),
            ('WSM', 'WS', 'Samoa'),
            ('TON', 'TO', 'Tonga'),

            # Africa
            ('NGA', 'NG', 'Nigeria'),
            ('ETH', 'ET', 'Ethiopia'),
            ('EGY', 'EG', 'Egypt'),
            ('ZAF', 'ZA', 'South Africa'),
            ('KEN', 'KE', 'Kenya'),
            ('UGA', 'UG', 'Uganda'),
            ('DZA', 'DZ', 'Algeria'),
            ('SDN', 'SD', 'Sudan'),
            ('MAR', 'MA', 'Morocco'),
            ('AGO', 'AO', 'Angola'),
            ('GHA', 'GH', 'Ghana'),
            ('MOZ', 'MZ', 'Mozambique'),
            ('MDG', 'MG', 'Madagascar'),
            ('CMR', 'CM', 'Cameroon'),
            ('CIV', 'CI', 'Côte d\'Ivoire'),
            ('NER', 'NE', 'Niger'),
            ('BFA', 'BF', 'Burkina Faso'),
            ('MLI', 'ML', 'Mali'),
            ('MWI', 'MW', 'Malawi'),
            ('ZMB', 'ZM', 'Zambia'),
            ('SOM', 'SO', 'Somalia'),
            ('SEN', 'SN', 'Senegal'),
            ('TCD', 'TD', 'Chad'),
            ('ZWE', 'ZW', 'Zimbabwe'),
            ('GIN', 'GN', 'Guinea'),
            ('RWA', 'RW', 'Rwanda'),
            ('BDI', 'BI', 'Burundi'),
            ('TUN', 'TN', 'Tunisia'),
            ('SSD', 'SS', 'South Sudan'),
            ('LBR', 'LR', 'Liberia'),
            ('SLE', 'SL', 'Sierra Leone'),
            ('TGO', 'TG', 'Togo'),
            ('CAF', 'CF', 'Central African Republic'),
            ('LBY', 'LY', 'Libya'),
            ('COG', 'CG', 'Congo'),
            ('MRT', 'MR', 'Mauritania'),
            ('ERI', 'ER', 'Eritrea'),
            ('GMB', 'GM', 'Gambia'),
            ('BWA', 'BW', 'Botswana'),
            ('NAM', 'NA', 'Namibia'),
            ('GAB', 'GA', 'Gabon'),
            ('LSO', 'LS', 'Lesotho'),
            ('GNB', 'GW', 'Guinea-Bissau'),
            ('GNQ', 'GQ', 'Equatorial Guinea'),
            ('MUS', 'MU', 'Mauritius'),
            ('SWZ', 'SZ', 'Eswatini'),
            ('DJI', 'DJ', 'Djibouti'),
            ('COM', 'KM', 'Comoros'),
            ('CPV', 'CV', 'Cape Verde'),
            ('STP', 'ST', 'São Tomé and Príncipe'),
            ('SYC', 'SC', 'Seychelles'),

            # South America
            ('BRA', 'BR', 'Brazil'),
            ('ARG', 'AR', 'Argentina'),
            ('COL', 'CO', 'Colombia'),
            ('PER', 'PE', 'Peru'),
            ('VEN', 'VE', 'Venezuela'),
            ('CHL', 'CL', 'Chile'),
            ('ECU', 'EC', 'Ecuador'),
            ('BOL', 'BO', 'Bolivia'),
            ('PRY', 'PY', 'Paraguay'),
            ('URY', 'UY', 'Uruguay'),
            ('GUY', 'GY', 'Guyana'),
            ('SUR', 'SR', 'Suriname'),
            ('GUF', 'GF', 'French Guiana'),
        ]

        self.stdout.write(f'Creating {len(countries_data)} countries...')

        with transaction.atomic():
            countries_created = 0
            for alpha_3, alpha_2, name in countries_data:
                try:
                    country, created = Country.objects.get_or_create(
                        alpha_3=alpha_3,
                        defaults={
                            'alpha_2': alpha_2,
                            'name': name,
                        }
                    )
                    if created:
                        countries_created += 1
                        logger.debug(f"Created country: {name} ({alpha_3})")
                    else:
                        logger.debug(f"Country already exists: {name} ({alpha_3})")

                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Failed to create country {name} ({alpha_3}): {e}')
                    )

        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully created {countries_created} countries. '
                f'Total countries in database: {Country.objects.count()}'
            )
        )