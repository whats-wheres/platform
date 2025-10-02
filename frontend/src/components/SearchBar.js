import React, { useState, useEffect, useRef, useCallback } from 'react';
import { MagnifyingGlassIcon, ArrowRightIcon } from '@heroicons/react/24/outline';
import apiClient from '../utils/api';
import LocationSuggestion, { LocationSuggestionHeader } from './LocationSuggestion';
import {
  isLikelyGlobalLocation,
  formatLocationSuggestion,
  getGeocodingErrorMessage,
  shouldRetryGeocoding,
  getFallbackSuggestions,
  trackSearchMetrics,
  debounceGlobalSearch,
  detectCountryOrRegion,
  normalizeCountryCode,
  detectQueryLanguage,
  getLanguageFromCountry
} from '../utils/locationUtils';

// API endpoint constants
const DATASET_SEARCH_URL = '/datasets/search/';
const LOCATION_AUTOCOMPLETE_URL = '/search/locations/autocomplete/';

// Module-scope constants to prevent recreation on every render
const MIN_QUERY_LENGTH = 2;
const DEBOUNCE_DELAY = 300;
const MAX_SUGGESTIONS = 8;
const MAX_RECENT_SEARCHES = 5;
const SUGGESTION_LIMIT = 5;

// Country name to ISO code mapping for better detection
const COUNTRY_MAPPINGS = {
  'united kingdom': 'GB',
  'uk': 'GB',
  'great britain': 'GB',
  'britain': 'GB',
  'england': 'GB',
  'scotland': 'GB',
  'wales': 'GB',
  'northern ireland': 'GB',
  'united states': 'US',
  'usa': 'US',
  'america': 'US',
  'us': 'US',
  'canada': 'CA',
  'australia': 'AU',
  'france': 'FR',
  'germany': 'DE',
  'spain': 'ES',
  'italy': 'IT',
  'netherlands': 'NL',
  'belgium': 'BE',
  'switzerland': 'CH',
  'austria': 'AT',
  'norway': 'NO',
  'sweden': 'SE',
  'denmark': 'DK',
  'finland': 'FI',
  'ireland': 'IE',
  'portugal': 'PT',
  'poland': 'PL',
  'czech republic': 'CZ',
  'hungary': 'HU',
  'romania': 'RO',
  'bulgaria': 'BG',
  'greece': 'GR',
  'turkey': 'TR',
  'japan': 'JP',
  'south korea': 'KR',
  'china': 'CN',
  'india': 'IN',
  'brazil': 'BR',
  'mexico': 'MX',
  'argentina': 'AR',
  'chile': 'CL',
  'south africa': 'ZA',
  'new zealand': 'NZ'
};

// Enhanced country detection function
const detectCountryFromQuery = (query) => {
  if (!query || typeof query !== 'string') return null;
  
  const normalizedQuery = query.trim().toLowerCase();
  
  // Direct mapping lookup
  if (COUNTRY_MAPPINGS[normalizedQuery]) {
    return COUNTRY_MAPPINGS[normalizedQuery];
  }
  
  // Check if query contains any country names
  for (const [countryName, code] of Object.entries(COUNTRY_MAPPINGS)) {
    if (normalizedQuery.includes(countryName)) {
      return code;
    }
  }
  
  return null;
};

