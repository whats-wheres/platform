import React, { useEffect, useRef, useState, useCallback, useMemo } from 'react';
import PropTypes from 'prop-types';
import maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import MapAttribution from './MapAttribution';
import MapLibreThemeControl from '../controls/MapLibreThemeControl';

// Import local style files
import libertyStyle from '../assets/styles/liberty.json';
import positronStyle from '../assets/styles/positron.json';
import brightStyle from '../assets/styles/bright.json';

const MapView = ({
  datasets = [],
  searchLocation = null,
  onDatasetsLoad = null,
  onDatasetSelect = null,
  onBoundsChange = null,
  onLoadingChange = null,
  isLoading = false,
  enhancedStyling = true,
  showLayerControls = true,
  fetchOnMove = true,
  searchBounds = null,
  className = '',
  height = '400px',
  style = 'liberty',
  center = [-2.0, 54.5], // UK default
  zoom = 6,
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
  const [currentTheme, setCurrentTheme] = useState(style);

  // Available map styles (memoized to prevent unnecessary re-renders)
  const styles = useMemo(() => ({
    liberty: libertyStyle,
    positron: positronStyle,
    bright: brightStyle
  }), []);

  // Handle bounds change callback
  const handleBoundsChange = useCallback(() => {
    if (map.current && onBoundsChange) {
      const bounds = map.current.getBounds();
      onBoundsChange({
        northEast: [bounds.getNorthEast().lng, bounds.getNorthEast().lat],
        southWest: [bounds.getSouthWest().lng, bounds.getSouthWest().lat]
      });
    }
  }, [onBoundsChange]);

  // Handle theme change
  const handleThemeChange = useCallback((newTheme) => {
    if (map.current && mapLoaded && styles[newTheme]) {
      try {
        map.current.setStyle(styles[newTheme]);
        setCurrentTheme(newTheme);

        // Call parent callback if provided
        if (onThemeChange) {
          onThemeChange(newTheme);
        }

        // Re-add data layers after style change
        map.current.once('styledata', () => {
          // Note: Dataset layers will be re-added by the useEffect that monitors datasets
          if (process.env.NODE_ENV === 'development') {
            console.log('MapView: Style changed to', newTheme);
          }
        });
      } catch (error) {
        console.error('Error changing map theme:', error);
      }
    }
  }, [mapLoaded, styles, onThemeChange]);

  // Initialize map
  useEffect(() => {
    if (map.current) return; // Initialize map only once

    try {
      // Signal loading start
      if (onLoadingChange) onLoadingChange(true);

      map.current = new maplibregl.Map({
        container: mapContainer.current,
        style: styles[currentTheme] || styles.liberty,
        center: center,
        zoom: zoom,
        attributionControl: false, // We'll add our own attribution
        workerClass: false // Disable Web Workers to avoid CSP issues
      });

      // Add navigation controls
      if (showLayerControls) {
        map.current.addControl(new maplibregl.NavigationControl(), 'top-right');
        map.current.addControl(new maplibregl.FullscreenControl(), 'top-right');
        map.current.addControl(new maplibregl.ScaleControl(), 'bottom-left');
      }

      // Add theme control
      if (showThemeControl) {
        const themeControl = new MapLibreThemeControl({
          styles: styles,
          initialTheme: currentTheme,
          onThemeChange: (themeKey, styleObject) => {
            handleThemeChange(themeKey);
          }
        });
        map.current.addControl(themeControl, 'bottom-right');
      }

      // Map load event
      map.current.on('load', () => {
        setMapLoaded(true);
        setMapError(null);
        if (onLoadingChange) onLoadingChange(false);
        if (onDatasetsLoad) onDatasetsLoad();
      });

      // Map error event
      map.current.on('error', (e) => {
        console.error('Map error:', e);
        setMapError('Failed to load map');
        if (onLoadingChange) onLoadingChange(false);
      });

      // Bounds change events
      if (fetchOnMove && onBoundsChange) {
        map.current.on('moveend', handleBoundsChange);
        map.current.on('zoomend', handleBoundsChange);
      }

    } catch (error) {
      console.error('Failed to initialize map:', error);
      setMapError('Failed to initialize map');
      if (onLoadingChange) onLoadingChange(false);
    }

    // Cleanup function
    return () => {
      if (map.current) {
        map.current.remove();
        map.current = null;
      }
    };
  }, [style, center, zoom, showLayerControls, fetchOnMove, onBoundsChange, onLoadingChange, onDatasetsLoad, handleBoundsChange, styles, currentTheme, showThemeControl, handleThemeChange]);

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

    // Development logging for validation
    if (process.env.NODE_ENV === 'development') {
      console.log('MapView: Rendering datasets', {
        total: datasets.length,
        withGeojson: datasets.filter(d => d.geojson_footprint).length,
        withBbox: datasets.filter(d => d.bbox).length,
        withCoords: datasets.filter(d => d.latitude && d.longitude).length,
        showBoundingBoxes,
        showDatasetPoints
      });
    }

    try {
      // Handle bounding box overlays
      if (showBoundingBoxes) {
        const boundingBoxData = createBoundingBoxGeoJSON(datasets);

        // Validation logging for development
        if (process.env.NODE_ENV === 'development') {
          console.log('MapView: Bounding box data', {
            featureCount: boundingBoxData.features.length,
            hasValidFeatures: boundingBoxData.features.every(f => f.geometry && f.properties)
          });
        }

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
      <div
        className={`relative bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 ${className}`}
        style={{ height }}
      >
        <div className="w-full h-full flex items-center justify-center">
          <div className="text-center p-8">
            <div className="text-4xl mb-4 text-red-500">⚠️</div>
            <h3 className="text-lg font-semibold text-red-700 dark:text-red-300 mb-2">
              Map Error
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
    <div
      className={`relative ${className}`}
      style={{ height }}
    >
      {/* Map container */}
      <div ref={mapContainer} className="w-full h-full" />

      {/* Loading overlay */}
      {(isLoading || !mapLoaded) && (
        <div className="absolute inset-0 bg-gray-100 dark:bg-gray-800 flex items-center justify-center">
          <div className="text-center">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto mb-4"></div>
            <p className="text-gray-600 dark:text-gray-400">Loading map...</p>
          </div>
        </div>
      )}


      {/* Attribution */}
      <div className="absolute bottom-0 right-0 p-2 bg-white/90 dark:bg-gray-800/90 rounded-tl">
        <MapAttribution />
      </div>

      {/* Dataset count indicator */}
      {datasets && datasets.length > 0 && mapLoaded && (
        <div className="absolute top-2 left-2 bg-white/90 dark:bg-gray-800/90 px-3 py-1 rounded shadow text-sm">
          <span className="text-gray-700 dark:text-gray-300">
            {datasets.length} dataset{datasets.length !== 1 ? 's' : ''}
          </span>
        </div>
      )}
    </div>
  );
};

MapView.propTypes = {
  datasets: PropTypes.array,
  searchLocation: PropTypes.object,
  onDatasetsLoad: PropTypes.func,
  onDatasetSelect: PropTypes.func,
  onBoundsChange: PropTypes.func,
  onLoadingChange: PropTypes.func,
  isLoading: PropTypes.bool,
  enhancedStyling: PropTypes.bool,
  showLayerControls: PropTypes.bool,
  fetchOnMove: PropTypes.bool,
  searchBounds: PropTypes.object,
  className: PropTypes.string,
  height: PropTypes.string,
  style: PropTypes.oneOf(['liberty', 'positron', 'bright']),
  center: PropTypes.array,
  zoom: PropTypes.number,
  showBoundingBoxes: PropTypes.bool,
  showDatasetPoints: PropTypes.bool,
  boundingBoxOpacity: PropTypes.number,
  showThemeControl: PropTypes.bool,
  onThemeChange: PropTypes.func
};

export default MapView;