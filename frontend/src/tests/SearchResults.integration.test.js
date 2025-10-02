import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { jest } from '@jest/globals';
import SearchResults from '../components/SearchResults';

// Mock dependencies
global.fetch = jest.fn();

// Mock URLSearchParams
const mockSearchParams = {
  get: jest.fn(),
  set: jest.fn(),
  delete: jest.fn(),
  toString: jest.fn(() => 'mocked-search-params')
};

const mockUseSearchParams = jest.fn(() => [mockSearchParams, jest.fn()]);

jest.mock('react-router-dom', () => ({
  useSearchParams: () => mockUseSearchParams(),
  useNavigate: () => jest.fn()
}));

describe('SearchResults Integration Tests', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    global.fetch.mockClear();
    mockSearchParams.get.mockImplementation((key) => {
      const params = {
        'query': 'test dataset',
        'page': '1',
        'page_size': '20'
      };
      return params[key] || null;
    });
  });

  describe('API Integration', () => {
    test('calls search API with correct parameters', async () => {
      const mockResponse = {
        results: [],
        total_count: 0,
        page: 1,
        page_size: 20,
        total_pages: 0
      };

      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => mockResponse
      });

      render(<SearchResults />);

      await waitFor(() => {
        expect(global.fetch).toHaveBeenCalledWith(
          expect.stringContaining('/api/datasets/search/?query=test%20dataset&page=1&page_size=20'),
          expect.any(Object)
        );
      });
    });

    test('handles search API errors with structured error objects', async () => {
      const mockError = {
        response: {
          status: 500,
          data: { error: 'Internal server error' }
        }
      };

      global.fetch.mockRejectedValueOnce(mockError);

      render(<SearchResults />);

      await waitFor(() => {
        expect(screen.getByText(/Failed to perform search/)).toBeInTheDocument();
        expect(screen.getByText(/Error Code: SEARCH_ERROR/)).toBeInTheDocument();
      });
    });

    test('handles network errors correctly', async () => {
      global.fetch.mockRejectedValueOnce(new Error('Network error'));

      render(<SearchResults />);

      await waitFor(() => {
        expect(screen.getByText(/Network connection error/)).toBeInTheDocument();
        expect(screen.getByText(/Error Code: NETWORK_ERROR/)).toBeInTheDocument();
      });
    });

    test('handles rate limiting errors', async () => {
      const mockError = {
        response: {
          status: 429
        }
      };

      global.fetch.mockRejectedValueOnce(mockError);

      render(<SearchResults />);

      await waitFor(() => {
        expect(screen.getByText(/Search rate limit exceeded/)).toBeInTheDocument();
        expect(screen.getByText(/Error Code: RATE_LIMIT_ERROR/)).toBeInTheDocument();
      });
    });
  });

  describe('Search Results Display Integration', () => {
    test('displays datasets correctly when search succeeds', async () => {
      const mockDatasets = [
        {
          id: 1,
          title: 'Test Dataset 1',
          description: 'A test dataset',
          provider: 'Test Provider',
          spatial_coverage: 'Global',
          temporal_coverage: '2020-2023',
          source_url: 'https://example.com/dataset1'
        },
        {
          id: 2,
          title: 'Test Dataset 2',
          description: 'Another test dataset',
          provider: 'Test Provider 2',
          spatial_coverage: 'UK',
          temporal_coverage: '2021-2023',
          access_url: 'https://example.com/dataset2'
        }
      ];

      const mockResponse = {
        results: mockDatasets,
        total_count: 2,
        page: 1,
        page_size: 20,
        total_pages: 1
      };

      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => mockResponse
      });

      render(<SearchResults />);

      await waitFor(() => {
        expect(screen.getByText('Test Dataset 1')).toBeInTheDocument();
        expect(screen.getByText('Test Dataset 2')).toBeInTheDocument();
        expect(screen.getByText('A test dataset')).toBeInTheDocument();
        expect(screen.getByText('Another test dataset')).toBeInTheDocument();
      });
    });

    test('opens dataset links when clicked', async () => {
      const mockDataset = {
        id: 1,
        title: 'Clickable Dataset',
        description: 'Test dataset with source URL',
        provider: 'Test Provider',
        source_url: 'https://example.com/dataset'
      };

      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          results: [mockDataset],
          total_count: 1,
          page: 1,
          page_size: 20,
          total_pages: 1
        })
      });

      // Mock window.open
      const mockWindowOpen = jest.spyOn(window, 'open').mockImplementation(() => {});

      render(<SearchResults />);

      await waitFor(() => {
        const datasetCard = screen.getByText('Clickable Dataset').closest('[data-testid]');
        if (datasetCard) {
          fireEvent.click(datasetCard);
        }
      });

      expect(mockWindowOpen).toHaveBeenCalledWith('https://example.com/dataset', '_blank');
      
      mockWindowOpen.mockRestore();
    });
  });

  describe('Location-based Search Integration', () => {
    test('applies spatial filtering when location is selected', async () => {
      // Mock location search params
      mockSearchParams.get.mockImplementation((key) => {
        const params = {
          'query': 'climate data',
          'lat': '51.5074',
          'lon': '-0.1278',
          'location_name': 'London',
          'page': '1',
          'page_size': '20'
        };
        return params[key] || null;
      });

      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          results: [],
          total_count: 0,
          page: 1,
          page_size: 20,
          total_pages: 0
        })
      });

      render(<SearchResults />);

      await waitFor(() => {
        expect(global.fetch).toHaveBeenCalledWith(
          expect.stringContaining('lat=51.5074&lon=-0.1278'),
          expect.any(Object)
        );
      });
    });

    test('displays location context in search results', async () => {
      mockSearchParams.get.mockImplementation((key) => {
        const params = {
          'query': 'test',
          'location_name': 'London, UK',
          'page': '1',
          'page_size': '20'
        };
        return params[key] || null;
      });

      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          results: [],
          total_count: 0,
          page: 1,
          page_size: 20,
          total_pages: 0
        })
      });

      render(<SearchResults />);

      await waitFor(() => {
        expect(screen.getByText(/London, UK/)).toBeInTheDocument();
      });
    });
  });

  describe('Pagination Integration', () => {
    test('handles page navigation correctly', async () => {
      const mockResponse = {
        results: [],
        total_count: 100,
        page: 1,
        page_size: 20,
        total_pages: 5
      };

      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => mockResponse
      });

      const mockSetSearchParams = jest.fn();
      mockUseSearchParams.mockReturnValue([mockSearchParams, mockSetSearchParams]);

      render(<SearchResults />);

      await waitFor(() => {
        const nextButton = screen.getByLabelText(/next page/i);
        if (nextButton && !nextButton.disabled) {
          fireEvent.click(nextButton);
        }
      });

      expect(mockSetSearchParams).toHaveBeenCalledWith(
        expect.any(Function)
      );
    });

    test('displays correct pagination information', async () => {
      const mockResponse = {
        results: [],
        total_count: 150,
        page: 2,
        page_size: 20,
        total_pages: 8
      };

      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => mockResponse
      });

      render(<SearchResults />);

      await waitFor(() => {
        expect(screen.getByText(/Page 2 of 8/)).toBeInTheDocument();
        expect(screen.getByText(/150 results total/)).toBeInTheDocument();
      });
    });
  });

  describe('Filter Integration', () => {
    test('applies and displays active filters', async () => {
      mockSearchParams.get.mockImplementation((key) => {
        const params = {
          'query': 'test',
          'data_type': 'Geospatial',
          'provider': 'OS',
          'page': '1',
          'page_size': '20'
        };
        return params[key] || null;
      });

      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          results: [],
          total_count: 0,
          page: 1,
          page_size: 20,
          total_pages: 0
        })
      });

      render(<SearchResults />);

      await waitFor(() => {
        expect(global.fetch).toHaveBeenCalledWith(
          expect.stringContaining('data_type=Geospatial&provider=OS'),
          expect.any(Object)
        );
      });
    });
  });

  describe('Loading States Integration', () => {
    test('shows loading state during search', () => {
      global.fetch.mockImplementation(() => new Promise(() => {})); // Never resolves

      render(<SearchResults />);

      expect(screen.getByText(/Searching datasets/)).toBeInTheDocument();
      expect(screen.getByRole('status')).toBeInTheDocument(); // Loading spinner
    });
  });

  describe('Empty State Integration', () => {
    test('displays appropriate empty state when no results found', async () => {
      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          results: [],
          total_count: 0,
          page: 1,
          page_size: 20,
          total_pages: 0
        })
      });

      render(<SearchResults />);

      await waitFor(() => {
        expect(screen.getByText(/No datasets found/)).toBeInTheDocument();
        expect(screen.getByText(/Try adjusting your search/)).toBeInTheDocument();
      });
    });
  });
});