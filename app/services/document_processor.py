"""
Document processing pipeline: chunking, embedding, and vector store ingestion.
This is the core ETL for document preparation.
"""

import logging
import time
from typing import List, Tuple, Optional
from dataclasses import dataclass

from app.config import CHUNK_SIZE, CHUNK_OVERLAP
from app.utils.file_handlers import extract_document_text
from app.services.embedding_service import get_embedding_service
from app.services.vector_store import get_vector_store

logger = logging.getLogger(__name__)


@dataclass
class ProcessingMetrics:
    """Tracks processing performance metrics."""
    file_name: str
    total_tokens: int
    chunk_count: int
    embedding_time_ms: float
    ingestion_time_ms: float
    total_time_ms: float


class DocumentProcessor:
    """
    Orchestrates document processing: extraction → chunking → embedding → ingestion.
    
    Processing pipeline:
    1. Extract text from file (PDF/TXT)
    2. Split text into overlapping chunks
    3. Embed chunks using sentence-transformers
    4. Store embeddings and metadata in FAISS
    """
    
    def __init__(self, chunk_size: int = CHUNK_SIZE, chunk_overlap: int = CHUNK_OVERLAP):
        """
        Initialize processor with chunking parameters.
        
        Args:
            chunk_size: Target chunk size in tokens (~3 chars per token)
            chunk_overlap: Overlap between chunks to maintain context
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.embedding_service = get_embedding_service()
        self.vector_store = get_vector_store()
    
    def _chunk_text(self, text: str, file_name: str, page_number: int = 1) -> List[Tuple[str, Dict]]:
        """
        Split text into overlapping chunks with metadata.
        
        Why overlapping chunks:
        - Prevents important information from being cut off at chunk boundaries
        - Query might hit boundary and need context from adjacent chunks
        - 20% overlap (100 tokens out of 512) balances redundancy vs efficiency
        
        Args:
            text: Full document text
            file_name: Source document name
            page_number: Page number for PDF (1 for TXT)
            
        Returns:
            List of (chunk_text, metadata_dict) tuples
        """
        # Convert character-based chunk size to approximate tokens
        # Rough estimate: 1 token ≈ 3-4 characters
        char_chunk_size = self.chunk_size * 4
        char_overlap = self.chunk_overlap * 4
        
        # Split text into chunks with overlap
        chunks = []
        start_idx = 0
        
        while start_idx < len(text):
            # Calculate chunk end position
            end_idx = min(start_idx + char_chunk_size, len(text))
            
            # Try to break at sentence boundary (better semantics)
            if end_idx < len(text):
                # Look for nearest period within last 100 chars
                last_period = text.rfind('.', max(end_idx - 100, start_idx), end_idx)
                if last_period > start_idx + char_chunk_size // 2:
                    end_idx = last_period + 1
            
            chunk_text = text[start_idx:end_idx].strip()
            
            if len(chunk_text.split()) > 10:  # Only include chunks with meaningful content
                metadata = {
                    'source_document': file_name,
                    'chunk_text': chunk_text,  # Store the actual text!
                    'page_number': page_number,
                    'char_start': start_idx,
                    'char_end': end_idx
                }
                chunks.append((chunk_text, metadata))
            
            # Move start position with overlap
            start_idx = end_idx - char_overlap
            
            # Prevent infinite loop on very short overlap
            if start_idx <= len(chunks[-1][0]) if chunks else 0:
                start_idx = end_idx
        
        logger.info(f"Created {len(chunks)} chunks from {file_name}")
        return chunks
    
    def _extract_page_number(self, chunk_text: str) -> int:
        """
        Extract page number from text if present.
        Used for PDF documents where [PAGE N] delimiter is included.
        """
        if "[PAGE " in chunk_text:
            try:
                page_str = chunk_text.split("[PAGE ")[1].split("]")[0]
                return int(page_str)
            except (IndexError, ValueError):
                return 1
        return 1
    
    def process_document(self, file_path: str, file_name: str) -> ProcessingMetrics:
        """
        Complete document processing pipeline.
        
        Args:
            file_path: Path to uploaded file
            file_name: Original file name
            
        Returns:
            ProcessingMetrics with performance data
        """
        start_time = time.time()
        
        try:
            # Step 1: Extract text from file
            logger.info(f"Extracting text from {file_name}")
            text, page_count, status = extract_document_text(file_path, file_name)
            
            total_tokens = len(text.split())  # Rough token count
            logger.info(f"Extracted {total_tokens} tokens from {file_name}")
            
            # Step 2: Chunk the text
            logger.info(f"Chunking text with size={self.chunk_size}, overlap={self.chunk_overlap}")
            chunks = self._chunk_text(text, file_name, page_number=1)
            
            if not chunks:
                raise ValueError("No valid chunks created from document")
            
            # Step 3: Embed chunks
            embedding_start = time.time()
            chunk_texts = [chunk[0] for chunk in chunks]
            embeddings = self.embedding_service.embed_batch(chunk_texts)
            embedding_time_ms = (time.time() - embedding_start) * 1000
            
            logger.info(f"Embedded {len(chunks)} chunks in {embedding_time_ms:.2f}ms")
            
            # Step 4: Ingest into vector store
            ingestion_start = time.time()
            metadata_list = [chunk[1] for chunk in chunks]
            self.vector_store.add_vectors(embeddings, metadata_list)
            self.vector_store.save()  # Persist to disk
            ingestion_time_ms = (time.time() - ingestion_start) * 1000
            
            total_time_ms = (time.time() - start_time) * 1000
            
            metrics = ProcessingMetrics(
                file_name=file_name,
                total_tokens=total_tokens,
                chunk_count=len(chunks),
                embedding_time_ms=embedding_time_ms,
                ingestion_time_ms=ingestion_time_ms,
                total_time_ms=total_time_ms
            )
            
            logger.info(f"Document processing complete. Metrics: {metrics}")
            return metrics
            
        except Exception as e:
            logger.error(f"Document processing failed for {file_name}: {e}")
            raise
    
    def get_processing_stats(self) -> dict:
        """Get statistics about the processor."""
        return {
            'chunk_size': self.chunk_size,
            'chunk_overlap': self.chunk_overlap,
            'embedding_model': self.embedding_service.model_name,
            'vector_store_stats': self.vector_store.get_stats()
        }
