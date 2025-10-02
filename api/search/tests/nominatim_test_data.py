"""
Comprehensive test datasets for Nominatim performance and accuracy testing

This module contains carefully curated test queries covering:
- Global geographic coverage
- Multiple languages and scripts
- Various query types and complexities
- Edge cases and fuzzy matching scenarios
"""

# Major World Cities - Multi-Language and Script Testing
MAJOR_CITIES_TEST = {
    # Latin Script - English Speaking Countries
    'london': {
        'expected_country': 'GB',
        'expected_type': 'city',
        'category': 'latin_major_city'
    },
    'new york': {
        'expected_country': 'US',
        'expected_type': 'city',
        'category': 'latin_major_city'
    },
    'sydney': {
        'expected_country': 'AU',
        'expected_type': 'city',
        'category': 'latin_major_city'
    },
    'toronto': {
        'expected_country': 'CA',
        'expected_type': 'city',
        'category': 'latin_major_city'
    },

    # Latin Script - European
    'paris': {
        'expected_country': 'FR',
        'expected_type': 'city',
        'category': 'latin_european'
    },
    'madrid': {
        'expected_country': 'ES',
        'expected_type': 'city',
        'category': 'latin_european'
    },
    'rome': {
        'expected_country': 'IT',
        'expected_type': 'city',
        'category': 'latin_european'
    },
    'berlin': {
        'expected_country': 'DE',
        'expected_type': 'city',
        'category': 'latin_european'
    },
    'amsterdam': {
        'expected_country': 'NL',
        'expected_type': 'city',
        'category': 'latin_european'
    },

    # Latin Script - Latin America
    'são paulo': {
        'expected_country': 'BR',
        'expected_type': 'city',
        'category': 'latin_america'
    },
    'buenos aires': {
        'expected_country': 'AR',
        'expected_type': 'city',
        'category': 'latin_america'
    },
    'méxico': {
        'expected_country': 'MX',
        'expected_type': 'city',
        'category': 'latin_america'
    },
    'bogotá': {
        'expected_country': 'CO',
        'expected_type': 'city',
        'category': 'latin_america'
    },

    # Cyrillic Script
    'москва': {
        'expected_country': 'RU',
        'expected_type': 'city',
        'latin_equivalent': 'moscow',
        'category': 'cyrillic'
    },
    'київ': {
        'expected_country': 'UA',
        'expected_type': 'city',
        'latin_equivalent': 'kyiv',
        'category': 'cyrillic'
    },
    'софия': {
        'expected_country': 'BG',
        'expected_type': 'city',
        'latin_equivalent': 'sofia',
        'category': 'cyrillic'
    },
    'белград': {
        'expected_country': 'RS',
        'expected_type': 'city',
        'latin_equivalent': 'belgrade',
        'category': 'cyrillic'
    },

    # Arabic Script
    'الرياض': {
        'expected_country': 'SA',
        'expected_type': 'city',
        'latin_equivalent': 'riyadh',
        'category': 'arabic'
    },
    'دبي': {
        'expected_country': 'AE',
        'expected_type': 'city',
        'latin_equivalent': 'dubai',
        'category': 'arabic'
    },
    'القاهرة': {
        'expected_country': 'EG',
        'expected_type': 'city',
        'latin_equivalent': 'cairo',
        'category': 'arabic'
    },
    'بغداد': {
        'expected_country': 'IQ',
        'expected_type': 'city',
        'latin_equivalent': 'baghdad',
        'category': 'arabic'
    },

    # East Asian Scripts
    '東京': {
        'expected_country': 'JP',
        'expected_type': 'city',
        'latin_equivalent': 'tokyo',
        'category': 'east_asian'
    },
    '北京': {
        'expected_country': 'CN',
        'expected_type': 'city',
        'latin_equivalent': 'beijing',
        'category': 'east_asian'
    },
    '서울': {
        'expected_country': 'KR',
        'expected_type': 'city',
        'latin_equivalent': 'seoul',
        'category': 'east_asian'
    },
    '上海': {
        'expected_country': 'CN',
        'expected_type': 'city',
        'latin_equivalent': 'shanghai',
        'category': 'east_asian'
    },

    # Other Scripts
    'मुंबई': {
        'expected_country': 'IN',
        'expected_type': 'city',
        'latin_equivalent': 'mumbai',
        'category': 'devanagari'
    },
    'กรุงเทพมหานคร': {
        'expected_country': 'TH',
        'expected_type': 'city',
        'latin_equivalent': 'bangkok',
        'category': 'thai'
    },
    'τόκιο': {
        'expected_country': 'JP',
        'expected_type': 'city',
        'latin_equivalent': 'tokyo',
        'category': 'greek'
    }
}

