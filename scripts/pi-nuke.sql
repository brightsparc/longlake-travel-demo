-- make pi-nuke: empty every table but the migration history. The seed then puts back the demo's
-- companies, people, flights and fares.
DO $$
BEGIN
    EXECUTE (
        SELECT 'TRUNCATE ' || string_agg(format('%I', tablename), ', ') || ' CASCADE'
        FROM pg_tables
        WHERE schemaname = 'public' AND tablename <> 'schema_migrations'
    );
END $$;
