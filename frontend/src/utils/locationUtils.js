/**
 * Global location utilities for handling international location detection,
 * formatting, and error handling.
 */

// Country flag emoji mapping
const COUNTRY_FLAGS = {
  'GB': '🇬🇧', 'US': '🇺🇸', 'CA': '🇨🇦', 'AU': '🇦🇺', 'NZ': '🇳🇿',
  'FR': '🇫🇷', 'DE': '🇩🇪', 'ES': '🇪🇸', 'IT': '🇮🇹', 'NL': '🇳🇱',
  'BE': '🇧🇪', 'CH': '🇨🇭', 'AT': '🇦🇹', 'SE': '🇸🇪', 'NO': '🇳🇴',
  'DK': '🇩🇰', 'FI': '🇫🇮', 'IS': '🇮🇸', 'IE': '🇮🇪', 'PT': '🇵🇹',
  'GR': '🇬🇷', 'PL': '🇵🇱', 'CZ': '🇨🇿', 'SK': '🇸🇰', 'HU': '🇭🇺',
  'RO': '🇷🇴', 'BG': '🇧🇬', 'HR': '🇭🇷', 'SI': '🇸🇮', 'EE': '🇪🇪',
  'LV': '🇱🇻', 'LT': '🇱🇹', 'JP': '🇯🇵', 'KR': '🇰🇷', 'CN': '🇨🇳',
  'IN': '🇮🇳', 'SG': '🇸🇬', 'HK': '🇭🇰', 'TW': '🇹🇼', 'TH': '🇹🇭',
  'MY': '🇲🇾', 'PH': '🇵🇭', 'ID': '🇮🇩', 'VN': '🇻🇳', 'BR': '🇧🇷',
  'MX': '🇲🇽', 'AR': '🇦🇷', 'CL': '🇨🇱', 'CO': '🇨🇴', 'PE': '🇵🇪',
  'ZA': '🇿🇦', 'EG': '🇪🇬', 'MA': '🇲🇦', 'KE': '🇰🇪', 'NG': '🇳🇬',
  'RU': '🇷🇺', 'UA': '🇺🇦', 'TR': '🇹🇷', 'SA': '🇸🇦', 'AE': '🇦🇪',
  'IL': '🇮🇱', 'IQ': '🇮🇶', 'IR': '🇮🇷', 'AF': '🇦🇫', 'PK': '🇵🇰'
};

// Language preferences by country
const COUNTRY_LANGUAGES = {
  'GB': 'en', 'US': 'en', 'CA': 'en', 'AU': 'en', 'NZ': 'en', 'IE': 'en',
  'FR': 'fr', 'BE': 'fr', 'CH': 'de', 'DE': 'de', 'AT': 'de',
  'ES': 'es', 'MX': 'es', 'AR': 'es', 'CL': 'es', 'CO': 'es', 'PE': 'es',
  'IT': 'it', 'NL': 'nl', 'PT': 'pt', 'BR': 'pt',
  'RU': 'ru', 'UA': 'uk', 'PL': 'pl', 'CZ': 'cs', 'SK': 'sk',
  'JP': 'ja', 'KR': 'ko', 'CN': 'zh', 'TW': 'zh', 'HK': 'zh',
  'TR': 'tr', 'SA': 'ar', 'EG': 'ar', 'MA': 'ar'
};

// Geographic feature keywords in multiple languages
const GEOGRAPHIC_KEYWORDS = {
  en: [
    'mount', 'mountain', 'mt', 'peak', 'hill', 'valley', 'ridge', 'plateau',
    'lake', 'river', 'stream', 'creek', 'bay', 'gulf', 'strait', 'channel',
    'sea', 'ocean', 'coast', 'beach', 'island', 'cape', 'point', 'peninsula',
    'forest', 'park', 'reserve', 'national park', 'state park', 'nature reserve',
    'airport', 'port', 'harbour', 'harbor', 'station', 'terminal', 'bridge',
    'city', 'town', 'village', 'suburb', 'district', 'neighbourhood', 'quarter',
    'county', 'province', 'state', 'region', 'territory', 'prefecture',
    'north', 'south', 'east', 'west', 'upper', 'lower', 'new', 'old', 'great', 'little'
  ],
  fr: [
    'mont', 'montagne', 'pic', 'colline', 'vallée', 'lac', 'rivière', 'mer',
    'île', 'cap', 'forêt', 'parc', 'ville', 'commune', 'département', 'région',
    'aéroport', 'port', 'gare', 'pont', 'nord', 'sud', 'est', 'ouest'
  ],
  de: [
    'berg', 'gebirge', 'gipfel', 'hügel', 'tal', 'see', 'fluss', 'meer',
    'insel', 'wald', 'park', 'stadt', 'dorf', 'kreis', 'land', 'region',
    'flughafen', 'hafen', 'bahnhof', 'brücke', 'nord', 'süd', 'ost', 'west'
  ],
  es: [
    'monte', 'montaña', 'cerro', 'colina', 'valle', 'lago', 'río', 'mar',
    'isla', 'cabo', 'bosque', 'parque', 'ciudad', 'pueblo', 'provincia', 'región',
    'aeropuerto', 'puerto', 'estación', 'puente', 'norte', 'sur', 'este', 'oeste'
  ]
};

