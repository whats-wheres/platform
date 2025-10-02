# OSM Downloads Integration Documentation

## Overview

This document outlines the implementation of the OpenStreetMap (OSM) Downloads feature, providing users with multiple download options for OSM data based on their current map view area. The feature intelligently suggests appropriate download methods based on area size and user requirements.

## Architecture

### Frontend Component Structure

The OSM Downloads integration is implemented as a React component that integrates seamlessly with the existing map interface:

#### Main Component (`frontend/src/components/OSMDownloads.js`)

**Key Features:**
- Area-based download recommendations
- Multiple OSM data source integration
- Responsive modal interface with dark/stealth theme support
- Real-time bounds tracking and updates
- Intelligent service selection based on geographic area size

**Core Methods:**
- `parseBounds()` - Normalises different bounds formats (array, object, Leaflet LatLngBounds)
- `calculateAreaSize()` - Categorises areas as 'small', 'medium', or 'large' for appropriate service selection
- `generateDownloadOptions()` - Creates contextual download options based on area size
- `handleShowOptions()` - Opens the download modal with current map bounds
- `formatBounds()` - Displays human-readable coordinate information

#### Styling (`frontend/src/components/OSMDownloads.css`)

**Design Features:**
- Consistent visual design matching OS Downloads component
- Theme-aware styling (light, dark, stealth)
- Mobile-responsive design
- Accessibility-focused UI elements
- Hover states and smooth transitions

## Download Service Integration

### Supported OSM Data Services

The component integrates with multiple OSM data providers to offer comprehensive coverage:

#### 1. OpenStreetMap Export (Small Areas)
- **URL Pattern**: `https://www.openstreetmap.org/export#map=10/{lat}/{lng}&bbox={west},{south},{east},{north}`
- **Limitations**: ~50MB maximum file size
- **Best For**: City/neighbourhood level data
- **Format**: OSM XML

#### 2. Overpass Turbo (Small to Medium Areas)  
- **URL Pattern**: `https://overpass-turbo.eu/?Q={encodedQuery}&R`
- **Features**: Advanced querying capabilities with filtering
- **Best For**: Specific data types or custom queries
- **Formats**: Multiple export formats available

#### 3. Geofabrik Downloads (Regional/Country Level)
- **URL**: `https://download.geofabrik.de/`
- **Features**: Pre-generated regional extracts updated daily
- **Best For**: Country or continental data requirements
- **Formats**: PBF, Shapefiles, various processed formats

#### 4. BBBike Extract Service (Custom Areas)
- **URL Pattern**: `https://extract.bbbike.org/?sw_lng={west}&sw_lat={south}&ne_lng={east}&ne_lat={north}`
- **Features**: Custom area extraction service
- **Best For**: Specific geographic boundaries
- **Formats**: Multiple format support

#### 5. HOT Export Tool (Humanitarian Focus)
- **URL Pattern**: `https://export.hotosm.org/v3/exports/new/describe?bbox={west},{south},{east},{north}`
- **Features**: Humanitarian OpenStreetMap Team export tool
- **Requirements**: User account registration
- **Best For**: Humanitarian and development projects

#### 6. Planet OSM (Complete Dataset)
- **URL**: `https://planet.openstreetmap.org/`
- **Features**: Complete global OSM dataset
- **File Size**: 50GB+ (compressed)
- **Best For**: Global analysis or complete data requirements

## Geographic Area Processing

### Area Size Classification

The system automatically categorises geographic areas to recommend appropriate download methods:

#### Small Areas (< 10 deg²)
- **Recommended**: OpenStreetMap Export, Overpass Turbo
- **Characteristics**: City/neighbourhood level
- **Download Speed**: Fast
- **File Sizes**: < 50MB typically

#### Medium Areas (10-100 deg²)
- **Recommended**: Overpass Turbo, BBBike Extract
- **Characteristics**: Regional level
- **Download Speed**: Moderate
- **File Sizes**: 50MB - 500MB typically

