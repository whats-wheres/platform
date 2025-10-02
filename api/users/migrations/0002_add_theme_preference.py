# Generated migration for theme_preference field

from django.db import migrations, models

class Migration(migrations.Migration):

    dependencies = [
        ('users', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='userprofile',
            name='theme_preference',
            field=models.CharField(
                choices=[
                    ('light', 'Light Mode'),
                    ('dark', 'Dark Mode'),
                    ('stealth', 'Stealth Mode')
                ],
                default='light',
                max_length=10
            ),
        ),
    ]