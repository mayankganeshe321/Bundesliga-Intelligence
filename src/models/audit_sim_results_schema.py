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

        print("\n========== SIM_RESULTS COLUMNS ==========")

        cur.execute("""
            SELECT
                column_name,
                data_type,
                character_maximum_length,
                numeric_precision,
                numeric_scale,
                is_nullable,
                column_default
            FROM information_schema.columns
            WHERE table_schema = 'bundesliga'
              AND table_name = 'sim_results'
            ORDER BY ordinal_position
        """)

        for row in cur.fetchall():
            print(row)

        print("\n========== CONSTRAINTS ==========")

        cur.execute("""
            SELECT
                conname,
                contype,
                pg_get_constraintdef(oid)
            FROM pg_constraint
            WHERE conrelid = 'bundesliga.sim_results'::regclass
            ORDER BY conname
        """)

        for row in cur.fetchall():
            print(row)

        print("\n========== INDEXES ==========")

        cur.execute("""
            SELECT indexname, indexdef
            FROM pg_indexes
            WHERE schemaname = 'bundesliga'
              AND tablename = 'sim_results'
            ORDER BY indexname
        """)

        for row in cur.fetchall():
            print(row)

        print("\n========== EXISTING ROW COUNT ==========")

        cur.execute("""
            SELECT COUNT(*)
            FROM bundesliga.sim_results
        """)

        print("Rows:", cur.fetchone()[0])

finally:
    conn.close()

print("\nREAD-ONLY AUDIT COMPLETED.")
