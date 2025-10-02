# Nominatim Self-Hosted Testing and Migration Strategy

## Overview

This document provides a comprehensive strategy for safely testing and migrating from the external OpenStreetMap Nominatim service to a self-hosted containerised solution, ensuring zero-downtime deployment and comprehensive validation.

## Migration Phases

### Phase 1: Development Environment Setup (Week 1)
- **Objective**: Establish working self-hosted Nominatim in development
- **Data**: Regional dataset (UK) for faster setup and testing
- **Testing**: Basic functionality and performance validation

### Phase 2: Production Infrastructure (Week 2)
- **Objective**: Deploy production-grade self-hosted service
- **Data**: Global planet dataset with full import
- **Testing**: Load testing and performance benchmarking

### Phase 3: Parallel Deployment (Week 3)
- **Objective**: Run both services simultaneously for comparison
- **Testing**: A/B testing with real traffic
- **Validation**: Accuracy, performance, and reliability comparison

### Phase 4: Gradual Migration (Week 4)
- **Objective**: Gradually shift traffic to self-hosted service
- **Monitoring**: Comprehensive performance and error monitoring
- **Rollback**: Ready to revert if issues arise

### Phase 5: Complete Cutover (Week 5)
- **Objective**: Full transition to self-hosted service
- **Cleanup**: Decommission external service dependencies
- **Validation**: Post-migration performance validation

## Testing Framework

### 1. Development Environment Testing

#### Setup Regional Data Import
```bash
# Quick UK-only setup for development
./scripts/nominatim-data-management.sh setup-regional europe/united-kingdom-latest.osm.pbf

# Start development environment
cd gis_data_platform
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up -d nominatim

# Monitor import (30-60 minutes for UK data)
./scripts/nominatim-data-management.sh monitor-import
```

#### Basic Functionality Tests
```bash
# Test API responsiveness
curl "http://localhost:8080/search?q=london&format=json&limit=5"

# Test specific UK locations
curl "http://localhost:8080/search?q=manchester&format=json&limit=1"
curl "http://localhost:8080/search?q=edinburgh&format=json&limit=1"
curl "http://localhost:8080/search?q=cardiff&format=json&limit=1"

# Test postcode geocoding (UK-specific)
curl "http://localhost:8080/search?q=SW1A+1AA&format=json&limit=1"
```

#### Integration Testing
```bash
# Test Django integration
cd gis_data_platform/api
python manage.py test search.tests.test_geocoding

# Test geocoding provider cascade
python manage.py shell -c "
from search.geocoding import NominatimProvider
provider = NominatimProvider()
result = provider.geocode('London')
print(f'Self-hosted result: {result}')
"
```

### 2. Production Environment Testing

#### Performance Benchmarking
```bash
# Create performance test script
cat > test_geocoding_performance.py << 'EOF'
#!/usr/bin/env python3
import time
import requests
import statistics
import concurrent.futures

def test_geocoding_service(base_url, test_queries, concurrent_requests=10):
    """Test geocoding service performance"""

    def single_request(query):
        start_time = time.time()
        try:
            response = requests.get(f"{base_url}/search?q={query}&format=json&limit=1", timeout=30)
            end_time = time.time()
            return {
                'query': query,
                'response_time': end_time - start_time,
                'status_code': response.status_code,
                'success': response.status_code == 200,
                'result_count': len(response.json()) if response.status_code == 200 else 0
            }
        except Exception as e:
            return {
                'query': query,
                'response_time': None,
                'status_code': None,
                'success': False,
                'error': str(e)
            }

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrent_requests) as executor:
        future_to_query = {executor.submit(single_request, query): query for query in test_queries}
        for future in concurrent.futures.as_completed(future_to_query):
            results.append(future.result())

    # Calculate statistics
    successful_requests = [r for r in results if r['success']]
    response_times = [r['response_time'] for r in successful_requests]

    if response_times:
        return {
            'total_requests': len(results),
            'successful_requests': len(successful_requests),
            'success_rate': len(successful_requests) / len(results) * 100,
            'avg_response_time': statistics.mean(response_times),
            'median_response_time': statistics.median(response_times),
            'min_response_time': min(response_times),
            'max_response_time': max(response_times),
            'std_dev': statistics.stdev(response_times) if len(response_times) > 1 else 0
        }
    else:
        return {'error': 'No successful requests'}

# Test queries for comprehensive coverage
test_queries = [
    'London',
    'New York',
    'Tokyo',
    'Paris',
    'Sydney',
    'Berlin',
    'Toronto',
    'Mumbai',
    'São Paulo',
    'Cairo',
    # UK specific
    'Manchester',
    'Edinburgh',
    'Birmingham',
    'Glasgow',
    'Liverpool',
    # Postcodes
    'SW1A 1AA',
    'M1 1AA',
    'G1 1AA',
    # International addresses
    '1600 Pennsylvania Avenue',
    'Champs-Élysées',
    'Red Square'
]

if __name__ == "__main__":
    # Test self-hosted service
    print("Testing Self-Hosted Nominatim...")
    self_hosted_results = test_geocoding_service("http://localhost:8080", test_queries)
    print(f"Self-Hosted Results: {self_hosted_results}")

    # Test external service (for comparison)
    print("\nTesting External Nominatim...")
    external_results = test_geocoding_service("https://nominatim.openstreetmap.org", test_queries, concurrent_requests=1)
    print(f"External Results: {external_results}")
EOF

# Run performance tests
python test_geocoding_performance.py
```

