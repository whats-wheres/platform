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
  const { user, isAuthenticated, updateThemePreference, isPremium, canUseStealth } = useAuth();
  const [theme, setTheme] = useState('light');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  // Initialize theme on mount and when user changes
  useEffect(() => {
    const initializeTheme = () => {
      let initialTheme = 'light';

      if (isAuthenticated && user?.theme_preference) {
        // Use user's saved preference if authenticated
        initialTheme = user.theme_preference;
      } else {
        // For non-authenticated users, try localStorage
        const savedTheme = localStorage.getItem('theme_preference');
        if (savedTheme && ['light', 'dark'].includes(savedTheme)) {
          // Only allow light/dark for non-authenticated users
          initialTheme = savedTheme;
        } else {
          // Check system preference as fallback
          const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
          initialTheme = prefersDark ? 'dark' : 'light';
        }
      }

      // Validate stealth mode access (temporarily disabled for development)
      // if (initialTheme === 'stealth' && (!isAuthenticated || !canUseStealth)) {
      //   initialTheme = 'dark'; // Fallback to dark mode
      // }

      setTheme(initialTheme);
      applyTheme(initialTheme);
    };

    initializeTheme();
  }, [user, isAuthenticated, canUseStealth]);

  // Apply theme to document
  const applyTheme = (newTheme) => {
    console.log('🎨 ThemeContext: applyTheme called with:', newTheme);
    const root = document.documentElement;
    
    console.log('🎨 Before - root classList:', root.classList.toString());
    
    // Remove existing theme classes
    root.classList.remove('light', 'dark', 'stealth');
    
    // Add new theme class
    root.classList.add(newTheme);
    
    console.log('🎨 After - root classList:', root.classList.toString());
    
    // Store in localStorage for non-authenticated users
    if (!isAuthenticated) {
      localStorage.setItem('theme_preference', newTheme);
      console.log('🎨 Stored theme in localStorage:', newTheme);
    }
  };

  // Change theme function
  const changeTheme = async (newTheme, showUpgradeModal = null) => {
    console.log('🎨 ThemeContext: changeTheme called with:', newTheme);
    setError(null);
    
    // Validate theme
    const validThemes = ['light', 'dark', 'stealth'];
    if (!validThemes.includes(newTheme)) {
      console.log('🎨 Invalid theme:', newTheme);
      setError('Invalid theme selection');
      return;
    }
    console.log('🎨 Theme is valid');

    // Check stealth mode access (temporarily disabled for development)
    // if (newTheme === 'stealth') {
    //   if (!isAuthenticated) {
    //     setError('Please sign in to access stealth mode');
    //     return;
    //   }
    //   if (!canUseStealth) {
    //     setError('Stealth mode requires premium membership');
    //     if (showUpgradeModal) {
    //       showUpgradeModal();
    //     }
    //     return;
    //   }
    // }

    try {
      setIsLoading(true);

      if (isAuthenticated) {
        // Update on server for authenticated users
        await updateThemePreference(newTheme);
      }

      // Apply theme locally
      setTheme(newTheme);
      applyTheme(newTheme);
      
      return true;
    } catch (err) {
      console.error('Theme change error:', err);
      setError(err.message || 'Failed to update theme');
      return false;
    } finally {
      setIsLoading(false);
    }
  };

  // Get theme display information
  const getThemeInfo = (themeName = theme) => {
    const themeData = {
      light: {
        name: 'Light',
        description: 'Clean and bright interface',
        icon: '☀️',
        available: true,
      },
      dark: {
        name: 'Dark',
        description: 'Easy on the eyes in low light',
        icon: '🌙',
        available: true,
      },
      stealth: {
        name: 'Stealth',
        description: 'Ultra-dark with black map tiles',
        icon: '🥷',
        available: true, // Temporarily enabled for development
        premium: true,
      },
    };

    return themeData[themeName] || themeData.light;
  };

  // Listen for system theme changes
  useEffect(() => {
    if (!isAuthenticated && theme === 'light') {
      const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
      const handleChange = (e) => {
        const newTheme = e.matches ? 'dark' : 'light';
        setTheme(newTheme);
        applyTheme(newTheme);
      };

      mediaQuery.addEventListener('change', handleChange);
      return () => mediaQuery.removeEventListener('change', handleChange);
    }
  }, [isAuthenticated, theme]);

  const value = {
    theme,
    setTheme: changeTheme,
    changeTheme,
    isLoading,
    error,
    clearError: () => setError(null),
    getThemeInfo,
    availableThemes: ['light', 'dark', 'stealth'],
    isDark: theme === 'dark' || theme === 'stealth',
    isStealth: theme === 'stealth',
    canAccessStealth: true, // Temporarily enabled for development
    isPremiumRequired: !isPremium,
  };

  return (
    <ThemeContext.Provider value={value}>
      {children}
    </ThemeContext.Provider>
  );
};

export default ThemeContext;