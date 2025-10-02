<<<<<<< HEAD
# GIS Data Platform - Technical Documentation

## 📚 Documentation Index

This directory contains comprehensive technical documentation for the GIS Data Platform. Each document is self-contained and provides complete implementation details for developers.

### 🏗️ Architecture Overview
- [`01-system-architecture.md`](01-system-architecture.md) - Overall system design and component relationships
- [`02-database-schema.md`](02-database-schema.md) - Complete database design and relationships
- [`03-api-design.md`](03-api-design.md) - REST API endpoints and authentication

### 🔐 Authentication & Security  
- [`10-authentication-system.md`](10-authentication-system.md) - User registration, login, and JWT implementation
- [`11-security-implementation.md`](11-security-implementation.md) - Security best practices and threat mitigation
- [`12-api-key-management.md`](12-api-key-management.md) - API key generation, rotation, and security

### 💰 Freemium Business Logic
- [`20-pricing-tiers.md`](20-pricing-tiers.md) - Pricing model implementation and tier management
- [`21-usage-tracking.md`](21-usage-tracking.md) - Rate limiting, usage monitoring, and analytics
- [`22-payment-integration.md`](22-payment-integration.md) - Stripe integration and subscription management
- [`23-billing-system.md`](23-billing-system.md) - Invoicing, overage charges, and payment handling

### 🎨 Frontend Implementation
- [`30-homepage-design.md`](30-homepage-design.md) - Modern homepage layout and components
- [`31-user-dashboard.md`](31-user-dashboard.md) - User interface for account management
- [`32-responsive-design.md`](32-responsive-design.md) - Mobile and desktop layout principles

### 🚀 Deployment & Operations
- [`40-deployment-guide.md`](40-deployment-guide.md) - Production deployment with Docker
- [`41-monitoring-logging.md`](41-monitoring-logging.md) - System monitoring and log management
- [`42-backup-recovery.md`](42-backup-recovery.md) - Data backup and disaster recovery

### 🔧 Development Guides
- [`50-development-setup.md`](50-development-setup.md) - Local development environment setup
- [`51-testing-strategy.md`](51-testing-strategy.md) - Unit, integration, and end-to-end testing
- [`52-code-standards.md`](52-code-standards.md) - Coding standards and best practices

## 🎯 Getting Started

New developers should read documents in this order:

1. **System Overview**: Start with `01-system-architecture.md`
2. **Database Design**: Read `02-database-schema.md` 
3. **Development Setup**: Follow `50-development-setup.md`
4. **Authentication**: Understand `10-authentication-system.md`
5. **Business Logic**: Review pricing and usage tracking docs

## 📝 Documentation Standards

All documentation follows these principles:

- **Self-Contained**: Each document can be understood independently
- **Code Examples**: All concepts include working code samples
- **Implementation Details**: Complete technical specifications provided
- **Security Focus**: Security implications documented for all features
- **Maintenance Notes**: Update procedures and troubleshooting included

## 🔄 Document Maintenance

Documentation is updated with every major feature release. Version control tracks changes to ensure accuracy.

**Last Updated**: August 2025
**Platform Version**: v1.0.0
**Maintained By**: Platform Engineering Team
=======
# WhatsWhere GIS Platform Documentation

**Version**: 1.0  
**Last Updated**: August 2025

## Overview

WhatsWhere is a comprehensive geospatial data discovery platform that aggregates and indexes GIS datasets from multiple sources, providing intelligent search capabilities and seamless access to geospatial data.

## Documentation Structure

### Development

- **[Development Setup](development/DEVELOPMENT_SETUP.md)** - Complete development environment setup guide
- **[Scripts Documentation](development/scripts.md)** - Development and deployment scripts reference
- **[Utils Documentation](development/utils-datasets.md)** - Dataset utilities and helper functions
- **[Migration Governance](development/migration-governance.md)** - Django database migration best practices
- **[Architecture](development/architecture.md)** - System architecture and technical design
- **[CSW Discovery Scheduler](development/csw-discovery-scheduler.md)** - Automated CSW endpoint discovery and harvesting

