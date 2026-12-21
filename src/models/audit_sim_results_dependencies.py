import getpass
import psycopg2

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    database="bundesliga_intelligence",
    user="postgres",
    password=getpass.getpass("PostgreSQL password: ")
)

try:
    with conn.cursor() as cur:

        print("\n========== DEPENDENT VIEWS ==========")

        cur.execute("""
            SELECT
                schemaname,
                viewname,
                definition
            FROM pg_views
            WHERE definition ILIKE '%sim_results%'
        """)

        rows = cur.fetchall()

        if rows:
            for row in rows:
                print(row)
        else:
            print("No dependent views found.")

        print("\n========== DEPENDENT MATERIALIZED VIEWS ==========")

        cur.execute("""
            SELECT
                schemaname,
                matviewname,
                definition
            FROM pg_matviews
            WHERE definition ILIKE '%sim_results%'
        """)

        rows = cur.fetchall()

        if rows:
            for row in rows:
                print(row)
        else:
            print("No dependent materialized views found.")

        print("\n========== TRIGGERS ==========")

        cur.execute("""
            SELECT
                trigger_name,
                event_manipulation,
                action_timing,
                action_statement
            FROM information_schema.triggers
            WHERE event_object_schema = 'bundesliga'
              AND event_object_table = 'sim_results'
        """)

        rows = cur.fetchall()

        if rows:
            for row in rows:
                print(row)
        else:
            print("No triggers found.")

        print("\n========== DIRECT DEPENDENCIES ==========")

        cur.execute("""
            SELECT
                dependent_class.relname AS dependent_object,
                dependent_class.relkind AS object_type,
                dependency.deptype
            FROM pg_depend dependency
            JOIN pg_class referenced_class
              ON referenced_class.oid = dependency.refobjid
            JOIN pg_class dependent_class
              ON dependent_class.oid = dependency.objid
            JOIN pg_namespace ns
              ON ns.oid = referenced_class.relnamespace
            WHERE ns.nspname = 'bundesliga'
              AND referenced_class.relname = 'sim_results'
              AND dependency.deptype <> 'i'
        """)

        rows = cur.fetchall()

        if rows:
            for row in rows:
                print(row)
        else:
            print("No additional direct dependencies found.")

finally:
    conn.close()

print("\nREAD-ONLY DEPENDENCY AUDIT COMPLETED.")
