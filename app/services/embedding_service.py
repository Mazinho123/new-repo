"""
Embedding service using sentence-transformers.
Converts text chunks into fixed-dimensional vectors for semantic search.
"""

import numpy as np
from typing import List, Optional
from sentence_transformers import SentenceTransformer
from app.config import EMBEDDING_MODEL, EMBEDDING_DIMENSION
import logging

logger = logging.getLogger(__name__)


class EmbeddingService:
    """
    Manages text embeddings using pre-trained sentence-transformers model.
    
    Why sentence-transformers:
    - Optimized for semantic similarity tasks
    - Fast inference (~100 docs/sec on CPU)
    - Pre-trained on natural language inference (NLI)
    - No API key required (runs locally)
    - Small model size (80MB for all-MiniLM-L6-v2)
    """
    
    def __init__(self, model_name: str = EMBEDDING_MODEL, cache_dir: Optional[str] = None):
        """
        Initialize embedding service with specified model.
        
        Args:
            model_name: HuggingFace model identifier
            cache_dir: Optional directory for model caching
        """
        try:
            logger.info(f"Loading embedding model: {model_name}")
            
            # Load model with optional caching
            self.model = SentenceTransformer(model_name, cache_folder=cache_dir)
            self.model_name = model_name
            self.dimension = EMBEDDING_DIMENSION
            
            logger.info(f"Embedding model loaded. Dimension: {self.dimension}")
            
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            raise RuntimeError(f"Embedding service initialization failed: {e}")
    
    def embed_single(self, text: str) -> np.ndarray:
        """
        Embed a single text string.
        
        Args:
            text: Text to embed
            
        Returns:
            1D numpy array of shape (dimension,)
        """
        try:
            # normalize_embeddings=True: ensures embeddings are unit vectors
            # This makes cosine similarity equivalent to dot product
            embeddings = self.model.encode(
                text,
                normalize_embeddings=True,
                convert_to_numpy=True
            )
            return embeddings
        except Exception as e:
            logger.error(f"Embedding failed for text: {e}")
            raise ValueError(f"Failed to embed text: {e}")
    
    def embed_batch(self, texts: List[str], batch_size: int = 8) -> np.ndarray:
        """
        Embed multiple texts efficiently.
        
        Args:
            texts: List of texts to embed
            batch_size: Number of texts to process at once (higher = faster, more memory)
            
        Returns:
            2D numpy array of shape (num_texts, dimension)
        """
        if not texts:
            return np.array([])
        
        try:
            # Batch processing for efficiency
            # normalize_embeddings=True: ensures unit vectors for cosine similarity
            # Reduced batch_size to 8 for stability on CPU
            embeddings = self.model.encode(
                texts,
                batch_size=batch_size,
                show_progress_bar=False,
                normalize_embeddings=True,
                convert_to_numpy=True
            )
            
            logger.info(f"Embedded {len(texts)} texts with shape: {embeddings.shape}")
            return embeddings
            
        except Exception as e:
            logger.error(f"Batch embedding failed: {e}")
            raise ValueError(f"Batch embedding failed: {e}")
    
    def get_embedding_dimension(self) -> int:
        """Return the dimension of embeddings produced by this model."""
        return self.dimension
    
    def validate_embedding(self, embedding: np.ndarray) -> bool:
        """
        Validate embedding integrity.
        
        Args:
            embedding: Numpy array to validate
            
        Returns:
            True if valid embedding
        """
        # Check dimensions
        if embedding.ndim != 1:
            raise ValueError(f"Expected 1D array, got {embedding.ndim}D")
        
        # Check size
        if len(embedding) != self.dimension:
            raise ValueError(f"Expected dimension {self.dimension}, got {len(embedding)}")
        
        # Check for NaN or infinite values
        if np.any(np.isnan(embedding)) or np.any(np.isinf(embedding)):
            raise ValueError("Embedding contains NaN or infinite values")
        
        return True


# Global embedding service instance (lazy loaded)
_embedding_service: Optional[EmbeddingService] = None


def get_embedding_service() -> EmbeddingService:
    """
    Get or create singleton embedding service.
    This lazy-loads the model only when first needed.
    """
    global _embedding_service
    
    if _embedding_service is None:
        _embedding_service = EmbeddingService()
    
    return _embedding_service
