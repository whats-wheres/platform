// Set up mocks BEFORE importing React components
const mockMatchMedia = jest.fn().mockImplementation(query => ({
  matches: false,
  media: query,
  onchange: null,
  addListener: jest.fn(),
  removeListener: jest.fn(),
  addEventListener: jest.fn(),
  removeEventListener: jest.fn(),
  dispatchEvent: jest.fn(),
}));

Object.defineProperty(window, 'matchMedia', {
  writable: true,
  value: mockMatchMedia,
});

// Mock framer-motion APIs
global.IntersectionObserver = class MockIntersectionObserver {
  constructor() {}
  observe() {}
  unobserve() {}
  disconnect() {}
};

global.ResizeObserver = class MockResizeObserver {
  constructor() {}
  observe() {}
  unobserve() {}
  disconnect() {}
};

// Mock framer-motion entirely to avoid browser API issues
jest.mock('framer-motion', () => ({
  motion: {
    div: ({ children, ...props }) => <div {...props}>{children}</div>,
  },
  AnimatePresence: ({ children }) => children,
  // Provide hook stub to satisfy components using reduced motion
  useReducedMotion: () => false,
}));

// Mock the scroll animation hooks
jest.mock('../hooks/useScrollAnimation', () => ({
  useScrollAnimation: () => ({ ref: { current: null }, isVisible: true }),
  useStaggeredAnimation: () => ({ ref: { current: null }, animationStates: [true, true, true, true] }),
  useTypewriter: () => 'Mocked typewriter text',
}));

// Mock fetch for API calls
global.fetch = jest.fn(() =>
  Promise.resolve({
    ok: false,
    status: 401,
    json: () => Promise.resolve({}),
  })
);

// Mock problematic components
jest.mock('../components/HeroSection', () => {
  return function MockHeroSection() {
    return <div data-testid="hero-section">Hero Section</div>;
  };
});

jest.mock('../components/AnimatedBackground', () => {
  return function MockAnimatedBackground() {
    return <div data-testid="animated-background">Animated Background</div>;
  };
});

jest.mock('../components/TrendingDatasets', () => {
  return function MockTrendingDatasets() {
    return <div data-testid="trending-datasets">Trending Datasets</div>;
  };
});

// Mock React.lazy to prevent Suspense issues
jest.mock('react', () => {
  const React = jest.requireActual('react');
  return {
    ...React,
    lazy: (importFunc) => {
      const Component = jest.fn(() => <div data-testid="trending-datasets">Trending Datasets</div>);
      Component.displayName = 'MockLazyComponent';
      return Component;
    },
    Suspense: ({ children }) => children,
  };
});

// Mock ThemeContext to avoid matchMedia issues
jest.mock('../contexts/ThemeContext', () => ({
  useTheme: () => ({
    theme: 'light',
    changeTheme: jest.fn(),
    isLoading: false,
    error: null,
    clearError: jest.fn(),
    getThemeInfo: () => ({ name: 'Light', icon: '☀️' }),
    availableThemes: ['light', 'dark'],
    isDark: false,
    isStealth: false,
    canAccessStealth: false,
  }),
  ThemeProvider: ({ children }) => <div>{children}</div>,
}));

// Mock AuthContext to prevent fetch calls and state updates
jest.mock('../components/contexts/AuthContext', () => ({
  useAuth: () => ({
    user: null,
    isAuthenticated: false,
    loading: false,
    error: null,
    login: jest.fn(),
    logout: jest.fn(),
    clearError: jest.fn(),
    updateThemePreference: jest.fn(),
    isPremium: false,
    canUseStealth: false,
  }),
  AuthProvider: ({ children }) => <div>{children}</div>,
}));

import React from 'react';
import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from 'react-query';
import { BrowserRouter } from 'react-router-dom';
import HomePage from '../pages/HomePage';

const createTestQueryClient = () => new QueryClient({
  defaultOptions: {
    queries: {
      retry: false,
      cacheTime: 0,
    },
  },
});

const TestWrapper = ({ children }) => {
  const queryClient = createTestQueryClient();
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        {children}
      </BrowserRouter>
    </QueryClientProvider>
  );
};

describe('HomePage', () => {
  test('renders homepage component without crashing', () => {
    render(
      <TestWrapper>
        <HomePage />
      </TestWrapper>
    );

    expect(screen.getByText(/Powerful Tools for/)).toBeInTheDocument();
    expect(screen.getByText(/Recently Added/)).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: /trending.*right now/i })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: /most.*popular.*datasets/i })).toBeInTheDocument();
  });

  test('renders features section correctly', () => {
    render(
      <TestWrapper>
        <HomePage />
      </TestWrapper>
    );

    expect(screen.getByText('Advanced Search')).toBeInTheDocument();
    expect(screen.getByText('Interactive Maps')).toBeInTheDocument();
    expect(screen.getByText('Rich Metadata')).toBeInTheDocument();
    expect(screen.getByText('Global Coverage')).toBeInTheDocument();
  });

  test('contains navigation links', () => {
    render(
      <TestWrapper>
        <HomePage />
      </TestWrapper>
    );

    expect(screen.getByRole('link', { name: /View All Datasets/ })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Explore Trending Datasets/ })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Explore All Popular Datasets/ })).toBeInTheDocument();
  });

  test('includes search functionality', () => {
    render(
      <TestWrapper>
        <HomePage />
      </TestWrapper>
    );

    expect(screen.getByText(/Search through millions of geospatial datasets/)).toBeInTheDocument();
  });
});
