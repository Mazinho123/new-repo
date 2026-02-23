"""
Routes for document management endpoints.
Handles: file upload, background processing, document listing
"""

import os
import logging
import tempfile
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse

from app.schemas import DocumentUploadResponse, ErrorResponse
from app.config import SUPPORTED_FILE_TYPES, MAX_FILE_SIZE_MB
from app.services.document_processor import DocumentProcessor

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["documents"])

# Global document processor instance
document_processor = DocumentProcessor()


def _validate_file(file: UploadFile) -> None:
    """
    Validate uploaded file before processing.
    
    Args:
        file: Uploaded file object
        
    Raises:
        ValueError: If file validation fails
    """
    # Check file type
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in SUPPORTED_FILE_TYPES:
        raise ValueError(f"File type {file_ext} not supported. Use: {SUPPORTED_FILE_TYPES}")
    
    # Note: File size checked at FastAPI level, but we can add application-level check
    # This would require reading the file, so we skip for now


async def _process_document_background(file_path: str, file_name: str) -> None:
    """
    Background task: process document asynchronously.
    Performs chunking, embedding, and vector store ingestion.
    
    Why background task:
    - File processing can take 30+ seconds for large documents
    - User shouldn't wait; response sent immediately
    - Processing happens in separate thread
    
    Args:
        file_path: Temporary file path
        file_name: Original file name
    """
    try:
        logger.info(f"Starting background processing of {file_name}")
        metrics = document_processor.process_document(file_path, file_name)
        logger.info(f"Background processing complete: {metrics}")
    except Exception as e:
        logger.error(f"Background processing failed: {e}")
    finally:
        # Clean up temporary file
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                logger.info(f"Cleaned up temporary file: {file_path}")
        except Exception as e:
            logger.warning(f"Failed to clean up temp file: {e}")


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(file: UploadFile = File(...), background_tasks: BackgroundTasks = None) -> DocumentUploadResponse:
    """
    Upload and ingest a document.
    
    Endpoint receives file, validates it, saves to temp location,
    and queues background processing task.
    
    Args:
        file: Uploaded file (PDF or TXT)
        background_tasks: FastAPI background tasks manager
        
    Returns:
        DocumentUploadResponse with status and metadata
        
    Raises:
        HTTPException: 400 for invalid file, 413 for size limit
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is empty")
    
    try:
        # Validate file
        _validate_file(file)
        
        # Read file content
        content = await file.read()
        file_size_bytes = len(content)
        
        # Check size limit
        max_bytes = MAX_FILE_SIZE_MB * 1024 * 1024
        if file_size_bytes > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File too large. Max: {MAX_FILE_SIZE_MB}MB, Got: {file_size_bytes / (1024*1024):.1f}MB"
            )
        
        # Save to temporary file
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=Path(file.filename).suffix)
        temp_file.write(content)
        temp_file.close()
        
        logger.info(f"Uploaded file saved: {temp_file.name} ({file_size_bytes} bytes)")
        
        # Queue background processing task
        if background_tasks:
            background_tasks.add_task(
                _process_document_background,
                file_path=temp_file.name,
                file_name=file.filename
            )
        else:
            logger.warning("BackgroundTasks not available, processing synchronously")
            await _process_document_background(temp_file.name, file.filename)
        
        return DocumentUploadResponse(
            status="processing",
            document_name=file.filename,
            file_size_bytes=file_size_bytes,
            chunks_created=0,  # Will be determined during background processing
            message=f"Document uploaded successfully. Processing in background..."
        )
    
    except ValueError as e:
        logger.error(f"File validation error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.get("/stats", tags=["documents"])
async def get_document_stats():
    """
    Get statistics about ingested documents and processing.
    
    Returns:
        Stats including vector store info and processor configuration
    """
    try:
        stats = document_processor.get_processing_stats()
        return {
            "status": "ok",
            "processor_stats": stats
        }
    except Exception as e:
        logger.error(f"Failed to get stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))
