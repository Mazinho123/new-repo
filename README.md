# RAG Q&A System

A production-quality Retrieval-Augmented Generation (RAG) based Question Answering system built with FastAPI, FAISS, and sentence-transformers.

**Key Features**:
-  Document upload (PDF, TXT)
-  Semantic search with FAISS
-  LLM-powered answer generation
-  Async background processing
-  Rate limiting
- Transparent retrieval metrics
-  Modular, production-ready architecture

---

## Quick Start

### 1. Prerequisites

- Python 3.10+
- pip or conda

### 2. Installation

```bash
# Clone repository (or download)
cd rag_qa_system

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Download embedding model (one-time)
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"
```

### 3. Configuration

```bash
# Copy environment template
cp .env.example .env

# Edit .env with your settings
# IMPORTANT: Add your OpenAI API key
nano .env  # or edit in your editor
```

Example `.env`:
```
OPENAI_API_KEY=sk-your-actual-key-here
LLM_BACKEND=openai
LLM_MODEL=gpt-3.5-turbo
```

### 4. Run the Application

```bash
# Start FastAPI server
python -m app.main

# Or with custom port:
python -m app.main --port 8001

# Server will be available at http://localhost:8000
# Interactive API docs: http://localhost:8000/api/docs
```

---

## API Usage Guide

### Endpoint 1: Upload Document

**Endpoint**: `POST /documents/upload`

**Purpose**: Upload and ingest a document (PDF or TXT)

**Request**:
```bash
curl -X POST http://localhost:8000/documents/upload \
  -F "file=@path/to/document.pdf"
```

Or with Python:
```python
import requests

with open('company_policies.pdf', 'rb') as f:
    response = requests.post(
        'http://localhost:8000/documents/upload',
        files={'file': f}
    )
    print(response.json())
```

**Response**:
```json
{
  "status": "processing",
  "document_name": "company_policies.pdf",
  "file_size_bytes": 125000,
  "chunks_created": 0,
  "message": "Document uploaded successfully. Processing in background..."
}
```

**How It Works**:
1. File is validated (type, size)
2. Saved to temporary location
3. Background task queued for processing
4. Response returned immediately
5. Processing happens asynchronously:
   - Text extraction
   - Chunking (512 tokens, 20% overlap)
   - Embedding generation (384D vectors)
   - Storage in FAISS index

**Supported Formats**:
- `.pdf` - PDF documents (text-based, not scanned)
- `.txt` - Plain text files (any encoding)

**Size Limits**:
- Max file size: 50MB
- Max embeddings stored: ~100k chunks

---

### Endpoint 2: Ask Question

**Endpoint**: `POST /qa/ask`

**Purpose**: Ask a question and get an answer based on uploaded documents

**Request**:
```bash
curl -X POST http://localhost:8000/qa/ask \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is the return policy?",
    "top_k": 3
  }'
```

Or with Python:
```python
import requests

payload = {
    "question": "What is the company return policy?",
    "top_k": 3
}

response = requests.post(
    'http://localhost:8000/qa/ask',
    json=payload
)

result = response.json()
print(f"Answer: {result['answer']}")
print(f"Latency: {result['latency_ms']}ms")
```

**Response**:
```json
{
  "answer": "Our return policy allows customers to return items within 30 days of purchase with proof of receipt. Items must be in original condition. Damaged or used items are not eligible for return.",
  "retrieved_chunks": [
    {
      "chunk_id": 5,
      "source_document": "company_policies.pdf",
      "chunk_text": "Return Policy: We accept returns within 30 days of purchase with proof of receipt. Items must be in original condition...",
      "similarity_score": 0.92,
      "page_number": 2
    },
    {
      "chunk_id": 12,
      "source_document": "company_policies.pdf",
      "chunk_text": "Damaged or used items are not eligible for return per section 4.2 of this policy.",
      "similarity_score": 0.87,
      "page_number": 3
    }
  ],
  "latency_ms": 245.5,
  "model_used": "gpt-3.5-turbo"
}
```

