/**
 * MapLibre Theme Control - Native control implementing IControl interface
 * Professional theme switching control that matches MapLibre's native styling
 */

// Import preview images
import libertyPreview from '../assets/images/previews/liberty-preview.png';
import positronPreview from '../assets/images/previews/positron-preview.png';
import brightPreview from '../assets/images/previews/bright-preview.png';

class MapLibreThemeControl {
  constructor(options = {}) {
    this.styles = options.styles || {};
    this.currentTheme = options.initialTheme || 'openmaptiles';
    this.onThemeChange = options.onThemeChange || (() => {});
    this.position = options.position || 'top-right';

    // Theme configuration with British English labels
    this.themes = {
      openmaptiles: {
        name: 'OpenMapTiles',
        description: 'Standard OpenStreetMap style with detailed features',
        iconSvg: this._getGlobeIconSvg(),
        previewColor: '#2563eb',
        previewImage: libertyPreview // Using liberty as placeholder
      },
      liberty: {
        name: 'Liberty',
        description: 'Vector street map with detailed features',
        iconSvg: this._getMapIconSvg(),
        previewColor: '#3b82f6',
        previewImage: libertyPreview
      },
      positron: {
        name: 'Positron',
        description: 'Clean light theme for data visualisation',
        iconSvg: this._getSunIconSvg(),
        previewColor: '#6b7280',
        previewImage: positronPreview
      },
      bright: {
        name: 'Bright',
        description: 'High contrast theme with vivid colours',
        iconSvg: this._getSparklesIconSvg(),
        previewColor: '#f59e0b',
        previewImage: brightPreview
      },
      darkMatter: {
        name: 'Dark Matter',
        description: 'Dark theme optimised for data visualisation',
        iconSvg: this._getMoonIconSvg(),
        previewColor: '#1f2937',
        previewImage: positronPreview // Using positron as placeholder
      },
      terrain: {
        name: 'Terrain',
        description: 'Topographic style with contours and hillshading',
        iconSvg: this._getMountainIconSvg(),
        previewColor: '#059669',
        previewImage: brightPreview // Using bright as placeholder
      },
      maptiler3d: {
        name: '3D Buildings',
        description: '3D extruded buildings with detailed urban features',
        iconSvg: this._getCubeIconSvg(),
        previewColor: '#7c3aed',
        previewImage: libertyPreview // Using liberty as placeholder
      }
    };

    this._map = null;
    this._container = null;
    this._isExpanded = false;
    this._toggleButton = null;
    this._dropdown = null;

    // Bind methods
    this._handleToggle = this._handleToggle.bind(this);
    this._handleThemeSelect = this._handleThemeSelect.bind(this);
    this._handleClickOutside = this._handleClickOutside.bind(this);
    this._handleKeyDown = this._handleKeyDown.bind(this);
  }

  onAdd(map) {
    this._map = map;

    // Create main container with native MapLibre classes
    this._container = document.createElement('div');
    this._container.className = 'maplibregl-ctrl-group maplibregl-ctrl';

    // Create compact toggle button (29x29px like other controls)
    this._toggleButton = document.createElement('button');
    this._toggleButton.className = 'maplibregl-ctrl-icon maplibre-theme-toggle';
    this._toggleButton.type = 'button';
    this._toggleButton.setAttribute('aria-label', 'Map Style');
    this._toggleButton.setAttribute('aria-expanded', 'false');
    this._toggleButton.setAttribute('title', 'Map Style');

    // Update button with current theme icon
    this._updateToggleButton();

    // Add event listeners
    this._toggleButton.addEventListener('click', this._handleToggle);
    this._toggleButton.addEventListener('keydown', this._handleKeyDown);

    // Create dropdown
    this._createDropdown();

    // Assemble control
    this._container.appendChild(this._toggleButton);
    this._container.appendChild(this._dropdown);

    // Add CSS and global listeners
    this._addStyles();
    document.addEventListener('click', this._handleClickOutside);

    // Load saved preference
    this._loadThemePreference();

    return this._container;
  }

  onRemove() {
    if (this._container && this._container.parentNode) {
      this._container.parentNode.removeChild(this._container);
    }
    document.removeEventListener('click', this._handleClickOutside);
    this._map = null;
    this._container = null;
  }

  getDefaultPosition() {
    return this.position;
  }

  /**
   * Update toggle button with current theme icon
   * @private
   */
  _updateToggleButton() {
    const currentTheme = this.themes[this.currentTheme];
    if (currentTheme && this._toggleButton) {
      this._toggleButton.innerHTML = currentTheme.iconSvg;
    }
  }