#### Load Testing with Artillery
```bash
# Install Artillery for load testing
npm install -g artillery

# Create load test configuration
cat > nominatim_load_test.yml << 'EOF'
config:
  target: 'http://localhost:8080'
  phases:
    - duration: 60
      arrivalRate: 1
      name: "Warmup"
    - duration: 120
      arrivalRate: 10
      name: "Ramp up load"
    - duration: 300
      arrivalRate: 50
      name: "Sustained load"
  defaults:
    headers:
      User-Agent: "WhatsWhere-LoadTest/1.0"

scenarios:
  - name: "Geocoding requests"
    weight: 100
    requests:
      - get:
          url: "/search?q={{ $randomString() }}&format=json&limit=5"
          capture:
            - json: "$[0].display_name"
              as: "location"
      - think: 1
EOF

# Run load test
artillery run nominatim_load_test.yml
```

### 3. Parallel Service Comparison Testing

#### Service Comparison Script
```bash
# Create service comparison tool
cat > compare_geocoding_services.py << 'EOF'
#!/usr/bin/env python3
import requests
import json
import time
from typing import Dict, List, Tuple

class GeocodingServiceComparator:
    def __init__(self):
        self.services = {
            'self_hosted': 'http://localhost:8080',
            'external': 'https://nominatim.openstreetmap.org'
        }

    def geocode_query(self, service_url: str, query: str) -> Dict:
        """Geocode a query against a service"""
        start_time = time.time()
        try:
            response = requests.get(
                f"{service_url}/search?q={query}&format=json&limit=5&addressdetails=1",
                timeout=30,
                headers={'User-Agent': 'WhatsWhere-Comparison/1.0'}
            )
            end_time = time.time()

            if response.status_code == 200:
                results = response.json()
                return {
                    'success': True,
                    'response_time': end_time - start_time,
                    'result_count': len(results),
                    'results': results,
                    'status_code': response.status_code
                }
            else:
                return {
                    'success': False,
                    'response_time': end_time - start_time,
                    'result_count': 0,
                    'error': f"HTTP {response.status_code}",
                    'status_code': response.status_code
                }
        except Exception as e:
            return {
                'success': False,
                'response_time': None,
                'result_count': 0,
                'error': str(e),
                'status_code': None
            }

    def compare_services(self, queries: List[str]) -> Dict:
        """Compare all services for given queries"""
        comparison_results = {}

        for query in queries:
            print(f"Testing query: {query}")
            query_results = {}

            for service_name, service_url in self.services.items():
                result = self.geocode_query(service_url, query)
                query_results[service_name] = result
                print(f"  {service_name}: {result['success']} ({result.get('response_time', 'N/A'):.2f}s)")

                # Rate limiting for external service
                if service_name == 'external':
                    time.sleep(1.1)

            comparison_results[query] = query_results

        return comparison_results

    def generate_report(self, comparison_results: Dict) -> str:
        """Generate comparison report"""
        report = []
        report.append("# Geocoding Service Comparison Report\n")

        # Summary statistics
        total_queries = len(comparison_results)
        service_stats = {service: {'success': 0, 'total_time': 0, 'queries': 0}
                        for service in self.services.keys()}

        for query, results in comparison_results.items():
            for service_name, result in results.items():
                service_stats[service_name]['queries'] += 1
                if result['success']:
                    service_stats[service_name]['success'] += 1
                if result['response_time']:
                    service_stats[service_name]['total_time'] += result['response_time']

        report.append("## Summary Statistics\n")
        for service_name, stats in service_stats.items():
            success_rate = (stats['success'] / stats['queries']) * 100 if stats['queries'] > 0 else 0
            avg_response_time = stats['total_time'] / stats['success'] if stats['success'] > 0 else 0
            report.append(f"**{service_name.title()}:**")
            report.append(f"- Success Rate: {success_rate:.1f}%")
            report.append(f"- Average Response Time: {avg_response_time:.2f}s")
            report.append(f"- Successful Queries: {stats['success']}/{stats['queries']}\n")

        # Detailed results
        report.append("## Detailed Comparison\n")
        for query, results in comparison_results.items():
            report.append(f"### Query: `{query}`\n")
            for service_name, result in results.items():
                if result['success']:
                    first_result = result['results'][0] if result['results'] else {}
                    display_name = first_result.get('display_name', 'N/A')
                    lat = first_result.get('lat', 'N/A')
                    lon = first_result.get('lon', 'N/A')
                    report.append(f"**{service_name.title()}:**")
                    report.append(f"- Response Time: {result['response_time']:.2f}s")
                    report.append(f"- Results: {result['result_count']}")
                    report.append(f"- Top Result: {display_name}")
                    report.append(f"- Coordinates: {lat}, {lon}")
                else:
                    report.append(f"**{service_name.title()}:**")
                    report.append(f"- Status: Failed ({result.get('error', 'Unknown error')})")
            report.append("")

        return "\n".join(report)

if __name__ == "__main__":
    comparator = GeocodingServiceComparator()

    test_queries = [
        'London',
        'Manchester',
        'Edinburgh',
        'SW1A 1AA',
        'New York',
        'Paris',
        'Tokyo',
        '10 Downing Street, London',
        'Times Square, New York',
        'Eiffel Tower, Paris'
    ]

    print("Starting geocoding service comparison...")
    results = comparator.compare_services(test_queries)

    # Generate and save report
    report = comparator.generate_report(results)
    with open('geocoding_comparison_report.md', 'w') as f:
        f.write(report)

    print("\nComparison complete! Report saved to geocoding_comparison_report.md")
EOF

# Run service comparison
python compare_geocoding_services.py
```

