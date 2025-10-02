from django.db import migrations


class Migration(migrations.Migration):
    """
    Drop legacy table public.datasets_ukgazetteer if it exists.

    This table was used by earlier bootstrap/init scripts and can cause
    confusion or conflicts with the consolidated GlobalGazetteer schema.
    """

    dependencies = [
        ("datasets", "0006_fix_globalgazetteer_missing_columns"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            -- Drop legacy UK gazetteer table if present
            DO $$
            BEGIN
              IF EXISTS (
                SELECT 1 FROM information_schema.tables
                WHERE table_schema='public' AND table_name='datasets_ukgazetteer'
              ) THEN
                EXECUTE 'DROP TABLE public.datasets_ukgazetteer CASCADE';
              END IF;
            END$$;

            -- In case an independent sequence was created (older setups)
            DO $$
            BEGIN
              IF EXISTS (
                SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE c.relkind = 'S' AND c.relname = 'datasets_ukgazetteer_id_seq' AND n.nspname = 'public'
              ) THEN
                EXECUTE 'DROP SEQUENCE IF EXISTS public.datasets_ukgazetteer_id_seq';
              END IF;
            END$$;
            """,
            reverse_sql="""
            -- No reverse operation (do not recreate legacy table)
            SELECT 1;
            """,
        )
    ]