  /**
   * Create the dropdown menu
   * @private
   */
  _createDropdown() {
    this._dropdown = document.createElement('div');
    this._dropdown.className = 'maplibre-theme-dropdown';
    this._dropdown.setAttribute('role', 'menu');
    this._dropdown.style.display = 'none';

    Object.entries(this.themes).forEach(([themeKey, theme]) => {
      const option = document.createElement('button');
      option.className = 'maplibre-theme-option';
      option.type = 'button';
      option.setAttribute('role', 'menuitem');
      option.setAttribute('data-theme', themeKey);
      option.setAttribute('aria-label', `Switch to ${theme.name} theme: ${theme.description}`);

      // Mini preview (48x48px square for better visibility)
      const miniPreview = document.createElement('div');
      miniPreview.className = 'maplibre-theme-mini-preview';
      miniPreview.style.backgroundImage = `url(${theme.previewImage})`;
      miniPreview.style.backgroundSize = 'cover';
      miniPreview.style.backgroundPosition = 'center';
      miniPreview.style.backgroundColor = theme.previewColor; // Fallback color

      // Theme details
      const details = document.createElement('div');
      details.className = 'maplibre-theme-details';

      const name = document.createElement('div');
      name.className = 'maplibre-theme-name';
      name.textContent = theme.name;

      const description = document.createElement('div');
      description.className = 'maplibre-theme-description';
      description.textContent = theme.description;

      details.appendChild(name);
      details.appendChild(description);

      // Active indicator
      const activeIcon = document.createElement('div');
      activeIcon.className = 'maplibre-theme-active-icon';
      activeIcon.innerHTML = this._getCheckmarkSvg();

      // Assemble option
      option.appendChild(miniPreview);
      option.appendChild(details);
      option.appendChild(activeIcon);

      // Event listeners
      option.addEventListener('click', () => this._handleThemeSelect(themeKey));
      option.addEventListener('keydown', this._handleKeyDown);

      this._dropdown.appendChild(option);
    });

    this._updateActiveStates();
  }

  /**
   * Update active states
   * @private
   */
  _updateActiveStates() {
    if (!this._dropdown) return;

    const options = this._dropdown.querySelectorAll('.maplibre-theme-option');
    options.forEach(option => {
      const themeKey = option.getAttribute('data-theme');
      const isActive = themeKey === this.currentTheme;

      option.classList.toggle('active', isActive);
      option.setAttribute('aria-pressed', isActive.toString());

      const activeIcon = option.querySelector('.maplibre-theme-active-icon');
      if (activeIcon) {
        activeIcon.style.display = isActive ? 'flex' : 'none';
      }
    });

    this._updateToggleButton();
  }

  /**
   * Handle toggle click
   * @private
   */
  _handleToggle(event) {
    event.stopPropagation();
    this._isExpanded = !this._isExpanded;

    if (this._isExpanded) {
      this._showDropdown();
    } else {
      this._hideDropdown();
    }
  }

  /**
   * Handle theme selection
   * @private
   */
  _handleThemeSelect(themeKey) {
    if (themeKey === this.currentTheme) {
      this._hideDropdown();
      return;
    }

    this.currentTheme = themeKey;
    this._updateActiveStates();
    this._hideDropdown();
    this._saveThemePreference();

    // Trigger theme change callback
    if (this.styles[themeKey]) {
      this.onThemeChange(themeKey, this.styles[themeKey]);
    }
  }

  /**
   * Show dropdown
   * @private
   */
  _showDropdown() {
    if (this._dropdown) {
      // Detect control position and adjust dropdown positioning
      const controlPosition = this._getControlPosition();

      // Remove all position classes first
      this._dropdown.classList.remove('dropdown-above', 'dropdown-left', 'dropdown-right');

      if (controlPosition.includes('bottom')) {
        this._dropdown.classList.add('dropdown-above');
      }

      if (controlPosition.includes('left')) {
        this._dropdown.classList.add('dropdown-left');
      } else {
        this._dropdown.classList.add('dropdown-right');
      }

      this._dropdown.style.display = 'block';
      this._toggleButton.setAttribute('aria-expanded', 'true');

      // Focus first non-active option or first option
      const firstOption = this._dropdown.querySelector('.maplibre-theme-option:not(.active)') ||
                         this._dropdown.querySelector('.maplibre-theme-option');
      if (firstOption) {
        firstOption.focus();
      }
    }
  }

  /**
   * Get the position of this control on the map
   * @private
   */
  _getControlPosition() {
    const container = this._container;
    const parent = container.parentElement;

    if (parent.classList.contains('maplibregl-ctrl-bottom-left')) {
      return 'bottom-left';
    } else if (parent.classList.contains('maplibregl-ctrl-bottom-right')) {
      return 'bottom-right';
    } else if (parent.classList.contains('maplibregl-ctrl-top-left')) {
      return 'top-left';
    } else if (parent.classList.contains('maplibregl-ctrl-top-right')) {
      return 'top-right';
    }

    return 'top-right'; // default
  }

