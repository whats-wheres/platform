import React, { useState } from 'react';

const SearchInterpretationBanner = ({
  searchInterpretation,
  onToggleStrategy,
  currentStrategy = 'hybrid',
  isVisible = true
}) => {
  const [isExpanded, setIsExpanded] = useState(false);

  if (!isVisible || !searchInterpretation) return null;

  const {
    strategy,
    text_results_count = 0,
    location_results_count = 0,
    confidence_score = 0,
    query_characteristics = {},
    alternative_results = null
  } = searchInterpretation;

  // Determine display strategy
  const displayStrategy = currentStrategy || strategy;
  const isHybrid = displayStrategy === 'dual_search';
  const isLocationPriority = displayStrategy === 'location_priority';

  // Strategy icons and labels
  const getStrategyInfo = (strategyType) => {
    switch (strategyType) {
      case 'dual_search':
        return {
          icon: '🔍+📍',
          label: 'Hybrid Search',
          description: 'Searching both text content and locations simultaneously'
        };
      case 'location_priority':
        return {
          icon: '📍',
          label: 'Location-focused',
          description: 'Prioritising location-based results'
        };
      case 'text_search':
        return {
          icon: '🔍',
          label: 'Text Search',
          description: 'Searching dataset descriptions and metadata'
        };
      default:
        return {
          icon: '🔍',
          label: 'Search',
          description: 'Standard search'
        };
    }
  };

  const strategyInfo = getStrategyInfo(displayStrategy);

  // Confidence colour coding
  const getConfidenceStyle = (score) => {
    if (score >= 0.8) return 'text-green-700 bg-green-100';
    if (score >= 0.6) return 'text-yellow-700 bg-yellow-100';
    return 'text-orange-700 bg-orange-100';
  };

  // Show alternative results toggle
  const hasAlternatives = alternative_results &&
    ((alternative_results.text_results && alternative_results.text_results.length > 0) ||
     (alternative_results.location_results && alternative_results.location_results.length > 0));

  return (
    <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 mb-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <div className="flex items-center space-x-2">
            <span className="text-lg">{strategyInfo.icon}</span>
            <div>
              <h3 className="text-sm font-semibold text-blue-900">
                {strategyInfo.label}
              </h3>
              <p className="text-xs text-blue-700">
                {strategyInfo.description}
              </p>
            </div>
          </div>

          {/* Results breakdown */}
          <div className="flex items-center space-x-4 text-sm">
            {isHybrid && (
              <>
                <div className="flex items-center space-x-1">
                  <span className="text-blue-600">📝</span>
                  <span className="text-blue-800">
                    {text_results_count} text matches
                  </span>
                </div>
                <div className="flex items-center space-x-1">
                  <span className="text-blue-600">📍</span>
                  <span className="text-blue-800">
                    {location_results_count} location matches
                  </span>
                </div>
              </>
            )}

            {confidence_score > 0 && (
              <div className={`px-2 py-1 rounded-full text-xs font-medium ${getConfidenceStyle(confidence_score)}`}>
                {Math.round(confidence_score * 100)}% confidence
              </div>
            )}
          </div>
        </div>

        <div className="flex items-center space-x-2">
          {/* Alternative results toggle */}
          {hasAlternatives && onToggleStrategy && (
            <button
              onClick={() => onToggleStrategy(displayStrategy === 'text_search' ? 'location_search' : 'text_search')}
              className="px-3 py-1 text-xs font-medium text-blue-700 bg-blue-100 hover:bg-blue-200 rounded-full transition-colors"
            >
              {displayStrategy === 'text_search' ? 'Try location results' : 'Try text results'}
            </button>
          )}

          {/* Expand/collapse button */}
          <button
            onClick={() => setIsExpanded(!isExpanded)}
            className="p-1 text-blue-600 hover:text-blue-800 hover:bg-blue-100 rounded transition-colors"
          >
            <svg
              className={`w-4 h-4 transform transition-transform ${isExpanded ? 'rotate-180' : ''}`}
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
            </svg>
          </button>
        </div>
      </div>

      {/* Expanded details */}
      {isExpanded && (
        <div className="mt-4 pt-4 border-t border-blue-200">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Query characteristics */}
            <div>
              <h4 className="text-sm font-semibold text-blue-900 mb-2">Query Analysis</h4>
              <div className="space-y-2 text-sm">
                {query_characteristics.contains_location_terms && (
                  <div className="flex items-center space-x-2">
                    <span className="w-2 h-2 bg-green-400 rounded-full"></span>
                    <span className="text-blue-800">Contains location terms</span>
                  </div>
                )}
                {query_characteristics.has_coordinates && (
                  <div className="flex items-center space-x-2">
                    <span className="w-2 h-2 bg-green-400 rounded-full"></span>
                    <span className="text-blue-800">Geographic coordinates detected</span>
                  </div>
                )}
                {query_characteristics.technical_terms_count > 0 && (
                  <div className="flex items-center space-x-2">
                    <span className="w-2 h-2 bg-blue-400 rounded-full"></span>
                    <span className="text-blue-800">
                      {query_characteristics.technical_terms_count} technical terms found
                    </span>
                  </div>
                )}
              </div>
            </div>

            {/* Alternative results preview */}
            {alternative_results && (
              <div>
                <h4 className="text-sm font-semibold text-blue-900 mb-2">Alternative Results Available</h4>
                <div className="space-y-3 text-sm">
                  {alternative_results.text_results && alternative_results.text_results.length > 0 && (
                    <div>
                      <div className="flex items-center justify-between mb-2">
                        <div className="text-blue-800 font-medium">
                          📝 {alternative_results.text_results.length} text-based results
                        </div>
                        {onToggleStrategy && (
                          <button
                            onClick={() => onToggleStrategy('text_search')}
                            className="px-2 py-1 text-xs bg-blue-100 hover:bg-blue-200 text-blue-700 rounded transition-colors"
                          >
                            Show text results
                          </button>
                        )}
                      </div>
                      {/* Preview first few text results */}
                      <div className="space-y-1">
                        {alternative_results.text_results.slice(0, 3).map((result, index) => (
                          <div key={index} className="pl-4 text-xs text-blue-700 border-l-2 border-blue-200">
                            <div className="font-medium truncate">{result.title || result.name}</div>
                            {result.description && (
                              <div className="text-blue-600 truncate">{result.description.substring(0, 100)}...</div>
                            )}
                          </div>
                        ))}
                        {alternative_results.text_results.length > 3 && (
                          <div className="pl-4 text-xs text-blue-600">
                            +{alternative_results.text_results.length - 3} more...
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                  {alternative_results.location_results && alternative_results.location_results.length > 0 && (
                    <div>
                      <div className="flex items-center justify-between mb-2">
                        <div className="text-blue-800 font-medium">
                          📍 {alternative_results.location_results.length} location-based results
                        </div>
                        {onToggleStrategy && (
                          <button
                            onClick={() => onToggleStrategy('location_search')}
                            className="px-2 py-1 text-xs bg-blue-100 hover:bg-blue-200 text-blue-700 rounded transition-colors"
                          >
                            Show location results
                          </button>
                        )}
                      </div>
                      {/* Preview first few location results */}
                      <div className="space-y-1">
                        {alternative_results.location_results.slice(0, 3).map((result, index) => (
                          <div key={index} className="pl-4 text-xs text-blue-700 border-l-2 border-blue-200">
                            <div className="font-medium truncate">{result.title || result.name}</div>
                            {result.coverage_area && (
                              <div className="text-blue-600">Coverage: {result.coverage_area}</div>
                            )}
                          </div>
                        ))}
                        {alternative_results.location_results.length > 3 && (
                          <div className="pl-4 text-xs text-blue-600">
                            +{alternative_results.location_results.length - 3} more...
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default SearchInterpretationBanner;