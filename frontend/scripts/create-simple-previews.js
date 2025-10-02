/**
 * Simple Style Preview Creator
 * Creates simple colored preview images using HTML5 Canvas API in Puppeteer
 * No external dependencies required
 */

const puppeteer = require('puppeteer');
const fs = require('fs');
const path = require('path');

// Configuration
const PREVIEW_SIZE = 64;
const OUTPUT_DIR = path.join(__dirname, '../src/assets/images/previews');

// Style configurations with representative colors
const STYLES = {
  positron: {
    name: 'Positron',
    filename: 'positron-preview.png',
    description: 'Clean light style',
    primaryColor: '#ffffff',
    secondaryColor: '#f0f0f0',
    accentColor: '#a8d5ff'
  },
  bright: {
    name: 'Bright',
    filename: 'bright-preview.png',
    description: 'High contrast bright style',
    primaryColor: '#fefefe',
    secondaryColor: '#51cf66',
    accentColor: '#4dabf7'
  }
};

/**
 * Generate HTML with canvas-based preview
 */
function generatePreviewHTML(styleConfig, size) {
  return `
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>Preview Generator</title>
  <style>
    body { margin: 0; padding: 0; background: white; }
    canvas { border: 1px solid #ddd; }
  </style>
</head>
<body>
  <canvas id="preview" width="${size}" height="${size}"></canvas>
  <script>
    const canvas = document.getElementById('preview');
    const ctx = canvas.getContext('2d');

    // Style colors
    const colors = {
      primary: '${styleConfig.primaryColor}',
      secondary: '${styleConfig.secondaryColor}',
      accent: '${styleConfig.accentColor}'
    };

    // Fill background
    ctx.fillStyle = colors.primary;
    ctx.fillRect(0, 0, ${size}, ${size});

    // Draw representative map features

    // Water areas (rivers/sea)
    ctx.fillStyle = colors.accent;
    ctx.fillRect(0, 15, ${size}, 8);      // River
    ctx.fillRect(45, 0, ${size - 45}, 25); // Coastal water

    // Land areas
    ctx.fillStyle = colors.secondary;
    ctx.globalAlpha = 0.3;
    ctx.fillRect(0, 25, 45, ${size - 25}); // Main land
    ctx.fillRect(10, 0, 35, 15);           // Land patch

    // Road network
    ctx.globalAlpha = 1.0;
    ctx.strokeStyle = colors.primary;
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(12, 0);
    ctx.lineTo(12, ${size});
    ctx.moveTo(0, 30);
    ctx.lineTo(${size}, 30);
    ctx.moveTo(25, 15);
    ctx.lineTo(27, 35);
    ctx.stroke();

    // Urban areas/buildings
    ctx.fillStyle = colors.secondary;
    ctx.globalAlpha = 0.6;
    ctx.fillRect(5, 35, 4, 4);
    ctx.fillRect(15, 37, 3, 3);
    ctx.fillRect(30, 40, 5, 3);
    ctx.fillRect(8, 45, 3, 3);
    ctx.fillRect(20, 50, 4, 4);

    window.previewReady = true;
  </script>
</body>
</html>`;
}

/**
 * Generate preview for a single style
 */
async function generateStylePreview(page, styleName, styleConfig) {
  console.log(`Generating simple preview for ${styleName} (${styleConfig.name})...`);

  try {
    const html = generatePreviewHTML(styleConfig, PREVIEW_SIZE);

    await page.setContent(html, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.previewReady, { timeout: 10000 });

    // Take screenshot of the canvas
    const canvasElement = await page.$('#preview');
    const screenshot = await canvasElement.screenshot({ type: 'png' });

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
 * Main function
 */
async function generateSimplePreviews() {
  console.log('🎨 Simple Style Preview Generator');
  console.log('=================================');
  console.log(`Output directory: ${OUTPUT_DIR}`);
  console.log('');

  if (!fs.existsSync(OUTPUT_DIR)) {
    fs.mkdirSync(OUTPUT_DIR, { recursive: true });
  }

  const browser = await puppeteer.launch({
    headless: true,
    args: ['--no-sandbox', '--disable-setuid-sandbox']
  });

  try {
    const page = await browser.newPage();
    await page.setViewport({
      width: PREVIEW_SIZE + 20,
      height: PREVIEW_SIZE + 20,
      deviceScaleFactor: 2
    });

    let successCount = 0;
    const totalStyles = Object.keys(STYLES).length;

    for (const [styleName, styleConfig] of Object.entries(STYLES)) {
      const success = await generateStylePreview(page, styleName, styleConfig);
      if (success) successCount++;
    }

    console.log('');
    console.log('=================================');
    console.log(`✓ Generated ${successCount}/${totalStyles} previews successfully`);

  } finally {
    await browser.close();
  }
}

if (require.main === module) {
  generateSimplePreviews().catch(console.error);
}

module.exports = { generateSimplePreviews };