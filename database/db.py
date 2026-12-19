import os

from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()

# The default matches the postgres service defined in docker-compose.yml.
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://fraud:fraud@localhost:5432/fraud_detection",
)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
