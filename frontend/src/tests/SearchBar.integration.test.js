import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { jest } from '@jest/globals';
import SearchBar from '../components/SearchBar';

// Mock the locationUtils
const mockLocationUtils = {
  isLikelyGlobalLocation: jest.fn(),
  getGeocodingErrorMessage: jest.fn(),
  shouldRetryGeocoding: jest.fn(),
  getFallbackSuggestions: jest.fn(() => [])
};

jest.mock('../utils/locationUtils', () => mockLocationUtils);

// Mock fetch globally
global.fetch = jest.fn();

describe('SearchBar Integration Tests', () => {
  const defaultProps = {
    onSearch: jest.fn(),
    placeholder: 'Search for datasets...'
  };

  beforeEach(() => {
    jest.clearAllMocks();
    global.fetch.mockClear();
    mockLocationUtils.isLikelyGlobalLocation.mockReturnValue(false);
    mockLocationUtils.getGeocodingErrorMessage.mockReturnValue('Location not found');
    mockLocationUtils.shouldRetryGeocoding.mockReturnValue(false);
  });

  describe('Search Input Integration', () => {
    test('renders search input with correct accessibility attributes', () => {
      render(<SearchBar {...defaultProps} />);
      
      const input = screen.getByRole('combobox');
      expect(input).toHaveAttribute('aria-label', 'Search for datasets, locations, or data types');
      expect(input).toHaveAttribute('aria-autocomplete', 'list');
      expect(input).toHaveAttribute('aria-haspopup', 'listbox');
      expect(input).toHaveAttribute('aria-expanded', 'false');
    });

    test('updates aria-expanded when suggestions are shown', async () => {
      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          location_suggestions: [{
            id: '1',
            text: 'London',
            provider: 'test',
            type: 'location'
          }]
        })
      });

      render(<SearchBar {...defaultProps} />);
      const input = screen.getByRole('combobox');
      
      fireEvent.change(input, { target: { value: 'London' } });
      
      await waitFor(() => {
        expect(input).toHaveAttribute('aria-expanded', 'true');
      });
    });
  });

  describe('Autocomplete API Integration', () => {
    test('calls correct API endpoint for location suggestions', async () => {
      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          location_suggestions: []
        })
      });

      render(<SearchBar {...defaultProps} />);
      const input = screen.getByRole('combobox');
      
      fireEvent.change(input, { target: { value: 'Paris' } });
      
      await waitFor(() => {
        expect(global.fetch).toHaveBeenCalledWith(
          expect.stringContaining('/api/search/suggestions/?query=Paris'),
          expect.objectContaining({
            method: 'GET',
            signal: expect.any(AbortSignal)
          })
        );
      });
    });

    test('handles API errors gracefully', async () => {
      global.fetch.mockRejectedValueOnce(new Error('Network error'));

      render(<SearchBar {...defaultProps} />);
      const input = screen.getByRole('combobox');
      
      fireEvent.change(input, { target: { value: 'London' } });
      
      await waitFor(() => {
        expect(mockLocationUtils.getGeocodingErrorMessage).toHaveBeenCalled();
      });
    });

    test('cancels previous requests on new input', async () => {
      const abortSpy = jest.spyOn(AbortController.prototype, 'abort');
      
      global.fetch.mockImplementation(() => new Promise(resolve => {
        setTimeout(() => resolve({
          ok: true,
          json: async () => ({ location_suggestions: [] })
        }), 100);
      }));

      render(<SearchBar {...defaultProps} />);
      const input = screen.getByRole('combobox');
      
      fireEvent.change(input, { target: { value: 'L' } });
      fireEvent.change(input, { target: { value: 'Lo' } });
      fireEvent.change(input, { target: { value: 'Lon' } });
      
      await waitFor(() => {
        expect(abortSpy).toHaveBeenCalled();
      });
      
      abortSpy.mockRestore();
    });
  });

  describe('Suggestion Selection Integration', () => {
    test('calls onSearch when suggestion is selected', async () => {
      const mockSuggestion = {
        id: '1',
        text: 'London',
        display_name: 'London, UK',
        lat: 51.5074,
        lon: -0.1278,
        provider: 'test',
        type: 'location'
      };

      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          location_suggestions: [mockSuggestion]
        })
      });

      render(<SearchBar {...defaultProps} />);
      const input = screen.getByRole('combobox');
      
      fireEvent.change(input, { target: { value: 'London' } });
      
      await waitFor(() => {
        const suggestion = screen.getByText('London, UK');
        fireEvent.click(suggestion);
      });

      expect(defaultProps.onSearch).toHaveBeenCalledWith(mockSuggestion);
    });

    test('handles keyboard navigation correctly', async () => {
      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          location_suggestions: [
            { id: '1', text: 'London', display_name: 'London, UK', type: 'location' },
            { id: '2', text: 'Manchester', display_name: 'Manchester, UK', type: 'location' }
          ]
        })
      });

      render(<SearchBar {...defaultProps} />);
      const input = screen.getByRole('combobox');
      
      fireEvent.change(input, { target: { value: 'London' } });
      
      await waitFor(() => {
        screen.getByText('London, UK');
      });

      // Test arrow key navigation
      fireEvent.keyDown(input, { key: 'ArrowDown' });
      expect(input).toHaveAttribute('aria-activedescendant', 'suggestion-0');

      fireEvent.keyDown(input, { key: 'ArrowDown' });
      expect(input).toHaveAttribute('aria-activedescendant', 'suggestion-1');

      fireEvent.keyDown(input, { key: 'ArrowUp' });
      expect(input).toHaveAttribute('aria-activedescendant', 'suggestion-0');
    });
  });

  describe('Recent Searches Integration', () => {
    test('displays recent searches when input is focused with no query', () => {
      // Mock localStorage
      const mockRecentSearches = JSON.stringify([
        { id: '1', text: 'Previous Search', icon: '📍', timestamp: Date.now() }
      ]);
      
      Object.defineProperty(window, 'localStorage', {
        value: {
          getItem: jest.fn(() => mockRecentSearches),
          setItem: jest.fn()
        }
      });

      render(<SearchBar {...defaultProps} />);
      const input = screen.getByRole('combobox');
      
      fireEvent.focus(input);
      
      expect(screen.getByText('Recent Searches')).toBeInTheDocument();
      expect(screen.getByText('Previous Search')).toBeInTheDocument();
    });
  });

  describe('Error Handling Integration', () => {
    test('displays geocoding errors with retry option', async () => {
      mockLocationUtils.shouldRetryGeocoding.mockReturnValue(true);
      mockLocationUtils.getGeocodingErrorMessage.mockReturnValue('Service temporarily unavailable');
      
      global.fetch.mockRejectedValueOnce({
        code: 'SERVICE_ERROR',
        message: 'Geocoding service error'
      });

      render(<SearchBar {...defaultProps} />);
      const input = screen.getByRole('combobox');
      
      fireEvent.change(input, { target: { value: 'InvalidLocation' } });
      
      await waitFor(() => {
        expect(screen.getByText('Location Search Error')).toBeInTheDocument();
        expect(screen.getByText('Service temporarily unavailable')).toBeInTheDocument();
        expect(screen.getByRole('button', { name: /retry/i })).toBeInTheDocument();
      });
    });

    test('retry button functionality works', async () => {
      mockLocationUtils.shouldRetryGeocoding.mockReturnValue(true);
      
      // First call fails
      global.fetch
        .mockRejectedValueOnce(new Error('Network error'))
        .mockResolvedValueOnce({
          ok: true,
          json: async () => ({ location_suggestions: [] })
        });

      render(<SearchBar {...defaultProps} />);
      const input = screen.getByRole('combobox');
      
      fireEvent.change(input, { target: { value: 'TestLocation' } });
      
      await waitFor(() => {
        screen.getByRole('button', { name: /retry/i });
      });

      const retryButton = screen.getByRole('button', { name: /retry/i });
      fireEvent.click(retryButton);

      await waitFor(() => {
        expect(global.fetch).toHaveBeenCalledTimes(2);
      });
    });
  });
});