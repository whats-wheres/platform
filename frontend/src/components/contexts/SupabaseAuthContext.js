import React, { createContext, useContext, useState, useEffect, useMemo, useCallback } from 'react';
import { supabase } from '../../lib/supabase';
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
  const [session, setSession] = useState(null);
  const [userProfile, setUserProfile] = useState(null);
  const [subscription, setSubscription] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Load user profile data from Django backend
  const loadUserProfile = useCallback(async (userId) => {
    try {
      const response = await apiClient.get('/auth/profile/');
      setUserProfile(response.data);
      return response.data;
    } catch (error) {
      console.error('Failed to load user profile:', error);
      setUserProfile(null);
      return null;
    }
  }, []);

  // Load subscription data
  const loadSubscription = useCallback(async (userId) => {
    try {
      const response = await apiClient.get('/auth/subscription/');
      setSubscription(response.data);
      return response.data;
    } catch (error) {
      console.error('Failed to load subscription:', error);
      setSubscription(null);
      return null;
    }
  }, []);

  // Initialize auth state
  useEffect(() => {
    let mounted = true;

    const initializeAuth = async () => {
      try {
        // Get initial session
        const { data: { session: initialSession }, error } = await supabase.auth.getSession();

        if (error) {
          console.error('Error getting session:', error);
          if (mounted) {
            setError(error.message);
            setLoading(false);
          }
          return;
        }

        if (initialSession && mounted) {
          setSession(initialSession);
          setUser(initialSession.user);

          // Load additional user data
          await Promise.all([
            loadUserProfile(initialSession.user.id),
            loadSubscription(initialSession.user.id)
          ]);
        }

        if (mounted) {
          setLoading(false);
        }
      } catch (error) {
        console.error('Auth initialization error:', error);
        if (mounted) {
          setError(error.message);
          setLoading(false);
        }
      }
    };

    initializeAuth();

    // Listen for auth changes
    const { data: { subscription: authSubscription } } = supabase.auth.onAuthStateChange(
      async (event, session) => {
        if (!mounted) return;

        console.log('Auth state changed:', event, session?.user?.email);

        setSession(session);
        setUser(session?.user ?? null);
        setError(null);

        if (session?.user) {
          // User signed in, load profile data
          await Promise.all([
            loadUserProfile(session.user.id),
            loadSubscription(session.user.id)
          ]);
        } else {
          // User signed out, clear profile data
          setUserProfile(null);
          setSubscription(null);
        }

        setLoading(false);
      }
    );

    return () => {
      mounted = false;
      authSubscription?.unsubscribe();
    };
  }, [loadUserProfile, loadSubscription]);

  const signUp = useCallback(async (email, password, options = {}) => {
    setLoading(true);
    setError(null);

    try {
      const { data, error } = await supabase.auth.signUp({
        email,
        password,
        options: {
          data: {
            full_name: options.fullName || '',
            organisation: options.organisation || '',
            ...options.data
          }
        }
      });

      if (error) {
        setError(error.message);
        return { success: false, error: error.message };
      }

      // Check if email confirmation is required
      if (data.user && !data.session) {
        return {
          success: true,
          requiresConfirmation: true,
          message: 'Registration successful! Please check your email to verify your account.'
        };
      }

      return { success: true, user: data.user };
    } catch (error) {
      const errorMessage = error.message || 'Registration failed';
      setError(errorMessage);
      return { success: false, error: errorMessage };
    } finally {
      setLoading(false);
    }
  }, []);

  const signIn = useCallback(async (email, password) => {
    setLoading(true);
    setError(null);

    try {
      const { data, error } = await supabase.auth.signInWithPassword({
        email,
        password
      });

      if (error) {
        setError(error.message);
        return { success: false, error: error.message };
      }

      return { success: true, user: data.user };
    } catch (error) {
      const errorMessage = error.message || 'Login failed';
      setError(errorMessage);
      return { success: false, error: errorMessage };
    } finally {
      setLoading(false);
    }
  }, []);

  const signOut = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      const { error } = await supabase.auth.signOut();

      if (error) {
        console.error('Sign out error:', error);
        setError(error.message);
        return { success: false, error: error.message };
      }

      // Clear all user state
      setUser(null);
      setSession(null);
      setUserProfile(null);
      setSubscription(null);

      return { success: true };
    } catch (error) {
      const errorMessage = error.message || 'Logout failed';
      console.error('Sign out error:', error);
      setError(errorMessage);
      return { success: false, error: errorMessage };
    } finally {
      setLoading(false);
    }
  }, []);

  const resetPassword = useCallback(async (email) => {
    setError(null);

    try {
      const { error } = await supabase.auth.resetPasswordForEmail(email, {
        redirectTo: `${window.location.origin}/reset-password`
      });

      if (error) {
        setError(error.message);
        return { success: false, error: error.message };
      }

      return {
        success: true,
        message: 'Password reset email sent. Please check your inbox.'
      };
    } catch (error) {
      const errorMessage = error.message || 'Password reset failed';
      setError(errorMessage);
      return { success: false, error: errorMessage };
    }
  }, []);

  const updatePassword = useCallback(async (newPassword) => {
    setError(null);

    try {
      const { error } = await supabase.auth.updateUser({
        password: newPassword
      });

      if (error) {
        setError(error.message);
        return { success: false, error: error.message };
      }

      return { success: true, message: 'Password updated successfully' };
    } catch (error) {
      const errorMessage = error.message || 'Password update failed';
      setError(errorMessage);
      return { success: false, error: errorMessage };
    }
  }, []);

  const updateProfile = useCallback(async (profileData) => {
    setError(null);

    try {
      // Update auth user metadata if needed
      const authUpdates = {};
      if (profileData.full_name) {
        authUpdates.data = { full_name: profileData.full_name };
      }
      if (profileData.email && profileData.email !== user?.email) {
        authUpdates.email = profileData.email;
      }

      if (Object.keys(authUpdates).length > 0) {
        const { error: authError } = await supabase.auth.updateUser(authUpdates);
        if (authError) {
          setError(authError.message);
          return { success: false, error: authError.message };
        }
      }

      // Update profile in Django backend
      const response = await apiClient.patch('/auth/profile/', profileData);
      setUserProfile(response.data);

      return { success: true, profile: response.data };
    } catch (error) {
      const errorMessage = error.response?.data?.error || error.message || 'Profile update failed';
      setError(errorMessage);
      return { success: false, error: errorMessage };
    }
  }, [user]);

  const refreshUserData = useCallback(async () => {
    if (user) {
      await Promise.all([
        loadUserProfile(user.id),
        loadSubscription(user.id)
      ]);
    }
  }, [user, loadUserProfile, loadSubscription]);

  // Get current usage statistics
  const getUsageStats = useCallback(async (month = null) => {
    if (!user) return null;

    try {
      const url = month ? `/auth/usage/?month=${month}` : '/auth/usage/';
      const response = await apiClient.get(url);
      return response.data;
    } catch (error) {
      console.error('Failed to load usage stats:', error);
      return null;
    }
  }, [user]);

  // Check if user has exceeded limits
  const checkLimits = useCallback(async () => {
    if (!user) return null;

    try {
      const response = await apiClient.get('/auth/usage/limits/');
      return response.data;
    } catch (error) {
      console.error('Failed to check limits:', error);
      return null;
    }
  }, [user]);

  // Update communication preferences
  const updatePreferences = useCallback(async (preferences) => {
    if (!user) return { success: false, error: 'Not authenticated' };

    try {
      const response = await apiClient.patch('/auth/preferences/', preferences);
      return { success: true, preferences: response.data };
    } catch (error) {
      const errorMessage = error.response?.data?.error || 'Failed to update preferences';
      return { success: false, error: errorMessage };
    }
  }, [user]);

  // Helper function for authenticated API calls
  const authenticatedFetch = useCallback(async (url, options = {}) => {
    if (!session?.access_token) {
      throw new Error('No authentication token available');
    }

    try {
      const response = await apiClient({
        url,
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          ...options.headers
        },
        ...options,
      });
      return response;
    } catch (error) {
      if (error.response?.status === 401) {
        // Token expired, try to refresh
        const { error: refreshError } = await supabase.auth.refreshSession();
        if (refreshError) {
          setError('Authentication expired. Please log in again.');
          await signOut();
        }
      }
      throw error;
    }
  }, [session, signOut]);

  const value = useMemo(() => ({
    // Auth state
    user,
    session,
    userProfile,
    subscription,
    loading,
    error,

    // Auth methods
    signUp,
    signIn,
    signOut,
    resetPassword,
    updatePassword,

    // Profile methods
    updateProfile,
    refreshUserData,

    // Usage and preferences
    getUsageStats,
    checkLimits,
    updatePreferences,

    // Utility methods
    authenticatedFetch,

    // Computed properties
    isAuthenticated: !!user,
    isEmailVerified: user?.email_confirmed_at ? true : false,
    subscriptionTier: subscription?.tier || 'free',
    hasApiAccess: subscription?.tier && ['starter', 'pro', 'enterprise'].includes(subscription.tier),
    isPremium: subscription?.tier && ['starter', 'pro', 'enterprise'].includes(subscription.tier),

    // Profile data shortcuts
    fullName: userProfile?.full_name || user?.user_metadata?.full_name || '',
    organisation: userProfile?.organisation || '',
    apiKey: userProfile?.api_key || '',
    themePreference: userProfile?.theme_preference || 'light'
  }), [
    user, session, userProfile, subscription, loading, error,
    signUp, signIn, signOut, resetPassword, updatePassword,
    updateProfile, refreshUserData, getUsageStats, checkLimits,
    updatePreferences, authenticatedFetch
  ]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};