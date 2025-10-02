#!/usr/bin/env python3
"""
Configuration Management Script for Database Normalisation Deployment
Purpose: Manage configuration during deployment process
"""

import os
import sys
import json
import shutil
import logging
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional
import yaml

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.environ.get('DEPLOY_LOG_DIR', '/var/log/deployment') + '/config-management.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class ConfigurationManager:
    """Manages configuration during deployment"""
    
    def __init__(self, project_root: str = None):
        self.project_root = project_root or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.backup_dir = Path("/tmp/deployment-config-backups")
        self.backup_dir.mkdir(exist_ok=True, parents=True)
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Configuration files to manage
        self.config_files = [
            "docker-compose.yml",
            "gis_data_platform/api/gis_data_platform/settings.py",
            "gis_data_platform/api/gis_data_platform/settings_production.py",
            ".env",
            ".env.production",
            "nginx.conf",
        ]
        
        # Configuration templates directory
        self.templates_dir = Path(self.project_root) / "config" / "templates"
        
    def backup_current_configuration(self) -> str:
        """Backup current configuration files"""
        backup_path = self.backup_dir / f"config_backup_{self.timestamp}"
        backup_path.mkdir(exist_ok=True)
        
        logger.info(f"Creating configuration backup at: {backup_path}")
        
        backed_up_files = []
        for config_file in self.config_files:
            source_path = Path(self.project_root) / config_file
            
            if source_path.exists():
                # Create directory structure in backup
                backup_file_path = backup_path / config_file
                backup_file_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Copy file
                shutil.copy2(source_path, backup_file_path)
                backed_up_files.append(config_file)
                logger.info(f"Backed up: {config_file}")
            else:
                logger.warning(f"Configuration file not found: {config_file}")
        
        # Create backup manifest
        manifest = {
            "timestamp": self.timestamp,
            "backed_up_files": backed_up_files,
            "total_files": len(backed_up_files),
            "backup_path": str(backup_path)
        }
        
        with open(backup_path / "backup_manifest.json", 'w') as f:
            json.dump(manifest, f, indent=2)
        
        logger.info(f"Configuration backup completed: {len(backed_up_files)} files backed up")
        return str(backup_path)
    
    def validate_configuration_files(self) -> Dict[str, Any]:
        """Validate new configuration files before deployment"""
        logger.info("Validating configuration files...")
        
        validation_results = {
            "valid": True,
            "errors": [],
            "warnings": [],
            "checks": {}
        }
        
        # Validate Docker Compose file
        docker_compose_path = Path(self.project_root) / "docker-compose.yml"
        if docker_compose_path.exists():
            try:
                with open(docker_compose_path, 'r') as f:
                    docker_config = yaml.safe_load(f)
                
                # Check required services
                required_services = ['api', 'db', 'frontend']
                missing_services = []
                
                services = docker_config.get('services', {})
                for service in required_services:
                    if service not in services:
                        missing_services.append(service)
                
                if missing_services:
                    validation_results["errors"].append(f"Missing required services: {missing_services}")
                    validation_results["valid"] = False
                else:
                    validation_results["checks"]["docker_compose"] = "VALID"
                    
            except Exception as e:
                validation_results["errors"].append(f"Docker Compose validation failed: {e}")
                validation_results["valid"] = False
        
        # Validate Django settings
        settings_path = Path(self.project_root) / "gis_data_platform/api/gis_data_platform/settings.py"
        if settings_path.exists():
            try:
                # Basic syntax check
                with open(settings_path, 'r') as f:
                    content = f.read()
                    
                compile(content, str(settings_path), 'exec')
                validation_results["checks"]["django_settings"] = "VALID"
                
                # Check for required settings
                required_settings = [
                    'DATABASES',
                    'SECRET_KEY',
                    'ALLOWED_HOSTS',
                    'INSTALLED_APPS'
                ]
                
                for setting in required_settings:
                    if setting not in content:
                        validation_results["warnings"].append(f"Setting {setting} not found in settings.py")
                        
            except SyntaxError as e:
                validation_results["errors"].append(f"Django settings syntax error: {e}")
                validation_results["valid"] = False
            except Exception as e:
                validation_results["errors"].append(f"Django settings validation failed: {e}")
                validation_results["valid"] = False
        
        # Validate environment files
        for env_file in [".env", ".env.production"]:
            env_path = Path(self.project_root) / env_file
            if env_path.exists():
                try:
                    with open(env_path, 'r') as f:
                        lines = f.readlines()
                    
                    # Check for required environment variables
                    required_vars = [
                        'DATABASE_URL',
                        'SECRET_KEY',
                        'DJANGO_SETTINGS_MODULE'
                    ]
                    
                    env_vars = []
                    for line in lines:
                        if '=' in line and not line.strip().startswith('#'):
                            var_name = line.split('=')[0].strip()
                            env_vars.append(var_name)
                    
                    missing_vars = [var for var in required_vars if var not in env_vars]
                    if missing_vars:
                        validation_results["warnings"].append(f"{env_file} missing variables: {missing_vars}")
                    
                    validation_results["checks"][env_file] = "VALID"
                    
                except Exception as e:
                    validation_results["errors"].append(f"{env_file} validation failed: {e}")
        
        logger.info(f"Configuration validation completed. Valid: {validation_results['valid']}")
        return validation_results
    
    def apply_environment_specific_config(self, environment: str = "production") -> None:
        """Apply environment-specific configuration"""
        logger.info(f"Applying {environment} configuration...")
        
        # Database configuration for production
        if environment == "production":
            self._apply_production_database_config()
            self._apply_production_cache_config()
            self._apply_production_security_config()
            self._apply_production_api_config()
            self._apply_production_search_config()
            self._apply_production_monitoring_config()
            self._apply_production_logging_config()
        
        logger.info(f"{environment.title()} configuration applied successfully")
    
    def _apply_production_database_config(self):
        """Apply production database configuration"""
        logger.info("Applying production database configuration...")
        
        # Update Django settings for optimised database connections
        settings_additions = '''

# Production Database Configuration for Normalised Schema
DATABASES = {
    'default': {
        'ENGINE': 'django.contrib.gis.db.backends.postgis',
        'NAME': os.environ.get('DB_NAME', 'gis_data_platform'),
        'USER': os.environ.get('DB_USER', 'postgres'),
        'PASSWORD': os.environ.get('DB_PASSWORD'),
        'HOST': os.environ.get('DB_HOST', 'db'),
        'PORT': os.environ.get('DB_PORT', '5432'),
        'OPTIONS': {
            'sslmode': 'require',
        },
        'CONN_MAX_AGE': 600,  # Connection pooling
        'ATOMIC_REQUESTS': True,  # Transaction per request
    }
}

# Database performance optimisation
DATABASE_CONNECTION_POOL_SIZE = 20
DATABASE_CONNECTION_MAX_OVERFLOW = 10
'''
        
        # Apply to production settings
        self._append_to_settings_file(settings_additions, "production")
    
    def _apply_production_cache_config(self):
        """Apply production caching configuration for new schema"""
        logger.info("Applying production cache configuration...")
        
        cache_config = '''

# Production Caching Configuration for Normalised Schema
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': 'redis://redis:6379/1',
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'CONNECTION_POOL_KWARGS': {'max_connections': 50}
        },
        'KEY_PREFIX': 'gisdp_normalized',
        'VERSION': 1,
        'TIMEOUT': 300,
    }
}

# Cache configuration for normalised models
CACHE_MIDDLEWARE_SECONDS = 300
CACHE_MIDDLEWARE_KEY_PREFIX = 'gisdp_normalized'

# Session configuration
SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
SESSION_CACHE_ALIAS = 'default'
SESSION_COOKIE_AGE = 86400  # 24 hours
'''
        
        self._append_to_settings_file(cache_config, "production")
    
    def _apply_production_security_config(self):
        """Apply production security configuration"""
        logger.info("Applying production security configuration...")
        
        security_config = '''

# Production Security Configuration
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_HSTS_SECONDS = 31536000  # 1 year
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
X_FRAME_OPTIONS = 'DENY'

# CORS configuration for normalised API
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOWED_ORIGINS = [
    "https://yourdomain.com",
    "https://www.yourdomain.com",
]
CORS_ALLOW_CREDENTIALS = True
'''
        
        self._append_to_settings_file(security_config, "production")
    
    def _apply_production_api_config(self):
        """Apply production API configuration for normalised endpoints"""
        logger.info("Applying production API configuration...")
        
        api_config = '''

# Production API Configuration for Normalised Schema
REST_FRAMEWORK = {
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 50,
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle'
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '100/hour',
        'user': '1000/hour'
    },
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
    'DEFAULT_VERSIONING_CLASS': 'rest_framework.versioning.URLPathVersioning',
    'DEFAULT_VERSION': 'v1',
    'ALLOWED_VERSIONS': ['v1', 'v2'],
}

# API rate limiting for normalised endpoints
API_RATE_LIMIT_PER_HOUR = 1000
API_RATE_LIMIT_BURST = 100
'''
        
        self._append_to_settings_file(api_config, "production")
    
    def _apply_production_search_config(self):
        """Apply production search configuration"""
        logger.info("Applying production search configuration...")
        
        search_config = '''

# Production Search Configuration for Normalised Schema
SEARCH_BACKEND = 'elasticsearch'
SEARCH_CONFIG = {
    'hosts': ['elasticsearch:9200'],
    'index_prefix': 'gisdp_normalized_',
    'timeout': 30,
    'max_retries': 3,
    'retry_on_timeout': True,
}

# Search performance settings
SEARCH_RESULTS_PER_PAGE = 20
SEARCH_MAX_RESULTS = 1000
SEARCH_HIGHLIGHT_ENABLED = True
SEARCH_FACETING_ENABLED = True

# Full-text search configuration for normalised models
SEARCH_INDEXES = {
    'datasets': {
        'model': 'datasets.NormalizedDataset',
        'fields': ['title', 'description', 'keywords'],
        'boost': {'title': 2.0, 'keywords': 1.5}
    }
}
'''
        
        self._append_to_settings_file(search_config, "production")
    
    def _apply_production_monitoring_config(self):
        """Apply production monitoring configuration"""
        logger.info("Applying production monitoring configuration...")
        
        monitoring_config = '''

# Production Monitoring Configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': '/var/log/django/gisdp.log',
            'maxBytes': 15728640,  # 15MB
            'backupCount': 10,
            'formatter': 'verbose',
        },
        'console': {
            'level': 'INFO',
            'class': 'logging.StreamHandler',
            'formatter': 'simple',
        },
    },
    'root': {
        'handlers': ['console', 'file'],
        'level': 'INFO',
    },
    'loggers': {
        'django': {
            'handlers': ['file'],
            'level': 'INFO',
            'propagate': False,
        },
        'datasets': {
            'handlers': ['file'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}

# Performance monitoring
PERFORMANCE_MONITORING = {
    'enabled': True,
    'slow_query_threshold': 1.0,  # seconds
    'log_slow_queries': True,
    'track_db_queries': True,
}

# Health check configuration
HEALTH_CHECK_SETTINGS = {
    'database': True,
    'cache': True,
    'storage': True,
    'search': True,
}
'''
        
        self._append_to_settings_file(monitoring_config, "production")
    
    def _apply_production_logging_config(self):
        """Apply production logging configuration"""
        logger.info("Applying production logging configuration...")
        
        # Create logging directories
        os.makedirs('/var/log/django', exist_ok=True)
        os.makedirs(os.environ.get('DEPLOY_LOG_DIR', '/var/log/deployment'), exist_ok=True)
        
        # Configure log rotation
        logrotate_config = '''
/var/log/django/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    copytruncate
    create 0644 www-data www-data
}

${DEPLOY_LOG_DIR:-/var/log/deployment}/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    copytruncate
    create 0644 www-data www-data
}
'''
        
        with open('/etc/logrotate.d/gisdp-deployment', 'w') as f:
            f.write(logrotate_config)
    
    def _append_to_settings_file(self, content: str, environment: str = "production"):
        """Append content to Django settings file"""
        if environment == "production":
            settings_file = Path(self.project_root) / "gis_data_platform/api/gis_data_platform/settings_production.py"
        else:
            settings_file = Path(self.project_root) / "gis_data_platform/api/gis_data_platform/settings.py"
        
        # Create production settings file if it doesn't exist
        if not settings_file.exists() and environment == "production":
            # Copy from base settings
            base_settings = Path(self.project_root) / "gis_data_platform/api/gis_data_platform/settings.py"
            if base_settings.exists():
                shutil.copy2(base_settings, settings_file)
            else:
                # Create minimal production settings
                settings_file.write_text("from .settings import *\n\n# Production Settings\nDEBUG = False\n")
        
        # Append the configuration
        with open(settings_file, 'a') as f:
            f.write(content)
        
        logger.info(f"Configuration appended to {settings_file}")
    
    def update_docker_compose(self, environment: str = "production"):
        """Update Docker Compose configuration for production"""
        logger.info("Updating Docker Compose configuration...")
        
        docker_compose_path = Path(self.project_root) / "docker-compose.yml"
        
        if docker_compose_path.exists():
            with open(docker_compose_path, 'r') as f:
                docker_config = yaml.safe_load(f)
            
            # Update API service for production
            if 'services' in docker_config and 'api' in docker_config['services']:
                api_service = docker_config['services']['api']
                
                # Update environment variables
                if 'environment' not in api_service:
                    api_service['environment'] = []
                
                production_env_vars = [
                    'DJANGO_SETTINGS_MODULE=gis_data_platform.settings_production',
                    'DEBUG=False',
                    'DEPLOYMENT_ENVIRONMENT=production'
                ]
                
                for env_var in production_env_vars:
                    if env_var not in api_service['environment']:
                        api_service['environment'].append(env_var)
                
                # Update resource limits
                api_service.setdefault('deploy', {}).setdefault('resources', {
                    'limits': {'memory': '2G', 'cpus': '1.0'},
                    'reservations': {'memory': '1G', 'cpus': '0.5'}
                })
            
            # Update database service for production
            if 'services' in docker_config and 'db' in docker_config['services']:
                db_service = docker_config['services']['db']
                
                # Add production database configuration
                if 'environment' not in db_service:
                    db_service['environment'] = []
                
                db_prod_vars = [
                    'POSTGRES_SHARED_PRELOAD_LIBRARIES=pg_stat_statements',
                    'POSTGRES_MAX_CONNECTIONS=200',
                    'POSTGRES_SHARED_BUFFERS=256MB',
                ]
                
                for env_var in db_prod_vars:
                    if env_var not in db_service['environment']:
                        db_service['environment'].append(env_var)
                
                # Add resource limits
                db_service.setdefault('deploy', {}).setdefault('resources', {
                    'limits': {'memory': '4G', 'cpus': '2.0'},
                    'reservations': {'memory': '2G', 'cpus': '1.0'}
                })
            
            # Write updated configuration
            with open(docker_compose_path, 'w') as f:
                yaml.dump(docker_config, f, default_flow_style=False, indent=2)
            
            logger.info("Docker Compose configuration updated for production")
    
    def rollback_configuration(self, backup_path: str) -> None:
        """Rollback configuration from backup"""
        logger.info(f"Rolling back configuration from: {backup_path}")
        
        backup_dir = Path(backup_path)
        if not backup_dir.exists():
            raise FileNotFoundError(f"Backup directory not found: {backup_path}")
        
        # Load backup manifest
        manifest_path = backup_dir / "backup_manifest.json"
        if not manifest_path.exists():
            raise FileNotFoundError("Backup manifest not found")
        
        with open(manifest_path, 'r') as f:
            manifest = json.load(f)
        
        # Restore files
        restored_files = []
        for config_file in manifest['backed_up_files']:
            backup_file_path = backup_dir / config_file
            target_path = Path(self.project_root) / config_file
            
            if backup_file_path.exists():
                # Create target directory if needed
                target_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Restore file
                shutil.copy2(backup_file_path, target_path)
                restored_files.append(config_file)
                logger.info(f"Restored: {config_file}")
        
        logger.info(f"Configuration rollback completed: {len(restored_files)} files restored")
    
    def generate_configuration_report(self) -> Dict[str, Any]:
        """Generate configuration management report"""
        report = {
            "timestamp": datetime.now().isoformat(),
            "project_root": self.project_root,
            "configuration_files": {},
            "validation_results": self.validate_configuration_files(),
            "backup_info": {}
        }
        
        # Check status of each configuration file
        for config_file in self.config_files:
            file_path = Path(self.project_root) / config_file
            if file_path.exists():
                stat = file_path.stat()
                report["configuration_files"][config_file] = {
                    "exists": True,
                    "size": stat.st_size,
                    "modified": datetime.fromtimestamp(stat.st_mtime).isoformat()
                }
            else:
                report["configuration_files"][config_file] = {"exists": False}
        
        # Check backup directory
        if self.backup_dir.exists():
            backups = list(self.backup_dir.glob("config_backup_*"))
            report["backup_info"] = {
                "backup_directory": str(self.backup_dir),
                "total_backups": len(backups),
                "latest_backup": str(max(backups, key=lambda p: p.stat().st_mtime)) if backups else None
            }
        
        return report

