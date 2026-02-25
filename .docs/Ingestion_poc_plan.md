# RAG Document Ingestion Pipeline — Engineering Specification

## 1. Objective

Build an event-driven ingestion pipeline that processes user-uploaded files and converts them into:

1. **Vector embeddings** for semantic retrieval (ChromaDB local storage)
2. **Structured knowledge** (entities, facts, relationships, evidences) stored in SQLite
3. **Document metadata** for multi-user document management

The pipeline must be modular, node-based, and workflow-driven to allow future scalability and replacement of components.

---

## 2. Design Principles

### Architecture Goals

* Event-driven workflow execution
* Node-based modular processing
* Clear data contracts between nodes
* Idempotent processing
* Replaceable components (DB, embedding model, storage)
* Multi-user isolation
* Minimal redundancy between vector store and SQL storage

---

## 3. Workflow Overview

The ingestion workflow begins when a file path is submitted.

```python
start_ingestion(file_path: str, user_id: str)
```

This function triggers the workflow.

### Workflow Execution Pattern

Each processing stage is an isolated node that:

* consumes an event
* processes data
* emits a new event

---

## 4. Workflow Events

| Event               | Description                |
| ------------------- | -------------------------- |
| DOCUMENT_RECEIVED   | File path received         |
| TEXT_EXTRACTED      | Raw text extracted         |
| TEXT_CLEANED        | Normalized text            |
| CHUNKS_CREATED      | Document split into chunks |
| KNOWLEDGE_EXTRACTED | Entities & facts extracted |
| EMBEDDINGS_CREATED  | Chunk embeddings created   |
| INGESTION_COMPLETED | Storage completed          |

---

## 5. Node Responsibilities

---

### 5.1 File Loader Node

**Input Event:** DOCUMENT_RECEIVED
**Output Event:** TEXT_EXTRACTED

#### Responsibilities

* Load file from disk
* Detect file type
* Extract raw text
* Collect metadata

#### Supported Types

* PDF
* DOCX
* TXT
* CSV
* HTML

#### Output Contract

```json
{
  "document_id": "uuid",
  "user_id": "uuid",
  "filename": "report.pdf",
  "file_type": "pdf",
  "raw_text": "...",
  "metadata": {
    "page_count": 5
  }
}
```

---

### 5.2 Text Cleaning Node

**Input:** TEXT_EXTRACTED
**Output:** TEXT_CLEANED

#### Responsibilities

* remove headers/footers
* normalize whitespace
* remove noise & control characters
* normalize encoding

---

### 5.3 Chunking Node

**Input:** TEXT_CLEANED
**Output:** CHUNKS_CREATED

#### Requirements

* Use recursive character splitting
* Chunk size: 600–800 tokens
* Overlap: ~100 tokens

#### Output Contract

```json
{
  "document_id": "uuid",
  "chunks": [
    {
      "chunk_id": "uuid",
      "text": "...",
      "chunk_index": 0,
      "page_number": 1,
      "char_start": 0,
      "char_end": 520
    }
  ]
}
```

---

### 5.4 Knowledge Extraction Node

**Input:** CHUNKS_CREATED
**Output:** KNOWLEDGE_EXTRACTED

This node extracts structured knowledge using **LangExtract** (or equivalent).

#### Extract from each chunk:

### Entities

* Person
* Organization
* Location
* Concept
* Date / Numeric

### Facts

Atomic factual statements derived from the chunk.

### Relationships

Connections between entities.

### Evidence

Text spans supporting extracted facts.

#### Output Contract

```json
{
  "chunk_id": "uuid",
  "entities": [
    {
      "name": "Tesla",
      "type": "ORG",
      "confidence": 0.93
    }
  ],
  "facts": [
    {
      "fact_text": "Tesla acquired SolarCity in 2016",
      "confidence": 0.88
    }
  ],
  "relationships": [
    {
      "subject": "Tesla",
      "relation": "acquired",
      "object": "SolarCity",
      "confidence": 0.86
    }
  ],
  "evidences": [
    {
      "text_span": "Tesla acquired SolarCity in 2016",
      "char_start": 120,
      "char_end": 160
    }
  ]
}
```

---

### 5.5 Embedding Node

**Input:** CHUNKS_CREATED
**Output:** EMBEDDINGS_CREATED

#### Requirements

* Use free embedding model:

  * BAAI/bge-small-en (preferred)
  * or all-MiniLM-L6-v2

* Batch embedding for performance

#### Output

Embedding vectors linked to chunk_id.

---

### 5.6 Storage Node

**Input:** KNOWLEDGE_EXTRACTED + EMBEDDINGS_CREATED
**Output:** INGESTION_COMPLETED

#### Responsibilities

### Store in ChromaDB

Collection: `document_chunks`

Store:

* chunk text
* embedding vector
* metadata

#### Metadata Example

```json
{
  "chunk_id": "uuid",
  "document_id": "uuid",
  "user_id": "uuid",
  "page_number": 2,
  "chunk_index": 3,
  "source": "report.pdf"
}
```

---

### Store in SQLite

Persist structured knowledge & metadata.

---

## 6. SQL Schema Design

### documents

```sql
id TEXT PRIMARY KEY,
user_id TEXT,
filename TEXT,
file_type TEXT,
file_size INTEGER,
checksum TEXT,
created_at TIMESTAMP
```

---

### document_chunks

```sql
id TEXT PRIMARY KEY,
document_id TEXT,
chunk_index INTEGER,
page_number INTEGER,
char_start INTEGER,
char_end INTEGER,
created_at TIMESTAMP
```

(Note: chunk text is stored only in ChromaDB)

---

### entities

```sql
id TEXT PRIMARY KEY,
name TEXT,
type TEXT,
normalized_name TEXT,
created_at TIMESTAMP
```

---

### chunk_entities

```sql
chunk_id TEXT,
entity_id TEXT,
confidence_score REAL
```

---

### facts

```sql
id TEXT PRIMARY KEY,
chunk_id TEXT,
fact_text TEXT,
confidence_score REAL,
created_at TIMESTAMP
```

---

### relationships

```sql
id TEXT PRIMARY KEY,
subject_entity_id TEXT,
object_entity_id TEXT,
relation_type TEXT,
chunk_id TEXT,
confidence_score REAL
```

---

### evidences

```sql
id TEXT PRIMARY KEY,
chunk_id TEXT,
text_span TEXT,
char_start INTEGER,
char_end INTEGER
```

---

## 7. Vector Store Design (ChromaDB)

Collection: `document_chunks`

Store:

* embedding vector
* chunk text
* metadata

ChromaDB is configured for **local persistent storage**.

---

## 8. Multi-User Isolation

Each stored record must include:

* user_id
* document_id

This ensures secure retrieval and isolation.

---

## 9. Performance & Reliability Requirements

* batch embedding operations
* WAL mode enabled for SQLite
* workflow must be resumable
* nodes must be idempotent
* logging at each stage
* handle duplicate documents via checksum

---

## 10. Extensibility Requirements

The system must allow easy replacement of:

* embedding model
* vector database
* SQL database (SQLite → MySQL)
* knowledge extraction engine
* workflow orchestrator

---

## 11. Future Enhancements (Not required now)

* knowledge graph export
* hybrid retrieval (entities + semantic)
* reranking layer
* summarization embeddings
* OCR pipeline
* graph database integration

---

## 12. Expected Outcome

After ingestion:

✅ document searchable via semantic retrieval
✅ structured facts available for reasoning
✅ entity relationships queryable
✅ answers traceable to evidence
✅ multi-user safe storage

---

## End of Specification