# Street Addresses - Various International Formats
STREET_ADDRESS_TEST = {
    # United States
    '1600 Pennsylvania Avenue, Washington DC': {
        'expected_country': 'US',
        'expected_type': 'house',
        'landmark': 'White House',
        'category': 'us_address'
    },
    '221B Baker Street, London': {
        'expected_country': 'GB',
        'expected_type': 'house',
        'landmark': 'Sherlock Holmes',
        'category': 'uk_address'
    },
    '350 Fifth Avenue, New York': {
        'expected_country': 'US',
        'expected_type': 'building',
        'landmark': 'Empire State Building',
        'category': 'us_address'
    },

    # United Kingdom
    '10 Downing Street, London': {
        'expected_country': 'GB',
        'expected_type': 'house',
        'landmark': 'Prime Minister residence',
        'category': 'uk_address'
    },
    'Baker Street, London': {
        'expected_country': 'GB',
        'expected_type': 'road',
        'category': 'uk_street'
    },

    # Germany
    'Brandenburger Tor, Berlin': {
        'expected_country': 'DE',
        'expected_type': 'monument',
        'category': 'german_landmark'
    },
    'Unter den Linden 1, Berlin': {
        'expected_country': 'DE',
        'expected_type': 'house',
        'category': 'german_address'
    },

    # France
    'Tour Eiffel, Paris': {
        'expected_country': 'FR',
        'expected_type': 'attraction',
        'category': 'french_landmark'
    },
    'Champs-Élysées, Paris': {
        'expected_country': 'FR',
        'expected_type': 'road',
        'category': 'french_street'
    },

    # Japan - Mixed Script
    '東京都渋谷区神南1-1-1': {
        'expected_country': 'JP',
        'expected_type': 'address',
        'category': 'japanese_address'
    },
    'shibuya crossing tokyo': {
        'expected_country': 'JP',
        'expected_type': 'attraction',
        'category': 'japanese_landmark'
    },

    # Australia
    '1 Macquarie Street, Sydney NSW 2000': {
        'expected_country': 'AU',
        'expected_type': 'house',
        'category': 'australian_address'
    },
    'Sydney Opera House': {
        'expected_country': 'AU',
        'expected_type': 'attraction',
        'category': 'australian_landmark'
    },

    # Canada
    '24 Sussex Drive, Ottawa': {
        'expected_country': 'CA',
        'expected_type': 'house',
        'landmark': 'Prime Minister residence',
        'category': 'canadian_address'
    },

    # Netherlands
    'Dam Square, Amsterdam': {
        'expected_country': 'NL',
        'expected_type': 'place',
        'category': 'dutch_landmark'
    },

    # Italy
    'Colosseum, Rome': {
        'expected_country': 'IT',
        'expected_type': 'attraction',
        'category': 'italian_landmark'
    },

    # Spain
    'Sagrada Familia, Barcelona': {
        'expected_country': 'ES',
        'expected_type': 'building',
        'category': 'spanish_landmark'
    }
}

# Postcodes and ZIP Codes - International Formats
POSTCODE_TEST = {
    # United States ZIP codes
    '90210': {
        'expected_country': 'US',
        'expected_city': 'Beverly Hills',
        'category': 'us_zip'
    },
    '10001': {
        'expected_country': 'US',
        'expected_city': 'New York',
        'category': 'us_zip'
    },
    '02101': {
        'expected_country': 'US',
        'expected_city': 'Boston',
        'category': 'us_zip'
    },
    '60601': {
        'expected_country': 'US',
        'expected_city': 'Chicago',
        'category': 'us_zip'
    },

    # United Kingdom postcodes
    'SW1A 1AA': {
        'expected_country': 'GB',
        'expected_city': 'London',
        'landmark': 'Buckingham Palace',
        'category': 'uk_postcode'
    },
    'M1 1AA': {
        'expected_country': 'GB',
        'expected_city': 'Manchester',
        'category': 'uk_postcode'
    },
    'EH1 1YZ': {
        'expected_country': 'GB',
        'expected_city': 'Edinburgh',
        'category': 'uk_postcode'
    },

    # Canadian postal codes
    'K1A 0A6': {
        'expected_country': 'CA',
        'expected_city': 'Ottawa',
        'category': 'canadian_postal'
    },
    'M5V 3A4': {
        'expected_country': 'CA',
        'expected_city': 'Toronto',
        'category': 'canadian_postal'
    },

    # German postal codes
    '10115': {
        'expected_country': 'DE',
        'expected_city': 'Berlin',
        'category': 'german_postal'
    },
    '80331': {
        'expected_country': 'DE',
        'expected_city': 'Munich',
        'category': 'german_postal'
    },

    # French postal codes
    '75001': {
        'expected_country': 'FR',
        'expected_city': 'Paris',
        'category': 'french_postal'
    },
    '13001': {
        'expected_country': 'FR',
        'expected_city': 'Marseille',
        'category': 'french_postal'
    },

    # Japanese postal codes
    '100-0001': {
        'expected_country': 'JP',
        'expected_city': 'Tokyo',
        'category': 'japanese_postal'
    },
    '530-0001': {
        'expected_country': 'JP',
        'expected_city': 'Osaka',
        'category': 'japanese_postal'
    },

    # Australian postal codes
    '2000': {
        'expected_country': 'AU',
        'expected_city': 'Sydney',
        'category': 'australian_postal'
    },
    '3000': {
        'expected_country': 'AU',
        'expected_city': 'Melbourne',
        'category': 'australian_postal'
    },

    # Dutch postal codes
    '1012 JS': {
        'expected_country': 'NL',
        'expected_city': 'Amsterdam',
        'category': 'dutch_postal'
    }
}

