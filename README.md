# RagBot - Multi-User RAG Document Ingestion Pipeline

A production-ready, event-driven document ingestion pipeline for building multi-user RAG (Retrieval-Augmented Generation) chatbot systems.

## Features

- **Event-Driven Architecture**: Node-based workflow with 6 processing stages
- **Multi-Format Support**: PDF, DOCX, TXT, CSV, HTML
- **Dual Storage**: ChromaDB for vector embeddings, SQLite for structured knowledge
- **Knowledge Extraction**: Entities, facts, relationships, and evidences
- **Multi-User Isolation**: Secure per-user data partitioning
- **Idempotent Processing**: Checksum-based deduplication and workflow resume capability

## Architecture

```
File Upload → File Loader → Text Cleaner → Chunker → [Embedder + Knowledge Extractor] → Storage → Complete
```

## Installation

```bash
# Install dependencies
poetry install

# Download spaCy language model
poetry run python -m spacy download en_core_web_sm

# Initialize database
poetry run python scripts/init_db.py
```

## Usage

```python
from src.ingestion.orchestrator import IngestionOrchestrator

# Initialize orchestrator
orchestrator = setup_orchestrator()

# Ingest a document
result = orchestrator.start_ingestion(
    file_path="path/to/document.pdf",
    user_id="user-123"
)

if result.success:
    print(f"Document ingested: {result.document_id}")
```

## Project Structure

```
src/
├── ingestion/      # Core pipeline nodes and orchestrator
├── storage/        # ChromaDB and SQLite clients
└── config/         # Settings and configuration

tests/
├── test_nodes/     # Unit tests for each node
└── integration/    # End-to-end workflow tests
```

## Documentation

See [.docs/Ingestion_poc_plan.md](.docs/Ingestion_poc_plan.md) for the complete engineering specification.

## License

MIT
