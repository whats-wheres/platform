# CRITICAL HOTFIX: Transform Country table to normalized schema
# Fixes primary key from 'code' to UUID 'id' and adds missing 'alpha_3' field

from django.db import migrations, models
import uuid


def transform_country_table(apps, schema_editor):
    """
    Since Country table is empty, recreate it with proper normalized schema:
    - Drop existing table with wrong schema
    - Recreate with UUID 'id' primary key and 'alpha_3' field
    """
    with schema_editor.connection.cursor() as cursor:
        print("CRITICAL HOTFIX: Recreating Country table with normalized schema")
        
        # Verify table is empty before proceeding
        cursor.execute("SELECT COUNT(*) FROM country")
        count = cursor.fetchone()[0]
        if count > 0:
            raise Exception(f"Country table has {count} records - cannot safely recreate. Manual intervention required.")
        
        # Step 1: Drop all foreign key constraints pointing to country table
        print("  1. Dropping foreign key constraints...")
        cursor.execute("""
            SELECT 
                tc.table_name,
                tc.constraint_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.constraint_column_usage ccu 
                ON ccu.constraint_name = tc.constraint_name
            WHERE tc.constraint_type = 'FOREIGN KEY'
                AND ccu.table_name = 'country';
        """)
        
        fk_constraints = cursor.fetchall()
        for table_name, constraint_name in fk_constraints:
            print(f"    Dropping {table_name}.{constraint_name}...")
            cursor.execute(f"ALTER TABLE {table_name} DROP CONSTRAINT {constraint_name}")
        
        # Step 2: Drop the existing country table
        print("  2. Dropping existing country table...")
        cursor.execute("DROP TABLE IF EXISTS country CASCADE")
        
        # Step 3: Recreate country table with proper schema
        print("  3. Creating country table with normalized schema...")
        cursor.execute("""
            CREATE TABLE country (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                alpha_3 VARCHAR(3) UNIQUE NOT NULL,
                name VARCHAR(200) NOT NULL,
                alpha_2 VARCHAR(2),
                geometry GEOMETRY(MULTIPOLYGON, 4326),
                created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
            )
        """)
        
        # Step 4: Create indexes
        print("  4. Creating indexes...")
        cursor.execute("CREATE INDEX datasets_country_alpha_3_idx ON country(alpha_3)")
        cursor.execute("CREATE INDEX datasets_country_geometry_gist ON country USING GIST(geometry)")
        cursor.execute("CREATE INDEX datasets_country_alpha_2_idx ON country(alpha_2)")
        
        # Step 5: Recreate foreign key constraints (they will be updated to point to id field)
        print("  5. Foreign key constraints will be recreated by subsequent operations...")
        
        print("✓ Country table recreated successfully with normalized schema")


def reverse_transform_country_table(apps, schema_editor):
    """Reverse the transformation (not recommended for production)"""
    print("WARNING: Reversing Country table transformation may cause data loss")
    # This would be complex and data-lossy, so we'll keep it minimal
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('datasets', '0018_standardize_classification_scheme_tokens'),
    ]

    operations = [
        migrations.RunPython(
            transform_country_table,
            reverse_code=reverse_transform_country_table
        ),
    ]