"""
Management command to generate embeddings for datasets
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from datasets.models import Dataset
from semantic_search.services import EmbeddingService
from semantic_search.models import DatasetEmbedding
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Generate vector embeddings for dataset metadata'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dataset-ids',
            nargs='+',
            type=int,
            help='Specific dataset IDs to process'
        )
        parser.add_argument(
            '--data-source',
            type=str,
            help='Process datasets from specific data source'
        )
        parser.add_argument(
            '--embedding-types',
            nargs='+',
            choices=['full_metadata', 'thematic_only', 'title_description', 'contextual'],
            default=['full_metadata'],
            help='Types of embeddings to generate'
        )
        parser.add_argument(
            '--model',
            type=str,
            default='voyage-3-large',
            choices=['voyage-3-large', 'voyage-3-lite', 'text-embedding-3-large', 'text-embedding-3-small'],
            help='Embedding model to use'
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=20,
            help='Number of datasets to process in each batch'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be processed without making changes'
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force re-generation even if embeddings exist'
        )

    def handle(self, *args, **options):
        # Get datasets to process
        queryset = Dataset.objects.filter(is_public=True, is_available=True)
        
        if options['dataset_ids']:
            queryset = queryset.filter(id__in=options['dataset_ids'])
            
        if options['data_source']:
            queryset = queryset.filter(data_source__name__icontains=options['data_source'])
        
        if not options['force']:
            # Exclude datasets that already have all requested embeddings
            for embedding_type in options['embedding_types']:
                queryset = queryset.exclude(
                    embeddings__embedding_type=embedding_type,
                    embeddings__embedding_model=options['model']
                )
        
        datasets = list(queryset.select_related('data_source'))
        
        if not datasets:
            self.stdout.write(
                self.style.WARNING('No datasets found matching criteria')
            )
            return
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Found {len(datasets)} datasets to process with {len(options["embedding_types"])} embedding types'
            )
        )
        
        if options['dry_run']:
            self.stdout.write(self.style.WARNING('DRY RUN - No changes will be made'))
            for dataset in datasets[:10]:  # Show first 10
                self.stdout.write(f'  - Would generate embeddings for: {dataset.title} (ID: {dataset.id})')
            if len(datasets) > 10:
                self.stdout.write(f'  ... and {len(datasets) - 10} more datasets')
            return
        
        # Initialize embedding service
        try:
            embedding_service = EmbeddingService(model=options['model'])
        except Exception as e:
            raise CommandError(f'Failed to initialize embedding service: {e}')
        
        # Process datasets in batches
        batch_size = options['batch_size']
        total_processed = 0
        total_embeddings = 0
        
        for i in range(0, len(datasets), batch_size):
            batch = datasets[i:i + batch_size]
            
            self.stdout.write(f'Processing batch {i//batch_size + 1}/{(len(datasets) + batch_size - 1)//batch_size}...')
            
            for dataset in batch:
                dataset_embeddings = 0
                
                try:
                    with transaction.atomic():
                        for embedding_type in options['embedding_types']:
                            embedding = embedding_service.generate_dataset_embedding(
                                dataset, 
                                embedding_type
                            )
                            
                            if embedding:
                                dataset_embeddings += 1
                                total_embeddings += 1
                        
                        if dataset_embeddings > 0:
                            self.stdout.write(
                                self.style.SUCCESS(
                                    f'  ✓ Generated {dataset_embeddings} embeddings for: {dataset.title}'
                                )
                            )
                        else:
                            self.stdout.write(
                                self.style.WARNING(f'  ⚠ No embeddings generated for: {dataset.title}')
                            )
                        
                        total_processed += 1
                        
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'  ✗ Error processing {dataset.title}: {e}')
                    )
                    logger.error(f'Error generating embeddings for dataset {dataset.id}: {e}', exc_info=True)
                    continue
        
        self.stdout.write(
            self.style.SUCCESS(
                f'\nCompleted! Processed {total_processed} datasets, '
                f'generated {total_embeddings} embeddings'
            )
        )
        
        # Show summary statistics
        embedding_stats = DatasetEmbedding.objects.values(
            'embedding_model', 'embedding_type'
        ).distinct().count()
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Total embeddings in database: {DatasetEmbedding.objects.count()}'
            )
        )