"""SQLite client for storing document metadata and structured knowledge."""

import sqlite3
import json
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime
from loguru import logger


class SQLiteClient:
    """
    SQLite database client for RAG document ingestion pipeline.

    Stores:
    - Document metadata
    - Chunk metadata (text stored in ChromaDB)
    - Extracted knowledge (entities, facts, relationships, evidences)
    - Workflow state for resume capability
    """

    def __init__(self, db_path: str = "./data/ragbot.db"):
        """
        Initialize SQLite client and load schema.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row  # Return rows as dictionaries
        self._init_schema()
        logger.info(f"SQLite client initialized: {db_path}")

    def _init_schema(self):
        """Load and execute schema.sql to initialize database tables."""
        schema_path = Path(__file__).parent / "schema.sql"
        with open(schema_path, 'r') as f:
            schema_sql = f.read()

        # Execute schema (handles CREATE TABLE IF NOT EXISTS)
        self.conn.executescript(schema_sql)
        self.conn.commit()
        logger.debug("Database schema initialized")

    # ==================== Document Operations ====================

    def insert_document(
        self,
        document_id: str,
        user_id: str,
        filename: str,
        file_type: str,
        file_size: int,
        checksum: str
    ) -> None:
        """
        Insert document metadata.

        Args:
            document_id: Unique document identifier
            user_id: User who uploaded the document
            filename: Original filename
            file_type: File extension (pdf, docx, etc.)
            file_size: File size in bytes
            checksum: SHA-256 checksum for deduplication
        """
        self.conn.execute(
            """
            INSERT INTO documents (id, user_id, filename, file_type, file_size, checksum)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (document_id, user_id, filename, file_type, file_size, checksum)
        )
        self.conn.commit()
        logger.debug(f"Inserted document: {document_id} for user: {user_id}")

    def get_document(self, document_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve document by ID."""
        cursor = self.conn.execute(
            "SELECT * FROM documents WHERE id = ?",
            (document_id,)
        )
        row = cursor.fetchone()
        return dict(row) if row else None

    def get_document_by_checksum(self, checksum: str, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Check if document with same checksum exists for this user.
        Used for duplicate detection.
        """
        cursor = self.conn.execute(
            "SELECT * FROM documents WHERE checksum = ? AND user_id = ?",
            (checksum, user_id)
        )
        row = cursor.fetchone()
        return dict(row) if row else None

    def get_user_documents(self, user_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Get all documents for a user."""
        cursor = self.conn.execute(
            """
            SELECT * FROM documents
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (user_id, limit)
        )
        return [dict(row) for row in cursor.fetchall()]

    def delete_document(self, document_id: str) -> None:
        """
        Delete document and all related data (cascading delete).
        This removes chunks, entities, facts, relationships, evidences.
        """
        self.conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
        self.conn.commit()
        logger.info(f"Deleted document: {document_id}")

    # ==================== Chunk Operations ====================

    def insert_chunks(self, chunks: List[Dict[str, Any]]) -> None:
        """
        Insert multiple chunk metadata records.

        Args:
            chunks: List of chunk dictionaries with keys:
                - id, document_id, chunk_index, page_number, char_start, char_end
        """
        self.conn.executemany(
            """
            INSERT INTO document_chunks (id, document_id, chunk_index, page_number, char_start, char_end)
            VALUES (:id, :document_id, :chunk_index, :page_number, :char_start, :char_end)
            """,
            chunks
        )
        self.conn.commit()
        logger.debug(f"Inserted {len(chunks)} chunks")

    def get_document_chunks(self, document_id: str) -> List[Dict[str, Any]]:
        """Get all chunks for a document."""
        cursor = self.conn.execute(
            """
            SELECT * FROM document_chunks
            WHERE document_id = ?
            ORDER BY chunk_index
            """,
            (document_id,)
        )
        return [dict(row) for row in cursor.fetchall()]

    # ==================== Entity Operations ====================

    def insert_or_get_entity(self, name: str, entity_type: str, normalized_name: str) -> str:
        """
        Insert entity or return existing entity ID if already exists.
        Handles deduplication based on normalized_name + type.

        Returns:
            entity_id: ID of inserted or existing entity
        """
        # Try to get existing entity
        cursor = self.conn.execute(
            "SELECT id FROM entities WHERE normalized_name = ? AND type = ?",
            (normalized_name, entity_type)
        )
        row = cursor.fetchone()

        if row:
            return row[0]

        # Insert new entity
        import uuid
        entity_id = str(uuid.uuid4())
        self.conn.execute(
            """
            INSERT INTO entities (id, name, type, normalized_name)
            VALUES (?, ?, ?, ?)
            """,
            (entity_id, name, entity_type, normalized_name)
        )
        self.conn.commit()
        return entity_id

    def insert_chunk_entities(self, chunk_id: str, entities: List[Dict[str, Any]]) -> None:
        """
        Associate entities with a chunk.

        Args:
            chunk_id: Chunk identifier
            entities: List of dicts with keys: entity_id, confidence_score
        """
        data = [(chunk_id, e['entity_id'], e['confidence_score']) for e in entities]
        self.conn.executemany(
            """
            INSERT OR REPLACE INTO chunk_entities (chunk_id, entity_id, confidence_score)
            VALUES (?, ?, ?)
            """,
            data
        )
        self.conn.commit()

    def get_entities_for_document(self, document_id: str) -> List[Dict[str, Any]]:
        """Get all unique entities extracted from a document."""
        cursor = self.conn.execute(
            """
            SELECT DISTINCT e.id, e.name, e.type, e.normalized_name
            FROM entities e
            JOIN chunk_entities ce ON e.id = ce.entity_id
            JOIN document_chunks dc ON ce.chunk_id = dc.id
            WHERE dc.document_id = ?
            """,
            (document_id,)
        )
        return [dict(row) for row in cursor.fetchall()]

    # ==================== Fact Operations ====================

    def insert_facts(self, facts: List[Dict[str, Any]]) -> None:
        """
        Insert facts extracted from chunks.

        Args:
            facts: List of dicts with keys: id, chunk_id, fact_text, confidence_score
        """
        self.conn.executemany(
            """
            INSERT INTO facts (id, chunk_id, fact_text, confidence_score)
            VALUES (:id, :chunk_id, :fact_text, :confidence_score)
            """,
            facts
        )
        self.conn.commit()

    def get_facts_for_chunk(self, chunk_id: str) -> List[Dict[str, Any]]:
        """Get all facts extracted from a specific chunk."""
        cursor = self.conn.execute(
            "SELECT * FROM facts WHERE chunk_id = ?",
            (chunk_id,)
        )
        return [dict(row) for row in cursor.fetchall()]

    # ==================== Relationship Operations ====================

    def insert_relationships(self, relationships: List[Dict[str, Any]]) -> None:
        """
        Insert relationships between entities.

        Args:
            relationships: List of dicts with keys:
                - id, subject_entity_id, object_entity_id, relation_type, chunk_id, confidence_score
        """
        self.conn.executemany(
            """
            INSERT INTO relationships
            (id, subject_entity_id, object_entity_id, relation_type, chunk_id, confidence_score)
            VALUES (:id, :subject_entity_id, :object_entity_id, :relation_type, :chunk_id, :confidence_score)
            """,
            relationships
        )
        self.conn.commit()

    def get_relationships_for_entity(self, entity_id: str) -> List[Dict[str, Any]]:
        """Get all relationships involving an entity (as subject or object)."""
        cursor = self.conn.execute(
            """
            SELECT * FROM relationships
            WHERE subject_entity_id = ? OR object_entity_id = ?
            """,
            (entity_id, entity_id)
        )
        return [dict(row) for row in cursor.fetchall()]

    # ==================== Evidence Operations ====================

    def insert_evidences(self, evidences: List[Dict[str, Any]]) -> None:
        """
        Insert evidence text spans.

        Args:
            evidences: List of dicts with keys: id, chunk_id, text_span, char_start, char_end
        """
        self.conn.executemany(
            """
            INSERT INTO evidences (id, chunk_id, text_span, char_start, char_end)
            VALUES (:id, :chunk_id, :text_span, :char_start, :char_end)
            """,
            evidences
        )
        self.conn.commit()

    # ==================== Workflow State Operations ====================

    def save_checkpoint(self, document_id: str, user_id: str, event_type: str, payload: Dict[str, Any]) -> None:
        """
        Save workflow state for resume capability.

        Args:
            document_id: Document being processed
            user_id: User ID
            event_type: Current event type in workflow
            payload: Event payload as dictionary
        """
        payload_json = json.dumps(payload)
        self.conn.execute(
            """
            INSERT OR REPLACE INTO workflow_state (document_id, user_id, current_event, payload, updated_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (document_id, user_id, event_type, payload_json, datetime.now().isoformat())
        )
        self.conn.commit()
        logger.debug(f"Saved checkpoint for document: {document_id}, event: {event_type}")

    def get_checkpoint(self, document_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve last workflow checkpoint for a document."""
        cursor = self.conn.execute(
            "SELECT * FROM workflow_state WHERE document_id = ?",
            (document_id,)
        )
        row = cursor.fetchone()
        if row:
            result = dict(row)
            result['payload'] = json.loads(result['payload'])
            return result
        return None

    def delete_checkpoint(self, document_id: str) -> None:
        """Remove workflow checkpoint after successful completion."""
        self.conn.execute("DELETE FROM workflow_state WHERE document_id = ?", (document_id,))
        self.conn.commit()

    # ==================== Utility Methods ====================

    def close(self):
        """Close database connection."""
        self.conn.close()
        logger.info("SQLite connection closed")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
