# Frontend Components Documentation

## Overview

The WhatsWhere frontend is built with React 18 and provides an intuitive interface for searching and visualizing geospatial datasets. The application follows modern React patterns with hooks, context API, and responsive design principles.

## Architecture

```
src/
├── App.js                    # Main application component
├── components/               # Reusable UI components
│   ├── Auth/                # Authentication components
│   ├── Dashboard/           # User dashboard components
│   ├── FilterPanel.js       # Advanced search filters
│   ├── InteractiveMapView.js # Map visualization component
│   ├── SearchBar.js         # Smart search interface
│   ├── SearchResults.js     # Results display component
│   └── contexts/            # React context providers
├── pages/                   # Top-level page components
├── services/                # API service layer
└── utils/                   # Utility functions
```

## Core Components

### SearchBar Component

**Location**: `src/components/SearchBar.js`

A smart search interface with autocomplete, suggestions, and thematic search presets.

#### Props

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| `onSearch` | function | - | Callback fired when search is submitted |
| `onLocationSelect` | function | - | Callback fired when location is selected |
| `className` | string | '' | Additional CSS classes |
| `placeholder` | string | 'Search datasets...' | Input placeholder text |
| `initialQuery` | string | '' | Initial search query |

#### Features

- **Autocomplete Suggestions**: Real-time suggestions from multiple sources
- **Smart Thematic Presets**: Pre-configured searches for common themes
- **Location Recognition**: Automatic detection of location queries
- **Recent Searches**: Local storage of recent search history
- **Keyboard Navigation**: Full keyboard support for accessibility

#### Usage Example

```jsx
import SearchBar from './components/SearchBar';

function App() {
  const handleSearch = (searchData) => {
    console.log('Search:', searchData);
    // searchData = {
    //   query: "elevation",
    //   smartFilters: { data_type: "raster", format: "GeoTIFF" },
    //   searchIntent: "thematic"
    // }
  };

  const handleLocationSelect = (location) => {
    console.log('Location:', location);
  };

  return (
    <SearchBar
      onSearch={handleSearch}
      onLocationSelect={handleLocationSelect}
      placeholder="Search for geospatial data..."
      className="w-full max-w-2xl"
    />
  );
}
```

#### Smart Suggestions

The SearchBar includes 10 thematic categories with auto-applied filters:

```javascript
const quickTerms = [
  { 
    term: 'satellite', 
    icon: 'satellite', 
    description: 'High-resolution imagery',
    filters: { data_type: 'raster', has_download: true }
  },
  { 
    term: 'elevation', 
    icon: 'mountain', 
    description: 'Digital terrain models',
    filters: { data_type: 'raster', format: 'GeoTIFF' }
  },
  // ... more categories
];
```

### SearchResults Component

**Location**: `src/components/SearchResults.js`

Displays search results with filtering, sorting, and pagination capabilities.

#### Props

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| `onDatasetSelect` | function | - | Callback fired when dataset is selected |
| `onBoundsChange` | function | - | Callback fired when map bounds change |

#### State Management

```javascript
const [results, setResults] = useState([]);
const [totalCount, setTotalCount] = useState(0);
const [selectedFilters, setSelectedFilters] = useState({});
const [currentPage, setCurrentPage] = useState(1);
const [sortField, setSortField] = useState('relevance');
const [viewMode, setViewMode] = useState('cards');
const [searchLocation, setSearchLocation] = useState(null);
```

#### Features

- **Multiple View Modes**: Cards, table, and map views
- **Advanced Filtering**: Integration with FilterPanel component
- **Intelligent Pagination**: Efficient loading and navigation
- **Spatial Context**: Display of spatial relationships
- **Export Options**: CSV and JSON export capabilities
- **Mobile Responsive**: Optimized for all screen sizes

#### Usage Example

```jsx
import SearchResults from './components/SearchResults';

function SearchPage() {
  const handleDatasetSelect = (dataset) => {
    console.log('Selected dataset:', dataset);
    // Navigate to dataset detail page
  };

  const handleBoundsChange = (bounds) => {
    console.log('Map bounds changed:', bounds);
    // Update search based on visible area
  };

  return (
    <SearchResults
      onDatasetSelect={handleDatasetSelect}
      onBoundsChange={handleBoundsChange}
    />
  );
}
```

### FilterPanel Component

**Location**: `src/components/FilterPanel.js`

