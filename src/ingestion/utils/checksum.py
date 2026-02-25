"""File checksum utilities for duplicate detection."""

import hashlib
from pathlib import Path


def calculate_checksum(file_path: str) -> str:
    """
    Calculate SHA-256 checksum of a file.

    This is used for duplicate detection - if two files have the same
    checksum, they are considered identical and won't be re-ingested.

    Args:
        file_path: Path to the file

    Returns:
        SHA-256 checksum as hex string

    Raises:
        FileNotFoundError: If file doesn't exist
        IOError: If file cannot be read
    """
    sha256_hash = hashlib.sha256()
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    # Read file in chunks to handle large files efficiently
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(8192), b""):
            sha256_hash.update(byte_block)

    return sha256_hash.hexdigest()
