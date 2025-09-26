
import os
import pyodbc
import threading
import logging
from typing import Optional, Any, List, Tuple
from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(level=logging.INFO)

class DatabaseConnection:
    """
    Handles connection to the database and provides query utilities with connection pooling.
    """
    _lock = threading.Lock()
    _instance = None
    _connection = None

    def __new__(cls, verbose: bool = False):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(DatabaseConnection, cls).__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self, verbose: bool = False):
        if self._initialized:
            return
        self.verbose = verbose
        self.connection_string = self._get_connection_string()
        self._initialized = True

    def _get_connection_string(self) -> str:
        environment = os.getenv("ENVIRONMENT", "test")
        if self.verbose:
            print(f"Using environment: {environment}")
            logging.info(f"Using environment: {environment}")
        if environment.lower() == "production":
            conn_string = os.environ.get("AZURE_SQL_PROD_CONNECTION_STRING")
        else:
            conn_string = os.environ.get("AZURE_SQL_TEST_CONNECTION_STRING")
        if not conn_string:
            raise ValueError(f"No connection string found for environment: {environment}")
        return conn_string

    def get_connection(self) -> pyodbc.Connection:
        """
        Returns a reusable database connection with automatic reconnection.
        """
        try:
            print(f"[DB CONNECTION] Checking database connection...")
            # Check if connection exists and is still valid
            if self._connection is None or not self._is_connection_valid():
                print(f"[DB CONNECTION] Creating new database connection...")
                print(f"[DB CONNECTION] Connection string (masked): {self.connection_string[:50]}...***")
                self._connection = pyodbc.connect(self.connection_string)
                print(f"[DB CONNECTION] Database connection established successfully")
                if self.verbose:
                    print("Database connection established.")
                    logging.info("Database connection established.")
            else:
                print(f"[DB CONNECTION] Reusing existing valid connection")
            return self._connection
        except Exception as e:
            print(f"[DB CONNECTION ERROR] Failed to connect to database: {e}")
            print(f"[DB CONNECTION ERROR] Error type: {type(e).__name__}")
            self._connection = None  # Reset connection on error
            raise ConnectionError(f"Error connecting to database: {e}")

    def _is_connection_valid(self) -> bool:
        """
        Check if the current connection is still valid.
        """
        try:
            if self._connection:
                cursor = self._connection.cursor()
                cursor.execute("SELECT 1")
                cursor.fetchone()
                return True
        except:
            pass
        return False

    def close_connection(self) -> None:
        """
        Close the current connection.
        """
        if self._connection:
            try:
                self._connection.close()
            except:
                pass
            finally:
                self._connection = None

    def get_all_coursedate_ids(self) -> List[Any]:
        """
        Returns all frontcore_ids from coursedates table.
        """
        query = (
            "SELECT id, frontcore_id, title "
            "FROM coursedates "
            "WHERE frontcore_id IS NOT NULL "
            "ORDER BY id"
        )
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query)
                results = cursor.fetchall()
                if self.verbose:
                    print(f"Fetched {len(results)} rows from coursedates.")
                    logging.info(f"Fetched {len(results)} rows from coursedates.")
                return results
        except Exception as e:
            raise RuntimeError(f"Error fetching coursedate ids: {e}")