Advanced filtering interface with collapsible sections and smart defaults.

#### Props

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| `selectedFilters` | object | {} | Currently applied filters |
| `onFilterChange` | function | - | Callback fired when filters change |
| `facets` | object | {} | Available facet counts |
| `isLoading` | boolean | false | Loading state indicator |

#### Filter Categories

1. **Data Type**: Vector, Raster, Timeseries, 3D, Tabular
2. **Format**: GeoTIFF, Shapefile, GeoJSON, etc.
3. **Licensing**: Open, Commercial, Restricted
4. **Quality**: Minimum and maximum quality scores
5. **Temporal**: Date range filtering
6. **Spatial**: Geographic coverage area
7. **Technical**: Resolution, coordinate system, scale
8. **Access**: API availability, download options

#### Scale Filter Implementation

New scale filter for raster maps with preset buttons:

```javascript
const scalePresets = [
  { label: 'City Detail', min: 1000, max: 5000 },
  { label: 'Local Area', min: 5000, max: 25000 },
  { label: 'Regional', min: 25000, max: 100000 },
  { label: 'National', min: 100000, max: 1000000 }
];

const handleScaleChange = useCallback((min, max) => {
  setScaleRange([min, max]);
  onFilterChange?.('min_scale', min > 1000 ? min : null);
  onFilterChange?.('max_scale', max < 1000000 ? max : null);
}, [onFilterChange]);
```

#### Usage Example

```jsx
import FilterPanel from './components/FilterPanel';

function SearchInterface() {
  const [filters, setFilters] = useState({});
  const [facets, setFacets] = useState({});

  const handleFilterChange = (key, value) => {
    setFilters(prev => ({
      ...prev,
      [key]: value
    }));
  };

  return (
    <FilterPanel
      selectedFilters={filters}
      onFilterChange={handleFilterChange}
      facets={facets}
      isLoading={false}
    />
  );
}
```

### InteractiveMapView Component

**Location**: `src/components/InteractiveMapView.js`

Leaflet-based map component with dataset visualization and intelligent viewport management.

#### Props

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| `center` | array | [54.5, -2.0] | Map center coordinates |
| `zoom` | number | 6 | Initial zoom level |
| `height` | string | '500px' | Map container height |
| `onDatasetSelect` | function | - | Dataset selection callback |
| `onBoundsChange` | function | - | Bounds change callback |
| `searchLocation` | object | null | Search location with buffer |
| `datasets` | array | [] | Datasets to display |

#### Key Features

1. **Smart Viewport Management**: Intelligent bounds calculation based on search context
2. **Focus Mode**: Toggle to show only relevant datasets
3. **Layer Controls**: Filter by data type with visibility toggles
4. **Mobile Responsive**: Touch-friendly controls for mobile devices
5. **Context-Aware Buffers**: Different buffer sizes based on search precision
6. **Spatial Relationship Analysis**: Visual indicators for dataset relevance

#### Search Area Bounds Calculation

```javascript
const calculateSearchAreaBounds = (searchLocation, datasets = []) => {
  const { lat, lon, buffer_info } = searchLocation;
  const bufferKm = buffer_info?.buffer_km || searchLocation.buffer_km || 10;
  
  // Convert km to approximate degrees (rough conversion for UK latitudes)
  const latBuffer = bufferKm / 111;
  const lonBuffer = bufferKm / 69;
  
  const searchBounds = [
    [lat - latBuffer, lon - lonBuffer], // Southwest
    [lat + latBuffer, lon + lonBuffer]  // Northeast
  ];
  
  // For high precision searches, focus on search area
  if (buffer_info?.precision === 'very_high' || buffer_info?.precision === 'high') {
    return searchBounds;
  } else {
    // Include relevant datasets for broader searches
    return extendBoundsForDatasets(searchBounds, datasets, 0.3);
  }
};
```

#### Focus Mode Implementation

```javascript
const [focusMode, setFocusMode] = useState(false);

// Filter datasets based on focus mode
const visibleDatasets = datasets.filter(dataset => {
  // Check layer visibility first
  if (layerVisibility[dataset.data_type] === false) return false;
  
  // If focus mode is enabled, only show relevant datasets
  if (focusMode && searchLocation) {
    return isDatasetRelevantToSearch(dataset, searchLocation);
  }
  
  return true;
});
```

#### Usage Example