# Natural Language Queries - Complex Context
NATURAL_LANGUAGE_TEST = {
    # Restaurant and amenity searches
    'restaurants near times square': {
        'expected_type': 'amenity',
        'location_context': 'New York',
        'expected_country': 'US',
        'category': 'amenity_search'
    },
    'hotels in shibuya tokyo': {
        'expected_type': 'tourism',
        'location_context': 'Tokyo',
        'expected_country': 'JP',
        'category': 'accommodation_search'
    },
    'coffee shops around covent garden': {
        'expected_type': 'amenity',
        'location_context': 'London',
        'expected_country': 'GB',
        'category': 'amenity_search'
    },

    # Transportation searches
    'airports close to london': {
        'expected_type': 'aeroway',
        'location_context': 'London',
        'expected_country': 'GB',
        'category': 'transport_search'
    },
    'train stations in paris': {
        'expected_type': 'railway',
        'location_context': 'Paris',
        'expected_country': 'FR',
        'category': 'transport_search'
    },
    'metro stations near shibuya': {
        'expected_type': 'railway',
        'location_context': 'Tokyo',
        'expected_country': 'JP',
        'category': 'transport_search'
    },

    # Educational institutions
    'universities in boston massachusetts': {
        'expected_type': 'amenity',
        'location_context': 'Boston',
        'expected_country': 'US',
        'category': 'education_search'
    },
    'schools near oxford street': {
        'expected_type': 'amenity',
        'location_context': 'London',
        'expected_country': 'GB',
        'category': 'education_search'
    },

    # Cultural and tourist attractions
    'museums around louvre paris': {
        'expected_type': 'tourism',
        'location_context': 'Paris',
        'expected_country': 'FR',
        'category': 'tourism_search'
    },
    'art galleries in soho': {
        'expected_type': 'tourism',
        'location_context': 'London',
        'expected_country': 'GB',
        'category': 'tourism_search'
    },

    # Healthcare facilities
    'hospitals near central park': {
        'expected_type': 'amenity',
        'location_context': 'New York',
        'expected_country': 'US',
        'category': 'healthcare_search'
    },

    # Shopping areas
    'shopping centers in orchard road': {
        'expected_type': 'shop',
        'location_context': 'Singapore',
        'expected_country': 'SG',
        'category': 'shopping_search'
    },

    # Natural features with context
    'parks near buckingham palace': {
        'expected_type': 'leisure',
        'location_context': 'London',
        'expected_country': 'GB',
        'category': 'nature_search'
    },
    'beaches close to bondi': {
        'expected_type': 'natural',
        'location_context': 'Sydney',
        'expected_country': 'AU',
        'category': 'nature_search'
    }
}

