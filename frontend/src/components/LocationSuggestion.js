import React from 'react';
import { formatLocationSuggestion, formatCoordinates } from '../utils/locationUtils';

/**
 * LocationSuggestion component for displaying location suggestions with global context
 */
const LocationSuggestion = ({ 
  location, 
  formatted: providedFormatted,
  isSelected = false, 
  onClick,
  className = '',
  id
}) => {
  if (!location) return null;
  
  const formatted = providedFormatted || formatLocationSuggestion(location);
  if (!formatted) return null;

  // Determine confidence color based on score
  const getConfidenceColor = (confidence) => {
    if (confidence >= 0.8) return 'text-green-600';
    if (confidence >= 0.6) return 'text-yellow-600'; 
    return 'text-red-600';
  };

  // Get feature type icon
  const getLocationIcon = (locationType) => {
    const iconMap = {
      'city': '🏙️',
      'town': '🏘️',
      'village': '🏡',
      'hamlet': '🏠',
      'suburb': '🏘️',
      'neighbourhood': '🏘️',
      'quarter': '🏘️',
      'district': '🏛️',
      'county': '🗺️',
      'province': '🗺️',
      'state': '🗺️',
      'region': '🗺️',
      'country': '🌍',
      'continent': '🌍',
      'mountain': '⛰️',
      'peak': '🏔️',
      'hill': '🏔️',
      'valley': '🏔️',
      'lake': '🏞️',
      'river': '🏞️',
      'stream': '🏞️',
      'sea': '🌊',
      'ocean': '🌊',
      'bay': '🏖️',
      'beach': '🏖️',
      'island': '🏝️',
      'forest': '🌲',
      'park': '🌳',
      'airport': '✈️',
      'station': '🚂',
      'bridge': '🌉',
      'building': '🏢',
      'address': '📍',
      'postcode': '📮',
      'place': '📍',
      'poi': '🎯'
    };
    
    return iconMap[locationType] || '📍';
  };

  // Get provider badge style with normalization
  const getProviderBadge = (provider) => {
    // Normalize provider name to canonical value
    const normalizeProvider = (providerName) => {
      if (!providerName) return '';
      
      const normalized = providerName.toLowerCase().trim();
      
      // Map aliases to canonical names
      const aliases = {
        'opencage': 'OpenCage',
        'open_cage': 'OpenCage', 
        'opencagedata': 'OpenCage',
        'nominatim': 'Nominatim',
        'osm': 'Nominatim',
        'openstreetmap': 'Nominatim',
        'local_gazetteer': 'local_gazetteer',
        'local': 'local_gazetteer',
        'gazetteer': 'local_gazetteer',
        'global': 'Global',
        'worldwide': 'Global',
        'international': 'Global'
      };
      
      return aliases[normalized] || providerName;
    };
    
    const canonicalProvider = normalizeProvider(provider);
    
    const badges = {
      'OpenCage': { color: 'bg-blue-100 text-blue-800', icon: '🌐' },
      'Nominatim': { color: 'bg-green-100 text-green-800', icon: '🗺️' },
      'local_gazetteer': { color: 'bg-purple-100 text-purple-800', icon: '📚' },
      'Global': { color: 'bg-indigo-100 text-indigo-800', icon: '🌍' }
    };
    
    return badges[canonicalProvider] || { color: 'bg-gray-100 text-gray-800', icon: '📍' };
  };

  const providerBadge = formatted.provider ? getProviderBadge(formatted.provider) : null;
  const locationIcon = getLocationIcon(formatted.locationType);
  const coordinatesText = formatted.coordinates || 
    (location.lat !== null && location.lat !== undefined && 
     location.lon !== null && location.lon !== undefined ? 
     formatCoordinates(location.lat, location.lon) : null);

  return (
    <div
      id={id}
      onClick={onClick}
      className={`
        px-4 py-3 cursor-pointer flex items-start space-x-3 
        border-b border-slate-100 last:border-b-0 min-h-[60px] 
        transition-colors duration-150
        ${isSelected 
          ? 'bg-blue-50 border-blue-200' 
          : 'hover:bg-slate-50'
        }
        ${className}
      `}
      role="option"
      aria-selected={isSelected}
      tabIndex={-1}
    >
      {/* Location icon */}
      <div className="flex-shrink-0 mt-0.5">
        <span className="text-lg" title={`${formatted.locationType} in ${formatted.countryName}`}>
          {locationIcon}
        </span>
      </div>

      {/* Main content */}
      <div className="flex-1 min-w-0">
        {/* Primary location name with country flag */}
        <div className="flex items-center space-x-2 mb-1">
          <div className="text-sm font-medium text-slate-900 truncate">
            {formatted.primaryName}
          </div>
          {formatted.countryFlag && (
            <span className="text-sm" title={formatted.countryName}>
              {formatted.countryFlag}
            </span>
          )}
          {formatted.countryCode && (
            <span className="text-xs bg-slate-100 text-slate-600 px-1.5 py-0.5 rounded">
              {formatted.countryCode}
            </span>
          )}
        </div>

        {/* Administrative hierarchy */}
        {formatted.adminHierarchy && Object.keys(formatted.adminHierarchy).length > 0 && (
          <div className="text-xs text-slate-500 mb-1">
            {[
              formatted.adminHierarchy.level_1,
              formatted.adminHierarchy.level_2, 
              formatted.adminHierarchy.level_3
            ].filter(Boolean).join(', ')}
          </div>
        )}

        {/* Full formatted name if different from primary */}
        {formatted.formattedName !== formatted.primaryName && (
          <div className="text-xs text-slate-600 truncate mb-1">
            {formatted.formattedName}
          </div>
        )}

        {/* Coordinates and metadata */}
        <div className="flex items-center space-x-2 text-xs text-slate-400">
          {coordinatesText && (
            <span title="Coordinates">
              📍 {coordinatesText}
            </span>
          )}
          
          {/* Timezone */}
          {(location.timezone || formatted?.timezone) && (
            <span title="Timezone">
              🕒 {location.timezone || formatted.timezone}
            </span>
          )}
          
          {/* Elevation */}
          {(location.elevation !== null && location.elevation !== undefined) || 
           (formatted?.elevation !== null && formatted?.elevation !== undefined) ? (
            <span title="Elevation">
              🏔️ {location.elevation !== null && location.elevation !== undefined ? 
                   `${location.elevation}m` : `${formatted.elevation}m`}
            </span>
          ) : null}
          
          {/* Confidence score */}
          {formatted.confidence !== null && formatted.confidence !== undefined && (
            <span 
              className={`font-medium ${getConfidenceColor(formatted.confidence)}`}
              title={`Confidence: ${Math.round(formatted.confidence * 100)}%`}
            >
              {Math.round(formatted.confidence * 100)}%
            </span>
          )}
        </div>
      </div>

      {/* Right side metadata */}
      <div className="flex-shrink-0 flex flex-col items-end space-y-1">
        {/* Provider badge */}
        {providerBadge && (
          <div className={`
            text-xs px-2 py-1 rounded-full font-medium flex items-center space-x-1
            ${providerBadge.color}
          `}>
            <span>{providerBadge.icon}</span>
            <span>{formatted.provider}</span>
          </div>
        )}

        {/* Location type badge */}
        <div className="text-xs bg-slate-100 text-slate-600 px-2 py-1 rounded-full">
          {formatted.locationType}
        </div>
      </div>
    </div>
  );
};