**Pipeline**:
1. Question is embedded (384D vector)
2. Vector similarity search in FAISS
3. Top-k chunks retrieved (ranked by similarity)
4. Chunks filtered by similarity threshold (0.5)
5. Context passed to LLM with system prompt
6. LLM generates factual answer
7. Response includes answer + metadata + metrics

**Parameters**:
- `question` (required): Your question (5-500 chars)
- `top_k` (optional): Number of chunks to retrieve (1-10, default: 3)

---

### Endpoint 3: Document Statistics

**Endpoint**: `GET /documents/stats`

**Purpose**: Get information about indexed documents and system configuration

**Request**:
```bash
curl http://localhost:8000/documents/stats
```

**Response**:
```json
{
  "status": "ok",
  "processor_stats": {
    "chunk_size": 512,
    "chunk_overlap": 100,
    "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
    "vector_store_stats": {
      "total_chunks": 247,
      "index_ready": true,
      "dimension": 384
    }
  }
}
```

---

### Endpoint 4: Health Check

**Endpoint**: `GET /qa/health`

**Purpose**: Check if QA service is operational

**Request**:
```bash
curl http://localhost:8000/qa/health
```

**Response**:
```json
{
  "status": "healthy",
  "vector_store_ready": true,
  "documents_indexed": 247
}
```

---

## Complete Workflow Example

### Scenario: Onboarding Employee with Company Policies

```python
import requests
import json
from pathlib import Path

BASE_URL = "http://localhost:8000"

# Step 1: Upload company handbook
print("📄 Uploading company handbook...")
with open('handbook.pdf', 'rb') as f:
    response = requests.post(
        f"{BASE_URL}/documents/upload",
        files={'file': f}
    )
    upload_result = response.json()
    print(f"Status: {upload_result['status']}")
    print(f"File size: {upload_result['file_size_bytes']} bytes")

# Wait for background processing to complete
import time
print("⏳ Processing document (this may take 30 seconds)...")
time.sleep(30)

# Step 2: Check system status
print("✓ Document processing complete. Checking system...")
response = requests.get(f"{BASE_URL}/documents/stats")
stats = response.json()
print(f"Indexed chunks: {stats['processor_stats']['vector_store_stats']['total_chunks']}")

# Step 3: Ask questions
questions = [
    "What is the vacation policy?",
    "How much are health insurance premiums?",
    "What is the code of conduct?",
    "When do I get paid?",
    "Can I work from home?"
]

for question in questions:
    print(f"\n❓ Question: {question}")
    
    response = requests.post(
        f"{BASE_URL}/qa/ask",
        json={"question": question, "top_k": 3}
    )
    
    result = response.json()
    print(f"✓ Answer: {result['answer'][:200]}...")
    print(f"  Confidence: {result['retrieved_chunks'][0]['similarity_score']:.2%}")
    print(f"  Latency: {result['latency_ms']:.0f}ms")
```

---

## Architecture Overview

```
User Upload
    ↓
[FastAPI Endpoint]
    ↓
[Rate Limiter]
    ↓
[Document Processor]
    ├─→ Extract Text (PyPDF2/TXT)
    ├─→ Chunk Text (512 tokens, 20% overlap)
    ├─→ Embed Chunks (sentence-transformers)
    └─→ Store in FAISS + Metadata

User Question
    ↓
[FastAPI Endpoint]
    ↓
[Rate Limiter]
    ↓
[Question Embedding]
    ↓
[FAISS Similarity Search]
    ↓
[Chunk Filtering]
    ↓
[LLM Answer Generation]
    ↓
[Return Response]
```

For detailed architecture, see [ARCHITECTURE.md](ARCHITECTURE.md).

---

## Configuration & Tuning

### Key Configuration Parameters

Edit `app/config.py`:

