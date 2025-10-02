"""
Celery tasks for semantic search background processing
"""
from celery import shared_task
from django.utils import timezone
from django.db import models
from datasets.models import Dataset
from .services import LLMSemanticEnrichment, EmbeddingService
from .models import ThematicEnrichment, DatasetEmbedding
import logging

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def enrich_dataset_metadata_task(self, dataset_id, enrichment_types=None, llm_model='claude-3-haiku'):
    """
    Background task to enrich a single dataset with LLM-generated metadata
    """
    try:
        dataset = Dataset.objects.get(id=dataset_id)
        
        if enrichment_types is None:
            enrichment_types = ['themes_extraction', 'semantic_tags', 'domain_mapping']
        
        enrichment_service = LLMSemanticEnrichment(model=llm_model)
        enrichments = enrichment_service.enrich_dataset_metadata(dataset, enrichment_types)
        
        result = {
            'dataset_id': dataset_id,
            'dataset_title': dataset.title,
            'enrichments_created': len(enrichments),
            'enrichment_types': list(enrichments.keys()),
            'status': 'success'
        }
        
        logger.info(f"Successfully enriched dataset {dataset_id} with {len(enrichments)} enrichments")
        return result
        
    except Dataset.DoesNotExist:
        logger.error(f"Dataset {dataset_id} not found")
        return {'status': 'error', 'message': f'Dataset {dataset_id} not found'}
    
    except Exception as e:
        logger.error(f"Error enriching dataset {dataset_id}: {e}")
        
        # Retry with exponential backoff
        if self.request.retries < self.max_retries:
            raise self.retry(countdown=60 * (2 ** self.request.retries))
        
        return {'status': 'error', 'message': str(e)}


@shared_task(bind=True, max_retries=3)
def generate_dataset_embedding_task(self, dataset_id, embedding_types=None, embedding_model='voyage-3-large'):
    """
    Background task to generate embeddings for a single dataset
    """
    try:
        dataset = Dataset.objects.get(id=dataset_id)
        
        if embedding_types is None:
            embedding_types = ['full_metadata', 'thematic_only']
        
        embedding_service = EmbeddingService(model=embedding_model)
        
        embeddings_created = 0
        for embedding_type in embedding_types:
            embedding = embedding_service.generate_dataset_embedding(dataset, embedding_type)
            if embedding:
                embeddings_created += 1
        
        result = {
            'dataset_id': dataset_id,
            'dataset_title': dataset.title,
            'embeddings_created': embeddings_created,
            'embedding_types': embedding_types,
            'status': 'success'
        }
        
        logger.info(f"Successfully generated {embeddings_created} embeddings for dataset {dataset_id}")
        return result
        
    except Dataset.DoesNotExist:
        logger.error(f"Dataset {dataset_id} not found")
        return {'status': 'error', 'message': f'Dataset {dataset_id} not found'}
    
    except Exception as e:
        logger.error(f"Error generating embeddings for dataset {dataset_id}: {e}")
        
        # Retry with exponential backoff
        if self.request.retries < self.max_retries:
            raise self.retry(countdown=60 * (2 ** self.request.retries))
        
        return {'status': 'error', 'message': str(e)}


@shared_task
def batch_enrich_datasets(dataset_ids, enrichment_types=None, llm_model='claude-3-haiku'):
    """
    Batch process multiple datasets for enrichment
    """
    if enrichment_types is None:
        enrichment_types = ['themes_extraction', 'semantic_tags', 'domain_mapping']
    
    # Queue individual tasks
    task_results = []
    for dataset_id in dataset_ids:
        task = enrich_dataset_metadata_task.delay(dataset_id, enrichment_types, llm_model)
        task_results.append({
            'dataset_id': dataset_id,
            'task_id': task.id
        })
    
    logger.info(f"Queued {len(dataset_ids)} datasets for enrichment")
    return {
        'status': 'queued',
        'total_datasets': len(dataset_ids),
        'tasks': task_results
    }


@shared_task
def batch_generate_embeddings(dataset_ids, embedding_types=None, embedding_model='voyage-3-large'):
    """
    Batch process multiple datasets for embedding generation
    """
    if embedding_types is None:
        embedding_types = ['full_metadata', 'thematic_only']
    
    # Queue individual tasks
    task_results = []
    for dataset_id in dataset_ids:
        task = generate_dataset_embedding_task.delay(dataset_id, embedding_types, embedding_model)
        task_results.append({
            'dataset_id': dataset_id,
            'task_id': task.id
        })
    
    logger.info(f"Queued {len(dataset_ids)} datasets for embedding generation")
    return {
        'status': 'queued',
        'total_datasets': len(dataset_ids),
        'tasks': task_results
    }


