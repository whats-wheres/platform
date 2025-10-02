import logging
from typing import List, Dict, Optional
from decimal import Decimal
from django.contrib.gis.geos import GEOSGeometry
from django.db import transaction

from ..models.normalized_schema import Country
# Import at runtime to avoid circular imports
from .normalized_dataset_parts import DatasetCountryData

logger = logging.getLogger(__name__)


class CountryMapper:
    """Utilities to handle country code conversion and country relationship mapping."""
    
    # Common country name aliases and variations
    # Maps common names, abbreviations, and alternatives to ISO alpha-3 codes
    COUNTRY_NAME_ALIASES = {
        # Common abbreviations and alternative names
        'uk': 'GBR',
        'britain': 'GBR', 
        'great britain': 'GBR',
        'united kingdom': 'GBR',
        'england': 'GBR',
        'scotland': 'GBR',
        'wales': 'GBR',
        'northern ireland': 'GBR',
        
        'usa': 'USA',
        'united states': 'USA',
        'united states of america': 'USA',
        'america': 'USA',
        'us': 'USA',
        
        'uae': 'ARE',
        'united arab emirates': 'ARE',
        'emirates': 'ARE',
        
        'russia': 'RUS',
        'russian federation': 'RUS',
        
        'south korea': 'KOR',
        'republic of korea': 'KOR',
        's korea': 'KOR',
        
        'north korea': 'PRK',
        'democratic people\'s republic of korea': 'PRK',
        'n korea': 'PRK',
        'dprk': 'PRK',
        
        'china': 'CHN',
        'people\'s republic of china': 'CHN',
        'prc': 'CHN',
        
        'taiwan': 'TWN',
        'republic of china': 'TWN',
        'chinese taipei': 'TWN',
        
        'vietnam': 'VNM',
        'viet nam': 'VNM',
        
        'bosnia': 'BIH',
        'bosnia and herzegovina': 'BIH',
        'bosnia & herzegovina': 'BIH',
        
        'macedonia': 'MKD',
        'north macedonia': 'MKD',
        'former yugoslav republic of macedonia': 'MKD',
        'fyrom': 'MKD',
        
        'czech republic': 'CZE',
        'czechia': 'CZE',
        
        'slovak republic': 'SVK',
        'slovakia': 'SVK',
        
        'holland': 'NLD',
        'netherlands': 'NLD',
        
        'myanmar': 'MMR',
        'burma': 'MMR',
        
        'ivory coast': 'CIV',
        'côte d\'ivoire': 'CIV',
        'cote d\'ivoire': 'CIV',
        
        'cape verde': 'CPV',
        'cabo verde': 'CPV',
        
        'east timor': 'TLS',
        'timor-leste': 'TLS',
        
        'swaziland': 'SWZ',
        'eswatini': 'SWZ',
        
        'vatican': 'VAT',
        'vatican city': 'VAT',
        'holy see': 'VAT',
        
        'congo': 'COG',  # Republic of the Congo
        'republic of the congo': 'COG',
        'congo brazzaville': 'COG',
        
        'democratic republic of the congo': 'COD',
        'congo kinshasa': 'COD',
        'drc': 'COD',
        'zaire': 'COD',
        
        'guinea bissau': 'GNB',
        'guinea-bissau': 'GNB',
        
        'equatorial guinea': 'GNQ',
        
        'papua new guinea': 'PNG',
        'png': 'PNG',
        
        'saint lucia': 'LCA',
        'st lucia': 'LCA',
        
        'saint vincent and the grenadines': 'VCT',
        'st vincent and the grenadines': 'VCT',
        'saint vincent': 'VCT',
        'st vincent': 'VCT',
        
        'saint kitts and nevis': 'KNA',
        'st kitts and nevis': 'KNA',
        'saint kitts': 'KNA',
        'st kitts': 'KNA',
        
        'trinidad and tobago': 'TTO',
        'trinidad & tobago': 'TTO',
        'trinidad': 'TTO',
        
        'antigua and barbuda': 'ATG',
        'antigua & barbuda': 'ATG',
        'antigua': 'ATG',
        
        'sao tome and principe': 'STP',
        'são tomé and príncipe': 'STP',
        'sao tome': 'STP',
        
        'solomon islands': 'SLB',
        
        'marshall islands': 'MHL',
        
        'federated states of micronesia': 'FSM',
        'micronesia': 'FSM',
        
        # Regional variations
        'central african republic': 'CAF',
        'car': 'CAF',
        
        'dominican republic': 'DOM',
        
        'south africa': 'ZAF',
        'south african republic': 'ZAF',
        
        'new zealand': 'NZL',
        'aotearoa': 'NZL',
        
        'saudi arabia': 'SAU',
        'ksa': 'SAU',
        'kingdom of saudi arabia': 'SAU',
        
        'costa rica': 'CRI',
        
        'puerto rico': 'PRI',
        
        'hong kong': 'HKG',
        'hong kong sar': 'HKG',
        
        'macao': 'MAC',
        'macau': 'MAC',
        'macao sar': 'MAC',
        'macau sar': 'MAC',
        
        # Common misspellings and variations
        'phillipines': 'PHL',
        'philippines': 'PHL',
        
        'lichtenstein': 'LIE',
        'liechtenstein': 'LIE',
        
        'luxemburg': 'LUX',
        'luxembourg': 'LUX',
        
        'kyrgystan': 'KGZ',
        'kyrgyzstan': 'KGZ',
        
        'kazakstan': 'KAZ',
        'kazakhstan': 'KAZ',
        
        'azerbaidjan': 'AZE',
        'azerbaijan': 'AZE',
    }
    
    # ISO Alpha-2 to Alpha-3 country code mapping
    ALPHA2_TO_ALPHA3 = {
        'AD': 'AND', 'AE': 'ARE', 'AF': 'AFG', 'AG': 'ATG', 'AI': 'AIA', 'AL': 'ALB',
        'AM': 'ARM', 'AO': 'AGO', 'AQ': 'ATA', 'AR': 'ARG', 'AS': 'ASM', 'AT': 'AUT',
        'AU': 'AUS', 'AW': 'ABW', 'AX': 'ALA', 'AZ': 'AZE', 'BA': 'BIH', 'BB': 'BRB',
        'BD': 'BGD', 'BE': 'BEL', 'BF': 'BFA', 'BG': 'BGR', 'BH': 'BHR', 'BI': 'BDI',
        'BJ': 'BEN', 'BL': 'BLM', 'BM': 'BMU', 'BN': 'BRN', 'BO': 'BOL', 'BQ': 'BES',
        'BR': 'BRA', 'BS': 'BHS', 'BT': 'BTN', 'BV': 'BVT', 'BW': 'BWA', 'BY': 'BLR',
        'BZ': 'BLZ', 'CA': 'CAN', 'CC': 'CCK', 'CD': 'COD', 'CF': 'CAF', 'CG': 'COG',
        'CH': 'CHE', 'CI': 'CIV', 'CK': 'COK', 'CL': 'CHL', 'CM': 'CMR', 'CN': 'CHN',
        'CO': 'COL', 'CR': 'CRI', 'CU': 'CUB', 'CV': 'CPV', 'CW': 'CUW', 'CX': 'CXR',
        'CY': 'CYP', 'CZ': 'CZE', 'DE': 'DEU', 'DJ': 'DJI', 'DK': 'DNK', 'DM': 'DMA',
        'DO': 'DOM', 'DZ': 'DZA', 'EC': 'ECU', 'EE': 'EST', 'EG': 'EGY', 'EH': 'ESH',
        'ER': 'ERI', 'ES': 'ESP', 'ET': 'ETH', 'FI': 'FIN', 'FJ': 'FJI', 'FK': 'FLK',
        'FM': 'FSM', 'FO': 'FRO', 'FR': 'FRA', 'GA': 'GAB', 'GB': 'GBR', 'GD': 'GRD',
        'GE': 'GEO', 'GF': 'GUF', 'GG': 'GGY', 'GH': 'GHA', 'GI': 'GIB', 'GL': 'GRL',
        'GM': 'GMB', 'GN': 'GIN', 'GP': 'GLP', 'GQ': 'GNQ', 'GR': 'GRC', 'GS': 'SGS',
        'GT': 'GTM', 'GU': 'GUM', 'GW': 'GNB', 'GY': 'GUY', 'HK': 'HKG', 'HM': 'HMD',
        'HN': 'HND', 'HR': 'HRV', 'HT': 'HTI', 'HU': 'HUN', 'ID': 'IDN', 'IE': 'IRL',
        'IL': 'ISR', 'IM': 'IMN', 'IN': 'IND', 'IO': 'IOT', 'IQ': 'IRQ', 'IR': 'IRN',
        'IS': 'ISL', 'IT': 'ITA', 'JE': 'JEY', 'JM': 'JAM', 'JO': 'JOR', 'JP': 'JPN',
        'KE': 'KEN', 'KG': 'KGZ', 'KH': 'KHM', 'KI': 'KIR', 'KM': 'COM', 'KN': 'KNA',
        'KP': 'PRK', 'KR': 'KOR', 'KW': 'KWT', 'KY': 'CYM', 'KZ': 'KAZ', 'LA': 'LAO',
        'LB': 'LBN', 'LC': 'LCA', 'LI': 'LIE', 'LK': 'LKA', 'LR': 'LBR', 'LS': 'LSO',
        'LT': 'LTU', 'LU': 'LUX', 'LV': 'LVA', 'LY': 'LBY', 'MA': 'MAR', 'MC': 'MCO',
        'MD': 'MDA', 'ME': 'MNE', 'MF': 'MAF', 'MG': 'MDG', 'MH': 'MHL', 'MK': 'MKD',
        'ML': 'MLI', 'MM': 'MMR', 'MN': 'MNG', 'MO': 'MAC', 'MP': 'MNP', 'MQ': 'MTQ',
        'MR': 'MRT', 'MS': 'MSR', 'MT': 'MLT', 'MU': 'MUS', 'MV': 'MDV', 'MW': 'MWI',
        'MX': 'MEX', 'MY': 'MYS', 'MZ': 'MOZ', 'NA': 'NAM', 'NC': 'NCL', 'NE': 'NER',
        'NF': 'NFK', 'NG': 'NGA', 'NI': 'NIC', 'NL': 'NLD', 'NO': 'NOR', 'NP': 'NPL',
        'NR': 'NRU', 'NU': 'NIU', 'NZ': 'NZL', 'OM': 'OMN', 'PA': 'PAN', 'PE': 'PER',
        'PF': 'PYF', 'PG': 'PNG', 'PH': 'PHL', 'PK': 'PAK', 'PL': 'POL', 'PM': 'SPM',
        'PN': 'PCN', 'PR': 'PRI', 'PS': 'PSE', 'PT': 'PRT', 'PW': 'PLW', 'PY': 'PRY',
        'QA': 'QAT', 'RE': 'REU', 'RO': 'ROU', 'RS': 'SRB', 'RU': 'RUS', 'RW': 'RWA',
        'SA': 'SAU', 'SB': 'SLB', 'SC': 'SYC', 'SD': 'SDN', 'SE': 'SWE', 'SG': 'SGP',
        'SH': 'SHN', 'SI': 'SVN', 'SJ': 'SJM', 'SK': 'SVK', 'SL': 'SLE', 'SM': 'SMR',
        'SN': 'SEN', 'SO': 'SOM', 'SR': 'SUR', 'SS': 'SSD', 'ST': 'STP', 'SV': 'SLV',
        'SX': 'SXM', 'SY': 'SYR', 'SZ': 'SWZ', 'TC': 'TCA', 'TD': 'TCD', 'TF': 'ATF',
        'TG': 'TGO', 'TH': 'THA', 'TJ': 'TJK', 'TK': 'TKL', 'TL': 'TLS', 'TM': 'TKM',
        'TN': 'TUN', 'TO': 'TON', 'TR': 'TUR', 'TT': 'TTO', 'TV': 'TUV', 'TW': 'TWN',
        'TZ': 'TZA', 'UA': 'UKR', 'UG': 'UGA', 'UM': 'UMI', 'US': 'USA', 'UY': 'URY',
        'UZ': 'UZB', 'VA': 'VAT', 'VC': 'VCT', 'VE': 'VEN', 'VG': 'VGB', 'VI': 'VIR',
        'VN': 'VNM', 'VU': 'VUT', 'WF': 'WLF', 'WS': 'WSM', 'YE': 'YEM', 'YT': 'MYT',
        'ZA': 'ZAF', 'ZM': 'ZMB', 'ZW': 'ZWE'
    }
    
    def __init__(self):
        self._country_cache: Dict[str, Country] = {}
        self._country_detection_service = None  # Initialize at runtime
    
    def convert_alpha2_to_alpha3(self, alpha2_code: str) -> Optional[str]:
        """Convert ISO alpha-2 code to alpha-3 code."""
        if not alpha2_code:
            return None
        
        alpha2_upper = alpha2_code.upper()
        alpha3_code = self.ALPHA2_TO_ALPHA3.get(alpha2_upper)
        
        if not alpha3_code:
            logger.warning(f"Unknown alpha-2 country code: {alpha2_code}")
        
        return alpha3_code
    
    def map_countries_covered(self, countries_covered: List[str]) -> List[DatasetCountryData]:
        """Convert countries_covered array to DatasetCountry relationships."""
        if not countries_covered:
            return []
        
        country_data = []
        
        for country in countries_covered:
            country_code = None
            
            # Try to determine if it's alpha-2 or alpha-3
            if len(country) == 2:
                country_code = self.convert_alpha2_to_alpha3(country)
            elif len(country) == 3:
                country_code = country.upper()
            else:
                # Try to match by name
                country_code = self._find_country_by_name(country)
            
            if country_code and self._validate_country_code(country_code):
                country_data.append(DatasetCountryData(
                    country_code=country_code,
                    coverage_percent=None  # No coverage percentage from simple array
                ))
            else:
                logger.warning(f"Could not map country: {country}")
        
        return country_data
    
    def detect_countries_from_geometry(self, geometry: GEOSGeometry) -> List[DatasetCountryData]:
        """Use GlobalCountryDetectionService to detect countries from spatial data."""
        if not geometry:
            return []
        
        try:
            # Initialize service if not already done
            if self._country_detection_service is None:
                from ..services.global_country_detection import GlobalCountryDetectionService
                self._country_detection_service = GlobalCountryDetectionService()
            
            # Compute bbox from GEOSGeometry and call detect_countries_from_bbox
            extent = geometry.extent  # Returns (xmin, ymin, xmax, ymax)
            west, south, east, north = extent
            
            detected_countries = self._country_detection_service.detect_countries_from_bbox(
                west, south, east, north
            )
            
            country_data = []
            for alpha2_code in detected_countries:
                alpha3_code = self.convert_alpha2_to_alpha3(alpha2_code)
                
                if alpha3_code and self._validate_country_code(alpha3_code):
                    # Calculate coverage percentage
                    coverage_percent = self.calculate_coverage_percentage(geometry, alpha3_code)
                    
                    country_data.append(DatasetCountryData(
                        country_code=alpha3_code,
                        coverage_percent=coverage_percent
                    ))
            
            return country_data
            
        except Exception as e:
            logger.error(f"Error detecting countries from geometry: {e}")
            return []
    
    def calculate_coverage_percentage(self, geometry: GEOSGeometry, country_code: str) -> Optional[Decimal]:
        """Estimate coverage percentage based on geometry intersection with country boundaries."""
        try:
            country = self._get_country(country_code)
            if not country or not country.bbox:
                return None
            
            # Calculate intersection area
            if geometry.intersects(country.bbox):
                intersection = geometry.intersection(country.bbox)
                
                # Convert to appropriate projection for area calculation if needed
                geometry_area = geometry.area
                intersection_area = intersection.area
                
                if geometry_area > 0:
                    coverage = (intersection_area / geometry_area) * 100
                    return Decimal(str(min(100.0, max(0.0, coverage))))
            
            return None
            
        except Exception as e:
            logger.error(f"Error calculating coverage percentage for {country_code}: {e}")
            return None
    
    def map_countries_from_metadata(self, metadata: Dict) -> List[DatasetCountryData]:
        """Map countries from various metadata fields."""
        all_countries = []
        
        # From countries_covered array
        countries_covered = metadata.get('countries_covered', [])
        if countries_covered:
            all_countries.extend(self.map_countries_covered(countries_covered))
        
        # From geometry detection
        geometry = metadata.get('geometry')
        if geometry and isinstance(geometry, GEOSGeometry):
            detected_countries = self.detect_countries_from_geometry(geometry)
            
            # Merge with existing countries, preferring geometry-detected coverage
            existing_codes = {c.country_code for c in all_countries}
            for detected in detected_countries:
                if detected.country_code not in existing_codes:
                    all_countries.append(detected)
                else:
                    # Update existing with coverage percentage if not already set
                    for existing in all_countries:
                        if (existing.country_code == detected.country_code and 
                            existing.coverage_percent is None):
                            existing.coverage_percent = detected.coverage_percent
                            break
        
        return all_countries
    
    def _validate_country_code(self, country_code: str) -> bool:
        """Validate that a country code exists in the Country reference table."""
        if not country_code or len(country_code) != 3:
            return False
        
        return self._get_country(country_code) is not None
    
    def _get_country(self, country_code: str) -> Optional[Country]:
        """Get Country object from cache or database."""
        if country_code in self._country_cache:
            return self._country_cache[country_code]
        
        try:
            country = Country.objects.get(alpha_3=country_code)
            self._country_cache[country_code] = country
            return country
            
        except Country.DoesNotExist:
            logger.warning(f"Country not found in database: {country_code}")
            self._country_cache[country_code] = None
            return None
        except Exception as e:
            logger.error(f"Error fetching country {country_code}: {e}")
            return None
    
    def _find_country_by_name(self, country_name: str) -> Optional[str]:
        """Try to find a country code by matching the name using aliases and database lookup."""
        if not country_name:
            return None
            
        try:
            # Normalise input
            normalised_name = country_name.lower().strip()
            
            # 1. Try alias lookup first (fastest)
            if normalised_name in self.COUNTRY_NAME_ALIASES:
                alpha3_code = self.COUNTRY_NAME_ALIASES[normalised_name]
                logger.debug(f"Found country via alias: '{country_name}' -> {alpha3_code}")
                return alpha3_code
            
            # 2. Try exact name match in database
            country = Country.objects.filter(name__iexact=country_name).first()
            if country:
                logger.debug(f"Found country via exact DB match: '{country_name}' -> {country.alpha_3}")
                return country.alpha_3
            
            # 3. Try partial name match in database
            country = Country.objects.filter(name__icontains=country_name).first()
            if country:
                logger.debug(f"Found country via partial DB match: '{country_name}' -> {country.alpha_3}")
                return country.alpha_3
            
            # 4. Try fuzzy matching against common parts (e.g., "Republic of", "Kingdom of")
            # Remove common prefixes and suffixes for better matching
            cleaned_name = self._clean_country_name(normalised_name)
            if cleaned_name != normalised_name:
                # Try alias lookup again with cleaned name
                if cleaned_name in self.COUNTRY_NAME_ALIASES:
                    alpha3_code = self.COUNTRY_NAME_ALIASES[cleaned_name]
                    logger.debug(f"Found country via cleaned alias: '{country_name}' -> {alpha3_code}")
                    return alpha3_code
                
                # Try database lookup with cleaned name
                country = Country.objects.filter(name__icontains=cleaned_name).first()
                if country:
                    logger.debug(f"Found country via cleaned DB match: '{country_name}' -> {country.alpha_3}")
                    return country.alpha_3
            
            logger.warning(f"Could not resolve country name to code: '{country_name}'")
            return None
            
        except Exception as e:
            logger.error(f"Error finding country by name '{country_name}': {e}")
            return None
    
    def _clean_country_name(self, country_name: str) -> str:
        """Clean country name by removing common prefixes and suffixes."""
        name = country_name.lower().strip()
        
        # Remove common prefixes
        prefixes_to_remove = [
            'republic of ',
            'kingdom of ',
            'state of ',
            'commonwealth of ',
            'federation of ',
            'union of ',
            'people\'s republic of ',
            'democratic republic of ',
            'federal republic of ',
            'islamic republic of ',
            'royal kingdom of ',
        ]
        
        for prefix in prefixes_to_remove:
            if name.startswith(prefix):
                name = name[len(prefix):]
                break
        
        # Remove common suffixes
        suffixes_to_remove = [
            ' republic',
            ' kingdom',
            ' federation',
            ' union',
            ' state',
            ' commonwealth',
        ]
        
        for suffix in suffixes_to_remove:
            if name.endswith(suffix):
                name = name[:-len(suffix)]
                break
        
        return name.strip()
    
    def resolve_country_identifier(self, identifier: str) -> Optional[str]:
        """
        Resolve any country identifier (name, alias, alpha-2, alpha-3) to alpha-3 code.
        
        This is the primary method for resolving country identifiers in regional harvesting.
        """
        if not identifier:
            return None
        
        identifier = identifier.strip()
        
        # Check if it's already an alpha-3 code
        if len(identifier) == 3 and identifier.isalpha():
            alpha3_upper = identifier.upper()
            if self._validate_country_code(alpha3_upper):
                return alpha3_upper
        
        # Check if it's an alpha-2 code
        if len(identifier) == 2 and identifier.isalpha():
            return self.convert_alpha2_to_alpha3(identifier)
        
        # Try to resolve by name/alias
        return self._find_country_by_name(identifier)
    
    @transaction.atomic
    def bulk_create_country_relationships(self, countries_data: List[DatasetCountryData]) -> List[str]:
        """Validate and return list of valid country codes for bulk creation."""
        valid_countries = []
        
        for country_data in countries_data:
            if self._validate_country_code(country_data.country_code):
                valid_countries.append(country_data.country_code)
            else:
                logger.warning(f"Invalid country code skipped: {country_data.country_code}")
        
        return list(set(valid_countries))  # Remove duplicates
    
    def get_country_names(self, country_codes: List[str]) -> Dict[str, str]:
        """Get country names for a list of country codes."""
        names = {}
        
        for code in country_codes:
            country = self._get_country(code)
            if country:
                names[code] = country.name
            else:
                names[code] = code  # Fallback to code if name not found
        
        return names