#### Large Areas (> 100 deg²)
- **Recommended**: Geofabrik, Planet OSM
- **Characteristics**: Country/continental level
- **Download Speed**: Varies by service
- **File Sizes**: 500MB+ typically

### Bounds Processing

The component handles multiple coordinate system inputs:

```javascript
// Supported bounds formats:
// Array: [west, south, east, north]
// Object: {west, south, east, north}
// Leaflet: {_southWest: {lng, lat}, _northEast: {lng, lat}}
```

## User Interface Flow

### Download Selection Workflow

1. **Trigger**: User clicks "Download OSM Data" button
2. **Detection**: System detects current map bounds
3. **Classification**: Area size calculated and categorised
4. **Options Generation**: Appropriate download services suggested
5. **Modal Display**: User presented with ranked options
6. **Navigation**: User clicks desired service (opens in new tab)

### Real-time Updates

- **Bounds Tracking**: Modal updates when map area changes significantly (> 0.01 degree threshold)
- **Debounced Updates**: 1-second delay prevents excessive API calls during map navigation
- **Progressive Enhancement**: Options update dynamically as user explores different areas

## Integration with Existing Systems

### Map View Integration

The component is integrated into `InteractiveMapView.js` alongside the existing OS Downloads component:

```javascript
// Desktop integration
<OSDownloads 
  bounds={currentBounds} 
  searchResults={searchResults}
  selectedFilters={selectedFilters}
/>
<OSMDownloads 
  bounds={currentBounds} 
  searchResults={searchResults}
  selectedFilters={selectedFilters}
/>

// Mobile integration  
<OSDownloads 
  bounds={currentBounds}
  searchResults={searchResults} 
  selectedFilters={selectedFilters}
  isMobile={true}
/>
<OSMDownloads 
  bounds={currentBounds}
  searchResults={searchResults}
  selectedFilters={selectedFilters} 
  isMobile={true}
/>
```

### Conditional Rendering Logic

The component only displays when OSM data is relevant:

```javascript
// Check search results for OSM datasets
const hasOSMData = searchResults.some(result => 
  result.data_source?.name?.toLowerCase().includes('openstreetmap') || 
  result.source?.toLowerCase().includes('openstreetmap') ||
  result.data_source?.name?.toLowerCase().includes('osm') ||
  result.source?.toLowerCase().includes('osm')
);

// Check active filters for OSM selection  
const hasOSMFilter = selectedFilters.source?.some(s => 
  s.toLowerCase().includes('openstreetmap')
) || selectedFilters.data_source?.some(s => 
  s.toLowerCase().includes('openstreetmap')
);
```

## Theme Integration

### Multi-theme Support

The component supports the application's three theme modes:

#### Light Theme (Default)
- Clean white backgrounds
- Standard colour scheme
- High contrast for readability

#### Dark Theme
- Dark backgrounds with light text
- Reduced eye strain in low-light conditions
- Consistent with application dark mode

#### Stealth Theme
- Ultra-dark backgrounds
- Minimal visual elements
- Professional/tactical appearance

### Theme-aware Styling

```css
.osm-modal.dark {
  background: #2a2d3a;
  color: #e8eaed;
}

.osm-modal.stealth {
  background: #1a1a1a;
  color: #f0f0f0;
  border: 1px solid #333;
}
```

## User Experience Features

### Intelligent Recommendations

- **Size-based Suggestions**: Appropriate services recommended based on area size
- **Recommended Badges**: Clear indication of best options for current selection
- **Service Descriptions**: Detailed explanations of each service's strengths
- **Format Information**: Clear indication of available data formats

### Accessibility Features

- **Keyboard Navigation**: Full keyboard accessibility support
- **Screen Reader Support**: Semantic HTML structure and ARIA labels
- **High Contrast**: Theme-aware colour schemes for visibility
- **Mobile Responsive**: Touch-friendly interface for mobile devices

### Performance Optimisations

