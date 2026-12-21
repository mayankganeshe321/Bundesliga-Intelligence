import getpass
import psycopg2

config = {
    "host": "localhost",
    "port": 5432,
    "database": "bundesliga_intelligence",
    "user": "postgres",
}

backup_table = "elo_rating_backup_pre_refactor"

password = getpass.getpass("PostgreSQL password: ")
conn = psycopg2.connect(**config, password=password)

try:
    conn.autocommit = False

    with conn.cursor() as cur:
        cur.execute("""
            SELECT to_regclass(%s)
        """, (f"bundesliga.{backup_table}",))

        if cur.fetchone()[0] is not None:
            raise RuntimeError(
                f"Backup table already exists: {backup_table}. "
                "Existing backup will not be overwritten."
            )

        cur.execute(f"""
            CREATE TABLE bundesliga.{backup_table} AS
            SELECT *
            FROM bundesliga.elo_rating
        """)

        cur.execute(f"""
            SELECT COUNT(*)
            FROM bundesliga.{backup_table}
        """)

        backup_count = cur.fetchone()[0]

        cur.execute("""
            SELECT COUNT(*)
            FROM bundesliga.elo_rating
        """)

        original_count = cur.fetchone()[0]

        if backup_count != original_count:
            raise RuntimeError(
                "Backup verification failed: record counts differ."
            )

        conn.commit()

        print("\n========== ELO BACKUP VERIFIED ==========")
        print("Backup table:", backup_table)
        print("Original records:", original_count)
        print("Backup records:", backup_count)
        print("Status: SUCCESS")

except Exception:
    conn.rollback()
    raise

finally:
    conn.close()
