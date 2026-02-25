"""Text cleaning node - normalizes and cleans extracted text."""

import re
import unicodedata
from loguru import logger

from src.ingestion.nodes.base import BaseNode
from src.ingestion.models.data_contracts import Event, EventType


class TextCleanerNode(BaseNode):
    """
    Second node in the ingestion pipeline.

    Cleans and normalizes raw text extracted from documents:
    - Unicode normalization (NFKD)
    - Whitespace normalization
    - Control character removal
    - Common header/footer pattern removal
    - Preserves paragraph structure
    """

    # Common header/footer patterns to remove
    HEADER_FOOTER_PATTERNS = [
        r"Page \d+ of \d+",
        r"\d+/\d+/\d+",  # Dates in headers
        r"©.*?\d{4}",  # Copyright notices
        r"Confidential.*?$",
        r"^\s*\d+\s*$",  # Page numbers on separate lines
    ]

    def __init__(self):
        """Initialize text cleaner."""
        # Compile regex patterns for efficiency
        self.header_footer_regex = [
            re.compile(pattern, re.IGNORECASE | re.MULTILINE)
            for pattern in self.HEADER_FOOTER_PATTERNS
        ]

    def process(self, input_event: Event) -> Event:
        """
        Process TEXT_EXTRACTED event and clean the text.

        Args:
            input_event: Event with raw_text in payload

        Returns:
            TEXT_CLEANED event with cleaned text
        """
        self.validate_input(input_event, EventType.TEXT_EXTRACTED)

        raw_text = input_event.payload["raw_text"]
        logger.info(f"Cleaning text: {len(raw_text)} characters")

        # Clean the text
        cleaned_text = self._clean_text(raw_text)

        logger.success(
            f"Text cleaned: {len(raw_text)} → {len(cleaned_text)} characters "
            f"({len(cleaned_text) / len(raw_text) * 100:.1f}% retained)"
        )

        # Return TEXT_CLEANED event with all metadata preserved
        payload = input_event.payload.copy()
        payload["cleaned_text"] = cleaned_text
        payload["raw_text_length"] = len(raw_text)
        payload["cleaned_text_length"] = len(cleaned_text)

        return Event(
            type=EventType.TEXT_CLEANED,
            payload=payload
        )

    def _clean_text(self, text: str) -> str:
        """
        Apply all cleaning transformations to text.

        Args:
            text: Raw text to clean

        Returns:
            Cleaned text
        """
        # 1. Unicode normalization (NFKD - compatibility decomposition)
        text = unicodedata.normalize('NFKD', text)

        # 2. Remove control characters (except newlines and tabs)
        text = self._remove_control_characters(text)

        # 3. Remove common header/footer patterns
        text = self._remove_headers_footers(text)

        # 4. Normalize whitespace
        text = self._normalize_whitespace(text)

        # 5. Remove excessive newlines (keep paragraph structure)
        text = self._normalize_newlines(text)

        return text.strip()

    def _remove_control_characters(self, text: str) -> str:
        """
        Remove control characters except newlines and tabs.

        Args:
            text: Input text

        Returns:
            Text without control characters
        """
        # Keep only printable characters, newlines, and tabs
        return ''.join(
            char for char in text
            if unicodedata.category(char)[0] != 'C' or char in '\n\t\r'
        )

    def _remove_headers_footers(self, text: str) -> str:
        """
        Remove common header/footer patterns.

        Args:
            text: Input text

        Returns:
            Text without headers/footers
        """
        for pattern in self.header_footer_regex:
            text = pattern.sub('', text)
        return text

    def _normalize_whitespace(self, text: str) -> str:
        """
        Normalize whitespace within lines.

        - Replace multiple spaces with single space
        - Replace tabs with spaces
        - Trim whitespace at line ends

        Args:
            text: Input text

        Returns:
            Text with normalized whitespace
        """
        # Replace tabs with spaces
        text = text.replace('\t', ' ')

        # Replace multiple spaces with single space
        text = re.sub(r' +', ' ', text)

        # Trim whitespace at the end of each line
        lines = [line.rstrip() for line in text.split('\n')]
        text = '\n'.join(lines)

        return text

    def _normalize_newlines(self, text: str) -> str:
        """
        Normalize newlines to preserve paragraph structure.

        - Remove excessive blank lines (>2 consecutive newlines)
        - Preserve paragraph breaks (\n\n)

        Args:
            text: Input text

        Returns:
            Text with normalized newlines
        """
        # Replace 3+ newlines with 2 newlines (paragraph break)
        text = re.sub(r'\n{3,}', '\n\n', text)

        # Remove newlines that split sentences awkwardly
        # (e.g., hyphenated words at line breaks)
        text = re.sub(r'(\w)-\n(\w)', r'\1\2', text)

        return text