- **Debounced Updates**: Prevents excessive recalculations during map navigation
- **Conditional Rendering**: Component only loads when OSM data is present
- **Lazy Loading**: Modal content generated on-demand
- **Efficient Re-renders**: React hooks optimised for minimal updates

## Error Handling

### Bounds Validation

```javascript
const parseBounds = (searchBounds) => {
  if (!searchBounds) return null;
  
  // Handle multiple input formats
  // Return null for invalid inputs
  // Log errors for debugging
};
```

### Fallback Strategies

- **Invalid Bounds**: Graceful handling of malformed coordinate data
- **Service Unavailability**: Multiple service options provide redundancy
- **Network Issues**: External links open in new tabs (user can retry)
- **Area Too Large**: Clear messaging about file size limitations

## Security Considerations

### External Link Safety

- **Target="_blank"**: All external links open in new tabs
- **rel="noopener noreferrer"**: Prevents window.opener access
- **URL Validation**: Generated URLs follow known safe patterns
- **No Sensitive Data**: No API keys or user data in external URLs

### Data Privacy

- **No Data Collection**: Component doesn't store user selections
- **Client-side Processing**: All coordinate processing done locally
- **No Tracking**: External services handle their own analytics

## Testing Strategy

### Unit Tests

- **Bounds Parsing**: Validate coordinate format handling
- **Area Calculation**: Test size classification accuracy
- **Option Generation**: Verify appropriate service selection
- **Component Rendering**: React component lifecycle testing

### Integration Tests

- **Map Integration**: Test bounds updates from map interactions
- **Theme Switching**: Verify visual consistency across themes
- **Filter Integration**: Test conditional rendering based on search results
- **Mobile Responsiveness**: Cross-device compatibility testing

### User Acceptance Tests

- **Download Workflow**: End-to-end user journey testing
- **External Links**: Verify all service URLs work correctly
- **Area Recommendations**: Validate service suggestions for different regions
- **Accessibility**: Screen reader and keyboard navigation testing

## Future Enhancements

### Planned Features

- **Custom Queries**: Overpass API query builder interface
- **Download History**: Track user download preferences
- **Offline Caching**: Cache popular area extracts
- **Progress Tracking**: Monitor large download progress

### Advanced Integrations

- **User Accounts**: Save favourite areas and download preferences
- **Batch Downloads**: Multiple area selection and processing
- **Custom Polygons**: Support for irregular geographic boundaries  
- **Format Conversion**: Integrated data format conversion tools

### Performance Improvements

- **Service Health Monitoring**: Track service availability and response times
- **Smart Caching**: Cache service responses for popular areas
- **Progressive Loading**: Incremental option loading for better performance
- **Service Benchmarking**: Real-time performance comparison of download services

## Configuration

### Component Props

```javascript
OSMDownloads.propTypes = {
  bounds: PropTypes.oneOfType([
    PropTypes.array,           // [west, south, east, north]  
    PropTypes.object          // {west, south, east, north} or Leaflet bounds
  ]),
  searchResults: PropTypes.array,
  selectedFilters: PropTypes.object,
  isMobile: PropTypes.bool
};
```

### Environment Integration

The component integrates with existing environment configuration:

- **Theme Context**: Uses `useTheme()` hook for theme awareness
- **Responsive Design**: Leverages existing mobile breakpoints
- **API Configuration**: Works with current map bounds system

## Licence Compliance

### OpenStreetMap Licence

All download options comply with OpenStreetMap's Open Database Licence (ODbL):

- **Attribution Requirements**: Clear licence information displayed
- **Share-Alike Terms**: Users informed of derivative work requirements  
- **Commercial Use**: Permitted under ODbL terms
- **Data Freedom**: Promotes open data principles

### Service-specific Terms

Each integrated service has its own terms of use:

- **OpenStreetMap**: ODbL licence compliance
- **Geofabrik**: Additional terms for commercial use
- **BBBike**: Service-specific usage limits
- **HOT Export**: Account registration requirements

This documentation provides comprehensive coverage of the OSM Downloads integration, enabling effective maintenance, testing, and future development of the feature.