import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import SearchInterpretationBanner from '../components/SearchInterpretationBanner';

describe('SearchInterpretationBanner', () => {
  const mockOnToggleStrategy = jest.fn();

  beforeEach(() => {
    mockOnToggleStrategy.mockClear();
  });

  const mockSearchInterpretation = {
    strategy: 'dual_search',
    text_results_count: 5,
    location_results_count: 3,
    confidence_score: 0.85,
    query_characteristics: {
      contains_location_terms: true,
      technical_terms_count: 2,
      has_coordinates: false
    }
  };

  const mockAlternativeResults = {
    text_results: [
      { id: 1, title: 'Text Dataset 1', description: 'Description for text dataset 1' },
      { id: 2, title: 'Text Dataset 2', description: 'Description for text dataset 2' }
    ],
    location_results: [
      { id: 3, title: 'Location Dataset 1', coverage_area: 'UK' },
      { id: 4, title: 'Location Dataset 2', coverage_area: 'Europe' }
    ]
  };

  it('renders nothing when not visible', () => {
    const { container } = render(
      <SearchInterpretationBanner
        searchInterpretation={mockSearchInterpretation}
        onToggleStrategy={mockOnToggleStrategy}
        isVisible={false}
      />
    );

    expect(container.firstChild).toBeNull();
  });

  it('renders nothing when searchInterpretation is null', () => {
    const { container } = render(
      <SearchInterpretationBanner
        searchInterpretation={null}
        onToggleStrategy={mockOnToggleStrategy}
        isVisible={true}
      />
    );

    expect(container.firstChild).toBeNull();
  });

  it('renders dual search strategy correctly', () => {
    render(
      <SearchInterpretationBanner
        searchInterpretation={mockSearchInterpretation}
        onToggleStrategy={mockOnToggleStrategy}
        isVisible={true}
      />
    );

    expect(screen.getByText('Hybrid Search')).toBeInTheDocument();
    expect(screen.getByText('Searching both text content and locations simultaneously')).toBeInTheDocument();
    expect(screen.getByText('5 text matches')).toBeInTheDocument();
    expect(screen.getByText('3 location matches')).toBeInTheDocument();
    expect(screen.getByText('85% confidence')).toBeInTheDocument();
  });

  it('renders location priority strategy correctly', () => {
    const locationPriorityInterpretation = {
      ...mockSearchInterpretation,
      strategy: 'location_priority'
    };

    render(
      <SearchInterpretationBanner
        searchInterpretation={locationPriorityInterpretation}
        currentStrategy="location_priority"
        onToggleStrategy={mockOnToggleStrategy}
        isVisible={true}
      />
    );

    expect(screen.getByText('Location-focused')).toBeInTheDocument();
    expect(screen.getByText('Prioritising location-based results')).toBeInTheDocument();
  });

  it('renders text search strategy correctly', () => {
    const textSearchInterpretation = {
      ...mockSearchInterpretation,
      strategy: 'text_search'
    };

    render(
      <SearchInterpretationBanner
        searchInterpretation={textSearchInterpretation}
        currentStrategy="text_search"
        onToggleStrategy={mockOnToggleStrategy}
        isVisible={true}
      />
    );

    expect(screen.getByText('Text Search')).toBeInTheDocument();
    expect(screen.getByText('Searching dataset descriptions and metadata')).toBeInTheDocument();
  });

  it('displays correct confidence score colours', () => {
    // High confidence (green)
    const highConfidenceInterpretation = {
      ...mockSearchInterpretation,
      confidence_score: 0.9
    };

    const { rerender } = render(
      <SearchInterpretationBanner
        searchInterpretation={highConfidenceInterpretation}
        onToggleStrategy={mockOnToggleStrategy}
        isVisible={true}
      />
    );

    expect(screen.getByText('90% confidence')).toHaveClass('text-green-700', 'bg-green-100');

    // Medium confidence (yellow)
    const mediumConfidenceInterpretation = {
      ...mockSearchInterpretation,
      confidence_score: 0.65
    };

    rerender(
      <SearchInterpretationBanner
        searchInterpretation={mediumConfidenceInterpretation}
        onToggleStrategy={mockOnToggleStrategy}
        isVisible={true}
      />
    );

    expect(screen.getByText('65% confidence')).toHaveClass('text-yellow-700', 'bg-yellow-100');

    // Low confidence (orange)
    const lowConfidenceInterpretation = {
      ...mockSearchInterpretation,
      confidence_score: 0.4
    };

    rerender(
      <SearchInterpretationBanner
        searchInterpretation={lowConfidenceInterpretation}
        onToggleStrategy={mockOnToggleStrategy}
        isVisible={true}
      />
    );

    expect(screen.getByText('40% confidence')).toHaveClass('text-orange-700', 'bg-orange-100');
  });

  it('shows alternative results toggle button when alternatives are available', () => {
    const interpretationWithAlternatives = {
      ...mockSearchInterpretation,
      alternative_results: mockAlternativeResults
    };

    render(
      <SearchInterpretationBanner
        searchInterpretation={interpretationWithAlternatives}
        onToggleStrategy={mockOnToggleStrategy}
        currentStrategy="text_search"
        isVisible={true}
      />
    );

    expect(screen.getByText('Try location results')).toBeInTheDocument();
  });

  it('calls onToggleStrategy when alternative results button is clicked', () => {
    const interpretationWithAlternatives = {
      ...mockSearchInterpretation,
      alternative_results: mockAlternativeResults
    };

    render(
      <SearchInterpretationBanner
        searchInterpretation={interpretationWithAlternatives}
        onToggleStrategy={mockOnToggleStrategy}
        currentStrategy="text_search"
        isVisible={true}
      />
    );

    fireEvent.click(screen.getByText('Try location results'));
    expect(mockOnToggleStrategy).toHaveBeenCalledWith('location_search');
  });

  it('expands and collapses details when expand button is clicked', () => {
    render(
      <SearchInterpretationBanner
        searchInterpretation={mockSearchInterpretation}
        onToggleStrategy={mockOnToggleStrategy}
        isVisible={true}
      />
    );

    // Initially collapsed - details should not be visible
    expect(screen.queryByText('Query Analysis')).not.toBeInTheDocument();

    // Click expand button
    const expandButton = screen.getByRole('button', { name: /expand/i });
    fireEvent.click(expandButton);

    // Details should now be visible
    expect(screen.getByText('Query Analysis')).toBeInTheDocument();

    // Click collapse button
    fireEvent.click(expandButton);

    // Details should be hidden again
    expect(screen.queryByText('Query Analysis')).not.toBeInTheDocument();
  });

  it('displays query characteristics in expanded view', () => {
    const interpretationWithCharacteristics = {
      ...mockSearchInterpretation,
      query_characteristics: {
        contains_location_terms: true,
        has_coordinates: true,
        technical_terms_count: 3
      }
    };

    render(
      <SearchInterpretationBanner
        searchInterpretation={interpretationWithCharacteristics}
        onToggleStrategy={mockOnToggleStrategy}
        isVisible={true}
      />
    );

    // Expand details
    const expandButton = screen.getByRole('button', { name: /expand/i });
    fireEvent.click(expandButton);

    // Check query characteristics
    expect(screen.getByText('Contains location terms')).toBeInTheDocument();
    expect(screen.getByText('Geographic coordinates detected')).toBeInTheDocument();
    expect(screen.getByText('3 technical terms found')).toBeInTheDocument();
  });

  it('displays alternative results preview in expanded view', () => {
    const interpretationWithAlternatives = {
      ...mockSearchInterpretation,
      alternative_results: mockAlternativeResults
    };

    render(
      <SearchInterpretationBanner
        searchInterpretation={interpretationWithAlternatives}
        onToggleStrategy={mockOnToggleStrategy}
        isVisible={true}
      />
    );

    // Expand details
    const expandButton = screen.getByRole('button', { name: /expand/i });
    fireEvent.click(expandButton);

    // Check alternative results preview
    expect(screen.getByText('Alternative Results Available')).toBeInTheDocument();
    expect(screen.getByText('📝 2 text-based results')).toBeInTheDocument();
    expect(screen.getByText('📍 2 location-based results')).toBeInTheDocument();

    // Check preview of actual results
    expect(screen.getByText('Text Dataset 1')).toBeInTheDocument();
    expect(screen.getByText('Location Dataset 1')).toBeInTheDocument();
    expect(screen.getByText('Coverage: UK')).toBeInTheDocument();
  });

  it('shows individual toggle buttons for text and location results in expanded view', () => {
    const interpretationWithAlternatives = {
      ...mockSearchInterpretation,
      alternative_results: mockAlternativeResults
    };

    render(
      <SearchInterpretationBanner
        searchInterpretation={interpretationWithAlternatives}
        onToggleStrategy={mockOnToggleStrategy}
        isVisible={true}
      />
    );

    // Expand details
    const expandButton = screen.getByRole('button', { name: /expand/i });
    fireEvent.click(expandButton);

    // Check individual toggle buttons
    const showTextButton = screen.getByText('Show text results');
    const showLocationButton = screen.getByText('Show location results');

    expect(showTextButton).toBeInTheDocument();
    expect(showLocationButton).toBeInTheDocument();

    // Test clicking them
    fireEvent.click(showTextButton);
    expect(mockOnToggleStrategy).toHaveBeenCalledWith('text_search');

    fireEvent.click(showLocationButton);
    expect(mockOnToggleStrategy).toHaveBeenCalledWith('location_search');
  });

  it('truncates long descriptions in alternative results preview', () => {
    const longDescriptionResults = {
      text_results: [
        {
          id: 1,
          title: 'Dataset with Long Description',
          description: 'This is a very long description that should be truncated after 100 characters to keep the preview clean and readable for users browsing through multiple results'
        }
      ],
      location_results: []
    };

    const interpretationWithLongDesc = {
      ...mockSearchInterpretation,
      alternative_results: longDescriptionResults
    };

    render(
      <SearchInterpretationBanner
        searchInterpretation={interpretationWithLongDesc}
        onToggleStrategy={mockOnToggleStrategy}
        isVisible={true}
      />
    );

    // Expand details
    const expandButton = screen.getByRole('button', { name: /expand/i });
    fireEvent.click(expandButton);

    // Check that description is truncated
    expect(screen.getByText(/This is a very long description that should be truncated after 100 characters to keep the.../)).toBeInTheDocument();
  });

  it('handles missing onToggleStrategy prop gracefully', () => {
    const interpretationWithAlternatives = {
      ...mockSearchInterpretation,
      alternative_results: mockAlternativeResults
    };

    render(
      <SearchInterpretationBanner
        searchInterpretation={interpretationWithAlternatives}
        onToggleStrategy={null}
        isVisible={true}
      />
    );

    // Should not show toggle buttons when no handler is provided
    expect(screen.queryByText('Try location results')).not.toBeInTheDocument();
  });
});