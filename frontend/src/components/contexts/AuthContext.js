import React, { createContext, useContext, useState, useEffect, useMemo, useCallback } from 'react';
import apiClient from '../../utils/api';

const AuthContext = createContext();

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const checkAuthStatus = useCallback(async () => {
    try {
      const response = await apiClient.get('/users/profile/');
      setUser(response.data);
    } catch (error) {
      console.error('Auth check failed:', error);
      if (error.response?.status === 401) {
        // Not authenticated
        setUser(null);
      } else {
        setUser(null);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  const initializeApp = useCallback(async () => {
    // First get CSRF token
    try {
      await apiClient.get('/users/csrf-token/');
    } catch (error) {
      console.error('Failed to initialize CSRF token:', error);
    }
    
    // Then check auth status
    checkAuthStatus();
  }, [checkAuthStatus]);

  useEffect(() => {
    // Initialize CSRF token and check auth status
    initializeApp();
  }, [initializeApp]);



  const login = useCallback(async (username, password) => {
    setLoading(true);
    setError(null);

    try {
      const response = await apiClient.post('/users/login/', { username, password });
      
      // Set user data (tokens are now in httpOnly cookies)
      setUser(response.data.user);

      return { success: true };
    } catch (error) {
      const errorMessage = error.response?.status === 423 
        ? 'Account temporarily locked due to multiple failed login attempts'
        : error.response?.data?.error || 'Login failed';
      
      setError(errorMessage);
      return { success: false, error: errorMessage };
    } finally {
      setLoading(false);
    }
  }, []);

  const register = useCallback(async (userData) => {
    setLoading(true);
    setError(null);

    try {
      const response = await apiClient.post('/users/register/', userData);
      return { success: true, message: response.data.message };
    } catch (error) {
      const errorMessage = error.response?.data?.message || 'Registration failed';
      setError(errorMessage);
      return { success: false, error: errorMessage };
    } finally {
      setLoading(false);
    }
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiClient.post('/users/logout/');
    } catch (error) {
      console.error('Logout request failed:', error);
    }

    // Clear user state regardless of API call success
    setUser(null);
    setError(null);
  }, []);

  const updateProfile = useCallback(async (profileData) => {
    setError(null);

    try {
      const response = await apiClient.patch('/users/profile/', profileData);
      setUser(response.data);
      return { success: true };
    } catch (error) {
      const errorMessage = error.response?.data?.message || 'Profile update failed';
      setError(errorMessage);
      return { success: false, error: errorMessage };
    }
  }, []);

  // Helper function to make authenticated API calls
  const authenticatedFetch = useCallback(async (url, options = {}) => {
    try {
      const response = await apiClient({
        url,
        ...options,
      });
      return response;
    } catch (error) {
      if (error.response?.status === 401) {
        // Token expired, user needs to log in again
        setUser(null);
        throw new Error('Authentication expired. Please log in again.');
      }
      throw error;
    }
  }, []);

  const value = useMemo(() => ({
    user,
    loading,
    error,
    login,
    register,
    logout,
    updateProfile,
    authenticatedFetch,
    isAuthenticated: !!user,
    subscriptionTier: user?.subscription_tier || 'free'
  }), [user, loading, error, login, register, logout, updateProfile, authenticatedFetch]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};