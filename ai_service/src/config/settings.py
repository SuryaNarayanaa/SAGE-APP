"""
Configuration settings for SAGE AI Service.
Uses Pydantic settings for environment variable management.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Neo4j Configuration
    neo4j_uri: str = Field(default="bolt://localhost:7687", description="Neo4j connection URI")
    neo4j_user: str = Field(default="neo4j", description="Neo4j username")
    neo4j_password: str = Field(default="password", description="Neo4j password")
    neo4j_database: str = Field(default="neo4j", description="Neo4j database name")

    # OpenRouter LLM Configuration (Primary)
    openrouter_api_key: str = Field(default="", description="OpenRouter API key")
    openrouter_model: str = Field(
        default="nvidia/nemotron-3-nano-30b-a3b:free",
        description="OpenRouter model (default: Nvidia Nemotron 3 Nano free)",
    )

    # Gemini LLM Configuration (Fallback 1)
    gemini_api_key: str = Field(default="", description="Google Gemini API key")
    gemini_model: str = Field(
        default="gemini-2.0-flash-lite",
        description="Gemini model (cheapest: gemini-2.0-flash-lite)",
    )

    # Ollama LLM Configuration (Fallback 2)
    ollama_host: str = Field(default="http://localhost:11434", description="Ollama server URL")
    ollama_model: str = Field(
        default="smollm2:135m", description="Default Ollama model for generation"
    )
    ollama_embed_model: str = Field(
        default="nomic-embed-text", description="Ollama model for embeddings"
    )

    # Jina AI Embedding Configuration (FREE tier: 10M tokens/month)
    jina_api_key: str = Field(default="", description="Jina AI API key for embeddings")
    jina_embedding_model: str = Field(
        default="jina-embeddings-v3", description="Jina AI embedding model"
    )
    jina_embedding_dimensions: int = Field(
        default=1024, description="Jina embedding dimensions (v3: 1024, v4: 2048)"
    )

    # OpenRouter Vision OCR Model (FREE)
    openrouter_vision_model: str = Field(
        default="allenai/molmo-2-8b:free",
        description="OpenRouter vision model for OCR (default: Molmo2 8B free)",
    )

    # Sentence Transformers Embedding Model (local fallback)
    embedding_model: str = Field(
        default="all-MiniLM-L6-v2", description="Sentence transformer model (local fallback)"
    )
    embedding_dimensions: int = Field(default=384, description="Embedding vector dimensions")
    embedding_backend: str = Field(
        default="auto",
        description="Embedding backend selection: 'auto', 'jina', or 'local'",
    )
    embedding_version: str = Field(
        default="v1",
        description="Logical embedding index version used for chunk/query compatibility checks",
    )

    # Tavily Web Search
    tavily_api_key: str = Field(default="", description="Tavily API key for web search")

    # Convex Backend Configuration
    convex_url: str = Field(default="http://localhost:3210", description="Convex backend URL")
    convex_deploy_key: str = Field(default="", description="Convex deployment key")
    webhook_secret: str = Field(
        default="dev-webhook-secret-change-in-production",
        description="Secret for signing webhook requests to Convex",
    )

    # File Storage Paths
    upload_dir: Path = Field(
        default=Path("data/uploads"), description="Directory for uploaded files"
    )
    processed_dir: Path = Field(
        default=Path("data/processed"), description="Directory for processed files"
    )
    temp_dir: Path = Field(default=Path("data/temp"), description="Directory for temporary files")

    # Chunking Configuration
    chunk_size: int = Field(default=1000, description="Target chunk size in characters")
    chunk_overlap: int = Field(default=200, description="Overlap between chunks")
    min_chunk_size: int = Field(default=100, description="Minimum chunk size")
    chunking_strategy: str = Field(
        default="paragraph",
        description="Chunking strategy: 'paragraph', 'semantic', or 'fixed'",
    )
    semantic_similarity_threshold: float = Field(
        default=0.5,
        description="Similarity threshold for semantic chunking (0-1). "
        "Lower = more chunks, higher = fewer chunks.",
    )

    # API Configuration
    api_host: str = Field(default="0.0.0.0", description="API server host")
    api_port: int = Field(default=8000, description="API server port")
    api_debug: bool = Field(default=True, description="Enable debug mode")
    api_workers: int = Field(default=1, description="Number of API workers")
    cors_origins: str = Field(
        default="http://localhost:5173,http://localhost:3000",
        description="Comma-separated list of allowed CORS origins",
    )

    # Authentication Configuration
    require_auth: bool = Field(
        default=False,
        description="Require API authentication for all endpoints (set True for production)",
    )
    auth_public_endpoints: list[str] = Field(
        default_factory=lambda: ["/", "/health", "/docs", "/openapi.json", "/redoc"],
        description="Endpoints that don't require authentication",
    )

    # Processing Configuration
    max_file_size_mb: int = Field(default=100, description="Maximum file size in MB")
    whisper_model: str = Field(
        default="base",
        description="Whisper model size (tiny, base, small, medium, large)",
    )
    ingestion_queue_workers: int = Field(
        default=2,
        description="Number of background workers processing queued ingestion jobs",
    )
    ingestion_queue_size: int = Field(
        default=100,
        description="Maximum number of queued ingestion jobs waiting for workers",
    )

    # Retrieval Configuration
    vector_search_top_k: int = Field(default=10, description="Number of results for vector search")
    graph_search_depth: int = Field(default=2, description="Depth for graph traversal")
    hybrid_weight_lexical: float = Field(
        default=0.35, description="Weight for lexical search in hybrid"
    )
    hybrid_weight_vector: float = Field(
        default=0.5, description="Weight for vector search in hybrid"
    )
    hybrid_weight_graph: float = Field(default=0.3, description="Weight for graph search in hybrid")
    hybrid_weight_web: float = Field(default=0.2, description="Weight for web search in hybrid")
    hybrid_fusion_k: int = Field(
        default=60,
        description="Reciprocal Rank Fusion constant; higher values reduce early-rank dominance",
    )

    # Similarity and Confidence Thresholds
    similarity_threshold: float = Field(
        default=0.7, description="Default similarity threshold for deduplication and matching"
    )
    entity_confidence_threshold: float = Field(
        default=0.3, description="Minimum confidence for entity extraction"
    )
    chunk_similarity_threshold: float = Field(
        default=0.8, description="Threshold for chunk similarity edges in knowledge graph"
    )
    rerank_score_threshold: float = Field(
        default=0.5, description="Minimum score for reranked results"
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Convenience function for accessing settings
settings = get_settings()
