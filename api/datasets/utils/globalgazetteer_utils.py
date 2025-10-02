"""
Comprehensive utility functions for full Global Gazetteer processing.
Handles 600+ feature codes, tiered importance calculation, and memory management for 11M records.
"""

import gc
import logging
import re
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Tuple, Generator, Any
import psutil
import os

logger = logging.getLogger(__name__)


def _is_valid_coordinate(lat: float, lon: float) -> bool:
    """
    Validate latitude and longitude coordinates for use in PostGIS queries.
    
    Args:
        lat: Latitude value
        lon: Longitude value
        
    Returns:
        True if coordinates are valid for PostGIS DWithin queries, False otherwise
    """
    try:
        # Convert to float to ensure numeric type
        lat = float(lat)
        lon = float(lon)
        
        # Check if values are finite (not NaN or infinite)
        import math
        if math.isnan(lat) or math.isnan(lon) or math.isinf(lat) or math.isinf(lon):
            return False
            
        # Check latitude and longitude ranges
        if not (-90.0 <= lat <= 90.0):
            return False
            
        if not (-180.0 <= lon <= 180.0):
            return False
            
        # Additional validation for PostGIS compatibility
        # Check for extreme precision that might cause issues
        if abs(lat) < 1e-10 and abs(lon) < 1e-10:  # Both very close to zero
            return False
            
        # Ensure coordinates are not exactly zero unless they're actually meant to be
        # (Some invalid data uses 0,0 as placeholder)
        if lat == 0.0 and lon == 0.0:
            return False
            
        return True
        
    except (TypeError, ValueError, OverflowError):
        return False


def get_country_name_from_code(country_code: str) -> str:
    """
    Map ISO country code to country name for global gazetteer records.
    
    This function prevents the default 'United Kingdom' value from polluting
    non-UK records by providing proper country names based on ISO codes.

    Args:
        country_code: ISO 3166-1 alpha-2 country code (e.g., 'GB', 'US', 'FR')

    Returns:
        Full country name, or empty string if code not found
    """
    COUNTRY_CODE_MAP = {
        'AD': 'Andorra', 'AE': 'United Arab Emirates', 'AF': 'Afghanistan',
        'AG': 'Antigua and Barbuda', 'AI': 'Anguilla', 'AL': 'Albania',
        'AM': 'Armenia', 'AO': 'Angola', 'AQ': 'Antarctica',
        'AR': 'Argentina', 'AS': 'American Samoa', 'AT': 'Austria',
        'AU': 'Australia', 'AW': 'Aruba', 'AX': 'Aland Islands',
        'AZ': 'Azerbaijan', 'BA': 'Bosnia and Herzegovina', 'BB': 'Barbados',
        'BD': 'Bangladesh', 'BE': 'Belgium', 'BF': 'Burkina Faso',
        'BG': 'Bulgaria', 'BH': 'Bahrain', 'BI': 'Burundi',
        'BJ': 'Benin', 'BL': 'Saint Barthelemy', 'BM': 'Bermuda',
        'BN': 'Brunei', 'BO': 'Bolivia', 'BQ': 'Bonaire',
        'BR': 'Brazil', 'BS': 'Bahamas', 'BT': 'Bhutan',
        'BV': 'Bouvet Island', 'BW': 'Botswana', 'BY': 'Belarus',
        'BZ': 'Belize', 'CA': 'Canada', 'CC': 'Cocos Islands',
        'CD': 'Congo Democratic Republic', 'CF': 'Central African Republic',
        'CG': 'Congo', 'CH': 'Switzerland', 'CI': 'Ivory Coast',
        'CK': 'Cook Islands', 'CL': 'Chile', 'CM': 'Cameroon',
        'CN': 'China', 'CO': 'Colombia', 'CR': 'Costa Rica',
        'CU': 'Cuba', 'CV': 'Cape Verde', 'CW': 'Curacao',
        'CX': 'Christmas Island', 'CY': 'Cyprus', 'CZ': 'Czech Republic',
        'DE': 'Germany', 'DJ': 'Djibouti', 'DK': 'Denmark',
        'DM': 'Dominica', 'DO': 'Dominican Republic', 'DZ': 'Algeria',
        'EC': 'Ecuador', 'EE': 'Estonia', 'EG': 'Egypt',
        'EH': 'Western Sahara', 'ER': 'Eritrea', 'ES': 'Spain',
        'ET': 'Ethiopia', 'FI': 'Finland', 'FJ': 'Fiji',
        'FK': 'Falkland Islands', 'FM': 'Micronesia', 'FO': 'Faroe Islands',
        'FR': 'France', 'GA': 'Gabon', 'GB': 'United Kingdom',
        'GD': 'Grenada', 'GE': 'Georgia', 'GF': 'French Guiana',
        'GG': 'Guernsey', 'GH': 'Ghana', 'GI': 'Gibraltar',
        'GL': 'Greenland', 'GM': 'Gambia', 'GN': 'Guinea',
        'GP': 'Guadeloupe', 'GQ': 'Equatorial Guinea', 'GR': 'Greece',
        'GS': 'South Georgia', 'GT': 'Guatemala', 'GU': 'Guam',
        'GW': 'Guinea-Bissau', 'GY': 'Guyana', 'HK': 'Hong Kong',
        'HM': 'Heard Island', 'HN': 'Honduras', 'HR': 'Croatia',
        'HT': 'Haiti', 'HU': 'Hungary', 'ID': 'Indonesia',
        'IE': 'Ireland', 'IL': 'Israel', 'IM': 'Isle of Man',
        'IN': 'India', 'IO': 'British Indian Ocean Territory',
        'IQ': 'Iraq', 'IR': 'Iran', 'IS': 'Iceland',
        'IT': 'Italy', 'JE': 'Jersey', 'JM': 'Jamaica',
        'JO': 'Jordan', 'JP': 'Japan', 'KE': 'Kenya',
        'KG': 'Kyrgyzstan', 'KH': 'Cambodia', 'KI': 'Kiribati',
        'KM': 'Comoros', 'KN': 'Saint Kitts and Nevis', 'KP': 'North Korea',
        'KR': 'South Korea', 'KW': 'Kuwait', 'KY': 'Cayman Islands',
        'KZ': 'Kazakhstan', 'LA': 'Laos', 'LB': 'Lebanon',
        'LC': 'Saint Lucia', 'LI': 'Liechtenstein', 'LK': 'Sri Lanka',
        'LR': 'Liberia', 'LS': 'Lesotho', 'LT': 'Lithuania',
        'LU': 'Luxembourg', 'LV': 'Latvia', 'LY': 'Libya',
        'MA': 'Morocco', 'MC': 'Monaco', 'MD': 'Moldova',
        'ME': 'Montenegro', 'MF': 'Saint Martin', 'MG': 'Madagascar',
        'MH': 'Marshall Islands', 'MK': 'Macedonia', 'ML': 'Mali',
        'MM': 'Myanmar', 'MN': 'Mongolia', 'MO': 'Macao',
        'MP': 'Northern Mariana Islands', 'MQ': 'Martinique', 'MR': 'Mauritania',
        'MS': 'Montserrat', 'MT': 'Malta', 'MU': 'Mauritius',
        'MV': 'Maldives', 'MW': 'Malawi', 'MX': 'Mexico',
        'MY': 'Malaysia', 'MZ': 'Mozambique', 'NA': 'Namibia',
        'NC': 'New Caledonia', 'NE': 'Niger', 'NF': 'Norfolk Island',
        'NG': 'Nigeria', 'NI': 'Nicaragua', 'NL': 'Netherlands',
        'NO': 'Norway', 'NP': 'Nepal', 'NR': 'Nauru',
        'NU': 'Niue', 'NZ': 'New Zealand', 'OM': 'Oman',
        'PA': 'Panama', 'PE': 'Peru', 'PF': 'French Polynesia',
        'PG': 'Papua New Guinea', 'PH': 'Philippines', 'PK': 'Pakistan',
        'PL': 'Poland', 'PM': 'Saint Pierre and Miquelon', 'PN': 'Pitcairn',
        'PR': 'Puerto Rico', 'PS': 'Palestinian Territory', 'PT': 'Portugal',
        'PW': 'Palau', 'PY': 'Paraguay', 'QA': 'Qatar',
        'RE': 'Reunion', 'RO': 'Romania', 'RS': 'Serbia',
        'RU': 'Russia', 'RW': 'Rwanda', 'SA': 'Saudi Arabia',
        'SB': 'Solomon Islands', 'SC': 'Seychelles', 'SD': 'Sudan',
        'SE': 'Sweden', 'SG': 'Singapore', 'SH': 'Saint Helena',
        'SI': 'Slovenia', 'SJ': 'Svalbard and Jan Mayen', 'SK': 'Slovakia',
        'SL': 'Sierra Leone', 'SM': 'San Marino', 'SN': 'Senegal',
        'SO': 'Somalia', 'SR': 'Suriname', 'SS': 'South Sudan',
        'ST': 'Sao Tome and Principe', 'SV': 'El Salvador', 'SX': 'Sint Maarten',
        'SY': 'Syria', 'SZ': 'Swaziland', 'TC': 'Turks and Caicos Islands',
        'TD': 'Chad', 'TF': 'French Southern Territories', 'TG': 'Togo',
        'TH': 'Thailand', 'TJ': 'Tajikistan', 'TK': 'Tokelau',
        'TL': 'East Timor', 'TM': 'Turkmenistan', 'TN': 'Tunisia',
        'TO': 'Tonga', 'TR': 'Turkey', 'TT': 'Trinidad and Tobago',
        'TV': 'Tuvalu', 'TW': 'Taiwan', 'TZ': 'Tanzania',
        'UA': 'Ukraine', 'UG': 'Uganda', 'UM': 'United States Minor Outlying Islands',
        'US': 'United States', 'UY': 'Uruguay', 'UZ': 'Uzbekistan',
        'VA': 'Vatican', 'VC': 'Saint Vincent and the Grenadines', 'VE': 'Venezuela',
        'VG': 'British Virgin Islands', 'VI': 'U.S. Virgin Islands', 'VN': 'Vietnam',
        'VU': 'Vanuatu', 'WF': 'Wallis and Futuna', 'WS': 'Samoa',
        'YE': 'Yemen', 'YT': 'Mayotte', 'ZA': 'South Africa',
        'ZM': 'Zambia', 'ZW': 'Zimbabwe',
    }

    if not country_code:
        return ''

    code_upper = country_code.upper().strip()
    return COUNTRY_CODE_MAP.get(code_upper, '')

