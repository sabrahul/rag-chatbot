"""Pydantic data contracts for event-driven ingestion pipeline."""

import uuid
from enum import Enum
from typing import Dict, Any, List, Optional
from datetime import datetime
from pydantic import BaseModel, Field


# ==================== Event Types ====================

class EventType(str, Enum):
    """Event types in the ingestion workflow."""
    DOCUMENT_RECEIVED = "DOCUMENT_RECEIVED"
    TEXT_EXTRACTED = "TEXT_EXTRACTED"
    TEXT_CLEANED = "TEXT_CLEANED"
    CHUNKS_CREATED = "CHUNKS_CREATED"
    KNOWLEDGE_EXTRACTED = "KNOWLEDGE_EXTRACTED"
    EMBEDDINGS_CREATED = "EMBEDDINGS_CREATED"
    INGESTION_COMPLETED = "INGESTION_COMPLETED"
    INGESTION_FAILED = "INGESTION_FAILED"


# ==================== Base Event ====================

class Event(BaseModel):
    """
    Base event model for workflow communication.
    Each node consumes an event and emits a new event.
    """
    type: EventType
    payload: Dict[str, Any]
    metadata: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.now)


# ==================== Entity Models ====================

class Entity(BaseModel):
    """Named entity extracted from text."""
    name: str
    type: str  # PERSON, ORG, GPE, LOCATION, etc.
    confidence: float
    normalized_name: str


class Fact(BaseModel):
    """Atomic factual statement extracted from text."""
    fact_text: str
    confidence: float


class Relationship(BaseModel):
    """Relationship between entities (subject-predicate-object)."""
    subject: str
    relation: str
    object: str
    confidence: float


class Evidence(BaseModel):
    """Supporting text span for extracted knowledge."""
    text_span: str
    char_start: int
    char_end: int


# ==================== Document Chunk Models ====================

class DocumentChunk(BaseModel):
    """
    Document chunk with text and position metadata.
    Text is stored in ChromaDB, metadata in SQLite.
    """
    chunk_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    text: str
    chunk_index: int
    page_number: Optional[int] = None
    char_start: int
    char_end: int


class ChunkEmbedding(BaseModel):
    """Chunk with its vector embedding."""
    chunk_id: str
    document_id: str
    user_id: str
    text: str
    embedding: List[float]
    chunk_index: int
    page_number: Optional[int] = None
    filename: str


class ChunkKnowledge(BaseModel):
    """Structured knowledge extracted from a chunk."""
    chunk_id: str
    entities: List[Entity] = Field(default_factory=list)
    facts: List[Fact] = Field(default_factory=list)
    relationships: List[Relationship] = Field(default_factory=list)
    evidences: List[Evidence] = Field(default_factory=list)


# ==================== Ingestion Result ====================

class IngestionResult(BaseModel):
    """Result of the ingestion workflow."""
    success: bool
    document_id: Optional[str] = None
    error: Optional[str] = None
    chunks_created: int = 0
    entities_extracted: int = 0
    processing_time: Optional[float] = None


# ==================== Custom Exceptions ====================

class DuplicateDocumentError(Exception):
    """Raised when attempting to ingest a duplicate document."""

    def __init__(self, message: str, existing_document_id: str):
        super().__init__(message)
        self.existing_document_id = existing_document_id


class IngestionError(Exception):
    """Base exception for ingestion pipeline errors."""
    pass


class FileLoadError(IngestionError):
    """Raised when file loading fails."""
    pass


class EmbeddingError(IngestionError):
    """Raised when embedding generation fails."""
    pass


class StorageError(IngestionError):
    """Raised when storage operations fail."""
    pass
