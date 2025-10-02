from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from users.models import APIUsage
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Clean up old API usage data to maintain database performance'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=90,
            help='Number of days of usage data to keep (default: 90)'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be deleted without actually deleting'
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=1000,
            help='Number of records to delete per batch (default: 1000)'
        )
    
    def handle(self, *args, **options):
        days_to_keep = options['days']
        dry_run = options['dry_run']
        batch_size = options['batch_size']
        
        # Calculate cutoff date
        cutoff_date = timezone.now() - timedelta(days=days_to_keep)
        
        self.stdout.write(f"Cleaning up API usage data older than {cutoff_date}")
        
        # Get records to delete
        old_records = APIUsage.objects.filter(timestamp__lt=cutoff_date)
        total_count = old_records.count()
        
        if total_count == 0:
            self.stdout.write(
                self.style.SUCCESS(f'No records older than {days_to_keep} days found.')
            )
            return
        
        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f'DRY RUN: Would delete {total_count} API usage records older than {cutoff_date}'
                )
            )
            return
        
        # Delete in batches to avoid memory issues
        deleted_count = 0
        while True:
            batch_ids = list(
                old_records.values_list('id', flat=True)[:batch_size]
            )
            
            if not batch_ids:
                break
            
            batch_deleted = APIUsage.objects.filter(id__in=batch_ids).delete()[0]
            deleted_count += batch_deleted
            
            self.stdout.write(f'Deleted batch: {batch_deleted} records (Total: {deleted_count})')
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully deleted {deleted_count} API usage records older than {days_to_keep} days'
            )
        )
        
        logger.info(f"Cleaned up {deleted_count} old API usage records")