```jsx
import InteractiveMapView from './components/InteractiveMapView';

function MapPage() {
  const [searchLocation, setSearchLocation] = useState(null);
  const [datasets, setDatasets] = useState([]);

  const handleDatasetSelect = (dataset) => {
    console.log('Dataset selected on map:', dataset);
  };

  const handleBoundsChange = (bounds) => {
    console.log('Map bounds:', bounds);
  };

  return (
    <InteractiveMapView
      center={[51.4545, -2.5879]}
      zoom={10}
      height="600px"
      onDatasetSelect={handleDatasetSelect}
      onBoundsChange={handleBoundsChange}
      searchLocation={searchLocation}
      datasets={datasets}
    />
  );
}
```

## Context Providers

### AuthContext

**Location**: `src/components/contexts/AuthContext.js`

Manages user authentication state and API key management.

#### Context Value

```javascript
{
  user: User | null,
  isAuthenticated: boolean,
  login: (credentials) => Promise<void>,
  logout: () => void,
  register: (userData) => Promise<void>,
  updateProfile: (data) => Promise<void>,
  apiKey: string | null,
  generateApiKey: () => Promise<string>,
  usage: UsageStats | null,
  subscription: Subscription | null
}
```

#### Usage Example

```jsx
import { useAuth } from './contexts/AuthContext';

function Dashboard() {
  const { user, apiKey, usage, generateApiKey } = useAuth();

  const handleGenerateKey = async () => {
    try {
      const newKey = await generateApiKey();
      console.log('New API key generated:', newKey);
    } catch (error) {
      console.error('Failed to generate API key:', error);
    }
  };

  if (!user) {
    return <div>Please log in</div>;
  }

  return (
    <div>
      <h1>Welcome, {user.email}</h1>
      <p>API Key: {apiKey || 'No key generated'}</p>
      <p>Usage: {usage?.requests_this_month}/10000</p>
      <button onClick={handleGenerateKey}>Generate API Key</button>
    </div>
  );
}
```

## Utility Functions

### API Service Layer

**Location**: `src/services/api.js`

Centralized API communication with error handling and response transformation.

```javascript
class ApiService {
  constructor() {
    this.baseURL = process.env.REACT_APP_API_URL || 'http://localhost:8000/api';
    this.apiKey = localStorage.getItem('api_key');
  }

  async request(endpoint, options = {}) {
    const url = `${this.baseURL}${endpoint}`;
    const config = {
      headers: {
        'Content-Type': 'application/json',
        ...(this.apiKey && { 'Authorization': `Bearer ${this.apiKey}` })
      },
      ...options
    };

    try {
      const response = await fetch(url, config);
      
      if (!response.ok) {
        throw new ApiError(response.status, await response.json());
      }
      
      return await response.json();
    } catch (error) {
      console.error('API Error:', error);
      throw error;
    }
  }

  // Dataset methods
  searchDatasets(params) {
    return this.request('/datasets/search/', {
      method: 'GET',
      params
    });
  }

  getDataset(id) {
    return this.request(`/datasets/${id}/`);
  }

  // Auth methods
  login(credentials) {
    return this.request('/auth/login/', {
      method: 'POST',
      body: JSON.stringify(credentials)
    });
  }
}

export default new ApiService();
```

### Geocoding Utilities

**Location**: `src/utils/geocoding.js`

Location detection and geocoding utilities.

```javascript
export const isLikelyLocation = (query) => {
  // UK postcode pattern
  const ukPostcodePattern = /^[A-Z]{1,2}[0-9]{1,2}[A-Z]?\s?[0-9][A-Z]{2}$/i;
  if (ukPostcodePattern.test(query.trim())) return true;
  
  // Place name heuristics
  const placeIndicators = [
    'street', 'road', 'avenue', 'lane', 'close', 'way', 'drive',
    'park', 'square', 'gardens', 'place', 'court', 'crescent',
    'city', 'town', 'village', 'county', 'district'
  ];
  
  const queryLower = query.toLowerCase();
  return placeIndicators.some(indicator => 
    queryLower.includes(indicator)
  );
};

export const formatLocation = (location) => {
  if (!location) return null;
  
  return {
    lat: parseFloat(location.lat),
    lon: parseFloat(location.lon),
    display_name: location.display_name,
    buffer_km: location.buffer_km || 10,
    precision: location.precision || 'medium'
  };
};
```

## Styling and Theming

### TailwindCSS Configuration

