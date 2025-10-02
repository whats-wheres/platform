# Generated migration to fix country alpha2 field name mismatch
# Renames 'alpha2' field to 'alpha_2' to match model definition

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('datasets', '0014_migrate_to_normalized_schema'),
    ]

    operations = [
        migrations.RenameField(
            model_name='country',
            old_name='alpha2',
            new_name='alpha_2',
        ),
    ]