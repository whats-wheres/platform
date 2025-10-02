"""
Semantic search API views for geospatial data discovery
"""
import time
import json
from typing import List, Dict, Any, Optional
from decimal import Decimal

from django.db import connection
from django.db.models import Q, Count, F
from django.contrib.gis.geos import GEOSGeometry
from django.core.paginator import Paginator
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from datasets.models import Dataset
from datasets.datasets_serializers import DatasetListSerializer
from .models import (
    DatasetEmbedding, 
    SemanticSearchQuery, 
    GeospatialThesaurus,
    ThematicEnrichment
)
from .services import LLMSemanticEnrichment, EmbeddingService

import logging
logger = logging.getLogger(__name__)


class SemanticSearchView(APIView):
    """
    Advanced semantic search combining vector similarity, keyword search, and geospatial filtering
    """
    
    def get(self, request):
        query = request.query_params.get('q', '').strip()
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        search_type = request.query_params.get('type', 'hybrid')  # semantic, keyword, hybrid
        
        start_time = time.time()
        
        if not query:
            return Response({
                'error': 'Query parameter "q" is required',
                'suggestions': self._get_popular_themes()
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Process query with LLM for better understanding
        processed_query = self._process_query_with_llm(query)
        
        # Perform search based on type
        if search_type == 'semantic':
            results = self._semantic_search(query, processed_query)
        elif search_type == 'keyword':
            results = self._keyword_search(query, processed_query)
        else:  # hybrid
            results = self._hybrid_search(query, processed_query)
        
        # Apply additional filters
        results = self._apply_filters(results, request)
        
        # Get facets
        facets = self._get_facets(results)
        
        # Paginate
        paginator = Paginator(results, page_size)
        datasets_page = paginator.get_page(page)
        
        # Serialize results
        serializer = DatasetListSerializer(datasets_page, many=True)
        
        execution_time = int((time.time() - start_time) * 1000)
        
        # Log search query
        self._log_search_query(
            query, search_type, processed_query, 
            paginator.count, execution_time, request
        )
        
        return Response({
            'results': serializer.data,
            'pagination': {
                'current_page': page,
                'total_pages': paginator.num_pages,
                'total_results': paginator.count,
                'page_size': page_size,
                'has_next': datasets_page.has_next(),
                'has_previous': datasets_page.has_previous()
            },
            'facets': facets,
            'query_analysis': {
                'original_query': query,
                'processed_query': processed_query.get('expanded_query', query),
                'extracted_themes': processed_query.get('themes', []),
                'extracted_locations': processed_query.get('locations', []),
                'search_type': search_type,
                'execution_time_ms': execution_time
            }
        })
    
    def _process_query_with_llm(self, query: str) -> Dict[str, Any]:
        """Process user query with LLM to extract themes, locations, and expand search terms"""
        
        try:
            # Quick check for cached/common queries
            if len(query) < 3:
                return {'expanded_query': query, 'themes': [], 'locations': []}
            
            llm_service = LLMSemanticEnrichment(model='claude-3-haiku')  # Fast model for query processing
            
            prompt = f"""
Analyze this geospatial data search query and help improve discovery:

Query: "{query}"

Your task:
1. Extract THEMES/TOPICS the user is looking for (e.g., "buildings", "transport", "climate")
2. Extract LOCATIONS mentioned (e.g., "London", "UK", "Northwest")  
3. Suggest related/synonymous terms that might help find relevant datasets
4. Expand abbreviations or technical terms
5. Consider what a user with this query intent would want to find

Respond in JSON format:
{{
  "themes": ["theme1", "theme2", ...],
  "locations": ["location1", "location2", ...],
  "related_terms": ["term1", "term2", ...],
  "expanded_query": "enhanced version of the query",
  "query_intent": "brief description of what user is looking for"
}}

Focus on improving discoverability while staying true to user intent.
"""

            response = llm_service._call_llm(prompt)
            if response and response.get('content'):
                parsed = llm_service._parse_llm_response(response['content'], 'query_analysis')
                return parsed
                
        except Exception as e:
            logger.warning(f"Query processing with LLM failed: {e}")
        
        # Fallback to simple processing
        return {
            'expanded_query': query,
            'themes': [],
            'locations': [],
            'related_terms': []
        }
    
    def _semantic_search(self, query: str, processed_query: Dict[str, Any]) -> List[Dataset]:
        """Perform semantic vector search"""
        
        try:
            # Generate query embedding
            embedding_service = EmbeddingService()
            query_vector = embedding_service._generate_embedding(
                processed_query.get('expanded_query', query)
            )
            
            if not query_vector:
                logger.warning("Failed to generate query embedding, falling back to keyword search")
                return self._keyword_search(query, processed_query)
            
            # Perform vector similarity search using pgvector
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        d.id,
                        e.embedding <=> %s::vector as similarity_score
                    FROM datasets_dataset d
                    JOIN semantic_search_dataset_embedding e ON d.id = e.dataset_id
                    WHERE d.is_public = true 
                    AND d.is_available = true
                    AND e.embedding_type = 'full_metadata'
                    ORDER BY similarity_score ASC
                    LIMIT 1000
                """, [query_vector])
                
                results = cursor.fetchall()
            
            # Get dataset objects with similarity scores
            dataset_ids = [row[0] for row in results]
            datasets = Dataset.objects.filter(id__in=dataset_ids).select_related('data_source')
            
            # Sort by similarity score (maintain order from vector search)
            dataset_dict = {d.id: d for d in datasets}
            ordered_datasets = [dataset_dict[dataset_id] for dataset_id in dataset_ids if dataset_id in dataset_dict]
            
            return ordered_datasets
            
        except Exception as e:
            logger.error(f"Semantic search failed: {e}")
            return self._keyword_search(query, processed_query)
    
    def _keyword_search(self, query: str, processed_query: Dict[str, Any]) -> List[Dataset]:
        """Enhanced keyword search across all metadata fields"""
        
        queryset = Dataset.objects.filter(is_public=True, is_available=True).select_related('data_source')
        
        # Expand search terms
        search_terms = [query.strip()]
        search_terms.extend(processed_query.get('related_terms', []))
        search_terms.extend(processed_query.get('themes', []))
        
        # Remove duplicates
        search_terms = list(set(term.lower().strip() for term in search_terms if term.strip()))
        
        for term in search_terms[:10]:  # Limit to prevent overly complex queries
            search_q = (
                Q(title__icontains=term) |
                Q(description__icontains=term) |
                Q(keywords__icontains=term) |
                Q(themes__icontains=term) |
                Q(feature_types__icontains=term) |
                Q(topic_categories__icontains=term) |
                Q(inspire_themes__icontains=term) |
                Q(semantic_tags__icontains=term) |
                Q(lineage_statement__icontains=term) |
                Q(purpose__icontains=term) |
                Q(contact_organisation__icontains=term) |
                Q(platform__icontains=term) |
                Q(instruments__icontains=term)
            )
            queryset = queryset.filter(search_q)
        
        return list(queryset.order_by('-view_count', '-download_count', 'title'))
    
    def _hybrid_search(self, query: str, processed_query: Dict[str, Any]) -> List[Dataset]:
        """Combine semantic and keyword search with intelligent ranking"""
        
        # Get results from both approaches
        semantic_results = self._semantic_search(query, processed_query)
        keyword_results = self._keyword_search(query, processed_query)
        
        # Create combined ranking
        semantic_scores = {dataset.id: 1.0 - (i / len(semantic_results)) for i, dataset in enumerate(semantic_results)}
        keyword_scores = {dataset.id: 1.0 - (i / len(keyword_results)) for i, dataset in enumerate(keyword_results)}
        
        # Combine all unique datasets
        all_datasets = {}
        for dataset in semantic_results + keyword_results:
            if dataset.id not in all_datasets:
                all_datasets[dataset.id] = dataset
        
        # Calculate hybrid scores
        hybrid_scores = []
        for dataset_id, dataset in all_datasets.items():
            semantic_score = semantic_scores.get(dataset_id, 0) * 0.7  # 70% weight for semantic
            keyword_score = keyword_scores.get(dataset_id, 0) * 0.3   # 30% weight for keyword
            
            # Boost score if found in both results
            boost = 0.2 if dataset_id in semantic_scores and dataset_id in keyword_scores else 0
            
            # Additional boost for high-quality datasets
            quality_boost = (dataset.quality_score or 0) / 100 * 0.1 if dataset.quality_score else 0
            
            total_score = semantic_score + keyword_score + boost + quality_boost
            hybrid_scores.append((total_score, dataset))
        
        # Sort by hybrid score and return datasets
        hybrid_scores.sort(key=lambda x: x[0], reverse=True)
        return [dataset for score, dataset in hybrid_scores]
    
    def _apply_filters(self, queryset, request):
        """Apply additional filters to search results"""
        
        # Convert list back to queryset if needed
        if isinstance(queryset, list):
            dataset_ids = [d.id for d in queryset]
            queryset = Dataset.objects.filter(id__in=dataset_ids).select_related('data_source')
            
            # Preserve order
            id_to_dataset = {d.id: d for d in queryset}
            ordered_datasets = [id_to_dataset[dataset_id] for dataset_id in dataset_ids if dataset_id in id_to_dataset]
            queryset = ordered_datasets
        
        # Apply standard filters (spatial, temporal, etc.)
        # This would be similar to the existing _apply_filters method
        return queryset
    
    def _get_facets(self, queryset):
        """Generate facets for search results"""
        
        if isinstance(queryset, list):
            dataset_ids = [d.id for d in queryset]
            queryset = Dataset.objects.filter(id__in=dataset_ids)
        
        # Use existing faceting logic
        from search.search_views import SearchView
        search_view = SearchView()
        return search_view._get_facets(queryset)
    
    def _get_popular_themes(self) -> List[Dict[str, Any]]:
        """Get popular themes for suggestions when no query provided"""
        
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT unnest(themes) as theme, COUNT(*) as freq
                FROM datasets_dataset 
                WHERE is_public = true AND is_available = true
                AND themes IS NOT NULL AND themes != '{}'
                GROUP BY theme
                ORDER BY freq DESC
                LIMIT 20
            """)
            
            return [{'theme': row[0], 'frequency': row[1]} for row in cursor.fetchall()]
    
    def _log_search_query(self, query: str, search_type: str, processed_query: Dict, 
                         total_results: int, execution_time: int, request):
        """Log search query for analytics"""
        
        try:
            SemanticSearchQuery.objects.create(
                query_text=query,
                query_type=search_type,
                processed_query=json.dumps(processed_query),
                extracted_themes=processed_query.get('themes', []),
                extracted_locations=processed_query.get('locations', []),
                semantic_expansion=processed_query.get('related_terms', []),
                total_results=total_results,
                execution_time_ms=execution_time,
                user_ip=self._get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', '')[:500]
            )
        except Exception as e:
            logger.warning(f"Failed to log search query: {e}")
    
    def _get_client_ip(self, request):
        """Get client IP address"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
