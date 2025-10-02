import { performance } from 'perf_hooks';
import { 
  isLikelyGlobalLocation,
  detectCoordinates,
  detectInternationalAddress,
  hasNonASCIICharacters,
  detectLocationKeywords,
  detectInternationalPostalCodes,
  detectCountryOrRegion,
  formatLocationSuggestion,
  getGeocodingErrorMessage,
  shouldRetryGeocoding,
  getFallbackSuggestions,
  formatCoordinates,
  getCountryFlag,
  normalizeCountryCode
} from '../utils/locationUtils';

describe('Global Location Detection', () => {
  describe('isLikelyGlobalLocation', () => {
    test('detects coordinate patterns', () => {
      expect(isLikelyGlobalLocation('51.5074, -0.1278')).toBe(true);
      expect(isLikelyGlobalLocation('35.6762 139.6503')).toBe(true);
      expect(isLikelyGlobalLocation('40.7128°N 74.0060°W')).toBe(true);
      expect(isLikelyGlobalLocation('(48.8566, 2.3522)')).toBe(true);
    });

    test('detects international address patterns', () => {
      expect(isLikelyGlobalLocation('Tokyo, Japan')).toBe(true);
      expect(isLikelyGlobalLocation('Paris, France')).toBe(true);
      expect(isLikelyGlobalLocation('New York, NY, USA')).toBe(true);
      expect(isLikelyGlobalLocation('Sydney in Australia')).toBe(true);
    });

    test('detects non-ASCII characters', () => {
      expect(isLikelyGlobalLocation('München')).toBe(true);
      expect(isLikelyGlobalLocation('東京')).toBe(true);
      expect(isLikelyGlobalLocation('Москва')).toBe(true);
      expect(isLikelyGlobalLocation('São Paulo')).toBe(true);
      expect(isLikelyGlobalLocation('Zürich')).toBe(true);
    });

    test('detects geographic keywords', () => {
      expect(isLikelyGlobalLocation('Mount Fuji')).toBe(true);
      expect(isLikelyGlobalLocation('Lake Geneva')).toBe(true);
      expect(isLikelyGlobalLocation('River Thames')).toBe(true);
      expect(isLikelyGlobalLocation('Tokyo Airport')).toBe(true);
      expect(isLikelyGlobalLocation('Central Park')).toBe(true);
    });

    test('detects definitive international postal codes', () => {
      // Definitive formats that don't need country context
      expect(isLikelyGlobalLocation('K1A 0A6')).toBe(true); // Canadian
      expect(isLikelyGlobalLocation('1234 AB')).toBe(true); // Netherlands
      expect(isLikelyGlobalLocation('SW1A 1AA')).toBe(true); // UK
      expect(isLikelyGlobalLocation('12345-6789')).toBe(true); // US ZIP+4
    });

    test('detects postal codes with country context', () => {
      // These should still work because isLikelyGlobalLocation derives country hints
      expect(isLikelyGlobalLocation('90210 USA')).toBe(true); // US ZIP with country
      expect(isLikelyGlobalLocation('75001 France')).toBe(true); // French postal with country
    });

    test('detects country names', () => {
      expect(isLikelyGlobalLocation('France')).toBe(true);
      expect(isLikelyGlobalLocation('Japan')).toBe(true);
      expect(isLikelyGlobalLocation('United States')).toBe(true);
      expect(isLikelyGlobalLocation('Australia')).toBe(true);
    });

    test('rejects non-location queries', () => {
      expect(isLikelyGlobalLocation('satellite data')).toBe(false);
      expect(isLikelyGlobalLocation('population statistics')).toBe(false);
      expect(isLikelyGlobalLocation('climate change')).toBe(false);
      expect(isLikelyGlobalLocation('a')).toBe(false);
      expect(isLikelyGlobalLocation('')).toBe(false);
    });
  });

  describe('detectCoordinates', () => {
    test('detects decimal degree coordinates', () => {
      expect(detectCoordinates('51.5074, -0.1278')).toBe(true);
      expect(detectCoordinates('51.5074,-0.1278')).toBe(true);
      expect(detectCoordinates('51.5074 -0.1278')).toBe(true);
      expect(detectCoordinates('-33.8688 151.2093')).toBe(true);
    });

    test('detects coordinates with cardinal directions', () => {
      expect(detectCoordinates('51.5074N, 0.1278W')).toBe(true);
      expect(detectCoordinates('35.6762S 139.6503E')).toBe(true);
    });

    test('detects DMS format coordinates', () => {
      expect(detectCoordinates('51°30\'26.64"N 0°7\'39.12"W')).toBe(true);
      expect(detectCoordinates('40°42\'46"N 74°0\'21"W')).toBe(true);
    });

    test('detects parentheses format', () => {
      expect(detectCoordinates('(51.5074, -0.1278)')).toBe(true);
      expect(detectCoordinates('(-33.8688, 151.2093)')).toBe(true);
    });

    test('rejects non-coordinate strings', () => {
      expect(detectCoordinates('London, UK')).toBe(false);
      expect(detectCoordinates('climate data')).toBe(false);
      expect(detectCoordinates('123')).toBe(false);
    });
  });

  describe('detectInternationalAddress', () => {
    test('detects City, Country format', () => {
      expect(detectInternationalAddress('Tokyo, Japan')).toBe(true);
      expect(detectInternationalAddress('Paris, France')).toBe(true);
      expect(detectInternationalAddress('Sydney, Australia')).toBe(true);
    });

    test('detects City, State, Country format', () => {
      expect(detectInternationalAddress('New York, NY, USA')).toBe(true);
      expect(detectInternationalAddress('Los Angeles, CA, United States')).toBe(true);
    });

    test('detects "in" pattern', () => {
      expect(detectInternationalAddress('Paris in France')).toBe(true);
      expect(detectInternationalAddress('Tokyo in Japan')).toBe(true);
    });

    test('rejects single words', () => {
      expect(detectInternationalAddress('London')).toBe(false);
      expect(detectInternationalAddress('population')).toBe(false);
    });
  });

  describe('hasNonASCIICharacters', () => {
    test('detects accented characters', () => {
      expect(hasNonASCIICharacters('Zürich')).toBe(true);
      expect(hasNonASCIICharacters('München')).toBe(true);
      expect(hasNonASCIICharacters('São Paulo')).toBe(true);
      expect(hasNonASCIICharacters('Montréal')).toBe(true);
    });

    test('detects Cyrillic characters', () => {
      expect(hasNonASCIICharacters('Москва')).toBe(true);
      expect(hasNonASCIICharacters('Санкт-Петербург')).toBe(true);
    });

    test('detects Chinese characters', () => {
      expect(hasNonASCIICharacters('東京')).toBe(true);
      expect(hasNonASCIICharacters('北京')).toBe(true);
      expect(hasNonASCIICharacters('上海')).toBe(true);
    });

    test('detects Arabic characters', () => {
      expect(hasNonASCIICharacters('الرياض')).toBe(true);
      expect(hasNonASCIICharacters('دبي')).toBe(true);
    });

    test('accepts ASCII-only strings', () => {
      expect(hasNonASCIICharacters('London')).toBe(false);
      expect(hasNonASCIICharacters('New York')).toBe(false);
      expect(hasNonASCIICharacters('123 Main St')).toBe(false);
    });
  });

  describe('detectLocationKeywords', () => {
    test('detects English geographic keywords', () => {
      expect(detectLocationKeywords('Mount Everest')).toBe(true);
      expect(detectLocationKeywords('Lake Superior')).toBe(true);
      expect(detectLocationKeywords('River Thames')).toBe(true);
      expect(detectLocationKeywords('Central Park')).toBe(true);
      expect(detectLocationKeywords('JFK Airport')).toBe(true);
    });

    test('detects directional keywords', () => {
      expect(detectLocationKeywords('North Dakota')).toBe(true);
      expect(detectLocationKeywords('South London')).toBe(true);
      expect(detectLocationKeywords('East Village')).toBe(true);
      expect(detectLocationKeywords('West End')).toBe(true);
    });

    test('detects foreign language keywords', () => {
      expect(detectLocationKeywords('Mont Blanc')).toBe(true);
      expect(detectLocationKeywords('Lac Léman')).toBe(true);
    });

    test('rejects non-geographic terms', () => {
      expect(detectLocationKeywords('climate data')).toBe(false);
      expect(detectLocationKeywords('population growth')).toBe(false);
    });
  });

  describe('detectInternationalPostalCodes', () => {
    test('detects definitive postal code formats', () => {
      // US ZIP codes with dash
      expect(detectInternationalPostalCodes('12345-6789')).toBe(true);
      
      // UK postal codes
      expect(detectInternationalPostalCodes('SW1A 1AA')).toBe(true);
      expect(detectInternationalPostalCodes('M1 1AA')).toBe(true);
      
      // Canadian postal codes
      expect(detectInternationalPostalCodes('K1A 0A6')).toBe(true);
      expect(detectInternationalPostalCodes('M5V3L9')).toBe(true);
      
      // Netherlands postal codes
      expect(detectInternationalPostalCodes('1234 AB')).toBe(true);
      expect(detectInternationalPostalCodes('1234AB')).toBe(true);
      
      // Japanese postal codes
      expect(detectInternationalPostalCodes('123-4567')).toBe(true);
    });

    test('detects ambiguous postal codes with country context', () => {
      // US ZIP codes
      expect(detectInternationalPostalCodes('90210', 'US')).toBe(true);
      expect(detectInternationalPostalCodes('12345', 'US')).toBe(true);
      
      // German/French postal codes
      expect(detectInternationalPostalCodes('12345', 'DE')).toBe(true);
      expect(detectInternationalPostalCodes('75001', 'FR')).toBe(true);
      
      // Australian postal codes
      expect(detectInternationalPostalCodes('2000', 'AU')).toBe(true);
      expect(detectInternationalPostalCodes('3000', 'AU')).toBe(true);
    });

    test('rejects ambiguous patterns without country context', () => {
      // These should fail without country context as they could be anything
      expect(detectInternationalPostalCodes('90210')).toBe(false);
      expect(detectInternationalPostalCodes('12345')).toBe(false);
      expect(detectInternationalPostalCodes('75001')).toBe(false);
      expect(detectInternationalPostalCodes('2000')).toBe(false);
    });

    test('rejects invalid postal codes', () => {
      expect(detectInternationalPostalCodes('ABCDEF')).toBe(false);
      expect(detectInternationalPostalCodes('123')).toBe(false);  // Too short
      expect(detectInternationalPostalCodes('12345678')).toBe(false);  // Too long
      expect(detectInternationalPostalCodes('London Bridge')).toBe(false);  // Contains spaces but not valid postal
      expect(detectInternationalPostalCodes('')).toBe(false);
      expect(detectInternationalPostalCodes(null)).toBe(false);
    });
  });
});