/**
 * LocationSuggestionList component for displaying multiple location suggestions
 */
export const LocationSuggestionList = ({ 
  locations = [], 
  selectedIndex = -1,
  onLocationSelect,
  className = ''
}) => {
  if (!locations.length) return null;

  return (
    <div 
      className={`divide-y divide-slate-100 ${className}`}
      role="listbox"
      aria-label="Location suggestions"
    >
      {locations.map((location, index) => (
        <LocationSuggestion
          key={location.id || `location-${index}`}
          location={location}
          isSelected={index === selectedIndex}
          onClick={() => onLocationSelect && onLocationSelect(location, index)}
        />
      ))}
    </div>
  );
};

/**
 * LocationSuggestionHeader component for section headers
 */
export const LocationSuggestionHeader = ({ 
  title, 
  count, 
  icon = '📍',
  className = ''
}) => (
  <div className={`
    px-4 py-2 bg-slate-50 border-b border-slate-200 
    text-sm font-medium text-slate-700 flex items-center justify-between
    ${className}
  `}>
    <div className="flex items-center space-x-2">
      <span>{icon}</span>
      <span>{title}</span>
    </div>
    {count && (
      <span className="text-xs bg-slate-200 text-slate-600 px-2 py-1 rounded-full">
        {count}
      </span>
    )}
  </div>
);

/**
 * LocationError component for displaying geocoding errors
 */
export const LocationError = ({ 
  error, 
  onRetry, 
  canRetry = false,
  className = ''
}) => {
  if (!error) return null;

  return (
    <div className={`px-4 py-4 bg-red-50 border-l-4 border-red-400 ${className}`}>
      <div className="flex items-start">
        <div className="text-red-400 mr-3 mt-0.5">
          <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
            <path 
              fillRule="evenodd" 
              d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" 
              clipRule="evenodd" 
            />
          </svg>
        </div>
        <div className="flex-1">
          <div className="text-sm font-medium text-red-800 mb-1">
            Location Search Failed
          </div>
          <div className="text-sm text-red-700 mb-2">
            {error.message || 'Unable to find location suggestions'}
          </div>
          {canRetry && onRetry && (
            <button
              onClick={onRetry}
              className="text-sm bg-red-100 hover:bg-red-200 text-red-800 px-3 py-1 rounded transition-colors"
            >
              Try Again
            </button>
          )}
        </div>
      </div>
    </div>
  );
};

/**
 * LocationFallback component for showing helpful tips when no results found
 */
export const LocationFallback = ({ 
  query, 
  suggestions = [], 
  className = ''
}) => (
  <div className={`px-4 py-6 text-center ${className}`}>
    <div className="text-4xl mb-3">🌍</div>
    <div className="text-sm text-slate-600 mb-3">
      No location suggestions found for "{query}"
    </div>
    
    {suggestions.length > 0 && (
      <div className="space-y-2">
        <div className="text-xs text-slate-500 mb-2">Try these formats:</div>
        {suggestions.map((suggestion, index) => (
          <div key={index} className="text-xs text-slate-600 bg-slate-50 rounded px-2 py-1">
            {suggestion.icon} {suggestion.text}
          </div>
        ))}
      </div>
    )}
  </div>
);

export default LocationSuggestion;
