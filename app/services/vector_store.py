"""
Vector store management using FAISS.
Handles efficient similarity search on embedded documents.
"""

import numpy as np
import pickle
import logging
from typing import List, Tuple, Dict, Optional
from pathlib import Path

try:
    import faiss
except ImportError:
    faiss = None

from app.config import FAISS_INDEX_PATH, METADATA_PATH, EMBEDDING_DIMENSION

logger = logging.getLogger(__name__)


class VectorStore:
    """
    FAISS-based vector store for efficient similarity search.
    
    Why FAISS:
    - Optimized for large-scale similarity search
    - Fast approximate nearest neighbor search (HNSW or LSH)
    - Memory efficient (indexing 100M vectors with 1GB RAM)
    - Supports incremental index building
    
    Why not: Pinecone/Weaviate:
    - This is a local system, no cloud dependency
    - Easier to containerize and deploy
    - Full control over indexing strategy
    """
    
    def __init__(self, dimension: int = EMBEDDING_DIMENSION):
        """
        Initialize vector store.
        
        Args:
            dimension: Embedding vector dimension
        """
        if faiss is None:
            raise RuntimeError("FAISS not installed. Install via: pip install faiss-cpu or faiss-gpu")
        
        self.dimension = dimension
        self.index: Optional[faiss.IndexFlatIP] = None  # Inner product (for normalized vectors = cosine)
        self.metadata: Dict[int, Dict] = {}  # Maps index ID to chunk metadata
        self.chunk_count = 0
        
        # Try to load existing index
        if FAISS_INDEX_PATH.exists() and METADATA_PATH.exists():
            self.load()
    
    def _create_index(self):
        """
        Create a new FAISS index.
        Uses IndexFlatIP (Inner Product) for normalized vectors.
        With normalized embeddings, IP distance = cosine similarity.
        """
        # IndexFlatIP: exact search via inner product
        # Good for small-to-medium scale retrieval (<1M vectors)
        # Alternatives for larger scale:
        # - IndexIVFFlat: approximate search with coarse quantization
        # - IndexHNSW: graph-based approximate search
        self.index = faiss.IndexFlatIP(self.dimension)
        logger.info(f"Created new FAISS index with dimension {self.dimension}")
    
    def add_vectors(self, vectors: np.ndarray, metadata_list: List[Dict]) -> None:
        """
        Add embedded vectors to the index.
        
        Args:
            vectors: 2D array of shape (N, dimension) with normalized embeddings
            metadata_list: List of metadata dicts corresponding to each vector
                Expected keys: source_document, chunk_text, page_number (optional)
        """
        if len(vectors) == 0:
            logger.warning("No vectors provided to add")
            return
        
        if len(vectors) != len(metadata_list):
            raise ValueError(f"Vector count ({len(vectors)}) != metadata count ({len(metadata_list)})")
        
        # Ensure vectors are float32 (FAISS requirement)
        vectors = vectors.astype(np.float32)
        
        # Validate vectors
        if vectors.shape[1] != self.dimension:
            raise ValueError(f"Vector dimension {vectors.shape[1]} != index dimension {self.dimension}")
        
        # Initialize index if needed
        if self.index is None:
            self._create_index()
        
        # Add vectors to index
        start_idx = self.chunk_count
        self.index.add(vectors)
        
        # Store metadata with auto-incremented chunk IDs
        for i, metadata in enumerate(metadata_list):
            chunk_id = start_idx + i
            self.metadata[chunk_id] = {
                **metadata,
                'chunk_id': chunk_id
            }
        
        self.chunk_count += len(vectors)
        logger.info(f"Added {len(vectors)} vectors. Total chunks: {self.chunk_count}")
    
    def search(self, query_vector: np.ndarray, k: int = 5) -> List[Tuple[int, float, Dict]]:
        """
        Search for top-k most similar vectors.
        
        Args:
            query_vector: 1D query embedding (must be normalized)
            k: Number of results to return
            
        Returns:
            List of tuples: (chunk_id, similarity_score, metadata)
            Sorted by similarity (descending)
        """
        if self.index is None or self.chunk_count == 0:
            logger.warning("Vector store is empty")
            return []
        
        # Ensure query is float32 and properly shaped
        query_vector = query_vector.astype(np.float32).reshape(1, -1)
        
        # Validate query dimension
        if query_vector.shape[1] != self.dimension:
            raise ValueError(f"Query dimension {query_vector.shape[1]} != index dimension {self.dimension}")
        
        # Search for k nearest neighbors
        k = min(k, self.chunk_count)  # Don't request more than available
        distances, indices = self.index.search(query_vector, k)
        
        # Prepare results
        results = []
        for distance, idx in zip(distances[0], indices[0]):
            # Handle invalid indices (index returns -1 for not found)
            if idx < 0:
                continue
            
            # Distance from IndexFlatIP = cosine similarity for normalized vectors
            similarity_score = float(distance)
            metadata = self.metadata.get(int(idx), {})
            
            results.append((int(idx), similarity_score, metadata))
        
        return results
    
    def save(self, index_path: Path = FAISS_INDEX_PATH, metadata_path: Path = METADATA_PATH) -> None:
        """
        Persist index and metadata to disk.
        
        Args:
            index_path: Path to save FAISS index
            metadata_path: Path to save metadata pickle
        """
        if self.index is None:
            logger.warning("No index to save")
            return
        
        try:
            # Save FAISS index
            faiss.write_index(self.index, str(index_path))
            
            # Save metadata
            with open(metadata_path, 'wb') as f:
                pickle.dump(self.metadata, f)
            
            logger.info(f"Saved vector store: {index_path}, metadata: {metadata_path}")
        except Exception as e:
            logger.error(f"Failed to save vector store: {e}")
            raise
    
    def load(self, index_path: Path = FAISS_INDEX_PATH, metadata_path: Path = METADATA_PATH) -> None:
        """
        Load index and metadata from disk.
        
        Args:
            index_path: Path to FAISS index
            metadata_path: Path to metadata pickle
        """
        try:
            # Load FAISS index
            self.index = faiss.read_index(str(index_path))
            
            # Load metadata
            with open(metadata_path, 'rb') as f:
                self.metadata = pickle.load(f)
            
            # Update chunk count
            self.chunk_count = len(self.metadata)
            
            logger.info(f"Loaded vector store from {index_path}. Chunks: {self.chunk_count}")
        except Exception as e:
            logger.error(f"Failed to load vector store: {e}")
            raise
    
    def get_stats(self) -> Dict:
        """Get statistics about the vector store."""
        return {
            'total_chunks': self.chunk_count,
            'index_ready': self.index is not None,
            'dimension': self.dimension
        }


# Global vector store instance
_vector_store: Optional[VectorStore] = None


def get_vector_store() -> VectorStore:
    """Get or create singleton vector store."""
    global _vector_store
    
    if _vector_store is None:
        _vector_store = VectorStore()
    
    return _vector_store
