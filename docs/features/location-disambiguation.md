# Location Disambiguation System

## Overview

The Location Disambiguation System addresses the common problem of ambiguous location queries (e.g., "Winchester" could refer to Winchester, Hampshire, UK or Winchester, Virginia, USA) by providing users with intelligent location selection and alternatives when multiple candidates exist.

## Problem Statement

Before this implementation, searching for "Winchester" would always return the first result found by the geocoding service (typically Winchester, Virginia, USA due to population size), giving UK users no way to access Winchester, Hampshire, UK datasets. This led to poor user experience and missed relevant local datasets.

## Solution Architecture

The disambiguation system uses a multi-layered approach combining backend intelligence with frontend user choice:

### 1. Backend Multi-Result Geocoding

**File**: `G:\whatswhere\gis_data_platform\api\search\search_views.py`

```python
# Modified to return up to 5 candidates instead of 1
gazetteer_results = gazetteer_manager.fast_geocode(
    location_query, country_code=country_code, max_results=5
)

comprehensive_results = gazetteer_manager.comprehensive_search(
    location_query, country_code=country_code, max_results=5
)
```

### 2. Intelligent Disambiguation Logic

The system applies strategic disambiguation in order of priority:

#### Strategy 1: Explicit Country Code Match
If the user provided a country code parameter, prioritise locations in that country:
```python
if country_code:
    country_matches = [c for c in candidates if getattr(c, 'country_code', '').upper() == country_code.upper()]
    if country_matches:
        return self._rank_by_importance(country_matches)[0]
```

#### Strategy 2: Platform Geographic Bias
For WhatsWhere (UK-focused platform), prioritise UK locations:
```python
platform_country_bias = ['GBR', 'GB']  # UK bias for WhatsWhere platform
for bias_country in platform_country_bias:
    biased_matches = [c for c in candidates if getattr(c, 'country_code', '').upper() == bias_country.upper()]
    if biased_matches:
        logger.info(f"Disambiguation: Using {bias_country} bias for '{location_query}'")
        return self._rank_by_importance(biased_matches)[0]
```

#### Strategy 3: Feature Type Preference
Prefer populated places (cities/towns) over administrative regions:
```python
populated_places = [c for c in candidates if getattr(c, 'feature_class', '') == 'P']
if populated_places:
    return self._rank_by_importance(populated_places)[0]
```

#### Strategy 4: Importance Ranking
Rank by composite score of importance, population, and confidence:
```python
def get_ranking_score(candidate):
    importance = getattr(candidate, 'importance', 0.0)
    population = getattr(candidate, 'population', 0)
    confidence = getattr(candidate, 'confidence_score', 0.0)

    # Normalize population (log scale to prevent domination by mega-cities)
    pop_score = min(1.0, (population / 1000000) ** 0.3) if population > 0 else 0.0

    return (importance * 0.4) + (pop_score * 0.35) + (confidence * 0.25)
```

### 3. Enhanced API Response Format

The geocoding response now includes disambiguation metadata:

```json
{
  "lat": 51.0632,
  "lon": -1.308,
  "display_name": "Winchester, Hampshire, United Kingdom",
  "country_code": "GB",
  "country_name": "United Kingdom",
  "confidence_score": 0.95,
  "total_candidates": 3,
  "disambiguation_needed": true,
  "alternatives": [
    {
      "lat": 39.2722,
      "lon": -78.4739,
      "display_name": "Winchester, Virginia, United States",
      "country_code": "US",
      "country_name": "United States",
      "place_type": "city",
      "population": 28120,
      "importance": 0.8,
      "confidence_score": 0.92
    },
    {
      "lat": 42.4525,
      "lon": -71.1375,
      "display_name": "Winchester, Massachusetts, United States",
      "country_code": "US",
      "country_name": "United States",
      "place_type": "city",
      "population": 22970,
      "importance": 0.7,
      "confidence_score": 0.89
    }
  ]
}
```

## Frontend User Interface

### 4. LocationDisambiguation Component

**File**: `G:\whatswhere\gis_data_platform\frontend\src\components\LocationDisambiguation.js`