// Comprehensive ISO 3166-1 country name to code mapping
// Includes common names, official names, and alternative spellings
const ISO_COUNTRY_MAPPINGS = {
  // English-speaking countries
  'afghanistan': 'AF', 'albania': 'AL', 'algeria': 'DZ', 'andorra': 'AD', 'angola': 'AO',
  'antigua and barbuda': 'AG', 'antigua': 'AG', 'barbuda': 'AG', 'argentina': 'AR', 'armenia': 'AM',
  'australia': 'AU', 'austria': 'AT', 'azerbaijan': 'AZ', 'bahamas': 'BS', 'bahrain': 'BH',
  'bangladesh': 'BD', 'barbados': 'BB', 'belarus': 'BY', 'belgium': 'BE', 'belize': 'BZ',
  'benin': 'BJ', 'bhutan': 'BT', 'bolivia': 'BO', 'bosnia and herzegovina': 'BA', 'bosnia': 'BA',
  'herzegovina': 'BA', 'botswana': 'BW', 'brazil': 'BR', 'brunei': 'BN', 'bulgaria': 'BG',
  'burkina faso': 'BF', 'burundi': 'BI', 'cabo verde': 'CV', 'cape verde': 'CV', 'cambodia': 'KH',
  'cameroon': 'CM', 'canada': 'CA', 'central african republic': 'CF', 'chad': 'TD', 'chile': 'CL',
  'china': 'CN', 'colombia': 'CO', 'comoros': 'KM', 'congo': 'CG', 'democratic republic of congo': 'CD',
  'costa rica': 'CR', 'croatia': 'HR', 'cuba': 'CU', 'cyprus': 'CY', 'czech republic': 'CZ',
  'czechia': 'CZ', 'denmark': 'DK', 'djibouti': 'DJ', 'dominica': 'DM', 'dominican republic': 'DO',
  'ecuador': 'EC', 'egypt': 'EG', 'el salvador': 'SV', 'equatorial guinea': 'GQ', 'eritrea': 'ER',
  'estonia': 'EE', 'eswatini': 'SZ', 'swaziland': 'SZ', 'ethiopia': 'ET', 'fiji': 'FJ',
  'finland': 'FI', 'france': 'FR', 'gabon': 'GA', 'gambia': 'GM', 'georgia': 'GE',
  'germany': 'DE', 'deutschland': 'DE', 'ghana': 'GH', 'greece': 'GR', 'grenada': 'GD',
  'guatemala': 'GT', 'guinea': 'GN', 'guinea bissau': 'GW', 'guyana': 'GY', 'haiti': 'HT',
  'honduras': 'HN', 'hungary': 'HU', 'iceland': 'IS', 'india': 'IN', 'indonesia': 'ID',
  'iran': 'IR', 'iraq': 'IQ', 'ireland': 'IE', 'israel': 'IL', 'italy': 'IT',
  'ivory coast': 'CI', 'cote divoire': 'CI', 'jamaica': 'JM', 'japan': 'JP', 'jordan': 'JO',
  'kazakhstan': 'KZ', 'kenya': 'KE', 'kiribati': 'KI', 'north korea': 'KP', 'south korea': 'KR',
  'korea': 'KR', 'kuwait': 'KW', 'kyrgyzstan': 'KG', 'laos': 'LA', 'latvia': 'LV',
  'lebanon': 'LB', 'lesotho': 'LS', 'liberia': 'LR', 'libya': 'LY', 'liechtenstein': 'LI',
  'lithuania': 'LT', 'luxembourg': 'LU', 'madagascar': 'MG', 'malawi': 'MW', 'malaysia': 'MY',
  'maldives': 'MV', 'mali': 'ML', 'malta': 'MT', 'marshall islands': 'MH', 'mauritania': 'MR',
  'mauritius': 'MU', 'mexico': 'MX', 'micronesia': 'FM', 'moldova': 'MD', 'monaco': 'MC',
  'mongolia': 'MN', 'montenegro': 'ME', 'morocco': 'MA', 'mozambique': 'MZ', 'myanmar': 'MM',
  'burma': 'MM', 'namibia': 'NA', 'nauru': 'NR', 'nepal': 'NP', 'netherlands': 'NL',
  'holland': 'NL', 'new zealand': 'NZ', 'nicaragua': 'NI', 'niger': 'NE', 'nigeria': 'NG',
  'north macedonia': 'MK', 'macedonia': 'MK', 'norway': 'NO', 'oman': 'OM', 'pakistan': 'PK',
  'palau': 'PW', 'panama': 'PA', 'papua new guinea': 'PG', 'paraguay': 'PY', 'peru': 'PE',
  'philippines': 'PH', 'poland': 'PL', 'portugal': 'PT', 'qatar': 'QA', 'romania': 'RO',
  'russia': 'RU', 'russian federation': 'RU', 'rwanda': 'RW', 'saint kitts and nevis': 'KN',
  'saint lucia': 'LC', 'saint vincent and the grenadines': 'VC', 'samoa': 'WS', 'san marino': 'SM',
  'sao tome and principe': 'ST', 'saudi arabia': 'SA', 'senegal': 'SN', 'serbia': 'RS',
  'seychelles': 'SC', 'sierra leone': 'SL', 'singapore': 'SG', 'slovakia': 'SK', 'slovenia': 'SI',
  'solomon islands': 'SB', 'somalia': 'SO', 'south africa': 'ZA', 'south sudan': 'SS',
  'spain': 'ES', 'sri lanka': 'LK', 'sudan': 'SD', 'suriname': 'SR', 'sweden': 'SE',
  'switzerland': 'CH', 'syria': 'SY', 'taiwan': 'TW', 'tajikistan': 'TJ', 'tanzania': 'TZ',
  'thailand': 'TH', 'timor leste': 'TL', 'east timor': 'TL', 'togo': 'TG', 'tonga': 'TO',
  'trinidad and tobago': 'TT', 'tunisia': 'TN', 'turkey': 'TR', 'turkmenistan': 'TM',
  'tuvalu': 'TV', 'uganda': 'UG', 'ukraine': 'UA', 'united arab emirates': 'AE', 'uae': 'AE',
  'united kingdom': 'GB', 'uk': 'GB', 'britain': 'GB', 'great britain': 'GB', 'england': 'GB',
  'scotland': 'GB', 'wales': 'GB', 'northern ireland': 'GB', 'united states': 'US',
  'usa': 'US', 'america': 'US', 'united states of america': 'US', 'uruguay': 'UY',
  'uzbekistan': 'UZ', 'vanuatu': 'VU', 'vatican': 'VA', 'vatican city': 'VA', 'venezuela': 'VE',
  'vietnam': 'VN', 'viet nam': 'VN', 'yemen': 'YE', 'zambia': 'ZM', 'zimbabwe': 'ZW',
  
  // Additional common alternatives and abbreviations
  'us': 'US', 'states': 'US',
  'espana': 'ES', 'espagne': 'ES',
  'italia': 'IT', 'italie': 'IT',
  'nederland': 'NL', 'pays bas': 'NL',
  'osterreich': 'AT', 'autriche': 'AT',
  'schweiz': 'CH', 'suisse': 'CH', 'svizzera': 'CH',
  'belgie': 'BE', 'belgique': 'BE',
  'ceska republika': 'CZ', 'republique tcheque': 'CZ',
  'magyarorszag': 'HU', 'hongrie': 'HU',
  'polska': 'PL', 'pologne': 'PL',
  'rossiya': 'RU', 'russie': 'RU',
  'zhongguo': 'CN', 'chine': 'CN',
  'nippon': 'JP', 'nihon': 'JP', 'japon': 'JP',
  'hanguk': 'KR', 'coree du sud': 'KR',
  'bharat': 'IN', 'inde': 'IN',
  'brasil': 'BR', 'bresil': 'BR'
};

