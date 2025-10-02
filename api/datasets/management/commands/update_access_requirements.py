"""
Django management command to update dataset access requirements.

Usage:
    python manage.py update_access_requirements --from=registration --to=none
    python manage.py update_access_requirements --from=registration --to=none --dry-run
    python manage.py update_access_requirements --from=registration --to=none --verbose
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from datasets.models import Dataset
import time


class Command(BaseCommand):
    help = 'Update dataset access requirements from one value to another'

    def add_arguments(self, parser):
        parser.add_argument(
            '--from',
            dest='from_value',
            required=True,
            help='Current access requirement value to change from',
        )
        parser.add_argument(
            '--to',
            dest='to_value',
            required=True,
            help='New access requirement value to change to',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be changed without making actual changes',
        )
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Show detailed output',
        )

    def handle(self, *args, **options):
        from_value = options['from_value']
        to_value = options['to_value']
        dry_run = options['dry_run']
        verbose = options['verbose']

        start_time = time.time()

        try:
            # Validate input values
            valid_choices = [choice[0] for choice in Dataset.ACCESS_REQUIREMENTS_CHOICES]
            if from_value not in valid_choices:
                raise CommandError(f'Invalid from value "{from_value}". Valid choices: {valid_choices}')
            if to_value not in valid_choices:
                raise CommandError(f'Invalid to value "{to_value}". Valid choices: {valid_choices}')

            if verbose:
                self.stdout.write(f'Starting access requirements update...')
                self.stdout.write(f'From: "{from_value}" → To: "{to_value}"')
                if dry_run:
                    self.stdout.write('DRY RUN: No actual changes will be made')

            # Find datasets to update
            datasets_to_update = Dataset.objects.filter(access_requirements=from_value)
            count = datasets_to_update.count()

            if count == 0:
                self.stdout.write(self.style.WARNING(f'No datasets found with access_requirements="{from_value}"'))
                return

            self.stdout.write(f'Found {count} dataset(s) with access_requirements="{from_value}"')

            if verbose:
                self.stdout.write('Datasets to update:')
                for dataset in datasets_to_update.select_related('data_source')[:10]:  # Show first 10
                    self.stdout.write(f'  - {dataset.title} (ID: {dataset.id}, Source: {dataset.data_source.name})')
                if count > 10:
                    self.stdout.write(f'  ... and {count - 10} more')

            if not dry_run:
                # Perform the update in a transaction
                with transaction.atomic():
                    updated_count = datasets_to_update.update(access_requirements=to_value)

                    if verbose:
                        self.stdout.write(f'✓ Updated {updated_count} dataset(s) successfully')

                    # Verify the update
                    remaining_count = Dataset.objects.filter(access_requirements=from_value).count()
                    if remaining_count > 0:
                        self.stderr.write(f'Warning: {remaining_count} datasets still have access_requirements="{from_value}"')
                    else:
                        self.stdout.write(self.style.SUCCESS(f'✓ All datasets successfully updated from "{from_value}" to "{to_value}"'))
            else:
                self.stdout.write(f'DRY RUN: Would update {count} dataset(s)')

            elapsed_time = time.time() - start_time
            if verbose:
                self.stdout.write(f'Command completed in {elapsed_time:.2f} seconds')

        except Exception as e:
            self.stderr.write(f'Error updating access requirements: {e}')
            raise CommandError(f'Command failed: {e}')