The component provides a user-friendly interface for location selection:

#### Features:
- **Collapsible Design**: Shows warning initially, expands to show alternatives on click
- **Rich Location Display**: Shows country flags, coordinates, population, place type
- **Accessible Interaction**: Keyboard navigation and screen reader support
- **Visual Hierarchy**: Clear distinction between current location and alternatives

#### Visual Design:
```jsx
// Warning indicator with expand/collapse
<div className="mt-3 p-4 bg-amber-50 border border-amber-200 rounded-lg">
  <div className="flex items-center">
    <div className="text-amber-600 mr-2">⚠️</div>
    <h4 className="text-sm font-semibold text-amber-900 mb-1">
      Multiple locations found
    </h4>
  </div>

  // Alternative location cards with hover states
  {alternatives.map((location, index) => (
    <div className="p-3 bg-white border border-amber-200 rounded hover:border-amber-300 cursor-pointer group">
      <div className="flex items-center space-x-3">
        <div className="text-lg">{getLocationTypeIcon(location.place_type)}</div>
        <div className="flex-1">
          <div className="flex items-center space-x-2">
            <h5 className="font-medium text-gray-900 group-hover:text-amber-700">
              {location.display_name}
            </h5>
            <span>{getCountryFlag(location.country_code)}</span>
          </div>
          <div className="text-xs text-gray-600">
            <span>📍 {formatCoordinates(location.lat, location.lon)}</span>
            <span>👥 {formatPopulation(location.population)}</span>
          </div>
        </div>
      </div>
    </div>
  ))}
</div>
```

### 5. SearchResults Integration

**File**: `G:\whatswhere\gis_data_platform\frontend\src\components\SearchResults.js`

The disambiguation component is integrated into the search location display area:

#### State Management:
```javascript
const [showDisambiguation, setShowDisambiguation] = useState(false);
const [disambiguationAlternatives, setDisambiguationAlternatives] = useState([]);

// Handle disambiguation metadata from API response
if (locationInfo.disambiguation_needed && locationInfo.alternatives) {
  setDisambiguationAlternatives(locationInfo.alternatives);
  setShowDisambiguation(true);
} else {
  setDisambiguationAlternatives([]);
  setShowDisambiguation(false);
}
```

#### User Interaction:
```javascript
const handleDisambiguationLocationSelect = (alternativeLocation) => {
  // Update URL params to trigger new search with selected location
  const newParams = new URLSearchParams(searchParams);
  newParams.set('lat', alternativeLocation.lat.toString());
  newParams.set('lon', alternativeLocation.lon.toString());
  newParams.set('location', alternativeLocation.display_name);
  if (alternativeLocation.country_code) {
    newParams.set('country', alternativeLocation.country_code);
  }

  // Dismiss disambiguation and trigger new search
  setShowDisambiguation(false);
  setSearchParams(newParams);
};
```

## User Experience Flow

### Normal Flow (No Ambiguity)
1. User searches for "London"
2. System finds clear winner (London, UK due to platform bias)
3. Results display normally with single location context

### Disambiguation Flow (Multiple Candidates)
1. User searches for "Winchester"
2. Backend finds 3 candidates, applies UK bias → selects Winchester, Hampshire, UK
3. Frontend displays location context with amber warning indicator
4. User sees: "⚠️ Multiple locations found. We found 2 other options. Currently showing: United Kingdom"
5. User clicks "Show 2 other options"
6. Interface expands showing Winchester, Virginia, USA and Winchester, Massachusetts, USA
7. User clicks preferred alternative
8. New search executes with selected location, disambiguation dismisses

## Benefits

### 1. **Improved User Experience**
- Users can access all relevant locations, not just the most populous
- Clear indication when ambiguity exists
- Non-intrusive interface that doesn't block primary workflow

### 2. **Platform-Appropriate Results**
- UK bias ensures UK users see UK locations first
- International users can still access alternative locations
- Respects explicit country parameters when provided