/**
 * Resolve country name to ISO 3166-1 alpha-2 code
 * @param {string} countryName - Country name to resolve
 * @returns {string|null} - ISO country code or null if not found
 */
export const resolveCountryCode = (countryName) => {
  if (!countryName || typeof countryName !== 'string') {
    return null;
  }
  
  const normalized = countryName.toLowerCase().trim();
  return ISO_COUNTRY_MAPPINGS[normalized] || null;
};

/**
 * Enhanced country detection from query with multi-comma support
 * @param {string} query - Search query to analyze
 * @returns {string|null} - ISO country code or null
 */
export const detectCountryFromQuery = (query) => {
  if (!query || typeof query !== 'string') {
    return null;
  }
  
  const lowerQuery = query.toLowerCase().trim();
  
  // Handle multi-comma inputs: "City, State, Country" or "City, Region, Country"
  const parts = lowerQuery.split(',').map(part => part.trim()).filter(part => part.length > 0);
  
  if (parts.length >= 2) {
    // Check the last part (most likely to be country)
    const lastPart = parts[parts.length - 1];
    let countryCode = resolveCountryCode(lastPart);
    
    if (countryCode) {
      return countryCode;
    }
    
    // If multi-part query (3+ parts), also check second-to-last part
    // This handles cases like "New York, NY, USA" where "NY" might not be recognized
    if (parts.length >= 3) {
      const secondToLastPart = parts[parts.length - 2];
      countryCode = resolveCountryCode(secondToLastPart);
      if (countryCode) {
        return countryCode;
      }
    }
  }
  
  // Handle space-separated inputs: "90210 USA" or "London UK"
  const spaceParts = lowerQuery.split(/\s+/).filter(part => part.length > 0);
  
  if (spaceParts.length >= 2) {
    // Check the last word (most likely to be country)
    const lastWord = spaceParts[spaceParts.length - 1];
    const countryCode = resolveCountryCode(lastWord);
    
    if (countryCode) {
      return countryCode;
    }
  }
  
  return null; // Always defer to backend normalization when uncertain
};

/**
 * Intelligent global location detection using multiple patterns
 * @param {string} query - Search query to analyze
 * @returns {boolean} - True if query is likely a location
 */
export const isLikelyGlobalLocation = (query) => {
  if (!query || typeof query !== 'string' || query.length < 2) {
    return false;
  }

  const lowerQuery = query.toLowerCase().trim();
  
  // 1. Coordinate patterns
  if (detectCoordinates(query)) {
    return true;
  }
  
  // 2. International address patterns
  if (detectInternationalAddress(query)) {
    return true;
  }
  
  // 3. Non-ASCII characters (international place names)
  if (hasNonASCIICharacters(query)) {
    return true;
  }
  
  // 4. Geographic feature keywords
  if (detectLocationKeywords(query)) {
    return true;
  }
  
  // 5. International postal codes (with country hint if available)
  const countryHint = detectCountryFromQuery(query);
  
  if (countryHint && query.includes(' ')) {
    // For space-separated queries with country context, extract just the postal part
    const spaceParts = query.trim().split(/\s+/);
    if (spaceParts.length >= 2) {
      const firstPart = spaceParts[0];
      if (detectInternationalPostalCodes(firstPart, countryHint)) {
        return true;
      }
    }
  } else if (detectInternationalPostalCodes(query, countryHint)) {
    return true;
  }
  
  // 6. Country/region names
  if (detectCountryOrRegion(query)) {
    return true;
  }
  
  // 7. Major world cities
  const majorCities = [
    'london', 'paris', 'berlin', 'madrid', 'rome', 'amsterdam', 'vienna', 'zurich',
    'new york', 'los angeles', 'chicago', 'houston', 'miami', 'san francisco', 'boston', 'washington',
    'toronto', 'vancouver', 'montreal', 'sydney', 'melbourne', 'brisbane', 'perth', 'adelaide',
    'tokyo', 'osaka', 'kyoto', 'seoul', 'beijing', 'shanghai', 'hong kong', 'singapore',
    'mumbai', 'delhi', 'bangalore', 'chennai', 'kolkata', 'hyderabad', 'pune', 'ahmedabad',
    'bangkok', 'manila', 'jakarta', 'kuala lumpur', 'ho chi minh', 'hanoi',
    'moscow', 'st petersburg', 'kiev', 'warsaw', 'prague', 'budapest', 'bucharest',
    'istanbul', 'ankara', 'tel aviv', 'jerusalem', 'dubai', 'riyadh', 'doha', 'kuwait',
    'cairo', 'alexandria', 'casablanca', 'tunis', 'johannesburg', 'cape town', 'nairobi',
    'mexico city', 'sao paulo', 'rio de janeiro', 'buenos aires', 'lima', 'santiago', 'bogota'
  ];
  
  if (majorCities.includes(lowerQuery)) {
    return true;
  }
  
  return false;
};

/**
 * Detect coordinate patterns in various formats
 * @param {string} query - Query to check for coordinates
 * @returns {boolean} - True if coordinates detected
 */
export const detectCoordinates = (query) => {
  if (!query) return false;
  
  const coordinatePatterns = [
    // Decimal degrees: "51.5074, -0.1278" or "51.5074,-0.1278"
    /^-?(\d{1,3})\.(\d+),?\s*-?(\d{1,3})\.(\d+)$/,
    // Decimal degrees with N/S/E/W: "51.5074N, 0.1278W"
    /^(\d{1,3})\.(\d+)[NS],?\s*(\d{1,3})\.(\d+)[EW]$/i,
    // DMS format: "51°30'26.64"N 0°7'39.12"W"
    /^(\d{1,3})°(\d{1,2})'([\d.]+)"[NS],?\s*(\d{1,3})°(\d{1,2})'([\d.]+)"[EW]$/i,
    // Space-separated: "51.5074 -0.1278"
    /^-?(\d{1,3})\.(\d+)\s+-?(\d{1,3})\.(\d+)$/,
    // Parentheses format: "(51.5074, -0.1278)"
    /^\(-?(\d{1,3})\.(\d+),?\s*-?(\d{1,3})\.(\d+)\)$/
  ];
  
  return coordinatePatterns.some(pattern => pattern.test(query.trim()));
};

