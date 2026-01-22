"""
SAGE AI Service.
Multimodal Graph RAG system for document processing and knowledge extraction.
"""

__version__ = "0.2.0"

from .api import app
from .config import settings

__all__ = [
    "__version__",
    "settings",
    "app",
]
