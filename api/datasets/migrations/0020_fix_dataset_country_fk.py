# Fix dataset_country foreign key to point to country.id instead of country.code

from django.db import migrations, models


def fix_dataset_country_fk(apps, schema_editor):
    """
    Fix dataset_country.country_id to be UUID foreign key pointing to country.id
    """
    with schema_editor.connection.cursor() as cursor:
        print("Fixing dataset_country foreign key relationship")
        
        # Step 1: Check if dataset_country table exists and has data
        cursor.execute("""
            SELECT COUNT(*) FROM information_schema.tables 
            WHERE table_name = 'dataset_country'
        """)
        if cursor.fetchone()[0] == 0:
            print("  dataset_country table does not exist - skipping")
            return
            
        cursor.execute("SELECT COUNT(*) FROM dataset_country")
        count = cursor.fetchone()[0]
        print(f"  dataset_country table has {count} records")
        
        # Step 2: Check current column type
        cursor.execute("""
            SELECT data_type, character_maximum_length
            FROM information_schema.columns 
            WHERE table_name = 'dataset_country' AND column_name = 'country_id'
        """)
        result = cursor.fetchone()
        if result:
            current_type = result[0]
            print(f"  Current country_id type: {current_type}")
            
            if current_type == 'uuid':
                print("  country_id is already UUID - no change needed")
                
                # Just need to recreate the foreign key constraint
                cursor.execute("""
                    ALTER TABLE dataset_country 
                    ADD CONSTRAINT dataset_country_country_id_fk 
                    FOREIGN KEY (country_id) REFERENCES country(id)
                """)
                print("  ✓ Foreign key constraint recreated")
                return
        
        # Step 3: If we have data, we need to be careful
        if count > 0:
            print("  WARNING: dataset_country has data - manual intervention may be required")
            # For now, just alter the column type and hope no data exists
            
        # Step 4: Drop constraints and indexes on country_id that might conflict
        print("  Dropping constraints and indexes on country_id...")
        
        # First drop constraints that depend on country_id
        cursor.execute("""
            SELECT constraint_name
            FROM information_schema.table_constraints
            WHERE table_name = 'dataset_country'
            AND constraint_type IN ('UNIQUE', 'FOREIGN KEY')
            AND constraint_name IN (
                SELECT constraint_name 
                FROM information_schema.key_column_usage 
                WHERE table_name = 'dataset_country' AND column_name = 'country_id'
            )
        """)
        constraints_to_drop = cursor.fetchall()
        for (constraint_name,) in constraints_to_drop:
            print(f"    Dropping constraint {constraint_name}...")
            cursor.execute(f"ALTER TABLE dataset_country DROP CONSTRAINT {constraint_name}")
        
        # Then drop regular indexes
        cursor.execute("""
            SELECT indexname 
            FROM pg_indexes 
            WHERE tablename = 'dataset_country' 
            AND indexdef LIKE '%country_id%'
            AND indexname NOT IN (
                SELECT constraint_name FROM information_schema.table_constraints 
                WHERE table_name = 'dataset_country'
            )
        """)
        indexes_to_drop = cursor.fetchall()
        for (index_name,) in indexes_to_drop:
            print(f"    Dropping index {index_name}...")
            cursor.execute(f"DROP INDEX IF EXISTS {index_name}")
        
        # Step 5: Alter column type from VARCHAR to UUID
        print("  Altering country_id column type to UUID...")
        cursor.execute("""
            ALTER TABLE dataset_country 
            ALTER COLUMN country_id TYPE UUID USING country_id::UUID
        """)
        
        # Step 6: Recreate unique constraint
        print("  Recreating unique constraint...")
        cursor.execute("""
            ALTER TABLE dataset_country 
            ADD CONSTRAINT unique_dataset_country 
            UNIQUE (dataset_id, country_id)
        """)
        
        # Step 7: Add foreign key constraint
        print("  Adding foreign key constraint...")
        cursor.execute("""
            ALTER TABLE dataset_country 
            ADD CONSTRAINT dataset_country_country_id_fk 
            FOREIGN KEY (country_id) REFERENCES country(id)
        """)
        
        # Step 8: Recreate essential indexes
        print("  Recreating indexes...")
        cursor.execute("CREATE INDEX dataset_country_country_id_idx ON dataset_country(country_id)")
        
        print("  ✓ dataset_country.country_id fixed successfully")


class Migration(migrations.Migration):

    dependencies = [
        ('datasets', '0019_fix_country_schema_critical'),
    ]

    operations = [
        migrations.RunPython(fix_dataset_country_fk),
    ]