/**
 * Validate if a text part resolves to a valid country name
 * @param {string} text - Text to validate as country name
 * @returns {boolean} - True if text resolves to a valid country
 */
const _validateCountryNames = (text) => {
  if (!text || typeof text !== 'string') return false;
  return resolveCountryCode(text.trim()) !== null;
};

/**
 * Detect international address patterns with enhanced country validation
 * @param {string} query - Query to analyze
 * @returns {boolean} - True if international address pattern detected with valid country
 */
export const detectInternationalAddress = (query) => {
  if (!query) return false;
  
  const trimmedQuery = query.trim();
  
  // "City, Country" format - validate that trailing part is a country
  const twoPartMatch = trimmedQuery.match(/^(.+),\s*([^,]+)$/);
  if (twoPartMatch) {
    const [, cityPart, countryPart] = twoPartMatch;
    if (cityPart.length > 0 && _validateCountryNames(countryPart)) {
      return true;
    }
  }
  
  // "City, State, Country" format - validate trailing part is a country
  const threePartMatch = trimmedQuery.match(/^(.+),\s*([^,]+),\s*([^,]+)$/);
  if (threePartMatch) {
    const [, cityPart, statePart, countryPart] = threePartMatch;
    if (cityPart.length > 0 && statePart.length > 0 && _validateCountryNames(countryPart)) {
      return true;
    }
  }
  
  // "Location in Country" format - validate that part after "in" is a country
  const inPatternMatch = trimmedQuery.match(/\bin\s+([A-Z][a-zA-Z\s]+)$/i);
  if (inPatternMatch) {
    const [, countryPart] = inPatternMatch;
    if (_validateCountryNames(countryPart.trim())) {
      return true;
    }
  }
  
  // Fallback: only match comma-separated queries if we can validate at least one country
  if (trimmedQuery.includes(',')) {
    const parts = trimmedQuery.split(',').map(part => part.trim()).filter(part => part.length > 0);
    if (parts.length >= 2) {
      // Check if any of the latter parts resolve to countries
      for (let i = 1; i < parts.length; i++) {
        if (_validateCountryNames(parts[i])) {
          return true;
        }
      }
    }
  }
  
  return false;
};

/**
 * Check if query contains non-ASCII characters
 * @param {string} query - Query to check
 * @returns {boolean} - True if non-ASCII characters found
 */
export const hasNonASCIICharacters = (query) => {
  if (!query) return false;
  
  // Check for Unicode characters beyond basic ASCII
  // This includes accented characters, Cyrillic, Chinese, Arabic, etc.
  return /[^\u0020-\u007F]/.test(query);
};

/**
 * Detect location keywords in multiple languages
 * @param {string} query - Query to analyze
 * @returns {boolean} - True if location keywords found
 */
export const detectLocationKeywords = (query) => {
  if (!query) return false;
  
  const lowerQuery = query.toLowerCase();
  
  // Check keywords in multiple languages
  for (const [, keywords] of Object.entries(GEOGRAPHIC_KEYWORDS)) {
    if (keywords.some(keyword => 
      lowerQuery.includes(keyword) || 
      lowerQuery.startsWith(keyword + ' ') ||
      lowerQuery.endsWith(' ' + keyword)
    )) {
      return true;
    }
  }
  
  return false;
};

/**
 * Detect international postal codes
 * @param {string} query - Query to check
 * @returns {boolean} - True if postal code detected
 */
export const detectInternationalPostalCodes = (query, countryHint = null) => {
  if (!query || typeof query !== 'string') return false;
  
  const trimmedQuery = query.trim();
  
  // Require minimum length > 2 to avoid single/double digit false positives
  if (trimmedQuery.length <= 2) return false;
  
  // Only accept if query is ONLY the postal code (no other text)
  // This prevents false positives on queries like "population 12345"
  if (query.toLowerCase().includes(' ') && !isValidPostalWithSpace(trimmedQuery)) {
    return false;
  }
  
  // Deduplicated postal patterns with country context
  const postalPatterns = [
    // UK: SW1A 1AA, M1 1AA, B33 8TH (distinctive format)
    {
      pattern: /^[A-Z]{1,2}[0-9][A-Z0-9]?\s?[0-9][A-Z]{2}$/i,
      countries: ['GB', 'UK'],
      confidence: 0.9
    },
    // Canada: K1A 0A6, M5V 3L9 (distinctive format)
    {
      pattern: /^[A-Z]\d[A-Z]\s?\d[A-Z]\d$/i,
      countries: ['CA'],
      confidence: 0.9
    },
    // Netherlands: 1234 AB (distinctive format)
    {
      pattern: /^\d{4}\s?[A-Z]{2}$/i,
      countries: ['NL'],
      confidence: 0.9
    },
    // Japan: 123-4567 (distinctive format)
    {
      pattern: /^\d{3}-\d{4}$/,
      countries: ['JP'],
      confidence: 0.9
    },
    // US ZIP+4: 12345-6789 (distinctive format)
    {
      pattern: /^\d{5}-\d{4}$/,
      countries: ['US'],
      confidence: 0.9
    },
    // 5-digit codes (France, Germany, US) - require country context
    {
      pattern: /^\d{5}$/,
      countries: ['FR', 'DE', 'US'],
      confidence: 0.3, // Low confidence without context
      requiresContext: true
    },
    // 4-digit codes (Australia) - require country context
    {
      pattern: /^\d{4}$/,
      countries: ['AU'],
      confidence: 0.3, // Low confidence without context
      requiresContext: true
    }
  ];
  
  for (const patternObj of postalPatterns) {
    if (patternObj.pattern.test(trimmedQuery)) {
      // If pattern requires context, check if we have country hint
      if (patternObj.requiresContext) {
        if (!countryHint || !patternObj.countries.includes(countryHint.toUpperCase())) {
          continue; // Skip this pattern if no matching country context
        }
      }
      return true;
    }
  }
  
  return false;
};