describe('Location Formatting', () => {
  describe('formatLocationSuggestion', () => {
    test('formats basic location suggestion', () => {
      const location = {
        display_name: 'London, England, United Kingdom',
        lat: 51.5074,
        lon: -0.1278,
        country_code: 'GB',
        country_name: 'United Kingdom',
        place_type: 'city'
      };

      const result = formatLocationSuggestion(location);
      
      expect(result).toMatchObject({
        primaryName: 'London',
        countryCode: 'GB',
        countryName: 'United Kingdom',
        countryFlag: '🇬🇧',
        locationType: 'city'
      });
      expect(result.coordinates).toContain('51.5074');
      expect(result.formattedName).toContain('London');
    });

    test('handles duplicate admin hierarchy components correctly', () => {
      const location = {
        display_name: 'Quebec City, Quebec, Canada',
        lat: 46.8139,
        lon: -71.2080,
        country_code: 'CA',
        country_name: 'Canada',
        place_type: 'city',
        admin_hierarchy: {
          level_1: 'Quebec',
          level_2: 'Capitale-Nationale',
          level_3: 'Quebec Urban Community'
        }
      };

      const result = formatLocationSuggestion(location);
      
      expect(result.primaryName).toBe('Quebec City');
      expect(result.formattedName).toBe('Quebec City, Quebec, Capitale-Nationale, Quebec Urban Community, Canada');
      
      // Verify no duplicates between primary name and hierarchy
      const components = result.formattedName.split(', ');
      const uniqueComponents = [...new Set(components.map(c => c.toLowerCase()))];
      expect(components.length).toBe(uniqueComponents.length + 1); // +1 because Quebec appears as both city and province
    });

    test('avoids duplicating primary name in hierarchy', () => {
      const location = {
        display_name: 'Paris',
        lat: 48.8566,
        lon: 2.3522,
        country_code: 'FR',
        country_name: 'France',
        place_type: 'city',
        admin_hierarchy: {
          level_1: 'Île-de-France',
          level_2: 'Paris', // Same as primary name
          level_3: 'Paris'  // Same as primary name
        }
      };

      const result = formatLocationSuggestion(location);
      
      expect(result.primaryName).toBe('Paris');
      expect(result.formattedName).toBe('Paris, Île-de-France, France');
      
      // Should not include duplicate "Paris" from admin hierarchy
      expect(result.formattedName.split(', ').filter(c => c.toLowerCase() === 'paris')).toHaveLength(1);
    });

    test('includes up to level_3 admin hierarchy when distinct', () => {
      const location = {
        display_name: 'Brooklyn',
        lat: 40.6782,
        lon: -73.9442,
        country_code: 'US',
        country_name: 'United States',
        place_type: 'borough',
        admin_hierarchy: {
          level_1: 'New York',
          level_2: 'Kings County',
          level_3: 'Brooklyn Borough'
        }
      };

      const result = formatLocationSuggestion(location);
      
      expect(result.primaryName).toBe('Brooklyn');
      expect(result.formattedName).toBe('Brooklyn, New York, Kings County, Brooklyn Borough, United States');
      expect(result.adminHierarchy).toEqual(location.admin_hierarchy);
    });

    test('handles multi-admin regions with complex hierarchy', () => {
      const location = {
        display_name: 'Manhattan, New York, NY, USA',
        lat: 40.7831,
        lon: -73.9712,
        country_code: 'US',
        country_name: 'United States',
        place_type: 'borough',
        admin_hierarchy: {
          level_1: 'New York',
          level_2: 'New York County',
          level_3: 'Manhattan Borough'
        }
      };

      const result = formatLocationSuggestion(location);
      
      expect(result.primaryName).toBe('Manhattan');
      expect(result.formattedName).toContain('Manhattan');
      expect(result.formattedName).toContain('New York');
      expect(result.formattedName).toContain('New York County');
      expect(result.formattedName).toContain('Manhattan Borough');
      expect(result.formattedName).toContain('United States');
      
      // Should not have duplicate "Manhattan" or "New York"
      const components = result.formattedName.split(', ');
      const manhattanCount = components.filter(c => c.toLowerCase().includes('manhattan')).length;
      expect(manhattanCount).toBeLessThanOrEqual(2); // Primary + Borough are acceptable
    });

    test('falls back to text/name without over-splitting', () => {
      const location = {
        text: 'São Paulo Metropolitan Area',
        lat: -23.5505,
        lon: -46.6333,
        country_code: 'BR',
        country_name: 'Brazil',
        place_type: 'metropolitan_area'
      };

      const result = formatLocationSuggestion(location);
      
      expect(result.primaryName).toBe('São Paulo Metropolitan Area');
      expect(result.formattedName).toBe('São Paulo Metropolitan Area, Brazil');
      
      // Should not split on internal commas when display_name is not present
      expect(result.primaryName).not.toContain(',');
    });

    test('formats location with administrative hierarchy', () => {
      const location = {
        display_name: 'Tokyo, Tokyo Prefecture, Japan',
        lat: 35.6762,
        lon: 139.6503,
        country_code: 'JP',
        country_name: 'Japan',
        admin_hierarchy: {
          level_1: 'Tokyo Prefecture',
          level_2: 'Tokyo Metropolis'
        },
        place_type: 'city'
      };

      const result = formatLocationSuggestion(location);
      
      expect(result.formattedName).toBe('Tokyo, Tokyo Prefecture, Tokyo Metropolis, Japan');
      expect(result.countryFlag).toBe('🇯🇵');
      expect(result.adminHierarchy).toEqual(location.admin_hierarchy);
    });

    test('handles missing data gracefully', () => {
      const location = {
        display_name: 'Unknown Place',
        lat: 0,
        lon: 0
      };

      const result = formatLocationSuggestion(location);
      
      expect(result).not.toBeNull();
      expect(result.primaryName).toBe('Unknown Place');
      expect(result.countryFlag).toBe('🌍'); // default flag
    });
  });

  describe('getCountryFlag', () => {
    test('returns correct flags for country codes', () => {
      expect(getCountryFlag('GB')).toBe('🇬🇧');
      expect(getCountryFlag('US')).toBe('🇺🇸');
      expect(getCountryFlag('JP')).toBe('🇯🇵');
      expect(getCountryFlag('FR')).toBe('🇫🇷');
      expect(getCountryFlag('DE')).toBe('🇩🇪');
    });

    test('handles lowercase country codes', () => {
      expect(getCountryFlag('gb')).toBe('🇬🇧');
      expect(getCountryFlag('us')).toBe('🇺🇸');
    });

    test('returns default flag for unknown codes', () => {
      expect(getCountryFlag('XX')).toBe('🌍');
      expect(getCountryFlag('')).toBe('🌍');
      expect(getCountryFlag(null)).toBe('🌍');
    });
  });

  describe('formatCoordinates', () => {
    test('formats coordinates with appropriate precision', () => {
      expect(formatCoordinates(51.5074, -0.1278)).toBe('51.5074°, -0.1278°');
      expect(formatCoordinates(35.6762, 139.6503)).toBe('35.6762°, 139.6503°');
    });

    test('handles edge cases', () => {
      expect(formatCoordinates(0, 0)).toBe('0.0000°, 0.0000°');
      expect(formatCoordinates(90, 180)).toBe('90.0000°, 180.0000°');
      expect(formatCoordinates(-90, -180)).toBe('-90.0000°, -180.0000°');
    });

    test('handles invalid inputs', () => {
      expect(formatCoordinates('invalid', 0)).toBe('');
      expect(formatCoordinates(0, 'invalid')).toBe('');
      expect(formatCoordinates(null, null)).toBe('');
    });
  });

  describe('normalizeCountryCode', () => {
    test('converts 3-letter to 2-letter codes', () => {
      expect(normalizeCountryCode('GBR')).toBe('GB');
      expect(normalizeCountryCode('USA')).toBe('US');
      expect(normalizeCountryCode('JPN')).toBe('JP');
      expect(normalizeCountryCode('FRA')).toBe('FR');
    });

    test('passes through valid 2-letter codes', () => {
      expect(normalizeCountryCode('GB')).toBe('GB');
      expect(normalizeCountryCode('US')).toBe('US');
      expect(normalizeCountryCode('JP')).toBe('JP');
    });

    test('handles case insensitivity', () => {
      expect(normalizeCountryCode('gbr')).toBe('GB');
      expect(normalizeCountryCode('usa')).toBe('US');
      expect(normalizeCountryCode('gb')).toBe('GB');
    });

    test('returns null for invalid codes', () => {
      expect(normalizeCountryCode('INVALID')).toBeNull();
      expect(normalizeCountryCode('XX')).toBeNull();
      expect(normalizeCountryCode('')).toBeNull();
      expect(normalizeCountryCode(null)).toBeNull();
    });
  });
});

