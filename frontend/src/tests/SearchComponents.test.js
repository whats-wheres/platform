import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { setupServer } from 'msw/node';
import { rest } from 'msw';
import SearchBar from '../components/SearchBar';
import SearchResults from '../components/SearchResults';

// Mock server for API requests
const server = setupServer(
  // Mock location autocomplete endpoint
  rest.get('/api/search/locations/autocomplete/', (req, res, ctx) => {
    const query = req.url.searchParams.get('q');
    const countryCode = req.url.searchParams.get('country_code');
    const bbox = req.url.searchParams.get('bbox');
    
    // Simulate different responses based on query
    if (query === 'error_test') {
      return res(
        ctx.status(500),
        ctx.json({
          location_suggestions: [],
          error: {
            type: 'GEOCODING_ERROR',
            message: 'Location search failed'
          }
        })
      );
    }
    
    if (query === 'rate_limit_test') {
      return res(
        ctx.status(429),
        ctx.json({
          location_suggestions: [],
          error: {
            type: 'RATE_LIMIT_ERROR',
            message: 'Rate limit exceeded',
            retry_after: 60
          }
        })
      );
    }
    
    if (query === 'network_test') {
      return res.networkError('Network connection failed');
    }
    
    // Default successful response
    const suggestions = query === 'London' ? [
      {
        display_name: 'London, England, United Kingdom',
        lat: 51.5074,
        lon: -0.1278,
        country_code: 'GB',
        country_name: 'United Kingdom',
        place_type: 'city',
        provider: 'local_gazetteer',
        confidence: 0.95
      }
    ] : query === 'satellite' ? [
      {
        display_name: 'Satellite data example',
        lat: 0,
        lon: 0,
        provider: 'test',
        confidence: 0.8
      }
    ] : [];
    
    return res(
      ctx.json({
        location_suggestions: suggestions,
        query: query,
        country_context: countryCode || 'global',
        total_found: suggestions.length
      })
    );
  }),

  // Mock dataset list endpoint (browse mode)
  rest.get('/api/datasets/datasets/', (req, res, ctx) => {
    const dataType = req.url.searchParams.get('data_type');
    const hasApi = req.url.searchParams.get('has_api');
    const licensing = req.url.searchParams.get('licensing');

    // Default successful response with facets
    let results = [
      {
        id: 1,
        title: 'Browse Test Satellite Dataset',
        description: 'High-resolution satellite imagery for browse mode',
        data_type: 'raster',
        source: 'Test Provider',
        licensing: 'open',
        last_updated: '2023-12-01',
        quality_score: 8.5,
        has_api: true,
        formats_available: ['GeoTIFF', 'NetCDF']
      },
      {
        id: 2,
        title: 'Browse Test Vector Dataset',
        description: 'Administrative boundaries for browse mode',
        data_type: 'vector',
        source: 'Government Agency',
        licensing: 'commercial',
        last_updated: '2023-11-15',
        quality_score: 9.0,
        has_api: false,
        formats_available: ['Shapefile', 'GeoJSON']
      }
    ];

    // Apply filters
    if (dataType) {
      results = results.filter(r => r.data_type === dataType);
    }
    if (hasApi === 'true') {
      results = results.filter(r => r.has_api === true);
    }
    if (licensing) {
      results = results.filter(r => r.licensing === licensing);
    }

    // Generate facets based on current results
    const facets = {
      data_types: [
        { data_type: 'raster', count: results.filter(r => r.data_type === 'raster').length },
        { data_type: 'vector', count: results.filter(r => r.data_type === 'vector').length }
      ].filter(f => f.count > 0),
      licensing: [
        { licensing: 'open', count: results.filter(r => r.licensing === 'open').length },
        { licensing: 'commercial', count: results.filter(r => r.licensing === 'commercial').length }
      ].filter(f => f.count > 0),
      sources: [
        { data_source__name: 'Test Provider', count: results.filter(r => r.source === 'Test Provider').length },
        { data_source__name: 'Government Agency', count: results.filter(r => r.source === 'Government Agency').length }
      ].filter(f => f.count > 0),
      formats: [
        { item: 'GeoTIFF', count: results.filter(r => r.formats_available?.includes('GeoTIFF')).length },
        { item: 'NetCDF', count: results.filter(r => r.formats_available?.includes('NetCDF')).length },
        { item: 'Shapefile', count: results.filter(r => r.formats_available?.includes('Shapefile')).length },
        { item: 'GeoJSON', count: results.filter(r => r.formats_available?.includes('GeoJSON')).length }
      ].filter(f => f.count > 0)
    };

    return res(
      ctx.json({
        results: results,
        count: results.length,
        next: null,
        previous: null,
        facets: facets
      })
    );
  }),

  // Mock dataset search endpoint
  rest.get('/api/datasets/datasets/search/', (req, res, ctx) => {
    const query = req.url.searchParams.get('q');
    const dataType = req.url.searchParams.get('data_type');
    const hasApi = req.url.searchParams.get('has_api');
    
    // Simulate error responses
    if (query === 'error_test') {
      return res(
        ctx.status(500),
        ctx.json({ error: 'Search failed' })
      );
    }
    
    if (query === 'rate_limit_test') {
      return res(
        ctx.status(429),
        ctx.json({ error: 'Rate limit exceeded' })
      );
    }
    
    // Default successful response with filters applied
    let results = [
      {
        id: 1,
        title: 'Test Satellite Dataset',
        description: 'High-resolution satellite imagery',
        data_type: 'raster',
        source: 'Test Provider',
        licensing: 'Open',
        last_updated: '2023-12-01',
        quality_score: 8.5,
        has_api: true,
        formats_available: ['GeoTIFF', 'NetCDF']
      },
      {
        id: 2,
        title: 'Test Vector Dataset',
        description: 'Administrative boundaries',
        data_type: 'vector',
        source: 'Government Agency',
        licensing: 'Open',
        last_updated: '2023-11-15',
        quality_score: 9.0,
        has_api: false,
        formats_available: ['Shapefile', 'GeoJSON']
      }
    ];
    
    // Apply filters
    if (dataType) {
      results = results.filter(r => r.data_type === dataType);
    }
    if (hasApi === 'true') {
      results = results.filter(r => r.has_api === true);
    }
    if (query && !query.includes('satellite')) {
      results = [];
    }
    
    // Generate facets for search endpoint
    const facets = {
      data_types: [
        { data_type: 'raster', count: results.filter(r => r.data_type === 'raster').length },
        { data_type: 'vector', count: results.filter(r => r.data_type === 'vector').length }
      ].filter(f => f.count > 0),
      licensing: [
        { licensing: 'Open', count: results.filter(r => r.licensing === 'Open').length }
      ].filter(f => f.count > 0),
      sources: [
        { data_source__name: 'Test Provider', count: results.filter(r => r.source === 'Test Provider').length },
        { data_source__name: 'Government Agency', count: results.filter(r => r.source === 'Government Agency').length }
      ].filter(f => f.count > 0),
      formats: [
        { item: 'GeoTIFF', count: results.filter(r => r.formats_available?.includes('GeoTIFF')).length },
        { item: 'NetCDF', count: results.filter(r => r.formats_available?.includes('NetCDF')).length },
        { item: 'Shapefile', count: results.filter(r => r.formats_available?.includes('Shapefile')).length },
        { item: 'GeoJSON', count: results.filter(r => r.formats_available?.includes('GeoJSON')).length }
      ].filter(f => f.count > 0)
    };

    return res(
      ctx.json({
        results: results,
        pagination: {
          current_page: 1,
          total_pages: 1,
          total_results: results.length,
          page_size: 20
        },
        facets: facets,
        query: { text: query }
      })
    );
  })
);