The application uses TailwindCSS for responsive design with custom extensions:

```javascript
// tailwind.config.js
module.exports = {
  content: ['./src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#eff6ff',
          500: '#3b82f6',
          900: '#1e3a8a'
        },
        spatial: {
          raster: '#ef4444',
          vector: '#10b981',
          timeseries: '#f59e0b',
          '3d': '#8b5cf6',
          tabular: '#06b6d4'
        }
      },
      animation: {
        'fade-in': 'fadeIn 0.3s ease-in-out',
        'slide-up': 'slideUp 0.2s ease-out'
      }
    }
  },
  plugins: [
    require('@tailwindcss/forms'),
    require('@tailwindcss/typography')
  ]
};
```

### Component Styling Patterns

#### Responsive Design

```jsx
// Mobile-first responsive component
function ResponsiveCard({ children }) {
  return (
    <div className="
      w-full 
      p-4 
      bg-white 
      rounded-lg 
      shadow-sm 
      border 
      border-gray-200
      md:p-6 
      md:shadow-md
      lg:p-8
    ">
      {children}
    </div>
  );
}
```

#### Interactive States

```jsx
// Button with interactive states
function ActionButton({ onClick, children, variant = 'primary' }) {
  const baseClasses = "px-4 py-2 rounded-lg font-medium transition-colors";
  const variants = {
    primary: "bg-blue-600 text-white hover:bg-blue-700 focus:ring-blue-500",
    secondary: "bg-gray-200 text-gray-900 hover:bg-gray-300 focus:ring-gray-500"
  };

  return (
    <button 
      onClick={onClick}
      className={`${baseClasses} ${variants[variant]} focus:outline-none focus:ring-2 focus:ring-offset-2`}
    >
      {children}
    </button>
  );
}
```

## Performance Optimization

### Memoization

```jsx
import { memo, useMemo, useCallback } from 'react';

// Memoized dataset card to prevent unnecessary re-renders
const DatasetCard = memo(({ dataset, onSelect }) => {
  const handleClick = useCallback(() => {
    onSelect(dataset);
  }, [dataset, onSelect]);

  const qualityColor = useMemo(() => {
    if (dataset.quality_score >= 90) return 'text-green-600';
    if (dataset.quality_score >= 70) return 'text-yellow-600';
    return 'text-red-600';
  }, [dataset.quality_score]);

  return (
    <div onClick={handleClick} className="cursor-pointer">
      <h3>{dataset.title}</h3>
      <span className={qualityColor}>
        Quality: {dataset.quality_score}/100
      </span>
    </div>
  );
});
```

### Lazy Loading

```jsx
import { lazy, Suspense } from 'react';

// Lazy load heavy components
const InteractiveMapView = lazy(() => import('./InteractiveMapView'));
const DataVisualization = lazy(() => import('./DataVisualization'));

function App() {
  return (
    <div>
      <Suspense fallback={<div>Loading map...</div>}>
        <InteractiveMapView />
      </Suspense>
      
      <Suspense fallback={<div>Loading visualization...</div>}>
        <DataVisualization />
      </Suspense>
    </div>
  );
}
```

### Virtual Scrolling for Large Lists

```jsx
import { FixedSizeList as List } from 'react-window';

function VirtualizedResults({ datasets }) {
  const Row = ({ index, style }) => (
    <div style={style}>
      <DatasetCard dataset={datasets[index]} />
    </div>
  );

  return (
    <List
      height={600}
      itemCount={datasets.length}
      itemSize={120}
      width="100%"
    >
      {Row}
    </List>
  );
}
```

## Testing Strategy

### Component Testing with React Testing Library

```jsx
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import SearchBar from '../SearchBar';

describe('SearchBar', () => {
  const mockOnSearch = jest.fn();
  const mockOnLocationSelect = jest.fn();

  beforeEach(() => {
    jest.clearAllMocks();
  });

  test('renders search input with placeholder', () => {
    render(
      <SearchBar 
        onSearch={mockOnSearch}
        placeholder="Search datasets..."
      />
    );
    
    expect(screen.getByPlaceholderText('Search datasets...')).toBeInTheDocument();
  });

  test('calls onSearch when form is submitted', async () => {
    const user = userEvent.setup();
    
    render(<SearchBar onSearch={mockOnSearch} />);
    
    const input = screen.getByRole('textbox');
    await user.type(input, 'elevation');
    await user.keyboard('{Enter}');
    
    expect(mockOnSearch).toHaveBeenCalledWith({
      query: 'elevation',
      isLocation: false
    });
  });

  test('shows smart suggestions for thematic terms', async () => {
    const user = userEvent.setup();
    
    render(<SearchBar onSearch={mockOnSearch} />);
    
    const input = screen.getByRole('textbox');
    await user.type(input, 'elev');
    
    await waitFor(() => {
      expect(screen.getByText('Digital terrain models')).toBeInTheDocument();
    });
  });
});
```

