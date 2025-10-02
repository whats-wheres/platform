/**
 * Fallback Map Style Preview Generator
 * Creates representative preview images for map styles using Canvas API
 * Used when external style URLs fail to load properly
 */

const { createCanvas } = require('canvas');
const fs = require('fs');
const path = require('path');

// Configuration
const PREVIEW_SIZE = 64; // 64x64px like industry standard
const OUTPUT_DIR = path.join(__dirname, '../src/assets/images/previews');

// Style configurations with representative colors and patterns
const STYLES = {
  liberty: {
    name: 'Liberty',
    filename: 'liberty-preview.png',
    colors: {
      background: '#f8f9fa', // Light background
      water: '#a8d5ff',      // Blue water
      land: '#e8f5e8',       // Light green land
      roads: '#ffffff',      // White roads
      buildings: '#d4d4d8'   // Grey buildings
    }
  },
  positron: {
    name: 'Positron',
    filename: 'positron-preview.png',
    colors: {
      background: '#ffffff', // Pure white background
      water: '#e6f3ff',      // Very light blue water
      land: '#f9f9f9',       // Very light grey land
      roads: '#ffffff',      // White roads
      buildings: '#efefef'   // Light grey buildings
    }
  },
  bright: {
    name: 'Bright',
    filename: 'bright-preview.png',
    colors: {
      background: '#fefefe', // Bright white background
      water: '#4dabf7',      // Bright blue water
      land: '#51cf66',       // Bright green land
      roads: '#fff3cd',      // Light yellow roads
      buildings: '#fd7e14'   // Orange buildings
    }
  }
};

/**
 * Generate a representative preview for a map style
 */
function generateStylePreview(styleName, styleConfig) {
  console.log(`Generating fallback preview for ${styleName} (${styleConfig.name})...`);

  const canvas = createCanvas(PREVIEW_SIZE, PREVIEW_SIZE);
  const ctx = canvas.getContext('2d');

  // Fill background
  ctx.fillStyle = styleConfig.colors.background;
  ctx.fillRect(0, 0, PREVIEW_SIZE, PREVIEW_SIZE);

  // Draw water areas (representing rivers/coastline)
  ctx.fillStyle = styleConfig.colors.water;

  // River-like water feature
  ctx.fillRect(0, 15, PREVIEW_SIZE, 8);
  ctx.fillRect(20, 20, 30, 5);

  // Coastal water
  ctx.fillRect(45, 0, PREVIEW_SIZE - 45, 25);

  // Draw land areas
  ctx.fillStyle = styleConfig.colors.land;

  // Land patches
  ctx.fillRect(0, 25, 45, PREVIEW_SIZE - 25);
  ctx.fillRect(10, 0, 35, 15);

  // Draw roads
  ctx.fillStyle = styleConfig.colors.roads;
  ctx.strokeStyle = styleConfig.colors.roads;
  ctx.lineWidth = 1;

  // Main roads
  ctx.fillRect(12, 0, 2, PREVIEW_SIZE);
  ctx.fillRect(0, 30, PREVIEW_SIZE, 2);
  ctx.fillRect(25, 15, 2, 20);

  // Draw buildings/urban areas
  ctx.fillStyle = styleConfig.colors.buildings;

  // Building blocks
  ctx.fillRect(5, 35, 4, 4);
  ctx.fillRect(15, 37, 3, 3);
  ctx.fillRect(30, 40, 5, 3);
  ctx.fillRect(8, 45, 3, 3);
  ctx.fillRect(20, 50, 4, 4);
  ctx.fillRect(35, 55, 3, 3);

  // Save to file
  const outputPath = path.join(OUTPUT_DIR, styleConfig.filename);
  const buffer = canvas.toBuffer('image/png');
  fs.writeFileSync(outputPath, buffer);

  console.log(`✓ Generated fallback preview: ${outputPath}`);
  return true;
}

/**
 * Main function to generate all fallback previews
 */
async function generateAllFallbackPreviews() {
  console.log('🎨 Fallback Map Style Preview Generator');
  console.log('=====================================');
  console.log(`Output directory: ${OUTPUT_DIR}`);
  console.log(`Preview size: ${PREVIEW_SIZE}x${PREVIEW_SIZE}px`);
  console.log('');

  // Ensure output directory exists
  if (!fs.existsSync(OUTPUT_DIR)) {
    fs.mkdirSync(OUTPUT_DIR, { recursive: true });
    console.log(`Created output directory: ${OUTPUT_DIR}`);
  }

  let successCount = 0;
  const totalStyles = Object.keys(STYLES).length;

  // Generate preview for each style
  for (const [styleName, styleConfig] of Object.entries(STYLES)) {
    try {
      const success = generateStylePreview(styleName, styleConfig);
      if (success) successCount++;
    } catch (error) {
      console.error(`✗ Failed to generate ${styleName} preview:`, error.message);
    }
  }

  console.log('');
  console.log('=====================================');
  console.log(`✓ Generated ${successCount}/${totalStyles} fallback previews successfully`);

  if (successCount === totalStyles) {
    console.log('🎉 All fallback previews generated successfully!');
  } else {
    console.log('⚠️  Some previews failed to generate');
  }
}

/**
 * CLI execution
 */
if (require.main === module) {
  generateAllFallbackPreviews().catch(console.error);
}

module.exports = { generateAllFallbackPreviews };