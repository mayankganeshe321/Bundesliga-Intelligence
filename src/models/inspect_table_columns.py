import getpass
import psycopg2

password = getpass.getpass("PostgreSQL password: ")

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    database="bundesliga_intelligence",
    user="postgres",
    password=password
)

try:
    cur = conn.cursor()

    tables = ["dim_league", "fact_match", "dim_team", "elo_rating"]

    for table in tables:
        print("\n" + "=" * 70)
        print(f"TABLE: bundesliga.{table}")
        print("=" * 70)

        cur.execute("""
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_schema = 'bundesliga'
              AND table_name = %s
            ORDER BY ordinal_position;
        """, (table,))

        for column, data_type in cur.fetchall():
            print(f"{column:<30} {data_type}")

finally:
    conn.close()