# Complete mapping of Global Gazetteer feature codes to GlobalGazetteer place_type
GLOBALGAZETTEER_FEATURE_CODE_MAPPING = {
    # Populated Places
    'PPL': 'city',          # populated place
    'PPLA': 'city',         # seat of a first-order administrative division
    'PPLA2': 'town',        # seat of a second-order administrative division
    'PPLA3': 'village',     # seat of a third-order administrative division
    'PPLA4': 'village',     # seat of a fourth-order administrative division
    'PPLA5': 'village',     # seat of a fifth-order administrative division
    'PPLC': 'city',         # capital of a political entity
    'PPLF': 'hamlet',       # farm village
    'PPLG': 'village',      # seat of government of a political entity
    'PPLH': 'village',      # historical populated place
    'PPLL': 'village',      # populated locality
    'PPLQ': 'village',      # abandoned populated place
    'PPLR': 'village',      # religious populated place
    'PPLS': 'village',      # populated places
    'PPLW': 'village',      # destroyed populated place
    'PPLX': 'village',      # section of populated place
    'STLMT': 'village',     # settlement
    
    # Administrative Regions
    'ADM1': 'region',       # first-order administrative division
    'ADM2': 'county',       # second-order administrative division
    'ADM3': 'district',     # third-order administrative division
    'ADM4': 'ward',         # fourth-order administrative division
    'ADM5': 'ward',         # fifth-order administrative division
    'ADMD': 'district',     # administrative division
    'LTER': 'region',       # leased area
    'PCL': 'region',        # political entity
    'PCLD': 'region',       # dependent political entity
    'PCLF': 'region',       # freely associated state
    'PCLH': 'region',       # historical political entity
    'PCLI': 'region',       # independent political entity
    'PCLIX': 'region',      # section of independent political entity
    'PCLS': 'region',       # semi-independent political entity
    'PRSH': 'district',     # parish
    'TERR': 'region',       # territory
    'ZN': 'district',       # zone
    'ZNB': 'district',      # buffer zone
    
    # Natural Features - Water
    'LK': 'lake',           # lake
    'LKC': 'lake',          # crater lake
    'LKI': 'lake',          # intermittent lake
    'LKN': 'lake',          # salt lake
    'LKNI': 'lake',         # intermittent salt lake
    'LKO': 'lake',          # oxbow lake
    'LKS': 'lake',          # lakes
    'LKSB': 'lake',         # underground lake
    'LKSN': 'lake',         # salt lakes
    'LKSNI': 'lake',        # intermittent salt lakes
    'MOOR': 'lake',         # moor
    'POOL': 'lake',         # pool
    'RSV': 'lake',          # reservoir
    'RSVI': 'lake',         # intermittent reservoir
    'RV': 'river',          # river
    'RVN': 'river',         # ravine
    'STMC': 'river',        # stream
    'STMD': 'river',        # distributary
    'STMH': 'river',        # headwaters of a stream
    'STMI': 'river',        # intermittent stream
    'STMIX': 'river',       # section of intermittent stream
    'STMM': 'river',        # stream mouth
    'STMS': 'river',        # streams
    'STMSB': 'river',       # lost river
    'STMX': 'river',        # section of stream
    'WTRH': 'river',        # waterhole
    'SPNG': 'river',        # spring
    'SPNS': 'river',        # springs
    'WLL': 'river',         # well
    'WLLS': 'river',        # wells
    
    # Natural Features - Terrain
    'MT': 'mountain',       # mountain
    'MTS': 'mountain',      # mountains
    'PK': 'mountain',       # peak
    'PKS': 'mountain',      # peaks
    'RDGE': 'mountain',     # ridge
    'RDGES': 'mountain',    # ridges
    'SPUR': 'mountain',     # spur
    'HLL': 'hill',          # hill
    'HLLS': 'hill',         # hills
    'UPLD': 'hill',         # upland
    'PLN': 'plain',         # plain
    'PLNS': 'plain',        # plains
    'VAL': 'valley',        # valley
    'VALS': 'valley',       # valleys
    'PASS': 'valley',       # pass
    'GAP': 'valley',        # gap
    'GRGE': 'valley',       # gorge
    'CLF': 'cliff',         # cliff
    'CLFS': 'cliff',        # cliffs
    'CNYN': 'valley',       # canyon
    'CAVE': 'cave',         # cave
    'CAVES': 'cave',        # caves
    'DSRT': 'desert',       # desert
    'SAND': 'desert',       # sand area
    'DUNE': 'desert',       # dune
    'DUNES': 'desert',      # dunes
    'MESA': 'hill',         # mesa
    'PLAT': 'plain',        # plateau
    
    # Natural Features - Islands
    'ISL': 'island',        # island
    'ISLS': 'island',       # islands
    'ISLF': 'island',       # artificial island
    'ISLM': 'island',       # mangrove island
    'ISLT': 'island',       # land-tied island
    'ISLX': 'island',       # section of island
    'ATOL': 'island',       # atoll
    'BAR': 'island',        # bar
    'BCH': 'beach',         # beach
    'BCHS': 'beach',        # beaches
    'BNCH': 'beach',        # bench
    'CAPE': 'cape',         # cape
    'PT': 'cape',           # point
    'PTS': 'cape',          # points
    'HDLD': 'cape',         # headland
    'PEN': 'cape',          # peninsula
    'PENS': 'cape',         # peninsulas
    'SPIT': 'cape',         # spit
    
    # Vegetation
    'FRST': 'forest',       # forest
    'FRSTT': 'forest',      # fossilized forest
    'GRSLD': 'grassland',   # grassland
    'GRVC': 'forest',       # coconut grove
    'GRVO': 'forest',       # olive grove
    'GRVP': 'forest',       # palm grove
    'GRVPN': 'forest',      # pine grove
    'HTHR': 'heath',        # heath
    'MDW': 'meadow',        # meadow
    'TUND': 'tundra',       # tundra
    'VIN': 'vineyard',      # vineyard
    'VINS': 'vineyard',     # vineyards
    
    # Infrastructure - Transportation
    'AIRP': 'airport',      # airport
    'AIRF': 'airport',      # airfield
    'AIRH': 'airport',      # heliport
    'AIRS': 'airport',      # seaplane landing area
    'ANCH': 'port',         # anchorage
    'FY': 'ferry',          # ferry
    'HBR': 'port',          # harbor
    'HBRS': 'port',         # harbors
    'JTY': 'port',          # jetty
    'LDNG': 'port',         # landing
    'MOLE': 'port',         # mole
    'PIER': 'port',         # pier
    'PIERS': 'port',        # piers
    'PORT': 'port',         # port
    'RDST': 'station',      # roadstead
    'RD': 'road',           # road
    'RDS': 'road',          # roads
    'RTE': 'road',          # route
    'ST': 'road',           # street
    'STS': 'road',          # streets
    'TRL': 'trail',         # trail
    'TRLS': 'trail',        # trails
    'RSTN': 'station',      # railroad station
    'RSTP': 'station',      # railroad stop
    'RR': 'railroad',       # railroad
    'RRQ': 'railroad',      # abandoned railroad
    'MTRO': 'station',      # metro station
    'BDG': 'bridge',        # bridge
    'BDGS': 'bridge',       # bridges
    'CAUS': 'bridge',       # causeway
    'DIKE': 'bridge',       # dike
    'FORD': 'bridge',       # ford
    'TNL': 'tunnel',        # tunnel
    'TNLS': 'tunnel',       # tunnels
    'TNLRD': 'tunnel',      # road tunnel
    'TNLRR': 'tunnel',      # railroad tunnel
    
    # Infrastructure - Utilities
    'DAM': 'dam',           # dam
    'DAMS': 'dam',          # dams
    'WEIR': 'dam',          # weir
    'DTCH': 'canal',        # ditch
    'DTCHD': 'canal',       # drainage ditch
    'DTCHI': 'canal',       # irrigation ditch
    'DTCHM': 'canal',       # moat
    'CNL': 'canal',         # canal
    'CNLA': 'canal',        # aqueduct
    'CNLB': 'canal',        # canal bend
    'CNLD': 'canal',        # drainage canal
    'CNLI': 'canal',        # irrigation canal
    'CNLN': 'canal',        # navigation canal
    'CNLQ': 'canal',        # abandoned canal
    'CNLSB': 'canal',       # underground irrigation canal
    'CNLX': 'canal',        # section of canal
    'FLLS': 'waterfall',    # waterfall
    'FLLT': 'waterfall',    # intermittent waterfall
    'RPDS': 'rapids',       # rapids
    'WTRC': 'watercourse',  # watercourse
    'WTRW': 'waterway',     # waterway
    
    # Buildings and Facilities
    'UNIV': 'university',   # university
    'SCH': 'school',        # school
    'SCHL': 'school',       # language school
    'SCHM': 'school',       # military school
    'SCHN': 'school',       # maritime school
    'SCHT': 'school',       # technical school
    'LIBR': 'library',      # library
    'MUS': 'museum',        # museum
    'THTR': 'theater',      # theater
    'STDM': 'stadium',      # stadium
    'MALL': 'mall',         # mall
    'MKT': 'market',        # market
    'RECG': 'recreation',   # golf course
    'RECR': 'recreation',   # racetrack
    'RESH': 'recreation',   # resort
    'HSP': 'hospital',      # hospital
    'HSPC': 'hospital',     # clinic
    'HSPD': 'hospital',     # dispensary
    'HSPL': 'hospital',     # leprosarium
    'HSTS': 'hospital',     # historical site
    'HTL': 'hotel',         # hotel
    'HOTL': 'hotel',        # hot spring
    'SPA': 'spa',           # spa
    'BLDG': 'building',     # building
    'BLDGS': 'building',    # buildings
    'CTRCM': 'center',      # community center
    'CTRM': 'center',       # medical center
    'CTRS': 'center',       # space center
    'CTRR': 'center',       # religious center
    'GOVL': 'government',   # local government office
    'COMC': 'communication', # communication center
    'TOWR': 'tower',        # tower
    'OBPT': 'tower',        # observation point
    'LTHSE': 'lighthouse',  # lighthouse
    'POST': 'post_office',  # post office
    'PSTB': 'border_post',  # border post
    'PSTC': 'customs_post', # customs post
    'PSTP': 'police_post',  # police post
    'BANK': 'bank',         # bank
    'FCL': 'facility',      # facility
    
    # Religious Sites
    'CH': 'church',         # church
    'MSQE': 'mosque',       # mosque
    'PGDA': 'pagoda',       # pagoda
    'SHRN': 'shrine',       # shrine
    'STUPA': 'stupa',       # stupa
    'TMPL': 'temple',       # temple
    'MNMT': 'monument',     # monument
    'MNMTS': 'monument',    # monuments
    'MNM': 'monument',      # memorial
    'CTRCR': 'cemetery',    # religious center
    'CMTY': 'cemetery',     # cemetery
    'CTRR': 'religious_center', # religious center
    
    # Military and Restricted Areas
    'MILB': 'military',     # military base
    'INSM': 'military',     # military installation
    'CMPLA': 'camp',        # labor camp
    'CMPMN': 'camp',        # mining camp
    'CMPRF': 'camp',        # refugee camp
    'INSF': 'facility',     # facility
    'CSTL': 'castle',       # castle
    'FT': 'fort',           # fort
    'BLDR': 'building',     # boulder
    'RUIN': 'ruins',        # ruin
    'RUINS': 'ruins',       # ruins
    'WALL': 'wall',         # wall
    'ZOO': 'zoo',           # zoo
    'RESN': 'reserve',      # nature reserve
    'RGNL': 'park',         # region
    'PRK': 'park',          # park
    'GRAZ': 'grazing',      # grazing area
    'OILF': 'oilfield',     # oilfield
    'GASF': 'gasfield',     # gasfield
    'SALT': 'saltworks',    # salt works
    'MN': 'mine',           # mine
    'MNQ': 'mine',          # abandoned mine
    'MNAU': 'mine',         # gold mine
    'MNCU': 'mine',         # copper mine
    'MNFE': 'mine',         # iron mine
    'MNPB': 'mine',         # lead mine
    'MNSN': 'mine',         # tin mine
    'QRY': 'quarry',        # quarry
    'QRYS': 'quarry',       # quarries
    'ESTX': 'estate',       # section of estate
    'EST': 'estate',        # estate
    'AGRF': 'farm',         # agricultural facility
    'FRM': 'farm',          # farm
    'FRMS': 'farm',         # farms
    'RNCH': 'ranch',        # ranch
    
    # Marine and Coastal Features
    'BAY': 'bay',           # bay
    'BAYS': 'bay',          # bays
    'BGHT': 'bay',          # bight
    'COVE': 'cove',         # cove
    'GULF': 'gulf',         # gulf
    'INLT': 'inlet',        # inlet
    'LGUN': 'lagoon',       # lagoon
    'LGUNS': 'lagoon',      # lagoons
    'NRWS': 'strait',       # narrows
    'SD': 'sound',          # sound
    'STRT': 'strait',       # strait
    'CHN': 'channel',       # channel
    'CHNN': 'channel',      # navigation channel
    'CNFL': 'confluence',   # confluence
    'CRKT': 'creek',        # tidal creek
    'CRSU': 'creek',        # creek
    'ESTY': 'estuary',      # estuary
    'FISH': 'fishery',      # fishery
    'FJD': 'fjord',         # fjord
    'FJDS': 'fjord',        # fjords
    'MRSH': 'marsh',        # marsh
    'MRSHN': 'marsh',       # salt marsh
    'SWMP': 'swamp',        # swamp
    'BOG': 'bog',           # bog
    'FEN': 'fen',           # fen
    'PEAT': 'peat',         # peat cutting area
    'REEF': 'reef',         # reef
    'REEFS': 'reef',        # reefs
    'RFC': 'reef',          # coral reef
    'SHOAL': 'shoal',       # shoal
    'SHOL': 'shoal',        # shoal
    'BNKR': 'bank',         # stream bank
    'BNKS': 'bank',         # banks
    'CRNT': 'current',      # current
    'EDDY': 'eddy',         # eddy
    'WHRL': 'whirlpool',    # whirlpool
    'RPDS': 'rapids',       # rapids
    'FALL': 'waterfall',    # waterfall
    
    # Undersea Features  
    'ASPU': 'undersea',     # asperity
    'BDLU': 'undersea',     # borderland
    'BKSU': 'undersea',     # banks
    'BNKU': 'undersea',     # bank
    'BSNU': 'undersea',     # basin
    'CDAU': 'undersea',     # cordillera
    'CNSU': 'undersea',     # canyons
    'CNYU': 'undersea',     # canyon
    'CRSU': 'undersea',     # course
    'DEPU': 'undersea',     # deep
    'EDGU': 'undersea',     # shelf edge
    'ESCU': 'undersea',     # escarpment
    'FANU': 'undersea',     # fan
    'FLTU': 'undersea',     # fault
    'FRKU': 'undersea',     # fork
    'FRZU': 'undersea',     # fracture zone
    'FURU': 'undersea',     # furrow
    'GAPU': 'undersea',     # gap
    'GLYU': 'undersea',     # gully
    'HLLU': 'undersea',     # hill
    'HLSU': 'undersea',     # hills
    'HOLU': 'undersea',     # hole
    'KNLU': 'undersea',     # knoll
    'KNSU': 'undersea',     # knolls
    'LDGU': 'undersea',     # ledge
    'LEVU': 'undersea',     # levee
    'MESU': 'undersea',     # mesa
    'MNDU': 'undersea',     # mound
    'MOTU': 'undersea',     # moat
    'MTU': 'undersea',      # mountain
    'MTSU': 'undersea',     # mountains
    'PKU': 'undersea',      # peak
    'PKSU': 'undersea',     # peaks
    'PLNU': 'undersea',     # plain
    'PLTU': 'undersea',     # plateau
    'PNLU': 'undersea',     # pinnacle
    'PRVU': 'undersea',     # province
    'RDGU': 'undersea',     # ridge
    'RDSU': 'undersea',     # ridges
    'RFTU': 'undersea',     # rift
    'SCNU': 'undersea',     # seachannel
    'SCSU': 'undersea',     # seachannels
    'SDLU': 'undersea',     # saddle
    'SHFU': 'undersea',     # shelf
    'SHLU': 'undersea',     # shoal
    'SHSU': 'undersea',     # shoals
    'SHVU': 'undersea',     # shelf valley
    'SILU': 'undersea',     # sill
    'SLPU': 'undersea',     # slope
    'SPRU': 'undersea',     # spur
    'TERU': 'undersea',     # terrace
    'TMSU': 'undersea',     # seamounts
    'TMTU': 'undersea',     # seamount
    'TRGU': 'undersea',     # trough
    'TRNU': 'undersea',     # trench
    'VALU': 'undersea',     # valley
    'VLSU': 'undersea',     # valleys
}

