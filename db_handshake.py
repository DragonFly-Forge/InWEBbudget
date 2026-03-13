import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

def get_db_connection():
    """Establishes a connection forced into the 'finweb' schema."""
    
    database_url = os.getenv("DATABASE_URL")
    
    try:
        if database_url:
            # ON RENDER: Force the connection into the 'finweb' schema
            connection = psycopg2.connect(
                database_url, 
                sslmode='require',
                options="-c search_path=finweb" # <--- THE CRITICAL ADDITION
            )
            return connection
        else:
            # LOCAL TESTING: Usually defaults to 'public' unless you created 'finweb' locally
            connection = psycopg2.connect(
                host=os.getenv("DB_HOST", "localhost"),
                database=os.getenv("DB_NAME", "web_budget"),
                user=os.getenv("DB_USER", "postgres"),
                password=os.getenv("DB_PASSWORD"),
                port=os.getenv("DB_PORT", "5432"),
                options="-c search_path=finweb,public" # Looks in finweb first, then public
            )
            return connection
    except Exception as error:
        print(f"❌ Error connecting to database: {error}")
        return None