```python
# Chunking
CHUNK_SIZE = 512        # Tokens per chunk (larger = less precise)
CHUNK_OVERLAP = 100     # Overlap between chunks (more = more context)

# Retrieval
TOP_K_RETRIEVAL = 3     # How many chunks to retrieve
SIMILARITY_THRESHOLD = 0.5  # Minimum similarity score

# Rate Limiting
RATE_LIMIT_REQUESTS = 10    # Max requests
RATE_LIMIT_WINDOW_SECONDS = 60  # Per this many seconds

# LLM
LLM_TEMPERATURE = 0.3   # Lower = more factual, higher = more creative
LLM_MAX_TOKENS = 500    # Max answer length
```

### Tuning for Different Scenarios

**For Speed (minimize latency)**:
```python
CHUNK_SIZE = 1024        # Fewer chunks to search
TOP_K_RETRIEVAL = 1      # Fewer chunks to LLM
```

**For Accuracy (better answers)**:
```python
CHUNK_SIZE = 256         # More granular chunks
TOP_K_RETRIEVAL = 5      # More context for LLM
SIMILARITY_THRESHOLD = 0.3  # Accept more matches
```

**For Small Datasets**:
```python
CHUNK_OVERLAP = 150      # More redundancy helps with small data
```

---

## Troubleshooting

### Issue: "No OPENAI_API_KEY in environment"

**Solution**: Add your OpenAI API key to `.env`:
```
OPENAI_API_KEY=sk-your-key-here
```

Or set in terminal:
```bash
export OPENAI_API_KEY=sk-your-key-here  # Linux/Mac
set OPENAI_API_KEY=sk-your-key-here     # Windows
```

### Issue: "Vector store is empty"

**Solution**: Upload a document first
```bash
curl -X POST http://localhost:8000/documents/upload -F "file=@document.pdf"
```

Wait 30 seconds for background processing.

### Issue: "Rate limit exceeded" (429)

**Solution**: Wait 60 seconds before making more requests. Configured to 10 requests per 60 seconds.

To adjust:
```python
# In config.py
RATE_LIMIT_REQUESTS = 20  # Allow more
RATE_LIMIT_WINDOW_SECONDS = 120  # Longer window
```

### Issue: "PDF extraction failed"

**Solution**: Ensure PDF is text-based (not scanned/image-based)
- Scanned PDFs need OCR (not implemented)
- Try opening PDF in text editor to verify

### Issue: "Model download timeout"

**Solution**: Pre-download embedding model
```python
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"
```

---

## Advanced Usage

### Using Local LLM (Ollama)

If you want to avoid OpenAI API costs:

1. **Install Ollama**: https://ollama.ai
2. **Run Ollama**: `ollama serve`
3. **Pull a model**: `ollama pull llama2` (or mistral, neural-chat)
4. **Configure app**:

Edit `.env`:
```
LLM_BACKEND=ollama
OLLAMA_ENDPOINT=http://localhost:11434
LLM_MODEL=llama2
```

Benefits:
- No API costs
- Works offline
- Privacy (data stays local)
- Slower (5-30s on CPU vs 0.2s with OpenAI)

### Batch Processing Documents

```python
from pathlib import Path
import requests
import time

docs_dir = Path("documents/")

for pdf_file in docs_dir.glob("*.pdf"):
    print(f"Uploading {pdf_file.name}...")
    
    with open(pdf_file, 'rb') as f:
        requests.post(
            "http://localhost:8000/documents/upload",
            files={'file': f}
        )
    
    time.sleep(2)  # Small delay between uploads

print("All documents queued for processing")
```

### Monitoring with Metrics

```python
import requests
from datetime import datetime

response = requests.get("http://localhost:8000/documents/stats")
stats = response.json()

log_entry = {
    "timestamp": datetime.now().isoformat(),
    "chunks_indexed": stats['processor_stats']['vector_store_stats']['total_chunks'],
    "embedding_model": stats['processor_stats']['embedding_model']
}

print(json.dumps(log_entry, indent=2))
```

---

## Testing

```bash
# Run tests
pytest tests/

# Run specific test
pytest tests/test_api.py::test_upload_document

# With coverage
pytest --cov=app tests/
```

