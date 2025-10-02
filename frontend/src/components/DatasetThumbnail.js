import React, { useState, useCallback, useMemo } from 'react';
import PropTypes from 'prop-types';
import { MapIcon, GlobeAltIcon, DocumentIcon, CloudArrowDownIcon } from '@heroicons/react/24/outline';

/**
 * DatasetThumbnail Component
 *
 * Generates thumbnail previews for datasets using their service endpoints.
 * No data processing or storage - all thumbnails generated on-demand from source services.
 */
const DatasetThumbnail = ({
  dataset,
  size = 64,
  className = '',
  showFallback = true
}) => {
  const [imageError, setImageError] = useState(false);
  const [isLoading, setIsLoading] = useState(true);

  // Provider-specific thumbnail URL generation
  const generateThumbnailUrl = useCallback((dataset, size) => {
    // First check for custom preview images
    if (dataset.preview_thumbnail && size <= 80) {
      return dataset.preview_thumbnail;
    }
    if (dataset.preview_small && size <= 128) {
      return dataset.preview_small;
    }
    if (dataset.preview_medium && size <= 256) {
      return dataset.preview_medium;
    }

    // Fall back to largest available custom image if size is larger
    if (dataset.preview_medium) {
      return dataset.preview_medium;
    }
    if (dataset.preview_small) {
      return dataset.preview_small;
    }
    if (dataset.preview_thumbnail) {
      return dataset.preview_thumbnail;
    }

    // Get primary endpoint or first available endpoint for generated thumbnails
    const primaryEndpoint = dataset.endpoints?.find(e => e.is_primary) || dataset.endpoints?.[0];

    if (!primaryEndpoint) {
      return null;
    }

    // Provider-specific strategies
    const providerStrategies = {
      usgs: {
        wms: (endpoint, dataset, size) => {
          const bbox = dataset.bbox || [-180, -90, 180, 90];
          const params = new URLSearchParams({
            SERVICE: 'WMS',
            REQUEST: 'GetMap',
            LAYERS: endpoint.layer_name || 'default',
            BBOX: bbox.join(','),
            WIDTH: size,
            HEIGHT: size,
            FORMAT: 'image/png',
            SRS: 'EPSG:4326',
            TRANSPARENT: 'true'
          });
          return `${endpoint.url}?${params}`;
        },
        api: (endpoint, dataset) => {
          // USGS often provides browse graphics in metadata
          if (dataset.metadata?.browse_graphic) {
            return dataset.metadata.browse_graphic;
          }
          // Check for thumbnail in custom fields
          if (dataset.metadata?.custom_fields?.thumbnail) {
            return dataset.metadata.custom_fields.thumbnail;
          }
          return null;
        },
        download: (endpoint, dataset) => {
          // Some USGS downloads have associated browse images
          if (endpoint.url && endpoint.url.includes('browse')) {
            return endpoint.url;
          }
          return null;
        }
      },

      ordnance_survey: {
        wms: (endpoint, dataset, size) => {
          const bbox = dataset.bbox || [-8, 49, 2, 61]; // UK bounding box
          const apiKey = process.env.REACT_APP_OS_API_KEY;
          const params = new URLSearchParams({
            SERVICE: 'WMS',
            REQUEST: 'GetMap',
            LAYERS: endpoint.layer_name || 'Light',
            BBOX: bbox.join(','),
            WIDTH: size,
            HEIGHT: size,
            FORMAT: 'image/png',
            SRS: 'EPSG:4326',
            TRANSPARENT: 'true'
          });

          if (apiKey) {
            params.set('key', apiKey);
          }

          return `${endpoint.url}?${params}`;
        },
        wmts: (endpoint, dataset, size) => {
          const apiKey = process.env.REACT_APP_OS_API_KEY;
          // For WMTS, we'll use a tile from a middle zoom level
          const tileMatrix = '7'; // Good overview level
          const tileRow = '64';
          const tileCol = '64';

          const params = new URLSearchParams({
            SERVICE: 'WMTS',
            REQUEST: 'GetTile',
            LAYER: endpoint.layer_name || 'Light_3857',
            TILEMATRIX: tileMatrix,
            TILEROW: tileRow,
            TILECOL: tileCol,
            FORMAT: 'image/png',
            TILEMATRIXSET: 'EPSG:3857'
          });

          if (apiKey) {
            params.set('key', apiKey);
          }

          return `${endpoint.url}?${params}`;
        },
        wfs: (endpoint, dataset, size) => {
          // For vector services, we can't easily generate a visual preview
          // Return null to fall back to icon
          return null;
        }
      },

      // Generic strategies for other providers
      generic: {
        wms: (endpoint, dataset, size) => {
          const bbox = dataset.bbox || [-180, -90, 180, 90];
          const params = new URLSearchParams({
            SERVICE: 'WMS',
            REQUEST: 'GetMap',
            LAYERS: endpoint.layer_name || 'default',
            BBOX: bbox.join(','),
            WIDTH: size,
            HEIGHT: size,
            FORMAT: 'image/png',
            SRS: 'EPSG:4326',
            TRANSPARENT: 'true'
          });
          return `${endpoint.url}?${params}`;
        },
        wmts: (endpoint, dataset, size) => {
          // Generic WMTS tile request
          const tileMatrix = '5';
          const tileRow = '16';
          const tileCol = '16';

          const params = new URLSearchParams({
            SERVICE: 'WMTS',
            REQUEST: 'GetTile',
            LAYER: endpoint.layer_name,
            TILEMATRIX: tileMatrix,
            TILEROW: tileRow,
            TILECOL: tileCol,
            FORMAT: 'image/png'
          });
          return `${endpoint.url}?${params}`;
        }
      }
    };

    // Determine provider from data source or endpoint URL
    let provider = 'generic';
    if (dataset.data_source?.name) {
      const sourceName = dataset.data_source.name.toLowerCase();
      if (sourceName.includes('usgs')) {
        provider = 'usgs';
      } else if (sourceName.includes('ordnance') || sourceName.includes('os')) {
        provider = 'ordnance_survey';
      }
    }

    // Get strategy for provider and method
    const providerStrategy = providerStrategies[provider] || providerStrategies.generic;
    const methodStrategy = providerStrategy[primaryEndpoint.method];

    if (methodStrategy) {
      try {
        return methodStrategy(primaryEndpoint, dataset, size);
      } catch (error) {
        console.warn('Error generating thumbnail URL:', error);
        return null;
      }
    }

    return null;
  }, []);

  // Get fallback icon based on data type or endpoint method
  const getFallbackIcon = useCallback((dataset) => {
    const primaryEndpoint = dataset.endpoints?.find(e => e.is_primary) || dataset.endpoints?.[0];

    // Icon mapping
    const iconProps = { className: "w-8 h-8 text-slate-400" };

    if (primaryEndpoint) {
      switch (primaryEndpoint.method) {
        case 'wms':
        case 'wmts':
          return <MapIcon {...iconProps} />;
        case 'wfs':
          return <GlobeAltIcon {...iconProps} />;
        case 'api':
          return <DocumentIcon {...iconProps} />;
        case 'download':
          return <CloudArrowDownIcon {...iconProps} />;
        default:
          return <MapIcon {...iconProps} />;
      }
    }

    // Fallback to data type
    switch (dataset.data_type) {
      case 'raster':
        return <MapIcon {...iconProps} />;
      case 'vector':
        return <GlobeAltIcon {...iconProps} />;
      default:
        return <DocumentIcon {...iconProps} />;
    }
  }, []);

  // Generate thumbnail URL
  const thumbnailUrl = useMemo(() => {
    if (imageError || !dataset) return null;
    return generateThumbnailUrl(dataset, size);
  }, [dataset, size, imageError, generateThumbnailUrl]);

  // Handle image load success
  const handleImageLoad = useCallback(() => {
    setIsLoading(false);
  }, []);

  // Handle image load error
  const handleImageError = useCallback((e) => {
    console.warn('Thumbnail load failed for dataset:', dataset?.title, 'URL:', e.target.src);
    setImageError(true);
    setIsLoading(false);
  }, [dataset?.title]);

  return (
    <div
      className={`relative bg-slate-50 rounded overflow-hidden border border-slate-200 ${className}`}
      style={{ width: size, height: size }}
    >
      {thumbnailUrl && !imageError ? (
        <>
          <img
            src={thumbnailUrl}
            alt={`Preview of ${dataset.title}`}
            className="w-full h-full object-cover"
            loading="lazy"
            onLoad={handleImageLoad}
            onError={handleImageError}
          />
          {isLoading && (
            <div className="absolute inset-0 bg-slate-100 flex items-center justify-center">
              <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-slate-400"></div>
            </div>
          )}
        </>
      ) : showFallback ? (
        <div className="w-full h-full flex items-center justify-center bg-slate-50">
          {getFallbackIcon(dataset)}
        </div>
      ) : (
        <div className="w-full h-full bg-slate-100"></div>
      )}

      {/* Data type indicator */}
      {dataset.data_type && (
        <div className="absolute bottom-0 right-0">
          <div className={`w-3 h-3 rounded-tl ${
            dataset.data_type === 'vector' ? 'bg-green-400' :
            dataset.data_type === 'raster' ? 'bg-red-400' :
            dataset.data_type === 'timeseries' ? 'bg-amber-400' :
            dataset.data_type === 'point_cloud' ? 'bg-violet-400' :
            dataset.data_type === 'mesh' ? 'bg-orange-400' : 'bg-blue-400'
          }`}></div>
        </div>
      )}
    </div>
  );
};

DatasetThumbnail.propTypes = {
  dataset: PropTypes.shape({
    id: PropTypes.oneOfType([PropTypes.string, PropTypes.number]).isRequired,
    title: PropTypes.string.isRequired,
    data_type: PropTypes.string,
    bbox: PropTypes.arrayOf(PropTypes.number),
    preview_thumbnail: PropTypes.string,
    preview_small: PropTypes.string,
    preview_medium: PropTypes.string,
    endpoints: PropTypes.arrayOf(PropTypes.shape({
      method: PropTypes.string.isRequired,
      url: PropTypes.string.isRequired,
      layer_name: PropTypes.string,
      is_primary: PropTypes.bool
    })),
    data_source: PropTypes.shape({
      name: PropTypes.string
    }),
    metadata: PropTypes.object
  }).isRequired,
  size: PropTypes.number,
  className: PropTypes.string,
  showFallback: PropTypes.bool
};

export default DatasetThumbnail;