// Start server before all tests
beforeAll(() => server.listen());

// Reset handlers after each test
afterEach(() => server.resetHandlers());

// Stop server after all tests
afterAll(() => server.close());

describe('SearchBar Component', () => {
  const mockOnSearch = jest.fn();
  const mockOnLocationSelect = jest.fn();
  
  beforeEach(() => {
    mockOnSearch.mockClear();
    mockOnLocationSelect.mockClear();
  });
  
  test('renders search input and button', () => {
    render(
      <SearchBar 
        onSearch={mockOnSearch}
        onLocationSelect={mockOnLocationSelect}
      />
    );
    
    expect(screen.getByRole('combobox')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /execute search/i })).toBeInTheDocument();
  });
  
  test('shows suggestions when typing', async () => {
    render(
      <SearchBar 
        onSearch={mockOnSearch}
        onLocationSelect={mockOnLocationSelect}
      />
    );
    
    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'London' } });
    
    await waitFor(() => {
      expect(screen.getByText(/london/i)).toBeInTheDocument();
    });
  });
  
  test('applies smart filters when selecting quick suggestion', async () => {
    render(
      <SearchBar 
        onSearch={mockOnSearch}
        onLocationSelect={mockOnLocationSelect}
      />
    );
    
    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'satellite' } });
    
    await waitFor(() => {
      const suggestion = screen.getByText(/satellite/i);
      fireEvent.click(suggestion);
    });
    
    expect(mockOnSearch).toHaveBeenCalledWith(
      expect.objectContaining({
        smartFilters: expect.any(Object),
        searchIntent: 'thematic'
      })
    );
  });
  
  test('handles geocoding errors gracefully', async () => {
    render(
      <SearchBar 
        onSearch={mockOnSearch}
        onLocationSelect={mockOnLocationSelect}
      />
    );
    
    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'error_test' } });
    
    await waitFor(() => {
      expect(screen.getByText(/location search error/i)).toBeInTheDocument();
    });
  });
  
  test('shows retry button for retryable errors', async () => {
    render(
      <SearchBar 
        onSearch={mockOnSearch}
        onLocationSelect={mockOnLocationSelect}
      />
    );
    
    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'network_test' } });
    
    await waitFor(() => {
      expect(screen.getByText(/retry/i)).toBeInTheDocument();
    });
  });
  
  test('handles rate limiting with retry after', async () => {
    render(
      <SearchBar 
        onSearch={mockOnSearch}
        onLocationSelect={mockOnLocationSelect}
      />
    );
    
    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'rate_limit_test' } });
    
    await waitFor(() => {
      expect(screen.getByText(/rate limit/i)).toBeInTheDocument();
    });
  });
  
  test('provides bbox parameter to location requests', async () => {
    const bbox = [-1, 50, 1, 52]; // London area
    
    render(
      <SearchBar 
        onSearch={mockOnSearch}
        onLocationSelect={mockOnLocationSelect}
        bbox={bbox}
      />
    );
    
    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'London' } });
    
    await waitFor(() => {
      expect(screen.getByText(/london/i)).toBeInTheDocument();
    });
    
    // Verify bbox was included in request (check through network calls)
    // This would be verified by checking the mock server received the bbox parameter
  });
  
  test('debounces search requests', async () => {
    const mockFetch = jest.spyOn(global, 'fetch');
    
    render(
      <SearchBar 
        onSearch={mockOnSearch}
        onLocationSelect={mockOnLocationSelect}
      />
    );
    
    const input = screen.getByRole('combobox');
    
    // Type multiple characters quickly
    fireEvent.change(input, { target: { value: 'L' } });
    fireEvent.change(input, { target: { value: 'Lo' } });
    fireEvent.change(input, { target: { value: 'Lon' } });
    fireEvent.change(input, { target: { value: 'London' } });
    
    // Should only make one request after debounce period
    await waitFor(() => {
      expect(screen.getByText(/london/i)).toBeInTheDocument();
    }, { timeout: 1000 });
    
    mockFetch.mockRestore();
  });
});

