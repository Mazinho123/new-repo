"""
Routes for question answering endpoints.
Handles: retrieval, answer generation, metrics collection
"""

import time
import logging
from typing import List

from fastapi import APIRouter, HTTPException

from app.schemas import QuestionRequest, QuestionResponse, ChunkMetadata
from app.config import TOP_K_RETRIEVAL, SIMILARITY_THRESHOLD, LLM_MODEL
from app.services.embedding_service import get_embedding_service
from app.services.vector_store import get_vector_store
from app.services.llm_service import get_llm_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/qa", tags=["qa"])


@router.post("/ask", response_model=QuestionResponse)
async def ask_question(request: QuestionRequest) -> QuestionResponse:
    """
    Answer a question using RAG pipeline.
    
    Pipeline:
    1. Embed the question
    2. Retrieve top-k similar chunks from vector store
    3. Pass chunks as context to LLM
    4. LLM generates answer with context
    5. Return answer + retrieval metadata + metrics
    
    Args:
        request: QuestionRequest with question and optional top_k
        
    Returns:
        QuestionResponse with answer and retrieved chunks
        
    Raises:
        HTTPException: 400 for invalid question, 500 for processing error
    """
    request_start = time.time()
    
    try:
        # Initialize services
        embedding_service = get_embedding_service()
        vector_store = get_vector_store()
        llm_service = get_llm_service()
        
        # Step 1: Embed question
        logger.info(f"Processing question: {request.question[:100]}")
        question_embedding = embedding_service.embed_single(request.question)
        
        # Step 2: Retrieve similar chunks
        # Determine k: use request value or default
        k = request.top_k if request.top_k else TOP_K_RETRIEVAL
        
        search_results = vector_store.search(question_embedding, k=k)
        
        if not search_results:
            logger.warning(f"No relevant chunks found for: {request.question}")
            return QuestionResponse(
                answer="I couldn't find relevant information in the document store to answer your question.",
                retrieved_chunks=[],
                latency_ms=(time.time() - request_start) * 1000,
                model_used=llm_service.get_model_info()["model"]
            )
        
        # Filter by similarity threshold - DISABLED FOR TESTING
        # Low similarity indicates poor semantic match
        # filtered_results = [r for r in search_results if r[1] >= SIMILARITY_THRESHOLD]
        filtered_results = search_results  # Take all results for now
        
        if not filtered_results:
            logger.warning(f"No chunks above similarity threshold {SIMILARITY_THRESHOLD}")
            return QuestionResponse(
                answer="The retrieved information is not sufficiently relevant to answer your question.",
                retrieved_chunks=[],
                latency_ms=(time.time() - request_start) * 1000,
                model_used=llm_service.get_model_info()["model"]
            )
        
        # Prepare retrieved chunks metadata
        retrieved_chunks_list = []
        context_texts = []
        
        for chunk_id, similarity_score, metadata in filtered_results:
            chunk_metadata = ChunkMetadata(
                chunk_id=chunk_id,
                source_document=metadata.get('source_document', 'unknown'),
                chunk_text=metadata.get('chunk_text', '')[:500],  # Truncate for response
                similarity_score=similarity_score,
                page_number=metadata.get('page_number')
            )
            retrieved_chunks_list.append(chunk_metadata)
            context_texts.append(metadata.get('chunk_text', ''))
        
        logger.info(f"Retrieved {len(context_texts)} relevant chunks with avg similarity {sum(r[1] for r in filtered_results) / len(filtered_results):.3f}")
        
        # Step 3: Generate answer using LLM
        try:
            answer = llm_service.generate_answer(request.question, context_texts)
        except Exception as e:
            logger.error(f"LLM answer generation failed: {e}")
            raise HTTPException(status_code=500, detail=f"Answer generation failed: {str(e)}")
        
        # Calculate total latency
        total_latency_ms = (time.time() - request_start) * 1000
        
        logger.info(f"Question answered in {total_latency_ms:.2f}ms")
        
        return QuestionResponse(
            answer=answer,
            retrieved_chunks=retrieved_chunks_list,
            latency_ms=total_latency_ms,
            model_used=llm_service.get_model_info()["model"]
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Question answering failed: {e}")
        raise HTTPException(status_code=500, detail=f"Question answering failed: {str(e)}")


@router.get("/health", tags=["qa"])
async def health_check():
    """
    Health check for QA service.
    Verifies vector store is loaded and accessible.
    """
    try:
        vector_store = get_vector_store()
        stats = vector_store.get_stats()
        
        return {
            "status": "healthy",
            "vector_store_ready": stats['index_ready'],
            "documents_indexed": stats['total_chunks']
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Service unavailable")
