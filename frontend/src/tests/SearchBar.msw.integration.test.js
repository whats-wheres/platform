import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { setupServer } from 'msw/node';
import { rest } from 'msw';
import SearchBar from '../components/SearchBar';

// Mock MSW server for API responses
const server = setupServer(
  // Location autocomplete endpoint
  rest.get('/api/search/locations/autocomplete/', (req, res, ctx) => {
    const query = req.url.searchParams.get('q');
    const countryCode = req.url.searchParams.get('country_code');
    
    if (query === 'london') {
      return res(ctx.json({
        location_suggestions: [
          {
            text: 'London, UK',
            display_name: 'London, Greater London, England, United Kingdom',
            lat: 51.5074,
            lon: -0.1278,
            country_code: 'GB',
            country_name: 'United Kingdom',
            provider: 'Nominatim',
            confidence_score: 0.9,
            place_type: 'city',
            timezone: 'Europe/London',
            elevation: 11
          }
        ],
        query: 'london',
        country_context: countryCode || 'global',
        total_found: 1,
        search_metadata: {
          has_multiple_countries: false,
          provider_sources: ['Nominatim'],
          confidence_range: { min: 0.9, max: 0.9 }
        }
      }));
    }
    
    if (query === 'rate_limit_test') {
      return res(ctx.status(429), ctx.json({
        location_suggestions: [],
        error: {
          type: 'RATE_LIMIT_ERROR',
          message: 'Rate limit exceeded, please try again later',
          is_retryable: true,
          retry_after: 60,
          rate_limit_source: 'OpenCage'
        }
      }));
    }
    
    return res(ctx.json({
      location_suggestions: [],
      query,
      country_context: 'global',
      total_found: 0
    }));
  }),
  
  // Dataset search endpoint
  rest.get('/api/datasets/datasets/search/', (req, res, ctx) => {
    const query = req.url.searchParams.get('q');
    
    if (query === 'london') {
      return res(ctx.json({
        results: [
          {
            id: 1,
            title: 'London Transport Data',
            description: 'Transport network data for London',
            data_type: 'vector',
            data_source: { name: 'TfL' }
          }
        ]
      }));
    }
    
    return res(ctx.json({ results: [] }));
  })
);

describe('SearchBar MSW Integration Tests', () => {
  beforeAll(() => server.listen());
  afterEach(() => server.resetHandlers());
  afterAll(() => server.close());

  test('renders location suggestions from API', async () => {
    const mockOnSearch = jest.fn();
    const mockOnLocationSelect = jest.fn();

    render(
      <SearchBar 
        onSearch={mockOnSearch}
        onLocationSelect={mockOnLocationSelect}
      />
    );

    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'london' } });

    // Wait for API call and suggestions to appear
    await waitFor(() => {
      expect(screen.getByText('London, UK')).toBeInTheDocument();
    }, { timeout: 5000 });

    // Check that location metadata is displayed
    expect(screen.getByText(/Europe\/London/)).toBeInTheDocument(); // Timezone
    expect(screen.getByText(/11m/)).toBeInTheDocument(); // Elevation
    expect(screen.getByText(/90%/)).toBeInTheDocument(); // Confidence
  });

  test('handles rate limit errors with proper UI feedback', async () => {
    const mockOnSearch = jest.fn();

    render(<SearchBar onSearch={mockOnSearch} />);

    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'rate_limit_test' } });

    // Wait for error to appear
    await waitFor(() => {
      expect(screen.getByText('Location Search Error')).toBeInTheDocument();
    }, { timeout: 5000 });

    // Check for rate limit specific messaging
    expect(screen.getByText(/rate limit/i)).toBeInTheDocument();
  });

  test('calls onLocationSelect when location is clicked', async () => {
    const mockOnSearch = jest.fn();
    const mockOnLocationSelect = jest.fn();

    render(
      <SearchBar 
        onSearch={mockOnSearch}
        onLocationSelect={mockOnLocationSelect}
      />
    );

    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'london' } });

    // Wait for suggestions and click on location
    await waitFor(() => {
      expect(screen.getByText('London, UK')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('London, UK'));

    // Verify callback was called with location data
    expect(mockOnLocationSelect).toHaveBeenCalledWith(
      expect.objectContaining({
        lat: 51.5074,
        lon: -0.1278,
        country_code: 'GB',
        provider: 'Nominatim'
      })
    );
  });

  test('displays both dataset and location suggestions', async () => {
    const mockOnSearch = jest.fn();

    render(<SearchBar onSearch={mockOnSearch} />);

    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'london' } });

    // Wait for both types of suggestions
    await waitFor(() => {
      expect(screen.getByText('London, UK')).toBeInTheDocument(); // Location
      expect(screen.getByText('London Transport Data')).toBeInTheDocument(); // Dataset
    }, { timeout: 5000 });
  });

  test('sends correct API parameters including language and country_code', async () => {
    let capturedParams = {};
    
    server.use(
      rest.get('/api/search/locations/autocomplete/', (req, res, ctx) => {
        capturedParams = {
          query: req.url.searchParams.get('q'),
          country_code: req.url.searchParams.get('country_code'),
          language: req.url.searchParams.get('language'),
          limit: req.url.searchParams.get('limit')
        };
        return res(ctx.json({ location_suggestions: [] }));
      })
    );

    render(<SearchBar onSearch={jest.fn()} />);

    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'Paris, France' } });

    await waitFor(() => {
      expect(capturedParams.query).toBe('Paris, France');
      expect(capturedParams.country_code).toBe('FR'); // Should detect France
      expect(capturedParams.language).toBeDefined(); // Should include language
      expect(capturedParams.limit).toBe('3');
    }, { timeout: 3000 });
  });

  test('handles network errors gracefully', async () => {
    server.use(
      rest.get('/api/search/locations/autocomplete/', (req, res, ctx) => {
        return res.networkError('Failed to connect');
      })
    );

    render(<SearchBar onSearch={jest.fn()} />);

    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'network_error_test' } });

    // Should not crash and should handle the error
    await waitFor(() => {
      // The component should still be functional
      expect(input).toBeInTheDocument();
    });
  });

  test('preserves suggestion order correctly', async () => {
    server.use(
      rest.get('/api/search/locations/autocomplete/', (req, res, ctx) => {
        return res(ctx.json({
          location_suggestions: [
            { text: 'First Location', lat: 1, lon: 1, provider: 'Test1' },
            { text: 'Second Location', lat: 2, lon: 2, provider: 'Test2' },
            { text: 'Third Location', lat: 3, lon: 3, provider: 'Test3' }
          ]
        }));
      })
    );

    render(<SearchBar onSearch={jest.fn()} />);

    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'order_test' } });

    await waitFor(() => {
      const suggestions = screen.getAllByText(/Location$/);
      expect(suggestions[0]).toHaveTextContent('First Location');
      expect(suggestions[1]).toHaveTextContent('Second Location');
      expect(suggestions[2]).toHaveTextContent('Third Location');
    });
  });
});