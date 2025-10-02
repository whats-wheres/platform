# GIS Data Platform Setup Script
#!/bin/bash

echo "Creating GIS Data Platform project structure..."

# Create main project directory
mkdir -p gis_data_platform
cd gis_data_platform

# Create subdirectories
mkdir -p api
mkdir -p frontend
mkdir -p nginx
mkdir -p data/postgres

echo "Project structure created successfully!"
echo ""
echo "gis_data_platform/"
echo "├── api/"
echo "├── frontend/"
echo "├── nginx/"
echo "└── data/"
echo "    └── postgres/"
echo ""
echo "Next steps:"
echo "1. Navigate to the project directory: cd gis_data_platform"
echo "2. Follow the implementation files to build each component"
echo "3. Run docker-compose up to start the platform"