# Tier classification for search performance
TIER_1_FEATURE_CODES = {
    'PPLC',  # capital
    'PPLA',  # seat of first-order admin division
    'AIRP',  # major airports
    'PORT',  # major ports
}

TIER_2_FEATURE_CODES = {
    'PPL', 'PPLA2', 'PPLA3', 'PPLA4', 'PPLA5', 'PPLF', 'PPLG', 'PPLL', 'PPLS',  # populated places
    'ADM1', 'ADM2', 'ADM3',  # administrative divisions
    'AIRF', 'AIRH',  # other airports
    'RSTN', 'MTRO',  # stations
    'UNIV', 'HSP',   # major facilities
}


def get_feature_code_mapping(feature_code: str) -> str:
    """
    Get the appropriate place_type for a Global Gazetteer feature code.
    
    Args:
        feature_code: Global Gazetteer feature code (e.g., 'PPL', 'MT', 'LK')
        
    Returns:
        Mapped place_type string, defaults to 'other' if not found
    """
    return GLOBALGAZETTEER_FEATURE_CODE_MAPPING.get(feature_code, 'other')


def calculate_tier_priority(feature_code: str, feature_class: str, population: Optional[int] = None) -> int:
    """
    Calculate search tier for performance optimization.
    
    Tier 1: Fastest queries - major cities, capitals, major infrastructure (~500k records)
    Tier 2: Medium queries - populated places, admin centers (~2M records)  
    Tier 3: Comprehensive - all features (~11M records)
    
    Args:
        feature_code: Global Gazetteer feature code
        feature_class: Global Gazetteer feature class
        population: Population if available
        
    Returns:
        Integer tier (1=fastest, 2=medium, 3=comprehensive)
    """
    # Tier 1: Major cities and critical infrastructure
    if feature_code in TIER_1_FEATURE_CODES:
        return 1
    
    # Population-based Tier 1
    if population is not None and isinstance(population, int) and population >= 100000:
        return 1
        
    # Tier 2: Populated places and important admin/infrastructure
    if feature_code in TIER_2_FEATURE_CODES:
        return 2
        
    # Feature class based tiers
    if feature_class == 'P':  # All populated places to Tier 2
        return 2
    elif feature_class == 'A' and feature_code in ('ADM1', 'ADM2', 'ADM3'):  # Important admin
        return 2
    elif feature_code in ('AIRP', 'AIRF', 'PORT', 'HBR', 'RSTN'):  # Transportation
        return 2
        
    # Everything else to Tier 3
    return 3