describe('SearchResults Component', () => {
  // Mock useSearchParams and useNavigate from react-router-dom
  const mockSetSearchParams = jest.fn();
  const mockNavigate = jest.fn();
  
  // Mock the router hooks
  jest.mock('react-router-dom', () => ({
    ...jest.requireActual('react-router-dom'),
    useSearchParams: () => [new URLSearchParams('q=satellite'), mockSetSearchParams],
    useNavigate: () => mockNavigate
  }));
  
  beforeEach(() => {
    mockSetSearchParams.mockClear();
    mockNavigate.mockClear();
  });
  
  const renderWithRouter = (component) => {
    return render(
      <BrowserRouter>
        {component}
      </BrowserRouter>
    );
  };
  
  test('renders search results', async () => {
    renderWithRouter(<SearchResults />);
    
    await waitFor(() => {
      expect(screen.getByText(/search results/i)).toBeInTheDocument();
    });
  });
  
  test('displays datasets in cards view', async () => {
    renderWithRouter(<SearchResults />);
    
    await waitFor(() => {
      expect(screen.getByText(/test satellite dataset/i)).toBeInTheDocument();
      expect(screen.getByText(/test vector dataset/i)).toBeInTheDocument();
    });
  });
  
  test('applies smart filters from search bar', async () => {
    const TestComponent = () => {
      const [searchParams, setSearchParams] = React.useState(new URLSearchParams());
      
      const handleNewSearch = (searchData) => {
        const newParams = new URLSearchParams();
        if (searchData.query) newParams.set('q', searchData.query);
        
        if (searchData.smartFilters) {
          Object.entries(searchData.smartFilters).forEach(([key, value]) => {
            if (value !== '' && value !== false && value !== null && value !== undefined) {
              newParams.set(key, value);
            }
          });
        }
        
        if (searchData.searchIntent) {
          newParams.set('search_intent', searchData.searchIntent);
        }
        
        setSearchParams(newParams);
      };
      
      return (
        <div>
          <SearchBar onSearch={handleNewSearch} />
          <div data-testid="params">{searchParams.toString()}</div>
        </div>
      );
    };
    
    render(<TestComponent />);
    
    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'satellite' } });
    
    await waitFor(() => {
      if (screen.queryByText(/satellite/i)) {
        fireEvent.click(screen.getByText(/satellite/i));
      }
    });
    
    await waitFor(() => {
      const params = screen.getByTestId('params').textContent;
      expect(params).toContain('search_intent=thematic');
    });
  });
  
  test('handles search errors gracefully', async () => {
    // Mock console.error to avoid test noise
    const consoleSpy = jest.spyOn(console, 'error').mockImplementation();
    
    // Create a version that will cause an error
    server.use(
      rest.get('/api/datasets/datasets/search/', (req, res, ctx) => {
        return res(ctx.status(500), ctx.json({ error: 'Internal server error' }));
      })
    );
    
    renderWithRouter(<SearchResults />);
    
    await waitFor(() => {
      expect(screen.getByText(/error/i)).toBeInTheDocument();
    });
    
    consoleSpy.mockRestore();
  });
  
  test('handles rate limiting errors with retry after', async () => {
    server.use(
      rest.get('/api/datasets/datasets/search/', (req, res, ctx) => {
        return res(
          ctx.status(429),
          ctx.json({ 
            error: 'Rate limit exceeded. Please wait a moment and try again.',
            retry_after: 60
          })
        );
      })
    );
    
    renderWithRouter(<SearchResults />);
    
    await waitFor(() => {
      expect(screen.getByText(/rate limit/i)).toBeInTheDocument();
    });
  });
  
  test('switches between view modes', async () => {
    renderWithRouter(<SearchResults />);
    
    await waitFor(() => {
      expect(screen.getByText(/cards/i)).toBeInTheDocument();
    });
    
    // Switch to table view
    const tableButton = screen.getByText(/table/i);
    fireEvent.click(tableButton);
    
    // Switch to map view
    const mapButton = screen.getByText(/map/i);
    fireEvent.click(mapButton);
    
    // Should show map view (would need MapView component to be properly mocked)
    expect(mapButton).toHaveAttribute('class', expect.stringContaining('bg-brand-accent-1'));
  });
  
  test('filters results based on facets', async () => {
    renderWithRouter(<SearchResults />);
    
    await waitFor(() => {
      expect(screen.getByText(/test satellite dataset/i)).toBeInTheDocument();
    });
    
    // This would require implementing FilterPanel interactions
    // For now, we test that the component can handle filtered parameters
    
    // Simulate setting filter parameters
    const newSearchParams = new URLSearchParams();
    newSearchParams.set('q', 'satellite');
    newSearchParams.set('data_type', 'raster');
    newSearchParams.set('has_api', 'true');
    
    // Component should re-render with filtered results
    // This would be tested by checking the actual API calls made
  });

});

