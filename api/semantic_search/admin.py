"""
Django admin configuration for semantic search models
"""
from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
from .models import (
    DatasetEmbedding,
    ThematicEnrichment, 
    SemanticSearchQuery,
    GeospatialThesaurus
)


@admin.register(DatasetEmbedding)
class DatasetEmbeddingAdmin(admin.ModelAdmin):
    list_display = [
        'dataset_title', 'embedding_model', 'embedding_type', 
        'embedding_dimension', 'processing_time_ms', 'created_at'
    ]
    list_filter = [
        'embedding_model', 'embedding_type', 'created_at'
    ]
    search_fields = ['dataset__title', 'source_text']
    readonly_fields = [
        'source_text_hash', 'embedding_dimension', 'processing_time_ms', 
        'created_at', 'updated_at'
    ]
    
    def dataset_title(self, obj):
        return obj.dataset.title[:50] + "..." if len(obj.dataset.title) > 50 else obj.dataset.title
    dataset_title.short_description = 'Dataset'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('dataset')


@admin.register(ThematicEnrichment)
class ThematicEnrichmentAdmin(admin.ModelAdmin):
    list_display = [
        'dataset_title', 'enrichment_type', 'llm_model', 
        'manual_review_status', 'processing_time_ms', 'created_at'
    ]
    list_filter = [
        'enrichment_type', 'llm_model', 'manual_review_status', 'created_at'
    ]
    search_fields = ['dataset__title', 'extracted_themes', 'semantic_tags']
    readonly_fields = [
        'input_hash', 'processing_tokens', 'processing_cost_usd', 
        'processing_time_ms', 'created_at', 'updated_at'
    ]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('dataset', 'enrichment_type', 'llm_model')
        }),
        ('Extracted Content', {
            'fields': ('extracted_themes', 'semantic_tags', 'domain_categories'),
            'classes': ('wide',)
        }),
        ('Advanced Content', {
            'fields': ('hierarchical_relationships', 'confidence_scores'),
            'classes': ('collapse',)
        }),
        ('LLM Response', {
            'fields': ('llm_reasoning',),
            'classes': ('collapse',)
        }),
        ('Review', {
            'fields': ('manual_review_status', 'manual_review_notes'),
            'classes': ('wide',)
        }),
        ('Metadata', {
            'fields': (
                'processing_tokens', 'processing_cost_usd', 'processing_time_ms',
                'input_hash', 'created_at', 'updated_at'
            ),
            'classes': ('collapse',)
        })
    )
    
    actions = ['approve_enrichments', 'reject_enrichments', 'apply_to_datasets']
    
    def dataset_title(self, obj):
        return obj.dataset.title[:50] + "..." if len(obj.dataset.title) > 50 else obj.dataset.title
    dataset_title.short_description = 'Dataset'
    
    def approve_enrichments(self, request, queryset):
        updated = queryset.filter(manual_review_status='pending').update(
            manual_review_status='approved'
        )
        self.message_user(request, f'{updated} enrichments approved.')
    approve_enrichments.short_description = 'Approve selected enrichments'
    
    def reject_enrichments(self, request, queryset):
        updated = queryset.filter(manual_review_status='pending').update(
            manual_review_status='rejected'
        )
        self.message_user(request, f'{updated} enrichments rejected.')
    reject_enrichments.short_description = 'Reject selected enrichments'
    
    def apply_to_datasets(self, request, queryset):
        applied_count = 0
        for enrichment in queryset.filter(manual_review_status='approved'):
            if enrichment.apply_to_dataset():
                applied_count += 1
        
        self.message_user(request, f'{applied_count} enrichments applied to datasets.')
    apply_to_datasets.short_description = 'Apply approved enrichments to datasets'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('dataset')


@admin.register(SemanticSearchQuery)
class SemanticSearchQueryAdmin(admin.ModelAdmin):
    list_display = [
        'query_text_truncated', 'query_type', 'total_results', 
        'execution_time_ms', 'user_satisfaction_rating', 'created_at'
    ]
    list_filter = [
        'query_type', 'total_results', 'user_satisfaction_rating', 'created_at'
    ]
    search_fields = ['query_text', 'extracted_themes', 'extracted_locations']
    readonly_fields = [
        'processed_query', 'search_parameters', 'top_10_results',
        'user_ip', 'user_agent', 'clicked_results', 'created_at'
    ]
    
    fieldsets = (
        ('Query Information', {
            'fields': ('query_text', 'query_type', 'processed_query')
        }),
        ('Extracted Data', {
            'fields': ('extracted_themes', 'extracted_locations', 'semantic_expansion'),
            'classes': ('wide',)
        }),
        ('Results', {
            'fields': ('total_results', 'execution_time_ms', 'top_10_results'),
            'classes': ('collapse',)
        }),
        ('User Interaction', {
            'fields': (
                'clicked_results', 'user_satisfaction_rating', 'user_feedback'
            ),
            'classes': ('collapse',)
        }),
        ('Technical Details', {
            'fields': ('search_parameters', 'user_ip', 'user_agent', 'created_at'),
            'classes': ('collapse',)
        })
    )
    
    def query_text_truncated(self, obj):
        return obj.query_text[:50] + "..." if len(obj.query_text) > 50 else obj.query_text
    query_text_truncated.short_description = 'Query'
    
    def has_add_permission(self, request):
        return False  # These are created automatically
    
    def has_change_permission(self, request, obj=None):
        return False  # These are read-only logs


@admin.register(GeospatialThesaurus)
class GeospatialThesaurusAdmin(admin.ModelAdmin):
    list_display = [
        'term', 'term_type', 'parent_term', 'usage_count', 
        'is_approved', 'last_used'
    ]
    list_filter = [
        'term_type', 'is_approved', 'last_used'
    ]
    search_fields = ['term', 'synonyms', 'definition']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('term', 'term_type', 'parent_term', 'definition')
        }),
        ('Relationships', {
            'fields': ('synonyms', 'broader_terms', 'narrower_terms', 'related_terms'),
            'classes': ('wide',)
        }),
        ('Standard Vocabularies', {
            'fields': ('inspire_theme', 'iso_topic_category', 'gcmd_keyword'),
            'classes': ('collapse',)
        }),
        ('Usage Statistics', {
            'fields': ('usage_count', 'last_used'),
            'classes': ('collapse',)
        }),
        ('Quality Control', {
            'fields': ('is_approved',)
        })
    )
    
    actions = ['approve_terms', 'increment_usage']
    
    def approve_terms(self, request, queryset):
        updated = queryset.update(is_approved=True)
        self.message_user(request, f'{updated} terms approved.')
    approve_terms.short_description = 'Approve selected terms'
    
    def increment_usage(self, request, queryset):
        from django.utils import timezone
        for term in queryset:
            term.usage_count += 1
            term.last_used = timezone.now()
            term.save(update_fields=['usage_count', 'last_used'])
        
        self.message_user(request, f'Usage incremented for {queryset.count()} terms.')
    increment_usage.short_description = 'Increment usage count'
