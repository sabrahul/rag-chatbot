"""Test script for document ingestion pipeline."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from loguru import logger
from src.ingestion.pipeline import ingest_document
from src.storage.chroma_client import ChromaDBClient
from src.storage.sqlite_client import SQLiteClient
from src.config.settings import settings


def test_ingestion():
    """Test the ingestion pipeline with a sample document."""
    logger.info("=" * 80)
    logger.info("RAG Document Ingestion Pipeline - Test")
    logger.info("=" * 80)

    # Sample document path
    sample_file = "./data/uploads/sample_document.txt"
    test_user_id = "test-user-123"

    logger.info(f"Test file: {sample_file}")
    logger.info(f"Test user: {test_user_id}")
    logger.info("")

    # Check if file exists
    if not Path(sample_file).exists():
        logger.error(f"Sample file not found: {sample_file}")
        logger.info("Please create a test file at that location")
        return

    try:
        # Run ingestion
        logger.info("Starting ingestion...")
        result = ingest_document(sample_file, test_user_id)

        # Display results
        logger.info("")
        logger.info("=" * 80)
        logger.info("INGESTION RESULTS")
        logger.info("=" * 80)

        if result.success:
            logger.success(f"✓ Ingestion successful!")
            logger.info(f"  Document ID: {result.document_id}")
            logger.info(f"  Chunks created: {result.chunks_created}")
            logger.info(f"  Entities extracted: {result.entities_extracted}")
            logger.info(f"  Processing time: {result.processing_time:.2f}s")

            # Verify storage
            logger.info("")
            logger.info("=" * 80)
            logger.info("STORAGE VERIFICATION")
            logger.info("=" * 80)

            # Check ChromaDB
            chroma_client = ChromaDBClient(persist_directory=settings.chroma_persist_dir)
            stats = chroma_client.get_collection_stats()
            logger.info(f"✓ ChromaDB: {stats['count']} total chunks in collection")

            # Check SQLite
            sqlite_client = SQLiteClient(db_path=settings.sqlite_db_path)
            doc = sqlite_client.get_document(result.document_id)
            logger.info(f"✓ SQLite: Document metadata stored")
            logger.info(f"  Filename: {doc['filename']}")
            logger.info(f"  File type: {doc['file_type']}")
            logger.info(f"  Checksum: {doc['checksum'][:16]}...")

            # Get chunks
            chunks = sqlite_client.get_document_chunks(result.document_id)
            logger.info(f"✓ SQLite: {len(chunks)} chunk metadata records")

            # Get entities
            entities = sqlite_client.get_entities_for_document(result.document_id)
            logger.info(f"✓ SQLite: {len(entities)} unique entities extracted")

            if entities:
                logger.info(f"  Sample entities:")
                for entity in entities[:10]:
                    logger.info(f"    - {entity['name']} ({entity['type']})")

            # Test retrieval
            logger.info("")
            logger.info("=" * 80)
            logger.info("RETRIEVAL TEST")
            logger.info("=" * 80)

            # Get a sample chunk's embedding and query
            chunk_data = chroma_client.get_chunks_by_document(
                document_id=result.document_id,
                user_id=test_user_id
            )

            if chunk_data['ids']:
                logger.info(f"Retrieved {len(chunk_data['ids'])} chunks from ChromaDB")
                logger.info(f"Sample chunk text (first 200 chars):")
                logger.info(f"  {chunk_data['documents'][0][:200]}...")

            logger.info("")
            logger.success("=" * 80)
            logger.success("ALL TESTS PASSED!")
            logger.success("=" * 80)

        else:
            logger.error(f"✗ Ingestion failed: {result.error}")

    except Exception as e:
        logger.exception(f"Test failed with exception: {e}")
        sys.exit(1)


if __name__ == "__main__":
    test_ingestion()