def calculate_confidence_score(feature_code: str, feature_class: str, population: Optional[int] = None, 
                             alternate_names: Optional[List[str]] = None, elevation: Optional[int] = None) -> float:
    """
    Calculate confidence score based on feature importance and data quality.
    
    Args:
        feature_code: Global Gazetteer feature code
        feature_class: Global Gazetteer feature class
        population: Population if available
        alternate_names: List of alternate names
        elevation: Elevation if available
        
    Returns:
        Confidence score between 0.0 and 1.0
    """
    # Base confidence by feature type
    base_confidence = {
        'PPLC': 0.95,  # capitals
        'PPLA': 0.90,  # admin centers
        'PPL': 0.80,   # populated places
        'AIRP': 0.85,  # airports
        'PORT': 0.85,  # ports
        'MT': 0.75,    # mountains
        'LK': 0.75,    # lakes
        'RV': 0.70,    # rivers
    }.get(feature_code, 0.60)
    
    # Population boost
    pop_boost = 0.0
    if population is not None and population > 0:
        if population >= 1000000:
            pop_boost = 0.10
        elif population >= 100000:
            pop_boost = 0.05
        elif population >= 10000:
            pop_boost = 0.02
    
    # Data quality boost
    quality_boost = 0.0
    if alternate_names and len(alternate_names) > 2:
        quality_boost += 0.05
    if elevation is not None:
        quality_boost += 0.03
        
    # Administrative importance
    admin_boost = 0.0
    if feature_code == 'PPLC':
        admin_boost = 0.10
    elif feature_code in ('PPLA', 'PPLA2'):
        admin_boost = 0.05
        
    final_score = min(1.0, base_confidence + pop_boost + quality_boost + admin_boost)
    return round(final_score, 2)