// Helper function to check if a query with spaces is a valid postal code format
const isValidPostalWithSpace = (query) => {
  const spacePatterns = [
    /^[A-Z]{1,2}[0-9][A-Z0-9]?\s[0-9][A-Z]{2}$/i, // UK with space
    /^[A-Z]\d[A-Z]\s\d[A-Z]\d$/i, // Canada with space
    /^\d{4}\s[A-Z]{2}$/i // Netherlands with space
  ];
  return spacePatterns.some(pattern => pattern.test(query));
};

/**
 * Detect country or region names
 * @param {string} query - Query to check
 * @returns {boolean} - True if country/region detected
 */
export const detectCountryOrRegion = (query) => {
  if (!query) return false;
  
  const lowerQuery = query.toLowerCase();
  
  // Common country names and their variations
  const countries = [
    'united kingdom', 'uk', 'great britain', 'britain', 'england', 'scotland', 'wales', 'northern ireland',
    'united states', 'usa', 'america', 'canada', 'australia', 'new zealand',
    'france', 'germany', 'spain', 'italy', 'netherlands', 'belgium', 'switzerland',
    'sweden', 'norway', 'denmark', 'finland', 'iceland', 'ireland', 'portugal',
    'greece', 'poland', 'czech republic', 'slovakia', 'hungary', 'romania', 'bulgaria',
    'croatia', 'slovenia', 'estonia', 'latvia', 'lithuania', 'russia', 'ukraine',
    'japan', 'korea', 'china', 'india', 'singapore', 'hong kong', 'taiwan',
    'thailand', 'malaysia', 'philippines', 'indonesia', 'vietnam', 'brazil',
    'mexico', 'argentina', 'chile', 'colombia', 'peru', 'south africa',
    'egypt', 'morocco', 'kenya', 'nigeria', 'turkey', 'saudi arabia',
    'united arab emirates', 'uae', 'israel'
  ];
  
  return countries.some(country => 
    lowerQuery === country || 
    lowerQuery.endsWith(', ' + country) ||
    lowerQuery.startsWith(country + ',') ||
    lowerQuery.includes(' ' + country + ' ')
  );
};

/**
 * Format location suggestion with global context
 * @param {Object} location - Location object from geocoding
 * @returns {Object} - Formatted location suggestion
 */
export const formatLocationSuggestion = (location) => {
  if (!location) return null;
  
  const hierarchy = location.admin_hierarchy || {};
  const countryCode = location.country_code;
  const countryName = location.country_name;
  
  // Enhanced primary name extraction with fallback logic
  let primaryName;
  
  // Avoid over-splitting by being more careful with comma separation
  if (location.display_name && location.display_name.includes(',')) {
    // Only split on first comma to avoid breaking "City, State, Country" formats
    primaryName = location.display_name.split(',')[0].trim();
  } else {
    // Fallback to text/name without splitting
    primaryName = location.display_name || location.text || location.name || 'Unknown Location';
  }
  
  // Build display components with enhanced duplicate detection
  const components = [];
  const usedComponents = new Set(); // Track components to avoid duplicates
  
  // Add primary name (always first)
  components.push(primaryName);
  usedComponents.add(primaryName.toLowerCase().trim());
  
  // Helper function to normalize component names for duplicate detection
  const normalizeComponent = (component) => {
    if (!component) return '';
    return component.toLowerCase().trim()
      .replace(/\s+/g, ' ') // Normalize whitespace
      .replace(/[,.]/g, ''); // Remove punctuation
  };
  
  // Helper function to check if component should be included
  const shouldIncludeComponent = (component) => {
    if (!component || typeof component !== 'string') return false;
    
    const normalized = normalizeComponent(component);
    if (!normalized || usedComponents.has(normalized)) return false;
    
    // Additional check: avoid including component if it's contained within primaryName
    const normalizedPrimary = normalizeComponent(primaryName);
    if (normalizedPrimary.includes(normalized) || normalized.includes(normalizedPrimary)) {
      return false;
    }
    
    return true;
  };
  
  // Parse known admin levels (level_1, level_2, level_3) when distinct
  const adminLevels = ['level_1', 'level_2', 'level_3'];
  
  for (const level of adminLevels) {
    const component = hierarchy[level];
    if (shouldIncludeComponent(component)) {
      components.push(component);
      usedComponents.add(normalizeComponent(component));
    }
  }
  
  // Add country name if distinct and not already included
  if (shouldIncludeComponent(countryName)) {
    components.push(countryName);
    usedComponents.add(normalizeComponent(countryName));
  }
  
  return {
    formattedName: components.join(', '),
    primaryName,
    countryFlag: getCountryFlag(countryCode),
    countryCode,
    countryName,
    adminHierarchy: hierarchy,
    coordinates: typeof location.lat === 'number' && typeof location.lon === 'number' ? 
      formatCoordinates(location.lat, location.lon) : null,
    confidence: location.confidence_score,
    provider: location.provider,
    locationType: location.place_type || location.type || 'place',
    timezone: location.timezone,
    elevation: location.elevation
  };
};

/**
 * Format administrative hierarchy for display
 * @param {Object} hierarchy - Administrative hierarchy object
 * @returns {string} - Formatted hierarchy string
 */
export const formatAdminHierarchy = (hierarchy) => {
  if (!hierarchy || typeof hierarchy !== 'object') return '';
  
  const levels = [];
  if (hierarchy.level_1) levels.push(hierarchy.level_1);
  if (hierarchy.level_2) levels.push(hierarchy.level_2);
  if (hierarchy.level_3) levels.push(hierarchy.level_3);
  
  return levels.join(', ');
};

/**
 * Get country flag emoji
 * @param {string} countryCode - ISO 2-letter country code
 * @returns {string} - Country flag emoji or fallback
 */
export const getCountryFlag = (countryCode) => {
  if (!countryCode || typeof countryCode !== 'string') return '🌍';
  
  const code = countryCode.toUpperCase();
  return COUNTRY_FLAGS[code] || '🌍';
};

/**
 * Format coordinates for display
 * @param {number} lat - Latitude
 * @param {number} lon - Longitude
 * @returns {string} - Formatted coordinate string
 */
