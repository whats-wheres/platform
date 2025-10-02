import logging
from datetime import timedelta
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone
from search.models import GeocodingCache

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = """
    Clean up geocoding cache entries based on expiration, usage, and quality criteria.
    
    This command removes:
    - Expired cache entries (based on expires_at field)
    - Unused entries (zero hit_count) older than specified threshold
    - Low confidence entries (< min_confidence) older than 30 days
    
    Optionally runs database optimization after cleanup.
    """

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be deleted without actually deleting entries'
        )
        
        parser.add_argument(
            '--days',
            type=int,
            default=90,
            help='Age threshold in days for removing unused entries (default: 90)'
        )
        
        parser.add_argument(
            '--min-confidence',
            type=float,
            default=0.3,
            help='Minimum confidence threshold for retention (default: 0.3)'
        )
        
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Show detailed information about cleanup process'
        )
        
        parser.add_argument(
            '--no-optimize',
            action='store_true',
            help='Skip database optimization after cleanup'
        )
        
        parser.add_argument(
            '--force',
            action='store_true',
            help='Skip confirmation prompts for large deletions'
        )

    def handle(self, *args, **options):
        self.verbosity = options['verbosity']
        self.dry_run = options['dry_run']
        self.verbose = options['verbose']
        self.force = options['force']
        
        # Validate arguments
        if options['days'] < 1:
            raise CommandError("Days threshold must be positive")
        
        if not (0.0 <= options['min_confidence'] <= 1.0):
            raise CommandError("Min confidence must be between 0.0 and 1.0")
        
        self.stdout.write(
            self.style.SUCCESS(
                f"Starting geocoding cache cleanup {'(DRY RUN)' if self.dry_run else ''}"
            )
        )
        
        if self.verbose:
            self.stdout.write(f"Parameters:")
            self.stdout.write(f"  - Unused entry threshold: {options['days']} days")
            self.stdout.write(f"  - Minimum confidence: {options['min_confidence']}")
            self.stdout.write(f"  - Dry run: {self.dry_run}")
        
        # Get initial statistics
        total_entries = GeocodingCache.objects.count()
        self.stdout.write(f"Total cache entries before cleanup: {total_entries:,}")
        
        if total_entries == 0:
            self.stdout.write(self.style.WARNING("No cache entries found. Nothing to clean up."))
            return
        
        # Perform cleanup operations
        stats = {
            'expired': 0,
            'unused': 0,
            'low_confidence': 0,
            'total_deleted': 0
        }
        
        try:
            with transaction.atomic():
                # 1. Remove expired entries
                stats['expired'] = self._cleanup_expired_entries()
                
                # 2. Remove unused entries
                stats['unused'] = self._cleanup_unused_entries(options['days'])
                
                # 3. Remove low confidence entries
                stats['low_confidence'] = self._cleanup_low_confidence_entries(
                    options['min_confidence']
                )
                
                stats['total_deleted'] = stats['expired'] + stats['unused'] + stats['low_confidence']
                
                # Safety check for large deletions
                if stats['total_deleted'] > total_entries * 0.5 and not self.force and not self.dry_run:
                    self.stdout.write(
                        self.style.WARNING(
                            f"Warning: About to delete {stats['total_deleted']:,} entries "
                            f"({stats['total_deleted']/total_entries*100:.1f}% of total cache)"
                        )
                    )
                    confirm = input("Continue? [y/N]: ")
                    if confirm.lower() != 'y':
                        self.stdout.write(self.style.ERROR("Cleanup cancelled by user"))
                        return
                
                # If dry run, rollback the transaction
                if self.dry_run:
                    transaction.set_rollback(True)
                    self.stdout.write(
                        self.style.WARNING("DRY RUN: No changes were actually made")
                    )
        
        except Exception as e:
            logger.error(f"Error during cache cleanup: {e}")
            raise CommandError(f"Cleanup failed: {e}")
        
        # Display results
        self._display_cleanup_summary(stats, total_entries)
        
        # Database optimization
        if not self.dry_run and not options['no_optimize'] and stats['total_deleted'] > 0:
            self._optimize_database()
        
        # Log cleanup activity
        if not self.dry_run:
            logger.info(
                f"Geocoding cache cleanup completed. "
                f"Deleted {stats['total_deleted']} entries: "
                f"{stats['expired']} expired, {stats['unused']} unused, "
                f"{stats['low_confidence']} low confidence"
            )

    def _cleanup_expired_entries(self):
        """Remove entries that have passed their expiration date"""
        now = timezone.now()
        expired_query = GeocodingCache.objects.filter(
            expires_at__isnull=False,
            expires_at__lt=now
        )
        
        count = expired_query.count()
        if count > 0:
            if self.verbose:
                self.stdout.write(f"Found {count:,} expired entries")
            
            if not self.dry_run:
                expired_query.delete()
                
        return count

    def _cleanup_unused_entries(self, days_threshold):
        """Remove entries with zero hits older than threshold"""
        cutoff_date = timezone.now() - timedelta(days=days_threshold)
        unused_query = GeocodingCache.objects.filter(
            hit_count=0,
            created_at__lt=cutoff_date
        )
        
        count = unused_query.count()
        if count > 0:
            if self.verbose:
                self.stdout.write(
                    f"Found {count:,} unused entries older than {days_threshold} days"
                )
            
            if not self.dry_run:
                unused_query.delete()
                
        return count

    def _cleanup_low_confidence_entries(self, min_confidence):
        """Remove low confidence entries older than 30 days"""
        cutoff_date = timezone.now() - timedelta(days=30)
        low_confidence_query = GeocodingCache.objects.filter(
            confidence_score__lt=min_confidence,
            created_at__lt=cutoff_date
        )
        
        count = low_confidence_query.count()
        if count > 0:
            if self.verbose:
                self.stdout.write(
                    f"Found {count:,} low confidence entries "
                    f"(< {min_confidence}) older than 30 days"
                )
            
            if not self.dry_run:
                low_confidence_query.delete()
                
        return count

    def _display_cleanup_summary(self, stats, total_entries):
        """Display summary of cleanup operations"""
        self.stdout.write("\n" + "="*50)
        self.stdout.write("CLEANUP SUMMARY")
        self.stdout.write("="*50)
        
        self.stdout.write(f"Expired entries removed: {stats['expired']:,}")
        self.stdout.write(f"Unused entries removed: {stats['unused']:,}")
        self.stdout.write(f"Low confidence entries removed: {stats['low_confidence']:,}")
        self.stdout.write("-" * 30)
        self.stdout.write(f"Total entries removed: {stats['total_deleted']:,}")
        
        remaining = total_entries - stats['total_deleted']
        self.stdout.write(f"Remaining entries: {remaining:,}")
        
        if total_entries > 0:
            percentage_removed = (stats['total_deleted'] / total_entries) * 100
            self.stdout.write(f"Percentage removed: {percentage_removed:.1f}%")
        
        self.stdout.write("="*50)

    def _optimize_database(self):
        """Run database optimization after cleanup"""
        self.stdout.write("Optimizing database...")
        
        try:
            with connection.cursor() as cursor:
                table_name = GeocodingCache._meta.db_table
                
                # Get database engine
                engine = connection.vendor
                
                if engine == 'postgresql':
                    # PostgreSQL optimization
                    cursor.execute(f"VACUUM ANALYZE {table_name};")
                    if self.verbose:
                        self.stdout.write("Executed VACUUM ANALYZE on PostgreSQL")
                        
                elif engine == 'sqlite':
                    # SQLite optimization
                    cursor.execute("VACUUM;")
                    cursor.execute("ANALYZE;")
                    if self.verbose:
                        self.stdout.write("Executed VACUUM and ANALYZE on SQLite")
                        
                elif engine == 'mysql':
                    # MySQL optimization
                    cursor.execute(f"OPTIMIZE TABLE {table_name};")
                    cursor.execute(f"ANALYZE TABLE {table_name};")
                    if self.verbose:
                        self.stdout.write("Executed OPTIMIZE and ANALYZE on MySQL")
                        
                else:
                    if self.verbose:
                        self.stdout.write(f"Database optimization not implemented for {engine}")
                    return
                
                self.stdout.write(
                    self.style.SUCCESS("Database optimization completed")
                )
                
        except Exception as e:
            logger.warning(f"Database optimization failed: {e}")
            self.stdout.write(
                self.style.WARNING(f"Database optimization failed: {e}")
            )

    def _get_cache_statistics(self):
        """Get detailed cache statistics for verbose output"""
        if not self.verbose:
            return
        
        try:
            with connection.cursor() as cursor:
                table_name = GeocodingCache._meta.db_table
                
                # Get table size information
                if connection.vendor == 'postgresql':
                    cursor.execute(f"""
                        SELECT pg_size_pretty(pg_total_relation_size('{table_name}'))
                        as table_size
                    """)
                    result = cursor.fetchone()
                    if result:
                        self.stdout.write(f"Table size: {result[0]}")
                
                # Get hit count statistics
                cursor.execute(f"""
                    SELECT 
                        COUNT(*) as total,
                        COUNT(CASE WHEN hit_count = 0 THEN 1 END) as unused,
                        AVG(hit_count) as avg_hits,
                        MAX(hit_count) as max_hits
                    FROM {table_name}
                """)
                
                result = cursor.fetchone()
                if result:
                    total, unused, avg_hits, max_hits = result
                    self.stdout.write(f"Usage statistics:")
                    self.stdout.write(f"  - Total entries: {total:,}")
                    self.stdout.write(f"  - Unused entries: {unused:,}")
                    self.stdout.write(f"  - Average hits: {avg_hits:.1f}")
                    self.stdout.write(f"  - Maximum hits: {max_hits}")
                    
        except Exception as e:
            logger.warning(f"Failed to get cache statistics: {e}")