# Fuzzy Matching and Misspelled Queries
FUZZY_TEST = {
    # Common misspellings of major cities
    'lodnon': {
        'expected_match': 'london',
        'expected_country': 'GB',
        'category': 'misspelling'
    },
    'new yourk': {
        'expected_match': 'new york',
        'expected_country': 'US',
        'category': 'misspelling'
    },
    'tokio': {
        'expected_match': 'tokyo',
        'expected_country': 'JP',
        'category': 'misspelling'
    },
    'munchen': {
        'expected_match': 'münchen',
        'expected_country': 'DE',
        'category': 'misspelling'
    },
    'moskow': {
        'expected_match': 'moscow',
        'expected_country': 'RU',
        'category': 'misspelling'
    },
    'beijng': {
        'expected_match': 'beijing',
        'expected_country': 'CN',
        'category': 'misspelling'
    },

    # Partial words
    'amst': {
        'expected_match': 'amsterdam',
        'expected_country': 'NL',
        'category': 'partial'
    },
    'barcelo': {
        'expected_match': 'barcelona',
        'expected_country': 'ES',
        'category': 'partial'
    },

    # Alternative spellings
    'peking': {
        'expected_match': 'beijing',
        'expected_country': 'CN',
        'category': 'alternative'
    },
    'bombay': {
        'expected_match': 'mumbai',
        'expected_country': 'IN',
        'category': 'alternative'
    },
    'calcutta': {
        'expected_match': 'kolkata',
        'expected_country': 'IN',
        'category': 'alternative'
    }
}

# Ambiguous Location Names - Multiple Valid Matches
AMBIGUOUS_TEST = {
    'cambridge': {
        'expected_results': [
            {'country': 'GB', 'type': 'city'},
            {'country': 'US', 'state': 'Massachusetts', 'type': 'city'},
            {'country': 'CA', 'province': 'Ontario', 'type': 'city'}
        ],
        'category': 'multi_country'
    },
    'richmond': {
        'expected_results': [
            {'country': 'GB', 'type': 'city'},
            {'country': 'US', 'state': 'Virginia', 'type': 'city'},
            {'country': 'CA', 'province': 'British Columbia', 'type': 'city'}
        ],
        'category': 'multi_country'
    },
    'manchester': {
        'expected_results': [
            {'country': 'GB', 'type': 'city'},
            {'country': 'US', 'state': 'New Hampshire', 'type': 'city'},
            {'country': 'US', 'state': 'Connecticut', 'type': 'city'}
        ],
        'category': 'multi_country'
    },
    'paris': {
        'expected_results': [
            {'country': 'FR', 'type': 'city'},
            {'country': 'US', 'state': 'Texas', 'type': 'city'},
            {'country': 'US', 'state': 'Tennessee', 'type': 'city'}
        ],
        'category': 'multi_country'
    },
    'melbourne': {
        'expected_results': [
            {'country': 'AU', 'type': 'city'},
            {'country': 'US', 'state': 'Florida', 'type': 'city'}
        ],
        'category': 'multi_country'
    },
    'london': {
        'expected_results': [
            {'country': 'GB', 'type': 'city'},
            {'country': 'CA', 'province': 'Ontario', 'type': 'city'},
            {'country': 'US', 'state': 'Kentucky', 'type': 'city'}
        ],
        'category': 'multi_country'
    }
}

# Administrative Divisions - States, Provinces, Regions
ADMINISTRATIVE_TEST = {
    # US States
    'california': {
        'expected_country': 'US',
        'expected_type': 'state',
        'category': 'us_state'
    },
    'texas': {
        'expected_country': 'US',
        'expected_type': 'state',
        'category': 'us_state'
    },
    'new york state': {
        'expected_country': 'US',
        'expected_type': 'state',
        'category': 'us_state'
    },

    # Canadian Provinces
    'ontario': {
        'expected_country': 'CA',
        'expected_type': 'province',
        'category': 'canadian_province'
    },
    'british columbia': {
        'expected_country': 'CA',
        'expected_type': 'province',
        'category': 'canadian_province'
    },

    # UK Counties
    'yorkshire': {
        'expected_country': 'GB',
        'expected_type': 'county',
        'category': 'uk_county'
    },
    'cornwall': {
        'expected_country': 'GB',
        'expected_type': 'county',
        'category': 'uk_county'
    },

    # German States
    'bavaria': {
        'expected_country': 'DE',
        'expected_type': 'state',
        'category': 'german_state'
    },
    'north rhine-westphalia': {
        'expected_country': 'DE',
        'expected_type': 'state',
        'category': 'german_state'
    },

    # Australian States
    'new south wales': {
        'expected_country': 'AU',
        'expected_type': 'state',
        'category': 'australian_state'
    },
    'queensland': {
        'expected_country': 'AU',
        'expected_type': 'state',
        'category': 'australian_state'
    }
}