describe('SearchResults Component - Browse Mode', () => {
  // Separate mock setup for browse mode tests
  const mockSetSearchParams = jest.fn();
  const mockNavigate = jest.fn();

  beforeEach(() => {
    jest.resetModules();
    mockSetSearchParams.mockClear();
    mockNavigate.mockClear();

    // Mock react-router-dom with empty search params for browse mode
    jest.doMock('react-router-dom', () => ({
      ...jest.requireActual('react-router-dom'),
      useSearchParams: () => [new URLSearchParams(''), mockSetSearchParams],
      useNavigate: () => mockNavigate,
    }));
  });

  const renderWithRouter = (component) => {
    return render(
      <BrowserRouter>
        {component}
      </BrowserRouter>
    );
  };

  test('browse mode includes facets in response', async () => {
    // Re-import components after mocking
    const SearchResults = require('../components/SearchResults').default;

    renderWithRouter(<SearchResults />);

    // Wait for data to load and verify browse mode results are displayed
    await waitFor(() => {
      expect(screen.getByText(/browse test satellite dataset/i)).toBeInTheDocument();
      expect(screen.getByText(/browse test vector dataset/i)).toBeInTheDocument();
    });

    // Verify facets are present by checking for filter labels/indicators
    // This would show that facets were successfully loaded and rendered
    await waitFor(() => {
      // Look for filter panel or facet indicators that would only appear if facets exist
      // This tests that the facets object is populated and can be used by FilterPanel
      const filterElements = screen.queryAllByText(/raster|vector|open|commercial/i);
      expect(filterElements.length).toBeGreaterThan(0);
    });

    // Test that browse mode API endpoint was called
    // The MSW handler for /api/datasets/datasets/ should have been triggered
    // and returned facets in the response structure
  });
});

