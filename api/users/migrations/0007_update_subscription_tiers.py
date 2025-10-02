# Generated migration for updating subscription tiers

from django.db import migrations, models

def update_existing_user_limits(apps, schema_editor):
    """
    Update existing users' tier limits based on the new structure.
    This is a data migration to ensure all existing users have proper limits.
    """
    UserProfile = apps.get_model('users', 'UserProfile')
    
    # Update all user profiles to recalculate their tier limits
    for profile in UserProfile.objects.all():
        # The set_tier_limits method will be called automatically on save
        # due to the save() override in the model
        profile.save()

def reverse_update_user_limits(apps, schema_editor):
    """
    Reverse migration - restore old limits (if needed)
    """
    # This is a data migration, reversal would require more complex logic
    # For now, we'll just pass as the old limits can't be easily restored
    pass

class Migration(migrations.Migration):

    dependencies = [
        ('users', '0006_fix_british_english_spellings'),
    ]

    operations = [
        # Update the subscription tier choices to include 'starter'
        migrations.AlterField(
            model_name='userprofile',
            name='subscription_tier',
            field=models.CharField(
                choices=[
                    ('free', 'Free Tier'), 
                    ('starter', 'Starter Tier'), 
                    ('pro', 'Pro Tier'), 
                    ('enterprise', 'Enterprise Tier')
                ], 
                default='free', 
                max_length=20
            ),
        ),
        
        # Run the data migration to update existing user limits
        migrations.RunPython(
            update_existing_user_limits,
            reverse_update_user_limits,
        ),
    ]