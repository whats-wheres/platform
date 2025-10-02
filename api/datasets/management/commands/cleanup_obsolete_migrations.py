"""
Django management command to safely remove obsolete migration files.

This command analyzes and removes obsolete migration files from the
migrations_archive_old directory while ensuring migration chain integrity
and providing recovery options.

Usage:
    python manage.py cleanup_obsolete_migrations --dry-run
    python manage.py cleanup_obsolete_migrations --archive-location=/path/to/archive
    python manage.py cleanup_obsolete_migrations --force
"""

import os
import sys
import shutil
import json
from datetime import datetime
from typing import Dict, List, Set, Optional, Any
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.conf import settings
from django.apps import apps

from ...models.normalized_schema import Dataset


class Command(BaseCommand):
    help = 'Safely remove obsolete migration files while preserving migration integrity'
    
    def add_arguments(self, parser):
        # Execution mode options
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Preview cleanup operations without making changes',
        )
        
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force cleanup without interactive confirmation',
        )
        
        # Directory options
        parser.add_argument(
            '--archive-location',
            type=str,
            help='Path to archived migrations directory (default: migrations_archive_old)',
        )
        
        parser.add_argument(
            '--backup-location',
            type=str,
            help='Directory for migration backups (default: /tmp/migration_backups)',
        )
        
        # Analysis options
        parser.add_argument(
            '--analyze-only',
            action='store_true',
            help='Only analyze migrations without cleaning up',
        )
        
        parser.add_argument(
            '--preserve-consolidation',
            action='store_true',
            default=True,
            help='Preserve consolidation summary and key migration files (default: True)',
        )
        
        parser.add_argument(
            '--delete-docs',
            action='store_true',
            help='Allow deletion of documentation files (requires --force for protected docs)',
        )
        
        # Validation options
        parser.add_argument(
            '--skip-dependency-check',
            action='store_true',
            help='Skip migration dependency validation (not recommended)',
        )
        
        parser.add_argument(
            '--skip-reference-scan',
            action='store_true',
            help='Skip codebase reference scanning',
        )
        
        parser.add_argument(
            '--purge-history',
            action='store_true',
            help='Remove entries from django_migrations table (requires confirmation)',
        )
    
    def handle(self, *args, **options):
        """Main command handler."""
        start_time = datetime.now()
        
        self.stdout.write(
            self.style.SUCCESS('Starting obsolete migration cleanup process...')
        )
        
        # Initialize cleanup state
        self.options = options
        self.dry_run = options['dry_run']
        self.archive_location = options.get('archive_location') or 'migrations_archive_old'
        self.backup_location = options.get('backup_location') or '/tmp/migration_backups'
        self.stats = {
            'start_time': start_time,
            'migrations_analyzed': 0,
            'migrations_removed': 0,
            'references_found': 0,
            'dependencies_resolved': 0,
            'disk_space_reclaimed': 0
        }
        
        try:
            # Phase 1: Migration analysis
            self.stdout.write('\n=== PHASE 1: MIGRATION ANALYSIS ===')
            migration_info = self.analyze_migrations()
            
            # Phase 2: Dependency mapping
            if not options['skip_dependency_check']:
                self.stdout.write('\n=== PHASE 2: DEPENDENCY MAPPING ===')
                dependencies = self.map_migration_dependencies(migration_info)
            else:
                dependencies = {}
            
            # Phase 3: Reference scanning
            if not options['skip_reference_scan']:
                self.stdout.write('\n=== PHASE 3: REFERENCE SCANNING ===')
                references = self.scan_codebase_references(migration_info)
            else:
                references = {}
            
            # Phase 4: Safety validation
            self.stdout.write('\n=== PHASE 4: SAFETY VALIDATION ===')
            safe_to_remove = self.validate_safe_removal(migration_info, dependencies, references)
            
            # Phase 5: Cleanup execution
            if options['analyze_only']:
                self.stdout.write('\n=== ANALYSIS COMPLETE ===')
                self.generate_analysis_report(migration_info, dependencies, references)
            else:
                self.stdout.write('\n=== PHASE 5: MIGRATION CLEANUP ===')
                if not self.confirm_cleanup(safe_to_remove):
                    self.stdout.write('Cleanup cancelled by user')
                    return
                
                if not self.dry_run:
                    self.create_migration_backup(safe_to_remove)
                    self.execute_migration_cleanup(safe_to_remove)
                else:
                    self.preview_migration_cleanup(safe_to_remove)
                
                # Phase 6: Final report
                self.stdout.write('\n=== PHASE 6: CLEANUP SUMMARY ===')
                self.generate_cleanup_report()
            
        except KeyboardInterrupt:
            self.stdout.write(self.style.ERROR('\nCleanup interrupted by user'))
            raise CommandError('Migration cleanup was interrupted')
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error during cleanup: {e}'))
            raise CommandError(f'Migration cleanup failed: {e}')
    
    def analyze_migrations(self) -> Dict[str, Any]:
        """Analyze migration files in the archive directory."""
        self.stdout.write('Analyzing archived migration files...')
        
        # Get the path to the datasets app
        datasets_app = apps.get_app_config('datasets')
        app_path = Path(datasets_app.path)
        archive_path = app_path / self.archive_location
        
        if not archive_path.exists():
            raise CommandError(f'Archive directory not found: {archive_path}')
        
        migration_info = {
            'archive_path': str(archive_path),
            'migration_files': [],
            'consolidation_files': [],
            'total_size': 0,
            'file_count': 0
        }
        
        # Analyze all Python files in archive
        for file_path in archive_path.glob('*.py'):
            if file_path.name.startswith('__'):
                continue  # Skip __init__.py, __pycache__, etc.
            
            file_info = self.analyze_migration_file(file_path)
            migration_info['migration_files'].append(file_info)
            migration_info['total_size'] += file_info['size']
            migration_info['file_count'] += 1
        
        # Look for consolidation files
        consolidation_files = ['CONSOLIDATION_SUMMARY.md', 'MIGRATION_PLAN.md', 'README.md']
        for filename in consolidation_files:
            file_path = archive_path / filename
            if file_path.exists():
                file_info = {
                    'path': str(file_path),
                    'name': filename,
                    'size': file_path.stat().st_size,
                    'modified': datetime.fromtimestamp(file_path.stat().st_mtime),
                    'type': 'documentation'
                }
                migration_info['consolidation_files'].append(file_info)
                migration_info['total_size'] += file_info['size']
                migration_info['file_count'] += 1
        
        self.stats['migrations_analyzed'] = len(migration_info['migration_files'])
        
        # Display summary
        total_size_kb = migration_info['total_size'] / 1024
        self.stdout.write(f'  Found {migration_info["file_count"]} files ({total_size_kb:.1f} KB)')
        self.stdout.write(f'  Migration files: {len(migration_info["migration_files"])}')
        self.stdout.write(f'  Documentation files: {len(migration_info["consolidation_files"])}')
        
        return migration_info
    
    def analyze_migration_file(self, file_path: Path) -> Dict[str, Any]:
        """Analyze a single migration file."""
        file_info = {
            'path': str(file_path),
            'name': file_path.name,
            'size': file_path.stat().st_size,
            'modified': datetime.fromtimestamp(file_path.stat().st_mtime),
            'type': 'migration',
            'dependencies': [],
            'operations': [],
            'is_initial': False,
            'is_data_migration': False
        }
        
        try:
            # Read and parse migration file content
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Extract dependencies
            if 'dependencies = [' in content:
                # Simple regex to find dependencies (could be improved)
                import re
                dep_pattern = r"dependencies = \[(.*?)\]"
                dep_match = re.search(dep_pattern, content, re.DOTALL)
                if dep_match:
                    deps_text = dep_match.group(1)
                    # Extract app and migration names
                    dep_items = re.findall(r"'([^']+)'", deps_text)
                    file_info['dependencies'] = dep_items
            
            # Analyze operations
            if 'operations = [' in content:
                if 'CreateModel' in content:
                    file_info['operations'].append('CreateModel')
                if 'DeleteModel' in content:
                    file_info['operations'].append('DeleteModel')
                if 'AddField' in content:
                    file_info['operations'].append('AddField')
                if 'RemoveField' in content:
                    file_info['operations'].append('RemoveField')
                if 'RunPython' in content:
                    file_info['operations'].append('RunPython')
                    file_info['is_data_migration'] = True
                if 'RunSQL' in content:
                    file_info['operations'].append('RunSQL')
            
            # Check if it's an initial migration
            if '0001_initial' in file_path.name or 'initial' in content.lower():
                file_info['is_initial'] = True
            
        except Exception as e:
            file_info['analysis_error'] = str(e)
        
        return file_info
    
    def map_migration_dependencies(self, migration_info: Dict[str, Any]) -> Dict[str, List[str]]:
        """Map dependencies between migrations."""
        self.stdout.write('Mapping migration dependencies...')
        
        dependencies = {}
        
        # Get current active migrations from Django and their files
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT app, name FROM django_migrations 
                WHERE app = 'datasets'
                ORDER BY applied
            """)
            active_migrations = [f"{app}.{name}" for app, name in cursor.fetchall()]
        
        # Parse current migration files to find their dependencies
        current_migrations_dir = Path(apps.get_app_config('datasets').path) / 'migrations'
        archived_migration_names = {m['name'].replace('.py', '') for m in migration_info['migration_files']}
        
        for active_migration in active_migrations:
            app_name, migration_name = active_migration.split('.', 1)
            migration_file = current_migrations_dir / f"{migration_name}.py"
            
            if migration_file.exists():
                try:
                    with open(migration_file, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    # Extract dependencies from current migration file
                    import re
                    dep_pattern = r"dependencies = \[(.*?)\]"
                    dep_match = re.search(dep_pattern, content, re.DOTALL)
                    if dep_match:
                        deps_text = dep_match.group(1)
                        # Extract migration names from dependencies
                        dep_items = re.findall(r"'datasets', '([^']+)'", deps_text)
                        
                        # Check if any dependency references an archived migration
                        for dep_migration in dep_items:
                            if dep_migration in archived_migration_names:
                                archived_full_name = f"datasets.{dep_migration}"
                                if archived_full_name not in dependencies:
                                    dependencies[archived_full_name] = []
                                dependencies[archived_full_name].append(active_migration)
                                
                except Exception as e:
                    # Skip files that can't be parsed
                    continue
        
        self.stats['dependencies_resolved'] = len(dependencies)
        
        if dependencies:
            self.stdout.write(f'  Found {len(dependencies)} migrations with active dependencies')
            for migration, deps in dependencies.items():
                self.stdout.write(f'    {migration} <- {deps}')
        else:
            self.stdout.write('  No active dependencies found on archived migrations')
        
        return dependencies
    
    def scan_codebase_references(self, migration_info: Dict[str, Any]) -> Dict[str, List[str]]:
        """Scan codebase for hardcoded references to migration files."""
        self.stdout.write('Scanning codebase for migration references...')
        
        references = {}
        
        # Get the project root directory
        project_root = Path(settings.BASE_DIR)
        
        # Files to scan for references (focus on code and documentation)
        scan_patterns = ['*.py', '*.md', '*.txt']
        exclude_patterns = ['.git', '__pycache__', '.pytest_cache', 'node_modules', 'venv', 'env', 'migrations_archive_old']
        
        # Narrow search to relevant directories
        search_paths = [
            project_root / 'gis_data_platform',
            project_root / 'docs',
            project_root / 'tests',
        ]
        
        migration_names = [m['name'].replace('.py', '') for m in migration_info['migration_files']]
        
        import re
        
        for search_path in search_paths:
            if not search_path.exists():
                continue
                
            for pattern in scan_patterns:
                for file_path in search_path.rglob(pattern):
                    # Skip excluded directories
                    if any(exclude in str(file_path) for exclude in exclude_patterns):
                        continue
                    
                    # Skip the archive directory itself
                    if str(migration_info['archive_path']) in str(file_path):
                        continue
                    
                    try:
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                        
                        # Check for migration name references using word boundaries
                        for migration_name in migration_names:
                            # Use word boundary regex to avoid false positives
                            pattern = r'\b' + re.escape(migration_name) + r'\b'
                            if re.search(pattern, content):
                                if migration_name not in references:
                                    references[migration_name] = []
                                references[migration_name].append(str(file_path))
                    
                    except Exception:
                        # Skip files that can't be read
                        continue
        
        self.stats['references_found'] = len(references)
        
        if references:
            self.stdout.write(f'  Found references to {len(references)} migration files')
            for migration, refs in list(references.items())[:5]:  # Show first 5
                self.stdout.write(f'    {migration}: {len(refs)} references')
        else:
            self.stdout.write('  No hardcoded migration references found')
        
        return references
    
    def validate_safe_removal(self, 
                             migration_info: Dict[str, Any],
                             dependencies: Dict[str, List[str]],
                             references: Dict[str, List[str]]) -> List[Dict[str, Any]]:
        """Determine which migrations are safe to remove."""
        self.stdout.write('Validating safe migration removal...')
        
        safe_to_remove = []
        
        for migration in migration_info['migration_files']:
            migration_name = migration['name'].replace('.py', '')
            full_name = f"datasets.{migration_name}"
            
            is_safe = True
            reasons_unsafe = []
            
            # Check for active dependencies
            if full_name in dependencies:
                is_safe = False
                reasons_unsafe.append(f"Active dependencies: {dependencies[full_name]}")
            
            # Check for codebase references
            if migration_name in references:
                is_safe = False
                reasons_unsafe.append(f"Codebase references: {len(references[migration_name])} files")
            
            # Always preserve certain types of migrations if requested
            if self.options['preserve_consolidation']:
                if migration.get('is_initial') or 'consolidation' in migration_name.lower():
                    is_safe = False
                    reasons_unsafe.append("Marked for preservation")
            
            migration_status = {
                'migration': migration,
                'safe': is_safe,
                'reasons_unsafe': reasons_unsafe
            }
            
            if is_safe:
                safe_to_remove.append(migration_status)
        
        # Handle documentation files
        protected_docs = {'CONSOLIDATION_SUMMARY.md', 'README.md', 'MIGRATION_PLAN.md'}
        
        for doc_file in migration_info['consolidation_files']:
            doc_safe = False
            doc_reasons_unsafe = []
            
            is_protected = doc_file['name'] in protected_docs
            allow_delete = bool(self.options.get('delete_docs')) and bool(self.options.get('force'))
            
            if is_protected and not allow_delete:
                # Protected documentation - requires explicit deletion with force
                doc_reasons_unsafe.append('Protected documentation (use --delete-docs and --force to remove)')
            elif not is_protected:
                # Non-protected docs - respect preservation setting
                if not self.options['preserve_consolidation'] or allow_delete:
                    doc_safe = True
                else:
                    doc_reasons_unsafe.append('Preserved by --preserve-consolidation')
            else:
                # Protected doc with explicit deletion allowed
                doc_safe = True
            
            safe_to_remove.append({
                'migration': doc_file,
                'safe': doc_safe,
                'reasons_unsafe': doc_reasons_unsafe
            })
        
        safe_count = len([m for m in safe_to_remove if m['safe']])
        total_count = len(migration_info['migration_files']) + len(migration_info['consolidation_files'])
        unsafe_count = total_count - safe_count
        
        self.stdout.write(f'  Safe to remove: {safe_count} files')
        self.stdout.write(f'  Not safe to remove: {unsafe_count} files')
        
        if unsafe_count > 0:
            self.stdout.write('  Unsafe files:')
            for migration_status in safe_to_remove:
                if not migration_status['safe']:
                    name = migration_status['migration']['name']
                    reasons = '; '.join(migration_status['reasons_unsafe'])
                    self.stdout.write(f'    - {name}: {reasons}')
        
        return [m for m in safe_to_remove if m['safe']]
    
    def confirm_cleanup(self, safe_to_remove: List[Dict[str, Any]]) -> bool:
        """Get user confirmation for migration cleanup."""
        if self.options['force']:
            self.stdout.write(self.style.WARNING('Force mode enabled - skipping confirmations'))
            return True
        
        if self.dry_run:
            self.stdout.write('Running in dry-run mode - no confirmations needed')
            return True
        
        # Display what will be removed
        self.stdout.write('\n' + '='*60)
        self.stdout.write(self.style.WARNING('The following migration files will be PERMANENTLY DELETED:'))
        self.stdout.write('='*60)
        
        total_size = 0
        for item in safe_to_remove:
            migration = item['migration']
            size_kb = migration['size'] / 1024
            total_size += migration['size']
            self.stdout.write(f"  - {migration['name']} ({size_kb:.1f} KB)")
        
        total_size_kb = total_size / 1024
        self.stdout.write(f'\nTotal: {len(safe_to_remove)} files ({total_size_kb:.1f} KB)')
        self.stdout.write('='*60)
        
        # Confirmation
        confirmation = input('\nType "DELETE MIGRATIONS" to confirm cleanup: ')
        if confirmation != 'DELETE MIGRATIONS':
            self.stdout.write('Confirmation failed - cleanup cancelled')
            return False
        
        return True
    
    def create_migration_backup(self, safe_to_remove: List[Dict[str, Any]]):
        """Create backup of migration files before removal."""
        if not safe_to_remove:
            return
        
        self.stdout.write('Creating migration backup...')
        
        # Create backup directory
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_dir = Path(self.backup_location) / f'migration_backup_{timestamp}'
        backup_dir.mkdir(parents=True, exist_ok=True)
        
        # Copy files to backup
        for item in safe_to_remove:
            migration = item['migration']
            source_path = Path(migration['path'])
            backup_path = backup_dir / migration['name']
            
            shutil.copy2(source_path, backup_path)
        
        # Create backup manifest
        manifest = {
            'backup_created': timestamp,
            'files_backed_up': len(safe_to_remove),
            'total_size': sum(item['migration']['size'] for item in safe_to_remove),
            'files': [item['migration'] for item in safe_to_remove]
        }
        
        manifest_path = backup_dir / 'backup_manifest.json'
        with open(manifest_path, 'w') as f:
            json.dump(manifest, f, indent=2, default=str)
        
        self.stdout.write(f'  Backup created: {backup_dir}')
        self.stdout.write(f'  Files backed up: {len(safe_to_remove)}')
    
    def execute_migration_cleanup(self, safe_to_remove: List[Dict[str, Any]]):
        """Execute the actual migration file cleanup."""
        self.stdout.write('Executing migration cleanup...')
        
        removed_count = 0
        total_size_removed = 0
        
        for item in safe_to_remove:
            migration = item['migration']
            file_path = Path(migration['path'])
            
            try:
                file_size = file_path.stat().st_size
                file_path.unlink()
                
                removed_count += 1
                total_size_removed += file_size
                
                self.stdout.write(f'  Removed: {migration["name"]}')
                
            except Exception as e:
                self.stdout.write(f'  Failed to remove {migration["name"]}: {e}')
        
        self.stats['migrations_removed'] = removed_count
        self.stats['disk_space_reclaimed'] = total_size_removed
        
        # Clean up Django migration history if needed
        self.cleanup_migration_history(safe_to_remove)
        
        self.stdout.write(f'\nRemoved {removed_count} migration files')
        self.stdout.write(f'Disk space reclaimed: {total_size_removed / 1024:.1f} KB')
    
    def preview_migration_cleanup(self, safe_to_remove: List[Dict[str, Any]]):
        """Preview migration cleanup operations."""
        self.stdout.write('PREVIEW: The following migration files would be removed:')
        
        total_size = 0
        for item in safe_to_remove:
            migration = item['migration']
            size_kb = migration['size'] / 1024
            total_size += migration['size']
            self.stdout.write(f'  {migration["name"]} ({size_kb:.1f} KB)')
        
        total_size_kb = total_size / 1024
        self.stdout.write(f'\n  Total disk space to reclaim: {total_size_kb:.1f} KB')
        self.stdout.write(f'  Files to remove: {len(safe_to_remove)}')
    
    def cleanup_migration_history(self, safe_to_remove: List[Dict[str, Any]]):
        """Clean up Django migration history for removed migrations."""
        if not self.options.get('purge_history'):
            self.stdout.write('Skipping migration history cleanup (use --purge-history to enable)')
            return
            
        self.stdout.write('Cleaning up migration history...')
        
        migration_names = []
        for item in safe_to_remove:
            migration = item['migration']
            if migration['type'] == 'migration':
                migration_name = migration['name'].replace('.py', '')
                migration_names.append(migration_name)
        
        if not migration_names:
            return
        
        # Safety confirmation for history purge
        if not self.options.get('force') and not self.dry_run:
            self.stdout.write(self.style.WARNING('\nWARNING: This will permanently delete migration history records.'))
            self.stdout.write('These records help Django track applied migrations.')
            self.stdout.write(f'About to delete {len(migration_names)} records from django_migrations table.')
            
            if not sys.stdin.isatty():
                self.stdout.write('\nNon-interactive environment detected - skipping confirmation prompt')
                self.stdout.write('Use --force in non-interactive environments')
                return
                
            confirmation = input('\nType "PURGE HISTORY" to confirm deletion: ')
            if confirmation != 'PURGE HISTORY':
                self.stdout.write('History purge cancelled')
                return
        
        if self.dry_run:
            self.stdout.write(f'DRY RUN: Would delete {len(migration_names)} migration history records')
            return
            
        try:
            with connection.cursor() as cursor:
                # Remove entries from django_migrations table
                placeholders = ', '.join(['%s'] * len(migration_names))
                cursor.execute(
                    f"DELETE FROM django_migrations WHERE app = 'datasets' AND name IN ({placeholders})",
                    migration_names
                )
                deleted_count = cursor.rowcount
                
                self.stdout.write(f'  Cleaned {deleted_count} migration history entries')
                
        except Exception as e:
            self.stdout.write(f'  Warning: Failed to clean migration history: {e}')
    
    def generate_analysis_report(self, 
                                migration_info: Dict[str, Any],
                                dependencies: Dict[str, List[str]],
                                references: Dict[str, List[str]]):
        """Generate detailed analysis report."""
        self.stdout.write('\n' + '='*80)
        self.stdout.write(self.style.SUCCESS('MIGRATION ANALYSIS REPORT'))
        self.stdout.write('='*80)
        
        # Summary statistics
        self.stdout.write(f'Archive location: {migration_info["archive_path"]}')
        self.stdout.write(f'Total files found: {migration_info["file_count"]}')
        self.stdout.write(f'Migration files: {len(migration_info["migration_files"])}')
        self.stdout.write(f'Documentation files: {len(migration_info["consolidation_files"])}')
        
        total_size_kb = migration_info['total_size'] / 1024
        self.stdout.write(f'Total size: {total_size_kb:.1f} KB')
        
        # Dependencies
        if dependencies:
            self.stdout.write(f'\nActive dependencies found: {len(dependencies)}')
            for migration, deps in dependencies.items():
                self.stdout.write(f'  {migration} <- {deps}')
        else:
            self.stdout.write('\nNo active dependencies found')
        
        # References
        if references:
            self.stdout.write(f'\nCodebase references found: {len(references)}')
            for migration, refs in list(references.items())[:10]:  # Show first 10
                self.stdout.write(f'  {migration}: {len(refs)} references')
        else:
            self.stdout.write('\nNo codebase references found')
        
        # Recommendations
        self.stdout.write('\nRecommendations:')
        if not dependencies and not references:
            self.stdout.write('  All archived migrations appear safe to remove')
            self.stdout.write('  Run without --analyze-only to perform cleanup')
        else:
            self.stdout.write('  Some migrations have dependencies or references')
            self.stdout.write('  Review dependencies before cleanup')
            if self.options['preserve_consolidation']:
                self.stdout.write('  Key documentation will be preserved')
    
    def generate_cleanup_report(self):
        """Generate final cleanup report."""
        total_time = (datetime.now() - self.stats['start_time']).total_seconds()
        
        self.stdout.write('\n' + '='*80)
        self.stdout.write(self.style.SUCCESS('MIGRATION CLEANUP REPORT'))
        self.stdout.write('='*80)
        
        if self.dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No actual changes were made'))
        
        self.stdout.write(f'Total execution time: {total_time:.1f} seconds')
        self.stdout.write(f'Migrations analyzed: {self.stats["migrations_analyzed"]}')
        self.stdout.write(f'Migrations removed: {self.stats["migrations_removed"]}')
        self.stdout.write(f'Dependencies resolved: {self.stats["dependencies_resolved"]}')
        self.stdout.write(f'References found: {self.stats["references_found"]}')
        
        if self.stats['disk_space_reclaimed'] > 0:
            space_kb = self.stats['disk_space_reclaimed'] / 1024
            self.stdout.write(f'Disk space reclaimed: {space_kb:.1f} KB')
        
        self.stdout.write('\n' + self.style.SUCCESS('Migration cleanup completed!'))
        
        if not self.dry_run and self.stats['migrations_removed'] > 0:
            self.stdout.write(f'\nBackup location: {self.backup_location}')
            self.stdout.write('Migration files have been safely backed up before removal')
        
        self.stdout.write('\nNext steps:')
        self.stdout.write('1. Verify application functionality')
        self.stdout.write('2. Update documentation references')
        self.stdout.write('3. Consider running optimize_database_performance command')