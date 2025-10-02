from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.http import HttpResponse
import os

class APIDocumentationView(APIView):
    """
    Serve API documentation in multiple formats
    """
    
    def get(self, request, format=None):
        """
        Return API documentation
        """
        format_type = request.query_params.get('format', 'json')
        
        # Path to documentation file
        doc_path = os.path.join(os.path.dirname(__file__), 'API_DOCUMENTATION.md')
        
        try:
            with open(doc_path, 'r', encoding='utf-8') as file:
                content = file.read()
                
            if format_type == 'markdown':
                return HttpResponse(content, content_type='text/markdown')
            elif format_type == 'html':
                # Basic HTML wrapper for now
                html_content = f'<html><body><pre>{content}</pre></body></html>'
                return HttpResponse(html_content, content_type='text/html')
            else:  # JSON format
                return Response({
                    'api_version': '2.1.0',
                    'documentation': content,
                    'tiers': {
                        'free': {
                            'fields': 23,
                            'description': 'Basic data discovery with quality indicators and usage metrics',
                            'serializer': 'DatasetMinimalSerializer',
                            'performance': 'Optimized for speed with essential fields only',
                            'use_case': 'High-density searches, basic data discovery, evaluation purposes'
                        },
                        'paid': {
                            'fields': 35,
                            'description': 'Professional data assessment with advanced quality metrics and temporal coverage',
                            'serializer': 'DatasetListSerializer',
                            'performance': 'Balanced detail-to-speed ratio for professional workflows',
                            'use_case': 'Professional data assessment, project planning, system integration'
                        },
                        'enterprise': {
                            'fields': 45,
                            'description': 'Complete data governance with full provenance and spatial geometries',
                            'serializer': 'DatasetEnhancedListSerializer',
                            'performance': 'Full metadata with spatial geometries for comprehensive analysis',
                            'use_case': 'Complete data governance, compliance, automated systems integration'
                        }
                    },
                    'available_formats': ['json', 'markdown', 'html']
                }, status=status.HTTP_200_OK)
                
        except FileNotFoundError:
            return Response({
                'error': 'API documentation not found'
            }, status=status.HTTP_404_NOT_FOUND)

class FieldReferenceView(APIView):
    """
    Detailed field reference by tier
    """
    
    def get(self, request, tier=None):
        """
        Return field reference for specific tier or all tiers
        """
        
        field_reference = {
            'free': {
                'tier_name': 'Free Tier',
                'serializer': 'DatasetMinimalSerializer',
                'field_count': 23,
                'categories': {
                    'core_information': [
                        'id', 'title', 'description', 'data_source', 'bbox',
                        'data_type', 'licensing', 'source_url', 'access_methods',
                        'formats_available'
                    ],
                    'quality_indicators': [
                        'quality_score', 'metadata_completeness_score', 'last_updated'
                    ],
                    'usage_metrics': [
                        'download_count', 'view_count'
                    ],
                    'technical_specs': [
                        'coordinate_system', 'resolution_meters', 'estimated_file_size'
                    ],
                    'licensing_details': [
                        'license_url', 'use_limitations'
                    ],
                    'classification': [
                        'keywords', 'topic_categories', 'feature_types'
                    ],
                    'status': [
                        'is_public', 'is_available'
                    ]
                }
            },
            'paid': {
                'tier_name': 'Paid Tier',
                'serializer': 'DatasetListSerializer',
                'field_count': 35,
                'includes_free_tier': True,
                'additional_categories': {
                    'advanced_quality_metrics': [
                        'accuracy_meters', 'processing_level', 'lineage_statement'
                    ],
                    'temporal_coverage': [
                        'temporal_start', 'temporal_end', 'update_frequency'
                    ],
                    'advanced_technical_specs': [
                        'scale_denominator', 'vector_type', 'platform', 'instruments'
                    ],
                    'thematic_classification': [
                        'themes', 'inspire_themes', 'semantic_tags'
                    ],
                    'contact_support': [
                        'contact_organisation', 'contact_email', 'contact_role'
                    ],
                    'computed_fields': [
                        'primary_access_method'
                    ],
                    'timestamps': [
                        'created_at', 'updated_at'
                    ]
                }
            },
            'enterprise': {
                'tier_name': 'Enterprise Tier',
                'serializer': 'DatasetEnhancedListSerializer',
                'field_count': 45,
                'includes_paid_tier': True,
                'additional_categories': {
                    'provenance_governance': [
                        'external_id', 'collection_id', 'harvest_status', 'purpose'
                    ],
                    'advanced_spatial': [
                        'geometry', 'spatial_representation_type'
                    ],
                    'quality_assurance': [
                        'other_constraints', 'access_constraints'
                    ],
                    'ogc_advanced_metadata': [
                        'ogc_metadata', 'ogc_service_url', 'ogc_layer_name', 'preview_wms_url', 'thumbnail_url'
                    ],
                    'computed_enterprise_fields': [
                        'spatial_precision', 'thematic_tags'
                    ]
                }
            }
        }
        
        if tier and tier in field_reference:
            return Response(field_reference[tier], status=status.HTTP_200_OK)
        elif tier:
            return Response({
                'error': f'Tier "{tier}" not found',
                'available_tiers': list(field_reference.keys())
            }, status=status.HTTP_404_NOT_FOUND)
        else:
            return Response(field_reference, status=status.HTTP_200_OK)

