import React, { useState } from 'react';
import PropTypes from 'prop-types';

/**
 * LocationDisambiguation component handles multiple location candidates
 * for ambiguous location searches like "Winchester"
 */
const LocationDisambiguation = ({
  alternatives,
  currentLocation,
  onLocationSelect,
  onDismiss,
  show = false
}) => {
  const [isExpanded, setIsExpanded] = useState(false);

  if (!show || !alternatives || alternatives.length === 0) {
    return null;
  }

  const handleLocationSelect = (location) => {
    if (onLocationSelect) {
      onLocationSelect(location);
    }
  };

  const getLocationTypeIcon = (placeType) => {
    switch (placeType?.toLowerCase()) {
      case 'city':
      case 'town':
        return '🏙️';
      case 'county':
      case 'state':
      case 'region':
        return '📍';
      case 'country':
        return '🏁';
      default:
        return '📍';
    }
  };

  const getCountryFlag = (countryCode) => {
    const flagMap = {
      'US': '🇺🇸', 'GB': '🇬🇧', 'GBR': '🇬🇧', 'FR': '🇫🇷',
      'DE': '🇩🇪', 'IT': '🇮🇹', 'ES': '🇪🇸', 'CA': '🇨🇦',
      'AU': '🇦🇺', 'IN': '🇮🇳', 'CN': '🇨🇳', 'JP': '🇯🇵'
    };
    return flagMap[countryCode?.toUpperCase()] || '🌍';
  };

  const formatPopulation = (population) => {
    if (!population || population === 0) return '';
    if (population >= 1000000) return `${(population / 1000000).toFixed(1)}M people`;
    if (population >= 1000) return `${(population / 1000).toFixed(0)}K people`;
    return `${population} people`;
  };

  const formatCoordinates = (lat, lon) => {
    return `${lat.toFixed(4)}°, ${lon.toFixed(4)}°`;
  };

  return (
    <div className="mt-3 p-4 bg-amber-50 border border-amber-200 rounded-lg">
      <div className="flex items-start justify-between">
        <div className="flex items-center">
          <div className="text-amber-600 mr-2">⚠️</div>
          <div className="flex-1">
            <h4 className="text-sm font-semibold text-amber-900 mb-1">
              Multiple locations found
            </h4>
            <p className="text-xs text-amber-700 mb-2">
              We found {alternatives.length + 1} locations with this name.
              Currently showing: <strong>{currentLocation?.country_name || 'Unknown'}</strong>
            </p>

            {!isExpanded ? (
              <button
                onClick={() => setIsExpanded(true)}
                className="text-xs text-amber-600 hover:text-amber-800 underline focus:outline-none focus:ring-2 focus:ring-amber-500 focus:ring-opacity-50 rounded"
              >
                Show {alternatives.length} other option{alternatives.length > 1 ? 's' : ''}
              </button>
            ) : (
              <div className="space-y-2">
                {alternatives.map((location, index) => (
                  <div
                    key={index}
                    className="flex items-center justify-between p-3 bg-white border border-amber-200 rounded hover:border-amber-300 transition-colors cursor-pointer group"
                    onClick={() => handleLocationSelect(location)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        handleLocationSelect(location);
                      }
                    }}
                  >
                    <div className="flex items-center space-x-3 flex-1">
                      <div className="text-lg">
                        {getLocationTypeIcon(location.place_type)}
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center space-x-2">
                          <h5 className="text-sm font-medium text-gray-900 truncate group-hover:text-amber-700">
                            {location.display_name}
                          </h5>
                          <span className="text-lg">
                            {getCountryFlag(location.country_code)}
                          </span>
                        </div>
                        <div className="text-xs text-gray-600 space-x-3">
                          <span>📍 {formatCoordinates(location.lat, location.lon)}</span>
                          {location.population > 0 && (
                            <span>👥 {formatPopulation(location.population)}</span>
                          )}
                          {location.place_type && (
                            <span>📍 {location.place_type.charAt(0).toUpperCase() + location.place_type.slice(1)}</span>
                          )}
                        </div>
                      </div>
                    </div>
                    <div className="ml-2 text-xs text-gray-400 opacity-0 group-hover:opacity-100 transition-opacity">
                      Click to use
                    </div>
                  </div>
                ))}

                <div className="flex justify-between items-center mt-3 pt-2 border-t border-amber-200">
                  <button
                    onClick={() => setIsExpanded(false)}
                    className="text-xs text-amber-600 hover:text-amber-800 underline focus:outline-none"
                  >
                    Hide alternatives
                  </button>
                  {onDismiss && (
                    <button
                      onClick={onDismiss}
                      className="text-xs text-gray-500 hover:text-gray-700 underline focus:outline-none"
                    >
                      Dismiss
                    </button>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>

        {!isExpanded && onDismiss && (
          <button
            onClick={onDismiss}
            className="text-amber-500 hover:text-amber-700 focus:outline-none ml-2"
            aria-label="Dismiss disambiguation"
          >
            ✕
          </button>
        )}
      </div>
    </div>
  );
};

LocationDisambiguation.propTypes = {
  alternatives: PropTypes.arrayOf(PropTypes.shape({
    lat: PropTypes.number.isRequired,
    lon: PropTypes.number.isRequired,
    display_name: PropTypes.string.isRequired,
    country_code: PropTypes.string,
    country_name: PropTypes.string,
    place_type: PropTypes.string,
    population: PropTypes.number,
    importance: PropTypes.number,
    confidence_score: PropTypes.number
  })),
  currentLocation: PropTypes.shape({
    display_name: PropTypes.string,
    country_code: PropTypes.string,
    country_name: PropTypes.string
  }),
  onLocationSelect: PropTypes.func,
  onDismiss: PropTypes.func,
  show: PropTypes.bool
};

export default LocationDisambiguation;