// Normalize suggestion objects to consistent structure
const normalizeSuggestion = (suggestion) => {
  const baseStructure = {
    id: suggestion.id || `suggestion_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
    type: suggestion.type || 'unknown',
    title: suggestion.title || suggestion.name || suggestion.text || 'Untitled',
    subtitle: suggestion.subtitle || suggestion.description || '',
    icon: suggestion.icon || '📍',
    data: suggestion.data || {}
  };
  
  // Add query field if available
  if (suggestion.data?.query) {
    baseStructure.data.query = suggestion.data.query;
  }
  
  return baseStructure;
};

const SearchBar = ({ 
  onSearch, 
  onLocationSelect, 
  className = '',
  placeholder = "Search datasets, locations, or data types...",
  showFilters = false,
  bbox = null // Optional bbox for location search
}) => {
  const [query, setQuery] = useState('');
  const [suggestions, setSuggestions] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [selectedIndex, setSelectedIndex] = useState(-1);
  const [recentSearches, setRecentSearches] = useState([]);
  
  const searchRef = useRef(null);
  const suggestionsRef = useRef(null);
  
  // AbortController for request cancellation to prevent race conditions
  const abortControllerRef = useRef(null);
  const currentRequestIdRef = useRef(0);

  // State for handling geocoding errors
  const [geocodingError, setGeocodingError] = useState(null);
  const [retryCount, setRetryCount] = useState(0);
  const [isRetrying, setIsRetrying] = useState(false);
  
  // Helper function to detect location queries using global detection
  const isLikelyLocation = (query) => {
    return isLikelyGlobalLocation(query);
  };
  
  // Helper function for country detection - now uses enhanced utility from locationUtils
  // Returns null by default to defer to backend normalization
  
  // Helper function to generate a simple hash from a string
  const generateSimpleHash = (str) => {
    let hash = 0;
    if (!str || str.length === 0) return hash;
    for (let i = 0; i < str.length; i++) {
      const char = str.charCodeAt(i);
      hash = ((hash << 5) - hash) + char;
      hash = hash & hash; // Convert to 32-bit integer
    }
    return Math.abs(hash).toString(36); // Convert to base36 for shorter hash
  };
  
  // Enhanced retry function with exponential backoff and retryAfter handling
  const retryWithBackoff = useCallback(async () => {
    if (isRetrying) return;
    
    setIsRetrying(true);
    
    try {
      // Calculate backoff delay
      const backoffDelay = Math.min(1000 * Math.pow(2, retryCount), 10000); // Max 10 seconds
      const retryAfterDelay = geocodingError?.retryAfter ? geocodingError.retryAfter * 1000 : 0;
      const delay = Math.max(backoffDelay, retryAfterDelay);
      
      // Wait for the calculated delay
      await new Promise(resolve => setTimeout(resolve, delay));
      
      // Clear error state and retry
      setGeocodingError(null);
      setRetryCount(prev => prev + 1);
      
      if (query.trim()) {
        performSearchSuggestions(query.trim(), { bbox });
      }
    } catch (error) {
      console.error('Retry failed:', error);
    } finally {
      setIsRetrying(false);
    }
  }, [geocodingError, retryCount, query, bbox, isRetrying]);

  // Helper function to generate stable location suggestion ID for consistent deduping
  const generateLocationId = (location, index) => {
    // Prefer external_id if available
    if (location.external_id) {
      return `location_ext_${location.external_id}`;
    }
    
    // Create stable signature using multiple fields
    const displayName = location.display_name || location.text || location.name || '';
    const provider = location.provider || '';
    const lat = location.lat || '';
    const lon = location.lon || '';
    const countryCode = location.country_code || '';
    const placeType = location.place_type || location.type || '';
    
    // Create stable signature for deduping
    const signature = `${displayName}|${provider}|${countryCode}|${placeType}|${lat}|${lon}`;
    const hash = generateSimpleHash(signature);
    
    return `location_${hash}`;
  };

  // Load recent searches from localStorage
  useEffect(() => {
    const saved = localStorage.getItem('gis_recent_searches');
    if (saved) {
      try {
        setRecentSearches(JSON.parse(saved));
      } catch (e) {
        console.error('Error loading recent searches:', e);
      }
    }
  }, []);

  // Extract the search logic into a separate function that receives bbox at call time
  const performSearchSuggestions = async (searchQuery, options = {}) => {
    if (!searchQuery.trim() || searchQuery.length < 2) {
      setSuggestions([]);
      setIsLoading(false);
      return;
    }

    // Cancel previous request if it exists
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    
    // Create new AbortController for this request with ID tracking
    const abortController = new AbortController();
    const requestId = ++currentRequestIdRef.current;
    abortControllerRef.current = abortController;

    try {
      setIsLoading(true);
      
      // Clear any previous geocoding errors and reset retry count
      setGeocodingError(null);
      setRetryCount(0);
      
      // Determine if this is likely a location query
      const isLocationQuery = isLikelyLocation(searchQuery);
      
      // Get search suggestions from multiple sources
      let hadGeocodingError = false;
      const [datasetResults, locationResults] = await Promise.all([
        // Dataset search (always try text search for completeness)
        apiClient.get(DATASET_SEARCH_URL, {
          params: { 
            q: searchQuery, 
            page_size: 5 
          },
          signal: abortController.signal
        }).catch((error) => {
          if (apiClient.isCancel && apiClient.isCancel(error) || error.code === 'ERR_CANCELED') {
            throw error; // Re-throw cancellation errors to be handled by outer catch
          }
          console.error('Dataset search error:', error);
          return { data: { results: [] } };
        }),
        
        // Location geocoding (enhanced with global support and error handling)
        // API CONTRACT: /api/search/locations/autocomplete/ returns {location_suggestions: [...]}
        // whereas /api/search/autocomplete/ returns {suggestions: [...]} for mixed results
        (searchQuery.length > 2) ? 
          apiClient.get(LOCATION_AUTOCOMPLETE_URL, {
            params: (() => {
              // Create context for improved language detection
              const cc = normalizeCountryCode(detectCountryOrRegion(searchQuery));
              const context = {
                browserLanguage: navigator.language?.split('-')[0],
                countryCode: cc,
                userLanguage: null // Could be set from user preferences
              };

              const params = {
                q: searchQuery,
                limit: 5,
                language: detectQueryLanguage(searchQuery, context)
              };

              // Only set country_code if we can resolve it to a valid code
              if (cc) {
                params.country_code = cc;
              }
              
              // Only set bbox if provided
              if (options.bbox) {
                params.bbox = options.bbox.join(',');
              }
              
              return params;
            })(),
            headers: { 'X-Requested-With': 'autocomplete' },
            signal: abortController.signal
          }).catch((error) => {
            if (apiClient.isCancel && apiClient.isCancel(error) || error.code === 'ERR_CANCELED') {
              throw error; // Re-throw cancellation errors to be handled by outer catch
            }
            console.error('Global location search error:', error);
            const errorInfo = {
              code: error.code || 'NETWORK_ERROR',
              message: error.message,
              status: error.response?.status
            };
            hadGeocodingError = true;
            setGeocodingError(errorInfo);
            return { data: { location_suggestions: [] }, status: error.response?.status };
          }) :
          Promise.resolve({ data: { location_suggestions: [] } })
      ]);

      // Build suggestion groups separately to ensure correct order
      const locationSuggestions = [];
      const datasetSuggestions = [];
      const quickSuggestions = !abortController.signal.aborted ? getQuickSuggestions(searchQuery) : [];
      const fallbackSuggestions = [];
      
      // Add dataset suggestions - API returns standard JSON array structure
      const resultsData = datasetResults.data.results || [];
      if (resultsData && Array.isArray(resultsData)) {
        resultsData.forEach(item => {
          // Direct dataset structure (not GeoJSON)
          const dataset = item;
          datasetSuggestions.push({
            type: 'dataset',
            id: dataset.id,
            title: dataset.title,
            subtitle: `${dataset.data_type ? dataset.data_type.charAt(0).toUpperCase() + dataset.data_type.slice(1) : 'Unknown'} • ${dataset.data_source?.name || dataset.source}`,
            icon: '📊',
            data: dataset
          });
        });
      }

      // Add global location suggestions if found - defensive key access
      const locationData = locationResults.data.location_suggestions || 
                           locationResults.data.suggestions || 
                           locationResults.data.results || 
                           [];
      
      // Check for structured API errors
      const apiError = locationResults?.data?.error;
      if (apiError) {
        hadGeocodingError = true;
        setGeocodingError({
          code: apiError.type,
          message: apiError.message,
          retryAfter: apiError.retry_after,
          status: locationResults?.status
        });
      }
      
      if (locationData && Array.isArray(locationData)) {
        locationData.forEach((location, index) => {
          const formatted = formatLocationSuggestion(location);
          if (formatted) {
            // Create stable signature for deduping
            const displayName = location.display_name || location.text || location.name || '';
            const provider = location.provider || '';
            const countryCode = location.country_code || '';
            const placeType = location.place_type || location.type || '';
            const lat = location.lat || '';
            const lon = location.lon || '';
            const signature = `${displayName}|${provider}|${countryCode}|${placeType}|${lat}|${lon}`;
            
            locationSuggestions.push({
              type: 'location',
              id: generateLocationId(location, index),
              title: formatted.formattedName,
              subtitle: `${formatted.locationType}${formatted.countryFlag ? ' ' + formatted.countryFlag : ''}${formatted.provider ? ' • ' + formatted.provider : ''}`,
              icon: '📍',
              data: {
                ...location,
                formatted,
                confidence: formatted.confidence,
                signature: signature
              }
            });
          }
        });
      }
      
      // Add fallback suggestions if geocoding failed or API error exists
      if ((hadGeocodingError || apiError) && isLocationQuery) {
        const fallbackSuggestionsData = getFallbackSuggestions(searchQuery);
        fallbackSuggestionsData.forEach((suggestion, index) => {
          fallbackSuggestions.push({
            type: 'fallback',
            id: `fallback_${index}`,
            title: suggestion.text,
            subtitle: 'Suggestion',
            icon: suggestion.icon,
            data: { isExample: true, originalQuery: searchQuery }
          });
        });
      }

      // Concatenate in final order to avoid order surprises
      const newSuggestions = [...locationSuggestions, ...datasetSuggestions, ...quickSuggestions, ...fallbackSuggestions];

      // Only update state if this is still the current request (prevents race conditions)
      if (requestId === currentRequestIdRef.current && !abortController.signal.aborted) {
        setSuggestions(newSuggestions.slice(0, 8)); // Limit to 8 suggestions
        
        // Reset retry count on successful suggestions fetch
        setRetryCount(0);
      }
      
      // Track search metrics for performance monitoring
      trackSearchMetrics(searchQuery, newSuggestions, {
        isLocationQuery,
        hasError: hadGeocodingError,
        resultTypes: [...new Set(newSuggestions.map(s => s.type))]
      });
      
    } catch (error) {
      // Don't update state if request was cancelled (prevents race conditions)
      if ((apiClient.isCancel && apiClient.isCancel(error)) || error.code === 'ERR_CANCELED' || abortController.signal.aborted) {
        console.log('Search request cancelled for query:', searchQuery);
        return;
      }
      
      console.error('Search suggestion error:', error);
      
      // Only update error state if this is still the current request
      if (requestId === currentRequestIdRef.current) {
        setGeocodingError({
          code: 'SEARCH_ERROR',
          message: error.message
        });
      }
    } finally {
      // Only update loading state if request wasn't cancelled and is still current
      if (!abortController.signal.aborted && requestId === currentRequestIdRef.current) {
        setIsLoading(false);
      }
    }
  };

  // Debounced search function that calls performSearchSuggestions with current bbox
  const debouncedSearch = useCallback(
    debounceGlobalSearch((q) => performSearchSuggestions(q, { bbox })),
    [bbox, performSearchSuggestions]
  );

  // Enhanced contextual suggestions with intelligent filtering presets
  const getQuickSuggestions = (query) => {
    const lowerQuery = query.toLowerCase();
    
    // Detect country context for adaptive filters
    const countryCode = normalizeCountryCode(detectCountryOrRegion(query));
    const context = {
      browserLanguage: navigator.language?.split('-')[0],
      countryCode: countryCode,
      userLanguage: null
    };
    const detectedCountry = detectCountryOrRegion(query) ? detectQueryLanguage(query, context) : null;
    
    // Enhanced quick terms with country-aware smart filter presets
    const getCountryAwareQuickTerms = () => {
      const baseTerms = [
      { 
        term: 'satellite', 
        icon: '🛰️', 
        description: 'High-resolution imagery',
        filters: { data_type: 'raster', has_download: true }
      },
      { 
        term: 'climate', 
        icon: '🌡️', 
        description: 'Temperature & weather data',
        filters: { data_type: 'raster', coverage_area: 'national' }
      },
      { 
        term: 'elevation', 
        icon: '⛰️', 
        description: 'Digital terrain models',
        filters: { data_type: 'raster', file_format: 'GeoTIFF' }
      },
      { 
        term: 'roads', 
        icon: '🛣️', 
        description: 'Transport networks',
        filters: { data_type: 'vector', has_api: true }
      },
      { 
        term: 'boundaries', 
        icon: '🗺️', 
        description: 'Administrative areas',
        filters: { data_type: 'vector', inspire_compliant: true }
      },
      { 
        term: 'population', 
        icon: '👥', 
        description: 'Census & demographics',
        filters: countryCode === 'GB' ? { source: 'ONS', open_standards: true } : 
                 countryCode === 'US' ? { source: 'Census Bureau', open_standards: true } :
                 countryCode === 'CA' ? { source: 'Statistics Canada', open_standards: true } :
                 { data_type: 'vector', has_api: true }
      },
      { 
        term: 'landuse', 
        icon: '🌾', 
        description: 'Land cover classification',
        filters: { data_type: 'raster', has_wms: true }
      },
      { 
        term: 'water', 
        icon: '💧', 
        description: 'Hydrology & watersheds',
        filters: { data_type: 'vector', has_api: true }
      },
      {
        term: 'buildings',
        icon: '🏢',
        description: 'Building footprints & 3D',
        filters: { data_type: 'vector', resolution: 'high' }
      },
      {
        term: 'planning',
        icon: '🏗️', 
        description: 'Development & zoning',
        filters: countryCode === 'GB' ? { source: 'Local Authority', has_download: true } :
                 countryCode === 'US' ? { source: 'Municipal', has_download: true } :
                 { data_type: 'vector', has_download: true }
      }
    ];

    // Add country-specific terms
    if (countryCode === 'GB') {
      baseTerms.push(
        {
          term: 'ordnance survey',
          icon: '🗺️',
          description: 'Official UK mapping',
          filters: { source: 'Ordnance Survey', open_standards: true }
        },
        {
          term: 'postcodes',
          icon: '📮',
          description: 'UK postal geography',
          filters: { data_type: 'vector', source: 'Royal Mail' }
        }
      );
    } else if (countryCode === 'US') {
      baseTerms.push(
        {
          term: 'usgs',
          icon: '🏞️',
          description: 'US Geological Survey data',
          filters: { source: 'USGS', open_standards: true }
        },
        {
          term: 'zip codes',
          icon: '📮',
          description: 'US postal geography',
          filters: { data_type: 'vector', source: 'USPS' }
        }
      );
    } else if (countryCode === 'CA') {
      baseTerms.push(
        {
          term: 'statistics canada',
          icon: '📊',
          description: 'Official Canadian statistics',
          filters: { source: 'Statistics Canada', open_standards: true }
        }
      );
    }

    return baseTerms;
  };

  const quickTerms = getCountryAwareQuickTerms();

    // Smart matching with context awareness
    const matches = quickTerms.filter(item => {
      const termMatches = item.term.includes(lowerQuery);
      const descMatches = item.description.toLowerCase().includes(lowerQuery);
      return termMatches || descMatches;
    });

    return matches
      .slice(0, 3)
      .map(item => ({
        type: 'smart_quick',
        id: `smart_quick_${item.term}`,
        title: item.term,
        subtitle: item.description,
        icon: item.icon,
        data: { 
          query: item.term,
          smartFilters: item.filters
        }
      }));
  };

  // Handle input change
  const handleInputChange = (e) => {
    const value = e.target.value;
    setQuery(value);
    setSelectedIndex(-1);
    
    if (value.trim()) {
      setShowSuggestions(true);
      debouncedSearch(value);
    } else {
      setShowSuggestions(false);
      setSuggestions([]);
    }
  };

  // Handle suggestion selection with smart filter application
  const handleSuggestionSelect = (suggestion) => {
    setQuery(suggestion.title);
    setShowSuggestions(false);
    setSelectedIndex(-1);
    
    // Add to recent searches
    addToRecentSearches(suggestion);
    
    // Trigger appropriate callback with enhanced context
    if (suggestion.type === 'location') {
      onLocationSelect && onLocationSelect(suggestion.data);
    } else if (suggestion.type === 'dataset') {
      onSearch && onSearch({ 
        query: suggestion.title, 
        selectedDataset: suggestion.data 
      });
    } else if (suggestion.type === 'smart_quick') {
      // Apply smart filters along with the search
      setQuery(suggestion.data.query || suggestion.title);
      onSearch && onSearch({ 
        query: suggestion.data.query || suggestion.title,
        smartFilters: suggestion.data.smartFilters,
        searchIntent: 'thematic' // Signal this is a thematic search
      });
    } else {
      setQuery(suggestion.data.query || suggestion.title);
      onSearch && onSearch({ 
        query: suggestion.data.query || suggestion.title 
      });
    }
  };

  // Add to recent searches with enhanced deduping
  const addToRecentSearches = (suggestion) => {
    // Normalize suggestion before processing
    const normalizedSuggestion = normalizeSuggestion(suggestion);
    
    // Enhanced deduping logic
    const isDuplicate = (item) => {
      // Compare by ID first
      if (item.id === normalizedSuggestion.id) return true;
      
      // Compare by stable signature if both have location data
      if (normalizedSuggestion.data?.signature && item.data?.signature) {
        return normalizedSuggestion.data.signature === item.data.signature;
      }
      
      // Fallback to title comparison for non-location suggestions
      if (normalizedSuggestion.type === item.type && normalizedSuggestion.title === item.title) {
        return true;
      }
      
      return false;
    };
    
    // Extract minimal fields for localStorage storage
    const minimalSuggestion = {
      id: normalizedSuggestion.id,
      type: normalizedSuggestion.type,
      title: normalizedSuggestion.title,
      subtitle: normalizedSuggestion.subtitle,
      icon: normalizedSuggestion.icon,
      data: {
        query: normalizedSuggestion.data.query || normalizedSuggestion.title,
        isLocation: normalizedSuggestion.type === 'location'
      }
    };
    
    const newRecent = [
      minimalSuggestion,
      ...recentSearches.filter(item => !isDuplicate(item))
    ].slice(0, MAX_RECENT_SEARCHES);
    
    setRecentSearches(newRecent);
    localStorage.setItem('gis_recent_searches', JSON.stringify(newRecent));
  };

  // Handle form submission
  const handleSubmit = (e) => {
    e.preventDefault();
    if (query.trim()) {
      setShowSuggestions(false);
      
      const searchQuery = query.trim();
      const isLocation = isLikelyLocation(searchQuery);
      
      addToRecentSearches({
        type: isLocation ? 'location' : 'search',
        id: `${isLocation ? 'location' : 'search'}_${Date.now()}`,
        title: searchQuery,
        subtitle: isLocation ? 'Location' : 'Search query',
        icon: isLocation ? '📍' : '🔍',
        data: { query: searchQuery, isLocation }
      });
      
      // Pass both query and type information to parent
      onSearch && onSearch({ 
        query: searchQuery, 
        isLocation: isLocation 
      });
    }
  };

  // Handle keyboard navigation
  const handleKeyDown = (e) => {
    const displayedItems = suggestions.length > 0 ? suggestions : recentSearches;
    if (!showSuggestions || displayedItems.length === 0) return;

    switch (e.key) {
      case 'ArrowDown':
        e.preventDefault();
        setSelectedIndex(prev => 
          prev < displayedItems.length - 1 ? prev + 1 : prev
        );
        break;
      case 'ArrowUp':
        e.preventDefault();
        setSelectedIndex(prev => prev > 0 ? prev - 1 : -1);
        break;
      case 'Enter':
        e.preventDefault();
        if (selectedIndex >= 0) {
          handleSuggestionSelect(displayedItems[selectedIndex]);
        } else {
          handleSubmit(e);
        }
        break;
      case 'Escape':
        setShowSuggestions(false);
        setSelectedIndex(-1);
        break;
    }
  };

  // Handle focus
  const handleFocus = () => {
    if (suggestions.length > 0 || recentSearches.length > 0) {
      setShowSuggestions(true);
    }
  };

  // Handle click outside
  useEffect(() => {
    const handleClickOutside = (event) => {
      if (searchRef.current && !searchRef.current.contains(event.target)) {
        setShowSuggestions(false);
        setSelectedIndex(-1);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Cleanup abort controller and debounced search on unmount
  useEffect(() => () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    // Cancel any pending debounced calls
    if (debouncedSearch && typeof debouncedSearch.cancel === 'function') {
      debouncedSearch.cancel();
    }
  }, [debouncedSearch]);

  return (
    <div ref={searchRef} className={`relative w-full ${className}`}>
      <form onSubmit={handleSubmit}>
        <div className={`search-container-unified ${className.includes('search-bar-compact') ? 'search-bar-compact' : ''}`}>
          <input
            type="text"
            value={query}
            onChange={handleInputChange}
            onKeyDown={handleKeyDown}
            onFocus={handleFocus}
            placeholder={placeholder}
            className="search-input-unified transition-all"
            autoComplete="off"
            aria-label="Search for datasets, locations, or data types"
            aria-describedby={showSuggestions ? "search-suggestions" : undefined}
            aria-expanded={showSuggestions}
            aria-autocomplete="list"
            aria-haspopup="listbox"
            role="combobox"
            aria-controls={showSuggestions ? "search-suggestions" : undefined}
            aria-activedescendant={selectedIndex >= 0 ? `suggestion-${selectedIndex}` : undefined}
          />
          <button
            type="submit"
            className="search-button-unified group"
            aria-label="Execute search"
          >
            {isLoading ? (
              <div 
                className="border-2 border-white border-t-transparent rounded-full animate-spin"
                style={{
                  width: 'var(--search-icon-size)',
                  height: 'var(--search-icon-size)'
                }}
              ></div>
            ) : (
              <>
                <MagnifyingGlassIcon />
                <span className="hidden sm:inline">
                  Search
                </span>
                <ArrowRightIcon 
                  className="transition-transform group-hover:translate-x-1"
                  style={{
                    width: 'var(--spacing-lg)',
                    height: 'var(--spacing-lg)'
                  }}
                />
              </>
            )}
          </button>
        </div>
      </form>

      {/* Suggestions dropdown */}
      {showSuggestions && (
        <div 
          ref={suggestionsRef}
          id="search-suggestions"
          role="listbox"
          aria-label="Search suggestions"
          className="absolute top-full left-0 right-0 mt-2 rounded-xl shadow-brand overflow-hidden z-[60] max-h-96 overflow-y-auto"
          style={{ 
            backgroundColor: 'var(--brand-bg-elevated)',
            border: '1px solid rgba(232, 232, 232, 0.2)'
          }}
        >
          {/* Show recent searches if no current suggestions */}
          {suggestions.length === 0 && !isLoading && recentSearches.length > 0 && (
            <>
              <div className="px-4 py-2 text-sm font-medium border-b" style={{ color: 'var(--brand-fg-subtle)', backgroundColor: 'rgba(232, 232, 232, 0.05)', borderColor: 'rgba(232, 232, 232, 0.1)' }}>
                Recent Searches
              </div>
              {recentSearches.map((item, index) => (
                <div
                  key={item.id}
                  id={`suggestion-${index}`}
                  onClick={() => handleSuggestionSelect(item)}
                  className={`px-4 py-3 cursor-pointer flex items-center space-x-3 border-b last:border-b-0 min-h-[44px] ${
                    index === selectedIndex ? '' : ''
                  }`}
                  style={{
                    borderColor: 'rgba(232, 232, 232, 0.1)',
                    backgroundColor: index === selectedIndex ? 'var(--brand-accent-1)' : 'transparent'
                  }}
                  onMouseEnter={(e) => {
                    if (index !== selectedIndex) {
                      e.target.style.backgroundColor = 'rgba(232, 232, 232, 0.05)';
                    }
                  }}
                  onMouseLeave={(e) => {
                    if (index !== selectedIndex) {
                      e.target.style.backgroundColor = 'transparent';
                    }
                  }}
                  role="option"
                  aria-selected={index === selectedIndex}
                  tabIndex={-1}
                >
                  <span className="text-lg">{item.icon}</span>
                  <div className="flex-1 min-w-0">
                    <div className="text-sm font-medium truncate" style={{ color: 'var(--brand-fg)' }}>{item.title}</div>
                    <div className="text-xs" style={{ color: 'var(--brand-fg-subtle)' }}>{item.subtitle}</div>
                  </div>
                  <svg className="w-4 h-4" style={{ color: 'var(--brand-fg-subtle)' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                </div>
              ))}
            </>
          )}

          {/* Current suggestions grouped by type */}
          {(() => {
            // Group suggestions by type
            const groupedSuggestions = suggestions.reduce((groups, suggestion, index) => {
              const type = suggestion.type;
              if (!groups[type]) {
                groups[type] = [];
              }
              groups[type].push({ ...suggestion, originalIndex: index });
              return groups;
            }, {});

            // Define section order and metadata
            const sectionConfig = {
              'location': { title: 'Locations', icon: '📍', order: 1 },
              'dataset': { title: 'Datasets', icon: '📊', order: 2 },
              'smart_quick': { title: 'Quick Filters', icon: '⚡', order: 3 }
            };

            // Sort sections by order
            const sortedSections = Object.keys(groupedSuggestions).sort((a, b) => {
              const orderA = sectionConfig[a]?.order || 999;
              const orderB = sectionConfig[b]?.order || 999;
              return orderA - orderB;
            });

            let currentIndex = 0;
            
            return sortedSections.map(sectionType => {
              const sectionSuggestions = groupedSuggestions[sectionType];
              const config = sectionConfig[sectionType] || { title: sectionType, icon: '📍', order: 999 };
              
              const sectionElements = [];
              
              // Add section header
              sectionElements.push(
                <LocationSuggestionHeader
                  key={`header-${sectionType}`}
                  title={config.title}
                  count={sectionSuggestions.length}
                  icon={config.icon}
                />
              );
              
              // Add suggestions for this section
              sectionSuggestions.forEach((suggestion) => {
                const suggestionIndex = currentIndex;
                currentIndex++;
                
                // Use LocationSuggestion component for location-type suggestions
                if (suggestion.type === 'location') {
                  sectionElements.push(
                    <LocationSuggestion
                      key={suggestion.id}
                      id={`suggestion-${suggestionIndex}`}
                      location={suggestion.data}
                      formatted={suggestion.data.formatted}
                      isSelected={suggestionIndex === selectedIndex}
                      onClick={() => handleSuggestionSelect(suggestion)}
                      className={suggestionIndex === selectedIndex ? 'bg-blue-50 border-blue-200' : ''}
                    />
                  );
                } else {
                  // Regular suggestions for non-location types
                  sectionElements.push(
                    <div
                      key={suggestion.id}
                      id={`suggestion-${suggestionIndex}`}
                      onClick={() => handleSuggestionSelect(suggestion)}
                      className={`px-4 py-3 cursor-pointer flex items-center space-x-3 border-b last:border-b-0 min-h-[44px] ${
                        suggestion.type === 'smart_quick' ? 'bg-gradient-to-r from-purple-50 to-blue-50 hover:from-purple-100 hover:to-blue-100' : ''
                      }`}
                      style={{
                        borderColor: 'rgba(232, 232, 232, 0.1)',
                        backgroundColor: suggestionIndex === selectedIndex ? 'var(--brand-accent-1)' : (suggestion.type === 'smart_quick' ? undefined : 'transparent')
                      }}
                      onMouseEnter={(e) => {
                        if (suggestionIndex !== selectedIndex && suggestion.type !== 'smart_quick') {
                          e.target.style.backgroundColor = 'rgba(232, 232, 232, 0.05)';
                        }
                      }}
                      onMouseLeave={(e) => {
                        if (suggestionIndex !== selectedIndex && suggestion.type !== 'smart_quick') {
                          e.target.style.backgroundColor = 'transparent';
                        }
                      }}
                      role="option"
                      aria-selected={suggestionIndex === selectedIndex}
                      tabIndex={-1}
                    >
                      <span className="text-lg">{suggestion.icon}</span>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center space-x-2">
                          <div className="text-sm font-medium truncate" style={{ color: 'var(--brand-fg)' }}>{suggestion.title}</div>
                          {suggestion.type === 'smart_quick' && (
                            <div className="flex items-center space-x-1">
                              <span className="text-xs bg-gradient-to-r from-purple-100 to-blue-100 text-purple-700 px-1.5 py-0.5 rounded-full font-medium">
                                SMART
                              </span>
                              <svg className="w-3 h-3 text-purple-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
                              </svg>
                            </div>
                          )}
                        </div>
                        <div className="text-xs" style={{ color: 'var(--brand-fg-subtle)' }}>
                          {suggestion.subtitle}
                          {suggestion.type === 'smart_quick' && (
                            <span className="ml-1 text-purple-600">• Auto-filtered</span>
                          )}
                        </div>
                      </div>
                      {suggestion.type === 'dataset' && (
                        <div className="flex items-center space-x-1">
                          <div className={`w-2 h-2 rounded-full ${
                            suggestion.data.data_type === 'vector' ? 'bg-green-400' :
                            suggestion.data.data_type === 'raster' ? 'bg-red-400' : 'bg-blue-400'
                          }`}></div>
                          <span className="text-xs" style={{ color: 'var(--brand-fg-subtle)' }}>{suggestion.data.data_type}</span>
                        </div>
                      )}
                    </div>
                  );
                }
              });
              
              return sectionElements;
            });
          })()}

          {/* Loading state */}
          {isLoading && suggestions.length === 0 && (
            <div className="px-4 py-6 text-center">
              <div className="w-6 h-6 border-2 border-t-transparent rounded-full animate-spin mx-auto mb-2" style={{ borderColor: 'var(--brand-accent-2)', borderTopColor: 'transparent' }}></div>
              <div className="text-sm" style={{ color: 'var(--brand-fg-subtle)' }}>Searching...</div>
            </div>
          )}

          {/* Geocoding error state */}
          {geocodingError && (
            <div className="px-4 py-4 bg-red-50 border-l-4 border-red-400">
              <div className="flex items-center">
                <div className="text-red-400 mr-2">⚠️</div>
                <div className="flex-1">
                  <div className="text-sm font-medium text-red-800">
                    Location Search Error
                  </div>
                  <div className="text-xs text-red-600 mt-1">
                    {getGeocodingErrorMessage(geocodingError)}
                  </div>
                </div>
                {shouldRetryGeocoding(geocodingError) && retryCount < 3 && (
                  <button
                    onClick={retryWithBackoff}
                    disabled={isRetrying}
                    className={`text-xs px-2 py-1 rounded transition-colors ${
                      isRetrying 
                        ? 'bg-gray-100 text-gray-500 cursor-not-allowed' 
                        : 'bg-red-100 hover:bg-red-200 text-red-800'
                    }`}
                  >
                    {isRetrying ? 'Retrying...' : 'Retry'}
                  </button>
                )}
              </div>
            </div>
          )}
          
          {/* No results state */}
          {!isLoading && suggestions.length === 0 && query.length >= 2 && !geocodingError && (
            <div className="px-4 py-6 text-center">
              <div className="text-4xl mb-2">🔍</div>
              <div className="text-sm" style={{ color: 'var(--brand-fg-subtle)' }}>No suggestions found</div>
              <div className="text-xs mt-1" style={{ color: 'var(--brand-fg-subtle)' }}>Try a different search term</div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default SearchBar;