### Integration Testing

```jsx
import { render, screen } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { AuthProvider } from '../contexts/AuthContext';
import App from '../App';

function renderWithProviders(ui, options = {}) {
  function Wrapper({ children }) {
    return (
      <BrowserRouter>
        <AuthProvider>
          {children}
        </AuthProvider>
      </BrowserRouter>
    );
  }
  
  return render(ui, { wrapper: Wrapper, ...options });
}

test('renders search interface when authenticated', () => {
  renderWithProviders(<App />);
  
  expect(screen.getByRole('textbox')).toBeInTheDocument();
  expect(screen.getByText('Search datasets')).toBeInTheDocument();
});
```

## Accessibility

### Keyboard Navigation

All interactive components support full keyboard navigation:

```jsx
function AccessibleDropdown({ options, onSelect }) {
  const [isOpen, setIsOpen] = useState(false);
  const [selectedIndex, setSelectedIndex] = useState(-1);

  const handleKeyDown = (e) => {
    switch (e.key) {
      case 'ArrowDown':
        e.preventDefault();
        setSelectedIndex(prev => 
          prev < options.length - 1 ? prev + 1 : prev
        );
        break;
      case 'ArrowUp':
        e.preventDefault();
        setSelectedIndex(prev => prev > 0 ? prev - 1 : -1);
        break;
      case 'Enter':
        if (selectedIndex >= 0) {
          onSelect(options[selectedIndex]);
          setIsOpen(false);
        }
        break;
      case 'Escape':
        setIsOpen(false);
        setSelectedIndex(-1);
        break;
    }
  };

  return (
    <div 
      role="combobox" 
      aria-expanded={isOpen}
      onKeyDown={handleKeyDown}
    >
      {/* Dropdown implementation */}
    </div>
  );
}
```

### ARIA Labels and Semantic HTML

```jsx
function SearchResults({ results, totalCount, isLoading }) {
  return (
    <section aria-labelledby="results-heading">
      <h2 id="results-heading" className="sr-only">
        Search Results
      </h2>
      
      <div aria-live="polite" aria-atomic="true">
        {isLoading ? (
          <div role="status" aria-label="Loading search results">
            Loading...
          </div>
        ) : (
          <div>
            <p aria-live="polite">
              Found {totalCount.toLocaleString()} datasets
            </p>
            
            <ul role="list">
              {results.map(dataset => (
                <li key={dataset.id} role="listitem">
                  <DatasetCard dataset={dataset} />
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </section>
  );
}
```

## Browser Support

| Browser | Version | Support Level |
|---------|---------|---------------|
| Chrome | 90+ | Full |
| Firefox | 88+ | Full |
| Safari | 14+ | Full |
| Edge | 90+ | Full |
| Mobile Safari | 14+ | Full |
| Chrome Mobile | 90+ | Full |

## Build and Deployment

### Environment Configuration

```bash
# .env.production
REACT_APP_API_URL=https://api.whatswhere.co.uk
REACT_APP_STRIPE_PUBLISHABLE_KEY=pk_live_...
REACT_APP_ENVIRONMENT=production
REACT_APP_SENTRY_DSN=https://...
GENERATE_SOURCEMAP=false
```

### Build Optimization

```json
{
  "scripts": {
    "build": "DISABLE_ESLINT_PLUGIN=true react-scripts build",
    "build:analyze": "npm run build && npx webpack-bundle-analyzer build/static/js/*.js",
    "build:dev": "REACT_APP_ENVIRONMENT=development npm run build"
  }
}
```

### Bundle Analysis

```bash
# Analyze bundle size
npm run build:analyze

# Check for unused dependencies
npx depcheck

# Check for security vulnerabilities
npm audit
```

This documentation provides comprehensive coverage of the frontend components, their usage patterns, and best practices for maintenance and extension.