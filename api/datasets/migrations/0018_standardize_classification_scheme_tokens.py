# Migration to standardize Classification.scheme tokens
# Changes 'iso19115' to 'iso_19115' for consistency across codebase

from django.db import migrations


def standardize_scheme_tokens(apps, schema_editor):
    """
    Standardize Classification.scheme tokens to use consistent naming.
    Change 'iso19115' to 'iso_19115' to match normalized schema expectations.
    """
    Classification = apps.get_model('datasets', 'Classification')
    
    # Update iso19115 to iso_19115
    updated_count = Classification.objects.filter(scheme='iso19115').update(scheme='iso_19115')
    print(f"Updated {updated_count} Classification records from 'iso19115' to 'iso_19115'")


def reverse_standardize_scheme_tokens(apps, schema_editor):
    """Reverse migration: change iso_19115 back to iso19115"""
    Classification = apps.get_model('datasets', 'Classification')
    
    # Reverse: update iso_19115 back to iso19115  
    updated_count = Classification.objects.filter(scheme='iso_19115').update(scheme='iso19115')
    print(f"Reversed {updated_count} Classification records from 'iso_19115' to 'iso19115'")


class Migration(migrations.Migration):

    dependencies = [
        ('datasets', '0017_fix_float_decimal_types'),
    ]

    operations = [
        migrations.RunPython(
            standardize_scheme_tokens,
            reverse_code=reverse_standardize_scheme_tokens
        ),
    ]