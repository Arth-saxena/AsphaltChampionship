
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

load_dotenv()

ssl_enabled = os.getenv("DB_SSL", "false").lower() == "true"

database_url = URL.create(
    drivername="mysql+pymysql",
    username=os.getenv("DB_USER", "root"),
    password=os.getenv("DB_PASSWORD", ""),
    host=os.getenv("DB_HOST", "127.0.0.1"),
    port=int(os.getenv("DB_PORT", "3306")),
    database=os.getenv("DB_NAME", "asphalt_championship"),
    query={
        "ssl_verify_cert": "true",
        "ssl_verify_identity": "true",
    } if ssl_enabled else {},
)

engine = create_engine(
    database_url,
    pool_pre_ping=True,
)

def test_database_connection():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return True
