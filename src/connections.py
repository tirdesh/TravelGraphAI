import streamlit as st
from neo4j import GraphDatabase
import snowflake.connector

class ConnectionManager:
    """
    Manages database connections for Neo4j and Snowflake.
    Provides static methods for connection initialization and management.
    """
    @staticmethod
    def get_neo4j_driver():
        """
        Initializes the Neo4j driver (not cached to avoid session issues).
        Creates a new driver instance for each call to prevent connection pooling issues.
        """
        try:
            uri = st.secrets["neo4j"]["uri"]
            user = st.secrets["neo4j"]["username"]
            password = st.secrets["neo4j"]["password"]
            driver = GraphDatabase.driver(uri, auth=(user, password))
            return driver
        except Exception as e:
            st.error(f"Failed to connect to Neo4j: {e}")
            return None

    @staticmethod
    @st.cache_resource
    def get_snowflake_connection():
        """
        Initializes and caches the Snowflake connection.
        Supports: Password, PAT token, or Key-pair authentication.
        """
        try:
            account = st.secrets["snowflake"]["account"]
            # Sanitize account if it's a full URL
            if account.startswith("https://"):
                account = account.replace("https://", "")
            if ".snowflakecomputing.com" in account:
                account = account.split(".snowflakecomputing.com")[0]

            # Priority 1: Key-pair authentication (recommended for service accounts)
            # Most secure method for production environments
            if "private_key_path" in st.secrets["snowflake"]:
                from cryptography.hazmat.backends import default_backend
                from cryptography.hazmat.primitives import serialization
                
                with open(st.secrets["snowflake"]["private_key_path"], "rb") as key_file:
                    private_key = serialization.load_pem_private_key(
                        key_file.read(),
                        password=None,  # Use password=b'your_password' if key is encrypted
                        backend=default_backend()
                    )
                
                pkb = private_key.private_bytes(
                    encoding=serialization.Encoding.DER,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=serialization.NoEncryption()
                )
                
                conn = snowflake.connector.connect(
                    user=st.secrets["snowflake"]["user"],
                    account=account,
                    private_key=pkb,
                    warehouse=st.secrets["snowflake"]["warehouse"],
                    database=st.secrets["snowflake"]["database"],
                    schema=st.secrets["snowflake"]["schema"]
                )
                return conn
            
            # Priority 2: PAT token
            elif "pat_token" in st.secrets["snowflake"] and st.secrets["snowflake"]["pat_token"]:
                conn = snowflake.connector.connect(
                    user=st.secrets["snowflake"]["user"],
                    token=st.secrets["snowflake"]["pat_token"],
                    authenticator="oauth",
                    account=account,
                    warehouse=st.secrets["snowflake"]["warehouse"],
                    database=st.secrets["snowflake"]["database"],
                    schema=st.secrets["snowflake"]["schema"]
                )
                return conn
            
            # Priority 3: Password (will require MFA if enabled)
            else:
                conn = snowflake.connector.connect(
                    user=st.secrets["snowflake"]["user"],
                    password=st.secrets["snowflake"]["password"],
                    account=account,
                    warehouse=st.secrets["snowflake"]["warehouse"],
                    database=st.secrets["snowflake"]["database"],
                    schema=st.secrets["snowflake"]["schema"]
                )
                return conn
                
        except Exception as e:
            st.error(f"Failed to connect to Snowflake: {e}")
            return None

def test_connections():
    """
    Test connections to Neo4j and Snowflake databases.
    Displays connection status and basic query results.
    """
    neo4j_driver = ConnectionManager.get_neo4j_driver()
    if neo4j_driver:
        st.success("✅ Neo4j Connected Successfully!")
        with neo4j_driver.session() as session:
            result = session.run("RETURN 1 AS num")
            st.info(f"Neo4j Test Query Result: {result.single()['num']}")

    snow_conn = ConnectionManager.get_snowflake_connection()
    if snow_conn:
        st.success("✅ Snowflake Connected Successfully!")
        cur = snow_conn.cursor()
        cur.execute("SELECT CURRENT_VERSION()")
        st.info(f"Snowflake Version: {cur.fetchone()[0]}")