def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Configuration Management for Deployment')
    parser.add_argument('action', choices=['backup', 'validate', 'apply', 'rollback', 'report'])
    parser.add_argument('--environment', default='production', choices=['production', 'staging'])
    parser.add_argument('--backup-path', help='Path to backup for rollback')
    parser.add_argument('--project-root', help='Project root directory')
    
    args = parser.parse_args()
    
    config_manager = ConfigurationManager(args.project_root)
    
    try:
        if args.action == 'backup':
            backup_path = config_manager.backup_current_configuration()
            print(f"Configuration backed up to: {backup_path}")
            
        elif args.action == 'validate':
            results = config_manager.validate_configuration_files()
            print(json.dumps(results, indent=2))
            if not results['valid']:
                sys.exit(1)
                
        elif args.action == 'apply':
            config_manager.apply_environment_specific_config(args.environment)
            config_manager.update_docker_compose(args.environment)
            print(f"Configuration applied for {args.environment} environment")
            
        elif args.action == 'rollback':
            if not args.backup_path:
                print("Error: --backup-path required for rollback")
                sys.exit(1)
            config_manager.rollback_configuration(args.backup_path)
            print(f"Configuration rolled back from {args.backup_path}")
            
        elif args.action == 'report':
            report = config_manager.generate_configuration_report()
            print(json.dumps(report, indent=2))
            
    except Exception as e:
        logger.error(f"Configuration management failed: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()