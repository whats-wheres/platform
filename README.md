# GIS Data Platform - WhatsWhere

A comprehensive geospatial data discovery platform that aggregates and indexes GIS datasets from multiple sources, providing intelligent search capabilities and seamless access to geospatial data.

## Quick Start

```bash
# Clone the repository
git clone <repository-url>
cd gis_data_platform

# Create environment files
cp .env.example .env

# Start all services with health monitoring
docker-compose up -d

# Wait for services to be healthy
docker-compose ps

# Run initial setup
docker-compose exec api python manage.py migrate
docker-compose exec api python manage.py createsuperuser

# Access the application
# Frontend: http://localhost:3000
# API: http://localhost:8000/api (via nginx proxy)
# Admin: http://localhost:8000/admin
# Direct API (development): http://localhost:8000/api

# Complete documentation available at: ../docs/README.md
```

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [API Documentation](#api-documentation)
- [Development](#development)
- [Testing](#testing)
- [Deployment](#deployment)
- [Contributing](#contributing)
- [License](#license)

## Features

### Core Features
- **Multi-Source Data Aggregation**: Harvest GIS datasets from NASA, USGS, Ordnance Survey, OpenStreetMap, and more
- **Intelligent Search**: AI-powered semantic search with context-aware filtering
- **Interactive Map Visualization**: Leaflet-based map interface with dataset footprint visualization
- **Advanced Filtering**: Filter by data type, format, licensing, quality score, temporal range, and spatial extent
- **Smart Suggestions**: Thematic search presets with auto-applied filters for common use cases

### Business Features
- **Freemium Model**: Free tier with generous limits, paid tiers for advanced usage
- **API Access**: RESTful API with authentication and rate limiting
- **Usage Analytics**: Track searches, downloads, and API usage
- **Stripe Integration**: Seamless payment processing and subscription management

### Technical Features
- **PostGIS Spatial Database**: Optimized spatial queries and indexing
- **Vector Search**: pgvector for semantic similarity search
- **Redis Caching**: High-performance caching and task queue
- **Docker Deployment**: Containerized microservices architecture
- **Responsive Design**: Mobile-first UI with TailwindCSS

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Browser   │────▶│    Nginx    │────▶│   React     │
└─────────────┘     └─────────────┘     │   Frontend  │
                            │            └─────────────┘
                            │                   │
                            ▼                   ▼
                    ┌─────────────┐     ┌─────────────┐
                    │   Django    │────▶│  PostgreSQL │
                    │     API     │     │   PostGIS   │
                    └─────────────┘     └─────────────┘
                            │                   │
                    ┌─────────────┐     ┌─────────────┐
                    │    Redis    │     │   pgvector  │
                    │    Cache    │     │  Embeddings │
                    └─────────────┘     └─────────────┘
```

### Technology Stack

| Component | Technology | Version |
|-----------|------------|---------|
| Backend | Django + DRF | 4.2.7 |
| Frontend | React | 18.2.0 |
| Database | PostgreSQL + PostGIS | 15-3.4 |
| Cache | Redis | 7-alpine |
| Search | pgvector | 0.5.1 |
| Proxy | Nginx | alpine |
| Payments | Stripe | Latest |
| AI/ML | Anthropic Claude, OpenAI | Latest |

## Installation

### Prerequisites

- Docker and Docker Compose
- Node.js 18+ (for local development)
- Python 3.11+ (for local development)
- Git

### Environment Setup

1. **Clone the repository**:
```bash
git clone <repository-url>
cd gis_data_platform
```

2. **Create environment file**:
```bash
# Copy the example environment file
cp .env.example .env
```

3. **Configure environment variables**:

Edit `.env` for your environment:
```env
# Development Environment Configuration
DEBUG=True
DJANGO_SECRET_KEY=development-secret-key-change-in-production
REDIS_PASSWORD=redis_dev_password
ALLOWED_HOSTS=localhost,127.0.0.1,api,nginx
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

# Database (automatically configured in docker-compose)
DB_NAME=gis_platform
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=db
DB_PORT=5432

# Redis (automatically configured in docker-compose)
REDIS_URL=redis://:redis_dev_password@redis:6379/0

# Optional: Add your API keys for full functionality
# STRIPE_SECRET_KEY=sk_test_...
# STRIPE_PUBLISHABLE_KEY=pk_test_...
# ANTHROPIC_API_KEY=your-anthropic-key
# OPENAI_API_KEY=your-openai-key
```

4. **Start the services**:
```bash
# Start all services with automatic health checks
docker-compose up -d

# Monitor service health
docker-compose ps

# View logs if needed
docker-compose logs -f
```

5. **Wait for services to be healthy**:
```bash
# All services should show "healthy" status
docker-compose ps

# If services are unhealthy, check logs
docker-compose logs api
docker-compose logs db
```

6. **Run database migrations**:
```bash
docker-compose exec api python manage.py migrate
```

7. **Create a superuser**:
```bash
docker-compose exec api python manage.py createsuperuser
```

8. **Load initial data** (optional):
```bash
docker-compose exec api python manage.py loaddata initial_data.json
```

## Configuration

### Docker Architecture

The platform uses a secure multi-tier Docker setup:

#### Development Mode (default)
- Exposed ports for direct service access
- Debug mode enabled
- Fast health check intervals
- Volume mounts for hot reloading

#### Production Mode
```bash
# Use production configuration
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

### Network Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Browser   │────▶│    Nginx    │────▶│   React     │
└─────────────┘     │   (Port 80) │     │  (Port 3000)│
                    └─────────────┘     └─────────────┘
                            │                   
                            ▼                   
                    ┌─────────────┐     ┌─────────────┐
                    │   Django    │     │  PostgreSQL │
                    │   (Port 8000)│◄───▶│   PostGIS   │
                    └─────────────┘     │  (Internal) │
                            │           └─────────────┘
                            ▼                   
                    ┌─────────────┐             
                    │    Redis    │             
                    │  (Internal) │             
                    └─────────────┘             
```

#### Security Features
- **Internal Networks**: Database and Redis isolated from external access
- **Health Checks**: Automatic service monitoring and dependency management
- **Resource Limits**: Containers have memory and CPU constraints
- **Password Protection**: Redis secured with authentication

### Database Configuration

The platform uses PostgreSQL with PostGIS extensions:
- Spatial indexing for geographic queries
- Full-text search indexes for metadata
- pgvector for semantic search capabilities
- Automatic backups in production

### Redis Configuration

Redis is used for:
- API response caching (TTL: 5 minutes for search results)
- Celery task queue for background jobs
- Session storage
- Rate limiting counters
- Password-protected access

### API Rate Limiting

| Tier | Requests/Day | Requests/Minute |
|------|--------------|-----------------|
| Free | 1,000 | 10 |
| Starter | 10,000 | 30 |
| Professional | 100,000 | 60 |
| Enterprise | Unlimited | 120 |

## Usage

### Web Interface

1. **Search for Datasets**:
   - Use the search bar for keyword or location-based searches
   - Apply filters for data type, format, licensing, etc.
   - Use smart suggestions for thematic searches (e.g., "elevation", "satellite")

2. **Interactive Map**:
   - View dataset footprints on the map
   - Toggle focus mode to see only relevant datasets
   - Use layer controls to filter by data type

3. **Dataset Details**:
   - Click on a dataset to view full metadata
   - Check availability, formats, and download options
   - View quality scores and update frequency

### API Usage

#### Authentication

```bash
# Get your API key from the dashboard
curl -H "Authorization: Bearer YOUR_API_KEY" \
  https://api.whats-where.com/api/datasets/search/?q=london
```

#### Search Endpoints

```python
# Python example
import requests

headers = {
    'Authorization': 'Bearer YOUR_API_KEY'
}

# Text search
response = requests.get(
    'https://api.whats-where.com/api/datasets/search/',
    params={'q': 'elevation', 'data_type': 'raster'},
    headers=headers
)

# Location search
response = requests.get(
    'https://api.whats-where.com/api/datasets/search/',
    params={'location': 'Edinburgh', 'buffer_km': 10},
    headers=headers
)

# Bounding box search
response = requests.get(
    'https://api.whats-where.com/api/datasets/search/',
    params={'bbox': '-2.5,51.3,-2.3,51.5'},
    headers=headers
)
```

## API Documentation

### Core Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/datasets/search/` | GET | Search datasets with filters |
| `/api/datasets/{id}/` | GET | Get dataset details |
| `/api/datasets/stats/` | GET | Get platform statistics |
| `/api/auth/register/` | POST | Register new user |
| `/api/auth/login/` | POST | User login |
| `/api/auth/api-key/` | POST | Generate API key |
| `/api/billing/subscription/` | GET/POST | Manage subscription |

### Search Parameters

| Parameter | Type | Description | Example |
|-----------|------|-------------|---------|
| `q` | string | Text search query | `q=satellite imagery` |
| `location` | string | Location name or postcode | `location=SW1A 1AA` |
| `bbox` | string | Bounding box (west,south,east,north) | `bbox=-2,51,-1,52` |
| `data_type` | string | Filter by data type | `data_type=raster` |
| `format` | string | Filter by format | `format=GeoTIFF` |
| `licensing` | string | Filter by license | `licensing=open` |
| `has_api` | boolean | Has API access | `has_api=true` |
| `has_download` | boolean | Direct download available | `has_download=true` |
| `min_quality` | integer | Minimum quality score (0-100) | `min_quality=80` |
| `temporal_start` | date | Start of temporal coverage | `temporal_start=2020-01-01` |
| `temporal_end` | date | End of temporal coverage | `temporal_end=2023-12-31` |
| `limit` | integer | Results per page (max 100) | `limit=20` |
| `offset` | integer | Pagination offset | `offset=40` |

### Response Format

```json
{
  "total_count": 150,
  "next": "https://api.whats-where.com/api/datasets/search/?offset=20",
  "previous": null,
  "results": [
    {
      "id": "uuid-here",
      "title": "High Resolution Elevation Model",
      "description": "1m resolution digital terrain model",
      "data_type": "raster",
      "format": ["GeoTIFF", "ASCII Grid"],
      "bbox": [-2.5, 51.3, -2.3, 51.5],
      "source": "Environment Agency",
      "licensing": "open",
      "quality_score": 95,
      "last_updated": "2023-10-15",
      "has_api": true,
      "has_download": true,
      "file_size_mb": 1250.5,
      "preview_url": "https://preview.url/image.png"
    }
  ],
  "facets": {
    "data_type": {
      "raster": 45,
      "vector": 89,
      "timeseries": 16
    },
    "licensing": {
      "open": 120,
      "commercial": 30
    }
  },
  "query": {
    "search_terms": "elevation",
    "geocoded_location": {
      "lat": 51.4,
      "lon": -2.4,
      "display_name": "Bristol, UK",
      "buffer_km": 10
    }
  }
}
```

## Development

### Local Development Setup

#### Backend Development

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r api/requirements.txt

# Run migrations
python api/manage.py migrate

# Start development server
python api/manage.py runserver
```

#### Frontend Development

```bash
# Install dependencies
cd frontend
npm install

# Start development server
npm start
```

### Code Structure

```
api/
├── core/               # Core models and utilities
├── datasets/           # Dataset management
│   ├── models.py      # Dataset model
│   ├── views.py       # API views
│   ├── serializers.py # DRF serializers
│   └── harvesters/    # Data source harvesters
├── search/            # Search functionality
├── semantic_search/   # AI-powered search
├── users/             # User management
└── billing/           # Stripe integration

frontend/src/
├── components/        # Reusable components
│   ├── SearchBar.js   # Smart search interface
│   ├── SearchResults.js # Results display
│   ├── FilterPanel.js # Advanced filters
│   └── InteractiveMapView.js # Map visualization
├── pages/             # Page components
├── services/          # API service layer
└── contexts/          # React contexts
```

### Adding a New Data Harvester

1. Create a new harvester in `api/datasets/harvesters/`:

```python
# api/datasets/harvesters/my_harvester.py
from .base_harvester import BaseHarvester

class MyHarvester(BaseHarvester):
    def __init__(self):
        super().__init__()
        self.source_name = "My Data Source"
        self.source_url = "https://datasource.example.com"
    
    def harvest(self):
        """Implement harvesting logic"""
        datasets = []
        # Fetch and parse data
        # Create dataset dictionaries
        return datasets
    
    def validate_dataset(self, dataset):
        """Validate dataset metadata"""
        required_fields = ['title', 'bbox', 'data_type']
        return all(field in dataset for field in required_fields)
```

2. Register the harvester in management command:

```python
# api/datasets/management/commands/harvest_all.py
from datasets.harvesters.my_harvester import MyHarvester

harvesters = [
    MyHarvester(),
    # ... other harvesters
]
```

## Testing

### Running Tests

```bash
# Run all tests
docker-compose exec api python manage.py test

# Run specific app tests
docker-compose exec api python manage.py test datasets
docker-compose exec api python manage.py test billing

# Run with coverage
docker-compose exec api coverage run --source='.' manage.py test
docker-compose exec api coverage report
```

### Frontend Tests

```bash
cd frontend
npm test
npm run test:coverage
```

### Testing Checklist

- [ ] Unit tests for models and utilities
- [ ] API endpoint tests
- [ ] Authentication and authorization tests
- [ ] Payment integration tests
- [ ] Search functionality tests
- [ ] Frontend component tests
- [ ] End-to-end tests

## Deployment

### Deployment Configurations

#### Development (docker-compose.override.yml)
- Automatic with `docker-compose up`
- Exposed ports for direct access
- Debug mode enabled
- Fast health checks
- Hot reloading enabled

#### Production (docker-compose.prod.yml)
```bash
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```
- No exposed internal ports
- Multiple replicas for high availability
- Strict resource limits
- Enhanced security settings
- Automatic container updates

### Deployment Checklist

- [ ] Set DEBUG=False and configure ALLOWED_HOSTS for production
- [ ] Enable HTTPS with proper SSL certificates (Let's Encrypt)
- [ ] Configure proper CORS origins for frontend domain
- [ ] Set up database backups with regular schedule
- [ ] Monitor resource usage and scale containers as needed
- [ ] Verify all health checks are passing
- [ ] Test service dependencies and startup order
- [ ] Configure log aggregation and monitoring

### Docker Production Configuration

```yaml
# docker-compose.prod.yml
version: '3.8'

services:
  api:
    environment:
      - DEBUG=False
      - ALLOWED_HOSTS=api.whats-where.com
    deploy:
      replicas: 3
      resources:
        limits:
          memory: 2G
        reservations:
          memory: 1G

  frontend:
    environment:
      - NODE_ENV=production
    build:
      args:
        - REACT_APP_API_URL=https://api.whats-where.com

  nginx:
    volumes:
      - ./nginx/prod.conf:/etc/nginx/nginx.conf:ro
      - /etc/letsencrypt:/etc/letsencrypt:ro
    ports:
      - "80:80"
      - "443:443"
```

### Monitoring and Maintenance

#### Health Monitoring

```bash
# Check all service health status
docker-compose ps

# API health check
curl http://localhost:8000/api/users/csrf-token/

# Direct service health checks
docker-compose exec api python manage.py check
docker-compose exec db pg_isready -U postgres
docker-compose exec redis redis-cli --no-auth-warning -a redis_dev_password ping

# View service logs
docker-compose logs -f api
docker-compose logs -f db
docker-compose logs -f redis
```

#### Health Check Endpoints
- **API**: `http://localhost:8000/api/users/csrf-token/`
- **Frontend**: `http://localhost:3000`
- **Nginx**: `http://localhost/api/users/csrf-token/`

#### Backup Strategy

```bash
# Database backup
docker-compose exec db pg_dump -U gis_user gis_db > backup_$(date +%Y%m%d).sql

# Restore database
docker-compose exec -T db psql -U gis_user gis_db < backup_20231201.sql
```

## Contributing

We welcome contributions! Please see our [Contributing Guide](CONTRIBUTING.md) for details.

### Development Workflow

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Code Style

- **Python**: Follow PEP 8, use Black formatter
- **JavaScript**: Use ESLint with Airbnb config
- **Commits**: Follow conventional commits specification

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Acknowledgments

- OpenStreetMap contributors
- NASA Earthdata
- Ordnance Survey
- USGS
- All open data providers

## Support

- **Documentation**: [https://docs.whats-where.com](https://docs.whats-where.com)
- **Issues**: [GitHub Issues](https://github.com/whats-where/gis-platform/issues)
- **Email**: support@whats-where.com

---

Built by the WhatsWhere Team#   p l a t f o r m  
 