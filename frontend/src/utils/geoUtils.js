// Geographic utility functions for coordinate formatting and area calculations

// Format coordinates to 4 decimal places
export const formatCoordinate = (coord) => {
  return `${parseFloat(coord).toFixed(4)}°`;
};

// Calculate area from coordinate bounds using Haversine formula
export const calculateAreaKm2 = (bounds) => {
  if (!bounds || bounds.length !== 4) return null;

  const [west, south, east, north] = bounds;

  // Convert degrees to radians
  const degToRad = Math.PI / 180;
  const earthRadius = 6371; // km

  const latDiff = (north - south) * degToRad;
  const lonDiff = (east - west) * degToRad;

  // Use average latitude for more accurate longitude distance
  const avgLat = ((north + south) / 2) * degToRad;

  const latDistance = latDiff * earthRadius;
  const lonDistance = lonDiff * earthRadius * Math.cos(avgLat);

  const areaKm2 = Math.abs(latDistance * lonDistance);

  // Format appropriately based on size
  if (areaKm2 < 0.01) return `${Math.round(areaKm2 * 1000000)}m²`;
  if (areaKm2 < 1) return `${(areaKm2 * 100).toFixed(0)} hectares`;
  if (areaKm2 < 100) return `${areaKm2.toFixed(1)}km²`;
  return `${Math.round(areaKm2)}km²`;
};

// Format file size from bytes
export const formatFileSize = (bytes) => {
  if (bytes === 0) return '0 Bytes';
  const k = 1024;
  const sizes = ['Bytes', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));

  // For GB and above, use 1 decimal place; for smaller units, use no decimal places
  const decimalPlaces = i >= 3 ? 1 : 0;

  return parseFloat((bytes / Math.pow(k, i)).toFixed(decimalPlaces)) + ' ' + sizes[i];
};