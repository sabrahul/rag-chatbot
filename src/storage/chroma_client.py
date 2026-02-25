"""ChromaDB client for vector storage and semantic retrieval."""

import chromadb
from chromadb.config import Settings
from typing import List, Dict, Any, Optional
from loguru import logger


class ChromaDBClient:
    """
    ChromaDB client for RAG document ingestion pipeline.

    Stores:
    - Chunk text
    - Vector embeddings
    - Metadata for multi-user isolation and filtering
    """

    def __init__(self, persist_directory: str = "./data/chroma_db"):
        """
        Initialize ChromaDB client with persistent storage.

        Args:
            persist_directory: Directory for ChromaDB persistent storage
        """
        self.persist_directory = persist_directory

        # Initialize persistent client
        self.client = chromadb.PersistentClient(
            path=persist_directory,
            settings=Settings(
                anonymized_telemetry=False,
                allow_reset=True
            )
        )

        # Get or create collection for document chunks
        self.collection = self.client.get_or_create_collection(
            name="document_chunks",
            metadata={"hnsw:space": "cosine"}  # Use cosine similarity
        )

        logger.info(f"ChromaDB client initialized: {persist_directory}")
        logger.debug(f"Collection 'document_chunks' ready. Count: {self.collection.count()}")

    def add_chunks(
        self,
        chunk_ids: List[str],
        embeddings: List[List[float]],
        documents: List[str],
        metadatas: List[Dict[str, Any]]
    ) -> None:
        """
        Add chunk embeddings to ChromaDB.

        Args:
            chunk_ids: List of unique chunk identifiers
            embeddings: List of embedding vectors
            documents: List of chunk texts
            metadatas: List of metadata dictionaries, each containing:
                - user_id: For multi-user isolation (REQUIRED)
                - document_id: Source document
                - chunk_index: Position in document
                - page_number: Page number (if applicable)
                - source: Original filename
        """
        # Validate that all metadatas have user_id
        for i, metadata in enumerate(metadatas):
            if 'user_id' not in metadata:
                raise ValueError(f"Metadata at index {i} missing required 'user_id' field")

        self.collection.add(
            ids=chunk_ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas
        )

        logger.info(f"Added {len(chunk_ids)} chunks to ChromaDB")
        logger.debug(f"Total chunks in collection: {self.collection.count()}")

    def query(
        self,
        query_embedding: List[float],
        user_id: str,
        top_k: int = 5,
        document_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Query ChromaDB for similar chunks with multi-user isolation.

        Args:
            query_embedding: Query vector embedding
            user_id: User ID for filtering (ensures user isolation)
            top_k: Number of results to return
            document_id: Optional filter by specific document

        Returns:
            Dictionary with keys: ids, documents, metadatas, distances
        """
        # Build where filter for user isolation
        where_filter = {"user_id": {"$eq": user_id}}

        # Optionally filter by document_id
        if document_id:
            where_filter = {
                "$and": [
                    {"user_id": {"$eq": user_id}},
                    {"document_id": {"$eq": document_id}}
                ]
            }

        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_filter
        )

        logger.debug(f"Query returned {len(results['ids'][0])} results for user: {user_id}")
        return results

    def get_chunks_by_document(self, document_id: str, user_id: str) -> Dict[str, Any]:
        """
        Retrieve all chunks for a specific document.

        Args:
            document_id: Document identifier
            user_id: User ID for security check

        Returns:
            Dictionary with keys: ids, documents, metadatas, embeddings
        """
        results = self.collection.get(
            where={
                "$and": [
                    {"document_id": {"$eq": document_id}},
                    {"user_id": {"$eq": user_id}}
                ]
            }
        )

        logger.debug(f"Retrieved {len(results['ids'])} chunks for document: {document_id}")
        return results

    def delete_chunks_by_document(self, document_id: str, user_id: str) -> None:
        """
        Delete all chunks belonging to a document.

        Args:
            document_id: Document identifier
            user_id: User ID for security check
        """
        # First, get all chunk IDs for this document
        results = self.collection.get(
            where={"document_id": document_id, "user_id": user_id}
        )

        if results['ids']:
            self.collection.delete(ids=results['ids'])
            logger.info(f"Deleted {len(results['ids'])} chunks for document: {document_id}")
        else:
            logger.warning(f"No chunks found for document: {document_id}, user: {user_id}")

    def delete_all_user_data(self, user_id: str) -> None:
        """
        Delete all chunks for a user (DESTRUCTIVE).

        Args:
            user_id: User identifier
        """
        # Get all chunk IDs for this user
        results = self.collection.get(where={"user_id": user_id})

        if results['ids']:
            self.collection.delete(ids=results['ids'])
            logger.warning(f"Deleted ALL {len(results['ids'])} chunks for user: {user_id}")
        else:
            logger.info(f"No chunks found for user: {user_id}")

    def get_collection_stats(self) -> Dict[str, Any]:
        """Get collection statistics."""
        count = self.collection.count()
        return {
            "name": self.collection.name,
            "count": count,
            "metadata": self.collection.metadata
        }

    def reset_collection(self) -> None:
        """
        Delete and recreate collection (DESTRUCTIVE - for testing only).
        """
        logger.warning("Resetting collection 'document_chunks' - ALL DATA WILL BE LOST")
        self.client.delete_collection(name="document_chunks")
        self.collection = self.client.get_or_create_collection(
            name="document_chunks",
            metadata={"hnsw:space": "cosine"}
        )
        logger.info("Collection reset complete")

    def close(self):
        """Cleanup (ChromaDB auto-persists)."""
        logger.info("ChromaDB client closed (data persisted)")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