describe('Error Handling', () => {
  describe('getGeocodingErrorMessage', () => {
    test('handles network errors', () => {
      const error = { code: 'NETWORK_ERROR', message: 'Network failed' };
      const message = getGeocodingErrorMessage(error);
      
      expect(message).toContain('connect to location services');
      expect(message).toContain('internet connection');
    });

    test('handles rate limiting errors', () => {
      const error = { status: 429, message: 'Too many requests' };
      const message = getGeocodingErrorMessage(error);
      
      expect(message).toContain('temporarily unavailable');
      expect(message).toContain('high demand');
    });

    test('handles service unavailable errors', () => {
      const error = { status: 503, code: 'SERVICE_UNAVAILABLE' };
      const message = getGeocodingErrorMessage(error);
      
      expect(message).toContain('temporarily unavailable');
    });

    test('handles no results errors', () => {
      const error = { code: 'NO_RESULTS', message: 'Location not found' };
      const message = getGeocodingErrorMessage(error);
      
      expect(message).toContain('Location not found');
      expect(message).toContain('nearby city');
    });

    test('handles timeout errors', () => {
      const error = { code: 'TIMEOUT', message: 'Request timed out' };
      const message = getGeocodingErrorMessage(error);
      
      expect(message).toContain('timed out');
      expect(message).toContain('simpler search term');
    });

    test('provides generic fallback message', () => {
      const error = { message: 'Unknown error' };
      const message = getGeocodingErrorMessage(error);
      
      expect(message).toContain('Unable to find that location');
    });
  });

  describe('shouldRetryGeocoding', () => {
    test('recommends retry for network errors', () => {
      expect(shouldRetryGeocoding({ code: 'NETWORK_ERROR' })).toBe(true);
      expect(shouldRetryGeocoding({ code: 'TIMEOUT' })).toBe(true);
      expect(shouldRetryGeocoding({ code: 'SERVICE_UNAVAILABLE' })).toBe(true);
    });

    test('recommends retry for server errors', () => {
      expect(shouldRetryGeocoding({ status: 500 })).toBe(true);
      expect(shouldRetryGeocoding({ status: 502 })).toBe(true);
      expect(shouldRetryGeocoding({ status: 503 })).toBe(true);
      expect(shouldRetryGeocoding({ status: 504 })).toBe(true);
    });

    test('does not recommend retry for client errors', () => {
      expect(shouldRetryGeocoding({ code: 'NO_RESULTS' })).toBe(false);
      expect(shouldRetryGeocoding({ code: 'INVALID_QUERY' })).toBe(false);
      expect(shouldRetryGeocoding({ status: 400 })).toBe(false);
      expect(shouldRetryGeocoding({ status: 404 })).toBe(false);
    });
  });

  describe('getFallbackSuggestions', () => {
    test('provides coordinate format suggestions for numeric queries', () => {
      const suggestions = getFallbackSuggestions('51.5 -0.1');
      
      expect(suggestions).toContainEqual(
        expect.objectContaining({
          text: expect.stringContaining('coordinates'),
          icon: '📍'
        })
      );
    });

    test('provides city/country format suggestions for comma-separated queries', () => {
      const suggestions = getFallbackSuggestions('Tokyo, something');
      
      expect(suggestions).toContainEqual(
        expect.objectContaining({
          text: expect.stringContaining('City, Country'),
          icon: '🌍'
        })
      );
    });

    test('provides general suggestions', () => {
      const suggestions = getFallbackSuggestions('unknown place');
      
      expect(suggestions).toContainEqual(
        expect.objectContaining({
          text: expect.stringContaining('nearby major city'),
          icon: '🏙️'
        })
      );
      
      expect(suggestions).toContainEqual(
        expect.objectContaining({
          text: expect.stringContaining('spelling'),
          icon: '📝'
        })
      );
    });
  });
});