def compute_gazetteer_fields(name: str, feature_code: str, feature_class: str, 
                           population: Optional[int] = None, alternate_names: Optional[List[str]] = None,
                           elevation: Optional[int] = None) -> Dict[str, Any]:
    """
    Centralized computation of tier, confidence, and place_type for gazetteer entries.
    Ensures consistency between ORM save() and importer pathways.
    
    Args:
        name: Place name
        feature_code: Global Gazetteer feature code
        feature_class: Global Gazetteer feature class
        population: Population if available
        alternate_names: List of alternate names
        elevation: Elevation if available
        
    Returns:
        Dictionary with computed fields: search_tier, confidence_score, place_type
    """
    # Validate inputs
    if not name or not feature_code or not feature_class:
        raise ValueError("Name, feature_code, and feature_class are required")
    
    if len(feature_code) > 10:
        raise ValueError(f"Feature code too long: {feature_code}")
    
    if feature_class not in ('P', 'A', 'H', 'T', 'V', 'S', 'R', 'L', 'U'):
        raise ValueError(f"Invalid feature class: {feature_class}")
    
    # Compute search tier
    search_tier = calculate_tier_priority(feature_code, feature_class, population)
    
    # Compute confidence score
    confidence_score = calculate_confidence_score(
        feature_code, feature_class, population, 
        alternate_names or [], elevation
    )
    
    # Compute place type
    place_type = get_feature_code_mapping(feature_code)
    
    return {
        'search_tier': search_tier,
        'confidence_score': confidence_score,
        'place_type': place_type
    }


def validate_computed_fields_consistency(record_data: Dict) -> bool:
    """
    Validate that computed fields in a record are consistent with centralized computation.
    
    Args:
        record_data: Dictionary containing record data with computed fields
        
    Returns:
        True if consistent, False if inconsistent
    """
    try:
        # Extract required fields
        name = record_data.get('name', '')
        feature_code = record_data.get('feature_code', '')
        feature_class = record_data.get('feature_class', '')
        population = record_data.get('population')
        alternate_names = record_data.get('alternate_names', [])
        elevation = record_data.get('elevation')
        
        # Compute expected values
        computed = compute_gazetteer_fields(
            name, feature_code, feature_class, 
            population, alternate_names, elevation
        )
        
        # Compare with record values
        inconsistencies = []
        
        if record_data.get('search_tier') != computed['search_tier']:
            inconsistencies.append(f"search_tier: got {record_data.get('search_tier')}, expected {computed['search_tier']}")
        
        if record_data.get('confidence_score') != computed['confidence_score']:
            inconsistencies.append(f"confidence_score: got {record_data.get('confidence_score')}, expected {computed['confidence_score']}")
        
        # Place type comparison is more flexible due to existing data
        record_place_type = record_data.get('place_type')
        if record_place_type and record_place_type != 'other' and record_place_type != computed['place_type']:
            inconsistencies.append(f"place_type: got {record_place_type}, expected {computed['place_type']}")
        
        if inconsistencies:
            logger.warning(f"Field computation inconsistencies for {name}: {'; '.join(inconsistencies)}")
            return False
            
        return True
        
    except Exception as e:
        logger.error(f"Error validating computed fields: {e}")
        return False


def process_globalgazetteer_batch_with_memory_management(batch_data: List[Dict], max_memory_mb: int = 4096) -> List[Dict]:
    """
    Process a batch of records with memory monitoring and management.
    
    Args:
        batch_data: List of Global Gazetteer records to process
        max_memory_mb: Maximum memory usage in MB before triggering cleanup
        
    Returns:
        Processed batch data
    """
    processed_batch = []
    
    for i, record in enumerate(batch_data):
        # Process each record
        processed_record = map_globalgazetteer_to_gazetteer(record)
        processed_batch.append(processed_record)
        
        # Check memory usage every 100 records
        if i % 100 == 0:
            memory_usage = psutil.Process(os.getpid()).memory_info().rss / 1024 / 1024
            if memory_usage > max_memory_mb:
                logger.warning(f"Memory usage {memory_usage:.1f}MB exceeds limit {max_memory_mb}MB, triggering GC")
                gc.collect()
                
    return processed_batch


def stream_globalgazetteer_file(file_path: str, chunk_size: int = 8192) -> Generator[str, None, None]:
    """
    Generator-based file processing with robust Unicode handling.
    
    Args:
        file_path: Path to the file to process
        chunk_size: Size of each chunk to read
        
    Yields:
        Lines from the file with robust encoding handling
    """
    # Try to import chardet for encoding detection
    try:
        import chardet
        chardet_available = True
    except ImportError:
        chardet_available = False
    
    # Detect encoding first for better compatibility
    detected_encoding = 'utf-8'
    if chardet_available:
            try:
                with open(file_path, 'rb') as f:
                    raw_sample = f.read(min(chunk_size * 10, 1024 * 1024))  # Sample up to 1MB
                    if raw_sample:
                        detection = chardet.detect(raw_sample)
                        if detection['encoding'] and detection['confidence'] > 0.7:
                            detected_encoding = detection['encoding']
            except Exception:
                pass  # Fall back to utf-8
    
    # Try multiple encoding strategies for robustness
    encodings_to_try = [detected_encoding, 'utf-8', 'latin1', 'cp1252']
    
    for encoding in encodings_to_try:
        try:
            with open(file_path, 'r', encoding=encoding, errors='replace') as file:
                buffer = ""
                while True:
                    chunk = file.read(chunk_size)
                    if not chunk:
                        break
                        
                    buffer += chunk
                    lines = buffer.split('\n')
                    buffer = lines[-1]  # Keep incomplete line in buffer
                    
                    for line in lines[:-1]:
                        # Additional Unicode normalization for place names
                        try:
                            import unicodedata
                            normalized_line = unicodedata.normalize('NFKC', line)
                            yield normalized_line
                        except Exception:
                            # Fallback to original line if normalization fails
                            yield line
                            
                # Yield any remaining content in buffer
                if buffer:
                    try:
                        import unicodedata
                        normalized_buffer = unicodedata.normalize('NFKC', buffer)
                        yield normalized_buffer
                    except Exception:
                        yield buffer
                        
                return  # Success, exit function
                
        except UnicodeError:
            continue  # Try next encoding
        except Exception:
            break  # Non-encoding related error
    
    # Final fallback with binary mode and manual decoding
    try:
        with open(file_path, 'rb') as file:
            buffer = b""
            text_buffer = ""
            
            while True:
                chunk = file.read(chunk_size)
                if not chunk:
                    break
                    
                buffer += chunk
                
                # Try to decode accumulated buffer
                try:
                    decoded = buffer.decode('utf-8', errors='ignore')
                    buffer = b""  # Clear buffer on successful decode
                    
                    text_buffer += decoded
                    lines = text_buffer.split('\n')
                    text_buffer = lines[-1]  # Keep incomplete line
                    
                    for line in lines[:-1]:
                        yield line
                        
                except UnicodeDecodeError:
                    # Keep accumulating bytes until we can decode
                    continue
            
            # Final buffer processing
            if buffer:
                decoded = buffer.decode('utf-8', errors='ignore')
                text_buffer += decoded
                
            if text_buffer:
                yield text_buffer
                
    except Exception as e:
        raise RuntimeError(f"Failed to read file with all encoding strategies: {e}")


def _calculate_normalized_importance(population: Optional[int]) -> float:
    """
    Calculate normalized importance score from population.
    
    Uses logarithmic scaling: min(1.0, log10(population+1)/7)
    This provides a 0-1 scale where:
    - Population 0: ~0.0 importance
    - Population 1000: ~0.43 importance  
    - Population 100000: ~0.71 importance
    - Population 1000000: ~0.86 importance
    - Population 10000000+: 1.0 importance
    
    Args:
        population: Population count (can be None)
        
    Returns:
        Normalized importance score between 0.0 and 1.0
    """
    if population is None or not isinstance(population, int) or population <= 0:
        return 0.0
    
    import math
    
    # Logarithmic normalization: log10(pop+1)/7 capped at 1.0
    # The +1 prevents log(0), and /7 scales appropriately for typical city populations
    normalized = min(1.0, math.log10(population + 1) / 7)
    
    return round(normalized, 3)  # Round to 3 decimal places for consistency

