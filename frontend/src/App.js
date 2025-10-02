import React, { useState, useEffect, useRef, useCallback } from 'react';
import PropTypes from 'prop-types';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from 'react-query';
import { AuthProvider, useAuth } from './components/contexts/AuthContext';
import { ThemeProvider } from './contexts/ThemeContext';
import LoginForm from './components/Auth/LoginForm';
import RegisterForm from './components/Auth/RegisterForm';
import UserDashboard from './components/Dashboard/UserDashboard';
import SearchResults from './components/SearchResults';
import DocsPage from './components/DocsPage';
import HomePage from './pages/HomePage';
import AboutPage from './pages/AboutPage';
import FAQPage from './pages/FAQPage';
import FeedbackPage from './pages/FeedbackPage';
import TermsOfService from './pages/TermsOfService';
import DatasetDetail from './pages/DatasetDetail';
import DiscoveryPage from './pages/DiscoveryPage';
import Navbar from './components/Navbar';
import ErrorBoundary from './components/ErrorBoundary';
import ReducedMotionNotice from './components/ReducedMotionNotice';
import SkipNavigation from './components/SkipNavigation';
import './App.css';
import './styles/themes.css';


/**
 * Animated Counter Component
 * Displays a counting animation when the element becomes visible
 */
function AnimatedCounter({ endValue, duration, suffix }) {
  const [count, setCount] = useState(0);
  const [isVisible, setIsVisible] = useState(false);
  const counterRef = useRef(null);

  // Memoize the intersection observer callback
  const handleIntersection = useCallback(([entry]) => {
    if (entry.isIntersecting && !isVisible) {
      setIsVisible(true);
    }
  }, [isVisible]);

  // Set up intersection observer
  useEffect(() => {
    const observer = new IntersectionObserver(handleIntersection, {
      threshold: 0.1,
    });

    const currentRef = counterRef.current;
    if (currentRef) {
      observer.observe(currentRef);
    }

    return () => {
      if (currentRef) {
        observer.unobserve(currentRef);
      }
    };
  }, [handleIntersection]);

  // Animate counter when visible
  useEffect(() => {
    if (!isVisible) return;

    // Handle string values like "Many"
    if (typeof endValue === 'string') {
      setCount(endValue);
      return;
    }

    // Handle numeric values
    if (endValue > 0) {
      const increment = endValue / (duration / 16); // 60fps
      let current = 0;
      const timer = setInterval(() => {
        current += increment;
        if (current >= endValue) {
          setCount(endValue);
          clearInterval(timer);
        } else {
          setCount(Math.floor(current));
        }
      }, 16);

      return () => clearInterval(timer);
    } else {
      // For zero values, just set directly
      setCount(endValue);
    }
  }, [isVisible, endValue, duration]);

  const formatNumber = useCallback((num) => {
    // Return strings as-is
    if (typeof num === 'string') {
      return num;
    }

    if (num >= 1000000) {
      return `${(num / 1000000).toFixed(1)}M`;
    } else if (num >= 1000) {
      return `${(num / 1000).toFixed(0)}k`;
    }
    return num.toString();
  }, []);

  return (
    <span ref={counterRef}>
      {formatNumber(count)}{suffix}
    </span>
  );
}

AnimatedCounter.propTypes = {
  endValue: PropTypes.oneOfType([PropTypes.number, PropTypes.string]).isRequired,
  duration: PropTypes.number,
  suffix: PropTypes.string,
};

AnimatedCounter.defaultProps = {
  duration: 2000,
  suffix: '',
};

// Protected Route Component
const ProtectedRoute = ({ children }) => {
  const { isAuthenticated, loading } = useAuth();
  
  if (loading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto"></div>
          <p className="mt-4 text-gray-600">Loading...</p>
        </div>
      </div>
    );
  }
  
  return isAuthenticated ? children : <Navigate to="/login" replace />;
};




// Create a QueryClient instance
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
      staleTime: 5 * 60 * 1000, // 5 minutes
    },
  },
});

// Main App Component  
function App() {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <Router
          future={{
            v7_startTransition: true,
            v7_relativeSplatPath: true
          }}
        >
          <AuthProvider>
            <ThemeProvider>
              <div className="App theme-transition bg-theme-primary text-theme-primary min-h-screen">
                <SkipNavigation />
                <nav role="navigation" aria-label="Primary navigation">
                  <Navbar />
                </nav>
                <main id="main-content" role="main" className="main-content">
                  <Routes>
                    <Route path="/" element={<HomePage />} />
                    <Route path="/about" element={<AboutPage />} />
                    <Route path="/faq" element={<FAQPage />} />
                    <Route path="/feedback" element={<FeedbackPage />} />
                    <Route path="/discover" element={<DiscoveryPage />} />
                    <Route path="/explore" element={<SearchResults />} />
                    <Route path="/dataset/:id" element={<DatasetDetail />} />
                    <Route path="/docs" element={<DocsPage />} />
                    <Route path="/terms" element={<TermsOfService />} />
                    <Route path="/login" element={<LoginForm />} />
                    <Route path="/register" element={<RegisterForm />} />
                    <Route
                      path="/dashboard"
                      element={
                        <ProtectedRoute>
                          <UserDashboard />
                        </ProtectedRoute>
                      }
                    />
                  </Routes>
                </main>
                <ReducedMotionNotice />
              </div>
            </ThemeProvider>
          </AuthProvider>
        </Router>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}

export default App;