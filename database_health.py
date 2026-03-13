from db_handshake import get_db_connection
from psycopg2.extras import RealDictCursor

def run_health_check():
    print("--- 🚀 FINWEB DATABASE HEALTH CHECK ---")
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)

    try:
        # 1. Check Tables
        cur.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public'
        """)
        tables = [row['table_name'] for row in cur.fetchall()]
        print(f"[✔] Tables found: {', '.join(tables)}")

        # 2. Check User Count & Savings Goals
        cur.execute("SELECT COUNT(*) as count FROM users")
        user_count = cur.fetchone()['count']
        print(f"[✔] Total Registered Users: {user_count}")

        # 3. Check Transactions
        cur.execute("SELECT COUNT(*) as count FROM transactions")
        t_count = cur.fetchone()['count']
        print(f"[✔] Total Transactions Logged: {t_count}")

        # 4. Preview Latest Transactions
        if t_count > 0:
            print("\n--- 📝 LATEST 5 TRANSACTIONS ---")
            cur.execute("""
                SELECT t.transaction_id, u.username, t.amount, t.category, t.type 
                FROM transactions t 
                JOIN users u ON t.user_id = u.user_id 
                ORDER BY t.transaction_id DESC LIMIT 5 -- Changed to transaction_id
            """)
            for row in cur.fetchall():
                symbol = "+" if row['type'] == 'income' else "-"
                print(f"ID: {row['transaction_id']} | User: {row['username']} | {symbol}₹{row['amount']} ({row['category']})")

    except Exception as e:
        print(f"[✘] ERROR: {e}")
    finally:
        cur.close()
        conn.close()
        print("\n--- CHECK COMPLETE ---")

if __name__ == "__main__":
    run_health_check()