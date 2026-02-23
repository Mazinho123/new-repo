"""
Main FastAPI application.
Entry point for the RAG Q&A system.
"""

import logging
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Load environment variables from .env file
load_dotenv()

from app.config import LOG_LEVEL
from app.middleware.rate_limiter import RateLimitMiddleware
from app.routes import documents, questions

# Configure logging
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="RAG Q&A System",
    description="Retrieval-Augmented Generation based Question Answering",
    version="1.0.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# Add rate limiting middleware
rate_limit_middleware = RateLimitMiddleware(app)
# app.add_middleware(lambda app: rate_limit_middleware)

# Include routers
app.include_router(documents.router)
app.include_router(questions.router)

# Root endpoint
@app.get("/", tags=["health"])
async def root():
    """Root endpoint - service health check."""
    return {
        "service": "RAG Q&A System",
        "status": "running",
        "docs": "/api/docs"
    }


@app.get("/health", tags=["health"])
async def health_check():
    """
    Application health check endpoint.
    Returns system status and configuration info.
    """
    return {
        "status": "healthy",
        "service": "RAG Q&A System",
        "version": "1.0.0"
    }


# Global exception handlers
@app.exception_handler(ValueError)
async def value_error_handler(request, exc):
    """Handle ValueError exceptions."""
    logger.error(f"Validation error: {exc}")
    return JSONResponse(
        status_code=400,
        content={
            "error": "ValidationError",
            "detail": str(exc)
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handle unhandled exceptions."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "InternalServerError",
            "detail": "An unexpected error occurred"
        }
    )


# Startup event
@app.on_event("startup")
async def startup_event():
    """Initialize services on application startup."""
    logger.info("Starting RAG Q&A System...")
    
    try:
        # Initialize vector store
        from app.services.vector_store import get_vector_store
        vector_store = get_vector_store()
        stats = vector_store.get_stats()
        logger.info(f"Vector store initialized. Chunks: {stats['total_chunks']}")
        
        # Initialize embedding service
        from app.services.embedding_service import get_embedding_service
        embedding_service = get_embedding_service()
        logger.info(f"Embedding service initialized with model: {embedding_service.model_name}")
        
        # Initialize LLM service
        from app.services.llm_service import get_llm_service
        llm_service = get_llm_service()
        llm_info = llm_service.get_model_info()
        logger.info(f"LLM service initialized: {llm_info}")
        
        logger.info("All services initialized successfully!")
        
    except Exception as e:
        logger.error(f"Startup initialization failed: {e}")
        # Don't exit - services might initialize on first use


# Shutdown event
@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on application shutdown."""
    logger.info("Shutting down RAG Q&A System...")
    
    try:
        # Save vector store to ensure no data loss
        from app.services.vector_store import _vector_store
        if _vector_store is not None:
            _vector_store.save()
            logger.info("Vector store saved")
    except Exception as e:
        logger.error(f"Shutdown error: {e}")


if __name__ == "__main__":
    import uvicorn
    
    # Run development server
    # For production, use: gunicorn -w 4 -k uvicorn.workers.UvicornWorker app.main:app
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level=LOG_LEVEL.lower()
    )
