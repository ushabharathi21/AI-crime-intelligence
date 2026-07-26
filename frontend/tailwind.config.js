/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        gov: {
          navy: '#0F2A4A',     // Primary
          navyLight: '#1B3F6C',
          gold: '#C9A227',     // Accent
          goldLight: '#E5BD45',
          red: '#C53030',      // Muted red (Alerts only)
          bg: '#F4F6F8',       // Main body light background
          panel: '#FFFFFF',    // White background panels
          border: '#E2E8F0',   // Light border color
          text: '#2D3748',     // Slate-800 for clean light body text
        }
      },
      fontFamily: {
        serif: ['Merriweather', 'Georgia', 'serif'],
        sans: ['Inter', 'system-ui', 'sans-serif'],
      }
    },
  },
  plugins: [],
}
