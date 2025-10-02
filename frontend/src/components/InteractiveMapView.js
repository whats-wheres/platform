import React, { useEffect, useRef, useState, useCallback, useMemo } from 'react';
import PropTypes from 'prop-types';
import maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import MapAttribution from './MapAttribution';
import StyleFlipperControl from 'maplibre-gl-style-flipper/index.js';
import OSDownloads from './OSDownloads';
import OSMDownloads from './OSMDownloads';
import PopularLayers from './PopularLayers';

// Import local style files
import libertyStyle from '../assets/styles/liberty.json';
import positronStyle from '../assets/styles/positron.json';
import brightStyle from '../assets/styles/bright.json';

const InteractiveMapView = ({
  center = [-2.0, 54.5], // UK default
  zoom = 6,
  height = '500px',
  onDatasetSelect,
  onBoundsChange,
  className = '',
  searchLocation = null,
  datasets = [],
  selectedFilters = {},
  style = 'openmaptiles',
  showBoundingBoxes = false,
  showDatasetPoints = true,
  boundingBoxOpacity = 0.3,
  showThemeControl = true,
  onThemeChange = null
}) => {
  const mapContainer = useRef(null);
  const map = useRef(null);
  const [mapLoaded, setMapLoaded] = useState(false);
  const [mapError, setMapError] = useState(null);
  const [currentStyle, setCurrentStyle] = useState(style);
  const [mapBounds, setMapBounds] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isMobile, setIsMobile] = useState(false);

  // Detect mobile screen size
  useEffect(() => {
    const checkMobile = () => {
      setIsMobile(window.innerWidth < 768);
    };

    checkMobile();
    window.addEventListener('resize', checkMobile);
    return () => window.removeEventListener('resize', checkMobile);
  }, []);

  // Available map styles for StyleFlipperControl (memoized to prevent unnecessary re-renders)
  const mapStyles = useMemo(() => ({
    "liberty": {
      code: "liberty",
      url: `data:application/json,${encodeURIComponent(JSON.stringify(libertyStyle))}`,
      image: "https://carto.com/help/images/building-maps/basemaps/positron_labels.png"
    },
    "positron": {
      code: "positron",
      url: `data:application/json,${encodeURIComponent(JSON.stringify(positronStyle))}`,
      image: "https://carto.com/help/images/building-maps/basemaps/positron_labels.png"
    },
    "bright": {
      code: "bright",
      url: `data:application/json,${encodeURIComponent(JSON.stringify(brightStyle))}`,
      image: "https://carto.com/help/images/building-maps/basemaps/voyager_labels.png"
    },
  }), []);

  // Handle bounds change callback
  const handleBoundsChange = useCallback(() => {
    if (map.current) {
      const bounds = map.current.getBounds();
      const boundsObj = {
        northEast: [bounds.getNorthEast().lng, bounds.getNorthEast().lat],
        southWest: [bounds.getSouthWest().lng, bounds.getSouthWest().lat]
      };
      setMapBounds(boundsObj);
      if (onBoundsChange) {
        onBoundsChange(boundsObj);
      }
    }
  }, [onBoundsChange]);

  // Handle dataset click
  const handleDatasetClick = useCallback((dataset) => {
    if (onDatasetSelect) {
      onDatasetSelect(dataset);
    }
  }, [onDatasetSelect]);

  // Handle style changes through StyleFlipperControl callback
  const handleStyleChange = useCallback((styleClass, styleCode) => {
    setCurrentStyle(styleCode);

    // Call parent callback if provided
    if (onThemeChange) {
      onThemeChange(styleCode);
    }

    if (process.env.NODE_ENV === 'development') {
      console.log('InteractiveMapView: Style changed to', styleCode, 'via StyleFlipperControl');
    }
  }, [onThemeChange]);

  // Initialize map
  useEffect(() => {
    if (map.current) return; // Initialize map only once

    try {
      setIsLoading(true);

      map.current = new maplibregl.Map({
        container: mapContainer.current,
        style: mapStyles["liberty"].url, // Default to liberty style
        center: center,
        zoom: zoom,
        attributionControl: false, // We'll add our own attribution
        workerClass: false // Disable Web Workers to avoid CSP issues
      });

      // Add navigation controls
      map.current.addControl(new maplibregl.NavigationControl(), 'top-right');
      map.current.addControl(new maplibregl.FullscreenControl(), 'top-right');
      map.current.addControl(new maplibregl.ScaleControl(), 'bottom-left');

      // Add geolocate control
      map.current.addControl(
        new maplibregl.GeolocateControl({
          positionOptions: {
            enableHighAccuracy: true
          },
          trackUserLocation: true,
          showUserHeading: true
        }),
        'top-right'
      );

      // Map load event
      map.current.on('load', () => {
        setMapLoaded(true);
        setMapError(null);
        setIsLoading(false);
        handleBoundsChange(); // Initial bounds

        // Add style flipper control after map has loaded
        if (showThemeControl) {
          const styleFlipperControl = new StyleFlipperControl(mapStyles, handleStyleChange);
          styleFlipperControl.setCurrentStyleCode("liberty");
          map.current.addControl(styleFlipperControl, 'bottom-right');
        }
      });

      // Map error event
      map.current.on('error', (e) => {
        console.error('Map error:', e);
        setMapError('Failed to load map');
        setIsLoading(false);
      });

      // Bounds change events
      map.current.on('moveend', handleBoundsChange);
      map.current.on('zoomend', handleBoundsChange);

      // Global click event for dataset interaction (fallback)
      map.current.on('click', (e) => {
        // Query rendered features at the click point
        const features = map.current.queryRenderedFeatures(e.point);
        if (features.length > 0) {
          const feature = features[0];
          if (feature.properties && feature.properties.dataset_id) {
            handleDatasetClick({
              id: feature.properties.dataset_id,
              title: feature.properties.title || 'Unknown Dataset',
              coordinates: [e.lngLat.lng, e.lngLat.lat]
            });
          }
        }
      });

    } catch (error) {
      console.error('Failed to initialize map:', error);
      setMapError('Failed to initialize map');
      setIsLoading(false);
    }

    // Cleanup function
    return () => {
      if (map.current) {
        map.current.remove();
        map.current = null;
      }
    };
  }, [center, zoom, handleBoundsChange, handleDatasetClick, mapStyles, showThemeControl, handleStyleChange]);

  // Update map center when searchLocation changes
  useEffect(() => {
    if (map.current && searchLocation && mapLoaded) {
      const { lat, lon, buffer_km = 10 } = searchLocation;
      if (lat && lon) {
        // Calculate appropriate zoom level based on buffer
        const zoomLevel = buffer_km > 50 ? 8 : buffer_km > 20 ? 10 : buffer_km > 5 ? 12 : 14;

        map.current.flyTo({
          center: [lon, lat],
          zoom: zoomLevel,
          essential: true
        });
      }
    }
  }, [searchLocation, mapLoaded]);

  // Color scheme for different data types
  const getDataTypeColor = useCallback((dataType) => {
    const colors = {
      'raster': '#e74c3c',      // Red for raster data
      'vector': '#3498db',      // Blue for vector data
      'tabular': '#2ecc71',     // Green for tabular data
      'point_cloud': '#9b59b6', // Purple for point cloud
      'mesh': '#f39c12',        // Orange for mesh
      'timeseries': '#1abc9c'   // Teal for time series
    };
    return colors[dataType] || '#34495e'; // Default grey
  }, []);

  // Simplify geometry for performance (basic implementation)
  const simplifyGeometry = useCallback((geometry, tolerance = 0.01) => {
    // For very complex polygons, use a simplified bounding box
    if (geometry.type === 'Polygon' && geometry.coordinates[0].length > 50) {
      // Calculate bounding box
      const coords = geometry.coordinates[0];
      let minLng = Infinity, minLat = Infinity, maxLng = -Infinity, maxLat = -Infinity;

      coords.forEach(([lng, lat]) => {
        minLng = Math.min(minLng, lng);
        minLat = Math.min(minLat, lat);
        maxLng = Math.max(maxLng, lng);
        maxLat = Math.max(maxLat, lat);
      });

      return {
        type: 'Polygon',
        coordinates: [[
          [minLng, minLat],
          [maxLng, minLat],
          [maxLng, maxLat],
          [minLng, maxLat],
          [minLng, minLat]
        ]]
      };
    }

    return geometry; // Return original for simple geometries
  }, []);

  // Create GeoJSON for bounding boxes with performance optimizations
  const createBoundingBoxGeoJSON = useCallback((datasets) => {
    const features = [];
    const maxFeatures = 1000; // Limit number of features for performance

    // Sort by area or importance and take top N
    const sortedDatasets = datasets
      .slice(0, maxFeatures) // Limit total number
      .sort((a, b) => {
        // Prioritize datasets with smaller, more precise geometries
        const aHasGeometry = a.geojson_footprint ? 1 : 0;
        const bHasGeometry = b.geojson_footprint ? 1 : 0;
        return bHasGeometry - aHasGeometry;
      });

    sortedDatasets.forEach(dataset => {
      if (dataset.geojson_footprint) {
        try {
          // Handle both Feature and FeatureCollection formats
          let geometry = null;

          if (dataset.geojson_footprint.type === 'Feature') {
            geometry = dataset.geojson_footprint.geometry;
          } else if (dataset.geojson_footprint.type === 'FeatureCollection' &&
                    dataset.geojson_footprint.features &&
                    dataset.geojson_footprint.features.length > 0) {
            geometry = dataset.geojson_footprint.features[0].geometry;
          } else if (dataset.geojson_footprint.geometry) {
            geometry = dataset.geojson_footprint.geometry;
          }

          if (geometry) {
            // Simplify complex geometries for performance
            const simplifiedGeometry = simplifyGeometry(geometry);

            features.push({
              type: 'Feature',
              id: dataset.id, // Add explicit feature ID for setFeatureState
              properties: {
                dataset_id: dataset.id,
                title: dataset.title,
                description: dataset.description || '',
                data_type: dataset.data_type || 'unknown',
                licensing: dataset.licensing || '',
                source: dataset.source || '',
                color: getDataTypeColor(dataset.data_type)
              },
              geometry: simplifiedGeometry
            });
          }
        } catch (error) {
          console.warn('Error processing dataset geometry:', dataset.id, error);
        }
      } else if (dataset.bbox && Array.isArray(dataset.bbox) && dataset.bbox.length === 4) {
        // Fallback to simple bounding box if no complex geometry
        const [west, south, east, north] = dataset.bbox;
        features.push({
          type: 'Feature',
          id: dataset.id, // Add explicit feature ID for setFeatureState
          properties: {
            dataset_id: dataset.id,
            title: dataset.title,
            description: dataset.description || '',
            data_type: dataset.data_type || 'unknown',
            licensing: dataset.licensing || '',
            source: dataset.source || '',
            color: getDataTypeColor(dataset.data_type)
          },
          geometry: {
            type: 'Polygon',
            coordinates: [[
              [west, south],
              [east, south],
              [east, north],
              [west, north],
              [west, south]
            ]]
          }
        });
      }
    });

    return {
      type: 'FeatureCollection',
      features: features
    };
  }, [getDataTypeColor, simplifyGeometry]);

  // Create GeoJSON for point markers with performance optimization
  const createPointMarkersGeoJSON = useCallback((datasets) => {
    const maxPoints = 2000; // Limit number of points for performance

    const features = datasets
      .filter(dataset => dataset.latitude && dataset.longitude)
      .slice(0, maxPoints) // Limit total number of points
      .map(dataset => ({
        type: 'Feature',
        properties: {
          dataset_id: dataset.id,
          title: dataset.title,
          description: dataset.description || '',
          data_type: dataset.data_type || 'unknown',
          color: getDataTypeColor(dataset.data_type)
        },
        geometry: {
          type: 'Point',
          coordinates: [parseFloat(dataset.longitude), parseFloat(dataset.latitude)]
        }
      }));

    return {
      type: 'FeatureCollection',
      features: features
    };
  }, [getDataTypeColor]);

  // Add or update datasets on map
  useEffect(() => {
    if (!map.current || !mapLoaded || !datasets || datasets.length === 0) {
      return;
    }

    try {
      // Handle bounding box overlays
      if (showBoundingBoxes) {
        const boundingBoxData = createBoundingBoxGeoJSON(datasets);

        if (map.current.getSource('dataset-bounding-boxes')) {
          map.current.getSource('dataset-bounding-boxes').setData(boundingBoxData);
        } else {
          map.current.addSource('dataset-bounding-boxes', {
            type: 'geojson',
            data: boundingBoxData
          });

          // Add fill layer for bounding boxes
          map.current.addLayer({
            id: 'dataset-bounding-boxes-fill',
            type: 'fill',
            source: 'dataset-bounding-boxes',
            paint: {
              'fill-color': ['get', 'color'],
              'fill-opacity': [
                'case',
                ['boolean', ['feature-state', 'hover'], false],
                Math.min(boundingBoxOpacity + 0.2, 1.0), // Increase opacity on hover
                boundingBoxOpacity
              ]
            }
          });

          // Add outline layer for bounding boxes
          map.current.addLayer({
            id: 'dataset-bounding-boxes-outline',
            type: 'line',
            source: 'dataset-bounding-boxes',
            paint: {
              'line-color': ['get', 'color'],
              'line-width': [
                'case',
                ['boolean', ['feature-state', 'hover'], false],
                3, // Thicker line on hover
                2
              ],
              'line-opacity': [
                'case',
                ['boolean', ['feature-state', 'hover'], false],
                1.0, // Full opacity on hover
                0.8
              ]
            }
          });

          // Add click handler for bounding boxes
          map.current.on('click', 'dataset-bounding-boxes-fill', (e) => {
            if (e.features.length > 0 && onDatasetSelect) {
              const feature = e.features[0];
              onDatasetSelect({
                id: feature.properties.dataset_id,
                title: feature.properties.title,
                coordinates: [e.lngLat.lng, e.lngLat.lat]
              });
            }
          });

          // Add hover state management for bounding boxes
          let hoveredFeatureId = null;

          map.current.on('mouseenter', 'dataset-bounding-boxes-fill', (e) => {
            map.current.getCanvas().style.cursor = 'pointer';

            if (e.features.length > 0) {
              if (hoveredFeatureId !== null) {
                map.current.setFeatureState(
                  { source: 'dataset-bounding-boxes', id: hoveredFeatureId },
                  { hover: false }
                );
              }
              hoveredFeatureId = e.features[0].id;
              map.current.setFeatureState(
                { source: 'dataset-bounding-boxes', id: hoveredFeatureId },
                { hover: true }
              );
            }
          });

          map.current.on('mouseleave', 'dataset-bounding-boxes-fill', () => {
            map.current.getCanvas().style.cursor = '';

            if (hoveredFeatureId !== null) {
              map.current.setFeatureState(
                { source: 'dataset-bounding-boxes', id: hoveredFeatureId },
                { hover: false }
              );
            }
            hoveredFeatureId = null;
          });
        }
      } else {
        // Remove bounding box layers if disabled
        if (map.current.getLayer('dataset-bounding-boxes-fill')) {
          map.current.removeLayer('dataset-bounding-boxes-fill');
        }
        if (map.current.getLayer('dataset-bounding-boxes-outline')) {
          map.current.removeLayer('dataset-bounding-boxes-outline');
        }
        if (map.current.getSource('dataset-bounding-boxes')) {
          map.current.removeSource('dataset-bounding-boxes');
        }
      }

      // Handle point markers
      if (showDatasetPoints) {
        const pointData = createPointMarkersGeoJSON(datasets);

        if (map.current.getSource('dataset-points')) {
          map.current.getSource('dataset-points').setData(pointData);
        } else {
          map.current.addSource('dataset-points', {
            type: 'geojson',
            data: pointData
          });

          // Add point layer
          map.current.addLayer({
            id: 'dataset-points-layer',
            type: 'circle',
            source: 'dataset-points',
            paint: {
              'circle-radius': [
                'case',
                ['boolean', ['feature-state', 'hover'], false],
                12, // Larger radius on hover
                8
              ],
              'circle-color': ['get', 'color'],
              'circle-stroke-color': [
                'case',
                ['boolean', ['feature-state', 'hover'], false],
                '#ffffff', // White stroke on hover
                '#ffffff'
              ],
              'circle-stroke-width': [
                'case',
                ['boolean', ['feature-state', 'hover'], false],
                3, // Thicker stroke on hover
                2
              ],
              'circle-opacity': [
                'case',
                ['boolean', ['feature-state', 'hover'], false],
                1.0, // Full opacity on hover
                0.8
              ]
            }
          });

          // Add dataset labels (only for points)
          map.current.addLayer({
            id: 'dataset-points-labels',
            type: 'symbol',
            source: 'dataset-points',
            layout: {
              'text-field': ['get', 'title'],
              'text-font': ['Open Sans Regular'],
              'text-offset': [0, 1.25],
              'text-anchor': 'top',
              'text-size': 12
            },
            paint: {
              'text-color': '#374151',
              'text-halo-color': '#ffffff',
              'text-halo-width': 2
            }
          });

          // Add click handler for points
          map.current.on('click', 'dataset-points-layer', (e) => {
            if (e.features.length > 0 && onDatasetSelect) {
              const feature = e.features[0];
              onDatasetSelect({
                id: feature.properties.dataset_id,
                title: feature.properties.title,
                coordinates: [e.lngLat.lng, e.lngLat.lat]
              });
            }
          });

          // Add hover state management for points
          let hoveredPointId = null;

          map.current.on('mouseenter', 'dataset-points-layer', (e) => {
            map.current.getCanvas().style.cursor = 'pointer';

            if (e.features.length > 0) {
              if (hoveredPointId !== null) {
                map.current.setFeatureState(
                  { source: 'dataset-points', id: hoveredPointId },
                  { hover: false }
                );
              }
              hoveredPointId = e.features[0].id;
              map.current.setFeatureState(
                { source: 'dataset-points', id: hoveredPointId },
                { hover: true }
              );
            }
          });

          map.current.on('mouseleave', 'dataset-points-layer', () => {
            map.current.getCanvas().style.cursor = '';

            if (hoveredPointId !== null) {
              map.current.setFeatureState(
                { source: 'dataset-points', id: hoveredPointId },
                { hover: false }
              );
            }
            hoveredPointId = null;
          });
        }
      } else {
        // Remove point layers if disabled
        if (map.current.getLayer('dataset-points-layer')) {
          map.current.removeLayer('dataset-points-layer');
        }
        if (map.current.getLayer('dataset-points-labels')) {
          map.current.removeLayer('dataset-points-labels');
        }
        if (map.current.getSource('dataset-points')) {
          map.current.removeSource('dataset-points');
        }
      }

    } catch (error) {
      console.error('Error updating map layers:', error);
    }
  }, [datasets, mapLoaded, showBoundingBoxes, showDatasetPoints, boundingBoxOpacity, createBoundingBoxGeoJSON, createPointMarkersGeoJSON, onDatasetSelect]);

  // Render error state
  if (mapError) {
    return (
      <div className={`relative bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 ${className}`} style={{ height }}>
        <div className="w-full h-full flex items-center justify-center">
          <div className="text-center p-8">
            <div className="text-4xl mb-4 text-red-500">⚠️</div>
            <h3 className="text-lg font-semibold text-red-700 dark:text-red-300 mb-2">
              Interactive Map Error
            </h3>
            <p className="text-red-600 dark:text-red-400 mb-4">
              {mapError}
            </p>
            <button
              onClick={() => window.location.reload()}
              className="px-4 py-2 bg-red-600 text-white rounded hover:bg-red-700 transition-colours"
            >
              Reload Page
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className={`relative ${className}`} style={{ height }}>
      {/* Map container */}
      <div ref={mapContainer} className="w-full h-full" />

      {/* Loading overlay */}
      {isLoading && (
        <div className="absolute inset-0 bg-gray-100 dark:bg-gray-800 flex items-center justify-center">
          <div className="text-center">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto mb-4"></div>
            <p className="text-gray-600 dark:text-gray-400">Loading interactive map...</p>
          </div>
        </div>
      )}


      {/* Dataset count and info panel */}
      {mapLoaded && (
        <div className={`absolute top-2 right-2 bg-white/90 dark:bg-gray-800/90 rounded shadow ${isMobile ? 'p-2 text-xs max-w-[120px]' : 'p-3 max-w-xs'}`}>
          <div className="space-y-2">
            {datasets && datasets.length > 0 && (
              <div className="text-sm">
                <span className="font-semibold text-gray-700 dark:text-gray-300">
                  {datasets.length} dataset{datasets.length !== 1 ? 's' : ''}
                </span>
                <p className="text-xs text-gray-500 dark:text-gray-400">
                  Click markers to view details
                </p>
              </div>
            )}

            {searchLocation && (
              <div className="text-xs text-gray-600 dark:text-gray-300 border-t pt-2">
                <p className="font-medium truncate">
                  {searchLocation.display_name || 'Custom location'}
                </p>
                <p className="text-gray-500 dark:text-gray-400">
                  {searchLocation.buffer_km || 10}km radius
                </p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Downloads and layers panel - Desktop only */}
      {mapLoaded && !isMobile && (
        <div className="absolute bottom-16 left-2 p-3 max-w-sm bg-white/90 dark:bg-gray-800/90 rounded shadow">
          <div className="space-y-3">
            <div>
              <h4 className="font-semibold text-gray-800 dark:text-gray-200 mb-2 text-sm">Downloads</h4>
              <div className="space-y-2">
                <OSDownloads
                  bounds={mapBounds}
                  searchResults={datasets}
                  selectedFilters={selectedFilters}
                  focusDataset={datasets.length === 1 ? datasets[0] : null}
                  isMobile={isMobile}
                />
                <OSMDownloads
                  bounds={mapBounds}
                  searchResults={datasets}
                  selectedFilters={selectedFilters}
                  isMobile={isMobile}
                />
              </div>
            </div>

            <div className="border-t pt-3">
              <PopularLayers
                onLayerAdd={(layer) => console.log('Layer add requested:', layer)}
                mapBounds={mapBounds}
                isMobile={false}
              />
            </div>
          </div>
        </div>
      )}

      {/* Attribution */}
      <div className="absolute bottom-0 right-0 p-2 bg-white/90 dark:bg-gray-800/90 rounded-tl">
        <MapAttribution />
      </div>
    </div>
  );
};

InteractiveMapView.propTypes = {
  center: PropTypes.array,
  zoom: PropTypes.number,
  height: PropTypes.string,
  onDatasetSelect: PropTypes.func,
  onBoundsChange: PropTypes.func,
  className: PropTypes.string,
  searchLocation: PropTypes.object,
  datasets: PropTypes.array,
  selectedFilters: PropTypes.object,
  style: PropTypes.oneOf(['openmaptiles', 'liberty', 'positron', 'bright', 'darkMatter', 'terrain', 'maptiler3d']),
  showBoundingBoxes: PropTypes.bool,
  showDatasetPoints: PropTypes.bool,
  boundingBoxOpacity: PropTypes.number,
  showThemeControl: PropTypes.bool,
  onThemeChange: PropTypes.func
};

export default InteractiveMapView;