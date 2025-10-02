/**
 * Map Style Preview Generator
 * Generates static preview images for OpenFreeMap styles using headless browser
 * Industry standard approach similar to MapTiler, MapBox, Google Static APIs
 */

const puppeteer = require('puppeteer');
const fs = require('fs');
const path = require('path');

// Configuration
const PREVIEW_SIZE = 64; // 64x64px like industry standard
const UK_CENTER = [-1.5, 55.0]; // Geographic center of UK
const ZOOM_LEVEL = 5; // Good overview of British Isles
const OUTPUT_DIR = path.join(__dirname, '../src/assets/images/previews');

// OpenFreeMap styles to generate previews for
const STYLES = {
  liberty: {
    name: 'Liberty',
    url: 'https://tiles.openfreemap.org/styles/liberty',
    filename: 'liberty-preview.png'
  },
  positron: {
    name: 'Positron',
    url: 'https://tiles.openfreemap.org/styles/positron',
    filename: 'positron-preview.png'
  },
  bright: {
    name: 'Bright',
    url: 'https://tiles.openfreemap.org/styles/bright',
    filename: 'bright-preview.png'
  }
};

/**
 * Generate HTML page for rendering map
 */
function generateMapHTML(styleUrl, center, zoom, size) {
  return `
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>Map Preview Generator</title>
  <script src="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js"></script>
  <link href="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css" rel="stylesheet" />
  <style>
    body { margin: 0; padding: 0; }
    #map { width: ${size}px; height: ${size}px; }
  </style>
</head>
<body>
  <div id="map"></div>
  <script>
    window.mapLoaded = false;

    const map = new maplibregl.Map({
      container: 'map',
      style: '${styleUrl}',
      center: [${center[0]}, ${center[1]}],
      zoom: ${zoom},
      attributionControl: false,
      logoControl: false
    });

    map.on('load', () => {
      // Wait longer for tiles to load properly
      setTimeout(() => {
        window.mapLoaded = true;
        console.log('Map loaded successfully for style: ${styleUrl}');
      }, 5000);
    });

    map.on('error', (e) => {
      console.error('Map error:', e);
      window.mapLoaded = true; // Continue even with errors
    });
  </script>
</body>
</html>`;
}

/**
 * Generate preview for a single style
 */
async function generateStylePreview(page, styleName, styleConfig) {
  console.log(`Generating preview for ${styleName} (${styleConfig.name})...`);
  console.log(`Style URL: ${styleConfig.url}`);

  try {
    // Generate HTML for this style
    const html = generateMapHTML(
      styleConfig.url,
      UK_CENTER,
      ZOOM_LEVEL,
      PREVIEW_SIZE
    );

    // Set page content
    await page.setContent(html, { waitUntil: 'networkidle0' });

    // Wait for map to load with longer timeout
    await page.waitForFunction(() => window.mapLoaded, { timeout: 60000 });

    // Take screenshot of the map element
    const mapElement = await page.$('#map');
    const screenshot = await mapElement.screenshot({ type: 'png' });

    // Save to file
    const outputPath = path.join(OUTPUT_DIR, styleConfig.filename);
    fs.writeFileSync(outputPath, screenshot);

    console.log(`✓ Generated ${styleName} preview: ${outputPath}`);
    return true;

  } catch (error) {
    console.error(`✗ Failed to generate ${styleName} preview:`, error.message);
    return false;
  }
}

/**
 * Main function to generate all previews
 */
async function generateAllPreviews() {
  console.log('🗺️  Map Style Preview Generator');
  console.log('===============================');
  console.log(`Output directory: ${OUTPUT_DIR}`);
  console.log(`Preview size: ${PREVIEW_SIZE}x${PREVIEW_SIZE}px`);
  console.log(`Center: [${UK_CENTER.join(', ')}] (UK)`);
  console.log(`Zoom: ${ZOOM_LEVEL}`);
  console.log('');

  // Ensure output directory exists
  if (!fs.existsSync(OUTPUT_DIR)) {
    fs.mkdirSync(OUTPUT_DIR, { recursive: true });
    console.log(`Created output directory: ${OUTPUT_DIR}`);
  }

  // Launch headless browser
  console.log('Launching headless browser...');
  const browser = await puppeteer.launch({
    headless: true,
    args: ['--no-sandbox', '--disable-setuid-sandbox']
  });

  try {
    const page = await browser.newPage();

    // Capture console logs for debugging
    page.on('console', msg => {
      console.log('Browser console:', msg.text());
    });

    page.on('requestfailed', request => {
      console.log('Request failed:', request.url(), request.failure()?.errorText);
    });

    // Set viewport to match preview size
    await page.setViewport({
      width: PREVIEW_SIZE,
      height: PREVIEW_SIZE,
      deviceScaleFactor: 2 // For crisp images
    });

    let successCount = 0;
    const totalStyles = Object.keys(STYLES).length;

    // Generate preview for each style with delay between each
    for (const [styleName, styleConfig] of Object.entries(STYLES)) {
      const success = await generateStylePreview(page, styleName, styleConfig);
      if (success) successCount++;

      // Wait between styles to avoid overwhelming the server
      if (successCount < totalStyles) {
        console.log('Waiting 3 seconds before next style...');
        await new Promise(resolve => setTimeout(resolve, 3000));
      }
    }

    console.log('');
    console.log('===============================');
    console.log(`✓ Generated ${successCount}/${totalStyles} previews successfully`);

    if (successCount === totalStyles) {
      console.log('🎉 All style previews generated successfully!');
    } else {
      console.log('⚠️  Some previews failed to generate');
    }

  } catch (error) {
    console.error('Error during preview generation:', error);
  } finally {
    await browser.close();
  }
}

/**
 * CLI execution
 */
if (require.main === module) {
  generateAllPreviews().catch(console.error);
}

module.exports = { generateAllPreviews };