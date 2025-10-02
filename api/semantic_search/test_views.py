"""
Simple test views for semantic search deployment
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from datasets.models import Dataset


class SimpleSemanticSearchView(APIView):
    """
    Simple semantic search endpoint for testing deployment
    """
    
    def get(self, request):
        query = request.query_params.get('q', '').strip()
        
        if not query:
            return Response({
                'error': 'Query parameter "q" is required',
                'example': '/api/semantic/test-search/?q=buildings'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Simple search across thematic fields (our core enhancement)
        datasets = Dataset.objects.filter(
            is_public=True,
            is_available=True
        )
        
        # Enhanced search that includes thematic fields
        search_results = datasets.filter(
            # Basic fields
            title__icontains=query
        ) | datasets.filter(
            description__icontains=query
        ) | datasets.filter(
            keywords__icontains=query
        ) | datasets.filter(
            # New thematic fields - this is our key enhancement!
            themes__icontains=query
        ) | datasets.filter(
            feature_types__icontains=query
        ) | datasets.filter(
            topic_categories__icontains=query
        ) | datasets.filter(
            inspire_themes__icontains=query
        )
        
        # Count total for both old and new approaches
        basic_count = datasets.filter(
            title__icontains=query
        ).union(
            datasets.filter(description__icontains=query),
            datasets.filter(keywords__icontains=query)
        ).count()
        
        enhanced_count = search_results.distinct().count()
        
        # Get some sample results
        sample_results = []
        for dataset in search_results.distinct()[:5]:
            sample_results.append({
                'id': dataset.id,
                'title': dataset.title,
                'description': dataset.description[:200] + "..." if len(dataset.description) > 200 else dataset.description,
                'themes': dataset.themes or [],
                'feature_types': dataset.feature_types or [],
                'matched_thematic_fields': self._find_matches(query, dataset)
            })
        
        return Response({
            'query': query,
            'basic_search_count': basic_count,
            'enhanced_search_count': enhanced_count,
            'improvement_factor': round(enhanced_count / max(basic_count, 1), 2),
            'sample_results': sample_results,
            'message': f'Enhanced search found {enhanced_count - basic_count} additional datasets through thematic fields!'
        })
    
    def _find_matches(self, query, dataset):
        """Find which thematic fields matched the query"""
        matches = []
        query_lower = query.lower()
        
        if dataset.themes and any(query_lower in theme.lower() for theme in dataset.themes):
            matches.append('themes')
        if dataset.feature_types and any(query_lower in ft.lower() for ft in dataset.feature_types):
            matches.append('feature_types') 
        if dataset.topic_categories and any(query_lower in tc.lower() for tc in dataset.topic_categories):
            matches.append('topic_categories')
        if dataset.inspire_themes and any(query_lower in it.lower() for it in dataset.inspire_themes):
            matches.append('inspire_themes')
            
        return matches