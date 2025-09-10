
import os
import pyodbc
from typing import Optional, Any, List, Tuple
from dotenv import load_dotenv

load_dotenv()

class DatabaseConnection:
    """
    Handles connection to the database and provides query utilities.
    """
    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.connection_string = self._get_connection_string()

    def _get_connection_string(self) -> str:
        environment = os.getenv("ENVIRONMENT", "test")
        if self.verbose:
            print(f"Using environment: {environment}")
        if environment.lower() == "production":
            conn_string = os.environ.get("AZURE_SQL_PROD_CONNECTION_STRING")
        else:
            conn_string = os.environ.get("AZURE_SQL_TEST_CONNECTION_STRING")
        if self.verbose:
            print(f"Connection string for {environment} environment: {conn_string}")
        if not conn_string:
            raise ValueError(f"No connection string found for environment: {environment}")
        return conn_string

    def get_connection(self) -> pyodbc.Connection:
        """
        Returns a new database connection.
        """
        try:
            conn = pyodbc.connect(self.connection_string)
            if self.verbose:
                print("Database connection established.")
            return conn
        except Exception as e:
            raise ConnectionError(f"Error connecting to database: {e}")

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
                return results
        except Exception as e:
            raise RuntimeError(f"Error fetching coursedate ids: {e}")