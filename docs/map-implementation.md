# MapLibre GL JS Implementation Guide

## Overview

The GIS Data Platform now uses **MapLibre GL JS** with **OpenFreeMap** tiles for all mapping functionality. This provides a completely free, open-source mapping solution with high performance vector tile rendering.

## Architecture

### Components

- **MapView.js** - Basic map component with essential functionality
- **InteractiveMapView.js** - Enhanced map with user interactions and data visualisation
- **MapAttribution.js** - Required attribution component for OpenFreeMap compliance

### Map Styles

Three local map styles are available:

- **Liberty** (`liberty.json`) - Detailed street map style (default)
- **Positron** (`positron.json`) - Light, minimal style for data overlay
- **Bright** (`bright.json`) - High contrast style for accessibility

### File Structure

```
frontend/
├── src/
│   ├── assets/
│   │   └── styles/
│   │       ├── liberty.json      # Default map style
│   │       ├── positron.json     # Light map style
│   │       └── bright.json       # Bright map style
│   └── components/
│       ├── MapView.js            # Basic map component
│       ├── InteractiveMapView.js # Enhanced interactive map
│       └── MapAttribution.js     # Attribution component
```

## MapView Component

Basic map component suitable for simple display scenarios.

### Props

```javascript
{
  datasets: PropTypes.array,           // Datasets to display
  searchLocation: PropTypes.object,    // Location to center map on
  onDatasetsLoad: PropTypes.func,      // Callback when map loads
  onDatasetSelect: PropTypes.func,     // Callback when dataset clicked
  onBoundsChange: PropTypes.func,      // Callback when map bounds change
  onLoadingChange: PropTypes.func,     // Callback for loading state
  isLoading: PropTypes.bool,           // External loading state
  enhancedStyling: PropTypes.bool,     // Enable enhanced styling
  showLayerControls: PropTypes.bool,   // Show map controls
  fetchOnMove: PropTypes.bool,         // Fetch data on map movement
  searchBounds: PropTypes.object,      // Search boundary constraints
  className: PropTypes.string,         // CSS classes
  height: PropTypes.string,            // Map height (default: '400px')
  style: PropTypes.oneOf(['liberty', 'positron', 'bright']), // Map style
  center: PropTypes.array,             // Initial center [lng, lat]
  zoom: PropTypes.number              // Initial zoom level
}
```

### Usage Example

```javascript
import MapView from './components/MapView';

<MapView
  datasets={datasets}
  searchLocation={searchLocation}
  onDatasetSelect={handleDatasetSelect}
  onBoundsChange={handleBoundsChange}
  style="liberty"
  center={[-2.0, 54.5]}
  zoom={6}
  height="500px"
/>
```

## InteractiveMapView Component

Enhanced map component with full user interaction capabilities, style switching, and data visualisation.

### Features

- **Style Switching** - Dropdown to change between Liberty, Light, and Bright styles
- **Dataset Visualisation** - Displays datasets as clickable markers with labels
- **User Location** - Geolocation control for finding user's position
- **Map Controls** - Navigation, fullscreen, and scale controls
- **Downloads Panel** - Integration with OS and OSM download components
- **Popular Layers** - Integration with popular layers component
- **Responsive Design** - Adapts to different screen sizes

### Props

```javascript
{
  center: PropTypes.array,              // Initial center [lng, lat]
  zoom: PropTypes.number,               // Initial zoom level
  height: PropTypes.string,             // Map height
  onDatasetSelect: PropTypes.func,      // Dataset click handler
  onBoundsChange: PropTypes.func,       // Bounds change handler
  className: PropTypes.string,          // CSS classes
  searchLocation: PropTypes.object,     // Location to center on
  datasets: PropTypes.array,            // Datasets to display
  selectedFilters: PropTypes.object,    // Applied filters
  style: PropTypes.oneOf(['liberty', 'positron', 'bright']) // Initial style
}
```

### Usage Example

