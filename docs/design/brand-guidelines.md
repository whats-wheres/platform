# Brand Guidelines - What's Where Platform

This document outlines the comprehensive brand guidelines for the What's Where geospatial data platform, ensuring consistency across all digital experiences.

## Brand Identity

### Mission Statement
"To democratize access to geospatial data through intelligent discovery and seamless integration tools."

### Brand Personality
- **Innovative:** Cutting-edge technology for geospatial data discovery
- **Accessible:** User-friendly interface for all skill levels
- **Reliable:** Trusted source for accurate geospatial information
- **Comprehensive:** One-stop platform for diverse data needs
- **Professional:** Enterprise-grade solutions with academic rigor

## Visual Identity

### Logo System

#### Primary Logo
The What's Where logo features a distinctive "W/" symbol with gradient coloring that represents the convergence of geographic data streams.

**Logo Specifications:**
- **File Format:** SVG (primary), PNG (fallback)
- **Color Version:** Full-color gradient on dark backgrounds
- **Minimum Size:** 120px width (digital), 1 inch width (print)
- **Clear Space:** 2x logo height on all sides

#### Logo Usage
- **Primary:** Full-color gradient version on dark backgrounds
- **Secondary:** Single-color version for limited color applications
- **Reversed:** White version for dark backgrounds when gradient isn't feasible

### Color Palette

#### Primary Colors
```css
:root {
  --brand-bg: #050000;        /* Rich Black */
  --brand-fg: #e8e8e8;        /* Light Platinum */
  --brand-accent-1: #b88af4;  /* Light Purple */
  --brand-accent-2: #9bb1d6;  /* Dusty Blue */
  --brand-accent-3: #6bff25;  /* Electric Green */
}
```

#### Color Applications

