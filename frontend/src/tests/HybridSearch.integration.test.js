import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { setupServer } from 'msw/node';
import { rest } from 'msw';
import SearchResults from '../components/SearchResults';

// Mock API server for hybrid search responses
const server = setupServer(
  // Hybrid search endpoint with interpretation metadata
  rest.get('/api/datasets/search/', (req, res, ctx) => {
    const query = req.url.searchParams.get('q');
    const searchStrategy = req.url.searchParams.get('search_strategy');

    if (query === 'Reading') {
      // Mock hybrid search response for "Reading"
      return res(ctx.json({
        results: [
          {
            id: 1,
            title: 'Reading Transport Data',
            description: 'Bus and rail transport data for Reading, UK',
            source: 'Local Authority',
            data_type: 'transport',
            confidence: 0.95
          },
          {
            id: 2,
            title: 'Reading Population Census',
            description: 'Population statistics for Reading borough',
            source: 'ONS',
            data_type: 'demographics',
            confidence: 0.88
          }
        ],
        count: 2,
        search_interpretation: {
          strategy: 'dual_search',
          text_results_count: 1,
          location_results_count: 1,
          confidence_score: 0.85,
          query_characteristics: {
            contains_location_terms: true,
            technical_terms_count: 0,
            has_coordinates: false
          }
        },
        alternative_results: {
          text_results: [
            {
              id: 3,
              title: 'Reading Comprehension Dataset',
              description: 'Educational dataset for reading comprehension analysis'
            }
          ],
          location_results: [
            {
              id: 4,
              title: 'Reading Weather Data',
              coverage_area: 'Berkshire, UK'
            }
          ]
        },
        facets: {
          data_types: [
            { name: 'transport', count: 1 },
            { name: 'demographics', count: 1 }
          ],
          sources: [
            { name: 'Local Authority', count: 1 },
            { name: 'ONS', count: 1 }
          ]
        }
      }));
    }

    if (query === 'satellite imagery' && searchStrategy === 'text_search') {
      // Mock text-only search response
      return res(ctx.json({
        results: [
          {
            id: 5,
            title: 'Landsat Satellite Imagery',
            description: 'High resolution satellite imagery from Landsat missions',
            source: 'NASA',
            data_type: 'imagery',
            confidence: 0.92
          }
        ],
        count: 1,
        search_interpretation: {
          strategy: 'text_search',
          text_results_count: 1,
          location_results_count: 0,
          confidence_score: 0.92,
          query_characteristics: {
            contains_location_terms: false,
            technical_terms_count: 2,
            has_coordinates: false
          }
        },
        alternative_results: null,
        facets: {
          data_types: [{ name: 'imagery', count: 1 }],
          sources: [{ name: 'NASA', count: 1 }]
        }
      }));
    }

    if (query === 'london' && searchStrategy === 'location_search') {
      // Mock location-only search response
      return res(ctx.json({
        results: [
          {
            id: 6,
            title: 'London Borough Boundaries',
            description: 'Administrative boundaries for London boroughs',
            source: 'GLA',
            data_type: 'boundaries',
            confidence: 0.89
          }
        ],
        count: 1,
        search_interpretation: {
          strategy: 'location_search',
          text_results_count: 0,
          location_results_count: 1,
          confidence_score: 0.89,
          query_characteristics: {
            contains_location_terms: true,
            technical_terms_count: 0,
            has_coordinates: false
          }
        },
        alternative_results: {
          text_results: [
            {
              id: 7,
              title: 'London Literature Corpus',
              description: 'Text analysis dataset of London-themed literature'
            }
          ]
        },
        facets: {
          data_types: [{ name: 'boundaries', count: 1 }],
          sources: [{ name: 'GLA', count: 1 }]
        }
      }));
    }

    // Default empty response
    return res(ctx.json({
      results: [],
      count: 0,
      search_interpretation: null,
      alternative_results: null,
      facets: {}
    }));
  })
);

// Start server before all tests
beforeAll(() => server.listen());

// Reset handlers after each test
afterEach(() => server.resetHandlers());

// Close server after all tests
afterAll(() => server.close());

// Helper function to render SearchResults with router
const renderWithRouter = (initialEntries = ['/search']) => {
  return render(
    <BrowserRouter>
      <SearchResults />
    </BrowserRouter>
  );
};

