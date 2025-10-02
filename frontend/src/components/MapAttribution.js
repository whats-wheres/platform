import React from 'react';
import PropTypes from 'prop-types';

const MapAttribution = ({ className = '' }) => {
  return (
    <div className={`text-xs text-gray-600 dark:text-gray-400 ${className}`}>
      <a
        href="https://openfreemap.org"
        target="_blank"
        rel="noopener noreferrer"
        className="hover:text-blue-600 dark:hover:text-blue-400 underline"
      >
        OpenFreeMap
      </a>
      {' '}
      <a
        href="https://www.openmaptiles.org/"
        target="_blank"
        rel="noopener noreferrer"
        className="hover:text-blue-600 dark:hover:text-blue-400 underline"
      >
        © OpenMapTiles
      </a>
      {' '}
      Data from{' '}
      <a
        href="https://www.openstreetmap.org/copyright"
        target="_blank"
        rel="noopener noreferrer"
        className="hover:text-blue-600 dark:hover:text-blue-400 underline"
      >
        OpenStreetMap
      </a>
    </div>
  );
};

MapAttribution.propTypes = {
  className: PropTypes.string
};

export default MapAttribution;