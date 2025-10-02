import React, { useState, useEffect, useRef } from 'react';
import { useTheme } from '../contexts/ThemeContext';

const ThemeToggle = ({ onUpgradeClick, className = '' }) => {
  const {
    theme,
    changeTheme,
    isLoading,
    error,
    clearError,
    getThemeInfo,
    getAvailableThemes,
    canAccessStealth,
    getThemeCapabilities,
    preloadThemeStyles
  } = useTheme();

  // Available UI themes (map-specific themes removed)
  const uiThemes = ['dark', 'stealth']; // Only actual UI themes, map themes removed

  const [showTooltip, setShowTooltip] = useState(null);
  const [loadingState, setLoadingState] = useState(null);
  const [successFeedback, setSuccessFeedback] = useState(null);
  const [previewMode, setPreviewMode] = useState(null);
  const timeoutRef = useRef(null);

  const handleThemeChange = async (newTheme) => {
    console.log('🎨 ThemeToggle: handleThemeChange called with:', newTheme);
    console.log('🎨 Current theme:', theme);
    clearError();
    setLoadingState(newTheme);
    setSuccessFeedback(null);

    // Clear any existing timeouts
    if (timeoutRef.current) {
      clearTimeout(timeoutRef.current);
    }

    try {
      // Preload theme styles for better UX
      await preloadThemeStyles(newTheme);

      const success = await changeTheme(newTheme, onUpgradeClick);
      console.log('🎨 Theme change success:', success);

      if (success) {
        setSuccessFeedback(newTheme);
        // Clear success feedback after 2 seconds
        timeoutRef.current = setTimeout(() => {
          setSuccessFeedback(null);
        }, 2000);
      } else if (newTheme === 'stealth' && !canAccessStealth) {
        // Show upgrade modal if provided
        if (onUpgradeClick) {
          onUpgradeClick();
        }
      }
    } catch (error) {
      console.error('Theme change error in component:', error);
    } finally {
      setLoadingState(null);
      setPreviewMode(null);
    }
  };

  // Handle preview mode for better UX
  const handleThemePreview = (themeName) => {
    if (themeName !== theme) {
      setPreviewMode(themeName);
      // Clear preview after 3 seconds
      timeoutRef.current = setTimeout(() => {
        setPreviewMode(null);
      }, 3000);
    }
  };

  // Cleanup timeouts on unmount
  useEffect(() => {
    return () => {
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current);
      }
    };
  }, []);

  return (
    <div className={`relative ${className}`}>
      {/* Theme Toggle Container */}
      <div
        className="flex items-center bg-white/10 dark:bg-slate-800/50 backdrop-blur-sm border border-white/20 dark:border-slate-600 rounded-full p-1"
        role="group"
        aria-label="Theme selection"
      >
        {uiThemes.map((themeName) => {
          const themeInfo = getThemeInfo(themeName);
          const isActive = theme === themeName;
          const isDisabled = themeName === 'stealth' && (!themeInfo.available || !canAccessStealth);
          const isLoadingThis = loadingState === themeName;
          const isPreviewThis = previewMode === themeName;
          const hasSuccessThis = successFeedback === themeName;

          return (
            <div
              key={themeName}
              className="relative"
              onMouseEnter={() => {
                setShowTooltip(themeName);
                handleThemePreview(themeName);
              }}
              onMouseLeave={() => setShowTooltip(null)}
            >
              <button
                onClick={() => handleThemeChange(themeName)}
                disabled={isLoading || (isDisabled && themeName === 'stealth')}
                aria-label={`Switch to ${themeInfo.name} theme${isActive ? ' (current)' : ''}`}
                aria-pressed={isActive}
                aria-describedby={`tooltip-${themeName}`}
                className={`
                  relative w-9 h-9 rounded-full flex items-center justify-center text-lg transition-all duration-200
                  focus:outline-none focus:ring-2 focus:ring-white/50 focus:ring-offset-2 focus:ring-offset-transparent
                  ${isActive
                    ? 'bg-white text-slate-900 shadow-lg scale-110'
                    : 'text-white/70 hover:text-white hover:bg-white/10'
                  }
                  ${isPreviewThis && !isActive
                    ? 'bg-white/20 text-white scale-105 ring-2 ring-white/30'
                    : ''
                  }
                  ${hasSuccessThis
                    ? 'bg-green-500 text-white scale-110 animate-pulse'
                    : ''
                  }
                  ${isDisabled && themeName === 'stealth'
                    ? 'opacity-50 cursor-not-allowed'
                    : 'cursor-pointer'
                  }
                  ${isLoading ? 'opacity-75' : ''}
                `}
              >
                {/* Theme Icon */}
                <span className="leading-none relative">
                  {themeInfo.icon}
                  {/* Premium Badge for Stealth */}
                  {themeName === 'stealth' && themeInfo.premium && !themeInfo.available && (
                    <svg className="w-2.5 h-2.5 absolute -top-1 -right-1 text-amber-400" fill="currentColor" viewBox="0 0 20 20">
                      <path fillRule="evenodd" d="M5 9V7a5 5 0 0110 0v2a2 2 0 012 2v5a2 2 0 01-2 2H5a2 2 0 01-2-2v-5a2 2 0 012-2zm8-2v2H7V7a3 3 0 016 0z" clipRule="evenodd" />
                    </svg>
                  )}
                </span>
                
                {/* Enhanced Loading Spinner */}
                {(isLoadingThis || (isLoading && isActive)) && (
                  <div className="absolute inset-0 flex items-center justify-center" aria-hidden="true">
                    <div className="w-4 h-4 border-2 border-slate-900 border-t-transparent rounded-full animate-spin"></div>
                  </div>
                )}

                {/* Success Indicator */}
                {hasSuccessThis && (
                  <div className="absolute inset-0 flex items-center justify-center" aria-hidden="true">
                    <svg className="w-4 h-4 text-white" fill="currentColor" viewBox="0 0 20 20">
                      <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
                    </svg>
                  </div>
                )}
              </button>

              {/* Enhanced Tooltip with OpenFreeMap Context */}
              {showTooltip === themeName && (
                <div
                  id={`tooltip-${themeName}`}
                  className="absolute top-full left-1/2 transform -translate-x-1/2 mt-2 z-50"
                  role="tooltip"
                  aria-live="polite"
                >
                  <div className="bg-slate-900 dark:bg-slate-700 text-white text-xs rounded-lg py-2 px-3 shadow-lg border border-slate-600">
                    <div className="font-medium flex items-center gap-1">
                      {themeInfo.icon} {themeInfo.name}
                      {isPreviewThis && <span className="text-xs opacity-60">(preview)</span>}
                    </div>
                    <div className="text-slate-300 dark:text-slate-400 mt-1 max-w-48">
                      {themeInfo.description}
                    </div>

                    {/* UI Theme Information */}
                    <div className="text-slate-400 text-xs mt-1 border-t border-slate-600 pt-1">
                      UI Theme • Interface styling
                      <span className="ml-1">🎨</span>
                    </div>

                    {/* Theme Status */}
                    {themeName === 'stealth' && !themeInfo.available && (
                      <div className="text-amber-300 text-xs mt-1 flex items-center gap-1">
                        <svg className="w-3 h-3" fill="currentColor" viewBox="0 0 20 20">
                          <path fillRule="evenodd" d="M5 9V7a5 5 0 0110 0v2a2 2 0 012 2v5a2 2 0 01-2 2H5a2 2 0 01-2-2v-5a2 2 0 012-2zm8-2v2H7V7a3 3 0 016 0z" clipRule="evenodd" />
                        </svg>
                        Requires Premium
                      </div>
                    )}

                    {isLoadingThis && (
                      <div className="text-blue-300 text-xs mt-1 flex items-center gap-1">
                        <div className="w-2 h-2 border border-blue-300 border-t-transparent rounded-full animate-spin"></div>
                        Loading map style...
                      </div>
                    )}

                    {hasSuccessThis && (
                      <div className="text-green-300 text-xs mt-1 flex items-center gap-1">
                        <svg className="w-3 h-3" fill="currentColor" viewBox="0 0 20 20">
                          <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
                        </svg>
                        Theme applied successfully
                      </div>
                    )}

                    {/* Tooltip Arrow */}
                    <div className="absolute bottom-full left-1/2 transform -translate-x-1/2 border-4 border-transparent border-b-slate-900 dark:border-b-slate-700"></div>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Error Message */}
      {error && (
        <div className="absolute top-full left-0 right-0 mt-2 z-40">
          <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg p-3 shadow-sm">
            <div className="flex items-center justify-between">
              <div className="flex items-center">
                <svg className="w-4 h-4 text-red-500 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
                <span className="text-sm text-red-700 dark:text-red-300">{error}</span>
              </div>
              <button
                onClick={clearError}
                className="text-red-500 hover:text-red-700 dark:hover:text-red-300"
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ThemeToggle;