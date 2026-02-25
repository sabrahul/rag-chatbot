-- RAG Document Ingestion Pipeline - SQLite Schema
-- Stores metadata and structured knowledge extracted from documents
-- Chunk text is stored in ChromaDB to avoid redundancy

-- Documents table: metadata for uploaded files
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    file_size INTEGER,
    checksum TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_user_docs ON documents(user_id, created_at);
CREATE UNIQUE INDEX IF NOT EXISTS idx_checksum ON documents(checksum, user_id);

-- Document chunks: metadata only (text stored in ChromaDB)
CREATE TABLE IF NOT EXISTS document_chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    page_number INTEGER,
    char_start INTEGER,
    char_end INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_doc_chunks ON document_chunks(document_id, chunk_index);

-- Entities: extracted named entities with deduplication
CREATE TABLE IF NOT EXISTS entities (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    type TEXT NOT NULL,
    normalized_name TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create unique constraint for entity deduplication
CREATE UNIQUE INDEX IF NOT EXISTS idx_entity_dedup ON entities(normalized_name, type);
CREATE INDEX IF NOT EXISTS idx_normalized_name ON entities(normalized_name);

-- Chunk-Entity associations: many-to-many relationship
CREATE TABLE IF NOT EXISTS chunk_entities (
    chunk_id TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    confidence_score REAL,
    PRIMARY KEY (chunk_id, entity_id),
    FOREIGN KEY (chunk_id) REFERENCES document_chunks(id) ON DELETE CASCADE,
    FOREIGN KEY (entity_id) REFERENCES entities(id) ON DELETE CASCADE
);

-- Facts: atomic factual statements extracted from chunks
CREATE TABLE IF NOT EXISTS facts (
    id TEXT PRIMARY KEY,
    chunk_id TEXT NOT NULL,
    fact_text TEXT NOT NULL,
    confidence_score REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (chunk_id) REFERENCES document_chunks(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chunk_facts ON facts(chunk_id);

-- Relationships: subject-predicate-object triples
CREATE TABLE IF NOT EXISTS relationships (
    id TEXT PRIMARY KEY,
    subject_entity_id TEXT NOT NULL,
    object_entity_id TEXT NOT NULL,
    relation_type TEXT NOT NULL,
    chunk_id TEXT NOT NULL,
    confidence_score REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (subject_entity_id) REFERENCES entities(id) ON DELETE CASCADE,
    FOREIGN KEY (object_entity_id) REFERENCES entities(id) ON DELETE CASCADE,
    FOREIGN KEY (chunk_id) REFERENCES document_chunks(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_relationships ON relationships(subject_entity_id, relation_type);
CREATE INDEX IF NOT EXISTS idx_relationships_object ON relationships(object_entity_id);

-- Evidences: supporting text spans for extracted knowledge
CREATE TABLE IF NOT EXISTS evidences (
    id TEXT PRIMARY KEY,
    chunk_id TEXT NOT NULL,
    text_span TEXT NOT NULL,
    char_start INTEGER,
    char_end INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (chunk_id) REFERENCES document_chunks(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chunk_evidences ON evidences(chunk_id);

-- Workflow state: enables resume from failure
CREATE TABLE IF NOT EXISTS workflow_state (
    document_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    current_event TEXT NOT NULL,
    payload TEXT NOT NULL,  -- JSON serialized event payload
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
);

-- Enable WAL mode for better concurrency
PRAGMA journal_mode=WAL;

-- Enable foreign key constraints
PRAGMA foreign_keys=ON;
