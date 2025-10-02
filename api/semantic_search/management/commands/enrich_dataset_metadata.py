"""
Management command to enrich dataset metadata using LLMs
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from datasets.models import Dataset
from semantic_search.services import LLMSemanticEnrichment
from semantic_search.models import ThematicEnrichment
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Enrich dataset metadata using LLM-based semantic analysis'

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
            '--enrichment-types',
            nargs='+',
            choices=['themes_extraction', 'semantic_tags', 'domain_mapping', 'hierarchical_themes', 'cross_domain_links'],
            default=['themes_extraction', 'semantic_tags', 'domain_mapping'],
            help='Types of enrichment to perform'
        )
        parser.add_argument(
            '--model',
            type=str,
            default='claude-3-haiku',
            choices=['claude-3-5-sonnet', 'claude-3-haiku', 'gpt-4o', 'gpt-4o-mini'],
            help='LLM model to use'
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=10,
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
            help='Force re-processing even if enrichments exist'
        )
        parser.add_argument(
            '--auto-approve',
            action='store_true',
            help='Automatically approve enrichments and apply to datasets'
        )

    def handle(self, *args, **options):
        # Get datasets to process
        queryset = Dataset.objects.filter(is_public=True, is_available=True)
        
        if options['dataset_ids']:
            queryset = queryset.filter(id__in=options['dataset_ids'])
            
        if options['data_source']:
            queryset = queryset.filter(data_source__name__icontains=options['data_source'])
        
        if not options['force']:
            # Exclude datasets that already have all requested enrichments
            for enrichment_type in options['enrichment_types']:
                queryset = queryset.exclude(
                    enrichments__enrichment_type=enrichment_type,
                    enrichments__llm_model=options['model']
                )
        
        datasets = list(queryset.select_related('data_source'))
        
        if not datasets:
            self.stdout.write(
                self.style.WARNING('No datasets found matching criteria')
            )
            return
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Found {len(datasets)} datasets to process with {len(options["enrichment_types"])} enrichment types'
            )
        )
        
        if options['dry_run']:
            self.stdout.write(self.style.WARNING('DRY RUN - No changes will be made'))
            for dataset in datasets[:10]:  # Show first 10
                self.stdout.write(f'  - Would process: {dataset.title} (ID: {dataset.id})')
            if len(datasets) > 10:
                self.stdout.write(f'  ... and {len(datasets) - 10} more datasets')
            return
        
        # Initialize enrichment service
        try:
            enrichment_service = LLMSemanticEnrichment(model=options['model'])
        except Exception as e:
            raise CommandError(f'Failed to initialize LLM service: {e}')
        
        # Process datasets in batches
        batch_size = options['batch_size']
        total_processed = 0
        total_enrichments = 0
        
        for i in range(0, len(datasets), batch_size):
            batch = datasets[i:i + batch_size]
            
            self.stdout.write(f'Processing batch {i//batch_size + 1}/{(len(datasets) + batch_size - 1)//batch_size}...')
            
            for dataset in batch:
                try:
                    with transaction.atomic():
                        enrichments = enrichment_service.enrich_dataset_metadata(
                            dataset, 
                            options['enrichment_types']
                        )
                        
                        if enrichments:
                            total_enrichments += len(enrichments)
                            
                            # Auto-approve if requested
                            if options['auto_approve']:
                                for enrichment in enrichments.values():
                                    enrichment.manual_review_status = 'approved'
                                    enrichment.save()
                                    applied = enrichment.apply_to_dataset()
                                    if applied:
                                        self.stdout.write(
                                            f'  ✓ Applied {enrichment.enrichment_type} to {dataset.title}'
                                        )
                            
                            self.stdout.write(
                                self.style.SUCCESS(
                                    f'  ✓ Enriched: {dataset.title} ({len(enrichments)} enrichments)'
                                )
                            )
                        else:
                            self.stdout.write(
                                self.style.WARNING(f'  ⚠ No enrichments generated for: {dataset.title}')
                            )
                        
                        total_processed += 1
                        
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'  ✗ Error processing {dataset.title}: {e}')
                    )
                    logger.error(f'Error enriching dataset {dataset.id}: {e}', exc_info=True)
                    continue
        
        self.stdout.write(
            self.style.SUCCESS(
                f'\nCompleted! Processed {total_processed} datasets, '
                f'generated {total_enrichments} enrichments'
            )
        )
        
        if not options['auto_approve']:
            pending_count = ThematicEnrichment.objects.filter(
                manual_review_status='pending'
            ).count()
            
            if pending_count > 0:
                self.stdout.write(
                    self.style.WARNING(
                        f'\n{pending_count} enrichments are pending manual review. '
                        f'Use the Django admin or approve_enrichments command to review them.'
                    )
                )