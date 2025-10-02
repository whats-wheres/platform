import { 
  detectCountryOrRegion,
  detectCountryFromQuery,
  normalizeCountryCode,
  isLikelyGlobalLocation,
  detectCoordinates,
  detectInternationalAddress,
  hasNonASCIICharacters
} from '../utils/locationUtils';

describe('locationUtils', () => {
  describe('detectCountryOrRegion', () => {
    test('detects country names correctly', () => {
      expect(detectCountryOrRegion('France')).toBe(true);
      expect(detectCountryOrRegion('United Kingdom')).toBe(true);
      expect(detectCountryOrRegion('UK')).toBe(true);
      expect(detectCountryOrRegion('USA')).toBe(true);
      expect(detectCountryOrRegion('japan')).toBe(true);
    });

    test('detects countries in comma-separated queries', () => {
      expect(detectCountryOrRegion('Paris, France')).toBe(true);
      expect(detectCountryOrRegion('London, UK')).toBe(true);
      expect(detectCountryOrRegion('Tokyo, Japan')).toBe(true);
    });

    test('detects countries with "in" pattern', () => {
      expect(detectCountryOrRegion('Cities in France')).toBe(true);
      expect(detectCountryOrRegion('Mountains in Switzerland')).toBe(true);
    });

    test('returns false for non-geographic queries', () => {
      expect(detectCountryOrRegion('satellite data')).toBe(false);
      expect(detectCountryOrRegion('population statistics')).toBe(false);
      expect(detectCountryOrRegion('climate model')).toBe(false);
      expect(detectCountryOrRegion('')).toBe(false);
      expect(detectCountryOrRegion(null)).toBe(false);
    });

    test('handles case insensitive matching', () => {
      expect(detectCountryOrRegion('FRANCE')).toBe(true);
      expect(detectCountryOrRegion('united states')).toBe(true);
      expect(detectCountryOrRegion('New York, USA')).toBe(true);
    });
  });

  describe('detectCountryFromQuery', () => {
    test('extracts country code from comma-separated query', () => {
      expect(detectCountryFromQuery('Paris, France')).toBe('FR');
      expect(detectCountryFromQuery('London, UK')).toBe('GB');
      expect(detectCountryFromQuery('New York, USA')).toBe('US');
    });

    test('extracts country code from space-separated query', () => {
      expect(detectCountryFromQuery('London UK')).toBe('GB');
      expect(detectCountryFromQuery('90210 USA')).toBe('US');
    });

    test('handles multi-part queries', () => {
      expect(detectCountryFromQuery('New York, NY, USA')).toBe('US');
      expect(detectCountryFromQuery('Manchester, England, UK')).toBe('GB');
    });

    test('returns null for queries without country', () => {
      expect(detectCountryFromQuery('London')).toBe(null);
      expect(detectCountryFromQuery('satellite')).toBe(null);
      expect(detectCountryFromQuery('')).toBe(null);
    });
  });

  describe('normalizeCountryCode', () => {
    test('normalizes 3-letter to 2-letter country codes', () => {
      expect(normalizeCountryCode('GBR')).toBe('GB');
      expect(normalizeCountryCode('USA')).toBe('US');
      expect(normalizeCountryCode('FRA')).toBe('FR');
    });

    test('preserves valid 2-letter codes', () => {
      expect(normalizeCountryCode('GB')).toBe('GB');
      expect(normalizeCountryCode('US')).toBe('US');
      expect(normalizeCountryCode('FR')).toBe('FR');
    });

    test('handles case insensitive input', () => {
      expect(normalizeCountryCode('gbr')).toBe('GB');
      expect(normalizeCountryCode('usa')).toBe('US');
    });

    test('returns null for invalid codes', () => {
      expect(normalizeCountryCode('XYZ')).toBe(null);
      expect(normalizeCountryCode('')).toBe(null);
      expect(normalizeCountryCode(null)).toBe(null);
    });
  });

  describe('isLikelyGlobalLocation', () => {
    test('detects coordinate patterns', () => {
      expect(isLikelyGlobalLocation('51.5074, -0.1278')).toBe(true);
      expect(isLikelyGlobalLocation('40.7128 -74.0060')).toBe(true);
    });

    test('detects international addresses', () => {
      expect(isLikelyGlobalLocation('Paris, France')).toBe(true);
      expect(isLikelyGlobalLocation('Tokyo, Japan')).toBe(true);
    });

    test('detects non-ASCII characters', () => {
      expect(isLikelyGlobalLocation('München')).toBe(true);
      expect(isLikelyGlobalLocation('北京')).toBe(true);
    });

    test('returns false for non-location queries', () => {
      expect(isLikelyGlobalLocation('satellite')).toBe(false);
      expect(isLikelyGlobalLocation('climate data')).toBe(false);
    });
  });
});