# Natural Features - Mountains, Rivers, Lakes
NATURAL_FEATURES_TEST = {
    # Mountains
    'mount everest': {
        'expected_type': 'natural',
        'expected_country': 'NP',
        'category': 'mountain'
    },
    'mont blanc': {
        'expected_type': 'natural',
        'expected_country': 'FR',
        'category': 'mountain'
    },
    'mount fuji': {
        'expected_type': 'natural',
        'expected_country': 'JP',
        'category': 'mountain'
    },

    # Rivers
    'river thames': {
        'expected_type': 'waterway',
        'expected_country': 'GB',
        'category': 'river'
    },
    'mississippi river': {
        'expected_type': 'waterway',
        'expected_country': 'US',
        'category': 'river'
    },
    'amazon river': {
        'expected_type': 'waterway',
        'expected_country': 'BR',
        'category': 'river'
    },

    # Lakes
    'lake geneva': {
        'expected_type': 'natural',
        'expected_country': 'CH',
        'category': 'lake'
    },
    'lake superior': {
        'expected_type': 'natural',
        'expected_country': 'US',
        'category': 'lake'
    },

    # Islands
    'hawaii': {
        'expected_type': 'island',
        'expected_country': 'US',
        'category': 'island'
    },
    'sicily': {
        'expected_type': 'island',
        'expected_country': 'IT',
        'category': 'island'
    }
}

# Airport Codes and Transportation Hubs
TRANSPORTATION_TEST = {
    # Airport codes
    'LAX': {
        'expected_type': 'aeroway',
        'expected_country': 'US',
        'expected_city': 'Los Angeles',
        'category': 'airport_code'
    },
    'JFK': {
        'expected_type': 'aeroway',
        'expected_country': 'US',
        'expected_city': 'New York',
        'category': 'airport_code'
    },
    'LHR': {
        'expected_type': 'aeroway',
        'expected_country': 'GB',
        'expected_city': 'London',
        'category': 'airport_code'
    },
    'CDG': {
        'expected_type': 'aeroway',
        'expected_country': 'FR',
        'expected_city': 'Paris',
        'category': 'airport_code'
    },
    'NRT': {
        'expected_type': 'aeroway',
        'expected_country': 'JP',
        'expected_city': 'Tokyo',
        'category': 'airport_code'
    },

    # Full airport names
    'heathrow airport': {
        'expected_type': 'aeroway',
        'expected_country': 'GB',
        'category': 'airport_name'
    },
    'charles de gaulle airport': {
        'expected_type': 'aeroway',
        'expected_country': 'FR',
        'category': 'airport_name'
    },

    # Major train stations
    'king\'s cross station': {
        'expected_type': 'railway',
        'expected_country': 'GB',
        'category': 'train_station'
    },
    'grand central terminal': {
        'expected_type': 'railway',
        'expected_country': 'US',
        'category': 'train_station'
    }
}

# Consolidated test suites for easy access
ALL_TEST_SUITES = {
    'major_cities': MAJOR_CITIES_TEST,
    'street_addresses': STREET_ADDRESS_TEST,
    'postcodes': POSTCODE_TEST,
    'natural_language': NATURAL_LANGUAGE_TEST,
    'fuzzy_matching': FUZZY_TEST,
    'ambiguous_names': AMBIGUOUS_TEST,
    'administrative': ADMINISTRATIVE_TEST,
    'natural_features': NATURAL_FEATURES_TEST,
    'transportation': TRANSPORTATION_TEST,
}

# Quick access to specific categories
QUICK_PERFORMANCE_TEST = {
    # Fast subset for quick performance checks
    'london': MAJOR_CITIES_TEST['london'],
    'new york': MAJOR_CITIES_TEST['new york'],
    'tokyo': MAJOR_CITIES_TEST['東京'],
    'SW1A 1AA': POSTCODE_TEST['SW1A 1AA'],
    '10001': POSTCODE_TEST['10001'],
    'restaurants near times square': NATURAL_LANGUAGE_TEST['restaurants near times square'],
    'lodnon': FUZZY_TEST['lodnon'],
    'cambridge': AMBIGUOUS_TEST['cambridge']
}

LANGUAGE_SCRIPT_TEST = {
    # Focused on non-Latin scripts
    'москва': MAJOR_CITIES_TEST['москва'],
    'الرياض': MAJOR_CITIES_TEST['الرياض'],
    '東京': MAJOR_CITIES_TEST['東京'],
    'मुंबई': MAJOR_CITIES_TEST['मुंबई'],
    'กรุงเทพมหานคร': MAJOR_CITIES_TEST['กรุงเทพมหานคร'],
    '東京都渋谷区神南1-1-1': STREET_ADDRESS_TEST['東京都渋谷区神南1-1-1']
}