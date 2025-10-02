import axios from 'axios';

// Dynamic import to avoid circular dependency
let supabase = null;

const getSupabase = async () => {
  if (!supabase) {
    const { supabase: sb } = await import('../lib/supabase');
    supabase = sb;
  }
  return supabase;
};

const apiClient = axios.create({
  baseURL: process.env.REACT_APP_API_BASE_URL || 'http://localhost/api',
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
  withCredentials: true  // Keep for backward compatibility during transition
});

// Add CSRF token to requests (for Django endpoints that still need it)
const getCsrfToken = () => {
  const match = document.cookie.match(/(^|;)\s*csrftoken=([^;]+)/);
  return match ? decodeURIComponent(match[2]) : null;
};

apiClient.interceptors.request.use(
  async (config) => {
    try {
      // Check if this is a Supabase auth endpoint
      const isSupabaseAuthEndpoint = config.url?.startsWith('/auth/');

      if (isSupabaseAuthEndpoint) {
        // Use Supabase JWT token for auth endpoints
        const sb = await getSupabase();
        const { data: { session }, error } = await sb.auth.getSession();

        if (error) {
          console.warn('Error getting Supabase session:', error);
        } else if (session?.access_token) {
          config.headers.Authorization = `Bearer ${session.access_token}`;
        }
      } else {
        // Use Django CSRF token for legacy endpoints
        const csrfToken = getCsrfToken();
        if (csrfToken) {
          config.headers['X-CSRFToken'] = csrfToken;
        }
      }

      return config;
    } catch (error) {
      console.warn('Error in request interceptor:', error);
      return config;
    }
  },
  (error) => Promise.reject(error)
);

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    const isSupabaseAuthEndpoint = originalRequest.url?.startsWith('/auth/');

    if (error.response?.status === 401 && !originalRequest._retry && isSupabaseAuthEndpoint) {
      originalRequest._retry = true;

      try {
        // Try to refresh the Supabase session
        const sb = await getSupabase();
        const { data: { session }, error: refreshError } = await sb.auth.refreshSession();

        if (refreshError) {
          console.error('Session refresh failed:', refreshError);
          await sb.auth.signOut();
          return Promise.reject(error);
        }

        if (session?.access_token) {
          // Retry the original request with new token
          originalRequest.headers.Authorization = `Bearer ${session.access_token}`;
          return apiClient(originalRequest);
        }
      } catch (refreshError) {
        console.error('Token refresh failed:', refreshError);
      }
    }

    if (error.response?.status === 401) {
      // Don't redirect immediately - let AuthContext handle it
      console.error('Authentication required');
    }

    return Promise.reject(error);
  }
);

export default apiClient;