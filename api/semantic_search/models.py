from django.db import models
from django.contrib.postgres.fields import ArrayField
from datasets.models import Dataset
import json


class DatasetEmbedding(models.Model):
    """
    Store vector embeddings for dataset metadata to enable semantic search
    """
    
    EMBEDDING_MODELS = [
        ('voyage-3-large', 'Voyage AI v3 Large (1024d)'),
        ('voyage-3-lite', 'Voyage AI v3 Lite (512d)'),
        ('text-embedding-3-large', 'OpenAI v3 Large (3072d)'),
        ('text-embedding-3-small', 'OpenAI v3 Small (1536d)'),
    ]
    
    EMBEDDING_TYPES = [
        ('full_metadata', 'Full Metadata Embedding'),
        ('thematic_only', 'Thematic Fields Only'),
        ('title_description', 'Title + Description'),
        ('contextual', 'Contextual Enhanced'),
    ]
    
    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name='embeddings')
    embedding_model = models.CharField(max_length=50, choices=EMBEDDING_MODELS, default='voyage-3-large')
    embedding_type = models.CharField(max_length=20, choices=EMBEDDING_TYPES, default='full_metadata')
    
    # Store the actual vector embedding
    embedding = ArrayField(models.FloatField())  # Variable size to support different models
    embedding_dimension = models.IntegerField()
    
    # Metadata about the embedding
    source_text = models.TextField(help_text="Original text that was embedded")
    source_text_hash = models.CharField(max_length=64, help_text="SHA256 hash of source text for change detection")
    
    # Performance and quality tracking
    embedding_quality_score = models.FloatField(null=True, blank=True, help_text="Quality score if available")
    processing_time_ms = models.IntegerField(null=True, blank=True, help_text="Time taken to generate embedding")
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'semantic_search_dataset_embedding'
        indexes = [
            models.Index(fields=['dataset', 'embedding_type']),
            models.Index(fields=['embedding_model', 'embedding_type']),
            models.Index(fields=['source_text_hash']),
            models.Index(fields=['created_at']),
        ]
        unique_together = ['dataset', 'embedding_type', 'embedding_model']
    
    def clean(self):
        """Validate embedding dimensions match expected model dimensions."""
        from django.core.exceptions import ValidationError
        
        if self.embedding and self.embedding_dimension:
            actual_dimension = len(self.embedding)
            
            # Check if embedding_dimension matches actual embedding length
            if actual_dimension != self.embedding_dimension:
                raise ValidationError(
                    f"Embedding dimension mismatch: expected {self.embedding_dimension}, "
                    f"got {actual_dimension}"
                )
            
            # Check if embedding dimension matches expected model dimensions
            expected_dimensions = self._get_expected_dimensions()
            if self.embedding_model in expected_dimensions:
                expected_dim = expected_dimensions[self.embedding_model]
                if actual_dimension != expected_dim:
                    raise ValidationError(
                        f"Embedding dimension mismatch for model {self.embedding_model}: "
                        f"expected {expected_dim}, got {actual_dimension}"
                    )
    
    def save(self, *args, **kwargs):
        """Override save to ensure validation and set embedding_dimension."""
        if self.embedding:
            self.embedding_dimension = len(self.embedding)
        
        # Run validation
        self.clean()
        
        super().save(*args, **kwargs)
    
    def _get_expected_dimensions(self):
        """Return expected dimensions for each embedding model."""
        return {
            'voyage-3-large': 1024,
            'voyage-3-lite': 512,
            'text-embedding-3-large': 3072,
            'text-embedding-3-small': 1536,
        }
    
    def __str__(self):
        return f"{self.dataset.title} - {self.embedding_type} ({self.embedding_model})"