export const formatCoordinates = (lat, lon) => {
  if (typeof lat !== 'number' || typeof lon !== 'number') return '';
  
  return `${lat.toFixed(4)}°, ${lon.toFixed(4)}°`;
};

/**
 * Get user-friendly geocoding error message
 * @param {Object} error - Error object from geocoding
 * @returns {string} - User-friendly error message
 */
export const getGeocodingErrorMessage = (error) => {
  if (!error) return 'An unknown error occurred';
  
  // Network errors
  if (error.code === 'NETWORK_ERROR' || error.message?.includes('Network')) {
    return 'Unable to connect to location services. Please check your internet connection and try again.';
  }
  
  // Rate limiting
  if (error.code === 'RATE_LIMITED' || error.status === 429) {
    return 'Location search temporarily unavailable due to high demand. Please try again in a moment.';
  }
  
  // Service unavailable
  if (error.code === 'SERVICE_UNAVAILABLE' || error.status >= 500) {
    return 'Location services are temporarily unavailable. Please try again later.';
  }
  
  // No results found
  if (error.code === 'NO_RESULTS' || error.message?.includes('not found')) {
    return 'Location not found. Try searching for a nearby city or landmark instead.';
  }
  
  // Invalid query
  if (error.code === 'INVALID_QUERY') {
    return 'Please enter a valid location name, address, or coordinates.';
  }
  
  // Timeout
  if (error.code === 'TIMEOUT') {
    return 'Location search timed out. Please try a simpler search term.';
  }
  
  // Generic fallback
  return 'Unable to find that location. Please try a different search term.';
};

/**
 * Determine if geocoding should be retried
 * @param {Object} error - Error from geocoding attempt
 * @returns {boolean} - True if retry is recommended
 */
export const shouldRetryGeocoding = (error) => {
  if (!error) return false;
  
  const retryableCodes = ['NETWORK_ERROR', 'TIMEOUT', 'SERVICE_UNAVAILABLE'];
  const retryableStatuses = [500, 502, 503, 504];
  
  return retryableCodes.includes(error.code) || 
         retryableStatuses.includes(error.status);
};

/**
 * Get fallback suggestions when geocoding fails
 * @param {string} query - Original search query
 * @returns {Array} - Array of fallback suggestions
 */
export const getFallbackSuggestions = (query) => {
  if (!query) return [];
  
  const suggestions = [];
  
  // If it looks like coordinates, suggest coordinate formats
  if (/[\d.,-\s]+/.test(query)) {
    suggestions.push({
      type: 'tip',
      text: 'Try coordinates in format: "51.5074, -0.1278"',
      icon: '📍'
    });
  }
  
  // If it contains commas, suggest city/country format
  if (query.includes(',')) {
    suggestions.push({
      type: 'tip', 
      text: 'Try format: "City, Country" (e.g., "Paris, France")',
      icon: '🌍'
    });
  }
  
  // General tips
  suggestions.push({
    type: 'tip',
    text: 'Try searching for a nearby major city',
    icon: '🏙️'
  });
  
  suggestions.push({
    type: 'tip',
    text: 'Check spelling and try alternative names',
    icon: '📝'
  });
  
  return suggestions;
};

/**
 * Normalize country code between 2-letter and 3-letter formats
 * @param {string} code - Country code to normalize
 * @returns {string} - Normalized 2-letter country code
 */
export const normalizeCountryCode = (code) => {
  if (!code || typeof code !== 'string') return null;
  
  const upperCode = code.toUpperCase();
  
  // If it's already 2-letter, return as-is (if valid)
  if (upperCode.length === 2 && COUNTRY_FLAGS[upperCode]) {
    return upperCode;
  }
  
  // Convert common 3-letter codes to 2-letter
  const threeToTwo = {
    'GBR': 'GB', 'USA': 'US', 'CAN': 'CA', 'AUS': 'AU', 'NZL': 'NZ',
    'FRA': 'FR', 'DEU': 'DE', 'ESP': 'ES', 'ITA': 'IT', 'NLD': 'NL',
    'BEL': 'BE', 'CHE': 'CH', 'AUT': 'AT', 'SWE': 'SE', 'NOR': 'NO',
    'DNK': 'DK', 'FIN': 'FI', 'ISL': 'IS', 'IRL': 'IE', 'PRT': 'PT',
    'JPN': 'JP', 'KOR': 'KR', 'CHN': 'CN', 'IND': 'IN', 'SGP': 'SG',
    'RUS': 'RU', 'UKR': 'UA', 'TUR': 'TR', 'SAU': 'SA', 'ARE': 'AE'
  };
  
  return threeToTwo[upperCode] || null;
};

/**
 * Get preferred language for country
 * @param {string} countryCode - ISO 2-letter country code
 * @returns {string} - Language code (default: 'en')
 */
export const getLanguageFromCountry = (countryCode) => {
  if (!countryCode) return 'en';
  
  return COUNTRY_LANGUAGES[countryCode.toUpperCase()] || 'en';
};

/**
 * Format international address based on country conventions
 * @param {Object} components - Address components
 * @returns {string} - Formatted address
 */
export const formatInternationalAddress = (components) => {
  if (!components || typeof components !== 'object') return '';
  
  const {
    house_number,
    road,
    city,
    state,
    country,
    postcode,
    country_code
  } = components;
  
  // Format based on country conventions
  const countryCode = normalizeCountryCode(country_code);
  
  if (countryCode === 'US' || countryCode === 'CA') {
    // North American format: "123 Main St, City, State 12345"
    const parts = [];
    if (house_number && road) parts.push(`${house_number} ${road}`);
    else if (road) parts.push(road);
    if (city) parts.push(city);
    if (state && postcode) parts.push(`${state} ${postcode}`);
    else if (state) parts.push(state);
    return parts.join(', ');
  } else if (countryCode === 'GB') {
    // UK format: "123 Main Road, City, County, SW1A 1AA"
    const parts = [];
    if (house_number && road) parts.push(`${house_number} ${road}`);
    else if (road) parts.push(road);
    if (city) parts.push(city);
    if (state) parts.push(state);
    if (postcode) parts.push(postcode);
    return parts.join(', ');
  } else {
    // General international format
    const parts = [];
    if (road) parts.push(road);
    if (city) parts.push(city);
    if (state) parts.push(state);
    if (postcode) parts.push(postcode);
    if (country && country !== city && country !== state) parts.push(country);
    return parts.join(', ');
  }
};

