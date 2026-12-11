import mysql.connector
from mysql.connector import Error, pooling
import logging
import os
from config import Config

logger = logging.getLogger(__name__)

def _build_ssl_kwargs():
    """Returns optional TLS/SSL connection kwargs for cloud MySQL / TiDB Cloud."""
    ssl_mode = (Config.DB_SSL_MODE or "").upper()
    ssl_ca = Config.DB_SSL_CA or ""

    if not ssl_mode and not ssl_ca:
        return {}

    if ssl_mode == "DISABLED":
        return {"ssl_disabled": True}

    ssl_kwargs = {}
    if ssl_ca and os.path.exists(ssl_ca):
        ssl_kwargs["ssl_ca"] = ssl_ca
    else:
        try:
            import certifi
            ssl_kwargs["ssl_ca"] = certifi.where()
        except ImportError:
            pass

    if ssl_mode == "VERIFY_IDENTITY":
        ssl_kwargs["ssl_verify_cert"] = True
        ssl_kwargs["ssl_verify_identity"] = True
    elif ssl_mode == "VERIFY_CA":
        ssl_kwargs["ssl_verify_cert"] = True
        ssl_kwargs["ssl_verify_identity"] = False

    return ssl_kwargs

def get_db_connection():
    """
    Creates and returns a connection to the MySQL database.
    Caller is responsible for closing the connection.
    """
    try:
        connect_kwargs = {
            "host": Config.DB_HOST,
            "port": Config.DB_PORT,
            "user": Config.DB_USER,
            "password": Config.DB_PASSWORD,
            "database": Config.DB_NAME,
            "charset": "utf8mb4",
            "collation": "utf8mb4_unicode_ci",
            "autocommit": False,
            "connection_timeout": Config.DB_CONNECT_TIMEOUT,
        }
        connect_kwargs.update(_build_ssl_kwargs())
        connection = mysql.connector.connect(**connect_kwargs)
        return connection
    except Error as e:
        logger.error(f"Database connection error: {e}")
        return None

def test_connection():
    """Tests the MySQL connection and returns a tuple (success: bool, message: str)"""
    try:
        conn = get_db_connection()
        if conn and conn.is_connected():
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
            cursor.close()
            conn.close()
            return True, "Connected successfully to MySQL server."
        return False, "Failed to connect to database."
    except Error as e:
        return False, str(e)

def query_db(sql, args=(), one=False, commit=False):
    """
    Helper function to execute SQL queries with parameterized statements.
    Returns:
      - For SELECT: list of dicts or single dict (if one=True)
      - For INSERT: lastrowid
      - For UPDATE/DELETE: rowcount
    """
    conn = get_db_connection()
    if conn is None:
        raise ConnectionError("Could not establish a database connection.")
    
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(sql, args)
        if commit:
            conn.commit()
            last_id = cursor.lastrowid
            row_count = cursor.rowcount
            return last_id if last_id else row_count
        else:
            result = cursor.fetchall()
            return (result[0] if result else None) if one else result
    except Error as e:
        if commit:
            conn.rollback()
        logger.error(f"SQL Error on query '{sql}': {e}")
        raise e
    finally:
        cursor.close()
        conn.close()

def execute_script(file_path):
    """Executes a SQL script file containing multiple queries."""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"SQL script not found at {file_path}")
    
    # First ensure database exists (using SSL options when configured)
    raw_kwargs = {
        "host": Config.DB_HOST,
        "port": Config.DB_PORT,
        "user": Config.DB_USER,
        "password": Config.DB_PASSWORD,
        "charset": "utf8mb4",
        "collation": "utf8mb4_unicode_ci",
        "connection_timeout": Config.DB_CONNECT_TIMEOUT,
    }
    raw_kwargs.update(_build_ssl_kwargs())
    conn_raw = mysql.connector.connect(**raw_kwargs)
    raw_cursor = conn_raw.cursor()
    raw_cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{Config.DB_NAME}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    conn_raw.commit()
    raw_cursor.close()
    conn_raw.close()

    # Now run script on the database
    conn = get_db_connection()
    cursor = conn.cursor()
    with open(file_path, "r", encoding="utf-8") as f:
        sql = f.read()
    
    # Split queries by semicolon outside quotes or use cursor.execute multi=True
    statements = [stmt.strip() for stmt in sql.split(';') if stmt.strip()]
    for stmt in statements:
        if stmt:
            cursor.execute(stmt)
    conn.commit()
    cursor.close()
    conn.close()
    return True

