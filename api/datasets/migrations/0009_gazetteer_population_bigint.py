from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('datasets', '0008_add_gazetteer_missing_indexes'),
    ]

    operations = [
        # Update Django model state and database column to BIGINT
        migrations.AlterField(
            model_name='globalgazetteer',
            name='population',
            field=models.BigIntegerField(null=True, blank=True, help_text='Population if known'),
        ),
        # Safety: Ensure the DB column type is BIGINT regardless of backend behavior
        migrations.RunSQL(
            sql=(
                """
                ALTER TABLE datasets_globalgazetteer
                ALTER COLUMN population TYPE BIGINT
                USING population::bigint;
                """
            ),
            reverse_sql=(
                """
                ALTER TABLE datasets_globalgazetteer
                ALTER COLUMN population TYPE INTEGER
                USING population::integer;
                """
            ),
        ),
    ]