### API Documentation

- **[API Reference](api/reference.md)** - Complete API endpoint documentation with tiered access model
- **[API Documentation](api/API_DOCUMENTATION.md)** - Detailed API implementation documentation
- **[Authentication](api/authentication.md)** - Authentication methods and security

### Deployment

- **[Deployment Guide](deployment/guide.md)** - Comprehensive deployment instructions for all environments
- **[Security Checklist](deployment/security-checklist.md)** - Security-focused deployment tasks
- **[Pre-Deployment Checklist](deployment/pre-deployment-checklist.md)** - Critical tasks before going live

### Configuration

- **[Regional Harvesting System](configuration/regional-harvesting-system.md)** - Modern regional harvesting without container dependencies
- **[Harvester Configuration](configuration/harvester-configuration.md)** - Legacy harvester configuration (deprecated)
- **[Geocoding Configuration](configuration/geocoding.md)** - Geocoding service configuration

### Features

- **[Frontend Components](features/frontend-components.md)** - React component documentation
- **[Semantic Search](features/semantic-search.md)** - AI-powered semantic search capabilities
- **[Payments Integration](features/payments.md)** - Stripe payment system documentation
- **[OS Downloads Integration](features/os-downloads-integration.md)** - Ordnance Survey data integration

### Planning & Strategy

- **[Cloud Migration Architecture](planning/cloud-migration-architecture.md)** - Proposed Railway + Supabase cloud architecture
- **[Pricing Optimization Strategy](planning/pricing-optimization-strategy.md)** - Comprehensive pricing and optimization plans
- **[Cost Analysis & Projections](planning/cost-analysis-and-projections.md)** - Financial analysis and projections

### Development Tasks

- **[Ongoing Tasks](tasks/ongoing-tasks.md)** - Consolidated development roadmap with all pending tasks, priorities, and timelines

## Quick Start

### Prerequisites

- Docker Engine 20.10+
- Docker Compose 2.0+
- Node.js 18+ (for frontend development)
- Python 3.11+ (for backend development)
- PostgreSQL with PostGIS extension

### Installation

```bash
# Clone repository
git clone https://github.com/yourorg/whatswhere.git
cd whatswhere

# Set up environment
cp .env.example .env
# Edit .env with your configuration

# Configure geographic mode (optional - defaults to UK-only)
# For Regional Europe coverage:
# export HARVESTER_ROLLOUT_STAGE=regional_europe
# For global coverage:
# export HARVESTER_ROLLOUT_STAGE=global

# Start services with Docker
docker-compose up -d

# Run database migrations
docker-compose exec api python manage.py migrate

# Load initial data
docker-compose exec api python manage.py loaddata initial_data

# Access the application
# Frontend: http://localhost:3000
# API: http://localhost:8000/api
# Admin: http://localhost:8000/admin
```

## Project Structure

```
whatswhere/
├── docs/                    # Consolidated documentation
│   ├── development/        # Development guidelines and architecture
│   ├── api/               # API reference and authentication
│   ├── deployment/        # Deployment guides and checklists
│   ├── features/          # Feature-specific documentation
│   ├── configuration/     # System configuration guides
│   ├── planning/          # Future plans and optimization strategies
│   └── tasks/             # Development tasks and roadmaps
├── gis_data_platform/
│   ├── api/              # Django backend application
│   ├── frontend/         # React frontend application
│   └── docker/           # Docker configuration files
└── scripts/              # Utility and deployment scripts
```

## Technology Stack

### Backend
- **Framework**: Django 4.2 with Django REST Framework
- **Database**: PostgreSQL 15 with PostGIS 3.3
- **Cache**: Redis 7
- **Search**: PostgreSQL full-text search + pgvector for semantic search
- **Task Queue**: Celery with Redis broker