---

## Production Deployment

### With Gunicorn (Recommended)

```bash
pip install gunicorn

# Run with 4 workers
gunicorn -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000 app.main:app
```

### With Docker

```dockerfile
FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["gunicorn", "-w", "4", "-k", "uvicorn.workers.UvicornWorker", "--bind", "0.0.0.0:8000", "app.main:app"]
```

Build and run:
```bash
docker build -t rag-qa-system .
docker run -p 8000:8000 -e OPENAI_API_KEY=sk-... rag-qa-system
```

### With systemd (Linux)

Create `/etc/systemd/system/rag-qa.service`:
```ini
[Unit]
Description=RAG Q&A System
After=network.target

[Service]
Type=notify
User=www-data
WorkingDirectory=/opt/rag_qa_system
ExecStart=/opt/rag_qa_system/venv/bin/gunicorn \
    -w 4 \
    -k uvicorn.workers.UvicornWorker \
    --bind 0.0.0.0:8000 \
    app.main:app
Environment="OPENAI_API_KEY=sk-..."

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl enable rag-qa
sudo systemctl start rag-qa
```

---

## Performance Metrics

### Expected Performance (typical hardware)

| Operation | Latency | Notes |
|-----------|---------|-------|
| Embed question | 50ms | CPU-bound |
| Vector search (10k chunks) | 5ms | FAISS exact search |
| LLM inference | 200-2000ms | Network + inference |
| Full Q&A | ~300-2500ms | Mostly LLM latency |
| Document upload response | <100ms | User gets immediate response |
| Background processing (50-page PDF) | 30-60s | Chunking + embedding |

### Memory Usage

| Component | Size |
|-----------|------|
| Embedding model | 80MB |
| Application runtime | 20MB |
| Vector store (1000 chunks) | ~2MB |
| Metadata (1000 chunks) | ~100KB |
| **Total (baseline)** | **~100MB** |
| Per 10k chunks | +~20MB |

### Scalability Limits

| Dimension | Limit | Bottleneck |
|-----------|-------|------------|
| Documents | Unlimited | Only disk space |
| Chunks (IndexFlatIP) | 1M | Becomes slow (linear search) |
| Concurrent users | ~50 per CPU core | Rate limiting + queue depth |
| Answer latency | ~5s | LLM API timeout |

---

## Architecture Decision Records

See [ARCHITECTURE.md](ARCHITECTURE.md) for:
- Why 512-token chunks
- Why FAISS over alternatives
- Why sentence-transformers embeddings
- Rate limiting algorithm details
- Retrieval failure cases

See [DESIGN_DECISIONS.md](DESIGN_DECISIONS.md) for:
- Observed semantic mismatch failure case
- Similarity score tracking metrics
- Latency measurements and optimization
- Complete tuning guide

---

## Contributing

This is a reference implementation for RAG systems. Feel free to:
- Extend with authentication
- Add vector store alternatives (Pinecone, Weaviate)
- Improve document extraction (OCR, HTML parsing)
- Add caching layer
- Implement distributed processing

---

## License

MIT - Feel free to use for any purpose

---

## Support

For issues or questions:
1. Check [Troubleshooting](#troubleshooting) section
2. Review error logs in stdout
3. Check `/qa/health` endpoint status
4. Verify `.env` configuration

---

## Summary

This RAG Q&A system demonstrates:
-  Clean, modular architecture
-  Production-ready error handling
-  Transparent design decisions (see ARCHITECTURE.md)
-  Clear performance metrics
-  Configurable for different scenarios
-  Scalable to thousands of documents

Perfect for interview demonstrations, assignments, or as a foundation for production systems.

**Next Steps**:
1. Read [ARCHITECTURE.md](ARCHITECTURE.md) for system design
2. Read [DESIGN_DECISIONS.md](DESIGN_DECISIONS.md) for technical details
3. Follow Quick Start to run locally
4. Try the API examples
5. Customize for your use case
