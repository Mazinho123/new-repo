"""
Configuration settings for the RAG Q&A system.
Centralized config management for embeddings, vector store, chunking, and LLM parameters.
"""

from pathlib import Path
from typing import Optional

# Project paths
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

# Vector Store Configuration
FAISS_INDEX_PATH = DATA_DIR / "vector_store.faiss"
METADATA_PATH = DATA_DIR / "metadata.pkl"

# Embedding Configuration
# Using sentence-transformers for lightweight, fast embeddings
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"  # 384-dim, fast, accurate
EMBEDDING_DIMENSION = 384

# Document Chunking Configuration
# Why 512 tokens:
# - Balance between context preservation and retrieval granularity
# - ~1500 characters on average (token ~3 chars)
# - Allows overlap to maintain context across chunk boundaries
# - Prevents chunking at sentence/paragraph boundaries
CHUNK_SIZE = 100  # tokens equivalent (~300 chars) - smaller for testing
CHUNK_OVERLAP = 20  # 20% overlap for context continuity

# Rate Limiting Configuration
# Simple in-memory rate limiter: 10000 requests per minute per IP (disabled for testing)
RATE_LIMIT_REQUESTS = 10000
RATE_LIMIT_WINDOW_SECONDS = 60

# Document Processing
# Supported file types for upload
SUPPORTED_FILE_TYPES = {".pdf", ".txt"}
MAX_FILE_SIZE_MB = 50  # Maximum upload size
MAX_DOCUMENT_COUNT = 1000  # Maximum chunks to store

# LLM Configuration
# Using OpenAI API (change to local LLM endpoint if needed)
LLM_MODEL = "gpt-3.5-turbo"
LLM_API_KEY: Optional[str] = None  # Load from .env
LLM_TEMPERATURE = 0.3  # Lower temperature for factual Q&A
LLM_MAX_TOKENS = 500
LLM_ENDPOINT: Optional[str] = None  # For local LLM (e.g., Ollama)

# Vector Search Configuration
# Number of top-k similar chunks to retrieve for context
TOP_K_RETRIEVAL = 3
# Minimum similarity score threshold (0.0-1.0)
# Chunks below this score indicate poor semantic match
SIMILARITY_THRESHOLD = 0.3  # Lowered for better recall

# Logging Configuration
LOG_LEVEL = "INFO"
