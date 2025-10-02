import React from 'react';
import { getGeocodingErrorMessage, getFallbackSuggestions } from '../utils/locationUtils';

/**
 * Enhanced ErrorBoundary for handling global geocoding and search errors
 */
class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null, errorInfo: null };
  }

  static getDerivedStateFromError(error) {
    // Update state so the next render will show the fallback UI
    return { hasError: true };
  }

  componentDidCatch(error, errorInfo) {
    // Log error details for debugging
    console.error('ErrorBoundary caught an error:', error, errorInfo);
    
    this.setState({
      error,
      errorInfo
    });

    // Track error for monitoring (could send to error tracking service)
    this.trackError(error, errorInfo);
  }

  trackError = (error, errorInfo) => {
    try {
      // Store error info in development
      if (process.env.NODE_ENV === 'development') {
        const errorData = {
          error: error.message,
          stack: error.stack,
          componentStack: errorInfo.componentStack,
          timestamp: new Date().toISOString(),
          url: window.location.href,
          userAgent: navigator.userAgent
        };
        
        const existingErrors = JSON.parse(localStorage.getItem('error_boundary_logs') || '[]');
        existingErrors.push(errorData);
        
        // Keep only last 50 errors
        if (existingErrors.length > 50) {
          existingErrors.splice(0, existingErrors.length - 50);
        }
        
        localStorage.setItem('error_boundary_logs', JSON.stringify(existingErrors));
      }
      
      // Could send to error tracking service here
      // e.g., Sentry, LogRocket, etc.
    } catch (trackingError) {
      console.warn('Failed to track error:', trackingError);
    }
  };

  handleRetry = () => {
    this.setState({ hasError: false, error: null, errorInfo: null });
    
    // If there's a custom retry handler, use it
    if (this.props.onRetry) {
      this.props.onRetry();
    } else {
      // Default: reload the page
      window.location.reload();
    }
  };

  render() {
    if (this.state.hasError) {
      // Determine error type and render appropriate UI
      const error = this.state.error;
      const isGeocodingError = this.isGeocodingError(error);
      const isNetworkError = this.isNetworkError(error);
      const isInternationalError = this.isInternationalError(error);

      return (
        <div className="min-h-screen flex items-center justify-center" style={{ backgroundColor: 'var(--brand-bg)' }}>
          <div className="max-w-md w-full mx-4">
            <div className="brand-surface rounded-lg p-6 text-center">
              {/* Error icon and type */}
              <div className="mb-4">
                {isGeocodingError ? (
                  <div className="text-4xl mb-2">🌍</div>
                ) : isNetworkError ? (
                  <div className="text-4xl mb-2">📶</div>
                ) : (
                  <div className="text-4xl mb-2">⚠️</div>
                )}
              </div>

              {/* Error title */}
              <h2 className="heading-4 mb-3 text-brand-fg">
                {isGeocodingError ? 'Location Search Error' :
                 isNetworkError ? 'Connection Problem' :
                 'Something went wrong'}
              </h2>

              {/* Error message */}
              <div className="text-muted mb-4">
                {isGeocodingError ? (
                  <div>
                    {(() => {
                      const providerInfo = this.getProviderSpecificMessage(error);
                      return providerInfo ? (
                        <div>
                          <p className="mb-2 flex items-center">
                            <span className="mr-2">{providerInfo.icon}</span>
                            <span className="font-medium">{providerInfo.provider}</span>
                          </p>
                          <p className="mb-2">{providerInfo.message}</p>
                          <div className="text-sm bg-blue-50 border border-blue-200 rounded p-2">
                            <div className="font-medium mb-1">💡 Suggestions:</div>
                            <ul className="text-left space-y-1">
                              {providerInfo.suggestions.map((suggestion, index) => (
                                <li key={index}>• {suggestion}</li>
                              ))}
                            </ul>
                          </div>
                        </div>
                      ) : (
                        <div>
                          <p className="mb-2">
                            {getGeocodingErrorMessage(this.extractGeocodingError(error))}
                          </p>
                          {isInternationalError && (
                            <p className="text-sm">
                              Having trouble with international location search. 
                              Try searching for a major city or using coordinates.
                            </p>
                          )}
                        </div>
                      );
                    })()}
                  </div>
                ) : isNetworkError ? (
                  <p>
                    Unable to connect to our services. Please check your internet 
                    connection and try again.
                  </p>
                ) : (
                  <p>
                    An unexpected error occurred. Our team has been notified.
                  </p>
                )}
              </div>

              {/* Helpful suggestions */}
              {isGeocodingError && this.renderGeocodingSuggestions()}
              {isInternationalError && this.renderInternationalSuggestions()}

              {/* Action buttons */}
              <div className="flex flex-col sm:flex-row gap-3 mt-6">
                <button
                  onClick={this.handleRetry}
                  className="btn-primary flex items-center justify-center"
                >
                  <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                  </svg>
                  Try Again
                </button>
                
                <button
                  onClick={() => window.location.href = '/'}
                  className="btn-secondary"
                >
                  Go Home
                </button>
              </div>

              {/* Debug info in development */}
              {process.env.NODE_ENV === 'development' && (
                <details className="mt-6 text-left">
                  <summary className="text-sm text-muted cursor-pointer mb-2">
                    Debug Information
                  </summary>
                  <div className="bg-red-50 border border-red-200 rounded p-3 text-xs">
                    <div className="mb-2">
                      <strong>Error:</strong> {error?.message}
                    </div>
                    <div className="mb-2">
                      <strong>Stack:</strong>
                      <pre className="mt-1 text-xs overflow-x-auto">
                        {error?.stack}
                      </pre>
                    </div>
                    {this.state.errorInfo?.componentStack && (
                      <div>
                        <strong>Component Stack:</strong>
                        <pre className="mt-1 text-xs overflow-x-auto">
                          {this.state.errorInfo.componentStack}
                        </pre>
                      </div>
                    )}
                  </div>
                </details>
              )}
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }

  isGeocodingError = (error) => {
    if (!error) return false;
    
    const message = error.message?.toLowerCase() || '';
    const stack = error.stack?.toLowerCase() || '';
    
    return message.includes('geocoding') ||
           message.includes('location') ||
           message.includes('nominatim') ||
           message.includes('opencage') ||
           stack.includes('geocoding') ||
           stack.includes('location');
  };

  getProviderSpecificMessage = (error) => {
    if (!error) return null;
    
    const message = error.message?.toLowerCase() || '';
    const stack = error.stack?.toLowerCase() || '';
    
    // Detect provider-specific errors and return tailored messages
    if (message.includes('nominatim') || stack.includes('nominatim')) {
      return {
        provider: 'Nominatim',
        icon: '🗺️',
        message: 'OpenStreetMap location service temporarily unavailable. Try using coordinates or major city names.',
        suggestions: [
          'Use major city names (e.g., "London", "Paris")',
          'Include country context: "City, Country"',
          'Try coordinates: "51.5074, -0.1278"'
        ]
      };
    }
    
    if (message.includes('opencage') || stack.includes('opencage')) {
      return {
        provider: 'OpenCage',
        icon: '🌐',
        message: 'Commercial geocoding service rate limit reached. Please wait before trying again.',
        suggestions: [
          'Wait 60 seconds before retrying',
          'Use more specific location terms',
          'Consider using postal codes for precise results'
        ]
      };
    }
    
    if (message.includes('local_gazetteer') || message.includes('ukgazetteer') || stack.includes('gazetteer')) {
      return {
        provider: 'Local Gazetteer',
        icon: '📚',
        message: 'Local location database temporarily unavailable. Try external providers.',
        suggestions: [
          'Use full location names instead of abbreviations',
          'Include administrative context (county, state)',
          'Try alternative spellings or formats'
        ]
      };
    }
    
    if (message.includes('rate limit') || message.includes('quota') || message.includes('429')) {
      return {
        provider: 'Rate Limited',
        icon: '⏱️',
        message: 'Location services temporarily rate limited. Please wait before retrying.',
        suggestions: [
          'Wait 1-2 minutes before trying again',
          'Use more specific search terms',
          'Avoid rapid successive searches'
        ]
      };
    }
    
    return null;
  };

  isNetworkError = (error) => {
    if (!error) return false;
    
    const message = error.message?.toLowerCase() || '';
    
    return message.includes('network') ||
           message.includes('fetch') ||
           message.includes('connection') ||
           message.includes('timeout') ||
           error.code === 'NETWORK_ERROR';
  };

  isInternationalError = (error) => {
    if (!error) return false;
    
    const message = error.message?.toLowerCase() || '';
    
    return message.includes('international') ||
           message.includes('country') ||
           message.includes('global') ||
           message.includes('unicode') ||
           message.includes('encoding');
  };

  extractGeocodingError = (error) => {
    return {
      code: 'GEOCODING_ERROR',
      message: error?.message || 'Location search failed'
    };
  };

  renderGeocodingSuggestions = () => {
    const suggestions = getFallbackSuggestions('');
    
    if (!suggestions.length) return null;
    
    return (
      <div className="bg-blue-50 border border-blue-200 rounded p-3 mb-4">
        <div className="text-sm text-blue-800">
          <div className="font-medium mb-2">💡 Try these formats:</div>
          <ul className="text-left space-y-1">
            {suggestions.map((suggestion, index) => (
              <li key={index} className="flex items-start">
                <span className="mr-2">{suggestion.icon}</span>
                <span>{suggestion.text}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    );
  };

  renderInternationalSuggestions = () => (
    <div className="bg-green-50 border border-green-200 rounded p-3 mb-4">
      <div className="text-sm text-green-800">
        <div className="font-medium mb-2">🌍 International Search Tips:</div>
        <ul className="text-left space-y-1">
          <li>• Use major city names (e.g., "Tokyo", "Paris")</li>
          <li>• Include country names (e.g., "Rome, Italy")</li>
          <li>• Try coordinates: "35.6762, 139.6503"</li>
          <li>• Use English place names when possible</li>
          <li>• Check spelling of international locations</li>
        </ul>
      </div>
    </div>
  );
}

/**
 * Hook for handling geocoding errors in components
 */
export const useGeocodingErrorHandler = () => {
  const [geocodingError, setGeocodingError] = React.useState(null);

  const handleGeocodingError = React.useCallback((error) => {
    setGeocodingError({
      code: error.code || 'GEOCODING_ERROR',
      message: error.message,
      timestamp: Date.now()
    });
  }, []);

  const clearGeocodingError = React.useCallback(() => {
    setGeocodingError(null);
  }, []);

  const retryGeocoding = React.useCallback((retryFunction) => {
    clearGeocodingError();
    if (typeof retryFunction === 'function') {
      retryFunction();
    }
  }, [clearGeocodingError]);

  return {
    geocodingError,
    handleGeocodingError,
    clearGeocodingError,
    retryGeocoding
  };
};

/**
 * Component for displaying geocoding errors inline
 */
export const GeocodingError = ({ 
  error, 
  onRetry, 
  canRetry = true,
  className = '',
  showSuggestions = true
}) => {
  if (!error) return null;

  return (
    <div className={`bg-red-50 border border-red-200 rounded-lg p-4 ${className}`}>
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
            Location Search Error
          </div>
          <div className="text-sm text-red-700 mb-2">
            {getGeocodingErrorMessage(error)}
          </div>
          
          {showSuggestions && (
            <div className="text-xs text-red-600 mb-3">
              💡 Try using major city names, coordinates, or "City, Country" format
            </div>
          )}
          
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
 * Component for displaying network errors
 */
export const NetworkError = ({ 
  error, 
  onRetry, 
  className = ''
}) => (
  <div className={`bg-yellow-50 border border-yellow-200 rounded-lg p-4 ${className}`}>
    <div className="flex items-start">
      <div className="text-yellow-400 mr-3 mt-0.5">
        <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
          <path 
            fillRule="evenodd" 
            d="M3 4a1 1 0 011-1h12a1 1 0 011 1v2a1 1 0 01-1 1H4a1 1 0 01-1-1V4zM3 10a1 1 0 011-1h6a1 1 0 011 1v6a1 1 0 01-1 1H4a1 1 0 01-1-1v-6zM14 9a1 1 0 00-1 1v6a1 1 0 001 1h2a1 1 0 001-1v-6a1 1 0 00-1-1h-2z" 
            clipRule="evenodd" 
          />
        </svg>
      </div>
      <div className="flex-1">
        <div className="text-sm font-medium text-yellow-800 mb-1">
          Connection Issue
        </div>
        <div className="text-sm text-yellow-700 mb-2">
          Unable to connect to our services. Please check your internet connection.
        </div>
        {onRetry && (
          <button
            onClick={onRetry}
            className="text-sm bg-yellow-100 hover:bg-yellow-200 text-yellow-800 px-3 py-1 rounded transition-colors"
          >
            Retry Connection
          </button>
        )}
      </div>
    </div>
  </div>
);

export default ErrorBoundary;