def map_globalgazetteer_to_gazetteer(globalgazetteer_record: Dict, command_instance=None) -> Dict:
    """
    Map a Global Gazetteer record to GlobalGazetteer format with comprehensive feature support.
    
    Args:
        globalgazetteer_record: Raw Global Gazetteer record dictionary
        command_instance: Optional command instance for logging invalid coordinates
        
    Returns:
        Dictionary formatted for GlobalGazetteer model
    """
    feature_code = globalgazetteer_record.get('feature_code', '')
    feature_class = globalgazetteer_record.get('feature_class', '')
    population = globalgazetteer_record.get('population')
    elevation = globalgazetteer_record.get('elevation')
    
    # Convert population to int if it's a string
    if isinstance(population, str) and population.isdigit():
        population = int(population)
    elif not isinstance(population, int):
        population = None
        
    # Convert elevation to int if it's a string
    if isinstance(elevation, str) and elevation.lstrip('-').isdigit():
        elevation = int(elevation)
    elif not isinstance(elevation, int):
        elevation = None
    
    # Parse alternate names
    alternate_names = globalgazetteer_record.get('alternate_names', '')
    if isinstance(alternate_names, str):
        alternate_names = [name.strip() for name in alternate_names.split(',') if name.strip()]
    
    # Get and validate coordinates with logging instead of skipping records
    coordinates_point = None
    name = globalgazetteer_record.get('name', '').strip()
    
    try:
        lat_str = str(globalgazetteer_record.get('latitude', '')).strip()
        lon_str = str(globalgazetteer_record.get('longitude', '')).strip()

        # DEBUG COORDINATE MAPPING: Log input coordinates
        debug_coords = getattr(command_instance, 'debug_coordinates', False) if command_instance else False
        if debug_coords and command_instance and hasattr(command_instance, 'processed_count') and command_instance.processed_count < 10:
            geonameid = globalgazetteer_record.get('geonameid', 'unknown')
            command_instance.stdout.write(f"DEBUG MAP [{geonameid}] INPUT: lat_str='{lat_str}', lon_str='{lon_str}'")

        # Check for missing coordinate strings
        if not lat_str or not lon_str or lat_str in ('', 'None', 'null') or lon_str in ('', 'None', 'null'):
            # Log missing coordinates but continue with record
            if command_instance and hasattr(command_instance, 'invalid_coords_writer'):
                command_instance.invalid_coords_writer.writerow([
                    globalgazetteer_record.get('geonameid', ''),
                    name,
                    globalgazetteer_record.get('country_code', ''),
                    lat_str,
                    lon_str,
                    'missing_coordinates',
                    f'Missing latitude or longitude values',
                    feature_class,
                    feature_code
                ])
                command_instance.invalid_coords_count += 1
            coordinates_point = None
        else:
            try:
                lat = float(lat_str)
                lon = float(lon_str)

                # DEBUG COORDINATE MAPPING: Log float conversion results
                if debug_coords and command_instance and hasattr(command_instance, 'processed_count') and command_instance.processed_count < 10:
                    geonameid = globalgazetteer_record.get('geonameid', 'unknown')
                    command_instance.stdout.write(f"DEBUG MAP [{geonameid}] CONVERTED: lat={lat}, lon={lon}")
                
                # Validate coordinate ranges
                if not _is_valid_coordinate(lat, lon):
                    # Log invalid coordinates but continue with record
                    error_type = 'out_of_range'
                    import math
                    if math.isnan(lat) or math.isnan(lon):
                        error_type = 'nan_value'
                    elif math.isinf(lat) or math.isinf(lon):
                        error_type = 'infinite_value'
                    elif not (-90 <= lat <= 90):
                        error_type = 'invalid_latitude'
                    elif not (-180 <= lon <= 180):
                        error_type = 'invalid_longitude'
                        
                    if command_instance and hasattr(command_instance, 'invalid_coords_writer'):
                        command_instance.invalid_coords_writer.writerow([
                            globalgazetteer_record.get('geonameid', ''),
                            name,
                            globalgazetteer_record.get('country_code', ''),
                            lat_str,
                            lon_str,
                            error_type,
                            f'lat={lat}, lon={lon}',
                            feature_class,
                            feature_code
                        ])
                        command_instance.invalid_coords_count += 1
                    coordinates_point = None
                elif lat == 0.0 and lon == 0.0:
                    # Log null island coordinates
                    if command_instance and hasattr(command_instance, 'invalid_coords_writer'):
                        command_instance.invalid_coords_writer.writerow([
                            globalgazetteer_record.get('geonameid', ''),
                            name,
                            globalgazetteer_record.get('country_code', ''),
                            lat_str,
                            lon_str,
                            'null_island',
                            'Coordinates at 0,0 - likely invalid',
                            feature_class,
                            feature_code
                        ])
                        command_instance.invalid_coords_count += 1
                    coordinates_point = None
                else:
                    # Valid coordinates - create Point
                    from django.contrib.gis.geos import Point
                    try:
                        coordinates_point = Point(lon, lat, srid=4326)

                        # DEBUG COORDINATE MAPPING: Log Point creation success
                        if debug_coords and command_instance and hasattr(command_instance, 'processed_count') and command_instance.processed_count < 10:
                            geonameid = globalgazetteer_record.get('geonameid', 'unknown')
                            command_instance.stdout.write(f"DEBUG MAP [{geonameid}] POINT CREATED: Point({coordinates_point.x}, {coordinates_point.y})")

                        # Verify Point is valid
                        import math
                        if math.isnan(coordinates_point.x) or math.isnan(coordinates_point.y):
                            raise ValueError("Point contains NaN values")
                    except Exception as e:
                        # DEBUG COORDINATE MAPPING: Log Point creation failure
                        if debug_coords and command_instance and hasattr(command_instance, 'processed_count') and command_instance.processed_count < 10:
                            geonameid = globalgazetteer_record.get('geonameid', 'unknown')
                            command_instance.stdout.write(f"DEBUG MAP [{geonameid}] POINT FAILED: {str(e)}")

                        # Log Point creation failure
                        if command_instance and hasattr(command_instance, 'invalid_coords_writer'):
                            command_instance.invalid_coords_writer.writerow([
                                globalgazetteer_record.get('geonameid', ''),
                                name,
                                globalgazetteer_record.get('country_code', ''),
                                lat_str,
                                lon_str,
                                'point_creation_failed',
                                str(e),
                                feature_class,
                                feature_code
                            ])
                            command_instance.invalid_coords_count += 1
                        coordinates_point = None
                        
            except (ValueError, TypeError) as e:
                # Log parsing failure
                if command_instance and hasattr(command_instance, 'invalid_coords_writer'):
                    command_instance.invalid_coords_writer.writerow([
                        globalgazetteer_record.get('geonameid', ''),
                        name,
                        globalgazetteer_record.get('country_code', ''),
                        lat_str,
                        lon_str,
                        'parse_error',
                        str(e),
                        feature_class,
                        feature_code
                    ])
                    command_instance.invalid_coords_count += 1
                coordinates_point = None
                
    except Exception as e:
        # Catch-all for any other coordinate-related errors
        if command_instance and hasattr(command_instance, 'invalid_coords_writer'):
            command_instance.invalid_coords_writer.writerow([
                globalgazetteer_record.get('geonameid', ''),
                name,
                globalgazetteer_record.get('country_code', ''),
                '',
                '',
                'unexpected_error',
                str(e),
                feature_class,
                feature_code
            ])
            command_instance.invalid_coords_count += 1
        coordinates_point = None
    
    # Map country code to country name if needed
    country_name = globalgazetteer_record.get('country_name', '')
    if not country_name and globalgazetteer_record.get('country_code'):
        country_name = get_country_name_from_code(globalgazetteer_record.get('country_code'))

    # Build display name with hierarchy fallback
    name = globalgazetteer_record.get('name', '').strip()
    admin1 = globalgazetteer_record.get('admin1_code', '')
    admin2 = globalgazetteer_record.get('admin2_code', '')
    
    # Create hierarchical display name
    display_parts = [name]
    if admin2:
        display_parts.append(admin2)
    if admin1:
        display_parts.append(admin1)
    if country_name:
        display_parts.append(country_name)
    
    display_name = ', '.join(display_parts)
    
    mapped_record = {
        'name': name,
        'name_lower': name.lower(),
        'display_name': display_name,
        'alternate_names': alternate_names,
        'place_type': get_feature_code_mapping(feature_code),
        'feature_class': feature_class,
        'feature_code': feature_code,
        'coordinates': coordinates_point,
        'country_code': globalgazetteer_record.get('country_code', '').upper(),
        'country_name': country_name,
        'country': country_name or '',  # Set country field from country_name
        'admin_level_1': admin1,
        'admin_level_2': admin2,
        'population': population,
        'elevation': elevation,
        'timezone': globalgazetteer_record.get('timezone', ''),
        'modification_date': globalgazetteer_record.get('modification_date'),
        'external_id': globalgazetteer_record.get('geonameid') or globalgazetteer_record.get('id'),
        'search_tier': calculate_tier_priority(feature_code, feature_class, population),
        'confidence_score': calculate_confidence_score(
            feature_code, feature_class, population, alternate_names, elevation
        ),
        'importance': _calculate_normalized_importance(population),  # Normalized importance score
        'geohash': generate_geohash(lat, lon, precision=8),  # Compute geohash for spatial clustering
    }

    # DEBUG COORDINATE MAPPING: Log final mapped coordinates
    if debug_coords and command_instance and hasattr(command_instance, 'processed_count') and command_instance.processed_count < 10:
        geonameid = globalgazetteer_record.get('geonameid', 'unknown')
        coord_str = f"Point({coordinates_point.x}, {coordinates_point.y})" if coordinates_point else "None"
        command_instance.stdout.write(f"DEBUG MAP [{geonameid}] FINAL: coordinates={coord_str}")

    return mapped_record