/**
 * Escape special regex characters in a string
 * @param {string} string - String to escape
 * @returns {string} - Escaped string
 */
const escapeRegex = (string) => string.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/**
 * Check if query contains language-specific keywords using word boundary matching
 * @param {string} query - Search query to analyze
 * @param {Array} keywords - Array of keywords to check
 * @returns {boolean} - True if keywords found with word boundaries
 */
const checkLanguageKeywords = (query, keywords) => {
  const lowerQuery = query.toLowerCase();
  return keywords.some(word => {
    // Use word boundaries to prevent substring false positives
    const regex = new RegExp(`\\b${escapeRegex(word.toLowerCase())}\\b`, 'i');
    return regex.test(lowerQuery);
  });
};

/**
 * Detect language from character patterns with improved thresholds
 * @param {string} query - Search query to analyze
 * @returns {string|null} - Detected language or null
 */
const detectLanguageFromCharacters = (query) => {
  // Minimum threshold: need multiple accented chars for confidence
  const thresholds = {
    minChars: 2,              // Minimum accented characters
    minPercentage: 0.15       // 15% of query must be accented
  };

  const patterns = {
    de: {
      pattern: /[äöüß]/gi,
      exclusions: /\b(ae|oe|ue|ss)\b/gi  // Common transliterations
    },
    fr: {
      pattern: /[àâäéèêëïîôöùûüÿç]/gi,
      exclusions: /\b(cafe|resume|elite|naivete)\b/gi  // Common borrowed words
    },
    es: {
      pattern: /[áéíóúñü]/gi,
      exclusions: /\b(pinata|jalapeno|senor|senorita)\b/gi
    }
  };

  for (const [lang, config] of Object.entries(patterns)) {
    const matches = query.match(config.pattern) || [];
    const exclusionMatches = query.match(config.exclusions) || [];

    if (exclusionMatches.length > 0) continue;

    if (matches.length >= thresholds.minChars &&
        (matches.length / query.length) >= thresholds.minPercentage) {
      return lang;
    }
  }

  // Check for non-Latin scripts (these are more reliable)
  if (/[а-я]/i.test(query)) return 'ru';
  if (/[\u4e00-\u9fff]/.test(query)) return 'zh';
  if (/[\u3040-\u309f\u30a0-\u30ff]/.test(query)) return 'ja';
  if (/[\uac00-\ud7af]/.test(query)) return 'ko';
  if (/[\u0600-\u06ff]/.test(query)) return 'ar';

  return null;
};

/**
 * Make final language decision based on multiple signals
 * @param {Object} signals - Collection of detection signals
 * @param {number} queryLength - Length of the query
 * @returns {string} - Final language decision
 */
const makeLanguageDecision = (signals, queryLength) => {
  // For very short queries (<5 chars), be extra conservative
  if (queryLength < 5) {
    return signals.contextSignal || 'en';
  }

  // For short queries (5-15 chars), require higher confidence
  if (queryLength < 15 && signals.confidence < 0.6) {
    return signals.contextSignal || 'en';
  }

  // Primary decision logic
  const candidates = [
    signals.keywordSignal,
    signals.characterSignal,
    signals.geographicSignal
  ].filter(Boolean);

  // If multiple signals agree, use that
  const consensus = findConsensus(candidates);
  if (consensus && signals.confidence > 0.5) {
    return consensus;
  }

  // Fallback chain
  return signals.keywordSignal ||
         signals.contextSignal ||
         signals.characterSignal ||
         'en';
};

/**
 * Find consensus among candidate languages
 * @param {Array} candidates - Array of candidate languages
 * @returns {string|null} - Consensus language or null
 */
const findConsensus = (candidates) => {
  if (candidates.length === 0) return null;
  if (candidates.length === 1) return candidates[0];

  // Check if any language appears multiple times
  const counts = {};
  candidates.forEach(lang => {
    counts[lang] = (counts[lang] || 0) + 1;
  });

  const maxCount = Math.max(...Object.values(counts));
  if (maxCount > 1) {
    return Object.keys(counts).find(lang => counts[lang] === maxCount);
  }

  return null;
};

/**
 * Detect likely language of search query using multiple signals and improved algorithms
 * @param {string} query - Search query to analyze
 * @param {Object} context - Additional context for detection
 * @returns {string} - Detected language code
 */
export const detectQueryLanguage = (query, context = {}) => {
  if (!query) return 'en';
  if (query.length < 2) return context.userLanguage || context.browserLanguage || 'en';

  const signals = {
    keywordSignal: null,
    characterSignal: null,
    geographicSignal: null,
    contextSignal: context.userLanguage || context.browserLanguage || null,
    confidence: 0
  };

  // Signal 1: Geographic keywords (FIXED with word boundary matching)
  for (const [lang, keywords] of Object.entries(GEOGRAPHIC_KEYWORDS)) {
    if (checkLanguageKeywords(query, keywords)) {
      signals.keywordSignal = lang;
      signals.confidence += 0.4; // High weight for geographic keywords
      break;
    }
  }

  // Signal 2: Character-based detection (improved patterns)
  const characterLang = detectLanguageFromCharacters(query);
  if (characterLang && characterLang !== 'en') {
    signals.characterSignal = characterLang;
    signals.confidence += 0.3;
  }

  // Signal 3: Geographic context (if available)
  if (context.countryCode) {
    const contextLang = getLanguageFromCountry(context.countryCode);
    if (contextLang) {
      signals.geographicSignal = contextLang;
      signals.confidence += 0.2;
    }
  }

  // Signal 4: User context (browser/app language)
  if (signals.contextSignal) {
    signals.confidence += 0.1;
  }

  // Decision logic with confidence thresholds
  return makeLanguageDecision(signals, query.length);
};

/**
 * Circuit breaker for language detection to handle failures gracefully
 */
class LanguageDetectionCircuitBreaker {
  constructor() {
    this.failures = 0;
    this.threshold = 5;
    this.timeout = 30000; // 30 seconds
    this.state = 'closed'; // closed, open, half-open
    this.nextAttempt = 0;
  }

