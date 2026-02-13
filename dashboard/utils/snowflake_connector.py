"""
Snowflake connection utility for the DataFlow Pro Analytics dashboard.

Supports configuration via environment variables or Streamlit secrets.
Provides query execution with pandas DataFrame results and connection caching.
"""

import os
import logging
from typing import Optional

import pandas as pd
import streamlit as st

try:
    import snowflake.connector
    SNOWFLAKE_AVAILABLE = True
except ImportError:
    SNOWFLAKE_AVAILABLE = False

logger = logging.getLogger(__name__)


class SnowflakeConnection:
    """Manages a Snowflake database connection with caching and context manager support."""

    def __init__(
        self,
        account: Optional[str] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
        warehouse: Optional[str] = None,
        database: Optional[str] = None,
        schema: Optional[str] = None,
        role: Optional[str] = None,
    ):
        self.account = account or self._get_config("SNOWFLAKE_ACCOUNT")
        self.user = user or self._get_config("SNOWFLAKE_USER")
        self.password = password or self._get_config("SNOWFLAKE_PASSWORD")
        self.warehouse = warehouse or self._get_config("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH")
        self.database = database or self._get_config("SNOWFLAKE_DATABASE", "ECOMMERCE")
        self.schema = schema or self._get_config("SNOWFLAKE_SCHEMA", "ANALYTICS")
        self.role = role or self._get_config("SNOWFLAKE_ROLE", "TRANSFORM_ROLE")
        self._connection = None

    @staticmethod
    def _get_config(key: str, default: Optional[str] = None) -> Optional[str]:
        """Retrieve configuration from environment variables or Streamlit secrets."""
        # Try environment variables first
        value = os.environ.get(key)
        if value:
            return value

        # Try Streamlit secrets
        try:
            secrets = st.secrets.get("snowflake", {})
            secret_key = key.replace("SNOWFLAKE_", "").lower()
            value = secrets.get(secret_key)
            if value:
                return value
        except Exception:
            pass

        return default

    def connect(self):
        """Establish a connection to Snowflake."""
        if not SNOWFLAKE_AVAILABLE:
            raise ImportError(
                "snowflake-connector-python is not installed. "
                "Install it with: pip install snowflake-connector-python"
            )

        if not all([self.account, self.user, self.password]):
            raise ValueError(
                "Snowflake credentials are not fully configured. "
                "Set SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER, and SNOWFLAKE_PASSWORD "
                "as environment variables or in .streamlit/secrets.toml."
            )

        try:
            self._connection = snowflake.connector.connect(
                account=self.account,
                user=self.user,
                password=self.password,
                warehouse=self.warehouse,
                database=self.database,
                schema=self.schema,
                role=self.role,
                insecure_mode=True,
            )
            logger.info("Successfully connected to Snowflake.")
            return self._connection
        except Exception as e:
            logger.error("Failed to connect to Snowflake: %s", e)
            raise

    def close(self):
        """Close the Snowflake connection."""
        if self._connection:
            try:
                self._connection.close()
                logger.info("Snowflake connection closed.")
            except Exception as e:
                logger.warning("Error closing Snowflake connection: %s", e)
            finally:
                self._connection = None

    @property
    def connection(self):
        """Return the active connection, creating one if needed."""
        if self._connection is None or self._connection.is_closed():
            self.connect()
        return self._connection

    def execute_query(self, query: str, params: Optional[dict] = None) -> pd.DataFrame:
        """
        Execute a SQL query and return the results as a pandas DataFrame.

        Args:
            query: SQL query string.
            params: Optional dictionary of query parameters.

        Returns:
            A pandas DataFrame containing the query results.
        """
        try:
            cursor = self.connection.cursor()
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            columns = [desc[0].lower() for desc in cursor.description] if cursor.description else []
            rows = cursor.fetchall()
            cursor.close()
            df = pd.DataFrame(rows, columns=columns)
            # Convert Decimal columns to float for pandas compatibility
            for col in df.columns:
                if df[col].dtype == object and len(df) > 0:
                    from decimal import Decimal
                    if isinstance(df[col].iloc[0], Decimal):
                        df[col] = df[col].astype(float)
            return df
        except Exception as e:
            logger.error("Query execution failed: %s", e)
            raise

    def __enter__(self):
        """Context manager entry: establish connection."""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit: close connection."""
        self.close()
        return False


@st.cache_resource
def get_snowflake_connection() -> Optional[SnowflakeConnection]:
    """
    Return a cached SnowflakeConnection instance.

    Returns None if credentials are not configured, allowing the dashboard
    to fall back to demo mode.
    """
    conn = SnowflakeConnection()
    if not all([conn.account, conn.user, conn.password]):
        logger.warning(
            "Snowflake credentials not configured. Running in demo mode."
        )
        return None
    try:
        conn.connect()
        return conn
    except Exception as e:
        logger.warning("Could not connect to Snowflake: %s. Running in demo mode.", e)
        return None


def is_demo_mode() -> bool:
    """Check whether the dashboard is running in demo mode (no Snowflake)."""
    conn = get_snowflake_connection()
    return conn is None