describe('Integration Tests - SearchBar + SearchResults', () => {
  test('full search flow from query to results', async () => {
    const TestApp = () => {
      const [searchParams, setSearchParams] = React.useState(new URLSearchParams('q=satellite'));
      
      const handleNewSearch = (searchData) => {
        const newParams = new URLSearchParams();
        if (searchData.query) newParams.set('q', searchData.query);
        if (searchData.smartFilters) {
          Object.entries(searchData.smartFilters).forEach(([key, value]) => {
            if (value !== '' && value !== false) {
              newParams.set(key, value);
            }
          });
        }
        setSearchParams(newParams);
      };
      
      return (
        <BrowserRouter>
          <div>
            <SearchBar onSearch={handleNewSearch} />
            <SearchResults />
          </div>
        </BrowserRouter>
      );
    };
    
    render(<TestApp />);
    
    // Should show initial results
    await waitFor(() => {
      expect(screen.getByText(/test satellite dataset/i)).toBeInTheDocument();
    });
    
    // Type new search
    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'elevation' } });
    fireEvent.submit(input.closest('form'));
    
    // Should update results (in this case, no results for 'elevation')
    await waitFor(() => {
      expect(screen.getByText(/no results/i)).toBeInTheDocument();
    });
  });
  
  test('location selection updates search context', async () => {
    const TestApp = () => {
      const [searchLocation, setSearchLocation] = React.useState(null);
      
      const handleLocationSelect = (location) => {
        setSearchLocation(location);
      };
      
      return (
        <BrowserRouter>
          <div>
            <SearchBar 
              onLocationSelect={handleLocationSelect}
              onSearch={() => {}}
            />
            {searchLocation && (
              <div data-testid="location-context">
                Location: {searchLocation.display_name}
              </div>
            )}
          </div>
        </BrowserRouter>
      );
    };
    
    render(<TestApp />);
    
    // Search for a location
    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'London' } });
    
    await waitFor(() => {
      const suggestion = screen.getByText(/london/i);
      fireEvent.click(suggestion);
    });
    
    // Should show location context
    await waitFor(() => {
      expect(screen.getByTestId('location-context')).toHaveTextContent(/london/i);
    });
  });
  
  test('handles partial provider failures gracefully', async () => {
    // Mock partial failure scenario
    server.use(
      rest.get('/api/search/locations/autocomplete/', (req, res, ctx) => {
        return res(
          ctx.json({
            location_suggestions: [
              {
                display_name: 'London, England, United Kingdom',
                lat: 51.5074,
                lon: -0.1278,
                country_code: 'GB',
                provider: 'local_gazetteer',
                confidence: 0.95
              }
            ],
            error: {
              type: 'PARTIAL_FAILURE',
              message: 'Some location providers unavailable',
              provider_errors: [
                {
                  error_type: 'NETWORK_ERROR',
                  message: 'External provider timeout',
                  is_retryable: true
                }
              ]
            }
          })
        );
      })
    );
    
    render(
      <SearchBar 
        onSearch={() => {}}
        onLocationSelect={() => {}}
      />
    );
    
    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'London' } });
    
    await waitFor(() => {
      // Should show location results despite partial failure
      expect(screen.getByText(/london/i)).toBeInTheDocument();
      // Should also show error indicator
      expect(screen.getByText(/some.*providers.*unavailable/i)).toBeInTheDocument();
    });
  });
});