@shared_task
def process_new_dataset(dataset_id):
    """
    Complete processing pipeline for newly harvested datasets
    """
    try:
        dataset = Dataset.objects.get(id=dataset_id)
        
        # First, enrich with LLM
        enrich_task = enrich_dataset_metadata_task.delay(
            dataset_id, 
            ['themes_extraction', 'semantic_tags'], 
            'claude-3-haiku'
        )
        
        # Then generate embeddings (can run in parallel with enrichment)
        embedding_task = generate_dataset_embedding_task.delay(
            dataset_id,
            ['full_metadata'],
            'voyage-3-large'
        )
        
        logger.info(f"Started complete processing for new dataset {dataset_id}")
        
        return {
            'status': 'processing',
            'dataset_id': dataset_id,
            'enrich_task_id': enrich_task.id,
            'embedding_task_id': embedding_task.id
        }
        
    except Dataset.DoesNotExist:
        logger.error(f"Dataset {dataset_id} not found for processing")
        return {'status': 'error', 'message': f'Dataset {dataset_id} not found'}


@shared_task
def cleanup_old_enrichments():
    """
    Periodic task to clean up old rejected enrichments and update statistics
    """
    from datetime import timedelta
    
    cutoff_date = timezone.now() - timedelta(days=30)
    
    # Delete old rejected enrichments
    deleted_enrichments = ThematicEnrichment.objects.filter(
        manual_review_status='rejected',
        created_at__lt=cutoff_date
    ).delete()
    
    # Update usage statistics for approved enrichments
    approved_count = ThematicEnrichment.objects.filter(
        manual_review_status='approved'
    ).count()
    
    logger.info(f"Cleanup completed: Deleted {deleted_enrichments[0]} old enrichments, {approved_count} approved enrichments remain")
    
    return {
        'status': 'completed',
        'deleted_enrichments': deleted_enrichments[0],
        'approved_enrichments': approved_count
    }


@shared_task
def update_embedding_indexes():
    """
    Periodic task to update pgvector indexes for optimal performance
    """
    from django.db import connection
    
    try:
        with connection.cursor() as cursor:
            # Update statistics for better query planning
            cursor.execute("ANALYZE semantic_search_dataset_embedding;")
            
            # Check if we need to rebuild indexes (simplified check)
            cursor.execute("""
                SELECT COUNT(*) 
                FROM semantic_search_dataset_embedding 
                WHERE created_at > NOW() - INTERVAL '1 hour'
            """)
            
            recent_embeddings = cursor.fetchone()[0]
            
            logger.info(f"Index maintenance completed. {recent_embeddings} embeddings added in last hour")
            
            return {
                'status': 'completed',
                'recent_embeddings': recent_embeddings
            }
            
    except Exception as e:
        logger.error(f"Error updating embedding indexes: {e}")
        return {'status': 'error', 'message': str(e)}


@shared_task
def generate_search_analytics():
    """
    Generate analytics from search queries for improving the system
    """
    from .models import SemanticSearchQuery
    from collections import Counter
    
    # Get queries from last 24 hours
    since = timezone.now() - timezone.timedelta(hours=24)
    recent_queries = SemanticSearchQuery.objects.filter(created_at__gte=since)
    
    # Analyze query patterns
    query_types = Counter(recent_queries.values_list('query_type', flat=True))
    
    # Analyze common themes
    all_themes = []
    for query in recent_queries:
        all_themes.extend(query.extracted_themes or [])
    common_themes = Counter(all_themes).most_common(10)
    
    # Analyze performance
    avg_execution_time = recent_queries.aggregate(
        avg_time=models.Avg('execution_time_ms')
    )['avg_time'] or 0
    
    # Analyze result counts
    avg_results = recent_queries.aggregate(
        avg_results=models.Avg('total_results')
    )['avg_results'] or 0
    
    analytics = {
        'period': '24_hours',
        'total_queries': recent_queries.count(),
        'query_types': dict(query_types),
        'common_themes': common_themes,
        'avg_execution_time_ms': round(avg_execution_time, 2),
        'avg_results_per_query': round(avg_results, 2),
        'generated_at': timezone.now().isoformat()
    }
    
    logger.info(f"Generated search analytics: {recent_queries.count()} queries processed")
    
    return analytics


# Periodic task schedules (configure in Django settings or Celery beat)
@shared_task
def refresh_dataset_statistics_cache():
    """
    Weekly task to refresh dataset statistics cache
    """
    from django.core.management import call_command
    from io import StringIO
    
    try:
        # Capture command output
        out = StringIO()
        call_command('refresh_statistics', verbose=True, stdout=out)
        
        output = out.getvalue()
        logger.info(f"Statistics cache refreshed via Celery task: {output}")
        
        return {
            'status': 'completed',
            'message': 'Statistics cache refreshed successfully',
            'output': output.strip()
        }
        
    except Exception as e:
        logger.error(f"Failed to refresh statistics cache via Celery: {e}")
        return {
            'status': 'error',
            'message': f'Failed to refresh statistics cache: {e}'
        }


@shared_task
def daily_maintenance():
    """
    Daily maintenance tasks
    """
    cleanup_old_enrichments.delay()
    update_embedding_indexes.delay()
    generate_search_analytics.delay()
    
    return {'status': 'scheduled', 'tasks': ['cleanup', 'indexes', 'analytics']}


@shared_task
def weekly_maintenance():
    """
    Weekly maintenance tasks (run every Sunday)
    """
    refresh_dataset_statistics_cache.delay()
    
    return {'status': 'scheduled', 'tasks': ['statistics_cache_refresh']}