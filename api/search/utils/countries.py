"""
Utility functions for country code conversions and validation.
"""

# ISO 3166-1 alpha-3 to alpha-2 country code mapping
# Only includes commonly used countries for geocoding
ISO3_TO_ISO2 = {
    'AFG': 'AF',  # Afghanistan
    'ALB': 'AL',  # Albania
    'DZA': 'DZ',  # Algeria
    'ARG': 'AR',  # Argentina
    'ARM': 'AM',  # Armenia
    'AUS': 'AU',  # Australia
    'AUT': 'AT',  # Austria
    'AZE': 'AZ',  # Azerbaijan
    'BHR': 'BH',  # Bahrain
    'BGD': 'BD',  # Bangladesh
    'BLR': 'BY',  # Belarus
    'BEL': 'BE',  # Belgium
    'BTN': 'BT',  # Bhutan
    'BOL': 'BO',  # Bolivia
    'BIH': 'BA',  # Bosnia and Herzegovina
    'BWA': 'BW',  # Botswana
    'BRA': 'BR',  # Brazil
    'BGR': 'BG',  # Bulgaria
    'KHM': 'KH',  # Cambodia
    'CMR': 'CM',  # Cameroon
    'CAN': 'CA',  # Canada
    'TCD': 'TD',  # Chad
    'CHL': 'CL',  # Chile
    'CHN': 'CN',  # China
    'COL': 'CO',  # Colombia
    'CRI': 'CR',  # Costa Rica
    'HRV': 'HR',  # Croatia
    'CUB': 'CU',  # Cuba
    'CYP': 'CY',  # Cyprus
    'CZE': 'CZ',  # Czech Republic
    'DNK': 'DK',  # Denmark
    'EGY': 'EG',  # Egypt
    'EST': 'EE',  # Estonia
    'ETH': 'ET',  # Ethiopia
    'FIN': 'FI',  # Finland
    'FRA': 'FR',  # France
    'GEO': 'GE',  # Georgia
    'DEU': 'DE',  # Germany
    'GHA': 'GH',  # Ghana
    'GRC': 'GR',  # Greece
    'GTM': 'GT',  # Guatemala
    'HUN': 'HU',  # Hungary
    'ISL': 'IS',  # Iceland
    'IND': 'IN',  # India
    'IDN': 'ID',  # Indonesia
    'IRN': 'IR',  # Iran
    'IRQ': 'IQ',  # Iraq
    'IRL': 'IE',  # Ireland
    'ISR': 'IL',  # Israel
    'ITA': 'IT',  # Italy
    'JPN': 'JP',  # Japan
    'JOR': 'JO',  # Jordan
    'KAZ': 'KZ',  # Kazakhstan
    'KEN': 'KE',  # Kenya
    'KWT': 'KW',  # Kuwait
    'KGZ': 'KG',  # Kyrgyzstan
    'LAO': 'LA',  # Laos
    'LVA': 'LV',  # Latvia
    'LBN': 'LB',  # Lebanon
    'LBY': 'LY',  # Libya
    'LTU': 'LT',  # Lithuania
    'LUX': 'LU',  # Luxembourg
    'MKD': 'MK',  # North Macedonia
    'MYS': 'MY',  # Malaysia
    'MLT': 'MT',  # Malta
    'MEX': 'MX',  # Mexico
    'MDA': 'MD',  # Moldova
    'MNG': 'MN',  # Mongolia
    'MAR': 'MA',  # Morocco
    'MMR': 'MM',  # Myanmar
    'NPL': 'NP',  # Nepal
    'NLD': 'NL',  # Netherlands
    'NZL': 'NZ',  # New Zealand
    'NOR': 'NO',  # Norway
    'OMN': 'OM',  # Oman
    'PAK': 'PK',  # Pakistan
    'PAN': 'PA',  # Panama
    'PER': 'PE',  # Peru
    'PHL': 'PH',  # Philippines
    'POL': 'PL',  # Poland
    'PRT': 'PT',  # Portugal
    'QAT': 'QA',  # Qatar
    'ROU': 'RO',  # Romania
    'RUS': 'RU',  # Russia
    'SAU': 'SA',  # Saudi Arabia
    'SRB': 'RS',  # Serbia
    'SGP': 'SG',  # Singapore
    'SVK': 'SK',  # Slovakia
    'SVN': 'SI',  # Slovenia
    'ZAF': 'ZA',  # South Africa
    'KOR': 'KR',  # South Korea
    'ESP': 'ES',  # Spain
    'LKA': 'LK',  # Sri Lanka
    'SWE': 'SE',  # Sweden
    'CHE': 'CH',  # Switzerland
    'SYR': 'SY',  # Syria
    'TJK': 'TJ',  # Tajikistan
    'THA': 'TH',  # Thailand
    'TUN': 'TN',  # Tunisia
    'TUR': 'TR',  # Turkey
    'TKM': 'TM',  # Turkmenistan
    'UKR': 'UA',  # Ukraine
    'ARE': 'AE',  # United Arab Emirates
    'GBR': 'GB',  # United Kingdom
    'USA': 'US',  # United States
    'UZB': 'UZ',  # Uzbekistan
    'VNM': 'VN',  # Vietnam
    'YEM': 'YE',  # Yemen
}


def iso3_to_iso2(country_code: str) -> str:
    """
    Convert ISO 3166-1 alpha-3 country code to alpha-2 country code.
    
    Args:
        country_code: 3-letter or 2-letter ISO country code
        
    Returns:
        2-letter ISO country code, or None if conversion not available
        
    Examples:
        >>> iso3_to_iso2('USA')
        'US'
        >>> iso3_to_iso2('GBR') 
        'GB'
        >>> iso3_to_iso2('FR')  # Already 2-letter
        'FR'
        >>> iso3_to_iso2('XXX')  # Unknown code
        None
    """
    if not country_code or not isinstance(country_code, str):
        return None
    
    country_code = country_code.strip().upper()
    
    # Already 2-letter ISO code
    if len(country_code) == 2:
        return country_code
    
    # Convert 3-letter to 2-letter
    if len(country_code) == 3:
        return ISO3_TO_ISO2.get(country_code)
    
    # Invalid length
    return None


def normalize_country_code(country_code: str) -> str:
    """
    Normalize country code to 2-letter ISO format.
    
    Args:
        country_code: Country code in various formats
        
    Returns:
        2-letter ISO country code, or None if invalid/unknown
        
    Examples:
        >>> normalize_country_code('usa')
        'US'
        >>> normalize_country_code('GB')
        'GB'  
        >>> normalize_country_code('invalid')
        None
    """
    if not country_code or not isinstance(country_code, str):
        return None
    
    country_code = country_code.strip().upper()
    
    # Validate format (2 or 3 letters only)
    if not (len(country_code) in [2, 3] and country_code.isalpha()):
        return None
    
    # Convert to 2-letter format
    return iso3_to_iso2(country_code)


def is_valid_country_code(country_code: str) -> bool:
    """
    Check if country code is valid and supported.
    
    Args:
        country_code: Country code to validate
        
    Returns:
        True if valid, False otherwise
    """
    return normalize_country_code(country_code) is not None