# Migration to fix Float vs Decimal type mismatches
# Converts quality fields and area_sqkm from FloatField to DecimalField

from django.db import migrations, models
import django.core.validators


class Migration(migrations.Migration):

    dependencies = [
        ('datasets', '0016_align_country_with_model'),
    ]

    operations = [
        # Convert quality fields from FloatField to DecimalField(3,2)
        migrations.AlterField(
            model_name='dataset',
            name='quality_completeness',
            field=models.DecimalField(
                decimal_places=2,
                default=1.0,
                help_text='Data completeness score (0-1)',
                max_digits=3,
                validators=[
                    django.core.validators.MinValueValidator(0.0), 
                    django.core.validators.MaxValueValidator(1.0)
                ]
            ),
        ),
        
        migrations.AlterField(
            model_name='dataset',
            name='quality_accuracy',
            field=models.DecimalField(
                decimal_places=2,
                default=1.0,
                help_text='Data accuracy score (0-1)',
                max_digits=3,
                validators=[
                    django.core.validators.MinValueValidator(0.0), 
                    django.core.validators.MaxValueValidator(1.0)
                ]
            ),
        ),
        
        migrations.AlterField(
            model_name='dataset',
            name='quality_currentness',
            field=models.DecimalField(
                decimal_places=2,
                default=1.0,
                help_text='Data currentness score (0-1)',
                max_digits=3,
                validators=[
                    django.core.validators.MinValueValidator(0.0), 
                    django.core.validators.MaxValueValidator(1.0)
                ]
            ),
        ),
        
        # Convert area_sqkm from FloatField to DecimalField(15,6)
        migrations.AlterField(
            model_name='datasetcoverage',
            name='area_sqkm',
            field=models.DecimalField(
                decimal_places=6,
                help_text='Coverage area in square kilometres (auto-calculated)',
                max_digits=15,
                null=True
            ),
        ),
    ]