**Rich Black (#050000)**
- **Usage:** Primary background color, text on light backgrounds
- **Accessibility:** WCAG AAA contrast ratio with light colors
- **Psychology:** Sophistication, depth, premium quality
- **Applications:** Page backgrounds, headers, navigation

**Light Platinum (#e8e8e8)**
- **Usage:** Primary text color on dark backgrounds
- **Accessibility:** 17.3:1 contrast ratio with brand black
- **Psychology:** Clarity, readability, modern aesthetics
- **Applications:** Body text, labels, secondary information

**Light Purple (#b88af4)**
- **Usage:** Primary interactive elements, data visualization
- **Accessibility:** 9.2:1 contrast ratio on dark backgrounds
- **Psychology:** Innovation, technology, creativity
- **Applications:** Buttons, links, vector data representation

**Dusty Blue (#9bb1d6)**
- **Usage:** Secondary interactive elements, complementary accents
- **Accessibility:** 10.8:1 contrast ratio on dark backgrounds
- **Psychology:** Trust, reliability, professionalism
- **Applications:** Secondary buttons, raster data representation, navigation elements

**Electric Green (#6bff25)**
- **Usage:** Success states, call-to-action elements, highlights
- **Accessibility:** 15.4:1 contrast ratio on dark backgrounds
- **Psychology:** Growth, success, environmental consciousness
- **Applications:** Success messages, primary CTAs, active states, 3D data representation

#### Gradient Applications

**Primary Gradient**
```css
linear-gradient(135deg, #b88af4, #9bb1d6, #6bff25)
```
- **Usage:** Hero sections, primary buttons, brand elements
- **Direction:** 135-degree diagonal for dynamic movement
- **Applications:** Headers, call-to-action buttons, loading states

**Hero Gradient**
```css
linear-gradient(135deg, #b88af4 0%, #b292ee 25%, #9bb1d6 50%, #91c1b3 75%, #6bff25 100%)
```
- **Usage:** Large background areas, hero sections
- **Transition Points:** Smooth color stops for seamless blending
- **Applications:** Page headers, section backgrounds, splash screens

### Typography

#### Primary Typeface: Raleway
- **Weight:** 500 (Medium)
- **Usage:** Headlines, titles, branding elements
- **Character:** Modern, geometric, clean lines
- **Licensing:** Open Font License (free for commercial use)

**Typography Scale (Raleway)**
- **Display (7xl):** 4.5rem (72px) - Hero headlines
- **H1 (5xl):** 3rem (48px) - Page titles
- **H2 (4xl):** 2.25rem (36px) - Section headers
- **H3 (3xl):** 1.875rem (30px) - Subsection headers
- **H4 (2xl):** 1.5rem (24px) - Component headers
- **H5 (xl):** 1.25rem (20px) - Small headers

#### Secondary Typeface: Open Sans
- **Weights:** 400 (Regular), 500 (Medium), 600 (Semi-bold)
- **Usage:** Body text, captions, interface elements
- **Character:** Humanist, readable, versatile
- **Licensing:** Apache License 2.0 (free for commercial use)

**Typography Scale (Open Sans)**
- **Body Large:** 1.125rem (18px) - Prominent body text
- **Body:** 1rem (16px) - Standard body text
- **Body Small:** 0.875rem (14px) - Secondary information
- **Caption:** 0.75rem (12px) - Fine print, metadata

#### Typography Hierarchy

**Headings (Raleway Medium)**
- Use for all headlines and page structure
- Apply gradient text treatment for emphasis
- Maintain consistent line-height: 1.1-1.3
- Letter spacing: -0.025em for large sizes

**Body Text (Open Sans)**
- Regular (400) for standard content
- Medium (500) for emphasis and labels
- Semi-bold (600) for strong emphasis
- Line-height: 1.6 for optimal readability

### Iconography

#### Icon Style
- **Style:** Outline icons with 2px stroke weight
- **Library:** Heroicons (matches existing React implementation)
- **Color:** Follow brand color hierarchy
- **Sizing:** 16px, 20px, 24px standard sizes

#### Data Type Icons
- **Vector Data:** 📍 Map pin / Point symbols
- **Raster Data:** 🗺️ Grid / Satellite imagery
- **Time Series:** 📊 Chart / Graph symbols
- **3D Data:** 🏢 Building / Elevation symbols
- **Tabular Data:** 📋 Table / Spreadsheet symbols

### Spacing and Layout

#### Grid System
- **Container Max Width:** 1280px (7xl)
- **Breakpoints:** 
  - Mobile: 320px - 768px
  - Tablet: 768px - 1024px
  - Desktop: 1024px+
- **Gutters:** 16px mobile, 24px tablet, 32px desktop

#### Spacing Scale
```css
:root {
  --space-xs: 0.25rem;   /* 4px */
  --space-sm: 0.5rem;    /* 8px */
  --space-md: 0.75rem;   /* 12px */
  --space-lg: 1rem;      /* 16px */
  --space-xl: 1.5rem;    /* 24px */
  --space-2xl: 2rem;     /* 32px */
  --space-3xl: 3rem;     /* 48px */
  --space-4xl: 4rem;     /* 64px */
}
```

#### Border Radius
- **Small:** 4px - Badges, tags
- **Medium:** 8px - Buttons, form fields
- **Large:** 12px - Cards, panels
- **Extra Large:** 16px - Major components
- **2X Large:** 24px - Hero elements

## Interactive Elements

### Buttons

#### Primary Button
- **Background:** Brand primary gradient
- **Text:** White (#ffffff)
- **Padding:** 12px 24px (standard), 16px 32px (large)
- **Border Radius:** 12px
- **Font:** Open Sans Medium (500)
- **Hover:** Slight gradient shift + 2px lift
- **Active:** Scale to 98%

#### Secondary Button
- **Background:** Brand background elevated (#0a0505)
- **Text:** Brand foreground (#e8e8e8)
- **Border:** 1px solid rgba(232, 232, 232, 0.2)
- **Hover:** Background shift + border brightness increase
- **Active:** Scale to 99%

#### Button States
- **Default:** Standard appearance
- **Hover:** Subtle animations, color shifts
- **Active/Pressed:** Scale down slightly
- **Disabled:** 50% opacity, no interactions
- **Focus:** Green outline (accessibility)

### Form Elements

#### Input Fields
- **Background:** Brand background elevated
- **Border:** 1px solid rgba(232, 232, 232, 0.2)
- **Text:** Brand foreground
- **Placeholder:** Brand foreground subtle
- **Focus:** Green border with glow effect
- **Padding:** 12px 16px

#### Form Validation
- **Success:** Green (#6bff25) accents
- **Warning:** Amber (#f59e0b) accents  
- **Error:** Red (#ef4444) accents
- **Info:** Blue (#3b82f6) accents

### Cards and Panels

#### Card Styling
- **Background:** Brand background elevated
- **Border:** 1px solid rgba(232, 232, 232, 0.1)
- **Border Radius:** 12px
- **Shadow:** Custom brand shadow with purple tint
- **Hover:** Lift effect with enhanced shadow
- **Padding:** 24px

#### Panel Hierarchy
- **Level 1:** Page background (#050000)
- **Level 2:** Elevated background (#0a0505) 
- **Level 3:** Card background with border
- **Level 4:** Highlighted sections with gradient accents

## Data Visualization

### Map Styling

#### Dataset Footprints
- **Vector Data:** Green (#6bff25) - solid fill
- **Raster Data:** Red (#ef4444) - grid pattern
- **Time Series:** Amber (#f59e0b) - dashed outline
- **3D Data:** Purple (#b88af4) - elevated appearance
- **Tabular Data:** Cyan (#06b6d4) - table icon overlay

#### Licensing Indicators
- **Open Data:** Solid fills, 60% opacity
- **Licensed Data:** Dashed borders, 30% opacity
- **Restricted:** Dotted borders, 15% opacity

### Charts and Graphs
- **Primary Series:** Brand gradient
- **Secondary Series:** Individual brand colors
- **Grid Lines:** 10% opacity brand foreground
- **Labels:** Brand foreground with appropriate contrast
- **Tooltips:** Brand background elevated with borders

## Motion and Animation

### Animation Principles
- **Duration:** 150ms (micro), 300ms (standard), 500ms (complex)
- **Easing:** cubic-bezier(0.4, 0, 0.2, 1) - smooth acceleration
- **Respect:** prefers-reduced-motion for accessibility
- **Performance:** GPU-accelerated transforms and opacity

### Brand-Specific Animations
- **Gradient Flow:** Subtle background animation for hero sections
- **Pulse Effects:** Brand-colored glows for interactive elements
- **Loading States:** Shimmer effects using brand gradients
- **Page Transitions:** Smooth fades with brand accent reveals

## Accessibility Standards

### Color Contrast
- **AAA Compliance:** 7:1 contrast ratio maintained
- **Brand Black on Light:** 17.3:1 ratio ✅
- **Light Purple on Dark:** 9.2:1 ratio ✅
- **Dusty Blue on Dark:** 10.8:1 ratio ✅
- **Electric Green on Dark:** 15.4:1 ratio ✅

### Focus Indicators
- **Color:** Electric green (#6bff25)
- **Style:** 2px solid outline with 4px shadow
- **Offset:** 2px from element edge
- **Visibility:** High contrast on all backgrounds

### Screen Reader Support
- **Headings:** Proper semantic hierarchy (h1-h6)
- **Labels:** Descriptive ARIA labels for all interactions
- **Status:** Live regions for dynamic content updates
- **Navigation:** Keyboard accessibility for all features

## Implementation Guidelines

### CSS Architecture
```css
/* Brand Variables */
@import './styles/brand-variables.css';

/* Component Styles */
@import './styles/typography.css';
@import './styles/animations.css';
@import './styles/gradients.css';
```

### Component Naming
- **BEM Methodology:** Block__Element--Modifier
- **Brand Prefix:** Use `.brand-` for brand-specific components
- **Utility Classes:** `.text-brand-accent-1`, `.bg-gradient-primary`

### Development Standards
1. **Always use CSS custom properties** for brand colors
2. **Implement proper focus states** for all interactive elements
3. **Test with screen readers** and keyboard navigation
4. **Maintain consistent spacing** using the defined scale
5. **Follow typography hierarchy** for information architecture

## Brand Voice and Tone

### Voice Characteristics
- **Professional** but approachable
- **Technical** without being intimidating  
- **Helpful** and solution-oriented
- **Inclusive** and accessible language
- **Clear** and concise communication

### Tone Variations
- **Marketing:** Enthusiastic, benefit-focused
- **Documentation:** Instructional, comprehensive
- **Error Messages:** Supportive, solution-oriented
- **Success States:** Encouraging, affirming
- **Interface Labels:** Clear, descriptive

### Writing Style
- **Active Voice:** Preferred over passive construction
- **Sentence Length:** 15-20 words average
- **Paragraph Length:** 3-4 sentences maximum
- **Technical Terms:** Defined when first introduced
- **Jargon:** Avoided or explained clearly

## Quality Assurance

### Brand Compliance Checklist
- [ ] Colors match exact hex values
- [ ] Typography uses specified font families and weights
- [ ] Contrast ratios meet AAA standards
- [ ] Interactive elements have proper focus states
- [ ] Animations respect motion preferences
- [ ] Loading states use brand theming
- [ ] Icons follow established style guidelines
- [ ] Spacing follows the defined scale

### Testing Requirements
- **Visual Regression:** Automated screenshot comparisons
- **Accessibility:** WCAG AAA compliance verification
- **Performance:** Animation frame rates and loading times
- **Cross-browser:** Chrome, Firefox, Safari, Edge compatibility
- **Responsive:** Mobile, tablet, desktop breakpoint testing

---

*These brand guidelines ensure consistent, accessible, and engaging user experiences across all What's Where platform touchpoints while maintaining the highest standards of visual design and user experience.*