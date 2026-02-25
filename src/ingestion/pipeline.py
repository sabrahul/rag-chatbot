"""Pipeline factory - creates and wires the complete ingestion pipeline."""

from loguru import logger

from src.ingestion.orchestrator import IngestionOrchestrator
from src.ingestion.models.data_contracts import EventType, IngestionResult
from src.ingestion.nodes.file_loader import FileLoaderNode
from src.ingestion.nodes.text_cleaner import TextCleanerNode
from src.ingestion.nodes.chunker import ChunkerNode
from src.ingestion.nodes.embedder import EmbedderNode
from src.ingestion.nodes.knowledge_extractor import KnowledgeExtractorNode
from src.ingestion.nodes.storage import StorageNode
from src.storage.chroma_client import ChromaDBClient
from src.storage.sqlite_client import SQLiteClient
from src.config.settings import settings


def create_ingestion_pipeline() -> IngestionOrchestrator:
    """
    Create and wire the complete ingestion pipeline.

    Workflow:
    DOCUMENT_RECEIVED → FILE_LOADER → TEXT_EXTRACTED
    TEXT_EXTRACTED → TEXT_CLEANER → TEXT_CLEANED
    TEXT_CLEANED → CHUNKER → CHUNKS_CREATED
    CHUNKS_CREATED → EMBEDDER → EMBEDDINGS_CREATED
    CHUNKS_CREATED → KNOWLEDGE_EXTRACTOR → KNOWLEDGE_EXTRACTED
    EMBEDDINGS_CREATED → STORAGE → INGESTION_COMPLETED

    Returns:
        Configured IngestionOrchestrator ready to process documents
    """
    logger.info("Creating ingestion pipeline...")

    # Initialize storage clients
    chroma_client = ChromaDBClient(persist_directory=settings.chroma_persist_dir)
    sqlite_client = SQLiteClient(db_path=settings.sqlite_db_path)

    # Initialize all nodes
    file_loader = FileLoaderNode(sqlite_client=sqlite_client)
    text_cleaner = TextCleanerNode()
    chunker = ChunkerNode()
    embedder = EmbedderNode()
    knowledge_extractor = KnowledgeExtractorNode()
    storage = StorageNode(
        chroma_client=chroma_client,
        sqlite_client=sqlite_client
    )

    # Create orchestrator and register nodes
    orchestrator = IngestionOrchestrator()

    # Register nodes in workflow order
    orchestrator.register_node(EventType.DOCUMENT_RECEIVED, file_loader)
    orchestrator.register_node(EventType.TEXT_EXTRACTED, text_cleaner)
    orchestrator.register_node(EventType.TEXT_CLEANED, chunker)
    orchestrator.register_node(EventType.CHUNKS_CREATED, embedder)
    orchestrator.register_node(EventType.EMBEDDINGS_CREATED, knowledge_extractor)
    orchestrator.register_node(EventType.KNOWLEDGE_EXTRACTED, storage)

    # Note: In sequential workflow, knowledge extractor processes EMBEDDINGS_CREATED
    # For parallel processing, would need to merge EMBEDDINGS + KNOWLEDGE before storage

    logger.success("Ingestion pipeline created successfully")
    logger.info(f"Storage: {settings.chroma_persist_dir}, {settings.sqlite_db_path}")
    logger.info(f"Embedding model: {settings.embedding_model}")

    return orchestrator


def ingest_document(file_path: str, user_id: str) -> IngestionResult:
    """
    Convenience function to ingest a single document.

    Args:
        file_path: Path to the document file
        user_id: User identifier

    Returns:
        IngestionResult with status and document_id

    Example:
        >>> result = ingest_document("./data/uploads/report.pdf", "user-123")
        >>> if result.success:
        ...     print(f"Document ingested: {result.document_id}")
        ... else:
        ...     print(f"Ingestion failed: {result.error}")
    """
    pipeline = create_ingestion_pipeline()
    result = pipeline.start_ingestion(file_path, user_id)
    return result