  /**
   * Hide dropdown
   * @private
   */
  _hideDropdown() {
    this._isExpanded = false;
    if (this._dropdown) {
      this._dropdown.style.display = 'none';
      this._toggleButton.setAttribute('aria-expanded', 'false');
    }
  }

  /**
   * Handle outside clicks
   * @private
   */
  _handleClickOutside(event) {
    if (this._isExpanded && !this._container.contains(event.target)) {
      this._hideDropdown();
    }
  }

  /**
   * Handle keyboard navigation
   * @private
   */
  _handleKeyDown(event) {
    if (event.key === 'Escape') {
      this._hideDropdown();
      this._toggleButton.focus();
      return;
    }

    if (event.target === this._toggleButton) {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        this._handleToggle(event);
      }
      return;
    }

    // Handle dropdown navigation
    if (!this._dropdown || !this._isExpanded) return;

    const options = Array.from(this._dropdown.querySelectorAll('.maplibre-theme-option'));
    const currentIndex = options.indexOf(event.target);

    switch (event.key) {
      case 'Enter':
      case ' ':
        event.preventDefault();
        const themeKey = event.target.getAttribute('data-theme');
        this._handleThemeSelect(themeKey);
        break;

      case 'ArrowDown':
        event.preventDefault();
        const nextIndex = currentIndex < options.length - 1 ? currentIndex + 1 : 0;
        options[nextIndex].focus();
        break;

      case 'ArrowUp':
        event.preventDefault();
        const prevIndex = currentIndex > 0 ? currentIndex - 1 : options.length - 1;
        options[prevIndex].focus();
        break;

      case 'Home':
        event.preventDefault();
        options[0].focus();
        break;

      case 'End':
        event.preventDefault();
        options[options.length - 1].focus();
        break;
      default:
        // Let other keys pass through normally
        break;
    }
  }

  /**
   * Load theme preference from localStorage
   * @private
   */
  _loadThemePreference() {
    try {
      const saved = localStorage.getItem('mapTheme');
      if (saved && this.themes[saved]) {
        this.currentTheme = saved;
        this._updateActiveStates();
      }
    } catch (error) {
      console.warn('Could not load map theme preference:', error);
    }
  }

  /**
   * Save theme preference to localStorage
   * @private
   */
  _saveThemePreference() {
    try {
      localStorage.setItem('mapTheme', this.currentTheme);
    } catch (error) {
      console.warn('Could not save map theme preference:', error);
    }
  }


  /**
   * Icon SVG generators
   * @private
   */
  _getMapIconSvg() {
    return `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M14.106 5.553a2 2 0 0 0 1.788 0l3.659-1.83A1 1 0 0 1 21 4.619v12.764a1 1 0 0 1-.553.894l-4.553 2.277a2 2 0 0 1-1.788 0l-4.212-2.106a2 2 0 0 0-1.788 0l-3.659 1.83A1 1 0 0 1 3 19.381V6.617a1 1 0 0 1 .553-.894l4.553-2.277a2 2 0 0 1 1.788 0L14.106 5.553Z"/>
      <path d="M8 8v8"/>
      <path d="M16 8v8"/>
    </svg>`;
  }

  _getSunIconSvg() {
    return `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <circle cx="12" cy="12" r="4"/>
      <path d="m12 2 0 2"/>
      <path d="m12 20 0 2"/>
      <path d="m4.93 4.93 1.41 1.41"/>
      <path d="m17.66 17.66 1.41 1.41"/>
      <path d="m2 12 2 0"/>
      <path d="m20 12 2 0"/>
      <path d="m6.34 17.66-1.41 1.41"/>
      <path d="m19.07 4.93-1.41 1.41"/>
    </svg>`;
  }

  _getSparklesIconSvg() {
    return `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.582a.5.5 0 0 1 0 .962L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/>
      <path d="M20 3v4"/>
      <path d="M22 5h-4"/>
      <path d="M4 17v2"/>
      <path d="M5 18H3"/>
    </svg>`;
  }

  _getCheckmarkSvg() {
    return `<svg width="16" height="16" viewBox="0 0 20 20" fill="currentColor">
      <path fill-rule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clip-rule="evenodd"/>
    </svg>`;
  }

  _getMoonIconSvg() {
    return `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>
    </svg>`;
  }

  _getMountainIconSvg() {
    return `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="m8 3 4 8 5-5v11H6V6l2-3z"/>
      <path d="M4.14 15.08c2.62-1.57 5.24-1.43 7.86.42 2.74 1.94 5.49 2 8.23.19"/>
    </svg>`;
  }

  _getCubeIconSvg() {
    return `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/>
      <polyline points="3.27,6.96 12,12.01 20.73,6.96"/>
      <line x1="12" y1="22.08" x2="12" y2="12"/>
    </svg>`;
  }

  _getGlobeIconSvg() {
    return `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <circle cx="12" cy="12" r="10"/>
      <line x1="2" y1="12" x2="22" y2="12"/>
      <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>
    </svg>`;
  }

  /**
   * Add native MapLibre-style CSS
   * @private
   */
  _addStyles() {
    // Remove existing styles first to force update
    const existingStyles = document.querySelectorAll('[id^="maplibre-theme-control-styles"]');
    existingStyles.forEach(style => style.remove());

    const style = document.createElement('style');
    style.id = `maplibre-theme-control-styles-${Date.now()}`;
    style.textContent = `
      /* Native MapLibre control button styling */
      .maplibre-theme-toggle {
        display: flex;
        align-items: center;
        justify-content: center;
        width: 29px;
        height: 29px;
        background: #fff;
        border: 0;
        cursor: pointer;
        outline: none;
        box-sizing: border-box;
      }

      .maplibre-theme-toggle:hover {
        background-color: rgba(0, 0, 0, 0.05);
      }

      .maplibre-theme-toggle:focus {
        box-shadow: 0 0 2px 2px #0096ff;
      }

      .maplibre-theme-toggle svg {
        color: #333;
        flex-shrink: 0;
      }

      /* Dropdown positioning relative to control */
      .maplibre-theme-dropdown {
        position: absolute;
        top: 100%;
        right: 0;
        background: #fff;
        border: 1px solid rgba(0, 0, 0, 0.1);
        border-radius: 2px;
        box-shadow: 0 0 0 2px rgba(0, 0, 0, 0.1);
        z-index: 1000;
        margin-top: 8px;
        min-width: 250px;
        font-family: 'Open Sans', sans-serif;
        font-size: 12px;
      }

      /* Dropdown positioned above control for bottom positions */
      .maplibre-theme-dropdown.dropdown-above {
        top: auto !important;
        bottom: 100% !important;
        margin-top: 0 !important;
        margin-bottom: 20px !important;
      }

      /* Horizontal positioning */
      .maplibre-theme-dropdown.dropdown-left {
        left: 0;
        right: auto;
      }

      .maplibre-theme-dropdown.dropdown-right {
        right: 0;
        left: auto;
      }

      /* Theme option buttons */
      .maplibre-theme-option {
        display: flex !important;
        align-items: center !important;
        gap: 16px !important;
        width: 100% !important;
        padding: 14px 18px !important;
        background: none !important;
        border: 0 !important;
        cursor: pointer !important;
        text-align: left !important;
        transition: background-color 0.1s ease !important;
        outline: none !important;
      }

      .maplibre-theme-option:hover {
        background-color: #f8f9fa;
      }

      .maplibre-theme-option:focus {
        background-color: #e3f2fd;
        box-shadow: inset 0 0 0 2px #2196f3;
      }

      .maplibre-theme-option.active {
        background-color: #e3f2fd;
      }

      /* Mini style previews */
      .maplibre-theme-mini-preview {
        width: 48px !important;
        height: 48px !important;
        border-radius: 4px !important;
        border: 2px solid rgba(0, 0, 0, 0.2) !important;
        flex-shrink: 0 !important;
        box-shadow: 0 2px 4px rgba(0, 0, 0, 0.15) !important;
      }

      /* Theme details */
      .maplibre-theme-details {
        flex: 1;
        min-width: 0;
      }

      .maplibre-theme-name {
        font-weight: 500;
        color: #333;
        line-height: 1.3;
        margin-bottom: 4px;
        font-size: 13px;
      }

      .maplibre-theme-option.active .maplibre-theme-name {
        color: #1976d2;
      }

      .maplibre-theme-description {
        font-size: 11px;
        color: #666;
        line-height: 1.3;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
      }

      /* Active indicator */
      .maplibre-theme-active-icon {
        display: none;
        align-items: center;
        justify-content: center;
        color: #1976d2;
        flex-shrink: 0;
      }

      .maplibre-theme-option.active .maplibre-theme-active-icon {
        display: flex;
      }

      /* Control spacing for different positions */
      .maplibregl-ctrl-bottom-left .maplibregl-ctrl-group:not(:last-child) {
        margin-bottom: 8px;
      }

      .maplibregl-ctrl-bottom-right .maplibregl-ctrl-group:not(:last-child) {
        margin-bottom: 8px;
      }

      /* Responsive adjustments */
      @media (max-width: 640px) {
        .maplibre-theme-dropdown {
          min-width: 220px;
        }

        .maplibre-theme-dropdown.dropdown-right {
          right: -10px;
        }

        .maplibre-theme-dropdown.dropdown-left {
          left: -10px;
        }

        .maplibre-theme-option {
          padding: 12px 14px;
        }
      }
    `;

    document.head.appendChild(style);
  }
}

export default MapLibreThemeControl;