class ThematicEnrichment(models.Model):
    """
    Store LLM-generated thematic enrichments for datasets
    """
    
    LLM_MODELS = [
        ('claude-3-5-sonnet', 'Claude 3.5 Sonnet'),
        ('claude-3-haiku', 'Claude 3 Haiku'),
        ('gpt-4o', 'GPT-4o'),
        ('gpt-4o-mini', 'GPT-4o Mini'),
    ]
    
    ENRICHMENT_TYPES = [
        ('themes_extraction', 'Themes Extraction'),
        ('semantic_tags', 'Semantic Tags Generation'),
        ('domain_mapping', 'Domain-Specific Mapping'),
        ('hierarchical_themes', 'Hierarchical Theme Relationships'),
        ('cross_domain_links', 'Cross-Domain Connections'),
    ]
    
    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name='enrichments')
    enrichment_type = models.CharField(max_length=25, choices=ENRICHMENT_TYPES)
    llm_model = models.CharField(max_length=20, choices=LLM_MODELS, default='claude-3-haiku')
    
    # Original metadata that was processed
    input_metadata = models.JSONField(help_text="Original metadata sent to LLM")
    input_hash = models.CharField(max_length=64, help_text="Hash of input for change detection")
    
    # LLM-generated enrichments
    extracted_themes = ArrayField(models.CharField(max_length=100), blank=True, default=list)
    semantic_tags = ArrayField(models.CharField(max_length=50), blank=True, default=list)
    domain_categories = ArrayField(models.CharField(max_length=100), blank=True, default=list)
    hierarchical_relationships = models.JSONField(default=dict, blank=True)
    confidence_scores = models.JSONField(default=dict, blank=True)
    
    # LLM response metadata
    llm_reasoning = models.TextField(blank=True, help_text="LLM explanation of its analysis")
    processing_tokens = models.IntegerField(null=True, blank=True)
    processing_cost_usd = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True)
    processing_time_ms = models.IntegerField(null=True, blank=True)
    
    # Quality control
    manual_review_status = models.CharField(max_length=20, choices=[
        ('pending', 'Pending Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('needs_revision', 'Needs Revision'),
    ], default='pending')
    manual_review_notes = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'semantic_search_thematic_enrichment'
        indexes = [
            models.Index(fields=['dataset', 'enrichment_type']),
            models.Index(fields=['llm_model', 'enrichment_type']),
            models.Index(fields=['manual_review_status']),
            models.Index(fields=['created_at']),
        ]
        unique_together = ['dataset', 'enrichment_type', 'llm_model']
    
    def __str__(self):
        return f"{self.dataset.title} - {self.enrichment_type} ({self.llm_model})"
    
    def apply_to_dataset(self):
        """Apply the enrichments back to the dataset model"""
        if self.manual_review_status != 'approved':
            return False
        
        # Update dataset with approved enrichments
        updates = {}
        
        if self.extracted_themes:
            # Merge with existing themes, avoiding duplicates
            existing_themes = set(self.dataset.themes or [])
            new_themes = set(self.extracted_themes)
            updates['themes'] = list(existing_themes.union(new_themes))
        
        if self.semantic_tags:
            existing_tags = set(self.dataset.semantic_tags or [])
            new_tags = set(self.semantic_tags)
            updates['semantic_tags'] = list(existing_tags.union(new_tags))
        
        if updates:
            for field, value in updates.items():
                setattr(self.dataset, field, value)
            self.dataset.save(update_fields=list(updates.keys()))
            return True
        
        return False


class SemanticSearchQuery(models.Model):
    """
    Track semantic search queries for analytics and improvement
    """
    
    QUERY_TYPES = [
        ('semantic', 'Semantic Vector Search'),
        ('hybrid', 'Hybrid (FTS + Semantic)'),
        ('thematic', 'Thematic Faceted Search'),
        ('geospatial_semantic', 'Geospatial + Semantic'),
    ]
    
    query_text = models.TextField()
    query_type = models.CharField(max_length=20, choices=QUERY_TYPES)
    
    # Query processing details
    processed_query = models.TextField(blank=True, help_text="LLM-processed/expanded query")
    extracted_themes = ArrayField(models.CharField(max_length=100), blank=True, default=list)
    extracted_locations = ArrayField(models.CharField(max_length=100), blank=True, default=list)
    semantic_expansion = ArrayField(models.CharField(max_length=100), blank=True, default=list)
    
    # Search execution details
    embedding_model = models.CharField(max_length=50, blank=True)
    search_parameters = models.JSONField(default=dict, blank=True)
    
    # Results and performance
    total_results = models.IntegerField(default=0)
    top_10_results = models.JSONField(default=list, blank=True, help_text="Top 10 dataset IDs and scores")
    execution_time_ms = models.IntegerField(null=True, blank=True)
    
    # User interaction tracking
    user_ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    clicked_results = ArrayField(models.IntegerField(), blank=True, default=list, help_text="Dataset IDs that were clicked")
    
    # Quality metrics
    user_satisfaction_rating = models.IntegerField(null=True, blank=True, help_text="1-5 rating if provided")
    user_feedback = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'semantic_search_query'
        indexes = [
            models.Index(fields=['query_type', 'created_at']),
            models.Index(fields=['total_results']),
            models.Index(fields=['execution_time_ms']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f"Query: {self.query_text[:50]}... ({self.query_type})"


class GeospatialThesaurus(models.Model):
    """
    Hierarchical thesaurus for geospatial and thematic terms
    """
    
    TERM_TYPES = [
        ('theme', 'Thematic Category'),
        ('feature', 'Feature Type'),
        ('domain', 'Domain Category'),
        ('spatial', 'Spatial Concept'),
        ('temporal', 'Temporal Concept'),
    ]
    
    term = models.CharField(max_length=100, unique=True)
    term_type = models.CharField(max_length=10, choices=TERM_TYPES)
    
    # Hierarchical relationships
    parent_term = models.ForeignKey('self', null=True, blank=True, on_delete=models.CASCADE, related_name='children')
    
    # Synonyms and related terms
    synonyms = ArrayField(models.CharField(max_length=100), blank=True, default=list)
    broader_terms = ArrayField(models.CharField(max_length=100), blank=True, default=list)
    narrower_terms = ArrayField(models.CharField(max_length=100), blank=True, default=list)
    related_terms = ArrayField(models.CharField(max_length=100), blank=True, default=list)
    
    # Standard vocabularies mapping
    inspire_theme = models.CharField(max_length=100, blank=True)
    iso_topic_category = models.CharField(max_length=50, blank=True)
    gcmd_keyword = models.CharField(max_length=200, blank=True)
    
    # Usage statistics
    usage_count = models.IntegerField(default=0)
    last_used = models.DateTimeField(null=True, blank=True)
    
    # Quality control
    is_approved = models.BooleanField(default=False)
    definition = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'semantic_search_geospatial_thesaurus'
        indexes = [
            models.Index(fields=['term_type', 'is_approved']),
            models.Index(fields=['parent_term']),
            models.Index(fields=['usage_count']),
        ]
    
    def __str__(self):
        return f"{self.term} ({self.term_type})"
    
    def get_all_related_terms(self):
        """Get all related terms including hierarchical and associative relationships"""
        related = set()
        
        # Add synonyms
        related.update(self.synonyms)
        
        # Add broader/narrower terms
        related.update(self.broader_terms)
        related.update(self.narrower_terms)
        
        # Add related terms
        related.update(self.related_terms)
        
        # Add children terms
        for child in self.children.all():
            related.add(child.term)
        
        # Add parent term
        if self.parent_term:
            related.add(self.parent_term.term)
        
        return list(related)
