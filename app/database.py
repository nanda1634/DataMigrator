from sqlalchemy import create_engine, URL
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from cryptography.hazmat.primitives import serialization

# --- 1. Metadata Database Setup (Fixes the ImportError) ---
SQLALCHEMY_DATABASE_URL = "sqlite:///./metadata_repo.db"

engine_metadata = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine_metadata)

# This is the 'Base' that models.py is looking for
Base = declarative_base()

# --- 2. Connection Cache ---
_engines = {}

# --- 3. Utility Functions ---
def load_private_key_from_string(key_content: str, passphrase: str = None):
    p_key = serialization.load_pem_private_key(
        key_content.encode('utf-8'),
        password=passphrase.encode('utf-8') if passphrase else None
    )
    return p_key.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )

def get_engine(db_type, host, user, password=None, database=None, private_key_content=None, private_key_passphrase=None):
    # Unique key for caching engines
    connection_key = f"{db_type}://{user}@{host}/{database}"
    
    if connection_key in _engines:
        return _engines[connection_key]

    # Handle Snowflake
    if db_type == "snowflake":
        account = host.split('.')[0] if '.' in host else host
        
        if password:
            # Safely handles '@' in passwords
            connection_url = URL.create(
                drivername="snowflake",
                username=user,
                password=password,
                host=account,
                database=database,
                query={
                    "warehouse": "COMPUTE_WH", 
                    "role": "ACCOUNTADMIN",
                    "schema": "PUBLIC"
                }
            )
            engine = create_engine(connection_url)
        elif private_key_content:
            p_key_bytes = load_private_key_from_string(private_key_content, private_key_passphrase)
            engine = create_engine(
                f"snowflake://{user}@{account}/{database}/PUBLIC?warehouse=COMPUTE_WH",
                connect_args={"private_key": p_key_bytes, "account": account}
            )
        else:
            raise ValueError("Snowflake requires password or private key")

    # Handle PostgreSQL
    elif db_type == "postgresql":
        url = URL.create(
            drivername="postgresql+psycopg2",
            username=user,
            password=password,
            host=host,
            database=database
        )
        engine = create_engine(url, pool_pre_ping=True, pool_size=10, max_overflow=20)

    # Handle MySQL
    elif db_type == "mysql":
        url = URL.create(
            drivername="mysql+pymysql",
            username=user,
            password=password,
            host=host,
            database=database
        )
        engine = create_engine(url, pool_pre_ping=True, pool_size=10, max_overflow=20)

    # Handle MSSQL
    elif db_type == "mssql":
        clean_host = host.replace(":", ",") if ":" in host else host
        url = f"mssql+pyodbc://{user}:{password}@{clean_host}/{database}?driver=ODBC+Driver+17+for+SQL+Server"
        engine = create_engine(url, pool_pre_ping=True)

    else:
        raise ValueError(f"Unsupported database type: {db_type}")

    _engines[connection_key] = engine
    return engine