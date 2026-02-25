"""Chunking node - splits text into overlapping chunks."""

import uuid
from typing import List, Dict, Any
from loguru import logger

from langchain_text_splitters import RecursiveCharacterTextSplitter
import tiktoken

from src.ingestion.nodes.base import BaseNode
from src.ingestion.models.data_contracts import Event, EventType, DocumentChunk
from src.config.settings import settings


class ChunkerNode(BaseNode):
    """
    Third node in the ingestion pipeline.

    Splits cleaned text into overlapping chunks using recursive character splitting.

    Configuration (from settings):
    - chunk_size: Target chunk size (~600-800 tokens)
    - chunk_overlap: Overlap between consecutive chunks (~100 tokens)

    Uses tiktoken for accurate token counting (OpenAI's tokenizer).
    """

    def __init__(self):
        """Initialize chunker with RecursiveCharacterTextSplitter."""
        # Initialize tiktoken encoder
        self.encoding = tiktoken.get_encoding("cl100k_base")

        # Create text splitter
        # Note: chunk_size and overlap are in characters, not tokens
        # We'll use a character-based approximation: ~4 chars per token
        chars_per_token = 4
        chunk_size_chars = settings.chunk_size * chars_per_token
        overlap_chars = settings.chunk_overlap * chars_per_token

        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size_chars,
            chunk_overlap=overlap_chars,
            length_function=self._count_tokens,
            separators=["\n\n", "\n", ". ", " ", ""],
            is_separator_regex=False
        )

        logger.info(
            f"Chunker initialized: target ~{settings.chunk_size} tokens, "
            f"overlap ~{settings.chunk_overlap} tokens"
        )

    def process(self, input_event: Event) -> Event:
        """
        Process TEXT_CLEANED event and split into chunks.

        Args:
            input_event: Event with cleaned_text in payload

        Returns:
            CHUNKS_CREATED event with list of chunks
        """
        self.validate_input(input_event, EventType.TEXT_CLEANED)

        cleaned_text = input_event.payload["cleaned_text"]
        document_id = input_event.payload["document_id"]
        filename = input_event.payload["filename"]

        logger.info(f"Chunking document: {filename}")

        # Split text into chunks
        text_chunks = self.splitter.split_text(cleaned_text)

        # Create chunk objects with metadata
        chunks = []
        current_position = 0

        for idx, chunk_text in enumerate(text_chunks):
            # Find position of chunk in original text
            char_start = cleaned_text.find(chunk_text, current_position)
            if char_start == -1:
                # Fallback if exact match not found
                char_start = current_position
            char_end = char_start + len(chunk_text)

            # Estimate page number (rough approximation: 3000 chars per page)
            page_number = (char_start // 3000) + 1

            # Create chunk object
            chunk = DocumentChunk(
                chunk_id=str(uuid.uuid4()),
                text=chunk_text,
                chunk_index=idx,
                page_number=page_number,
                char_start=char_start,
                char_end=char_end
            )

            chunks.append(chunk)
            current_position = char_end

        logger.success(
            f"Created {len(chunks)} chunks from {filename} "
            f"(avg {len(cleaned_text) // len(chunks) if chunks else 0} chars per chunk)"
        )

        # Log token statistics
        token_counts = [self._count_tokens(chunk.text) for chunk in chunks]
        if token_counts:
            avg_tokens = sum(token_counts) / len(token_counts)
            min_tokens = min(token_counts)
            max_tokens = max(token_counts)
            logger.debug(
                f"Token statistics - Avg: {avg_tokens:.0f}, "
                f"Min: {min_tokens}, Max: {max_tokens}"
            )

        # Return CHUNKS_CREATED event
        payload = input_event.payload.copy()
        payload["chunks"] = [chunk.model_dump() for chunk in chunks]
        payload["chunk_count"] = len(chunks)

        return Event(
            type=EventType.CHUNKS_CREATED,
            payload=payload
        )

    def _count_tokens(self, text: str) -> int:
        """
        Count tokens in text using tiktoken.

        Args:
            text: Text to count tokens for

        Returns:
            Number of tokens
        """
        return len(self.encoding.encode(text))