describe('Edge Cases and Performance', () => {
  test('handles empty or null inputs gracefully', () => {
    expect(isLikelyGlobalLocation('')).toBe(false);
    expect(isLikelyGlobalLocation(null)).toBe(false);
    expect(isLikelyGlobalLocation(undefined)).toBe(false);
    
    expect(detectCoordinates('')).toBe(false);
    expect(hasNonASCIICharacters('')).toBe(false);
    expect(formatLocationSuggestion(null)).toBeNull();
  });

  test('handles very long location names', () => {
    const longName = 'Very Long Location Name '.repeat(20);
    expect(isLikelyGlobalLocation(longName)).toBe(false);
    expect(detectLocationKeywords(longName)).toBe(false);
  });

  test('handles special characters and emoji', () => {
    expect(isLikelyGlobalLocation('Tokyo 🗾')).toBe(true);
    expect(isLikelyGlobalLocation('Paris 🇫🇷')).toBe(true);
    expect(hasNonASCIICharacters('🗾')).toBe(true);
  });

  test('handles mixed scripts', () => {
    expect(isLikelyGlobalLocation('Tokyo 東京')).toBe(true);
    expect(isLikelyGlobalLocation('Moscow Москва')).toBe(true);
    expect(hasNonASCIICharacters('Tokyo 東京')).toBe(true);
  });

  test('performance with rapid successive calls', () => {
    // Skip in CI environments due to timing variability
    if (process.env.CI) {
      return;
    }
    
    const start = performance.now();
    
    for (let i = 0; i < 1000; i++) {
      isLikelyGlobalLocation(`Test Location ${i}`);
    }
    
    const end = performance.now();
    const duration = end - start;
    
    // Increased threshold for more stable tests - should complete 1000 calls in under 500ms
    expect(duration).toBeLessThan(500);
  });

  test('handles concurrent processing', async () => {
    const promises = Array.from({ length: 100 }, (_, i) => 
      Promise.resolve(isLikelyGlobalLocation(`Location ${i}, Country ${i % 10}`))
    );
    
    const results = await Promise.all(promises);
    expect(results).toHaveLength(100);
    expect(results.every(result => typeof result === 'boolean')).toBe(true);
  });
});