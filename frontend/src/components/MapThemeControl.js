import React, { useState } from 'react';
import PropTypes from 'prop-types';
import {
  SunIcon,
  MoonIcon,
  SparklesIcon,
  MapIcon
} from '@heroicons/react/24/outline';

const MapThemeControl = ({
  currentTheme = 'liberty',
  onThemeChange,
  className = '',
  position = 'top-right' // 'top-left', 'top-right', 'bottom-left', 'bottom-right'
}) => {
  const [isExpanded, setIsExpanded] = useState(false);

  // Theme configuration with British English labels and icons
  const themes = {
    liberty: {
      name: 'Liberty',
      description: 'Vector street map with detailed features',
      icon: MapIcon,
      preview: 'bg-gradient-to-br from-blue-100 to-green-100',
      textColor: 'text-blue-700'
    },
    positron: {
      name: 'Light',
      description: 'Clean light theme for data visualisation',
      icon: SunIcon,
      preview: 'bg-gradient-to-br from-gray-50 to-gray-100',
      textColor: 'text-gray-600'
    },
    bright: {
      name: 'Bright',
      description: 'High contrast theme with vivid colours',
      icon: SparklesIcon,
      preview: 'bg-gradient-to-br from-yellow-100 to-orange-100',
      textColor: 'text-orange-600'
    }
  };

  const handleThemeSelect = (themeKey) => {
    if (themeKey !== currentTheme) {
      onThemeChange(themeKey);
    }
    setIsExpanded(false);
  };

  const handleKeyDown = (event, themeKey) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      handleThemeSelect(themeKey);
    } else if (event.key === 'Escape') {
      setIsExpanded(false);
    } else if (event.key === 'ArrowDown' && isExpanded) {
      event.preventDefault();
      // Focus next theme option
      const themeKeys = Object.keys(themes);
      const currentIndex = themeKeys.indexOf(themeKey);
      const nextIndex = (currentIndex + 1) % themeKeys.length;
      const nextButton = event.target.parentElement.querySelector(`[data-theme-key="${themeKeys[nextIndex]}"]`);
      if (nextButton) nextButton.focus();
    } else if (event.key === 'ArrowUp' && isExpanded) {
      event.preventDefault();
      // Focus previous theme option
      const themeKeys = Object.keys(themes);
      const currentIndex = themeKeys.indexOf(themeKey);
      const prevIndex = currentIndex === 0 ? themeKeys.length - 1 : currentIndex - 1;
      const prevButton = event.target.parentElement.querySelector(`[data-theme-key="${themeKeys[prevIndex]}"]`);
      if (prevButton) prevButton.focus();
    }
  };

  // Position classes for different map corners with responsive adjustments
  const positionClasses = {
    'top-left': 'top-2 left-2 sm:top-4 sm:left-4',
    'top-right': 'top-2 right-2 sm:top-4 sm:right-4',
    'bottom-left': 'bottom-2 left-2 sm:bottom-4 sm:left-4',
    'bottom-right': 'bottom-2 right-2 sm:bottom-4 sm:right-4'
  };

  const currentThemeData = themes[currentTheme];
  const CurrentIcon = currentThemeData.icon;

  return (
    <div className={`absolute ${positionClasses[position]} z-10 ${className}`}>
      {/* Compact control - shows current theme */}
      <div className="bg-white/95 dark:bg-gray-800/95 backdrop-blur-sm rounded-lg shadow-lg border border-gray-200 dark:border-gray-700 overflow-hidden min-w-0 max-w-xs sm:max-w-sm">

        {/* Current theme button */}
        <button
          onClick={() => setIsExpanded(!isExpanded)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              setIsExpanded(!isExpanded);
            }
          }}
          className="flex items-center space-x-2 p-2 sm:p-3 w-full text-left hover:bg-gray-50 dark:hover:bg-gray-700/50 transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-inset touch-manipulation"
          aria-label={`Current map theme: ${currentThemeData.name}. Click to change theme.`}
          aria-expanded={isExpanded}
        >
          {/* Theme preview */}
          <div className={`w-6 h-6 sm:w-7 sm:h-7 rounded border border-gray-300 dark:border-gray-600 ${currentThemeData.preview} flex items-center justify-center flex-shrink-0`}>
            <CurrentIcon className={`w-4 h-4 sm:w-5 sm:h-5 ${currentThemeData.textColor}`} />
          </div>

          {/* Theme name */}
          <span className="text-sm sm:text-base font-medium text-gray-700 dark:text-gray-300 truncate">
            {currentThemeData.name}
          </span>

          {/* Expand indicator */}
          <svg
            className={`w-4 h-4 text-gray-500 transition-transform ${isExpanded ? 'rotate-180' : ''}`}
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
            aria-hidden="true"
          >
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
          </svg>
        </button>

        {/* Expanded theme options */}
        {isExpanded && (
          <div className="border-t border-gray-200 dark:border-gray-700" role="menu" aria-label="Theme selection options">
            {Object.entries(themes).map(([themeKey, theme]) => {
              const Icon = theme.icon;
              const isActive = themeKey === currentTheme;

              return (
                <button
                  key={themeKey}
                  data-theme-key={themeKey}
                  onClick={() => handleThemeSelect(themeKey)}
                  onKeyDown={(e) => handleKeyDown(e, themeKey)}
                  className={`flex items-center space-x-2 sm:space-x-3 p-2 sm:p-3 w-full text-left transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-inset touch-manipulation ${
                    isActive
                      ? 'bg-blue-50 dark:bg-blue-900/20 text-blue-700 dark:text-blue-300'
                      : 'hover:bg-gray-50 dark:hover:bg-gray-700/50 text-gray-700 dark:text-gray-300'
                  }`}
                  role="menuitem"
                  aria-label={`Switch to ${theme.name} theme: ${theme.description}`}
                  aria-pressed={isActive}
                  disabled={isActive}
                >
                  {/* Theme preview */}
                  <div className={`w-8 h-8 sm:w-10 sm:h-10 rounded border-2 ${isActive ? 'border-blue-400' : 'border-gray-300 dark:border-gray-600'} ${theme.preview} flex items-center justify-center flex-shrink-0`}>
                    <Icon className={`w-4 h-4 sm:w-5 sm:h-5 ${theme.textColor}`} />
                  </div>

                  {/* Theme info */}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center space-x-2">
                      <span className="text-sm sm:text-base font-medium truncate">
                        {theme.name}
                      </span>
                      {isActive && (
                        <span className="text-xs bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300 px-1.5 py-0.5 rounded flex-shrink-0">
                          Active
                        </span>
                      )}
                    </div>
                    <p className="text-xs sm:text-sm text-gray-500 dark:text-gray-400 mt-0.5 truncate">
                      {theme.description}
                    </p>
                  </div>

                  {/* Checkmark for active theme */}
                  {isActive && (
                    <svg
                      className="w-4 h-4 text-blue-600 dark:text-blue-400 flex-shrink-0"
                      fill="currentColor"
                      viewBox="0 0 20 20"
                      aria-hidden="true"
                    >
                      <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
                    </svg>
                  )}
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Click outside to close */}
      {isExpanded && (
        <div
          className="fixed inset-0 z-[-1]"
          onClick={() => setIsExpanded(false)}
          aria-hidden="true"
        />
      )}
    </div>
  );
};

MapThemeControl.propTypes = {
  currentTheme: PropTypes.oneOf(['liberty', 'positron', 'bright']),
  onThemeChange: PropTypes.func.isRequired,
  className: PropTypes.string,
  position: PropTypes.oneOf(['top-left', 'top-right', 'bottom-left', 'bottom-right'])
};

export default MapThemeControl;