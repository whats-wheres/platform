from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0004_add_datasource_constraints'),
    ]

    operations = [
        migrations.AddField(
            model_name='datasource',
            name='stac_metadata',
            field=models.JSONField(default=dict, blank=True, help_text='STAC catalog metadata (conformance classes, keywords, providers, etc.)'),
        ),
    ]

