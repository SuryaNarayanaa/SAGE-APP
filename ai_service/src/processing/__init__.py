"""
SAGE Processing Module.
Text chunking and embedding generation.
"""

from .chunking import (
    Chunk,
    TextChunker,
    chunker,
)
from .embeddings import (
    EmbeddingGenerator,
    embedding_generator,
)

__all__ = [
    "Chunk",
    "TextChunker",
    "chunker",
    "EmbeddingGenerator",
    "embedding_generator",
]