class TierComparisonView(APIView):
    """
    Compare different access tiers
    """
    
    def get(self, request):
        """
        Return tier comparison matrix
        """
        
        comparison = {
            'tier_comparison': {
                'features': {
                    'basic_dataset_info': {
                        'free': True,
                        'paid': True,
                        'enterprise': True
                    },
                    'quality_indicators': {
                        'free': 'Basic (quality_score, completeness)',
                        'paid': 'Advanced (accuracy, provenance)',
                        'enterprise': 'Complete (full quality assurance)'
                    },
                    'temporal_coverage': {
                        'free': 'Last updated only',
                        'paid': 'Full temporal range + frequency',
                        'enterprise': 'Full temporal range + frequency'
                    },
                    'spatial_data': {
                        'free': 'Bounding box only',
                        'paid': 'Bounding box + resolution',
                        'enterprise': 'Full geometry + precision analysis'
                    },
                    'technical_specifications': {
                        'free': 'Essential (coordinate system, file size)',
                        'paid': 'Advanced (scale, platform, instruments)',
                        'enterprise': 'Complete (all technical metadata)'
                    },
                    'contact_support': {
                        'free': False,
                        'paid': True,
                        'enterprise': True
                    },
                    'ogc_metadata': {
                        'free': False,
                        'paid': False,
                        'enterprise': True
                    },
                    'full_provenance': {
                        'free': False,
                        'paid': 'Partial (lineage statement)',
                        'enterprise': 'Complete (full governance chain)'
                    }
                },
                'performance': {
                    'free': {
                        'avg_response_time_ms': 100,
                        'fields_returned': 23,
                        'recommended_use': 'Discovery and evaluation'
                    },
                    'paid': {
                        'avg_response_time_ms': 200,
                        'fields_returned': 35,
                        'recommended_use': 'Professional planning and integration'
                    },
                    'enterprise': {
                        'avg_response_time_ms': 500,
                        'fields_returned': 45,
                        'recommended_use': 'Complete governance and automation'
                    }
                },
                'planned_limits': {
                    'free': {
                        'requests_per_hour': 100,
                        'requests_per_day': 1000,
                        'concurrent_requests': 2
                    },
                    'paid': {
                        'requests_per_hour': 1000,
                        'requests_per_day': 10000,
                        'concurrent_requests': 10
                    },
                    'enterprise': {
                        'requests_per_hour': 'unlimited',
                        'requests_per_day': 'unlimited',
                        'concurrent_requests': 50
                    }
                }
            }
        }
        
        return Response(comparison, status=status.HTTP_200_OK)