describe('Hybrid Search Integration', () => {
  it('displays SearchInterpretationBanner when hybrid search results are returned', async () => {
    // Set initial URL with query parameter
    window.history.pushState({}, '', '/search?q=Reading');

    renderWithRouter(['/search?q=Reading']);

    // Wait for search results to load
    await waitFor(() => {
      expect(screen.getByText('Reading Transport Data')).toBeInTheDocument();
    });

    // Check that SearchInterpretationBanner is displayed
    expect(screen.getByText('Hybrid Search')).toBeInTheDocument();
    expect(screen.getByText('Searching both text content and locations simultaneously')).toBeInTheDocument();
    expect(screen.getByText('1 text matches')).toBeInTheDocument();
    expect(screen.getByText('1 location matches')).toBeInTheDocument();
    expect(screen.getByText('85% confidence')).toBeInTheDocument();
  });

  it('allows switching between search strategies using toggle buttons', async () => {
    window.history.pushState({}, '', '/search?q=Reading');

    renderWithRouter(['/search?q=Reading']);

    // Wait for initial results
    await waitFor(() => {
      expect(screen.getByText('Hybrid Search')).toBeInTheDocument();
    });

    // Expand the banner to see alternative results
    const expandButton = screen.getByRole('button', { name: /expand/i });
    fireEvent.click(expandButton);

    // Wait for expanded content
    await waitFor(() => {
      expect(screen.getByText('Alternative Results Available')).toBeInTheDocument();
    });

    // Click on "Show text results" button
    const showTextButton = screen.getByText('Show text results');
    fireEvent.click(showTextButton);

    // Verify URL updated with strategy parameter
    await waitFor(() => {
      expect(window.location.search).toContain('search_strategy=text_search');
    });
  });

  it('displays alternative results preview correctly', async () => {
    window.history.pushState({}, '', '/search?q=Reading');

    renderWithRouter(['/search?q=Reading']);

    // Wait for results and expand banner
    await waitFor(() => {
      expect(screen.getByText('Hybrid Search')).toBeInTheDocument();
    });

    const expandButton = screen.getByRole('button', { name: /expand/i });
    fireEvent.click(expandButton);

    // Check alternative results preview
    await waitFor(() => {
      expect(screen.getByText('📝 1 text-based results')).toBeInTheDocument();
      expect(screen.getByText('📍 1 location-based results')).toBeInTheDocument();
      expect(screen.getByText('Reading Comprehension Dataset')).toBeInTheDocument();
      expect(screen.getByText('Reading Weather Data')).toBeInTheDocument();
      expect(screen.getByText('Coverage: Berkshire, UK')).toBeInTheDocument();
    });
  });

  it('handles text-only search strategy correctly', async () => {
    window.history.pushState({}, '', '/search?q=satellite%20imagery&search_strategy=text_search');

    renderWithRouter(['/search?q=satellite%20imagery&search_strategy=text_search']);

    // Wait for search results
    await waitFor(() => {
      expect(screen.getByText('Landsat Satellite Imagery')).toBeInTheDocument();
    });

    // Check that banner shows text search strategy
    expect(screen.getByText('Text Search')).toBeInTheDocument();
    expect(screen.getByText('Searching dataset descriptions and metadata')).toBeInTheDocument();
    expect(screen.getByText('92% confidence')).toBeInTheDocument();
  });

  it('handles location-only search strategy correctly', async () => {
    window.history.pushState({}, '', '/search?q=london&search_strategy=location_search');

    renderWithRouter(['/search?q=london&search_strategy=location_search']);

    // Wait for search results
    await waitFor(() => {
      expect(screen.getByText('London Borough Boundaries')).toBeInTheDocument();
    });

    // Check that banner shows location search strategy
    expect(screen.getByText('Location-focused')).toBeInTheDocument();
    expect(screen.getByText('Prioritising location-based results')).toBeInTheDocument();
    expect(screen.getByText('89% confidence')).toBeInTheDocument();
  });

  it('displays query characteristics correctly in expanded view', async () => {
    window.history.pushState({}, '', '/search?q=Reading');

    renderWithRouter(['/search?q=Reading']);

    await waitFor(() => {
      expect(screen.getByText('Hybrid Search')).toBeInTheDocument();
    });

    // Expand banner
    const expandButton = screen.getByRole('button', { name: /expand/i });
    fireEvent.click(expandButton);

    // Check query analysis
    await waitFor(() => {
      expect(screen.getByText('Query Analysis')).toBeInTheDocument();
      expect(screen.getByText('Contains location terms')).toBeInTheDocument();
    });
  });

  it('does not show SearchInterpretationBanner when search interpretation is null', async () => {
    window.history.pushState({}, '', '/search?q=nonexistent');

    renderWithRouter(['/search?q=nonexistent']);

    // Wait for no results state
    await waitFor(() => {
      expect(screen.queryByText('Hybrid Search')).not.toBeInTheDocument();
      expect(screen.queryByText('Text Search')).not.toBeInTheDocument();
      expect(screen.queryByText('Location-focused')).not.toBeInTheDocument();
    });
  });

  it('handles confidence score colour coding correctly', async () => {
    window.history.pushState({}, '', '/search?q=Reading');

    renderWithRouter(['/search?q=Reading']);

    await waitFor(() => {
      expect(screen.getByText('85% confidence')).toBeInTheDocument();
    });

    // Check that confidence badge has correct styling (yellow for 85%)
    const confidenceBadge = screen.getByText('85% confidence');
    expect(confidenceBadge).toHaveClass('text-yellow-700', 'bg-yellow-100');
  });

  it('preserves other URL parameters when toggling search strategy', async () => {
    window.history.pushState({}, '', '/search?q=Reading&data_type=transport&page=2');

    renderWithRouter(['/search?q=Reading&data_type=transport&page=2']);

    await waitFor(() => {
      expect(screen.getByText('Hybrid Search')).toBeInTheDocument();
    });

    // Expand and toggle strategy
    const expandButton = screen.getByRole('button', { name: /expand/i });
    fireEvent.click(expandButton);

    await waitFor(() => {
      expect(screen.getByText('Show text results')).toBeInTheDocument();
    });

    const showTextButton = screen.getByText('Show text results');
    fireEvent.click(showTextButton);

    // Verify all parameters are preserved
    await waitFor(() => {
      const url = new URL(window.location);
      expect(url.searchParams.get('q')).toBe('Reading');
      expect(url.searchParams.get('data_type')).toBe('transport');
      expect(url.searchParams.get('page')).toBe('2');
      expect(url.searchParams.get('search_strategy')).toBe('text_search');
    });
  });
});