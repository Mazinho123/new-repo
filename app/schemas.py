"""
Pydantic schemas for request/response validation.
Ensures type safety and automatic API documentation via Swagger.
"""

from typing import Optional, List
from pydantic import BaseModel, Field, validator


class DocumentUploadRequest(BaseModel):
    """Schema for document upload endpoint."""
    # File content will be handled separately (multipart/form-data)
    # This schema is for potential metadata
    doc_name: Optional[str] = Field(None, description="Optional custom document name")

    class Config:
        schema_extra = {
            "example": {
                "doc_name": "company_policies.pdf"
            }
        }


class ChunkMetadata(BaseModel):
    """Metadata for a retrieved chunk."""
    chunk_id: int = Field(..., description="Unique chunk identifier")
    source_document: str = Field(..., description="Name of source document")
    chunk_text: str = Field(..., description="Actual text content")
    similarity_score: float = Field(..., ge=0.0, le=1.0, description="Cosine similarity (0-1)")
    page_number: Optional[int] = Field(None, description="Page number for PDF documents")

    class Config:
        schema_extra = {
            "example": {
                "chunk_id": 0,
                "source_document": "company_policies.pdf",
                "chunk_text": "Our company values transparency and innovation...",
                "similarity_score": 0.87,
                "page_number": 1
            }
        }


class QuestionRequest(BaseModel):
    """Schema for question answering endpoint."""
    question: str = Field(..., min_length=5, max_length=500, description="User question")
    top_k: int = Field(3, ge=1, le=10, description="Number of retrieval chunks")

    @validator('question')
    def question_not_empty(cls, v):
        """Ensure question is not just whitespace."""
        if not v.strip():
            raise ValueError('Question cannot be empty')
        return v.strip()

    class Config:
        schema_extra = {
            "example": {
                "question": "What is our company's return policy?",
                "top_k": 3
            }
        }


class QuestionResponse(BaseModel):
    """Schema for question answering response."""
    answer: str = Field(..., description="LLM-generated answer")
    retrieved_chunks: List[ChunkMetadata] = Field(..., description="Retrieved context chunks")
    latency_ms: float = Field(..., ge=0, description="Total processing time in milliseconds")
    model_used: str = Field(..., description="LLM model identifier")

    class Config:
        schema_extra = {
            "example": {
                "answer": "Our company offers a 30-day return policy for most items...",
                "retrieved_chunks": [
                    {
                        "chunk_id": 5,
                        "source_document": "policies.pdf",
                        "chunk_text": "Return policies...",
                        "similarity_score": 0.92,
                        "page_number": 2
                    }
                ],
                "latency_ms": 245.5,
                "model_used": "gpt-3.5-turbo"
            }
        }


class DocumentUploadResponse(BaseModel):
    """Schema for document upload response."""
    status: str = Field(..., description="Upload status (success/processing/error)")
    document_name: str = Field(..., description="Uploaded document name")
    file_size_bytes: int = Field(..., description="File size in bytes")
    chunks_created: int = Field(..., description="Number of chunks created")
    message: str = Field(..., description="Status message")

    class Config:
        schema_extra = {
            "example": {
                "status": "processing",
                "document_name": "company_policies.pdf",
                "file_size_bytes": 125000,
                "chunks_created": 45,
                "message": "Document uploaded successfully. Processing in background..."
            }
        }


class HealthCheckResponse(BaseModel):
    """Schema for health check endpoint."""
    status: str = Field(..., description="Service status")
    vector_store_ready: bool = Field(..., description="Vector store initialized")
    documents_indexed: int = Field(..., description="Total indexed documents")

    class Config:
        schema_extra = {
            "example": {
                "status": "healthy",
                "vector_store_ready": True,
                "documents_indexed": 3
            }
        }


class ErrorResponse(BaseModel):
    """Schema for error responses."""
    error: str = Field(..., description="Error type")
    detail: str = Field(..., description="Error detail message")
    status_code: int = Field(..., description="HTTP status code")

    class Config:
        schema_extra = {
            "example": {
                "error": "FileUploadError",
                "detail": "File type .doc not supported. Use .pdf or .txt",
                "status_code": 400
            }
        }