## Migration Strategy

### 1. Pre-Migration Checklist

#### Infrastructure Readiness
- [ ] Hardware meets minimum requirements (32GB RAM, 200GB storage)
- [ ] Docker and Docker Compose installed
- [ ] Network connectivity for data download (50GB+ for planet import)
- [ ] Monitoring and alerting systems configured
- [ ] Backup strategy implemented

#### Configuration Validation
- [ ] Environment variables properly set
- [ ] Resource limits configured appropriately
- [ ] Health checks functioning correctly
- [ ] Log aggregation configured
- [ ] Performance monitoring in place

#### Testing Completion
- [ ] Development environment validated
- [ ] Performance benchmarks completed
- [ ] Service comparison tests passed
- [ ] Load testing successful
- [ ] Integration tests passing

### 2. Deployment Strategy

#### Blue-Green Deployment Approach
```bash
# 1. Deploy self-hosted service (Green environment)
docker-compose up -d nominatim

# 2. Wait for data import completion
./scripts/nominatim-data-management.sh monitor-import

# 3. Validate green environment
./scripts/nominatim-data-management.sh health-check

# 4. Update configuration to use self-hosted service
# Update NOMINATIM_BASE_URL=http://nominatim:8080

# 5. Restart application services
docker-compose restart api celery-worker

# 6. Monitor for issues, rollback if necessary
```

#### Gradual Traffic Migration
```python
# Example: Percentage-based traffic splitting in Django settings
NOMINATIM_TRAFFIC_SPLIT = {
    'self_hosted': 25,  # 25% to self-hosted
    'external': 75      # 75% to external service
}

# Gradually increase self_hosted percentage:
# Week 1: 25% self-hosted, 75% external
# Week 2: 50% self-hosted, 50% external
# Week 3: 75% self-hosted, 25% external
# Week 4: 100% self-hosted, 0% external
```

### 3. Monitoring and Validation

#### Key Performance Indicators (KPIs)
- **Response Time**: < 2 seconds for 95th percentile
- **Success Rate**: > 99% for valid queries
- **Availability**: > 99.9% uptime
- **Accuracy**: Compare result quality with external service
- **Resource Usage**: Monitor CPU, memory, and disk usage

#### Monitoring Dashboard
```bash
# Create monitoring queries for your monitoring system

# Response time monitoring
avg_response_time_by_service = avg(http_request_duration_seconds{service="nominatim"})

# Success rate monitoring
success_rate = rate(http_requests_total{service="nominatim",status="200"}[5m]) / rate(http_requests_total{service="nominatim"}[5m])

# Resource usage
nominatim_memory_usage = container_memory_usage_bytes{name="nominatim"}
nominatim_cpu_usage = rate(container_cpu_usage_seconds_total{name="nominatim"}[5m])
```

