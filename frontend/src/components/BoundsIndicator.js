import React from 'react';
import PropTypes from 'prop-types';

const BoundsIndicator = ({ bounds, visible = false, className = '' }) => {
  if (!visible || !bounds) {
    return null;
  }

  const formatCoordinate = (coord) => {
    return Math.abs(coord).toFixed(4) + '°' + (coord >= 0 ? '' : '');
  };

  const formatBounds = (bounds) => {
    return {
      north: formatCoordinate(bounds.north),
      south: formatCoordinate(bounds.south),
      east: formatCoordinate(bounds.east),
      west: formatCoordinate(bounds.west)
    };
  };

  const formattedBounds = formatBounds(bounds);

  return (
    <div className={`bounds-indicator ${className}`}>
      <div className="bg-white/90 backdrop-blur-sm border border-gray-200 rounded-lg shadow-lg p-3 text-xs">
        <div className="flex items-center justify-between mb-2">
          <span className="text-gray-600 font-medium">Map Bounds</span>
          <svg className="w-3 h-3 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
          </svg>
        </div>

        <div className="grid grid-cols-2 gap-2 text-gray-700">
          <div>
            <span className="text-gray-500">N:</span> {formattedBounds.north}
          </div>
          <div>
            <span className="text-gray-500">S:</span> {formattedBounds.south}
          </div>
          <div>
            <span className="text-gray-500">E:</span> {formattedBounds.east}
          </div>
          <div>
            <span className="text-gray-500">W:</span> {formattedBounds.west}
          </div>
        </div>

        <div className="mt-2 pt-2 border-t border-gray-200">
          <div className="text-gray-500 text-xs">
            Coverage: {Math.abs(bounds.east - bounds.west).toFixed(2)}° × {Math.abs(bounds.north - bounds.south).toFixed(2)}°
          </div>
        </div>
      </div>
    </div>
  );
};

BoundsIndicator.propTypes = {
  bounds: PropTypes.shape({
    north: PropTypes.number.isRequired,
    south: PropTypes.number.isRequired,
    east: PropTypes.number.isRequired,
    west: PropTypes.number.isRequired
  }),
  visible: PropTypes.bool,
  className: PropTypes.string
};

export default BoundsIndicator;