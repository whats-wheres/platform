import React, { useState } from 'react';
import PropTypes from 'prop-types';
import {
  EyeIcon,
  EyeSlashIcon,
  MapIcon,
  MapPinIcon,
  Squares2X2Icon,
  AdjustmentsHorizontalIcon,
  ChevronDownIcon,
  ChevronUpIcon
} from '@heroicons/react/24/outline';

const DatasetOverlayControls = ({
  showBoundingBoxes = false,
  showDatasetPoints = true,
  boundingBoxOpacity = 0.3,
  onToggleBoundingBoxes,
  onToggleDatasetPoints,
  onOpacityChange,
  dataTypeStats = {},
  className = ''
}) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);

  // Data type colour scheme (matches MapView components)
  const dataTypeColors = {
    'raster': '#e74c3c',      // Red for raster data
    'vector': '#3498db',      // Blue for vector data
    'tabular': '#2ecc71',     // Green for tabular data
    'point_cloud': '#9b59b6', // Purple for point cloud
    'mesh': '#f39c12',        // Orange for mesh
    'timeseries': '#1abc9c'   // Teal for time series
  };

  const handleOpacityChange = (event) => {
    const value = parseFloat(event.target.value);
    onOpacityChange(value);
  };

  const totalDatasets = Object.values(dataTypeStats).reduce((sum, count) => sum + count, 0);

  return (
    <div className={`bg-white/95 dark:bg-gray-800/95 backdrop-blur-sm rounded-lg shadow-lg border border-gray-200 dark:border-gray-700 ${className}`}>
      {/* Header with toggle */}
      <div
        className="flex items-center justify-between p-3 cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-700/50 transition-colors"
        onClick={() => setIsExpanded(!isExpanded)}
      >
        <div className="flex items-center space-x-2">
          <Squares2X2Icon className="w-5 h-5 text-gray-600 dark:text-gray-400" />
          <span className="font-medium text-gray-800 dark:text-gray-200">
            Dataset Layers
          </span>
          {totalDatasets > 0 && (
            <span className="bg-blue-100 dark:bg-blue-900 text-blue-800 dark:text-blue-300 text-xs px-2 py-1 rounded-full">
              {totalDatasets}
            </span>
          )}
        </div>
        {isExpanded ? (
          <ChevronUpIcon className="w-4 h-4 text-gray-500" />
        ) : (
          <ChevronDownIcon className="w-4 h-4 text-gray-500" />
        )}
      </div>

      {/* Expanded content */}
      {isExpanded && (
        <div className="border-t border-gray-200 dark:border-gray-700">
          {/* Layer toggles */}
          <div className="p-3 space-y-3">
            {/* Bounding boxes toggle */}
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-3">
                <button
                  onClick={onToggleBoundingBoxes}
                  className={`flex items-center justify-center w-8 h-8 rounded transition-colors ${
                    showBoundingBoxes
                      ? 'bg-blue-100 dark:bg-blue-900 text-blue-600 dark:text-blue-400'
                      : 'bg-gray-100 dark:bg-gray-700 text-gray-400 dark:text-gray-500'
                  }`}
                  title={showBoundingBoxes ? 'Hide bounding boxes' : 'Show bounding boxes'}
                >
                  {showBoundingBoxes ? (
                    <EyeIcon className="w-4 h-4" />
                  ) : (
                    <EyeSlashIcon className="w-4 h-4" />
                  )}
                </button>
                <div className="flex items-center space-x-2">
                  <MapIcon className="w-4 h-4 text-gray-500" />
                  <span className="text-sm text-gray-700 dark:text-gray-300">
                    Coverage Areas
                  </span>
                </div>
              </div>
            </div>

            {/* Dataset points toggle */}
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-3">
                <button
                  onClick={onToggleDatasetPoints}
                  className={`flex items-center justify-center w-8 h-8 rounded transition-colors ${
                    showDatasetPoints
                      ? 'bg-blue-100 dark:bg-blue-900 text-blue-600 dark:text-blue-400'
                      : 'bg-gray-100 dark:bg-gray-700 text-gray-400 dark:text-gray-500'
                  }`}
                  title={showDatasetPoints ? 'Hide dataset points' : 'Show dataset points'}
                >
                  {showDatasetPoints ? (
                    <EyeIcon className="w-4 h-4" />
                  ) : (
                    <EyeSlashIcon className="w-4 h-4" />
                  )}
                </button>
                <div className="flex items-center space-x-2">
                  <MapPinIcon className="w-4 h-4 text-gray-500" />
                  <span className="text-sm text-gray-700 dark:text-gray-300">
                    Dataset Points
                  </span>
                </div>
              </div>
            </div>

            {/* Advanced controls toggle */}
            <button
              onClick={() => setShowAdvanced(!showAdvanced)}
              className="flex items-center space-x-2 text-sm text-gray-600 dark:text-gray-400 hover:text-gray-800 dark:hover:text-gray-200 transition-colors"
            >
              <AdjustmentsHorizontalIcon className="w-4 h-4" />
              <span>Advanced Controls</span>
              {showAdvanced ? (
                <ChevronUpIcon className="w-3 h-3" />
              ) : (
                <ChevronDownIcon className="w-3 h-3" />
              )}
            </button>

            {/* Advanced controls */}
            {showAdvanced && showBoundingBoxes && (
              <div className="bg-gray-50 dark:bg-gray-700/50 rounded-lg p-3 space-y-3">
                {/* Opacity control */}
                <div>
                  <label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-2">
                    Overlay Opacity: {Math.round(boundingBoxOpacity * 100)}%
                  </label>
                  <input
                    type="range"
                    min="0.1"
                    max="1"
                    step="0.1"
                    value={boundingBoxOpacity}
                    onChange={handleOpacityChange}
                    className="w-full h-2 bg-gray-200 dark:bg-gray-600 rounded-lg appearance-none cursor-pointer"
                  />
                </div>
              </div>
            )}
          </div>

          {/* Data type legend */}
          {Object.keys(dataTypeStats).length > 0 && (
            <div className="border-t border-gray-200 dark:border-gray-700 p-3">
              <h4 className="text-xs font-medium text-gray-700 dark:text-gray-300 mb-2">
                Data Types
              </h4>
              <div className="space-y-1">
                {Object.entries(dataTypeStats)
                  .sort(([,a], [,b]) => b - a) // Sort by count descending
                  .map(([dataType, count]) => (
                    <div key={dataType} className="flex items-center justify-between text-xs">
                      <div className="flex items-center space-x-2">
                        <div
                          className="w-3 h-3 rounded-sm border border-gray-300 dark:border-gray-600"
                          style={{ backgroundColor: dataTypeColors[dataType] || '#34495e' }}
                        />
                        <span className="text-gray-600 dark:text-gray-400 capitalize">
                          {dataType.replace('_', ' ')}
                        </span>
                      </div>
                      <span className="text-gray-500 dark:text-gray-500 font-medium">
                        {count}
                      </span>
                    </div>
                  ))}
              </div>
            </div>
          )}

          {/* Usage hint */}
          <div className="border-t border-gray-200 dark:border-gray-700 p-3 bg-blue-50 dark:bg-blue-900/20">
            <p className="text-xs text-blue-600 dark:text-blue-400">
              💡 Click on coverage areas or points to view dataset details
            </p>
            {/* Debug info for development */}
            {process.env.NODE_ENV === 'development' && Object.keys(dataTypeStats).length > 0 && (
              <div className="mt-2 pt-2 border-t border-blue-200 dark:border-blue-800">
                <p className="text-xs text-blue-500 dark:text-blue-500 font-mono">
                  Debug: {Object.values(dataTypeStats).reduce((sum, count) => sum + count, 0)} datasets,
                  {Object.keys(dataTypeStats).length} types
                </p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

DatasetOverlayControls.propTypes = {
  showBoundingBoxes: PropTypes.bool,
  showDatasetPoints: PropTypes.bool,
  boundingBoxOpacity: PropTypes.number,
  onToggleBoundingBoxes: PropTypes.func.isRequired,
  onToggleDatasetPoints: PropTypes.func.isRequired,
  onOpacityChange: PropTypes.func.isRequired,
  dataTypeStats: PropTypes.object,
  className: PropTypes.string
};

export default DatasetOverlayControls;