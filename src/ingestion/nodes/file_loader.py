"""File loader node - extracts text from various file formats."""

import os
import uuid
from pathlib import Path
from typing import Tuple, Dict, Any
from loguru import logger

import fitz  # PyMuPDF
from docx import Document
from bs4 import BeautifulSoup
import pandas as pd

from src.ingestion.nodes.base import BaseNode
from src.ingestion.models.data_contracts import (
    Event,
    EventType,
    DuplicateDocumentError,
    FileLoadError
)
from src.ingestion.utils.checksum import calculate_checksum
from src.storage.sqlite_client import SQLiteClient
from src.config.settings import settings


class FileLoaderNode(BaseNode):
    """
    First node in the ingestion pipeline.

    Extracts raw text from supported file formats:
    - PDF (via PyMuPDF)
    - DOCX (via python-docx)
    - TXT (plain text)
    - CSV (via pandas)
    - HTML (via BeautifulSoup4)

    Also handles:
    - File validation (size, existence)
    - Checksum calculation for duplicate detection
    - Metadata extraction (page count, etc.)
    """

    SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".csv", ".html", ".htm"}

    def __init__(self, sqlite_client: SQLiteClient):
        """
        Initialize file loader.

        Args:
            sqlite_client: SQLite client for duplicate detection
        """
        self.sqlite_client = sqlite_client
        self.max_file_size = settings.max_file_size_mb * 1024 * 1024  # Convert to bytes

    def process(self, input_event: Event) -> Event:
        """
        Process DOCUMENT_RECEIVED event and extract text.

        Args:
            input_event: Event with payload containing file_path and user_id

        Returns:
            TEXT_EXTRACTED event with raw text and metadata

        Raises:
            DuplicateDocumentError: If document already exists
            FileLoadError: If file cannot be loaded
        """
        self.validate_input(input_event, EventType.DOCUMENT_RECEIVED)

        file_path = input_event.payload["file_path"]
        user_id = input_event.payload["user_id"]

        logger.info(f"Loading file: {file_path}")

        try:
            # Validate file
            self._validate_file(file_path)

            # Calculate checksum
            checksum = calculate_checksum(file_path)
            logger.debug(f"File checksum: {checksum}")

            # Check for duplicate
            existing_doc = self.sqlite_client.get_document_by_checksum(checksum, user_id)
            if existing_doc:
                raise DuplicateDocumentError(
                    f"Document already exists with checksum {checksum}",
                    existing_document_id=existing_doc["id"]
                )

            # Get file info
            file_path_obj = Path(file_path)
            filename = file_path_obj.name
            file_type = file_path_obj.suffix.lower().lstrip(".")
            file_size = file_path_obj.stat().st_size

            # Extract text
            raw_text, metadata = self._extract_text(file_path, file_type)

            # Generate document ID
            document_id = str(uuid.uuid4())

            logger.success(f"Text extracted from {filename}: {len(raw_text)} characters")

            # Return TEXT_EXTRACTED event
            return Event(
                type=EventType.TEXT_EXTRACTED,
                payload={
                    "document_id": document_id,
                    "user_id": user_id,
                    "filename": filename,
                    "file_type": file_type,
                    "file_size": file_size,
                    "checksum": checksum,
                    "raw_text": raw_text,
                    "metadata": metadata
                }
            )

        except DuplicateDocumentError:
            raise
        except Exception as e:
            logger.error(f"Failed to load file {file_path}: {e}")
            raise FileLoadError(f"File loading failed: {str(e)}") from e

    def _validate_file(self, file_path: str) -> None:
        """
        Validate file exists, is readable, and meets size requirements.

        Args:
            file_path: Path to file

        Raises:
            FileLoadError: If validation fails
        """
        file_path_obj = Path(file_path)

        # Check existence
        if not file_path_obj.exists():
            raise FileLoadError(f"File not found: {file_path}")

        # Check if it's a file (not directory)
        if not file_path_obj.is_file():
            raise FileLoadError(f"Path is not a file: {file_path}")

        # Check file extension
        if file_path_obj.suffix.lower() not in self.SUPPORTED_EXTENSIONS:
            supported = ", ".join(self.SUPPORTED_EXTENSIONS)
            raise FileLoadError(
                f"Unsupported file type: {file_path_obj.suffix}. "
                f"Supported types: {supported}"
            )

        # Check file size
        file_size = file_path_obj.stat().st_size
        if file_size > self.max_file_size:
            max_mb = settings.max_file_size_mb
            actual_mb = file_size / (1024 * 1024)
            raise FileLoadError(
                f"File too large: {actual_mb:.2f}MB (max: {max_mb}MB)"
            )

        # Check read permissions
        if not os.access(file_path, os.R_OK):
            raise FileLoadError(f"File not readable: {file_path}")

    def _extract_text(self, file_path: str, file_type: str) -> Tuple[str, Dict[str, Any]]:
        """
        Extract text from file based on type.

        Args:
            file_path: Path to file
            file_type: File extension (pdf, docx, etc.)

        Returns:
            Tuple of (raw_text, metadata)
        """
        extractors = {
            "pdf": self._extract_pdf,
            "docx": self._extract_docx,
            "txt": self._extract_txt,
            "csv": self._extract_csv,
            "html": self._extract_html,
            "htm": self._extract_html
        }

        extractor = extractors.get(file_type)
        if not extractor:
            raise FileLoadError(f"No extractor for file type: {file_type}")

        return extractor(file_path)

    def _extract_pdf(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Extract text from PDF using PyMuPDF."""
        try:
            doc = fitz.open(file_path)
            text_parts = []

            for page in doc:
                text_parts.append(page.get_text())

            text = "\n".join(text_parts)
            metadata = {
                "page_count": len(doc),
                "pdf_version": doc.metadata.get("format", "unknown")
            }

            doc.close()
            return text, metadata

        except Exception as e:
            raise FileLoadError(f"PDF extraction failed: {str(e)}") from e

    def _extract_docx(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Extract text from DOCX using python-docx."""
        try:
            doc = Document(file_path)
            paragraphs = [para.text for para in doc.paragraphs]
            text = "\n".join(paragraphs)

            metadata = {
                "paragraph_count": len(doc.paragraphs),
                "section_count": len(doc.sections)
            }

            return text, metadata

        except Exception as e:
            raise FileLoadError(f"DOCX extraction failed: {str(e)}") from e

    def _extract_txt(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Extract text from plain text file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()

            metadata = {
                "encoding": "utf-8",
                "line_count": text.count('\n')
            }

            return text, metadata

        except UnicodeDecodeError:
            # Try with latin-1 encoding as fallback
            try:
                with open(file_path, 'r', encoding='latin-1') as f:
                    text = f.read()
                metadata = {"encoding": "latin-1"}
                return text, metadata
            except Exception as e:
                raise FileLoadError(f"Text file extraction failed: {str(e)}") from e
        except Exception as e:
            raise FileLoadError(f"Text file extraction failed: {str(e)}") from e

    def _extract_csv(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Extract text from CSV by converting to readable format."""
        try:
            df = pd.read_csv(file_path)

            # Convert DataFrame to text representation
            # Include column names and row data
            text_parts = []

            # Add header
            text_parts.append("Columns: " + ", ".join(df.columns))
            text_parts.append("")  # Blank line

            # Add rows
            for idx, row in df.iterrows():
                row_text = " | ".join([f"{col}: {row[col]}" for col in df.columns])
                text_parts.append(row_text)

            text = "\n".join(text_parts)

            metadata = {
                "row_count": len(df),
                "column_count": len(df.columns),
                "columns": list(df.columns)
            }

            return text, metadata

        except Exception as e:
            raise FileLoadError(f"CSV extraction failed: {str(e)}") from e

    def _extract_html(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Extract text from HTML using BeautifulSoup."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                html_content = f.read()

            soup = BeautifulSoup(html_content, 'lxml')

            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()

            # Get text
            text = soup.get_text()

            # Clean up whitespace
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = '\n'.join(chunk for chunk in chunks if chunk)

            metadata = {
                "title": soup.title.string if soup.title else None,
                "has_tables": len(soup.find_all('table')) > 0
            }

            return text, metadata

        except Exception as e:
            raise FileLoadError(f"HTML extraction failed: {str(e)}") from e
