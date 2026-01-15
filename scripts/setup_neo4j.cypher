// SAGE Neo4j Schema Setup
// Run this script to initialize Neo4j constraints and indexes

// =====================
// Constraints (Unique IDs)
// =====================

// Source documents must have unique IDs
CREATE CONSTRAINT source_document_id IF NOT EXISTS
FOR (d:SourceDocument) REQUIRE d.id IS UNIQUE;

// Content chunks must have unique IDs
CREATE CONSTRAINT content_chunk_id IF NOT EXISTS
FOR (c:ContentChunk) REQUIRE c.id IS UNIQUE;

// Entities must have unique IDs
CREATE CONSTRAINT entity_id IF NOT EXISTS
FOR (e:Entity) REQUIRE e.id IS UNIQUE;

// =====================
// Indexes for Performance
// =====================

// Index on document filename for lookup
CREATE INDEX document_filename IF NOT EXISTS
FOR (d:SourceDocument) ON (d.filename);

// Index on document status for filtering
CREATE INDEX document_status IF NOT EXISTS
FOR (d:SourceDocument) ON (d.status);

// Index on entity type for filtering
CREATE INDEX entity_type IF NOT EXISTS
FOR (e:Entity) ON (e.entity_type);

// Index on entity name for search
CREATE INDEX entity_name IF NOT EXISTS
FOR (e:Entity) ON (e.name);

// Index on chunk document_id for joins
CREATE INDEX chunk_document IF NOT EXISTS
FOR (c:ContentChunk) ON (c.document_id);

// Index on chunk index for ordering
CREATE INDEX chunk_index IF NOT EXISTS
FOR (c:ContentChunk) ON (c.chunk_index);

// =====================
// Vector Index for Semantic Search
// =====================

// Vector index on chunk embeddings (384 dimensions for all-MiniLM-L6-v2)
CREATE VECTOR INDEX chunk_embeddings IF NOT EXISTS
FOR (c:ContentChunk) ON c.embedding
OPTIONS {indexConfig: {
  `vector.dimensions`: 384,
  `vector.similarity_function`: 'cosine'
}};

// =====================
// Fulltext Index for Keyword Search
// =====================

// Fulltext index on chunk content
CREATE FULLTEXT INDEX chunk_content IF NOT EXISTS
FOR (c:ContentChunk) ON EACH [c.content];

// Fulltext index on entity names and descriptions
CREATE FULLTEXT INDEX entity_search IF NOT EXISTS
FOR (e:Entity) ON EACH [e.name, e.description];

// =====================
// Verification
// =====================

// Show all constraints
SHOW CONSTRAINTS;

// Show all indexes
SHOW INDEXES;
