import React, { createContext, useContext, useState, useEffect } from 'react';
import { useAuth } from '../components/contexts/AuthContext';

const ThemeContext = createContext();

export const useTheme = () => {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error('useTheme must be used within a ThemeProvider');
  }
  return context;
};

export const ThemeProvider = ({ children }) => {
  const { user, isAuthenticated, updateProfile } = useAuth();
  const [theme, setTheme] = useState('dark');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  // Initialize theme on mount and when user changes
  useEffect(() => {
    const initializeTheme = () => {
      let initialTheme = 'dark'; // Default UI theme

      // Only proceed if authentication state is fully loaded
      if (isAuthenticated === undefined) {
        return; // Wait for auth state to be confirmed
      }

      if (isAuthenticated && user?.theme_preference) {
        // Use user's saved preference if authenticated, but only allow UI themes
        const userTheme = user.theme_preference.toLowerCase();
        initialTheme = ['dark', 'stealth'].includes(userTheme) ? userTheme : 'dark';
      } else {
        // For non-authenticated users, try localStorage
        const savedTheme = localStorage.getItem('theme_preference');
        if (savedTheme && ['dark', 'stealth'].includes(savedTheme.toLowerCase())) {
          // Only allow UI themes
          initialTheme = savedTheme.toLowerCase();
        } else {
          // Check system preference as fallback
          const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
          initialTheme = prefersDark ? 'dark' : 'dark'; // Always dark for now since we only have dark themes
        }
      }

      setTheme(initialTheme);
      applyTheme(initialTheme);
    };

    initializeTheme();
  }, [isAuthenticated, user]);

  // Apply theme to document
  const applyTheme = (themeName) => {
    const body = document.body;

    // Remove existing theme classes
    body.classList.remove('light', 'dark', 'stealth', 'liberty', 'positron', 'bright');

    // Add new theme class
    body.classList.add(themeName);

    // Update CSS variables for themes
    const root = document.documentElement;
    switch (themeName) {
      case 'dark':
      case 'stealth':
        root.style.setProperty('--bg-primary', '#0f1419');
        root.style.setProperty('--text-primary', '#f8f9fa');
        break;
      default:
        root.style.setProperty('--bg-primary', '#ffffff');
        root.style.setProperty('--text-primary', '#1a1a1a');
    }

    // Save to localStorage for non-authenticated users
    if (!isAuthenticated) {
      localStorage.setItem('theme_preference', themeName);
    }
  };

  // Validate theme preference (only UI themes)
  const validateThemePreference = (themeName) => {
    const validThemes = ['dark', 'stealth'];
    return validThemes.includes(themeName?.toLowerCase());
  };

  // Change theme function
  const changeTheme = async (newTheme) => {
    console.log('🎨 ThemeContext: changeTheme called with:', newTheme);
    setError(null);

    // Validate theme
    if (!validateThemePreference(newTheme)) {
      console.log('🎨 Invalid theme:', newTheme);
      setError('Invalid theme selection');
      return false;
    }

    try {
      setIsLoading(true);

      if (isAuthenticated) {
        // Update on server for authenticated users
        await updateProfile({ theme_preference: newTheme });
      }

      // Apply theme locally
      setTheme(newTheme);
      applyTheme(newTheme);

      setError(null);
      return true;
    } catch (err) {
      console.error('Theme change error:', err);
      setError('Failed to update theme');
      return false;
    } finally {
      setIsLoading(false);
    }
  };

  // Get theme display information (UI themes only)
  const getThemeInfo = (themeName = theme) => {
    const themeData = {
      dark: {
        name: 'Dark',
        description: 'High-contrast dark theme perfect for night-mode interfaces',
        icon: '🌙',
        available: true,
        characteristics: { contrast: 'high', poiVisibility: 'medium', labels: 'standard' }
      },
      stealth: {
        name: 'Stealth',
        description: 'Minimal dark theme for focused work without distractions',
        icon: '🥷',
        available: true,
        premium: true,
        characteristics: { contrast: 'minimal', poiVisibility: 'low', labels: 'reduced' }
      }
    };

    return themeData[themeName] || themeData.dark;
  };

  // Get available themes (only UI themes)
  const getAvailableThemes = () => {
    return ['dark', 'stealth'].map(getThemeInfo);
  };

  // Check if current theme respects system theme
  const respectsSystemTheme = () => {
    return ['dark'].includes(theme); // Only dark theme available now
  };

  // Preload theme styles (placeholder - no longer functional)
  const preloadThemeStyles = async (themeName) => {
    return true; // Always return true since map styles are removed
  };

  // Clear error function
  const clearError = () => {
    setError(null);
  };

  // Check if user can access stealth theme (simplified)
  const canAccessStealth = true; // Always true for now, authentication checks removed

  // Get theme capabilities (simplified)
  const getThemeCapabilities = (themeName) => {
    const themeInfo = getThemeInfo(themeName);
    return {
      available: themeInfo.available,
      premium: themeInfo.premium || false,
      vectorTiles: false, // Vector tiles removed
      characteristics: themeInfo.characteristics
    };
  };

  const value = {
    theme,
    changeTheme,
    getThemeInfo,
    getAvailableThemes,
    isLoading,
    error,
    clearError,
    canAccessStealth,
    getThemeCapabilities,
    validateThemePreference,
    respectsSystemTheme,
    preloadThemeStyles,
    // Map-specific methods - now return placeholders
    getMapStyle: () => null,
    getMapStyleUrl: () => null,
    isVectorTileTheme: () => false,
    getThemeMapConfig: () => null,
  };

  return (
    <ThemeContext.Provider value={value}>
      {children}
    </ThemeContext.Provider>
  );
};

export default ThemeContext;