def validate_and_clean_batch(batch_data: List[Dict]) -> List[Dict]:
    """
    Validate and clean a batch of records, removing invalid entries.
    Handles both raw records (with latitude/longitude) and mapped records (with coordinates Point).
    
    Args:
        batch_data: List of records to validate
        
    Returns:
        List of valid, cleaned records
    """
    valid_records = []
    
    for record in batch_data:
        # Basic validation
        if not record.get('name'):
            continue
            
        # Coordinate validation - handle both formats
        has_coordinates = False
        
        # Check for mapped format (coordinates as Point)
        if 'coordinates' in record and record['coordinates']:
            try:
                from django.contrib.gis.geos import Point
                coords = record['coordinates']
                if isinstance(coords, Point):
                    lat, lon = coords.y, coords.x
                    if (-90 <= lat <= 90) and (-180 <= lon <= 180):
                        has_coordinates = True
            except Exception:
                pass
        
        # Check for raw format (latitude/longitude fields)
        if not has_coordinates and 'latitude' in record and 'longitude' in record:
            try:
                lat = float(record['latitude'])
                lon = float(record['longitude'])
                if (-90 <= lat <= 90) and (-180 <= lon <= 180):
                    has_coordinates = True
            except (ValueError, TypeError):
                pass
        
        if not has_coordinates:
            continue
            
        # Feature code validation
        feature_code = record.get('feature_code', '')
        if not feature_code or len(feature_code) > 10:
            continue
            
        valid_records.append(record)
        
    return valid_records


def find_potential_duplicates(batch_records: List[Dict], existing_external_ids: set) -> set:
    """
    Find duplicate external IDs in a batch against existing IDs.
    
    Args:
        batch_records: List of record dictionaries to check
        existing_external_ids: Set of existing external IDs in database
        
    Returns:
        Set of external IDs that are duplicates
    """
    duplicate_ids = set()
    
    for record in batch_records:
        external_id = record.get('external_id')
        if external_id and external_id in existing_external_ids:
            duplicate_ids.add(external_id)
    
    return duplicate_ids