### Frontend
- **Framework**: React 18 with TypeScript
- **Styling**: Tailwind CSS
- **State Management**: React Context API + React Query
- **Maps**: Leaflet with React-Leaflet
- **Build Tool**: Vite

### Infrastructure
- **Containerization**: Docker & Docker Compose
- **Web Server**: Nginx (reverse proxy)
- **Process Manager**: Gunicorn
- **Monitoring**: Django Debug Toolbar (development)

## Key Features

### Core Functionality
- Multi-source geospatial dataset aggregation
- Intelligent search with location awareness
- **Worldwide coverage with configurable geographic modes**
- Interactive map visualization
- Tiered API access model
- Real-time data harvesting

### Advanced Features
- **Location-based search and filtering (country, region, global)**
- Semantic search capabilities
- OGC-compliant API endpoints
- STAC catalog integration
- Theme system (light/dark/stealth modes)
- Subscription-based access control

### Integration Points
- Stripe payment processing
- Ordnance Survey Downloads API
- Multiple GIS data providers
- Webhook support for data updates

## API Access Tiers

| Tier | Requests/Day | Features | Use Case |
|------|--------------|----------|----------|
| **Free** | 1,000 | Basic search, limited fields, UK-only | Evaluation, basic discovery |
| **Starter** | 10,000 | Full search, standard fields, location-based filtering | Professional assessment |
| **Professional** | 100,000 | Advanced features, spatial data, regional coverage | Enterprise integration |
| **Enterprise** | Unlimited | Complete access, priority support, worldwide coverage | Large-scale operations |

## Development Workflow

1. **Feature Development**
   - Create feature branch from `develop`
   - Follow development guidelines in [CLAUDE.md](development/CLAUDE.md)
   - Write tests for new functionality
   - Update relevant documentation

2. **Database Changes**
   - Follow [Migration Governance](development/migration-governance.md)
   - Use descriptive migration names
   - Test migrations thoroughly
   - Document breaking changes

3. **Deployment Process**
   - Complete [Pre-Deployment Checklist](deployment/pre-deployment-checklist.md)
   - Review [Security Checklist](deployment/security-checklist.md)
   - Follow [Deployment Guide](deployment/guide.md)
   - Monitor application post-deployment

## Testing

```bash
# Backend tests
docker-compose exec api python manage.py test

# Frontend tests
cd gis_data_platform/frontend
npm test

# End-to-end tests
npm run test:e2e
```

## Contributing

Please read our contributing guidelines before submitting pull requests:

1. Fork the repository
2. Create a feature branch
3. Make your changes following our coding standards
4. Write/update tests as needed
5. Update documentation
6. Submit a pull request with clear description

## Support & Resources

### Documentation
- [API Reference](api/reference.md) - Complete API documentation
- [Architecture Overview](development/architecture.md) - System design details
- [Frontend Components](features/frontend-components.md) - UI component guide
- [Worldwide Coverage](features/worldwide-coverage.md) - Geographic modes and configuration
- [Location Search](features/location-search.md) - Location-based search capabilities
- [Harvester Configuration](configuration/harvester-configuration.md) - Data harvesting setup
- [Rollout Procedures](deployment/worldwide-coverage-rollout.md) - Deployment and operations
- [Troubleshooting](deployment/troubleshooting-worldwide-coverage.md) - Issue resolution guide

### Getting Help
- GitHub Issues: Report bugs and request features
- Documentation: This comprehensive guide
- Email Support: support@whats-where.com (for paid tiers)

### External Resources
- [Django Documentation](https://docs.djangoproject.com/)
- [React Documentation](https://react.dev/)
- [PostGIS Documentation](https://postgis.net/documentation/)
- [OGC Standards](https://www.ogc.org/standards/)

## License

This project is proprietary software. All rights reserved.

## Acknowledgments

- OpenStreetMap contributors for geographic data
- Ordnance Survey for UK geospatial datasets
- Open source community for the excellent tools and libraries

---

**Note**: This documentation is actively maintained. For the latest updates, check the repository's main branch.
>>>>>>> origin/main
