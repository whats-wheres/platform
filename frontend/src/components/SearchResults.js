import React, { useState, useEffect, useCallback, useRef, useMemo } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import apiClient from '../utils/api';
import {
  getLicensingDisplayName,
  getPricingDisplayName,
  getAccessRequirementsDisplayName,
  isCompletelyFreeAndOpen,
  requiresUserAction
} from '../utils/licensingUtils';
import MapView from './MapView';
import SearchBar from './SearchBar';
import DataTable from './DataTable';
import FilterPanel from './FilterPanel';
import InitialSearchContent from './InitialSearchContent';
import DatasetOverlayControls from './DatasetOverlayControls';
import DatasetThumbnail from './DatasetThumbnail';
import LocationDisambiguation from './LocationDisambiguation';
import SearchInterpretationBanner from './SearchInterpretationBanner';
import { ToastManager } from './Toast';
import {
  getGeocodingErrorMessage,
  formatLocationSuggestion,
  getCountryFlag,
  formatCoordinates
} from '../utils/locationUtils';

// Configurable home country code
const HOME_COUNTRY_CODE = process.env.REACT_APP_HOME_COUNTRY_CODE || 'GB';

const SearchResults = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const [results, setResults] = useState([]);
  const [facets, setFacets] = useState({});
  const [isLoading, setIsLoading] = useState(false);
  const [totalCount, setTotalCount] = useState(0);
  const [error, setError] = useState(null);
  const [geocodingError, setGeocodingError] = useState(null);
  const [searchLocationInfo, setSearchLocationInfo] = useState(null);
  const [currentQuery, setCurrentQuery] = useState('');
  const [showDisambiguation, setShowDisambiguation] = useState(false);
  const [disambiguationAlternatives, setDisambiguationAlternatives] = useState([]);
  const [mapResults, setMapResults] = useState([]);
  const [selectedFilters, setSelectedFilters] = useState({
    data_type: '',
    licensing: '',
    source: '',
    format: '',
    min_quality: '',
    max_quality: '',
    temporal_start: '',
    temporal_end: '',
    coverage_area: '',
    resolution: '',
    coordinate_system: '',
    has_api: false,
    has_download: false,
    has_wms: false,
    has_wfs: false,
    iso_compliant: false,
    inspire_compliant: false,
    open_standards: false
  });

  // Track map-initiated bounds updates separately from user location searches
  const [mapBoundsRef, setMapBoundsRef] = useState(null);
  const boundsDebounceRef = useRef();
  const boundsUpdateLockRef = useRef(false);
  const lastBoundsUpdateRef = useRef(0);
  const [hasUserMovedMap, setHasUserMovedMap] = useState(false);
  const [searchLocation, setSearchLocation] = useState(null);

  // Helper function to validate coordinates
  const isValidCoordinates = (lat, lon) => {
    return (
      typeof lat === 'number' &&
      typeof lon === 'number' &&
      !isNaN(lat) &&
      !isNaN(lon) &&
      lat >= -90 &&
      lat <= 90 &&
      lon >= -180 &&
      lon <= 180
    );
  };
  const [viewMode, setViewMode] = useState('cards'); // 'cards', 'table', 'map'
  const [sortField, setSortField] = useState('');
  const [sortDirection, setSortDirection] = useState('desc');
  const [currentPage, setCurrentPage] = useState(1);
  const [itemsPerPage, setItemsPerPage] = useState(20);

  // Geographic scope management for dataset filtering
  const [geographicScope, setGeographicScope] = useState('auto'); // 'auto', 'local', 'regional', 'national', 'global'
  const [showGlobalDatasets, setShowGlobalDatasets] = useState(true);

  // Toast notification management
  const [toasts, setToasts] = useState([]);

  // Hybrid search state management
  const [searchInterpretation, setSearchInterpretation] = useState(null);
  const [currentSearchStrategy, setCurrentSearchStrategy] = useState('hybrid');
  const [alternativeResults, setAlternativeResults] = useState(null);

  // Map overlay controls state
  const [showBoundingBoxes, setShowBoundingBoxes] = useState(false);
  const [showDatasetPoints, setShowDatasetPoints] = useState(true);
  const [boundingBoxOpacity, setBoundingBoxOpacity] = useState(0.3);

  // Map theme control state
  const [mapTheme, setMapTheme] = useState(() => {
    // Load theme preference from localStorage on mount
    try {
      return localStorage.getItem('mapTheme') || 'liberty';
    } catch (error) {
      console.warn('Could not load map theme preference:', error);
      return 'liberty';
    }
  });

  // Map overlay control handlers
  const handleToggleBoundingBoxes = useCallback(() => {
    setShowBoundingBoxes(prev => !prev);
  }, []);

  const handleToggleDatasetPoints = useCallback(() => {
    setShowDatasetPoints(prev => !prev);
  }, []);

  const handleOpacityChange = useCallback((opacity) => {
    setBoundingBoxOpacity(opacity);
  }, []);

  // Map theme control handler
  const handleThemeChange = useCallback((theme) => {
    setMapTheme(theme);
    // Optionally store theme preference in localStorage
    try {
      localStorage.setItem('mapTheme', theme);
    } catch (error) {
      console.warn('Could not save map theme preference:', error);
    }
  }, []);

  // Handle search strategy toggle
  const handleToggleStrategy = useCallback((newStrategy) => {
    console.log('DEBUG [Search]: Toggling strategy from', currentSearchStrategy, 'to', newStrategy);

    // Update the strategy state
    setCurrentSearchStrategy(newStrategy);

    // Get current search parameters
    const currentParams = Object.fromEntries(searchParams);

    // Add strategy parameter and trigger new search
    const newParams = {
      ...currentParams,
      search_strategy: newStrategy
    };

    // Update URL and trigger search
    setSearchParams(new URLSearchParams(newParams));
  }, [currentSearchStrategy, searchParams, setSearchParams]);

  // Calculate data type statistics for overlay controls
  const dataTypeStats = useMemo(() => {
    const stats = {};
    results.forEach(dataset => {
      const dataType = dataset.data_type || 'unknown';
      stats[dataType] = (stats[dataType] || 0) + 1;
    });
    return stats;
  }, [results]);

  // Constraint system state management

  // Movement source tracking
  const [movementSource, setMovementSource] = useState('unknown');
  const pendingConstraintMovementRef = useRef(false);
  const pendingSearchMovementRef = useRef(false);
  const lastMapUpdateTimestampRef = useRef(0);

  // Timeout coordination refs for movement flag race condition fixes
  const constraintTimeoutRef = useRef(null);
  const searchTimeoutRef = useRef(null);

  // Enhanced movement source isolation tracking
  const searchStartTimeRef = useRef(0);

  // Circuit breaking protection for rapid movements
  const movementCircuitRef = useRef({
    recentMovements: [], // Track recent movement timestamps
    isTripped: false,    // Circuit breaker state
    tripCount: 0,        // Number of times circuit has been tripped
    lastTripTime: 0,     // When circuit was last tripped
    recoveryTimeout: null // Recovery timeout ID
  });


  // Circuit breaker protection for rapid movements
  const checkMovementCircuitBreaker = useCallback(() => {
    const now = Date.now();
    const circuit = movementCircuitRef.current;

    // Circuit breaker configuration
    const maxMovementsPerWindow = 8; // Max 8 movements
    const timeWindow = 10000; // In 10 seconds (10000ms)
    const recoveryDelay = 15000; // 15 second recovery period
    const maxTrips = 3; // Max circuit trips before extended cooldown

    // Add current movement to tracking
    circuit.recentMovements.push(now);

    // Clean old movements outside the time window
    circuit.recentMovements = circuit.recentMovements.filter(
      timestamp => now - timestamp <= timeWindow
    );

    // Check if circuit should be tripped
    if (!circuit.isTripped && circuit.recentMovements.length > maxMovementsPerWindow) {
      circuit.isTripped = true;
      circuit.tripCount++;
      circuit.lastTripTime = now;

      // Calculate recovery delay with exponential backoff for repeated trips
      const backoffMultiplier = Math.min(circuit.tripCount, 5); // Cap at 5x
      const actualRecoveryDelay = recoveryDelay * backoffMultiplier;

      console.warn('DEBUG [Circuit]: Movement circuit breaker TRIPPED!', {
        movementCount: circuit.recentMovements.length,
        timeWindow,
        tripCount: circuit.tripCount,
        recoveryDelay: actualRecoveryDelay
      });

      // Set recovery timeout
      if (circuit.recoveryTimeout) {
        clearTimeout(circuit.recoveryTimeout);
      }

      circuit.recoveryTimeout = setTimeout(() => {
        console.log('DEBUG [Circuit]: Movement circuit breaker RECOVERED');
        circuit.isTripped = false;
        circuit.recentMovements = []; // Clear history on recovery
        circuit.recoveryTimeout = null;
      }, actualRecoveryDelay);

      return { tripped: true, reason: 'rapid_movements', tripCount: circuit.tripCount };
    }

    // Check if currently tripped (but don't re-trip)
    if (circuit.isTripped) {
      const timeSinceTrip = now - circuit.lastTripTime;
      return {
        tripped: true,
        reason: 'circuit_recovery_period',
        timeSinceTrip,
        tripCount: circuit.tripCount
      };
    }

    return { tripped: false };
  }, []);


  // Toast management functions
  const addToast = useCallback((message, type = 'info', duration = 4000) => {
    const id = Math.random().toString(36).substr(2, 9);
    const newToast = { id, message, type, duration };
    setToasts(prev => [...prev, newToast]);
    return id;
  }, []);

  const removeToast = useCallback((id) => {
    setToasts(prev => prev.filter(toast => toast.id !== id));
  }, []);

  // Monitor geographic scope changes to ensure they're intentional
  useEffect(() => {
    console.log('DEBUG [Scope]: Geographic scope state changed to:', geographicScope);
    console.log('DEBUG [Scope]: Stack trace:', new Error().stack);
  }, [geographicScope]);


  // Validate coordinate bounds to prevent impossible values
  const validateBounds = useCallback((bounds) => {
    const { north, south, east, west } = bounds;

    // Check for invalid coordinates
    if (isNaN(north) || isNaN(south) || isNaN(east) || isNaN(west)) {
      console.warn('Invalid bounds detected: NaN values', bounds);
      return false;
    }

    // Check latitude bounds (-90 to 90)
    if (north < -90 || north > 90 || south < -90 || south > 90) {
      console.warn('Invalid latitude bounds detected:', { north, south });
      return false;
    }

    // Check longitude bounds (-180 to 180)
    if (west < -180 || west > 180 || east < -180 || east > 180) {
      console.warn('Invalid longitude bounds detected:', { west, east });
      return false;
    }

    // Check for logical bounds (north > south)
    if (north <= south) {
      console.warn('Invalid bounds: north must be greater than south', { north, south });
      return false;
    }

    // Check for excessive bounds size (prevent world-spanning searches)
    const latSpan = north - south;
    const lonSpan = Math.abs(east - west);

    if (latSpan > 120 || lonSpan > 240) {
      console.warn('Bounds too large, rejecting:', { latSpan, lonSpan });
      return false;
    }

    return true;
  }, []);

  // Emergency recovery system for bounds overflow detection
  const emergencyRecovery = useCallback(() => {
    console.warn('Emergency recovery triggered - resetting map bounds');

    // Reset application state without constraint system

    // Clear any problematic URL parameters
    const cleanParams = new URLSearchParams();
    const query = searchParams.get('q');
    if (query) cleanParams.set('q', query);

    // Reset to default safe bounds (UK view)
    const defaultBounds = {
      west: -8.0,
      south: 49.5,
      east: 2.0,
      north: 61.0
    };

    // Clear all state that might be causing issues
    setMapBoundsRef(defaultBounds);
    setHasUserMovedMap(false);
    setSearchLocation(null);
    setSearchLocationInfo(null);
    boundsUpdateLockRef.current = false;
    lastBoundsUpdateRef.current = 0;

    // Clear any pending debounce timers
    if (boundsDebounceRef.current) {
      clearTimeout(boundsDebounceRef.current);
      boundsDebounceRef.current = null;
    }

    setSearchParams(cleanParams);

    // Show user notification about recovery
    setError({
      code: 'MAP_RECOVERED',
      message: 'Map view was automatically reset due to invalid coordinates. Please try your search again.',
      status: null
    });

    return defaultBounds;
  }, [searchParams, setSearchParams]);

  // Bounds overflow detection and validation
  const detectBoundsOverflow = useCallback((bounds) => {
    const { north, south, east, west } = bounds;

    // Check for impossible coordinate values that indicate overflow
    const hasOverflow = (
      Math.abs(north) > 1000 || Math.abs(south) > 1000 ||
      Math.abs(east) > 1000 || Math.abs(west) > 1000 ||
      !isFinite(north) || !isFinite(south) || !isFinite(east) || !isFinite(west)
    );

    if (hasOverflow) {
      console.error('Bounds overflow detected:', bounds);
      return true;
    }

    // Check for rapid exponential growth pattern
    const currentBbox = searchParams.get('bbox');
    if (currentBbox) {
      try {
        const [currentWest, currentSouth, currentEast, currentNorth] = currentBbox.split(',').map(Number);
        const currentLatSpan = Math.abs(currentNorth - currentSouth);
        const currentLonSpan = Math.abs(currentEast - currentWest);
        const newLatSpan = Math.abs(north - south);
        const newLonSpan = Math.abs(east - west);

        // If new bounds are more than 5x larger than current, it's likely overflow
        if ((newLatSpan > currentLatSpan * 5) || (newLonSpan > currentLonSpan * 5)) {
          console.error('Exponential bounds growth detected:', {
            currentLatSpan, currentLonSpan, newLatSpan, newLonSpan
          });
          return true;
        }
      } catch (error) {
        console.warn('Error checking bounds growth:', error);
      }
    }

    return false;
  }, [searchParams]);


  // Memoized geographic calculations for performance optimization
  // Dataset Geographic Classification System
  // Calculate geographic bounds from a dataset's geojson footprint with invalid coordinate detection
  const calculateDatasetFootprintBounds = useCallback(async (geojsonFootprint, dataset = null) => {
    // Enhanced debug info to understand data structure
    const debugInfo = {
      hasFootprint: !!geojsonFootprint,
      footprintType: geojsonFootprint?.type,
      hasDirectCoordinates: !!geojsonFootprint?.coordinates,
      hasGeometry: !!geojsonFootprint?.geometry,
      geometryType: geojsonFootprint?.geometry?.type,
      hasGeometryCoordinates: !!geojsonFootprint?.geometry?.coordinates,
      directCoordinatesType: Array.isArray(geojsonFootprint?.coordinates) ? 'array' : typeof geojsonFootprint?.coordinates,
      geometryCoordinatesType: Array.isArray(geojsonFootprint?.geometry?.coordinates) ? 'array' : typeof geojsonFootprint?.geometry?.coordinates
    };

    if (!geojsonFootprint) {
      console.log('DEBUG [FootprintBounds]: No footprint data provided:', debugInfo);
      return null;
    }

    // Check for invalid coordinates (0,0) before processing
    const coordinateValidation = detectInvalidCoordinates(geojsonFootprint);
    if (coordinateValidation.isInvalid) {
      console.log('DEBUG [FootprintBounds]: Invalid coordinates detected:', {
        reason: coordinateValidation.reason,
        coordCount: coordinateValidation.coordCount,
        datasetId: dataset?.id
      });

      // Attempt coordinate fallback if dataset is provided
      if (dataset) {
        try {
          const fallbackCoords = await deriveCoordinatesFromLocation(dataset);
          if (fallbackCoords) {
            // Create synthetic bounds from geocoded coordinates
            // Use a small buffer around the point to create a meaningful extent
            const buffer = 0.01; // ~1km buffer
            const syntheticBounds = {
              west: fallbackCoords.lon - buffer,
              south: fallbackCoords.lat - buffer,
              east: fallbackCoords.lon + buffer,
              north: fallbackCoords.lat + buffer,
              latSpan: buffer * 2,
              lonSpan: buffer * 2,
              source: 'geocoded_fallback',
              confidence: fallbackCoords.confidence,
              display_name: fallbackCoords.display_name
            };

            console.log('DEBUG [FootprintBounds]: Successfully created bounds from geocoded fallback:', {
              originalReason: coordinateValidation.reason,
              fallbackResult: syntheticBounds,
              datasetId: dataset.id
            });

            return syntheticBounds;
          }
        } catch (error) {
          console.warn('DEBUG [FootprintBounds]: Coordinate fallback failed:', {
            error: error.message,
            datasetId: dataset?.id
          });
        }
      }

      // No fallback available, continue with original logic that will return null
      console.log('DEBUG [FootprintBounds]: No coordinate fallback available, proceeding with standard processing');
    }

    // Handle both GeoJSON Feature and Geometry objects
    let coordinates = null;
    let geometryType = null;

    if (geojsonFootprint.type === 'Feature' && geojsonFootprint.geometry) {
      // GeoJSON Feature - extract from geometry
      coordinates = geojsonFootprint.geometry.coordinates;
      geometryType = geojsonFootprint.geometry.type;
      console.log('DEBUG [FootprintBounds]: Processing GeoJSON Feature:', {
        ...debugInfo,
        extractedGeometryType: geometryType,
        hasExtractedCoordinates: !!coordinates
      });
    } else if (geojsonFootprint.coordinates) {
      // Direct GeoJSON Geometry
      coordinates = geojsonFootprint.coordinates;
      geometryType = geojsonFootprint.type;
      console.log('DEBUG [FootprintBounds]: Processing direct GeoJSON Geometry:', {
        ...debugInfo,
        extractedGeometryType: geometryType,
        hasExtractedCoordinates: !!coordinates
      });
    } else {
      console.log('DEBUG [FootprintBounds]: Skipping dataset - no valid coordinates found:', debugInfo);
      return null;
    }

    try {
      let minLat = Infinity, maxLat = -Infinity;
      let minLon = Infinity, maxLon = -Infinity;

      // Handle different GeoJSON geometry types
      const extractCoordinates = (coords, depth = 0) => {
        if (depth > 10) return; // Prevent infinite recursion

        if (Array.isArray(coords[0])) {
          // Nested array - recurse deeper
          coords.forEach(coord => extractCoordinates(coord, depth + 1));
        } else {
          // Coordinate pair [lon, lat]
          const [lon, lat] = coords;
          if (typeof lon === 'number' && typeof lat === 'number' &&
              isFinite(lon) && isFinite(lat)) {
            minLon = Math.min(minLon, lon);
            maxLon = Math.max(maxLon, lon);
            minLat = Math.min(minLat, lat);
            maxLat = Math.max(maxLat, lat);
          }
        }
      };

      extractCoordinates(coordinates);

      if (isFinite(minLat) && isFinite(maxLat) && isFinite(minLon) && isFinite(maxLon)) {
        const boundsResult = {
          west: minLon,
          south: minLat,
          east: maxLon,
          north: maxLat,
          latSpan: maxLat - minLat,
          lonSpan: maxLon - minLon,
          source: 'primary'
        };

        console.log('DEBUG [FootprintBounds]: Successfully calculated bounds:', {
          ...debugInfo,
          extractedGeometryType: geometryType,
          bounds: boundsResult,
          isValidBounds: boundsResult.latSpan > 0 && boundsResult.lonSpan > 0
        });

        return boundsResult;
      } else {
        console.log('DEBUG [FootprintBounds]: Invalid coordinate ranges found:', {
          ...debugInfo,
          ranges: { minLat, maxLat, minLon, maxLon },
          isFinite: { minLat: isFinite(minLat), maxLat: isFinite(maxLat), minLon: isFinite(minLon), maxLon: isFinite(maxLon) }
        });
      }
    } catch (error) {
      console.error('DEBUG [FootprintBounds]: Error calculating bounds:', {
        error: error.message,
        debugInfo,
        stack: error.stack
      });
    }

    console.log('DEBUG [FootprintBounds]: Returning null - bounds calculation failed:', debugInfo);
    return null;
  }, []);

  // Detect invalid coordinates (0,0) and other problematic values
  const detectInvalidCoordinates = useCallback((geojsonFootprint) => {
    if (!geojsonFootprint || !geojsonFootprint.coordinates) {
      return { isInvalid: true, reason: 'missing_coordinates' };
    }

    try {
      let hasInvalidCoords = false;
      let allZeroCoords = true;
      let coordCount = 0;

      // Recursive function to check all coordinates in the geometry
      const checkCoordinates = (coords, depth = 0) => {
        if (depth > 10) return; // Prevent infinite recursion

        if (Array.isArray(coords[0])) {
          // Nested array - recurse deeper
          coords.forEach(coord => checkCoordinates(coord, depth + 1));
        } else {
          // Coordinate pair [lon, lat]
          const [lon, lat] = coords;
          coordCount++;

          if (typeof lon === 'number' && typeof lat === 'number' && isFinite(lon) && isFinite(lat)) {
            // Check for (0,0) coordinates
            if (lon === 0 && lat === 0) {
              hasInvalidCoords = true;
            }

            // Check if coordinates are not all zero
            if (lon !== 0 || lat !== 0) {
              allZeroCoords = false;
            }
          } else {
            hasInvalidCoords = true;
          }
        }
      };

      // Extract coordinates based on geometry type
      if (geojsonFootprint.type === 'Feature' && geojsonFootprint.geometry) {
        checkCoordinates(geojsonFootprint.geometry.coordinates);
      } else if (geojsonFootprint.coordinates) {
        checkCoordinates(geojsonFootprint.coordinates);
      }

      if (hasInvalidCoords || allZeroCoords) {
        return {
          isInvalid: true,
          reason: allZeroCoords ? 'all_zero_coordinates' : 'invalid_coordinates',
          coordCount
        };
      }

      return { isInvalid: false, coordCount };
    } catch (error) {
      return { isInvalid: true, reason: 'coordinate_parsing_error', error: error.message };
    }
  }, []);

  // Enhanced coordinate fallback using location name geocoding
  const deriveCoordinatesFromLocation = useCallback(async (dataset) => {
    console.log('DEBUG [CoordinateFallback]: Attempting to derive coordinates for dataset:', {
      id: dataset.id,
      title: dataset.title?.substring(0, 50),
      coverage_area: dataset.coverage_area
    });

    // Extract potential location names from dataset title and coverage area
    const locationHints = [];

    if (dataset.title) {
      locationHints.push(dataset.title);
    }

    if (dataset.coverage_area) {
      locationHints.push(dataset.coverage_area);
    }

    // Try each location hint for geocoding
    for (const hint of locationHints) {
      try {
        // Use the location autocomplete API for geocoding
        const geocodingResponse = await apiClient.get('/search/locations/autocomplete/', {
          params: { q: hint, limit: 1 }
        });

        if (geocodingResponse.data.location_suggestions && geocodingResponse.data.location_suggestions.length > 0) {
          const result = geocodingResponse.data.location_suggestions[0];

          // Validate the geocoded coordinates
          if (result.lat && result.lon && result.lat !== 0 && result.lon !== 0) {
            console.log('DEBUG [CoordinateFallback]: Successfully geocoded location:', {
              hint,
              coordinates: { lat: result.lat, lon: result.lon },
              display_name: result.display_name
            });

            return {
              lat: result.lat,
              lon: result.lon,
              display_name: result.display_name,
              source: 'geocoded_fallback',
              confidence: 'medium'
            };
          }
        }
      } catch (error) {
        console.warn('DEBUG [CoordinateFallback]: Geocoding failed for hint:', hint, error.message);
      }
    }

    return null;
  }, []);

  // Fallback bounds calculation for datasets with invalid footprints
  const calculateFallbackBounds = useCallback((dataset) => {
    console.log('DEBUG [FallbackBounds]: Attempting fallback bounds calculation for dataset:', {
      id: dataset.id,
      title: dataset.title?.substring(0, 50),
      country_code: dataset.country_code,
      coverage_area: dataset.coverage_area
    });

    // Try to derive bounds from coverage_area field
    if (dataset.coverage_area) {
      const coverage = dataset.coverage_area.toLowerCase();

      // Country-specific bounds
      if (dataset.country_code) {
        const countryBounds = getCountryBounds(dataset.country_code);
        if (countryBounds) {
          console.log('DEBUG [FallbackBounds]: Using country bounds for', dataset.country_code);
          return { ...countryBounds, source: 'fallback' };
        }
      }

      // Regional fallback bounds based on coverage description
      if (coverage.includes('uk') || coverage.includes('united kingdom') || coverage.includes('britain')) {
        return { west: -8.0, south: 49.5, east: 2.0, north: 61.0, latSpan: 11.5, lonSpan: 10.0, source: 'fallback' };
      }
      if (coverage.includes('london')) {
        return { west: -0.5, south: 51.3, east: 0.3, north: 51.7, latSpan: 0.4, lonSpan: 0.8, source: 'fallback' };
      }
      if (coverage.includes('scotland')) {
        return { west: -8.0, south: 54.5, east: -0.5, north: 61.0, latSpan: 6.5, lonSpan: 7.5, source: 'fallback' };
      }
      if (coverage.includes('wales')) {
        return { west: -5.5, south: 51.3, east: -2.5, north: 53.5, latSpan: 2.2, lonSpan: 3.0, source: 'fallback' };
      }
      if (coverage.includes('england')) {
        return { west: -6.0, south: 49.8, east: 2.0, north: 55.8, latSpan: 6.0, lonSpan: 8.0, source: 'fallback' };
      }
    }

    // Global fallback for datasets without any location hints
    console.log('DEBUG [FallbackBounds]: No specific bounds found, using global fallback');
    return { west: -180, south: -90, east: 180, north: 90, latSpan: 180, lonSpan: 360, source: 'fallback' };
  }, []);

  // Basic country bounds lookup (can be expanded)
  const getCountryBounds = useCallback((countryCode) => {
    const countryBounds = {
      'GB': { west: -8.0, south: 49.5, east: 2.0, north: 61.0, latSpan: 11.5, lonSpan: 10.0 },
      'US': { west: -125.0, south: 25.0, east: -66.0, north: 49.0, latSpan: 24.0, lonSpan: 59.0 },
      'FR': { west: -5.0, south: 42.0, east: 8.0, north: 51.0, latSpan: 9.0, lonSpan: 13.0 },
      'DE': { west: 6.0, south: 47.0, east: 15.0, north: 55.0, latSpan: 8.0, lonSpan: 9.0 },
      'IT': { west: 7.0, south: 36.0, east: 19.0, north: 47.0, latSpan: 11.0, lonSpan: 12.0 },
      'ES': { west: -9.0, south: 36.0, east: 4.0, north: 44.0, latSpan: 8.0, lonSpan: 13.0 }
    };

    return countryBounds[countryCode.toUpperCase()] || null;
  }, []);

  // Classify dataset geographic scope based on footprint size
  const classifyDatasetGeographicScope = useCallback(async (dataset) => {
    // Check for explicit coverage_area field first
    if (dataset.coverage_area) {
      const coverage = dataset.coverage_area.toLowerCase();
      if (coverage.includes('global') || coverage.includes('worldwide')) return 'global';
      if (coverage.includes('national') || coverage.includes('country')) return 'national';
      if (coverage.includes('regional') || coverage.includes('state') || coverage.includes('province')) return 'regional';
      if (coverage.includes('local') || coverage.includes('city') || coverage.includes('district')) return 'local';
    }

    // Calculate from geojson footprint with fallback support
    const bounds = await calculateDatasetFootprintBounds(dataset.geojson_footprint, dataset);
    if (!bounds) return 'unknown';

    const { latSpan, lonSpan } = bounds;

    // Classification thresholds based on geographic extent
    if (latSpan > 120 || lonSpan > 240) {
      return 'global'; // Spans most of the world
    } else if (latSpan > 40 || lonSpan > 60) {
      return 'continental'; // Large continental coverage
    } else if (latSpan > 15 || lonSpan > 20) {
      return 'national'; // Country-level coverage
    } else if (latSpan > 2 || lonSpan > 3) {
      return 'regional'; // Regional/state level
    } else {
      return 'local'; // Local/city level
    }
  }, [calculateDatasetFootprintBounds]);

  // Calculate proximity score of dataset to search location
  const calculateProximityToSearchLocation = useCallback(async (dataset, searchLocation) => {
    if (!searchLocation || !dataset.geojson_footprint) return 0;

    const bounds = await calculateDatasetFootprintBounds(dataset.geojson_footprint, dataset);
    if (!bounds) return 0;

    // Calculate dataset centroid
    const datasetCenterLat = (bounds.north + bounds.south) / 2;
    const datasetCenterLon = (bounds.east + bounds.west) / 2;

    // Calculate distance using simple Euclidean distance (good enough for prioritisation)
    const latDiff = searchLocation.lat - datasetCenterLat;
    const lonDiff = searchLocation.lon - datasetCenterLon;
    const distance = Math.sqrt(latDiff * latDiff + lonDiff * lonDiff);

    // Return inverse distance score (higher score = closer)
    return Math.max(0, 10 - distance);
  }, [calculateDatasetFootprintBounds]);

  // Memoized smart map extent calculation that prioritises relevant datasets
  const getSmartMapExtent = useMemo(() => {
    // Create a memoized version that caches based on datasets structure and parameters
    const cache = new Map();

    return async (datasets, searchLocation, currentGeographicScope = 'auto') => {
      // Create cache key from essential parameters
      const cacheKey = JSON.stringify({
        datasetCount: datasets?.length || 0,
        datasetIds: datasets?.map(d => d.id).slice(0, 10) || [], // First 10 IDs as sample
        searchLat: searchLocation?.lat,
        searchLon: searchLocation?.lon,
        scope: currentGeographicScope,
        isDefault: searchLocation?.isDefault
      });

      // Return cached result if available
      if (cache.has(cacheKey)) {
        const cached = cache.get(cacheKey);
        console.log('DEBUG [SmartExtent]: Using cached smart extent calculation');
        return cached;
      }

      // Calculate new result
      const result = await calculateSmartExtent(datasets, searchLocation, currentGeographicScope);

      // Cache result (limit cache size to prevent memory leaks)
      if (cache.size > 20) {
        const firstKey = cache.keys().next().value;
        cache.delete(firstKey);
      }
      cache.set(cacheKey, result);

      return result;
    };
  }, []);

  // Core smart map extent calculation function
  const calculateSmartExtent = useCallback(async (datasets, searchLocation, currentGeographicScope = 'auto') => {
    if (!datasets || datasets.length === 0) {
      console.log('DEBUG [SmartExtent]: No datasets provided, using fallback with zero counts');

      // Default to search location or UK bounds
      if (searchLocation) {
        const buffer = (searchLocation.buffer_km || 50) / 111.0; // Convert km to degrees
        return {
          west: searchLocation.lon - buffer,
          south: searchLocation.lat - buffer,
          east: searchLocation.lon + buffer,
          north: searchLocation.lat + buffer,
          zoom: 10,
          fallbackReason: 'no_datasets',
          relevantDatasetCount: 0,
          totalDatasetCount: 0,
          scopeBreakdown: {
            local: 0,
            regional: 0,
            national: 0,
            continental: 0,
            global: 0
          }
        };
      }

      // Default to global view when no datasets or search context
      return {
        west: -180,
        south: -85,
        east: 180,
        north: 85,
        zoom: 2,
        fallbackReason: 'no_datasets',
        relevantDatasetCount: 0,
        totalDatasetCount: 0,
        scopeBreakdown: {
          local: 0,
          regional: 0,
          national: 0,
          continental: 0,
          global: 0
        }
      };
    }

    // Classify and score all datasets using Promise.all for async operations
    const classifiedDatasets = await Promise.all(datasets.map(async (dataset) => {
      const scope = await classifyDatasetGeographicScope(dataset);
      const proximityScore = searchLocation ? await calculateProximityToSearchLocation(dataset, searchLocation) : 0;

      // Try primary bounds calculation with fallback support
      let bounds = await calculateDatasetFootprintBounds(dataset.geojson_footprint, dataset);
      if (!bounds) {
        console.log('DEBUG [SmartExtent]: Primary bounds failed, attempting fallback for dataset:', {
          id: dataset.id,
          title: dataset.title?.substring(0, 50),
          country_code: dataset.country_code,
          coverage_area: dataset.coverage_area
        });
        bounds = calculateFallbackBounds(dataset);

        if (bounds) {
          console.log('DEBUG [SmartExtent]: Fallback bounds successfully calculated:', {
            id: dataset.id,
            title: dataset.title?.substring(0, 30),
            fallbackBounds: bounds
          });
        } else {
          console.log('DEBUG [SmartExtent]: Fallback bounds calculation also failed:', {
            id: dataset.id,
            title: dataset.title?.substring(0, 30)
          });
        }
      } else {
        console.log('DEBUG [SmartExtent]: Primary bounds calculated successfully:', {
          id: dataset.id,
          title: dataset.title?.substring(0, 30),
          primaryBounds: bounds
        });
      }

      return {
        ...dataset,
        scope,
        proximityScore,
        bounds,
        relevanceScore: proximityScore + (scope === 'local' ? 5 : scope === 'regional' ? 3 : scope === 'national' ? 1 : 0)
      };
    }));

    // Comprehensive debug logging for dataset classification results
    console.log('DEBUG [SmartExtent]: Dataset classification complete:', {
      totalDatasets: datasets.length,
      classifiedDatasets: classifiedDatasets.length,
      currentGeographicScope,
      searchLocation: searchLocation?.display_name
    });

    // Log each classified dataset with its properties
    classifiedDatasets.forEach((dataset, index) => {
      console.log(`DEBUG [SmartExtent]: Dataset ${index + 1}:`, {
        id: dataset.id,
        title: dataset.title?.substring(0, 40),
        scope: dataset.scope,
        proximityScore: dataset.proximityScore,
        relevanceScore: dataset.relevanceScore,
        hasBounds: !!dataset.bounds,
        boundsSource: dataset.bounds?.source,
        bounds: dataset.bounds ? {
          west: dataset.bounds.west?.toFixed(3),
          south: dataset.bounds.south?.toFixed(3),
          east: dataset.bounds.east?.toFixed(3),
          north: dataset.bounds.north?.toFixed(3)
        } : null
      });
    });

    // Scope breakdown analysis
    const scopeBreakdown = {
      local: classifiedDatasets.filter(d => d.scope === 'local').length,
      regional: classifiedDatasets.filter(d => d.scope === 'regional').length,
      national: classifiedDatasets.filter(d => d.scope === 'national').length,
      continental: classifiedDatasets.filter(d => d.scope === 'continental').length,
      global: classifiedDatasets.filter(d => d.scope === 'global').length
    };

    console.log('DEBUG [SmartExtent]: Scope breakdown before filtering:', scopeBreakdown);

    // Filter datasets based on scope preference
    let relevantDatasets = classifiedDatasets;

    if (currentGeographicScope === 'auto') {
      // Auto mode: exclude global and continental datasets, prioritise based on search context
      relevantDatasets = classifiedDatasets.filter(d =>
        d.scope !== 'global' && d.scope !== 'continental'
      );

      // If we have a search location, further prioritise nearby datasets
      if (searchLocation && relevantDatasets.length > 0) {
        // Sort by relevance and take top datasets
        relevantDatasets.sort((a, b) => b.relevanceScore - a.relevanceScore);
        relevantDatasets = relevantDatasets.slice(0, Math.min(10, relevantDatasets.length));
      }
    } else {
      // User-specified scope
      relevantDatasets = classifiedDatasets.filter(d => d.scope === currentGeographicScope);
    }

    // Debug logging for scope filtering results
    console.log('DEBUG [SmartExtent]: Scope filtering complete:', {
      originalDatasetCount: classifiedDatasets.length,
      relevantDatasetCount: relevantDatasets.length,
      currentGeographicScope,
      filteringMode: currentGeographicScope === 'auto' ? 'auto (exclude global/continental)' : `specific scope: ${currentGeographicScope}`
    });

    // Log which datasets were selected after filtering
    relevantDatasets.forEach((dataset, index) => {
      console.log(`DEBUG [SmartExtent]: Relevant Dataset ${index + 1}:`, {
        id: dataset.id,
        title: dataset.title?.substring(0, 40),
        scope: dataset.scope,
        relevanceScore: dataset.relevanceScore,
        hasBounds: !!dataset.bounds,
        boundsSource: dataset.bounds?.source
      });
    });

    // If no relevant datasets after filtering, fall back to search location
    if (relevantDatasets.length === 0) {
      console.log('DEBUG [SmartExtent]: No relevant datasets found, using fallback with dataset counts:', {
        relevantDatasets: relevantDatasets.length,
        totalDatasets: datasets.length,
        currentGeographicScope,
        searchLocation: searchLocation?.display_name
      });

      if (searchLocation) {
        const buffer = (searchLocation.buffer_km || 50) / 111.0;
        return {
          west: searchLocation.lon - buffer,
          south: searchLocation.lat - buffer,
          east: searchLocation.lon + buffer,
          north: searchLocation.lat + buffer,
          zoom: 10,
          fallbackReason: 'no_relevant_datasets',
          relevantDatasetCount: 0, // No relevant datasets by definition
          totalDatasetCount: datasets.length,
          scopeBreakdown: {
            local: classifiedDatasets.filter(d => d.scope === 'local').length,
            regional: classifiedDatasets.filter(d => d.scope === 'regional').length,
            national: classifiedDatasets.filter(d => d.scope === 'national').length,
            continental: classifiedDatasets.filter(d => d.scope === 'continental').length,
            global: classifiedDatasets.filter(d => d.scope === 'global').length
          }
        };
      }

      // Ultimate fallback
      return {
        west: -8.0,
        south: 49.5,
        east: 2.0,
        north: 61.0,
        zoom: 6,
        fallbackReason: 'no_search_context',
        relevantDatasetCount: 0, // No relevant datasets by definition
        totalDatasetCount: datasets.length,
        scopeBreakdown: {
          local: classifiedDatasets.filter(d => d.scope === 'local').length,
          regional: classifiedDatasets.filter(d => d.scope === 'regional').length,
          national: classifiedDatasets.filter(d => d.scope === 'national').length,
          continental: classifiedDatasets.filter(d => d.scope === 'continental').length,
          global: classifiedDatasets.filter(d => d.scope === 'global').length
        }
      };
    }

    // Calculate extent from relevant datasets
    let minLat = Infinity, maxLat = -Infinity;
    let minLon = Infinity, maxLon = -Infinity;
    let validBoundsCount = 0;
    let fallbackBoundsCount = 0;

    relevantDatasets.forEach(dataset => {
      if (dataset.bounds) {
        minLon = Math.min(minLon, dataset.bounds.west);
        maxLon = Math.max(maxLon, dataset.bounds.east);
        minLat = Math.min(minLat, dataset.bounds.south);
        maxLat = Math.max(maxLat, dataset.bounds.north);
        validBoundsCount++;

        // Track if this was a fallback bounds calculation
        if (dataset.bounds.source === 'fallback') {
          fallbackBoundsCount++;
        }

        console.log('DEBUG [SmartExtent]: Using bounds for dataset:', {
          id: dataset.id,
          title: dataset.title?.substring(0, 30),
          bounds: dataset.bounds,
          source: dataset.bounds.source || 'primary'
        });
      } else {
        console.log('DEBUG [SmartExtent]: No bounds available for dataset:', {
          id: dataset.id,
          title: dataset.title?.substring(0, 30)
        });
      }
    });

    console.log('DEBUG [SmartExtent]: Bounds calculation summary:', {
      relevantDatasets: relevantDatasets.length,
      validBoundsCount,
      fallbackBoundsCount,
      boundsFailures: relevantDatasets.length - validBoundsCount
    });

    if (validBoundsCount === 0) {
      // No valid bounds found, fall back to search location
      console.log('DEBUG [SmartExtent]: No valid bounds found, using fallback with dataset counts:', {
        relevantDatasets: relevantDatasets.length,
        totalDatasets: datasets.length,
        validBoundsCount,
        searchLocation: searchLocation?.display_name
      });

      if (searchLocation) {
        const buffer = (searchLocation.buffer_km || 50) / 111.0;
        return {
          west: searchLocation.lon - buffer,
          south: searchLocation.lat - buffer,
          east: searchLocation.lon + buffer,
          north: searchLocation.lat + buffer,
          zoom: 10,
          fallbackReason: 'no_valid_bounds',
          relevantDatasetCount: relevantDatasets.length,
          totalDatasetCount: datasets.length,
          scopeBreakdown: {
            local: classifiedDatasets.filter(d => d.scope === 'local').length,
            regional: classifiedDatasets.filter(d => d.scope === 'regional').length,
            national: classifiedDatasets.filter(d => d.scope === 'national').length,
            continental: classifiedDatasets.filter(d => d.scope === 'continental').length,
            global: classifiedDatasets.filter(d => d.scope === 'global').length
          }
        };
      }

      return {
        west: -180,
        south: -85,
        east: 180,
        north: 85,
        zoom: 2,
        fallbackReason: 'no_valid_bounds',
        relevantDatasetCount: relevantDatasets.length,
        totalDatasetCount: datasets.length,
        scopeBreakdown: {
          local: classifiedDatasets.filter(d => d.scope === 'local').length,
          regional: classifiedDatasets.filter(d => d.scope === 'regional').length,
          national: classifiedDatasets.filter(d => d.scope === 'national').length,
          continental: classifiedDatasets.filter(d => d.scope === 'continental').length,
          global: classifiedDatasets.filter(d => d.scope === 'global').length
        }
      };
    }

    // Add padding around the calculated bounds
    const latSpan = maxLat - minLat;
    const lonSpan = maxLon - minLon;
    const paddingFactor = 0.1; // 10% padding

    let paddedBounds = {
      west: minLon - (lonSpan * paddingFactor),
      south: minLat - (latSpan * paddingFactor),
      east: maxLon + (lonSpan * paddingFactor),
      north: maxLat + (latSpan * paddingFactor)
    };

    // Apply maximum extent limits to prevent excessive bounding boxes
    const maxLatSpan = 60; // Maximum 60 degrees latitude span
    const maxLonSpan = 120; // Maximum 120 degrees longitude span

    const finalLatSpan = paddedBounds.north - paddedBounds.south;
    const finalLonSpan = paddedBounds.east - paddedBounds.west;

    if (finalLatSpan > maxLatSpan || finalLonSpan > maxLonSpan) {
      console.log('DEBUG [SmartExtent]: Applying extent limits to prevent excessive bounds:', {
        original: { latSpan: finalLatSpan, lonSpan: finalLonSpan },
        limits: { maxLatSpan, maxLonSpan },
        searchLocation: searchLocation?.display_name
      });

      // If extent is too large, constrain to search location with reasonable buffer
      if (searchLocation) {
        const constrainedBuffer = Math.min(searchLocation.buffer_km || 100, 500) / 111.0; // Max 500km buffer
        paddedBounds = {
          west: searchLocation.lon - constrainedBuffer,
          south: searchLocation.lat - constrainedBuffer,
          east: searchLocation.lon + constrainedBuffer,
          north: searchLocation.lat + constrainedBuffer
        };
      } else {
        // Fall back to global view if no search location and extent is too large
        paddedBounds = {
          west: -180,
          south: -85,
          east: 180,
          north: 85
        };
      }
    }

    // Calculate appropriate zoom level based on final extent size
    const actualLatSpan = paddedBounds.north - paddedBounds.south;
    const actualLonSpan = paddedBounds.east - paddedBounds.west;
    const maxSpan = Math.max(actualLatSpan, actualLonSpan);

    let zoom = 6; // Default
    if (maxSpan < 0.1) zoom = 12;      // Very local
    else if (maxSpan < 0.5) zoom = 10;  // Local
    else if (maxSpan < 2) zoom = 8;     // Regional
    else if (maxSpan < 10) zoom = 6;    // National
    else zoom = 4;                      // Large area

    return {
      ...paddedBounds,
      zoom,
      relevantDatasetCount: relevantDatasets.length,
      totalDatasetCount: datasets.length,
      scopeBreakdown: {
        local: classifiedDatasets.filter(d => d.scope === 'local').length,
        regional: classifiedDatasets.filter(d => d.scope === 'regional').length,
        national: classifiedDatasets.filter(d => d.scope === 'national').length,
        continental: classifiedDatasets.filter(d => d.scope === 'continental').length,
        global: classifiedDatasets.filter(d => d.scope === 'global').length
      }
    };
  }, [classifyDatasetGeographicScope, calculateProximityToSearchLocation, calculateDatasetFootprintBounds]);





  // Handle map bounds changes with intelligent management and validation
  const handleMapBoundsChange = useCallback((bounds, isUserInitiated = false) => {
    if (boundsDebounceRef.current) clearTimeout(boundsDebounceRef.current);

    boundsDebounceRef.current = setTimeout(() => {
      console.log('DEBUG [Bounds]: Bounds change triggered:', { bounds, isUserInitiated });
      console.log('DEBUG [Bounds]: Current state:', {
        hasUserMovedMap,
        boundsUpdateLocked: boundsUpdateLockRef.current,
        lastUpdateTime: lastBoundsUpdateRef.current,
        timeSinceLastUpdate: Date.now() - lastBoundsUpdateRef.current
      });

      // Check for bounds update lock (prevents rapid successive updates)
      if (boundsUpdateLockRef.current) {
        console.log('Bounds update locked, rejecting change');
        return;
      }

      // Rate limiting: minimum 1 second between bounds updates
      const now = Date.now();
      if (now - lastBoundsUpdateRef.current < 1000) {
        console.log('Rate limiting: too soon since last update, rejecting');
        return;
      }

      // Basic bounds validation
      if (!validateBounds(bounds)) {
        console.warn('Invalid bounds detected, skipping update');
        return;
      }

      // Only update URL for user-initiated map movements
      if (isUserInitiated) {
        // CIRCUIT BREAKER: Check for rapid movement protection
        const circuitStatus = checkMovementCircuitBreaker();
        if (circuitStatus.tripped) {
          console.warn('DEBUG [Circuit]: Blocking movement - circuit breaker active', {
            reason: circuitStatus.reason,
            tripCount: circuitStatus.tripCount,
            timeSinceTrip: circuitStatus.timeSinceTrip
          });
          return; // Block processing when circuit is tripped
        }

        // Detect movement source for debugging
        const timeSinceLastUpdate = now - lastMapUpdateTimestampRef.current;

        // ENHANCED MOVEMENT SOURCE ISOLATION: Improved detection with multiple criteria

        // Constraint-induced movement detection with enhanced criteria
        const constraintIndicators = {
          pendingFlag: pendingConstraintMovementRef.current,
          recentConstraint: false, // No constraint system active
          rapidMovement: timeSinceLastUpdate < 800, // Constraints often cause rapid movements
          movementAfterConstraint: false // No constraint system active
        };

        const constraintScore = Object.values(constraintIndicators).filter(Boolean).length;
        const isLikelyConstraintInduced = constraintScore >= 2 || constraintIndicators.pendingFlag;

        // Search-induced movement detection with enhanced criteria
        const searchIndicators = {
          pendingFlag: pendingSearchMovementRef.current,
          veryRapidMovement: timeSinceLastUpdate < 500, // Search causes immediate movements
          searchRecently: now - (searchStartTimeRef.current || 0) < 5000, // Search occurred recently
          noUserInteraction: timeSinceLastUpdate < 300 // Very rapid = likely programmatic
        };

        const searchScore = Object.values(searchIndicators).filter(Boolean).length;
        const isLikelySearchInduced = searchScore >= 2 || searchIndicators.pendingFlag;

        // User movement indicators (positive identification)
        const userIndicators = {
          reasonableDelay: timeSinceLastUpdate > 1000, // Users typically pause between movements
          noRecentConstraints: true, // No constraint system active
          noRecentSearch: now - (searchStartTimeRef.current || 0) > 10000, // No recent search activity
          noPendingFlags: !pendingConstraintMovementRef.current && !pendingSearchMovementRef.current
        };

        const userScore = Object.values(userIndicators).filter(Boolean).length;

        console.log('DEBUG [Movement]: Enhanced movement source analysis:', {
          timings: {
            timeSinceLastUpdate,
            timeSinceLastSearch: now - searchStartTimeRef.current
          },
          constraintDetection: {
            indicators: constraintIndicators,
            score: constraintScore,
            isLikelyConstraintInduced
          },
          searchDetection: {
            indicators: searchIndicators,
            score: searchScore,
            isLikelySearchInduced
          },
          userDetection: {
            indicators: userIndicators,
            score: userScore,
            confidence: userScore >= 3 ? 'high' : userScore >= 2 ? 'medium' : 'low'
          },
          finalClassification: isLikelyConstraintInduced ? 'constraint' :
                             isLikelySearchInduced ? 'search' :
                             userScore >= 2 ? 'user_high_confidence' : 'user_low_confidence'
        });

        // Skip constraint validation for non-user movements
        if (isLikelyConstraintInduced) {
          console.log('DEBUG [Movement]: Skipping constraint validation - constraint-induced movement detected');

          // RACE CONDITION FIX: Clear timeout and reset constraint flag
          if (constraintTimeoutRef.current) {
            clearTimeout(constraintTimeoutRef.current);
            constraintTimeoutRef.current = null;
          }
          pendingConstraintMovementRef.current = false; // Reset flag
          setMovementSource('constraint');
          return;
        }

        if (isLikelySearchInduced) {
          console.log('DEBUG [Movement]: Skipping constraint validation - search-induced movement detected');

          // RACE CONDITION FIX: Clear timeout and reset search flag
          if (searchTimeoutRef.current) {
            clearTimeout(searchTimeoutRef.current);
            searchTimeoutRef.current = null;
          }
          pendingSearchMovementRef.current = false; // Reset flag
          setMovementSource('search');
          return;
        }

        // ENHANCED MOVEMENT SOURCE ISOLATION: Confidence-based user movement processing
        const userConfidence = userScore >= 3 ? 'high' : userScore >= 2 ? 'medium' : 'low';
        const movementClassification = `user_${userConfidence}_confidence`;

        setMovementSource(movementClassification);
        console.log('DEBUG [Movement]: Processing user movement with enhanced classification:', {
          confidence: userConfidence,
          userScore,
          classification: movementClassification,
          processing: userConfidence === 'high' ? 'standard' :
                     userConfidence === 'medium' ? 'cautious' : 'minimal'
        });

        // Apply confidence-based processing adjustments
        if (userConfidence === 'low') {
          console.log('DEBUG [Movement]: Low confidence user movement - applying additional safeguards');
          // For low confidence movements, add extra validation
          const additionalSafeguards = {
            extendedDebounce: true,
            reducedConstraintSensitivity: true,
            enhancedLogging: true
          };
          console.log('DEBUG [Movement]: Additional safeguards applied:', additionalSafeguards);
        }

        // Lock bounds updates temporarily
        boundsUpdateLockRef.current = true;
        setTimeout(() => {
          boundsUpdateLockRef.current = false;
        }, 2000); // 2 second lock

        const newParams = new URLSearchParams(searchParams);

        // Create initial bbox from bounds
        const userBbox = {
          west: bounds.west,
          south: bounds.south,
          east: bounds.east,
          north: bounds.north
        };

        // Simplified bounds handling - no smart extent constraints
        let finalBbox = userBbox;
        console.log('DEBUG [Bounds]: Using user bbox without smart extent constraints');

        const bboxString = `${finalBbox.west},${finalBbox.south},${finalBbox.east},${finalBbox.north}`;

        // Check if bounds have meaningfully changed (avoid micro-movements)
        const currentBbox = newParams.get('bbox');
        if (currentBbox === bboxString) {
          console.log('Bounds unchanged, skipping update');
          return;
        }

        // Only update if the change is significant enough
        if (currentBbox) {
          const [currentWest, currentSouth, currentEast, currentNorth] = currentBbox.split(',').map(Number);
          const deltaLat = Math.abs(finalBbox.north - currentNorth) + Math.abs(finalBbox.south - currentSouth);
          const deltaLon = Math.abs(finalBbox.east - currentEast) + Math.abs(finalBbox.west - currentWest);

          // Skip update if change is too small (less than 0.01 degrees - further increased threshold)
          if (deltaLat < 0.01 && deltaLon < 0.01) {
            console.log('Skipping micro-movement bounds update');
            return;
          }
        }

        console.log('DEBUG [Bounds]: Updating URL with new bounds:', bboxString);
        console.log('DEBUG [Bounds]: This will trigger a new search via searchParams change');
        lastBoundsUpdateRef.current = now;
        lastMapUpdateTimestampRef.current = now;

        // Set pending constraint movement flag if bbox was constrained
        if (finalBbox !== userBbox) {
          console.log('DEBUG [Movement]: Setting pending constraint movement flag');

          // RACE CONDITION FIX: Clear any existing search movement flag and set constraint flag with coordination
          pendingSearchMovementRef.current = false; // Clear conflicting flag
          pendingConstraintMovementRef.current = true;

          // Use consistent 4-second timeout and log the coordination
          const constraintTimeoutId = setTimeout(() => {
            console.log('DEBUG [Movement]: Clearing constraint movement flag after timeout');
            pendingConstraintMovementRef.current = false;
          }, 4000); // Consistent 4-second timeout

          // Store timeout ID for potential early clearing
          constraintTimeoutRef.current = constraintTimeoutId;
        }

        newParams.set('bbox', bboxString);

        // Clear location params when user manually moves map
        ['lat','lon','location','country_code','admin'].forEach(k => newParams.delete(k));

        setSearchParams(newParams);
        setMapBoundsRef(bounds);
        setHasUserMovedMap(true);
        setCurrentPage(1);
        setSearchLocationInfo(null);
        setSearchLocation(null);
      } else {
        console.log('DEBUG [Bounds]: Ignoring non-user-initiated bounds change');
      }
    }, 750); // Further increased debounce to 750ms for more stability
  }, [searchParams, setSearchParams]);

  // Initialize filters from URL parameters when component mounts
  useEffect(() => {
    console.log('DEBUG [Filters]: Initializing filters from URL parameters');
    const filtersFromUrl = {
      data_type: searchParams.get('data_type') || '',
      licensing: searchParams.get('licensing') || '',
      source: searchParams.get('source') || '',
      format: searchParams.get('format') || '',
      min_quality: searchParams.get('min_quality') || '',
      max_quality: searchParams.get('max_quality') || '',
      temporal_start: searchParams.get('temporal_start') || '',
      temporal_end: searchParams.get('temporal_end') || '',
      coverage_area: searchParams.get('coverage_area') || '',
      resolution: searchParams.get('resolution') || '',
      coordinate_system: searchParams.get('coordinate_system') || '',
      has_api: searchParams.get('has_api') === 'true',
      has_download: searchParams.get('has_download') === 'true',
      has_wms: searchParams.get('has_wms') === 'true',
      has_wfs: searchParams.get('has_wfs') === 'true',
      iso_compliant: searchParams.get('iso_compliant') === 'true',
      inspire_compliant: searchParams.get('inspire_compliant') === 'true',
      open_standards: searchParams.get('open_standards') === 'true'
    };

    console.log('DEBUG [Filters]: Setting filters from URL:', filtersFromUrl);
    setSelectedFilters(filtersFromUrl);
  }, []); // Only run once on mount

  // Cleanup debounce timer on unmount
  useEffect(() => {
    return () => {
      if (boundsDebounceRef.current) {
        clearTimeout(boundsDebounceRef.current);
      }
    };
  }, []);

  const performSearch = useCallback(async () => {
    console.log('DEBUG [Search]: performSearch triggered');
    console.log('DEBUG [Search]: Dependency values:', {
      searchParamsString: searchParams.toString(),
      selectedFilters: JSON.stringify(selectedFilters),
      itemsPerPage,
      currentPage,
      sortField,
      sortDirection,
      geographicScope
    });
    console.log('DEBUG [Search]: Current state:', {
      geographicScope,
      searchLocation: searchLocation?.display_name,
      hasUserMovedMap,
      timestamp: new Date().toISOString()
    });

    // ENHANCED MOVEMENT SOURCE ISOLATION: Track search start time for movement detection
    searchStartTimeRef.current = Date.now();

    setIsLoading(true);
    setError(null);

    try {
      const params = {};

      // Add search parameters
      const query = searchParams.get('q');
      const location = searchParams.get('location');
      const bbox = searchParams.get('bbox');
      const dataset = searchParams.get('dataset');

      console.log('DEBUG [Search]: URL parameters:', { query, location, bbox, dataset });

      if (query) params.q = query;
      if (location) params.location = location;
      if (bbox) params.bbox = bbox;
      if (dataset) params.dataset = dataset;

      // Add search strategy parameter
      const searchStrategy = searchParams.get('search_strategy');
      if (searchStrategy) params.search_strategy = searchStrategy;
      
      // Add filter parameters (use format names directly from database)
      Object.entries(selectedFilters).forEach(([key, value]) => {
        if (value !== '' && value !== false) {
          // Map frontend parameter names to API parameter names
          const paramName = key === 'format' ? 'file_format' :
                           key === 'access_method' ? 'access_method' : key;
          params[paramName] = value;
        }
      });

      // Add geographic scope filter
      if (geographicScope && geographicScope !== 'auto') {
        params.geographic_scope = geographicScope;
      }

      // Add pagination and sorting
      params.page_size = itemsPerPage;
      params.page = currentPage;
      if (sortField) {
        params.ordering = sortDirection === 'desc' ? `-${sortField}` : sortField;
      }
      
      console.log('Search params:', params);

      // Determine API endpoint based on mode
      const apiEndpoint = isBrowseMode() ? '/datasets/datasets/' : '/datasets/search/';
      console.log('DEBUG [Search]: Using API endpoint:', apiEndpoint, 'Browse mode:', isBrowseMode());

      const response = await apiClient.get(apiEndpoint, { params });
      
      setResults(response.data.results || []);
      setTotalCount(response.data.pagination?.total_results || response.data.total_count || response.data.count || 0);

      // Enhanced facets validation and debugging
      const rawFacets = response.data.facets;
      console.log('DEBUG [Search]: Setting facets from API response:', rawFacets);

      // Validate facets type and structure
      if (rawFacets && typeof rawFacets === 'object' && !Array.isArray(rawFacets)) {
        const facetKeys = Object.keys(rawFacets);
        console.log('DEBUG [Search]: Facet keys:', facetKeys);
        console.log('DEBUG [Search]: Facet counts:', {
          data_types: rawFacets.data_types?.length || 0,
          licensing: rawFacets.licensing?.length || 0,
          sources: rawFacets.sources?.length || 0,
          formats: rawFacets.formats?.length || 0,
          total_facet_keys: facetKeys.length
        });
        setFacets(rawFacets);
      } else {
        console.warn('DEBUG [Search]: Invalid facets data received:', {
          type: typeof rawFacets,
          isArray: Array.isArray(rawFacets),
          isNull: rawFacets === null,
          isUndefined: rawFacets === undefined,
          value: rawFacets
        });
        setFacets({});
      }

      // Handle hybrid search interpretation metadata
      if (response.data.search_interpretation) {
        console.log('DEBUG [Search]: Setting search interpretation:', response.data.search_interpretation);
        // Normalize the strategy field name (backend sends strategy_used, frontend expects strategy)
        const interpretation = {
          ...response.data.search_interpretation,
          strategy: response.data.search_interpretation.strategy_used || response.data.search_interpretation.strategy
        };
        setSearchInterpretation(interpretation);
        setCurrentSearchStrategy(interpretation.strategy || 'hybrid');
      } else {
        setSearchInterpretation(null);
        setCurrentSearchStrategy('hybrid');
      }

      // Handle alternative results
      if (response.data.alternative_results) {
        console.log('DEBUG [Search]: Setting alternative results:', response.data.alternative_results);
        setAlternativeResults(response.data.alternative_results);
      } else {
        setAlternativeResults(null);
      }

      // Handle global location context from search results or URL params
      if (response.data.query?.geocoded_location) {
        const locationInfo = response.data.query.geocoded_location;
        const formatted = formatLocationSuggestion(locationInfo);
        const locationData = {
          ...locationInfo,
          formatted,
          isGlobal: locationInfo.country_code && locationInfo.country_code !== HOME_COUNTRY_CODE
        };
        setSearchLocationInfo(locationData);

        // Handle disambiguation metadata
        if (locationInfo.disambiguation_needed && locationInfo.alternatives) {
          setDisambiguationAlternatives(locationInfo.alternatives);
          setShowDisambiguation(true);
        } else {
          setDisambiguationAlternatives([]);
          setShowDisambiguation(false);
        }
        // Also set searchLocation for map centering
        if (isValidCoordinates(locationInfo.lat, locationInfo.lon)) {
          setSearchLocation({
            lat: locationInfo.lat,
            lon: locationInfo.lon,
            display_name: locationInfo.display_name,
            buffer_km: locationInfo.buffer_km || 50,
            country_code: locationInfo.country_code,
            country_name: locationInfo.country_name,
            admin_hierarchy: locationInfo.admin_hierarchy,
            formatted: formatted,
            isGlobal: locationInfo.country_code && locationInfo.country_code !== HOME_COUNTRY_CODE
          });
        } else {
          console.warn('Invalid coordinates received:', { lat: locationInfo.lat, lon: locationInfo.lon });
          setSearchLocation(null);
        }
      } else {
        // Clear location info if no location in response
        setSearchLocationInfo(null);
        setDisambiguationAlternatives([]);
        setShowDisambiguation(false);
        setSearchLocation(null);
      }

      // Derive location info from URL parameters if backend doesn't provide it (fallback)
      if (!response.data.query?.geocoded_location) {
        // Derive location info from URL parameters if backend doesn't provide it
        const lat = searchParams.get('lat');
        const lon = searchParams.get('lon');
        const country_code = searchParams.get('country_code');
        const admin = searchParams.get('admin');
        
        // Safe JSON parsing with validation
        const parseAdminHierarchy = (adminString) => {
          if (!adminString || typeof adminString !== 'string') {
            return {};
          }
          
          try {
            // Validate JSON string length to prevent DoS attacks
            if (adminString.length > 1000) {
              console.warn('Admin hierarchy JSON too large, ignoring');
              return {};
            }
            
            const parsed = JSON.parse(adminString);
            
            // Validate that parsed result is a plain object
            if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
              console.warn('Invalid admin hierarchy format, expected object');
              return {};
            }
            
            // Sanitise object keys and values
            const sanitised = {};
            for (const [key, value] of Object.entries(parsed)) {
              // Only allow string keys and values, limit length
              if (typeof key === 'string' && key.length <= 100 && 
                  typeof value === 'string' && value.length <= 200) {
                sanitised[key] = value;
              }
            }
            
            return sanitised;
          } catch (error) {
            console.warn('Failed to parse admin hierarchy JSON:', error.message);
            return {};
          }
        };
        
        if (lat && lon) {
          const parsedLat = parseFloat(lat);
          const parsedLon = parseFloat(lon);

          // Ensure parsed coordinates are valid numbers
          if (isValidCoordinates(parsedLat, parsedLon)) {
            const locationInfo = {
              lat: parsedLat,
              lon: parsedLon,
              country_code: country_code,
              display_name: location || `${parsedLat}, ${parsedLon}`,
              admin_hierarchy: parseAdminHierarchy(admin)
            };
          const formatted = formatLocationSuggestion(locationInfo);
          const locationData = {
            ...locationInfo,
            formatted,
            isGlobal: country_code && country_code !== HOME_COUNTRY_CODE
          };
          setSearchLocationInfo(locationData);

          // Also set searchLocation for map centering
          setSearchLocation({
            lat: locationInfo.lat,
            lon: locationInfo.lon,
            display_name: locationInfo.display_name,
            buffer_km: 50, // Default buffer
            country_code: locationInfo.country_code,
            admin_hierarchy: locationInfo.admin_hierarchy,
            formatted: formatted,
            isGlobal: locationData.isGlobal
          });
          } else {
            // Invalid coordinates - just clear location info
            console.warn('Invalid coordinates from URL params:', { lat: parsedLat, lon: parsedLon });
            setSearchLocationInfo(null);
            setSearchLocation(null);
          }
        } else {
          setSearchLocationInfo(null);
        }
      }

      // Implement fallback search location for non-geographic queries
      let effectiveSearchLocation = searchLocation;
      if (!effectiveSearchLocation && searchParams.get('q')) {
        // For thematic searches without a specific location, use a global search approach
        // This disables proximity scoring but enables smart extent logic based on actual dataset bounds
        effectiveSearchLocation = null; // Let the smart extent calculation work purely on dataset bounds

        console.log('DEBUG [SmartExtent]: No location specified for thematic search, using dataset-driven bounds only');
      }

      // Clear geocoding errors on successful search
      setGeocodingError(null);

      // Convert results for map display with enhanced geographic data and scope classification
      const mapData = await Promise.all((response.data.results || []).map(async dataset => {
        const scope = await classifyDatasetGeographicScope(dataset);
        const proximityScore = effectiveSearchLocation ? await calculateProximityToSearchLocation(dataset, effectiveSearchLocation) : 0;

        return {
          id: dataset.id,
          title: dataset.title,
          data_type: dataset.data_type,
          licensing: dataset.licensing,
          source: dataset.source,
          source_url: dataset.source_url,
          formats_available: dataset.formats_available,
          last_updated: dataset.last_updated,
          quality_score: dataset.quality_score,
          geojson_footprint: dataset.geojson_footprint,
          coverage_area: dataset.coverage_area,
          country_code: dataset.country_code,
          // Enhanced with scope information for map styling
          geographic_scope: scope,
          proximity_score: proximityScore,
          is_global: scope === 'global' || scope === 'continental',
          is_relevant: scope !== 'global' && scope !== 'continental' // Used for visual prioritisation
        };
      }));

      // Calculate smart map extent based on relevant datasets using effective search location
      // Smart extent calculation removed - Geographic Focus now acts as filter only
      console.log('DEBUG [GeographicFocus]: Geographic scope active for filtering:', {
        scope: geographicScope,
        datasetCount: mapData.length,
        searchLocation: effectiveSearchLocation?.display_name
      });

      // Set pending search movement flag to prevent constraint validation on search-induced movements
      console.log('DEBUG [Movement]: Setting pending search movement flag');

      // RACE CONDITION FIX: Clear any existing constraint movement flag and set search flag with coordination
      if (constraintTimeoutRef.current) {
        clearTimeout(constraintTimeoutRef.current);
        constraintTimeoutRef.current = null;
      }
      pendingConstraintMovementRef.current = false; // Clear conflicting flag
      pendingSearchMovementRef.current = true;

      // Use consistent 4-second timeout and log the coordination
      const searchTimeoutId = setTimeout(() => {
        console.log('DEBUG [Movement]: Clearing search movement flag after timeout');
        pendingSearchMovementRef.current = false;
      }, 4000); // Consistent 4-second timeout

      // Store timeout ID for potential early clearing
      searchTimeoutRef.current = searchTimeoutId;

      setMapResults(mapData);
      
    } catch (err) {
      console.error('Search error:', err);
      
      // Handle different types of errors with structured error objects
      if (err.response?.status === 400 && err.response?.data?.error?.includes('geocoding')) {
        setGeocodingError({
          code: 'GEOCODING_ERROR',
          message: err.response.data.error,
          status: err.response.status
        });
        setError(null);
      } else if (err.response?.status === 429) {
        setError({
          code: 'RATE_LIMIT_ERROR',
          message: 'Search rate limit exceeded. Please wait a moment and try again.',
          status: err.response.status
        });
      } else if (err.code === 'NETWORK_ERROR' || !err.response) {
        setError({
          code: 'NETWORK_ERROR',
          message: 'Network connection error. Please check your internet connection.',
          status: null
        });
      } else {
        setError({
          code: 'SEARCH_ERROR',
          message: err.response?.data?.error || 'Failed to perform search. Please try again.',
          status: err.response?.status
        });
      }
    } finally {
      setIsLoading(false);
    }
  }, [searchParams, selectedFilters, itemsPerPage, currentPage, sortField, sortDirection, geographicScope]);

  // Debug performSearch dependencies (moved to inside performSearch for efficiency)

  // Get initial search parameters
  useEffect(() => {
    console.log('DEBUG [Search]: useEffect triggered for search params');
    const query = searchParams.get('q') || '';
    const location = searchParams.get('location') || '';
    const bbox = searchParams.get('bbox') || '';
    const dataset = searchParams.get('dataset');
    const view = searchParams.get('view');

    console.log('DEBUG [Search]: useEffect params check:', { query, location, bbox, dataset, view });

    // Handle view mode parameter
    if (view && ['cards', 'table', 'map'].includes(view)) {
      setViewMode(view);
    }

    // Handle dataset parameter - if present, switch to map view and highlight dataset
    if (dataset) {
      setViewMode('map');
      // Store dataset ID for highlighting on map
      // Note: The actual dataset highlighting will be handled in MapView component
    }

    setCurrentQuery(query);
    if (query || location || bbox || dataset || isBrowseMode()) {
      console.log('DEBUG [Search]: useEffect calling performSearch');
      performSearch();
    } else {
      console.log('DEBUG [Search]: useEffect skipping performSearch - no params');
    }
  }, [performSearch]);

  const handleNewSearch = (searchData) => {
    const newParams = new URLSearchParams();

    // Handle location vs query searches properly
    if (searchData.query) {
      if (searchData.isLocation) {
        // Route location queries to location parameter for proper geocoding
        newParams.set('location', searchData.query);
      } else {
        // Route regular queries to q parameter for text search
        newParams.set('q', searchData.query);
      }
    }

    setHasUserMovedMap(false);

    // Apply smart filters if present
    if (searchData.smartFilters) {
      setSelectedFilters(prev => ({ ...prev, ...searchData.smartFilters }));

      // Set relevant URL params for smart filters
      Object.entries(searchData.smartFilters).forEach(([key, value]) => {
        if (value !== '' && value !== false && value !== null && value !== undefined) {
          newParams.set(key, value);
        }
      });
    }

    // Optionally persist search_intent for analytics
    if (searchData.searchIntent) {
      newParams.set('search_intent', searchData.searchIntent);
    }

    setSearchParams(newParams);
  };

  // Wrapper for performSearch to handle SearchBar callback format
  const handlePerformSearch = (searchData) => {
    if (searchData && searchData.query) {
      // Handle the searchData object from SearchBar
      handleNewSearch(searchData);
    } else {
      // Direct function call
      performSearch();
    }
  };

  const handleDisambiguationLocationSelect = (alternativeLocation) => {
    // Update URL params to trigger a new search with the selected location
    const newParams = new URLSearchParams(searchParams);
    newParams.set('lat', alternativeLocation.lat.toString());
    newParams.set('lon', alternativeLocation.lon.toString());
    newParams.set('location', alternativeLocation.display_name);
    if (alternativeLocation.country_code) {
      newParams.set('country', alternativeLocation.country_code);
    }

    // Dismiss disambiguation
    setShowDisambiguation(false);
    setDisambiguationAlternatives([]);

    // Update URL to trigger new search
    setSearchParams(newParams);
  };

  const handleDisambiguationDismiss = () => {
    setShowDisambiguation(false);
  };

  const handleLocationSelect = (location) => {
    const newParams = new URLSearchParams(searchParams);

    setHasUserMovedMap(false);

    // Handle enhanced global location data
    if (location.formatted?.formattedName) {
      newParams.set('location', location.formatted.formattedName);
    } else if (location.display_name) {
      newParams.set('location', location.display_name);
    } else {
      // Only use coordinate fallback if lat/lon are valid numbers
      const safeLat = typeof location.lat === 'string' ? parseFloat(location.lat) : location.lat;
      const safeLon = typeof location.lon === 'string' ? parseFloat(location.lon) : location.lon;

      if (typeof safeLat === 'number' && typeof safeLon === 'number' &&
          !isNaN(safeLat) && !isNaN(safeLon)) {
        newParams.set('location', `${safeLat},${safeLon}`);
      } else {
        // If no valid coordinates, just use a fallback text
        newParams.set('location', 'Selected Location');
      }
    }

    // Set lat/lon and bbox query params for spatial filtering
    // Ensure lat/lon are numbers, convert strings if needed
    const safeLat = typeof location.lat === 'string' ? parseFloat(location.lat) : location.lat;
    const safeLon = typeof location.lon === 'string' ? parseFloat(location.lon) : location.lon;

    // Only set lat/lon params if they are valid numbers
    if (typeof safeLat === 'number' && !isNaN(safeLat)) {
      newParams.set('lat', safeLat);
    }
    if (typeof safeLon === 'number' && !isNaN(safeLon)) {
      newParams.set('lon', safeLon);
    }
    if (location.country_code) {
      newParams.set('country_code', location.country_code);
    }
    if (location.admin_hierarchy && Object.keys(location.admin_hierarchy).length > 0) {
      // Sanitise admin hierarchy before adding to URL params
      const sanitiseForUrl = (obj) => {
        const sanitised = {};
        for (const [key, value] of Object.entries(obj)) {
          // Only include string keys and values with reasonable limits
          if (typeof key === 'string' && key.length <= 100 && 
              typeof value === 'string' && value.length <= 200 &&
              !/[<>"'&]/.test(key) && !/[<>"'&]/.test(value)) {
            sanitised[key] = value;
          }
        }
        return sanitised;
      };
      
      const sanitisedHierarchy = sanitiseForUrl(location.admin_hierarchy);
      if (Object.keys(sanitisedHierarchy).length > 0) {
        try {
          newParams.set('admin', JSON.stringify(sanitisedHierarchy));
        } catch (error) {
          console.warn('Failed to stringify admin hierarchy for URL:', error.message);
          // Continue without admin hierarchy in URL
        }
      }
    }
    
    // Set bbox parameter for spatial filtering - either provided or computed
    if (location.bbox) {
      newParams.set('bbox', location.bbox.join(','));
    } else if (location.lat && location.lon) {
      // Handle string lat/lon values from providers
      const lat = typeof location.lat === 'string' ? parseFloat(location.lat) : location.lat;
      const lon = typeof location.lon === 'string' ? parseFloat(location.lon) : location.lon;
      
      if (!isNaN(lat) && !isNaN(lon) && isFinite(lat) && isFinite(lon)) {
        // Compute buffer bbox around the point for spatial filtering
        const bufferKm = location.buffer_km || 50; // Default 50km buffer
        const degreeBuffer = bufferKm / 111.0; // Rough conversion: 1 degree ≈ 111km
        
        const west = lon - degreeBuffer;
        const south = lat - degreeBuffer;
        const east = lon + degreeBuffer;
        const north = lat + degreeBuffer;
      
        newParams.set('bbox', `${west},${south},${east},${north}`);
      }
    }
    
    // Store enhanced location data for map updates and display with converted coordinates
    const lat = typeof location.lat === 'string' ? parseFloat(location.lat) : location.lat;
    const lon = typeof location.lon === 'string' ? parseFloat(location.lon) : location.lon;

    // Validate coordinates before setting location
    if (isValidCoordinates(lat, lon)) {
      const locationData = {
        lat: lat,
        lon: lon,
        display_name: location.display_name,
        buffer_km: location.buffer_km || 10,
        country_code: location.country_code,
        country_name: location.country_name,
        admin_hierarchy: location.admin_hierarchy,
        formatted: location.formatted,
        isGlobal: location.country_code && location.country_code !== HOME_COUNTRY_CODE
      };

      setSearchLocation(locationData);
      setSearchLocationInfo(locationData);
    } else {
      console.warn('Invalid coordinates in location suggestion:', { lat, lon });
      setSearchLocation(null);
      setSearchLocationInfo(null);
    }
    setSearchParams(newParams);
  };

  const handleFilterChange = (filterType, value) => {
    const newFilters = { ...selectedFilters, [filterType]: value };
    setSelectedFilters(newFilters);
    
    // Update URL with filters
    const newParams = new URLSearchParams(searchParams);
    Object.entries(newFilters).forEach(([key, val]) => {
      if (val && val !== '' && val !== false && val !== null && val !== undefined) {
        newParams.set(key, val);
      } else {
        newParams.delete(key);
      }
    });
    setSearchParams(newParams);
  };

  const clearFilters = () => {
    setSelectedFilters({
      data_type: '',
      licensing: '',
      source: '',
      format: '',
      min_quality: '',
      max_quality: '',
      temporal_start: '',
      temporal_end: '',
      coverage_area: '',
      resolution: '',
      coordinate_system: '',
      has_api: false,
      has_download: false,
      has_wms: false,
      has_wfs: false,
      iso_compliant: false,
      inspire_compliant: false,
      open_standards: false
    });
    
    setCurrentPage(1);
    
    // Keep only search query in URL
    const newParams = new URLSearchParams();
    const query = searchParams.get('q');
    if (query) newParams.set('q', query);
    setSearchParams(newParams);
  };

  // Handle sorting
  const handleSort = useCallback((field, direction) => {
    setSortField(field);
    setSortDirection(direction);
    setCurrentPage(1);
  }, []);

  // Handle pagination
  const handlePageChange = useCallback((page) => {
    setCurrentPage(page);
  }, []);

  const handleItemsPerPageChange = useCallback((items) => {
    setItemsPerPage(items);
    setCurrentPage(1);
  }, []);

  // Calculate total pages
  const totalPages = Math.ceil(totalCount / itemsPerPage);

  const handleDatasetClick = (dataset) => {
    navigate(`/dataset/${dataset.id}`);
  };

  const formatLastUpdated = (dateString) => {
    if (!dateString) return 'Unknown';
    try {
      return new Date(dateString).toLocaleDateString();
    } catch {
      return 'Unknown';
    }
  };

  // Check if there's an active search
  const hasActiveSearch = () => {
    const query = searchParams.get('q');
    const location = searchParams.get('location');
    const bbox = searchParams.get('bbox');
    const browse = searchParams.get('browse');

    // Check URL parameters
    if (query || location || bbox) return true;

    // If browse=all is set, treat it as an active "browse" operation
    if (browse === 'all') return true;

    // Check if any filters are selected
    return Object.values(selectedFilters).some(value =>
      value !== '' && value !== false
    );
  };

  // Check if we're in browse mode (no search query but should show all datasets)
  const isBrowseMode = () => {
    const query = searchParams.get('q');
    const location = searchParams.get('location');
    const browse = searchParams.get('browse');

    console.log('DEBUG [BrowseMode]: isBrowseMode check:', { query, location, browse });

    // Explicit browse mode
    if (browse === 'all') {
      console.log('DEBUG [BrowseMode]: Explicit browse=all detected');
      return true;
    }

    // If no search query or location, default to browse mode
    if (!query && !location) {
      console.log('DEBUG [BrowseMode]: No query/location, defaulting to browse');
      return true;
    }

    console.log('DEBUG [BrowseMode]: Not in browse mode');
    return false;
  };

  // Handle search from initial content
  const handleInitialSearch = (query, filters = {}) => {
    const newParams = new URLSearchParams();
    if (query) newParams.set('q', query);
    
    // Apply any filters passed from initial content
    Object.entries(filters).forEach(([key, value]) => {
      if (value) {
        newParams.set(key, value);
        setSelectedFilters(prev => ({ ...prev, [key]: value }));
      }
    });
    
    setSearchParams(newParams);
  };

  // Toggle between browse mode and search mode
  const toggleBrowseMode = () => {
    const newParams = new URLSearchParams();

    if (isBrowseMode()) {
      // Switch to search mode - clear browse parameter but keep filters
      Object.entries(selectedFilters).forEach(([key, value]) => {
        if (value && value !== '' && value !== false) {
          newParams.set(key, value);
        }
      });
      console.log('DEBUG [BrowseMode]: Switching to search mode');
    } else {
      // Switch to browse mode
      newParams.set('browse', 'all');
      // Keep existing filters
      Object.entries(selectedFilters).forEach(([key, value]) => {
        if (value && value !== '' && value !== false) {
          newParams.set(key, value);
        }
      });
      console.log('DEBUG [BrowseMode]: Switching to browse mode');
    }

    setSearchParams(newParams);
    setCurrentPage(1); // Reset pagination
  };

  const isActiveSearch = hasActiveSearch();
  const isBrowsing = isBrowseMode();

  // Derive search bounds from URL parameters
  const searchBounds = useMemo(() => {
    const bbox = searchParams.get('bbox');
    if (!bbox) return null;

    const parts = bbox.split(',').map(parseFloat);
    if (parts.length !== 4) return null;

    return {
      west: parts[0],
      south: parts[1],
      east: parts[2],
      north: parts[3]
    };
  }, [searchParams]);

  // Helper function to render empty state
  const renderEmptyState = () => {
    // Location not found error
    if (error?.type === 'LOCATION_NOT_FOUND') {
      return (
        <div className="text-center py-12">
          <div className="mb-4">
            <svg className="mx-auto h-16 w-16 text-red-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
              <line strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} x1="12" y1="12" x2="12" y2="12" />
            </svg>
          </div>
          <h3 className="heading-4 mb-2 text-red-700">Location not found</h3>
          <p className="text-muted mb-4">We couldn't find "{searchParams.get('location')}"</p>
          <div className="space-y-2">
            <p className="text-sm text-muted">Try:</p>
            <ul className="text-sm text-muted space-y-1">
              <li>• A different spelling or name</li>
              <li>• A nearby city or landmark</li>
              <li>• Country name for broader results</li>
            </ul>
          </div>
          <button 
            onClick={() => setSearchParams(new URLSearchParams())}
            className="mt-4 px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 transition-colors"
          >
            Clear search
          </button>
        </div>
      );
    }
    
    // No results for search query
    const hasSearchQuery = searchParams.get('q') || searchParams.get('location');
    if (hasSearchQuery) {
      return (
        <div className="text-center py-12">
          <div className="mb-4">
            <svg className="mx-auto h-16 w-16 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 13l6 6" />
            </svg>
          </div>
          <h3 className="heading-4 mb-2">No datasets found</h3>
          <p className="text-muted mb-4 max-w-md mx-auto">
            {searchParams.get('location') && searchParams.get('q') ? (
              <>No datasets matching "{searchParams.get('q')}" near {searchParams.get('location')}</>
            ) : searchParams.get('location') ? (
              <>No datasets found near {searchParams.get('location')}</>
            ) : (
              <>No datasets matching "{searchParams.get('q')}"</>
            )}
          </p>
          
          <div className="mb-6">
            <p className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">Suggestions:</p>
            <div className="max-w-sm mx-auto">
              <ul className="text-sm text-gray-600 dark:text-gray-400 text-left space-y-1">
                <li>• Try broader search terms</li>
                <li>• Remove some filters</li>
                <li>• Check spelling and try synonyms</li>
              </ul>
            </div>
          </div>
          
          <div className="flex flex-col sm:flex-row gap-3 justify-center mb-6">
            <button 
              onClick={() => setSearchParams(new URLSearchParams())}
              className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 transition-colors"
            >
              Browse all datasets
            </button>
            <button 
              onClick={() => setSelectedFilters({})}
              className="px-4 py-2 border border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-300 rounded hover:bg-gray-50 dark:hover:bg-gray-700 transition-colors"
            >
              Clear filters
            </button>
            <button 
              onClick={() => navigate('/discover')}
              className="px-4 py-2 border border-blue-300 text-blue-600 rounded hover:bg-blue-50 transition-colors"
            >
              Discover trending
            </button>
          </div>
          
          {/* Popular search suggestions */}
          <div className="max-w-lg mx-auto mb-4">
            <p className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">Try these popular searches:</p>
            <div className="flex flex-wrap gap-2 justify-center">
              {['UK boundaries', 'London elevation', 'satellite imagery', 'transport networks', 'global climate'].map((suggestion) => (
                <button
                  key={suggestion}
                  onClick={() => handleInitialSearch(suggestion)}
                  className="px-3 py-1 text-xs bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 rounded-full hover:bg-blue-100 dark:hover:bg-blue-800 hover:text-blue-700 dark:hover:text-blue-300 transition-colors"
                >
                  "{suggestion}"
                </button>
              ))}
            </div>
          </div>
          
          {/* Show suggestions for international searches */}
          {searchLocationInfo?.isGlobal && (
            <div className="max-w-md mx-auto mt-6 p-4 border border-blue-200 bg-blue-50 rounded-lg">
              <div className="text-sm text-blue-800">
                <p className="font-medium mb-2 flex items-center">
                  🌍 International search tips:
                </p>
                <ul className="text-left space-y-1">
                  <li>• Try searching for country names</li>
                  <li>• Look for datasets with "Global" coverage</li>
                  <li>• Check different data types (satellite, elevation, etc.)</li>
                </ul>
              </div>
            </div>
          )}
        </div>
      );
    }
    
    // No datasets with active filters (shouldn't reach here with new logic)
    return (
      <div className="text-center py-12">
        <div className="mb-4">
          <svg className="mx-auto h-16 w-16 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M20 13V6a2 2 0 00-2-2H6a2 2 0 00-2 2v7m16 0v5a2 2 0 01-2 2H6a2 2 0 01-2-2v-5m16 0h-2.586a1 1 0 00-.707.293l-2.414 2.414a1 1 0 01-.707.293h-3.172a1 1 0 01-.707-.293l-2.414-2.414A1 1 0 006.586 13H4" />
          </svg>
        </div>
        <h3 className="heading-4 mb-2">No datasets available</h3>
        <p className="text-muted mb-4">Try adjusting your search filters or browse popular datasets.</p>
        <button 
          onClick={() => {
            setSearchParams(new URLSearchParams());
            setSelectedFilters({});
          }}
          className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 transition-colors"
        >
          Browse all datasets
        </button>
      </div>
    );
  };

  return (
    <div className="min-h-screen pt-16" style={{ backgroundColor: 'var(--brand-bg)' }}>
      {/* Only show the sticky search bar when NOT actively searching and NOT browsing */}
      {!isActiveSearch && !isBrowsing && (
        <div className="sticky z-40" style={{ 
          top: '4rem', /* 64px - height of navbar */
          background: 'linear-gradient(135deg, var(--brand-bg) 0%, var(--brand-bg-elevated) 100%)',
          backdropFilter: 'blur(10px)'
        }}>
          <div className="max-w-7xl mx-auto px-3 sm:px-4 md:px-6 lg:px-8 py-3 sm:py-4">
            <SearchBar
              onSearch={handlePerformSearch}
              initialQuery={searchParams.get('q') || ''}
              placeholder="Search for geospatial datasets..."
              className="w-full search-bar-compact"
            />
          </div>
        </div>
      )}

      {/* Main Content */}
      {!isActiveSearch && !isBrowsing ? (
        <InitialSearchContent onSearchSelect={handleInitialSearch} />
      ) : (
        <div>
          {/* Search Header - only when actively searching */}
          <div className="brand-surface shadow-sm border-b" style={{ borderColor: 'rgba(232, 232, 232, 0.1)' }}>
            <div className="w-full px-3 sm:px-4 md:px-6 xl:px-12 py-4 sm:py-6">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center">
                  <button
                    onClick={() => {
                      setSearchParams(new URLSearchParams());
                      setSelectedFilters({});
                    }}
                    className="flex items-center text-brand-fg-muted hover:text-brand-fg transition-colors focus-brand mr-6"
                  >
                    <svg className="w-5 h-5 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
                    </svg>
                    Clear Search
                  </button>
                  <h1 className="text-xl font-semibold text-brand-fg">
                    {isBrowsing ? 'Browse All Datasets' : 'Search Results'}
                  </h1>
                </div>
                
                <div className="text-sm text-muted">
                  {totalCount.toLocaleString()} results
                </div>
              </div>
              
              <SearchBar
                onSearch={handleNewSearch}
                onLocationSelect={handleLocationSelect}
                className="w-full max-w-xs sm:max-w-md md:max-w-2xl lg:max-w-4xl"
                placeholder="Refine your search..."
              />

              {/* Search Interpretation Banner */}
              <div className="mt-4">
                <SearchInterpretationBanner
                  searchInterpretation={searchInterpretation}
                  onToggleStrategy={handleToggleStrategy}
                  currentStrategy={currentSearchStrategy}
                  isVisible={!isBrowsing && searchInterpretation !== null}
                />
              </div>
            </div>
          </div>

          <div className="w-full px-6 xl:px-12 py-8">
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">
          {/* Filters Sidebar */}
          <div className="lg:col-span-1">
            <FilterPanel
              facets={facets}
              selectedFilters={selectedFilters}
              onFilterChange={handleFilterChange}
              onClearFilters={clearFilters}
              loading={isLoading}
              className="sticky top-24"
            />
            {/* DEBUG: Show filter state */}
            {process.env.NODE_ENV === 'development' && (
              <div className="mt-4 p-3 bg-yellow-100 text-xs rounded">
                <div><strong>Selected Filters:</strong> {JSON.stringify(selectedFilters, null, 2)}</div>
                <div><strong>Facets Keys:</strong> {Object.keys(facets).join(', ')}</div>
                <div><strong>URL Params:</strong> {window.location.search}</div>
              </div>
            )}
          </div>

          {/* Main Content */}
          <div className="lg:col-span-3">
            {/* Search Summary & View Controls */}
            <div className="mb-6">
              {/* Global location context display */}
              {searchLocationInfo && (
                <div className="mb-4 p-4 bg-blue-50 border border-blue-200 rounded-lg">
                  <div className="flex items-start space-x-3">
                    <div className="text-blue-600 mt-0.5">
                      {searchLocationInfo.isGlobal ? '🌍' : '📍'}
                    </div>
                    <div className="flex-1">
                      <div className="flex items-center space-x-2 mb-1">
                        <h4 className="text-sm font-semibold text-blue-900">
                          Search Location: {searchLocationInfo.formatted?.formattedName || searchLocationInfo.display_name}
                        </h4>
                        {searchLocationInfo.country_code && (
                          <span className="text-sm">
                            {getCountryFlag(searchLocationInfo.country_code)}
                          </span>
                        )}
                      </div>
                      <div className="text-xs text-blue-700 space-x-4">
                        {searchLocationInfo.formatted?.coordinates && (
                          <span>📍 {searchLocationInfo.formatted.coordinates}</span>
                        )}
                        {searchLocationInfo.buffer_km && (
                          <span>📏 {searchLocationInfo.buffer_km}km radius</span>
                        )}
                        {searchLocationInfo.formatted?.provider && (
                          <span>🌐 {searchLocationInfo.formatted.provider}</span>
                        )}
                        {searchLocationInfo.isGlobal && (
                          <span className="text-green-700 font-medium">✨ Global search</span>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Location Disambiguation Component */}
                  <LocationDisambiguation
                    alternatives={disambiguationAlternatives}
                    currentLocation={searchLocationInfo}
                    onLocationSelect={handleDisambiguationLocationSelect}
                    onDismiss={handleDisambiguationDismiss}
                    show={showDisambiguation}
                  />
                </div>
              )}
              
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="heading-3 mb-2">
                    {isBrowsing ? `Browse All Datasets (${totalCount.toLocaleString()})` : `Search Results (${totalCount.toLocaleString()})`}
                  </h2>
                  {currentQuery && !isBrowsing && (
                    <p className="text-muted">
                      Showing results for "<strong className="text-gradient-brand">{currentQuery}</strong>"
                    </p>
                  )}
                  {isBrowsing && (
                    <div className="mt-2">
                      <p className="text-muted">
                        Browsing all available datasets
                      </p>
                      <div className="flex items-center space-x-2 mt-2">
                        <button
                          onClick={toggleBrowseMode}
                          className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-300 hover:bg-blue-200 dark:hover:bg-blue-800 transition-colors cursor-pointer focus-brand"
                          title="Click to switch to search mode"
                        >
                          📚 Browse Mode
                        </button>
                        <span className="text-xs text-muted">
                          Use filters to narrow down results
                        </span>
                      </div>
                    </div>
                  )}
                </div>
                
                {/* Enhanced View Mode Toggle */}
                <div className="flex items-center space-x-1 brand-surface rounded-lg p-1 shadow-sm border border-gray-200 dark:border-gray-700">
                  <button
                    onClick={() => setViewMode('cards')}
                    className={`px-4 py-2.5 rounded-md text-sm font-medium transition-all duration-200 focus-brand flex items-center ${
                      viewMode === 'cards'
                        ? 'bg-brand-accent-1 text-white shadow-md transform scale-105'
                        : 'text-muted hover:text-brand-fg hover:bg-gray-50 dark:hover:bg-gray-800'
                    }`}
                    title="Cards view"
                  >
                    <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z" />
                    </svg>
                    Cards
                  </button>
                  <button
                    onClick={() => setViewMode('table')}
                    className={`px-4 py-2.5 rounded-md text-sm font-medium transition-all duration-200 focus-brand flex items-center ${
                      viewMode === 'table'
                        ? 'bg-brand-accent-1 text-white shadow-md transform scale-105'
                        : 'text-muted hover:text-brand-fg hover:bg-gray-50 dark:hover:bg-gray-800'
                    }`}
                    title="Table view"
                  >
                    <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 10h18M3 14h18m-9-4v8m-7 0h14a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" />
                    </svg>
                    Table
                  </button>
                  <button
                    onClick={() => setViewMode('map')}
                    className={`px-4 py-2.5 rounded-md text-sm font-medium transition-all duration-200 focus-brand flex items-center relative ${
                      viewMode === 'map'
                        ? 'bg-green-600 text-white shadow-md transform scale-105 ring-2 ring-green-400 ring-opacity-50'
                        : 'text-muted hover:text-brand-fg hover:bg-green-50 dark:hover:bg-green-900/20 hover:border-green-300'
                    }`}
                    title="Map view - Explore datasets spatially"
                  >
                    <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 20l-5.447-2.724A1 1 0 013 16.382V5.618a1 1 0 011.447-.894L9 7m0 13l6-3m-6 3V7m6 10l4.553 2.276A1 1 0 0021 18.382V7.618a1 1 0 00-.553-.894L15 4m0 13V4m0 0L9 7" />
                    </svg>
                    Map
                    {/* Badge to highlight map view */}
                    {searchParams.get('dataset') && (
                      <span className="ml-1 w-2 h-2 bg-yellow-400 rounded-full animate-pulse" title="Dataset highlighted on map"></span>
                    )}
                  </button>
                </div>
              </div>
            </div>

            {/* Geocoding Error State */}
            {geocodingError && (
              <div className="brand-surface border-2 border-orange-500 rounded-lg p-4 mb-6">
                <div className="flex items-start">
                  <div className="text-orange-400 mr-3 mt-0.5">
                    <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
                      <path fillRule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clipRule="evenodd" />
                    </svg>
                  </div>
                  <div className="flex-1">
                    <div className="text-sm font-semibold text-orange-800 mb-2">
                      Location Search Issue
                    </div>
                    <p className="text-orange-700 text-sm mb-3">
                      {getGeocodingErrorMessage(geocodingError)}
                    </p>
                    <div className="text-xs text-orange-600">
                      💡 <strong>Tips:</strong> Try searching for a nearby major city, 
                      use coordinates (e.g., "51.5074, -0.1278"), or check spelling
                    </div>
                  </div>
                </div>
              </div>
            )}
            
            {/* General Error State */}
            {error && (
              <div className="brand-surface border-2 border-red-500 rounded-lg p-4 mb-6">
                <div className="flex">
                  <svg className="w-5 h-5 text-red-400 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                  <div>
                    <p className="text-red-300">{typeof error === 'string' ? error : error.message}</p>
                    {typeof error === 'object' && error.code && (
                      <p className="text-red-400 text-sm mt-1">Error Code: {error.code}</p>
                    )}
                  </div>
                </div>
              </div>
            )}

            {/* Loading State */}
            {isLoading && (
              <div className="text-center py-12">
                <div className="w-8 h-8 border-2 border-brand-accent-3 border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
                <p className="text-muted">{isBrowsing ? 'Loading all datasets...' : 'Searching datasets...'}</p>
              </div>
            )}

            {/* Results */}
            {!isLoading && !error && (
              <>
                {/* Map View */}
                {viewMode === 'map' && (
                  <div className="brand-surface rounded-lg shadow-sm mb-6 overflow-hidden">
                    {/* Geographic Scope and Map Controls */}
                    <div className="p-4 border-b" style={{ borderColor: 'rgba(232, 232, 232, 0.1)' }}>
                      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                        {/* Geographic Scope Selector */}
                        <div className="flex items-center space-x-3">
                          <label className="text-sm font-medium text-brand-fg">
                            Geographic Focus:
                          </label>
                          <div className="flex items-center space-x-1 brand-surface rounded-lg p-1">
                            {[
                              { value: 'auto', label: 'Smart', icon: '🎯', tooltip: 'Automatically prioritise relevant datasets' },
                              { value: 'local', label: 'Local', icon: '🏘️', tooltip: 'City and local area datasets' },
                              { value: 'regional', label: 'Regional', icon: '🗺️', tooltip: 'State and regional datasets' },
                              { value: 'national', label: 'National', icon: '🏛️', tooltip: 'Country-level datasets' },
                              { value: 'global', label: 'Global', icon: '🌍', tooltip: 'Worldwide datasets' }
                            ].map(({ value, label, icon, tooltip }) => (
                              <button
                                key={value}
                                onClick={() => {
                                  console.log('DEBUG [Scope]: User clicked scope button:', { from: geographicScope, to: value });
                                  console.log('DEBUG [Scope]: Button click timestamp:', new Date().toISOString());
                                  setGeographicScope(value);
                                }}
                                title={tooltip}
                                className={`px-2 py-1 rounded text-xs font-medium transition-colors focus-brand ${
                                  geographicScope === value
                                    ? 'bg-brand-accent-1 text-white shadow-sm'
                                    : 'text-muted hover:text-brand-fg hover:bg-brand-bg-elevated'
                                }`}
                              >
                                <span className="mr-1">{icon}</span>
                                {label}
                              </button>
                            ))}
                          </div>
                        </div>

                        {/* Map Controls */}
                        <div className="flex items-center space-x-2">
                          {/* Return to Search Location Button - only show when user has moved map and has search location */}
                          {hasUserMovedMap && searchLocation && (
                            <button
                              onClick={() => {
                                setHasUserMovedMap(false); // Reset map control to re-center on search location
                              }}
                              className="flex items-center px-3 py-1 text-xs border border-brand-accent-1 text-brand-accent-1 rounded hover:bg-brand-accent-1 hover:text-white transition-colors focus-brand"
                              title="Return to search location"
                            >
                              <svg className="w-3 h-3 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
                              </svg>
                              Return to Search
                            </button>
                          )}

                          {/* Global Datasets Toggle */}
                          <button
                            onClick={() => setShowGlobalDatasets(!showGlobalDatasets)}
                            className={`flex items-center px-3 py-1 text-xs rounded transition-colors focus-brand ${
                              showGlobalDatasets
                                ? 'bg-green-100 text-green-800 border border-green-200'
                                : 'bg-gray-100 text-gray-600 border border-gray-200'
                            }`}
                            title={showGlobalDatasets ? 'Hide global datasets' : 'Show global datasets'}
                          >
                            <span className="mr-1">🌍</span>
                            Global
                          </button>
                        </div>
                      </div>

                      {/* Geographic Focus Info */}
                      <div className="mt-3 text-xs text-muted">
                        <div className="flex items-center justify-between">
                          <span>
                            Geographic Focus: {geographicScope === 'auto' ? 'Smart' : geographicScope.charAt(0).toUpperCase() + geographicScope.slice(1)} filtering active
                          </span>
                          <span>
                            Showing {results.length} datasets
                          </span>
                        </div>
                      </div>
                    </div>

                    {/* Map View */}
                    <div className="relative">
                      <MapView
                        height="600px"
                        center={
                          searchLocation && !hasUserMovedMap && isValidCoordinates(searchLocation.lat, searchLocation.lon)
                            ? [searchLocation.lat, searchLocation.lon]
                            : [20, 0]
                        }
                        zoom={searchLocation && !hasUserMovedMap && isValidCoordinates(searchLocation.lat, searchLocation.lon) ? 10 : 2}
                        datasets={showGlobalDatasets ? mapResults : mapResults.filter(dataset => !dataset.is_global)}
                        enhancedDatasetStyling={true}
                        geographicScope={geographicScope}
                        onDatasetSelect={handleDatasetClick}
                        searchLocation={hasUserMovedMap ? null : searchLocation}
                        searchBounds={searchBounds}
                        onBoundsChange={handleMapBoundsChange}
                        fetchOnMove={false}
                        showBoundingBoxes={showBoundingBoxes}
                        showDatasetPoints={showDatasetPoints}
                        boundingBoxOpacity={boundingBoxOpacity}
                        style={mapTheme}
                        showThemeControl={true}
                        onThemeChange={handleThemeChange}
                      />

                      {/* Overlay Controls */}
                      <DatasetOverlayControls
                        className="absolute top-4 left-4 z-10 max-w-xs"
                        showBoundingBoxes={showBoundingBoxes}
                        showDatasetPoints={showDatasetPoints}
                        boundingBoxOpacity={boundingBoxOpacity}
                        onToggleBoundingBoxes={handleToggleBoundingBoxes}
                        onToggleDatasetPoints={handleToggleDatasetPoints}
                        onOpacityChange={handleOpacityChange}
                        dataTypeStats={dataTypeStats}
                      />
                    </div>
                  </div>
                )}

                {/* Table View */}
                {viewMode === 'table' && (
                  <DataTable
                    datasets={results}
                    onDatasetClick={handleDatasetClick}
                    loading={isLoading}
                    currentPage={currentPage}
                    totalPages={totalPages}
                    itemsPerPage={itemsPerPage}
                    onPageChange={handlePageChange}
                    onItemsPerPageChange={handleItemsPerPageChange}
                    onSort={handleSort}
                    sortField={sortField}
                    sortDirection={sortDirection}
                  />
                )}

                {/* Cards View */}
                {viewMode === 'cards' && (
                  <div className="space-y-4">
                    {results.map(dataset => (
                      <div
                        key={dataset.id}
                        className="card-hover rounded-lg p-6 cursor-pointer"
                        onClick={() => handleDatasetClick(dataset)}
                      >
                        <div className="flex items-start space-x-4">
                          <div className="flex-shrink-0">
                            <DatasetThumbnail
                              dataset={dataset}
                              size={80}
                              className="rounded-lg"
                            />
                          </div>
                          <div className="flex-1 min-w-0">
                            <div className="flex items-center space-x-2 mb-2">
                              <h3 className="heading-5 hover:text-brand-accent-2 transition-colors">
                                {dataset.title}
                              </h3>
                              <div className={`w-2 h-2 rounded-full ${
                                dataset.data_type === 'vector' ? 'bg-green-400' :
                                dataset.data_type === 'raster' ? 'bg-red-400' : 'bg-blue-400'
                              }`}></div>
                              <span className="text-xs text-muted uppercase font-medium">
                                {dataset.data_type}
                              </span>
                            </div>
                            
                            <p className="text-muted mb-3 line-clamp-2">
                              {dataset.description}
                            </p>
                            
                            <div className="flex flex-wrap items-center gap-4 text-sm text-muted">
                              <span className="flex items-center">
                                <svg className="w-4 h-4 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" />
                                </svg>
                                {dataset.source}
                                {dataset.country_code && dataset.country_code !== HOME_COUNTRY_CODE && (
                                  <span className="ml-1 text-xs">
                                    {getCountryFlag(dataset.country_code)}
                                  </span>
                                )}
                              </span>
                              
                              <span className="flex items-center">
                                <svg className="w-4 h-4 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" />
                                </svg>
                                {(() => {
                                  // Show pricing and access requirements prominently
                                  const pricing = getPricingDisplayName(dataset.pricing);
                                  const access = getAccessRequirementsDisplayName(dataset.access_requirements);
                                  const license = getLicensingDisplayName(dataset.licensing);

                                  return (
                                    <div className="flex flex-col gap-1">
                                      <div className="flex items-center gap-2">
                                        <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                                          dataset.pricing === 'free' ? 'bg-green-100 text-green-800' :
                                          dataset.pricing === 'paid' ? 'bg-red-100 text-red-800' :
                                          'bg-gray-100 text-gray-800'
                                        }`}>
                                          {pricing}
                                        </span>
                                        <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                                          dataset.access_requirements === 'none' ? 'bg-green-100 text-green-800' :
                                          dataset.access_requirements === 'registration' ? 'bg-yellow-100 text-yellow-800' :
                                          'bg-orange-100 text-orange-800'
                                        }`}>
                                          {access}
                                        </span>
                                      </div>
                                      <span className="text-xs text-gray-600">
                                        {license}
                                      </span>
                                    </div>
                                  );
                                })()}
                              </span>
                              
                              <span className="flex items-center">
                                <svg className="w-4 h-4 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                                </svg>
                                {formatLastUpdated(dataset.last_updated)}
                              </span>
                              
                              {dataset.quality_score && (
                                <span className="flex items-center">
                                  <svg className="w-4 h-4 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z" />
                                  </svg>
                                  {dataset.quality_score.toFixed(1)}
                                </span>
                              )}

                              {/* Access Methods */}
                              {(() => {
                                const methods = [];

                                // Check endpoints array for access methods
                                if (dataset.endpoints) {
                                  dataset.endpoints.forEach(endpoint => {
                                    if (endpoint.method && !methods.includes(endpoint.method.toUpperCase())) {
                                      methods.push(endpoint.method.toUpperCase());
                                    }
                                  });
                                }

                                // Fallback to direct fields
                                if (methods.length === 0) {
                                  if (dataset.api_endpoint) methods.push('API');
                                  if (dataset.download_url) methods.push('DOWNLOAD');
                                  if (dataset.wms_url) methods.push('WMS');
                                  if (dataset.wfs_url) methods.push('WFS');
                                }

                                const getMethodInfo = (method) => {
                                  const methodLower = method.toLowerCase();
                                  switch(methodLower) {
                                    case 'api':
                                      return {
                                        label: 'API',
                                        description: 'Programmatic access for developers',
                                        style: 'bg-green-500/20 text-green-300 border-green-500/30'
                                      };
                                    case 'download':
                                      return {
                                        label: 'Download',
                                        description: 'Direct file download',
                                        style: 'bg-purple-500/20 text-purple-300 border-purple-500/30'
                                      };
                                    case 'wms':
                                      return {
                                        label: 'Map Service',
                                        description: 'Web Map Service - view as map layers',
                                        style: 'bg-orange-500/20 text-orange-300 border-orange-500/30'
                                      };
                                    case 'wfs':
                                      return {
                                        label: 'Feature Service',
                                        description: 'Web Feature Service - download vector features',
                                        style: 'bg-orange-500/20 text-orange-300 border-orange-500/30'
                                      };
                                    case 'wcs':
                                      return {
                                        label: 'Coverage Service',
                                        description: 'Web Coverage Service - download raster data',
                                        style: 'bg-orange-500/20 text-orange-300 border-orange-500/30'
                                      };
                                    case 'wmts':
                                      return {
                                        label: 'Tile Service',
                                        description: 'Web Map Tile Service - fast map display',
                                        style: 'bg-orange-500/20 text-orange-300 border-orange-500/30'
                                      };
                                    case 'ogcapi':
                                      return {
                                        label: 'OGC API',
                                        description: 'Modern OGC API standard',
                                        style: 'bg-blue-500/20 text-blue-300 border-blue-500/30'
                                      };
                                    default:
                                      return {
                                        label: method,
                                        description: `${method} access method`,
                                        style: 'bg-blue-500/20 text-blue-300 border-blue-500/30'
                                      };
                                  }
                                };

                                return methods.length > 0 && (
                                  <span className="flex items-center gap-1">
                                    <svg className="w-4 h-4 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
                                    </svg>
                                    {methods.slice(0, 2).map(method => {
                                      const methodInfo = getMethodInfo(method);
                                      return (
                                        <span
                                          key={method}
                                          className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border ${methodInfo.style}`}
                                          title={methodInfo.description}
                                        >
                                          {methodInfo.label}
                                        </span>
                                      );
                                    })}
                                    {methods.length > 2 && (
                                      <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-gray-500/20 text-gray-300 border border-gray-500/30">
                                        +{methods.length - 2}
                                      </span>
                                    )}
                                  </span>
                                );
                              })()}

                              {/* Global dataset indicator */}
                              {dataset.coverage_area === 'global' && (
                                <span className="flex items-center text-blue-600">
                                  <span className="mr-1">🌍</span>
                                  Global Coverage
                                </span>
                              )}
                            </div>
                            
                            {/* Enhanced format display with international context */}
                            {dataset.formats_available && dataset.formats_available.length > 0 && (
                              <div className="mt-3">
                                <div className="flex flex-wrap gap-1">
                                  {dataset.formats_available.slice(0, 5).map(format => (
                                    <span key={format} className="px-2 py-1 text-xs rounded uppercase font-medium" style={{ backgroundColor: 'var(--brand-bg-elevated)', color: 'var(--brand-accent-3)' }}>
                                      {format}
                                    </span>
                                  ))}
                                  {dataset.formats_available.length > 5 && (
                                    <span className="px-2 py-1 text-xs rounded" style={{ backgroundColor: 'var(--brand-bg-elevated)', color: 'var(--brand-fg-muted)' }}>
                                      +{dataset.formats_available.length - 5} more
                                    </span>
                                  )}
                                  
                                  {/* International data source indicator */}
                                  {dataset.provider && dataset.provider !== 'local' && (
                                    <span className="px-2 py-1 text-xs rounded bg-green-100 text-green-800">
                                      {dataset.provider === 'OpenCage' ? '🌐 OpenCage' :
                                       dataset.provider === 'Nominatim' ? '🗺️ Nominatim' :
                                       `🌍 ${dataset.provider}`}
                                    </span>
                                  )}
                                </div>
                              </div>
                            )}
                          </div>

                          <div className="flex-shrink-0">
                            <div className="flex flex-col items-end space-y-2">
                              <button
                                className="btn-primary text-sm"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  navigate(`/dataset/${dataset.id}`);
                                }}
                              >
                                View Dataset
                              </button>
                              
                              {/* International dataset badge */}
                              {dataset.country_code && dataset.country_code !== HOME_COUNTRY_CODE && (
                                <div className="text-xs bg-blue-100 text-blue-800 px-2 py-1 rounded flex items-center">
                                  {getCountryFlag(dataset.country_code)}
                                  <span className="ml-1">International</span>
                                </div>
                              )}
                            </div>
                          </div>
                        </div>
                      </div>
                    ))}
                    
                    {/* Cards View Pagination */}
                    {totalPages > 1 && (
                      <div className="flex items-center justify-center space-x-2 pt-6">
                        <button
                          onClick={() => handlePageChange(currentPage - 1)}
                          disabled={currentPage === 1}
                          className="px-4 py-2 text-sm border rounded hover-lift disabled:opacity-50 disabled:cursor-not-allowed focus-brand"
                          style={{ borderColor: 'rgba(232, 232, 232, 0.2)', backgroundColor: 'var(--brand-bg-elevated)', color: 'var(--brand-fg)' }}
                        >
                          Previous
                        </button>
                        <span className="text-sm text-muted">
                          Page {currentPage} of {totalPages}
                        </span>
                        <button
                          onClick={() => handlePageChange(currentPage + 1)}
                          disabled={currentPage === totalPages}
                          className="px-4 py-2 text-sm border rounded hover-lift disabled:opacity-50 disabled:cursor-not-allowed focus-brand"
                          style={{ borderColor: 'rgba(232, 232, 232, 0.2)', backgroundColor: 'var(--brand-bg-elevated)', color: 'var(--brand-fg)' }}
                        >
                          Next
                        </button>
                      </div>
                    )}
                  </div>
                )}

                {/* Enhanced Empty State Handling */}
                {results.length === 0 && !isLoading && renderEmptyState()}

              </>
            )}
          </div>
        </div>
      </div>
        </div>
      )}

      {/* Toast Notifications */}
      <ToastManager toasts={toasts} removeToast={removeToast} />
    </div>
  );
};

export default SearchResults;