```javascript
import InteractiveMapView from './components/InteractiveMapView';

<InteractiveMapView
  datasets={datasets}
  searchLocation={searchLocation}
  onDatasetSelect={handleDatasetSelect}
  onBoundsChange={handleBoundsChange}
  selectedFilters={filters}
  style="liberty"
  height="600px"
/>
```

## Dataset Visualisation

Datasets with latitude and longitude coordinates are automatically displayed as interactive markers on the map.

### Dataset Format

```javascript
{
  id: "dataset_id",
  title: "Dataset Title",
  description: "Dataset description",
  latitude: 51.5074,
  longitude: -0.1278
}
```

### Marker Styling

- **Colour**: Blue (#3b82f6)
- **Size**: 8px radius
- **Stroke**: White 2px border
- **Opacity**: 80%
- **Labels**: Dataset title displayed below markers

## Map Controls

### Navigation Controls
- **Zoom In/Out** - Top right
- **Compass** - Top right
- **Pitch/Bearing Reset** - Top right

### Additional Controls
- **Fullscreen** - Top right
- **Scale** - Bottom left
- **Geolocation** - Top right
- **Style Switcher** - Top left (InteractiveMapView only)

## Integration Points

### SearchLocation Integration

When a `searchLocation` prop is provided, the map automatically centers on the location with appropriate zoom level based on buffer distance:

- **> 50km buffer**: Zoom level 8
- **20-50km buffer**: Zoom level 10
- **5-20km buffer**: Zoom level 12
- **< 5km buffer**: Zoom level 14

### Bounds Change Integration

Both components emit bounds change events when the user pans or zooms:

```javascript
const handleBoundsChange = (bounds) => {
  console.log('New bounds:', bounds);
  // bounds format:
  // {
  //   northEast: [lng, lat],
  //   southWest: [lng, lat]
  // }
};
```

## Attribution Requirements

OpenFreeMap requires proper attribution. The `MapAttribution` component automatically includes:

- OpenFreeMap link
- OpenMapTiles attribution
- OpenStreetMap data attribution

## Error Handling

Both components include comprehensive error handling:

- **Map Load Errors** - Display error state with reload option
- **Style Load Errors** - Fallback to default Liberty style
- **Network Issues** - Graceful degradation with error messages

## Performance Considerations

### Vector Tiles
- Tiles are served from OpenFreeMap CDN
- Client-side rendering reduces server load
- Smooth zooming and panning with WebGL acceleration

### Local Styles
- Style files are bundled with the application
- No external style requests reduce latency
- Enables offline capability for styling

### Memory Management
- Proper cleanup in useEffect return functions
- Map instances are properly disposed on component unmount
- Event listeners are correctly removed

## Browser Compatibility

- **Modern Browsers** - Chrome, Firefox, Safari, Edge (latest versions)
- **WebGL Support** - Required for MapLibre GL JS
- **Mobile** - iOS Safari, Chrome Mobile, Samsung Internet

## Troubleshooting

### Map Not Loading
1. Check browser console for errors
2. Verify network connectivity
3. Ensure style files are properly imported
4. Check WebGL support in browser

### Datasets Not Displaying
1. Verify datasets have valid latitude/longitude
2. Check console for GeoJSON parsing errors
3. Ensure datasets prop is properly formatted

### Style Switching Issues
1. Verify all three style files are present in assets/styles/
2. Check for JSON parsing errors in browser console
3. Ensure style files are valid MapLibre style JSON

### Performance Issues
1. Limit number of datasets displayed simultaneously
2. Use clustering for large datasets
3. Consider lazy loading for off-screen content

## Development Guidelines

### Code Style
- Use British English for all text content
- Follow existing React patterns and hooks usage
- Include proper PropTypes validation
- Use meaningful variable and function names

### Testing
- Test map loading in different browsers
- Verify responsive behaviour on mobile devices
- Test dataset interaction functionality
- Validate attribution display

### Deployment
- Ensure style files are included in build output
- Test map functionality in production environment
- Verify CDN accessibility for tile requests