### 3. **Intelligent Defaults**
- System makes sensible choices automatically
- Only shows disambiguation when genuinely needed
- Ranking algorithm balances multiple factors appropriately

### 4. **Accessibility**
- Keyboard navigation support
- Screen reader announcements
- High contrast visual indicators
- Clear action buttons

## Technical Implementation Details

### Backend Modifications

1. **Multi-Result Geocoding**: Changed `max_results` from 1 to 5 in both fast and comprehensive search
2. **Disambiguation Methods**: Added `_apply_disambiguation_logic()`, `_rank_by_importance()`, and `_format_alternatives()`
3. **Enhanced Response**: Extended API response with `total_candidates`, `disambiguation_needed`, and `alternatives` fields
4. **Safe Attribute Access**: Used `getattr()` for robust handling of varying gazetteer data structures

### Frontend Modifications

1. **New Component**: Created `LocationDisambiguation.js` with full PropTypes validation
2. **State Management**: Added disambiguation state variables to `SearchResults.js`
3. **Event Handlers**: Implemented location selection and dismissal handlers
4. **UI Integration**: Seamlessly integrated into existing location context display
5. **URL Management**: Updated search parameters to trigger new searches with selected locations

### Configuration Options

The system includes configurable biases that can be adjusted per deployment:

```python
# Platform-specific country bias (can be configured per deployment)
platform_country_bias = ['GBR', 'GB']  # UK bias for WhatsWhere platform

# Ranking weights (can be adjusted based on user feedback)
return (importance * 0.4) + (pop_score * 0.35) + (confidence * 0.25)
```

## Testing Scenarios

### Test Case 1: Winchester Query
**Input**: Search for "Winchester"
**Expected**: Winchester, Hampshire, UK selected by default, 2 US alternatives available
**Result**: ✅ UK bias working correctly

### Test Case 2: Paris Query
**Input**: Search for "Paris"
**Expected**: Paris, France selected by default, Paris, Texas, USA in alternatives
**Result**: ✅ Population and importance ranking working

### Test Case 3: Country-Specific Query
**Input**: Search for "Winchester" with `country_code=US`
**Expected**: Winchester, Virginia, USA selected, UK alternative available
**Result**: ✅ Country parameter overrides platform bias

### Test Case 4: Unique Location
**Input**: Search for "Timbuktu"
**Expected**: Single result, no disambiguation shown
**Result**: ✅ Disambiguation only appears when needed

## Performance Considerations

### Backend Performance
- **Minimal Overhead**: Only processes 5 results instead of 1, negligible impact
- **Caching Effective**: Results cached normally, alternatives included in cache
- **Database Impact**: Single query handles multiple candidates efficiently

### Frontend Performance
- **Lazy Expansion**: Alternatives only rendered when user expands interface
- **Minimal Re-renders**: State management optimized to prevent unnecessary updates
- **Memory Efficient**: Component cleans up state appropriately

## Future Enhancements

### Potential Improvements
1. **Machine Learning Bias**: Learn from user selections to improve future disambiguation
2. **Geographic Context**: Use user's approximate location for smarter defaults
3. **Search History**: Remember user's previous location choices
4. **Bulk Disambiguation**: Handle multiple ambiguous terms in single query
5. **Visual Map Preview**: Show small map previews of alternative locations

### Analytics Integration
Track disambiguation interactions to optimize the system:
- Which alternatives are most commonly selected
- Whether platform bias aligns with user preferences
- Abandon rate when disambiguation is shown

## Maintenance

### Monitoring
- Log disambiguation decisions for analysis: `logger.info(f"Disambiguation: Using {bias_country} bias for '{location_query}'")`
- Track alternative selection rates through user interaction analytics
- Monitor geocoding confidence scores to tune thresholds

### Updates
- Country bias can be adjusted in `SearchView._apply_disambiguation_logic()`
- Ranking weights can be tuned in `_rank_by_importance()` method
- UI styling can be modified in `LocationDisambiguation.js`

---

**Implementation Date**: January 2025
**Status**: Active
**Maintainer**: Platform Team
**Related Issues**: Winchester search functionality, Location ambiguity UX