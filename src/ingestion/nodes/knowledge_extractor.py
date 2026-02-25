"""Knowledge extraction node - extracts entities from chunks."""

from typing import List
from loguru import logger

import spacy
from spacy.language import Language

from src.ingestion.nodes.base import BaseNode
from src.ingestion.models.data_contracts import (
    Event,
    EventType,
    Entity,
    ChunkKnowledge,
    IngestionError
)
from src.config.settings import settings


class KnowledgeExtractorNode(BaseNode):
    """
    Fifth node in the ingestion pipeline (can run parallel with Embedder).

    Extracts structured knowledge from document chunks:
    - Named entities (PERSON, ORG, GPE, LOCATION, etc.)
    - Facts (future enhancement)
    - Relationships (future enhancement)
    - Evidence spans (future enhancement)

    Uses spaCy for fast, offline entity extraction.
    """

    def __init__(self):
        """Initialize spaCy model for NER."""
        logger.info(f"Loading spaCy model: {settings.spacy_model}")

        try:
            self.nlp: Language = spacy.load(settings.spacy_model)
            logger.success(f"spaCy model loaded: {settings.spacy_model}")

        except OSError as e:
            error_msg = (
                f"spaCy model '{settings.spacy_model}' not found. "
                f"Install it with: python -m spacy download {settings.spacy_model}"
            )
            logger.error(error_msg)
            raise IngestionError(error_msg) from e

    def process(self, input_event: Event) -> Event:
        """
        Process EMBEDDINGS_CREATED event and extract knowledge from chunks.

        In the sequential workflow:
        CHUNKS_CREATED → Embedder → EMBEDDINGS_CREATED → KnowledgeExtractor → KNOWLEDGE_EXTRACTED

        Args:
            input_event: Event with chunks and embeddings in payload

        Returns:
            KNOWLEDGE_EXTRACTED event with structured knowledge added
        """
        self.validate_input(input_event, EventType.EMBEDDINGS_CREATED)

        chunks = input_event.payload["chunks"]
        filename = input_event.payload["filename"]

        logger.info(f"Extracting knowledge from {len(chunks)} chunks of {filename}")

        # Extract knowledge from each chunk
        chunk_knowledge_list = []
        total_entities = 0

        for chunk in chunks:
            chunk_knowledge = self._extract_from_chunk(
                chunk["chunk_id"],
                chunk["text"]
            )
            chunk_knowledge_list.append(chunk_knowledge)
            total_entities += len(chunk_knowledge.entities)

        logger.success(
            f"Extracted {total_entities} entities from {len(chunks)} chunks "
            f"(avg {total_entities / len(chunks):.1f} per chunk)"
        )

        # Return event with knowledge
        payload = input_event.payload.copy()
        payload["chunk_knowledge"] = [ck.model_dump() for ck in chunk_knowledge_list]
        payload["total_entities"] = total_entities

        return Event(
            type=EventType.KNOWLEDGE_EXTRACTED,
            payload=payload
        )

    def _extract_from_chunk(self, chunk_id: str, text: str) -> ChunkKnowledge:
        """
        Extract structured knowledge from a single chunk.

        Args:
            chunk_id: Chunk identifier
            text: Chunk text

        Returns:
            ChunkKnowledge with extracted entities
        """
        # Process text with spaCy
        doc = self.nlp(text)

        # Extract entities
        entities = []
        seen_entities = set()  # Deduplicate within chunk

        for ent in doc.ents:
            # Normalize name for deduplication
            normalized_name = ent.text.lower().strip()

            # Skip if already seen in this chunk
            entity_key = (normalized_name, ent.label_)
            if entity_key in seen_entities:
                continue

            seen_entities.add(entity_key)

            # Create entity object
            entity = Entity(
                name=ent.text,
                type=ent.label_,  # PERSON, ORG, GPE, DATE, etc.
                confidence=0.85,  # spaCy doesn't provide confidence scores
                normalized_name=normalized_name
            )
            entities.append(entity)

        # Create chunk knowledge (facts and relationships empty for MVP)
        chunk_knowledge = ChunkKnowledge(
            chunk_id=chunk_id,
            entities=entities,
            facts=[],  # Future enhancement
            relationships=[],  # Future enhancement
            evidences=[]  # Future enhancement
        )

        return chunk_knowledge