  async detect(query, method, fallback = 'en') {
    if (this.state === 'open') {
      if (Date.now() < this.nextAttempt) {
        console.warn('Language detection circuit breaker is open, using fallback');
        return fallback;
      }
      this.state = 'half-open';
    }

    try {
      const result = await method(query);
      this.onSuccess();
      return result;
    } catch (error) {
      this.onFailure();
      console.warn('Language detection failed:', error);
      return fallback;
    }
  }

  onSuccess() {
    this.failures = 0;
    this.state = 'closed';
  }

  onFailure() {
    this.failures++;
    if (this.failures >= this.threshold) {
      this.state = 'open';
      this.nextAttempt = Date.now() + this.timeout;
      console.warn(`Language detection circuit breaker opened after ${this.failures} failures`);
    }
  }
}

// Global circuit breaker instance
const languageDetectionCircuitBreaker = new LanguageDetectionCircuitBreaker();

/**
 * Enhanced detectQueryLanguage with error handling and fallbacks
 * @param {string} query - Search query to analyze
 * @param {Object} context - Additional context for detection
 * @returns {string} - Detected language code
 */
export const detectQueryLanguageRobust = async (query, context = {}) => {
  if (!query) return 'en';

  try {
    return await languageDetectionCircuitBreaker.detect(
      query,
      (q) => detectQueryLanguage(q, context),
      context.browserLanguage || 'en'
    );
  } catch (error) {
    console.error('Language detection completely failed:', error);
    return context.browserLanguage || 'en';
  }
};

/**
 * Track language detection performance and accuracy metrics
 * @param {string} query - Original query
 * @param {string} detectedLanguage - Detected language
 * @param {Object} performance - Performance metrics
 * @param {boolean} userValidated - Whether user confirmed accuracy
 */
export const trackLanguageDetectionMetrics = (query, detectedLanguage, performance, userValidated = null) => {
  try {
    const metrics = {
      query_length: query.length,
      detected_language: detectedLanguage,
      detection_time_ms: performance.detectionTime,
      confidence_score: performance.confidence,
      detection_method: performance.method,
      fallback_used: performance.fallbackUsed || false,
      user_validated: userValidated,
      browser_language: navigator.language?.split('-')[0],
      timestamp: Date.now(),
      session_id: performance.sessionId || generateSessionId()
    };

    // Store for debugging in development
    if (process.env.NODE_ENV === 'development') {
      const existing = JSON.parse(localStorage.getItem('language_detection_metrics') || '[]');
      existing.push(metrics);

      // Keep only last 100 entries
      if (existing.length > 100) {
        existing.splice(0, existing.length - 100);
      }

      localStorage.setItem('language_detection_metrics', JSON.stringify(existing));
      console.debug('Language detection metrics:', metrics);
    }

    // Send to analytics (in production, this would be your analytics service)
    if (typeof window !== 'undefined' && window.gtag) {
      window.gtag('event', 'language_detection', {
        'custom_parameter_1': detectedLanguage,
        'custom_parameter_2': query.length,
        'custom_parameter_3': performance.detectionTime
      });
    }

  } catch (error) {
    console.warn('Failed to track language detection metrics:', error);
  }
};

/**
 * Generate a simple session ID for tracking
 * @returns {string} - Session ID
 */
const generateSessionId = () => {
  return Date.now().toString(36) + Math.random().toString(36).substr(2);
};

/**
 * Determine when to use global geocoding vs local search
 * @param {string} query - Search query
 * @returns {boolean} - True if global geocoding should be used
 */
export const shouldUseGlobalGeocoding = (query) => {
  if (!query || query.length < 3) return false;
  
  // Always use global for international patterns
  if (isLikelyGlobalLocation(query)) return true;
  
  // Use global for longer queries that might be specific addresses
  if (query.length > 20) return true;
  
  // Use global if query contains non-ASCII characters
  if (hasNonASCIICharacters(query)) return true;
  
  return false;
};

/**
 * Generate cache key for location searches
 * @param {string} query - Search query
 * @param {Object} options - Search options
 * @returns {string} - Cache key
 */
export const getCacheKey = (query, options = {}) => {
  const normalizedQuery = query.toLowerCase().trim();
  const { country_code, language, limit } = options;
  
  const keyParts = [
    'location',
    normalizedQuery,
    country_code || 'global',
    language || 'en',
    limit || 10
  ];
  
  return keyParts.join('_');
};

/**
 * Debounce function specifically for global searches
 * @param {Function} func - Function to debounce
 * @param {number} delay - Delay in milliseconds
 * @returns {Function} - Debounced function
 */
export const debounceGlobalSearch = (func, delay = 500) => {
  let timeoutId;
  return (...args) => {
    clearTimeout(timeoutId);
    timeoutId = setTimeout(() => func.apply(null, args), delay);
  };
};

/**
 * Track search metrics for performance monitoring
 * @param {string} query - Search query
 * @param {Object} results - Search results
 * @param {Object} metadata - Additional metadata
 */
export const trackSearchMetrics = (query, results, metadata = {}) => {
  try {
    // Create context for language detection in metrics
    const context = {
      browserLanguage: typeof navigator !== 'undefined' ? navigator.language?.split('-')[0] : null,
      countryCode: metadata.countryCode,
      userLanguage: metadata.userLanguage
    };

    const metrics = {
      query,
      resultCount: results?.length || 0,
      timestamp: Date.now(),
      isGlobalSearch: shouldUseGlobalGeocoding(query),
      queryLanguage: detectQueryLanguage(query, context),
      hasCoordinates: detectCoordinates(query),
      hasNonASCII: hasNonASCIICharacters(query),
      ...metadata
    };
    
    // Store in local storage for debugging (in development)
    if (process.env.NODE_ENV === 'development') {
      const existingMetrics = JSON.parse(localStorage.getItem('location_search_metrics') || '[]');
      existingMetrics.push(metrics);
      
      // Keep only last 100 entries
      if (existingMetrics.length > 100) {
        existingMetrics.splice(0, existingMetrics.length - 100);
      }
      
      localStorage.setItem('location_search_metrics', JSON.stringify(existingMetrics));
    }
    
    // Could also send to analytics service here
    console.debug('Location search metrics:', metrics);
  } catch (error) {
    console.warn('Failed to track search metrics:', error);
  }
};