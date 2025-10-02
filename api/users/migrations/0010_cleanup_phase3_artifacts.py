# Generated manually for Phase 3 cleanup
# This migration replaces the deleted 0008_create_schemas.py and 0009_new_user_models.py
# migrations, which were part of the abandoned Phase 3 multi-schema approach

from django.db import migrations


class Migration(migrations.Migration):
    # Set atomic = False to run schema drops outside a transaction,
    # reducing lock scope for potentially large schema cleanup operations
    atomic = False

    dependencies = [
        ('users', '0007_update_subscription_tiers'),
    ]

    operations = [
        migrations.RunSQL(
            sql="DROP SCHEMA IF EXISTS accounts CASCADE;",
            reverse_sql=migrations.RunSQL.noop,
        ),
        migrations.RunSQL(
            sql="DROP SCHEMA IF EXISTS pii CASCADE;",
            reverse_sql=migrations.RunSQL.noop,
        ),
        migrations.RunSQL(
            sql="DROP SCHEMA IF EXISTS security CASCADE;",
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]