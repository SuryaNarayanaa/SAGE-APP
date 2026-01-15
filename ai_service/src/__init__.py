"""
SAGE AI Service.
Multimodal Graph RAG system for document processing and knowledge extraction.
"""

__version__ = "0.2.0"

from .config import settings
from .api import app

__all__ = [
    "__version__",
    "settings",
    "app",
]