def find_potential_globalgazetteer_duplicates(
    batch_records: List[Dict],
    existing_external_ids: set,
    timeout_seconds: Optional[int] = None,
    proximity_cap_override: Optional[int] = None,
    progress_logger: Optional[Any] = None,
) -> set:
    """
    Enhanced duplicate detection with memory monitoring and configurable performance caps.
    
    Args:
        batch_records: List of record dictionaries to check
        existing_external_ids: Set of existing external IDs in database
        
    Returns:
        Set of external IDs that are duplicates (external_id, proximity, or name-based)
    """
    import time
    import psutil
    from django.contrib.gis.geos import Point
    from django.contrib.gis.measure import Distance
    from django.conf import settings
    from datasets.models import GlobalGazetteer
    
    # Performance monitoring setup
    start_time = time.time()
    initial_memory = psutil.Process().memory_info().rss / 1024 / 1024  # MB
    
    # Get configurable performance settings
    proximity_search_cap = proximity_cap_override or getattr(settings, 'GLOBALGAZETTEER_PROXIMITY_SEARCH_CAP', 1000)
    memory_threshold_mb = getattr(settings, 'GLOBALGAZETTEER_MEMORY_THRESHOLD_MB', 512)
    proximity_distance_m = getattr(settings, 'GLOBALGAZETTEER_PROXIMITY_DISTANCE_M', 500)
    name_similarity_threshold = getattr(settings, 'GLOBALGAZETTEER_NAME_SIMILARITY_THRESHOLD', 0.85)
    # Optional wall-clock timeout for the entire dedup step
    wall_timeout = timeout_seconds or getattr(settings, 'GLOBALGAZETTEER_DEDUP_TIMEOUT_SECONDS', None)
    
    duplicate_ids = set()
    proximity_searches_count = 0
    memory_warnings = 0
    
    # First check external_id duplicates (existing logic)
    external_id_start = time.time()
    for record in batch_records:
        external_id = record.get('external_id')
        if external_id and external_id in existing_external_ids:
            duplicate_ids.add(external_id)
    external_id_time = time.time() - external_id_start
    
    logger.info(f"External ID duplicate check: {len(duplicate_ids)} duplicates found in {external_id_time:.3f}s")
    
    # Check proximity and name duplicates for non-external_id duplicates
    proximity_start = time.time()
    for i, record in enumerate(batch_records):
        # Periodic progress logging to provide heartbeat during long batches
        if progress_logger and i % 250 == 0 and i > 0:
            try:
                progress_logger.info(f"Advanced dedup progress: {i}/{len(batch_records)} records checked")
            except Exception:
                pass

        # Wall-clock timeout check
        if wall_timeout and (time.time() - start_time) > wall_timeout:
            logger.warning(f"Advanced dedup exceeded timeout ({wall_timeout}s); stopping early at record {i}")
            break
        external_id = record.get('external_id')
        if external_id in duplicate_ids:
            continue  # Already marked as duplicate
        
        # Check memory usage and proximity search cap
        if proximity_searches_count >= proximity_search_cap:
            logger.warning(f"Proximity search cap reached ({proximity_search_cap}), skipping remaining {len(batch_records) - i} records")
            break
            
        current_memory = psutil.Process().memory_info().rss / 1024 / 1024  # MB
        memory_delta = current_memory - initial_memory
        
        if memory_delta > memory_threshold_mb:
            memory_warnings += 1
            logger.warning(f"Memory usage increased by {memory_delta:.1f}MB (threshold: {memory_threshold_mb}MB)")
            # Force garbage collection to free memory
            import gc
            gc.collect()
            
        name = record.get('name', '').strip().lower()
        if not name:
            continue
            
        try:
            # Enhanced coordinate validation and processing
            coordinates = record.get('coordinates')
            if coordinates and hasattr(coordinates, 'x') and hasattr(coordinates, 'y'):
                # Extract lon/lat from GEOS Point
                try:
                    lon = coordinates.x
                    lat = coordinates.y
                    
                    # Additional type validation for PostGIS compatibility
                    try:
                        lon = float(lon)
                        lat = float(lat)
                        
                        # Validate extracted coordinates
                        if not _is_valid_coordinate(lat, lon):
                            logger.warning(f"Invalid coordinates from GEOS Point for duplicate check: lat={lat}, lon={lon}")
                            # Fall back to name-only duplicate detection
                            nearby_entries = []
                        else:
                            # Create validated Point for query - reconstruct to ensure clean numeric values
                            try:
                                from django.contrib.gis.geos import Point
                                validated_point = Point(lon, lat, srid=4326)
                                
                                # Instrument proximity search timing
                                search_start = time.time()
                                proximity_searches_count += 1
                                
                                # Check for existing entries within configurable distance with similar names
                                # Use distance lookup instead of dwithin for better compatibility
                                from django.contrib.gis.measure import D
                                nearby_entries = GlobalGazetteer.objects.filter(
                                    coordinates__distance_lte=(validated_point, D(m=proximity_distance_m)),
                                    name_lower__icontains=name[:10]  # First 10 chars for performance
                                ).values('external_id', 'name_lower', 'alternate_names')[:20]  # Limit results for performance
                                
                            except Exception as e:
                                logger.warning(f"DWithin query failed for coordinates lat={lat}, lon={lon}: {e}")
                                # Fall back to name-only duplicate detection
                                nearby_entries = []
                                
                    except (TypeError, ValueError) as e:
                        logger.warning(f"Non-numeric coordinates from GEOS Point: lat={lat}, lon={lon}, error: {e}")
                        nearby_entries = []
                except Exception as e:
                    logger.warning(f"Error extracting coordinates from Point object: {e}")
                    nearby_entries = []
                    
            else:
                # No valid coordinates - use name-only duplicate detection
                logger.debug(f"No coordinates for record '{name}', using name-only duplicate detection")
                nearby_entries = []
            
            # If proximity search failed or no coordinates, use name-only duplicate detection
            if not nearby_entries and coordinates is None:
                # Name-only duplicate detection for records without coordinates
                try:
                    nearby_entries = GlobalGazetteer.objects.filter(
                        name_lower=name.lower(),
                        country_code=record.get('country_code', '')
                    ).values('external_id', 'name_lower', 'alternate_names')[:10]
                except Exception as e:
                    logger.warning(f"Name-only duplicate query failed for '{name}': {e}")
                    nearby_entries = []
            
            search_start = time.time()  # Start timing for similarity checks
            
            search_time = time.time() - search_start
            if search_time > 0.1:  # Log slow proximity searches (>100ms)
                logger.warning(f"Slow proximity search for '{name}': {search_time:.3f}s")
            
            for nearby in nearby_entries:
                # Check name similarity
                similarity = calculate_name_similarity(name, nearby['name_lower'])
                
                # Check alternate names similarity
                alt_similarity = 0.0
                if nearby.get('alternate_names'):
                    for alt_name in nearby['alternate_names']:
                        if isinstance(alt_name, str):
                            alt_sim = calculate_name_similarity(name, alt_name.lower())
                            alt_similarity = max(alt_similarity, alt_sim)
                
                # Mark as duplicate if high similarity and proximity
                if similarity > name_similarity_threshold or alt_similarity > name_similarity_threshold:
                    duplicate_ids.add(external_id)
                    break
                    
        except (ValueError, TypeError) as e:
            # Skip if coordinates are invalid
            logger.warning(f"Invalid coordinates for duplicate check: {e}")
            continue
    
    # Performance summary logging
    total_time = time.time() - start_time
    proximity_time = time.time() - proximity_start
    final_memory = psutil.Process().memory_info().rss / 1024 / 1024  # MB
    memory_used = final_memory - initial_memory
    
    logger.info(f"Duplicate detection performance summary:")
    logger.info(f"  - Total time: {total_time:.3f}s")
    logger.info(f"  - External ID check: {external_id_time:.3f}s")
    logger.info(f"  - Proximity searches: {proximity_searches_count}/{len(batch_records)} records, {proximity_time:.3f}s")
    logger.info(f"  - Memory usage: {memory_used:+.1f}MB (warnings: {memory_warnings})")
    logger.info(f"  - Duplicates found: {len(duplicate_ids)} total")
    
    # Log threshold violations
    if proximity_searches_count >= proximity_search_cap:
        logger.warning(f"Proximity search cap hit: {proximity_searches_count}/{proximity_search_cap}")
    if memory_warnings > 0:
        logger.warning(f"Memory threshold exceeded {memory_warnings} times during deduplication")
    
    return duplicate_ids


def generate_geohash(lat: float, lon: float, precision: int = 8) -> str:
    """
    Generate geohash for spatial clustering (extracted from GlobalGazetteer model).
    
    Args:
        lat: Latitude coordinate
        lon: Longitude coordinate  
        precision: Geohash precision (default: 8)
        
    Returns:
        Generated geohash string
    """
    lat_range = [-90.0, 90.0]
    lon_range = [-180.0, 180.0]
    
    geohash = ''
    bit = 0
    ch = 0
    even = True
    
    base32 = '0123456789bcdefghjkmnpqrstuvwxyz'
    
    while len(geohash) < precision:
        if even:  # longitude
            mid = (lon_range[0] + lon_range[1]) / 2
            if lon >= mid:
                ch |= (1 << (4 - bit))
                lon_range[0] = mid
            else:
                lon_range[1] = mid
        else:  # latitude
            mid = (lat_range[0] + lat_range[1]) / 2
            if lat >= mid:
                ch |= (1 << (4 - bit))
                lat_range[0] = mid
            else:
                lat_range[1] = mid
        
        even = not even
        
        if bit < 4:
            bit += 1
        else:
            geohash += base32[ch]
            bit = 0
            ch = 0
            
    return geohash


def calculate_name_similarity(name1: str, name2: str) -> float:
    """
    Calculate fuzzy string similarity between two names.
    
    Args:
        name1: First name
        name2: Second name
        
    Returns:
        Similarity score between 0.0 and 1.0
    """
    return SequenceMatcher(None, name1.lower(), name2.lower()).ratio()


# Feature classification helpers

def is_populated_place(feature_code: str) -> bool:
    """Check if feature is a populated place (any PPL* code)."""
    return feature_code.startswith('PPL')


def is_administrative(feature_code: str) -> bool:
    """Check if feature is administrative division."""
    return feature_code.startswith('ADM') or feature_code in ['PCL', 'PCLD', 'PCLI', 'TERR']


def is_natural_feature(feature_code: str) -> bool:
    """Check if feature is natural (mountains, water, etc.)."""
    natural_prefixes = ['MT', 'PK', 'VLC', 'HLL', 'RDG', 'VAL', 'LK', 'RV', 'STM', 'BAY', 'ISL']
    return any(feature_code.startswith(prefix) for prefix in natural_prefixes)


def is_infrastructure(feature_code: str) -> bool:
    """Check if feature is man-made infrastructure."""
    infrastructure_codes = ['AIRP', 'AIRF', 'PORT', 'RSTN', 'SCH', 'HSP', 'UNIV', 'BDG', 'TNL', 'DAM']
    return feature_code in infrastructure_codes


def get_search_tier(feature_class: str, feature_code: str, population: Optional[int] = None) -> int:
    """Determine which search tier feature belongs to."""
    return calculate_tier_priority(feature_code, feature_class, population)
