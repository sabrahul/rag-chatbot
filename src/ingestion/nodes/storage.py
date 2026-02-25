"""Storage node - persists data to ChromaDB and SQLite."""

import uuid
from typing import List, Dict, Any
from loguru import logger

from src.ingestion.nodes.base import BaseNode
from src.ingestion.models.data_contracts import (
    Event,
    EventType,
    StorageError
)
from src.storage.chroma_client import ChromaDBClient
from src.storage.sqlite_client import SQLiteClient


class StorageNode(BaseNode):
    """
    Final node in the ingestion pipeline.

    Persists data to dual storage:
    1. ChromaDB: Chunk text + embeddings + metadata
    2. SQLite: Document metadata + chunk metadata + extracted knowledge

    Storage strategy:
    - Chunk TEXT stored only in ChromaDB (no redundancy)
    - SQLite stores chunk metadata (positions, indices) and knowledge graph
    - Both enforce multi-user isolation via user_id

    On success, emits INGESTION_COMPLETED event.
    """

    def __init__(self, chroma_client: ChromaDBClient, sqlite_client: SQLiteClient):
        """
        Initialize storage node.

        Args:
            chroma_client: ChromaDB client for vector storage
            sqlite_client: SQLite client for metadata storage
        """
        self.chroma_client = chroma_client
        self.sqlite_client = sqlite_client

    def process(self, input_event: Event) -> Event:
        """
        Process KNOWLEDGE_EXTRACTED event and persist to storage.

        Args:
            input_event: Event with chunk_embeddings and chunk_knowledge

        Returns:
            INGESTION_COMPLETED event on success

        Raises:
            StorageError: If storage operations fail
        """
        self.validate_input(input_event, EventType.KNOWLEDGE_EXTRACTED)

        document_id = input_event.payload["document_id"]
        user_id = input_event.payload["user_id"]
        filename = input_event.payload["filename"]

        logger.info(f"Storing document {document_id} to ChromaDB and SQLite")

        try:
            # Extract data from payload
            chunk_embeddings = input_event.payload["chunk_embeddings"]
            chunks = input_event.payload["chunks"]
            chunk_knowledge = input_event.payload.get("chunk_knowledge", [])

            # 1. Store to ChromaDB (embeddings + chunk text)
            self._store_to_chroma(chunk_embeddings, user_id)

            # 2. Store to SQLite (metadata + knowledge)
            self._store_to_sqlite(
                document_id=document_id,
                user_id=user_id,
                filename=input_event.payload["filename"],
                file_type=input_event.payload["file_type"],
                file_size=input_event.payload["file_size"],
                checksum=input_event.payload["checksum"],
                chunks=chunks,
                chunk_knowledge=chunk_knowledge
            )

            logger.success(
                f"Document {document_id} stored successfully: "
                f"{len(chunk_embeddings)} chunks, "
                f"{input_event.payload.get('total_entities', 0)} entities"
            )

            # Return INGESTION_COMPLETED event
            return Event(
                type=EventType.INGESTION_COMPLETED,
                payload={
                    "document_id": document_id,
                    "user_id": user_id,
                    "filename": filename,
                    "chunks_created": len(chunk_embeddings),
                    "entities_extracted": input_event.payload.get("total_entities", 0)
                }
            )

        except Exception as e:
            logger.error(f"Storage failed for document {document_id}: {e}")
            raise StorageError(f"Failed to store document: {str(e)}") from e

    def _store_to_chroma(self, chunk_embeddings: List[Dict[str, Any]], user_id: str) -> None:
        """
        Store chunk embeddings to ChromaDB.

        Args:
            chunk_embeddings: List of chunk embedding dictionaries
            user_id: User ID for metadata
        """
        logger.debug(f"Storing {len(chunk_embeddings)} chunks to ChromaDB")

        # Prepare data for ChromaDB
        chunk_ids = [emb["chunk_id"] for emb in chunk_embeddings]
        embeddings = [emb["embedding"] for emb in chunk_embeddings]
        documents = [emb["text"] for emb in chunk_embeddings]

        metadatas = [
            {
                "user_id": user_id,
                "document_id": emb["document_id"],
                "chunk_index": emb["chunk_index"],
                "page_number": emb.get("page_number"),
                "source": emb["filename"]
            }
            for emb in chunk_embeddings
        ]

        # Store to ChromaDB
        self.chroma_client.add_chunks(
            chunk_ids=chunk_ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas
        )

        logger.debug(f"Successfully stored {len(chunk_ids)} chunks to ChromaDB")

    def _store_to_sqlite(
        self,
        document_id: str,
        user_id: str,
        filename: str,
        file_type: str,
        file_size: int,
        checksum: str,
        chunks: List[Dict[str, Any]],
        chunk_knowledge: List[Dict[str, Any]]
    ) -> None:
        """
        Store metadata and knowledge to SQLite.

        Args:
            document_id: Document identifier
            user_id: User ID
            filename: Original filename
            file_type: File extension
            file_size: File size in bytes
            checksum: SHA-256 checksum
            chunks: List of chunk metadata
            chunk_knowledge: List of extracted knowledge per chunk
        """
        logger.debug(f"Storing metadata to SQLite for document {document_id}")

        # 1. Insert document metadata
        self.sqlite_client.insert_document(
            document_id=document_id,
            user_id=user_id,
            filename=filename,
            file_type=file_type,
            file_size=file_size,
            checksum=checksum
        )

        # 2. Insert chunk metadata (without text - that's in ChromaDB)
        chunk_metadata = [
            {
                "id": chunk["chunk_id"],
                "document_id": document_id,
                "chunk_index": chunk["chunk_index"],
                "page_number": chunk.get("page_number"),
                "char_start": chunk["char_start"],
                "char_end": chunk["char_end"]
            }
            for chunk in chunks
        ]
        self.sqlite_client.insert_chunks(chunk_metadata)

        # 3. Insert extracted knowledge
        if chunk_knowledge:
            self._store_knowledge(chunk_knowledge)

        # 4. Save workflow checkpoint (for resume capability)
        self.sqlite_client.save_checkpoint(
            document_id=document_id,
            user_id=user_id,
            event_type=EventType.INGESTION_COMPLETED.value,
            payload={"status": "completed", "document_id": document_id}
        )

        logger.debug(f"Successfully stored metadata to SQLite")

    def _store_knowledge(self, chunk_knowledge: List[Dict[str, Any]]) -> None:
        """
        Store extracted knowledge (entities, facts, relationships) to SQLite.

        Args:
            chunk_knowledge: List of ChunkKnowledge dictionaries
        """
        total_entities = 0

        for ck in chunk_knowledge:
            chunk_id = ck["chunk_id"]
            entities = ck.get("entities", [])

            # Insert entities and link to chunk
            if entities:
                chunk_entity_links = []

                for entity in entities:
                    # Insert or get existing entity (handles deduplication)
                    entity_id = self.sqlite_client.insert_or_get_entity(
                        name=entity["name"],
                        entity_type=entity["type"],
                        normalized_name=entity["normalized_name"]
                    )

                    # Create chunk-entity link
                    chunk_entity_links.append({
                        "entity_id": entity_id,
                        "confidence_score": entity["confidence"]
                    })
                    total_entities += 1

                # Insert chunk-entity associations
                if chunk_entity_links:
                    self.sqlite_client.insert_chunk_entities(chunk_id, chunk_entity_links)

            # Insert facts (future enhancement)
            facts = ck.get("facts", [])
            if facts:
                fact_records = [
                    {
                        "id": str(uuid.uuid4()),
                        "chunk_id": chunk_id,
                        "fact_text": fact["fact_text"],
                        "confidence_score": fact["confidence"]
                    }
                    for fact in facts
                ]
                self.sqlite_client.insert_facts(fact_records)

            # Insert relationships (future enhancement)
            # Insert evidences (future enhancement)

        logger.debug(f"Stored {total_entities} entities to SQLite")
