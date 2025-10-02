module.exports = {
  content: ["./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Brand colors
        'brand': {
          'bg': '#050000',
          'fg': '#e8e8e8',
          'accent-1': '#b88af4',
          'accent-2': '#9bb1d6', 
          'accent-3': '#6bff25',
          'bg-elevated': '#0a0505',
          'bg-overlay': 'rgba(5, 0, 0, 0.95)',
          'fg-muted': '#c4c5c4',
          'fg-subtle': '#a0a1a0',
        }
      },
      fontFamily: {
        'primary': ['Raleway', 'sans-serif'],
        'secondary': ['Open Sans', 'sans-serif'],
      },
      backgroundImage: {
        'gradient-brand': 'linear-gradient(135deg, #b88af4, #9bb1d6, #6bff25)',
        'gradient-hero': 'linear-gradient(135deg, #b88af4 0%, #b292ee 25%, #9bb1d6 50%, #91c1b3 75%, #6bff25 100%)',
        'gradient-subtle': 'linear-gradient(135deg, rgba(184, 138, 244, 0.1), rgba(155, 177, 214, 0.1), rgba(107, 255, 37, 0.1))',
      },
      animation: {
        'gradient-flow': 'gradient-flow 3s ease infinite',
        'float': 'float 6s ease-in-out infinite',
        'pulse-brand': 'pulse-brand 2s infinite',
        'shimmer-brand': 'shimmer-brand 2s infinite',
      },
      boxShadow: {
        'brand': '0 10px 25px -5px rgba(184, 138, 244, 0.1), 0 4px 10px -2px rgba(155, 177, 214, 0.05)',
        'brand-lg': '0 20px 40px -10px rgba(184, 138, 244, 0.15), 0 8px 20px -4px rgba(155, 177, 214, 0.1)',
      },
      transitionTimingFunction: {
        'bounce': 'cubic-bezier(0.68, -0.55, 0.265, 1.55)',
        'smooth': 'cubic-bezier(0.4, 0, 0.2, 1)',
      }
    },
  },
  plugins: [],
}