class AutocompleteDocumentationView(APIView):
    """
    API documentation specifically for autocomplete endpoints
    """
    
    def get(self, request, format=None):
        """
        Return autocomplete API documentation
        """
        documentation = {
            'title': 'Autocomplete API Documentation',
            'version': '1.0',
            'description': 'Location-based autocomplete suggestions for global geocoding',
            'endpoints': {
                '/api/search/autocomplete/': {
                    'method': 'GET',
                    'description': 'General autocomplete with titles, themes, and locations',
                    'parameters': {
                        'q': {
                            'type': 'string',
                            'required': True,
                            'description': 'Search query (minimum 2 characters)',
                            'example': 'london'
                        },
                        'limit': {
                            'type': 'integer',
                            'required': False,
                            'default': 15,
                            'max': 100,
                            'description': 'Maximum number of suggestions'
                        },
                        'type': {
                            'type': 'string',
                            'required': False,
                            'default': 'all',
                            'options': ['all', 'titles', 'themes', 'locations'],
                            'description': 'Type of suggestions to return'
                        },
                        'country_code': {
                            'type': 'string',
                            'required': False,
                            'format': 'ISO 3166-1 alpha-2',
                            'description': 'Country filter for location suggestions',
                            'example': 'GB'
                        }
                    },
                    'response': {
                        'suggestions': 'Array of suggestion objects',
                        'query': 'Original query string',
                        'suggestion_types': 'Count breakdown by type'
                    }
                },
                '/api/search/locations/autocomplete/': {
                    'method': 'GET',
                    'description': 'Location-only autocomplete with enhanced error handling',
                    'parameters': {
                        'q': {
                            'type': 'string',
                            'required': True,
                            'description': 'Location query (minimum 2 characters)',
                            'example': 'paris'
                        },
                        'limit': {
                            'type': 'integer',
                            'required': False,
                            'default': 10,
                            'max': 50,
                            'description': 'Maximum number of location suggestions'
                        },
                        'country_code': {
                            'type': 'string',
                            'required': False,
                            'format': 'ISO 3166-1 alpha-2',
                            'description': 'Country filter for suggestions',
                            'example': 'FR'
                        },
                        'bbox': {
                            'type': 'string',
                            'required': False,
                            'format': 'west,south,east,north',
                            'description': 'Bounding box filter (decimal degrees)',
                            'example': '-1.0,50.0,1.0,52.0'
                        }
                    },
                    'response': {
                        'location_suggestions': 'Array of location objects with coordinates',
                        'query': 'Original query string',
                        'country_context': 'Country filter applied or "global"',
                        'total_found': 'Number of suggestions returned',
                        'search_metadata': {
                            'has_multiple_countries': 'Boolean - results span multiple countries',
                            'provider_sources': 'Array of provider names used',
                            'confidence_range': 'Min/max confidence scores'
                        },
                        'error': 'Error object (if applicable) with rate limit handling'
                    },
                    'rate_limiting': {
                        'description': 'Explicit rate limit handling with retry_after headers',
                        'status_codes': {
                            '429': 'Rate limit exceeded - includes retry_after and rate_limit_source',
                            '503': 'Network/service unavailable',
                            '400': 'Invalid parameters (e.g., malformed bbox)'
                        }
                    }
                }
            },
            'common_response_fields': {
                'location_suggestion': {
                    'text': 'Display text for the suggestion',
                    'display_name': 'Formatted location name',
                    'type': 'Suggestion type (location, title, theme, etc.)',
                    'coordinates': 'GeoJSON format [longitude, latitude]',
                    'lat': 'Latitude (decimal degrees)',
                    'lon': 'Longitude (decimal degrees)',
                    'place_type': 'Geographic feature type',
                    'country_code': 'ISO 3166-1 alpha-2 country code',
                    'country_name': 'Full country name',
                    'admin_hierarchy': 'Administrative hierarchy object',
                    'confidence_score': 'Normalized confidence (0-1 range)',
                    'provider': 'Source provider (nominatim, opencage, local_gazetteer)'
                }
            },
            'error_handling': {
                'structured_errors': 'All endpoints return structured error objects',
                'rate_limits': 'Explicit rate limit detection with retry guidance',
                'provider_errors': 'Detailed provider-specific error information',
                'retryable_flags': 'Boolean indicators for retry suitability'
            }
        }
        
        return Response(documentation)
