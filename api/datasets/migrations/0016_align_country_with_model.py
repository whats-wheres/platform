# Migration to align Country table with model definition
# Adds geometry field, created_at, removes continent/bbox, alters name length

from django.db import migrations, models
import django.contrib.gis.db.models.fields
import django.contrib.postgres.indexes
from django.utils import timezone


class Migration(migrations.Migration):

    dependencies = [
        ('datasets', '0015_fix_country_alpha2'),
    ]

    operations = [
        # Add geometry field (MultiPolygonField)
        migrations.AddField(
            model_name='country',
            name='geometry',
            field=django.contrib.gis.db.models.fields.MultiPolygonField(
                blank=True,
                help_text='Country boundary geometry',
                null=True,
                srid=4326
            ),
        ),
        
        # Add created_at field
        migrations.AddField(
            model_name='country',
            name='created_at',
            field=models.DateTimeField(
                auto_now_add=True,
                default=timezone.now,
                help_text='Timestamp when the country was created'
            ),
            preserve_default=False,
        ),
        
        # Alter name field to VARCHAR(200)
        migrations.AlterField(
            model_name='country',
            name='name',
            field=models.CharField(
                help_text='Official country name in English',
                max_length=200
            ),
        ),
        
        # Remove continent field (if needed, can be added later as separate table)
        migrations.RemoveField(
            model_name='country',
            name='continent',
        ),
        
        # Remove bbox field (geometry field provides spatial capabilities)  
        migrations.RemoveField(
            model_name='country',
            name='bbox',
        ),
        
        # Remove old indexes that reference removed fields
        migrations.RemoveIndex(
            model_name='country',
            name='datasets_country_continent_idx',
        ),
        
        migrations.RemoveIndex(
            model_name='country',
            name='datasets_country_bbox_gist',
        ),
        
        # Add GIST index on geometry field
        migrations.AddIndex(
            model_name='country',
            index=django.contrib.postgres.indexes.GistIndex(
                fields=['geometry'], 
                name='datasets_country_geometry_gist'
            ),
        ),
    ]