#!/bin/sh

# Install any missing dependencies using npm install (lock file will be regenerated)
echo "Installing dependencies..."
npm install --legacy-peer-deps

# Dependencies verification removed - MapLibre components no longer used
echo "Dependencies verification skipped"

# Start the development server
echo "Starting React development server..."
exec npm start