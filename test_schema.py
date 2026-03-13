from app import get_db_connection

conn = get_db_connection()
if conn:
    cur = conn.cursor()
    cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'finweb';")
    tables = cur.fetchall()
    print(f"✅ Success! Tables found in finweb schema: {tables}")
    conn.close()