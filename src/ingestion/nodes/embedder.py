"""Embedding node - generates vector embeddings for chunks."""

from typing import List
from loguru import logger

from sentence_transformers import SentenceTransformer

from src.ingestion.nodes.base import BaseNode
from src.ingestion.models.data_contracts import (
    Event,
    EventType,
    ChunkEmbedding,
    EmbeddingError
)
from src.config.settings import settings


class EmbedderNode(BaseNode):
    """
    Fourth node in the ingestion pipeline (runs parallel with KnowledgeExtractor).

    Generates vector embeddings for document chunks using sentence-transformers.

    Model: BAAI/bge-small-en-v1.5 (384 dimensions)
    - Lightweight and fast
    - Good quality for semantic search
    - Normalized embeddings for cosine similarity
    """

    def __init__(self):
        """Initialize embedding model."""
        logger.info(f"Loading embedding model: {settings.embedding_model}")

        try:
            self.model = SentenceTransformer(
                settings.embedding_model,
                device=settings.embedding_device
            )
            logger.success(
                f"Embedding model loaded: {settings.embedding_model} "
                f"(device: {settings.embedding_device})"
            )

        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            raise EmbeddingError(f"Model loading failed: {str(e)}") from e

    def process(self, input_event: Event) -> Event:
        """
        Process CHUNKS_CREATED event and generate embeddings.

        Args:
            input_event: Event with chunks in payload

        Returns:
            EMBEDDINGS_CREATED event with chunk embeddings
        """
        self.validate_input(input_event, EventType.CHUNKS_CREATED)

        chunks = input_event.payload["chunks"]
        document_id = input_event.payload["document_id"]
        user_id = input_event.payload["user_id"]
        filename = input_event.payload["filename"]

        logger.info(f"Generating embeddings for {len(chunks)} chunks from {filename}")

        try:
            # Extract chunk texts
            chunk_texts = [chunk["text"] for chunk in chunks]

            # Generate embeddings in batch
            embeddings = self.model.encode(
                chunk_texts,
                batch_size=settings.embedding_batch_size,
                show_progress_bar=len(chunk_texts) > 10,  # Show progress for large batches
                normalize_embeddings=True  # Normalize for cosine similarity
            )

            # Create ChunkEmbedding objects
            chunk_embeddings = []
            for chunk, embedding in zip(chunks, embeddings):
                chunk_emb = ChunkEmbedding(
                    chunk_id=chunk["chunk_id"],
                    document_id=document_id,
                    user_id=user_id,
                    text=chunk["text"],
                    embedding=embedding.tolist(),  # Convert numpy array to list
                    chunk_index=chunk["chunk_index"],
                    page_number=chunk.get("page_number"),
                    filename=filename
                )
                chunk_embeddings.append(chunk_emb)

            logger.success(
                f"Generated {len(chunk_embeddings)} embeddings "
                f"(dimension: {len(embeddings[0])})"
            )

            # Return EMBEDDINGS_CREATED event
            payload = input_event.payload.copy()
            payload["chunk_embeddings"] = [emb.model_dump() for emb in chunk_embeddings]
            payload["embedding_dimension"] = len(embeddings[0])

            return Event(
                type=EventType.EMBEDDINGS_CREATED,
                payload=payload
            )

        except Exception as e:
            logger.error(f"Embedding generation failed: {e}")
            raise EmbeddingError(f"Failed to generate embeddings: {str(e)}") from e