#### Automated Rollback Triggers
```bash
# Example rollback conditions
if [[
  $success_rate -lt 0.95 ||
  $avg_response_time -gt 5.0 ||
  $error_rate -gt 0.05
]]; then
  echo "Triggering automatic rollback"
  # Update environment to use external service
  sed -i 's|NOMINATIM_BASE_URL=http://nominatim:8080|NOMINATIM_BASE_URL=https://nominatim.openstreetmap.org|' .env
  docker-compose restart api
fi
```

### 4. Rollback Strategy

#### Immediate Rollback (Emergency)
```bash
# 1. Update environment configuration
export NOMINATIM_BASE_URL=https://nominatim.openstreetmap.org
export NOMINATIM_REQUEST_INTERVAL=1.0

# 2. Restart application services
docker-compose restart api celery-worker

# 3. Verify external service is working
curl "https://nominatim.openstreetmap.org/search?q=london&format=json&limit=1"

# 4. Monitor service recovery
```

#### Planned Rollback
```bash
# 1. Stop traffic to self-hosted service
# Update load balancer or configuration

# 2. Allow existing requests to complete
sleep 30

# 3. Update environment configuration
sed -i 's|http://nominatim:8080|https://nominatim.openstreetmap.org|' .env

# 4. Restart services
docker-compose restart api celery-worker

# 5. Validate external service
./scripts/nominatim-data-management.sh health-check
```

### 5. Success Criteria

#### Technical Success Metrics
- [ ] Self-hosted service responds within 2 seconds for 95% of queries
- [ ] Success rate > 99% for valid geocoding requests
- [ ] Service uptime > 99.9% over 30-day period
- [ ] Resource usage within acceptable limits (< 80% CPU, < 90% memory)
- [ ] Data updates functioning correctly

#### Business Success Metrics
- [ ] No degradation in user experience
- [ ] Elimination of external API rate limits
- [ ] Reduced operational costs (no per-request charges)
- [ ] Improved service reliability and predictability
- [ ] Enhanced data privacy and security

#### Validation Tests
```bash
# Final validation test suite
./test_geocoding_performance.py
./compare_geocoding_services.py
./scripts/nominatim-data-management.sh health-check
docker stats nominatim --no-stream
```

## Risk Mitigation

### 1. Technical Risks

| Risk | Impact | Probability | Mitigation |
|------|--------|-------------|------------|
| Import failure | High | Low | Regional fallback, backup restoration |
| Performance degradation | Medium | Medium | Load testing, resource scaling |
| Data corruption | High | Low | Regular backups, checksums |
| Service unavailability | High | Low | Health monitoring, auto-restart |

### 2. Operational Risks

| Risk | Impact | Probability | Mitigation |
|------|--------|-------------|------------|
| Insufficient hardware | Medium | Medium | Requirements validation, scaling plan |
| Network connectivity | Medium | Low | Multiple data sources, local backup |
| Staff expertise | Low | Medium | Documentation, training |
| Maintenance overhead | Medium | High | Automation, monitoring |

### 3. Business Risks

| Risk | Impact | Probability | Mitigation |
|------|--------|-------------|------------|
| User experience impact | High | Low | Gradual migration, quick rollback |
| Service interruption | High | Low | Blue-green deployment, monitoring |
| Data quality issues | Medium | Low | Comparison testing, validation |

## Post-Migration Activities

### 1. Immediate (First Week)
- [ ] Monitor all KPIs continuously
- [ ] Validate data update processes
- [ ] Confirm backup procedures working
- [ ] Review and adjust resource allocations
- [ ] Document any issues and resolutions

### 2. Short-term (First Month)
- [ ] Optimise performance based on real usage patterns
- [ ] Implement additional monitoring and alerting
- [ ] Review and update backup retention policies
- [ ] Plan capacity scaling based on growth
- [ ] Gather user feedback and satisfaction metrics

### 3. Long-term (3-6 Months)
- [ ] Evaluate cost savings and benefits realised
- [ ] Consider additional optimisations or enhancements
- [ ] Review disaster recovery and business continuity plans
- [ ] Plan for major version updates
- [ ] Document lessons learned and best practices

---

**Status**: ✅ **IMPLEMENTATION READY**
**Risk Level**: **LOW** (with proper testing and gradual migration)
**Estimated Timeline**: **4-5 weeks** for complete migration

*Last Updated: 2024-09-24*
*Implementation Files: All testing scripts, monitoring configurations, and migration procedures*