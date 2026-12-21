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

cur = conn.cursor()

cur.execute("""
    SELECT column_name, data_type
    FROM information_schema.columns
    WHERE table_schema = 'bundesliga'
      AND table_name = 'fact_match'
    ORDER BY ordinal_position;
""")

print("\nFACT_MATCH COLUMNS")
print("=" * 50)

for row in cur.fetchall():
    print(f"{row[0]:30} {row[1]}")

cur.close()
conn.close()
