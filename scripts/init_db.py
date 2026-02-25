"""Initialize SQLite database with schema."""

import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.storage.sqlite_client import SQLiteClient
from src.storage.chroma_client import ChromaDBClient
from loguru import logger


def init_sqlite(db_path: str = "./data/ragbot.db"):
    """Initialize SQLite database."""
    logger.info(f"Initializing SQLite database at: {db_path}")

    # Ensure data directory exists
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    # Create client (will automatically load schema)
    with SQLiteClient(db_path) as client:
        logger.success(f"SQLite database initialized successfully: {db_path}")
        logger.info("Schema loaded and tables created")


def init_chroma(persist_directory: str = "./data/chroma_db"):
    """Initialize ChromaDB."""
    logger.info(f"Initializing ChromaDB at: {persist_directory}")

    # Ensure directory exists
    Path(persist_directory).mkdir(parents=True, exist_ok=True)

    # Create client (will automatically create collection)
    with ChromaDBClient(persist_directory) as client:
        stats = client.get_collection_stats()
        logger.success(f"ChromaDB initialized successfully: {persist_directory}")
        logger.info(f"Collection: {stats['name']}, Count: {stats['count']}")


def main():
    """Initialize both SQLite and ChromaDB."""
    logger.info("Starting database initialization...")

    try:
        init_sqlite()
        init_chroma()
        logger.success("All databases initialized successfully!")
        logger.info("You can now start using the ingestion pipeline.")

    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
