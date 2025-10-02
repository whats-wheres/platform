# System Architecture Overview

## 🏗️ High-Level Architecture

The GIS Data Platform follows a modern microservices architecture with clear separation of concerns:

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Frontend      │    │   Backend API   │    │   Database      │
│   (React)       │◄──►│   (Django)      │◄──►│   (PostgreSQL)  │
│   Port: 3000    │    │   Port: 8000    │    │   Port: 5432    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Web Server    │    │   Cache Layer   │    │   Task Queue    │
│   (Nginx)       │    │   (Redis)       │    │   (Celery)      │
│   Port: 80      │    │   Port: 6379    │    │   Background    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## 🎯 Component Responsibilities

### **Frontend Layer (React 18)**
- **Purpose**: User interface and experience
- **Technology**: React 18, Tailwind CSS, React Router
- **Key Features**:
  - Responsive design for desktop/tablet
  - Interactive map visualization with Leaflet
  - Real-time search with debouncing
  - User authentication UI
  - Usage dashboard and analytics

### **API Layer (Django REST Framework)**
- **Purpose**: Business logic and data access
- **Technology**: Django 4.2, DRF, PostgreSQL
- **Key Features**:
  - RESTful API design
  - JWT authentication
  - Rate limiting and usage tracking
  - Spatial data processing
  - Freemium tier enforcement

### **Database Layer (PostgreSQL + PostGIS)**
- **Purpose**: Data persistence and spatial operations
- **Technology**: PostgreSQL 15, PostGIS extension
- **Key Features**:
  - Geospatial data storage and indexing
  - User account and subscription management
  - Usage tracking and analytics
  - Full-text search capabilities

### **Cache Layer (Redis)**
- **Purpose**: Performance optimization and session storage
- **Technology**: Redis 7
- **Key Features**:
  - API rate limiting counters
  - Search result caching
  - User session management
  - Real-time usage tracking

### **Proxy Layer (Nginx)**
- **Purpose**: Load balancing and static file serving
- **Technology**: Nginx Alpine
- **Key Features**:
  - Reverse proxy to API/Frontend
  - Static file serving
  - SSL termination
  - Request routing

## 🔐 Security Architecture

### **Authentication Flow**
```
User Login → JWT Token → API Request → Token Validation → Response
     ↓              ↓           ↓              ↓
   Database    Redis Cache   Rate Limiter   Database Query
```

### **Authorization Layers**
1. **API Key Authentication**: For programmatic access
2. **JWT Token Authentication**: For web application
3. **Rate Limiting**: Per-user and per-API-key limits
4. **Tier-Based Access Control**: Feature access based on subscription

### **Data Security**
- All passwords hashed with bcrypt
- API keys encrypted at rest
- HTTPS enforced for all communications
- SQL injection prevention with parameterized queries
- XSS protection with Content Security Policy

## 📊 Data Flow Architecture

### **Search Request Flow**
```
1. User enters search query
2. Frontend debounces input (300ms)
3. API validates user permissions
4. Rate limiter checks usage quota
5. Database performs spatial/text search
6. Results cached in Redis (5 minutes)
7. Usage recorded for billing
8. Response returned to frontend
9. Map and table updated with results
```

### **User Registration Flow**
```
1. User submits registration form
2. Email validation performed
3. Password hashed and stored
4. Verification email sent
5. User confirms email
6. Free tier account activated
7. Welcome email with API key sent
8. User redirected to dashboard
```

### **Payment Processing Flow**
```
1. User selects pricing tier
2. Stripe checkout session created
3. User completes payment
4. Stripe webhook confirms payment
5. User account upgraded
6. Usage limits updated
7. Confirmation email sent
8. Dashboard reflects new tier
```

## 🚀 Deployment Architecture

### **Production Environment**
```
Internet → Load Balancer → Nginx → [Django API + React Frontend]
                                      ↓
                                 PostgreSQL
                                      ↓
                                   Redis
```

### **Development Environment**
```
Docker Compose Stack:
- Frontend Container (React dev server)
- API Container (Django dev server)  
- Database Container (PostgreSQL + PostGIS)
- Cache Container (Redis)
- Proxy Container (Nginx)
```

## 📈 Scalability Considerations

### **Horizontal Scaling Points**
1. **API Layer**: Multiple Django containers behind load balancer
2. **Database Layer**: Read replicas for search queries
3. **Cache Layer**: Redis clustering for high availability
4. **Frontend Layer**: CDN distribution for static assets

### **Performance Optimizations**
- Database connection pooling
- Query result caching (Redis)
- Spatial index optimization (PostGIS)
- API response compression
- Frontend asset minification and bundling

## 🔧 Configuration Management

### **Environment Variables**
```bash
# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/gis_platform
REDIS_URL=redis://localhost:6379/0

# Security
SECRET_KEY=your-secret-key
JWT_SECRET=your-jwt-secret
STRIPE_SECRET_KEY=your-stripe-key

# External Services
NOMINATIM_USER_AGENT=GISDataPlatform/1.0
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
```

### **Docker Configuration**
- All services containerized for consistency
- Development and production docker-compose files
- Environment-specific configuration overlays
- Health checks for all containers

## 📝 API Design Principles

### **RESTful Design**
- Resource-based URLs (`/api/datasets/`, `/api/users/`)
- HTTP methods reflect operations (GET, POST, PUT, DELETE)
- Consistent response formats with pagination
- Error responses follow RFC 7807 standard

### **Versioning Strategy**
- URL-based versioning (`/api/v1/`)
- Backward compatibility maintained for 12 months
- Deprecation warnings in response headers
- Migration guides for version updates

## 🔍 Monitoring & Observability

### **Logging Strategy**
- Structured JSON logging
- Request/response logging with correlation IDs  
- Error tracking with stack traces
- Performance metrics collection

### **Health Checks**
- Database connectivity
- Redis connectivity  
- External service availability
- System resource utilization

This architecture supports the freemium business model while maintaining security, scalability, and developer experience.