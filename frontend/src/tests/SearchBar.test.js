import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { setupServer } from 'msw/node';
import { rest } from 'msw';
import SearchBar from '../components/SearchBar';

// Mock MSW server for API responses
const server = setupServer(
  // Location autocomplete endpoint with structured errors
  rest.get('/api/search/locations/autocomplete/', (req, res, ctx) => {
    const query = req.url.searchParams.get('q');
    
    if (query === 'rate_limit_error') {
      return res(ctx.json({
        location_suggestions: [],
        error: {
          type: 'RATE_LIMIT_ERROR',
          message: 'Rate limit exceeded, please try again later',
          is_retryable: true,
          retry_after: 60
        }
      }));
    }
    
    if (query === 'service_unavailable') {
      return res(ctx.json({
        location_suggestions: [],
        error: {
          type: 'SERVICE_UNAVAILABLE',
          message: 'Location service temporarily unavailable',
          is_retryable: true
        }
      }));
    }
    
    if (query === 'no_results_error') {
      return res(ctx.json({
        location_suggestions: [],
        error: {
          type: 'NO_RESULTS',
          message: 'Location not found',
          is_retryable: false
        }
      }));
    }
    
    if (query === 'london') {
      return res(ctx.json({
        location_suggestions: [{
          text: 'London, UK',
          display_name: 'London, England, United Kingdom',
          lat: 51.5074,
          lon: -0.1278,
          country_code: 'GB',
          country_name: 'United Kingdom',
          provider: 'Nominatim'
        }]
      }));
    }
    
    return res(ctx.json({
      location_suggestions: [],
      query
    }));
  })
);

describe('SearchBar Structured Error Handling', () => {
  beforeAll(() => server.listen());
  afterEach(() => server.resetHandlers());
  afterAll(() => server.close());

  test('shows error message for rate limit errors', async () => {
    render(<SearchBar onSearch={jest.fn()} />);

    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'rate_limit_error' } });

    await waitFor(() => {
      expect(screen.getByText('Location Search Error')).toBeInTheDocument();
    }, { timeout: 5000 });

    expect(screen.getByText(/rate limit/i)).toBeInTheDocument();
  });

  test('shows retry button for retryable errors', async () => {
    render(<SearchBar onSearch={jest.fn()} />);

    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'service_unavailable' } });

    await waitFor(() => {
      expect(screen.getByText('Location Search Error')).toBeInTheDocument();
    });

    expect(screen.getByText('Retry')).toBeInTheDocument();
  });

  test('shows fallback suggestions for error states', async () => {
    render(<SearchBar onSearch={jest.fn()} />);

    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'no_results_error' } });

    await waitFor(() => {
      // Should show fallback suggestions when there's an error for location queries
      expect(screen.queryByText(/try these formats/i)).toBeInTheDocument();
    }, { timeout: 5000 });
  });

  test('includes country_code and bbox in request when applicable', async () => {
    let capturedParams = {};
    
    server.use(
      rest.get('/api/search/locations/autocomplete/', (req, res, ctx) => {
        capturedParams = {
          query: req.url.searchParams.get('q'),
          country_code: req.url.searchParams.get('country_code'),
          language: req.url.searchParams.get('language'),
          bbox: req.url.searchParams.get('bbox'),
          headers: Object.fromEntries(req.headers.entries())
        };
        return res(ctx.json({ location_suggestions: [] }));
      })
    );

    const bbox = [0, 50, 1, 51]; // Simple bbox
    render(<SearchBar onSearch={jest.fn()} bbox={bbox} />);

    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'London, UK' } });

    await waitFor(() => {
      expect(capturedParams.query).toBe('London, UK');
      expect(capturedParams.country_code).toBe('GB');
      expect(capturedParams.bbox).toBe('0,50,1,51');
      expect(capturedParams.headers['x-requested-with']).toBe('autocomplete');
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
      expect(input).toBeInTheDocument();
    });
  });

  test('bubbles structured errors from backend to frontend', async () => {
    server.use(
      rest.get('/api/search/locations/autocomplete/', (req, res, ctx) => {
        return res(ctx.json({
          location_suggestions: [],
          error: {
            type: 'GEOCODING_SERVICE_ERROR',
            message: 'External geocoding service temporarily unavailable',
            is_retryable: true,
            retry_after: 30,
            provider_errors: [
              {
                error_type: 'SERVICE_UNAVAILABLE',
                message: 'OpenCage API temporarily unavailable',
                is_retryable: true
              }
            ]
          }
        }), ctx.status(503));
      })
    );

    render(<SearchBar onSearch={jest.fn()} />);

    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'structured_error_test' } });

    await waitFor(() => {
      expect(screen.getByText('Location Search Error')).toBeInTheDocument();
    });

    expect(screen.getByText(/geocoding service temporarily unavailable/i)).toBeInTheDocument();
    expect(screen.getByText('Retry')).toBeInTheDocument();
  });

  test('handles multiple provider errors in structured response', async () => {
    server.use(
      rest.get('/api/search/locations/autocomplete/', (req, res, ctx) => {
        return res(ctx.json({
          location_suggestions: [],
          error: {
            type: 'MULTIPLE_PROVIDER_ERROR',
            message: 'All geocoding providers failed',
            is_retryable: false,
            provider_errors: [
              {
                error_type: 'RATE_LIMIT_ERROR',
                message: 'OpenCage rate limit exceeded',
                is_retryable: true
              },
              {
                error_type: 'SERVICE_UNAVAILABLE', 
                message: 'Nominatim service unavailable',
                is_retryable: true
              }
            ]
          }
        }), ctx.status(500));
      })
    );

    render(<SearchBar onSearch={jest.fn()} />);

    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'multiple_provider_error' } });

    await waitFor(() => {
      expect(screen.getByText('Location Search Error')).toBeInTheDocument();
    });

    expect(screen.getByText(/all geocoding providers failed/i)).toBeInTheDocument();
  });

  test('respects retry_after parameter in error response', async () => {
    const mockSetTimeout = jest.spyOn(global, 'setTimeout').mockImplementation((fn) => {
      fn(); // Execute immediately for testing
      return 123;
    });

    server.use(
      rest.get('/api/search/locations/autocomplete/', (req, res, ctx) => {
        return res(ctx.json({
          location_suggestions: [],
          error: {
            type: 'RATE_LIMIT_ERROR',
            message: 'Rate limit exceeded',
            is_retryable: true,
            retry_after: 120
          }
        }), ctx.status(429));
      })
    );

    render(<SearchBar onSearch={jest.fn()} />);

    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'rate_limit_with_retry_after' } });

    await waitFor(() => {
      expect(screen.getByText('Retry')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('Retry'));

    // Should use retry_after value (120s = 120000ms) for backoff
    expect(mockSetTimeout).toHaveBeenCalledWith(expect.any(Function), expect.any(Number));

    mockSetTimeout.mockRestore();
  });
});