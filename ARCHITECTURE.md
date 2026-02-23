# RAG Q&A System Architecture

## High-Level Overview

This document explains the architecture decisions and technical rationale for the RAG (Retrieval-Augmented Generation) Q&A system.

```
┌─────────────────────────────────────────────────────────────────┐
│                        FastAPI Application                       │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │                    Rate Limiting Middleware                │ │
│  │  (Token Bucket Algorithm - 10 req/60s per IP)             │ │
│  └────────────────────────────────────────────────────────────┘ │
│                             ↓                                    │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │                    Document Upload Route                    ││
│  │  ┌─────────────────────────────────────────────────────┐   ││
│  │  │ 1. Receive File Upload (PDF/TXT)                   │   ││
│  │  │ 2. Validate & Store Temporarily                    │   ││
│  │  │ 3. Queue Background Processing Task               │   ││
│  │  │ 4. Return Immediately (Async)                     │   ││
│  │  └─────────────────────────────────────────────────────┘   ││
│  │                             ↓                                ││
│  │  ┌─────────────────────────────────────────────────────┐   ││
│  │  │      Background: Document Processing Pipeline       │   ││
│  │  │  ┌─────────────────────────────────────────────┐    │   ││
│  │  │  │ Step 1: Text Extraction                    │    │   ││
│  │  │  │ • PyPDF2 for PDFs                          │    │   ││
│  │  │  │ • Standard file reading for TXT            │    │   ││
│  │  │  │ • Output: Raw text with page markers       │    │   ││
│  │  │  └─────────────────────────────────────────────┘    │   ││
│  │  │                      ↓                               │   ││
│  │  │  ┌─────────────────────────────────────────────┐    │   ││
│  │  │  │ Step 2: Text Chunking                      │    │   ││
│  │  │  │ • Chunk size: 512 tokens (~1500 chars)     │    │   ││
│  │  │  │ • Overlap: 100 tokens (20%)                │    │   ││
│  │  │  │ • Sentence-aware splitting                 │    │   ││
│  │  │  │ • Output: Overlapping chunks with metadata │    │   ││
│  │  │  └─────────────────────────────────────────────┘    │   ││
│  │  │                      ↓                               │   ││
│  │  │  ┌─────────────────────────────────────────────┐    │   ││
│  │  │  │ Step 3: Embedding Generation               │    │   ││
│  │  │  │ • Model: sentence-transformers/all-MiniLM  │    │   ││
│  │  │  │ • Dimension: 384D                          │    │   ││
│  │  │  │ • Normalized (unit vectors)                │    │   ││
│  │  │  │ • Output: 384D vectors per chunk           │    │   ││
│  │  │  └─────────────────────────────────────────────┘    │   ││
│  │  │                      ↓                               │   ││
│  │  │  ┌─────────────────────────────────────────────┐    │   ││
│  │  │  │ Step 4: Vector Store Ingestion             │    │   ││
│  │  │  │ • Store embeddings in FAISS index          │    │   ││
│  │  │  │ • Store metadata separately (pickle)       │    │   ││
│  │  │  │ • Persist to disk                          │    │   ││
│  │  │  │ • Output: Updated FAISS index              │    │   ││
│  │  │  └─────────────────────────────────────────────┘    │   ││
│  │  └─────────────────────────────────────────────────────┘   ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                  │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │                  Question Answering Route                    ││
│  │  ┌─────────────────────────────────────────────────────┐   ││
│  │  │ Step 1: Question Embedding                         │   ││
│  │  │ • Same model as document embeddings               │   ││
│  │  │ • Normalized 384D vector                          │   ││
│  │  └─────────────────────────────────────────────────────┘   ││
│  │                      ↓                                       ││
│  │  ┌─────────────────────────────────────────────────────┐   ││
│  │  │ Step 2: Vector Similarity Search                   │   ││
│  │  │ • Query FAISS index with question vector          │   ││
│  │  │ • IndexFlatIP for exact cosine similarity         │   ││
│  │  │ • Retrieve top-k=3 chunks (configurable)          │   ││
│  │  │ • Filter by threshold (similarity ≥ 0.5)         │   ││
│  │  │ Output: Ranked chunks with similarity scores      │   ││
│  │  └─────────────────────────────────────────────────────┘   ││
│  │                      ↓                                       ││
│  │  ┌─────────────────────────────────────────────────────┐   ││
│  │  │ Step 3: LLM Answer Generation                      │   ││
│  │  │ • Backend: OpenAI API (or local Ollama)          │   ││
│  │  │ • Prompt: System + Context + Question            │   ││
│  │  │ • Model: gpt-3.5-turbo (configurable)            │   ││
│  │  │ • Temperature: 0.3 (factual, not creative)       │   ││
│  │  │ Output: Factual answer grounded in context       │   ││
│  │  └─────────────────────────────────────────────────────┘   ││
│  │                      ↓                                       ││
│  │  ┌─────────────────────────────────────────────────────┐   ││
│  │  │ Return Response                                    │   ││
│  │  │ • Answer text                                      │   ││
│  │  │ • Retrieved chunks (for transparency)             │   ││
│  │  │ • Similarity scores (for quality assessment)      │   ││
│  │  │ • Latency metrics (for monitoring)               │   ││
│  │  └─────────────────────────────────────────────────────┘   ││
│  └─────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
                              ↓
        ┌──────────────────────────────────────────┐
        │  Persistent Storage (Local Filesystem)   │
        │  ┌──────────────────────────────────────┐│
        │  │ FAISS Index: vector_store.faiss     ││
        │  │ • Binary index file                  ││
        │  │ • IndexFlatIP (exact search)         ││
        │  │ • All 384D embeddings                ││
        │  └──────────────────────────────────────┘│
        │  ┌──────────────────────────────────────┐│
        │  │ Metadata: metadata.pkl               ││
        │  │ • Pickled Python dict                ││
        │  │ • Maps chunk_id → chunk info         ││
        │  │ • Document names, page numbers, etc  ││
        │  └──────────────────────────────────────┘│
        └──────────────────────────────────────────┘
```

---

## Component Breakdown

### 1. **Document Upload & Processing**

**Flow**: Upload Endpoint → Validation → Temp Storage → Background Queue → Processing Pipeline

**Why Async**:
- Document processing takes 30-60 seconds for large files
- User gets immediate response (better UX)
- Server resources not blocked during processing
- Scalable: can process multiple documents concurrently

**Processing Pipeline**:
```
Raw File → Extract Text → Chunk → Embed → FAISS Store
```

### 2. **Chunking Strategy**

**Chosen Size: 512 tokens (~1500 characters)**

**Rationale**:
- **Too small (< 256 tokens)**: Fragments context, misses relationships
  - Example: "The company policy states..." would be cut in half
- **Too large (> 1024 tokens)**: Less precise retrieval, slower embedding
  - Example: An entire section returned, user must search within it
- **512 tokens**: Sweet spot for transformer models
  - Fits within attention window (most models handle 512-1024)
  - Maintains semantic coherence
  - Balances precision and efficiency

**Overlap: 100 tokens (20%)**

**Rationale**:
- Prevents important info from being split across chunks
- Allows query to match even if it hits chunk boundary
- 20% is standard recommendation (not too much overhead)

**Example**:
```
Document: "...policy ends. We accept returns within 30 days. 
Customers must provide proof of purchase. Damaged items..."

Chunk 1 (512 tokens): "...policy ends. We accept returns within 30 days. 
Customers must provide proof of purchase."

Chunk 2 (512 tokens with 100 token overlap):
"Customers must provide proof of purchase. Damaged items..."
```

Without overlap, if query is "proof of purchase policy", it might only match Chunk 1.
With overlap, it can match both, providing better coverage.

---

### 3. **Embedding Service**

**Model: sentence-transformers/all-MiniLM-L6-v2**

**Specifications**:
- Dimension: 384D
- Optimized for: Semantic similarity (not generation)
- Speed: ~100 docs/sec on CPU
- Memory: 80MB model size

**Why sentence-transformers over alternatives**:

| Approach | Pros | Cons |
|----------|------|------|
| **sentence-transformers** | Fast, accurate, NLI-trained, no API | Limited to ~512 tokens |
| **OpenAI embeddings** | Highest quality, API-based | $0.02 per 1M tokens, internet required |
| **BERT/RoBERTa** | Powerful, flexible | Slow, large model size |
| **Local LLM embeddings** | No cost | Very slow on CPU |

**Why Normalized Vectors**:
- All embeddings are unit vectors (L2 norm = 1)
- Cosine similarity = dot product (faster computation)
- FAISS IndexFlatIP uses inner product, so normalized vectors give cosine similarity directly

---

### 4. **Vector Store (FAISS)**

**Index Type: IndexFlatIP**

**Specifications**:
- Exact search (no approximation)
- Inner product distance (equals cosine similarity for normalized vectors)
- Memory usage: O(n × d) where n=chunks, d=dimension
- Query time: O(n × d) - linear, but very fast

**Why FAISS over alternatives**:

| Storage | Pros | Cons | Use Case |
|---------|------|------|----------|
| **FAISS (Local)** | Fast, no dependencies, full control | Local only | This project |
| **Pinecone** | Managed, scalable, cloud | $0.04-0.10 per 1K vectors/month | Production at scale |
| **Weaviate** | Vector DB, GraphQL API | Complex setup | Enterprise |
| **SQLite + pgvector** | SQL + vectors, portable | Slower searches | Small-scale |

**Why IndexFlatIP**:
- For <1M chunks, exact search is sufficient
- Simpler than approximate methods (HNSW, IVF)
- No need for compression or indexing overhead
- Can scale later if needed

---

### 5. **Question Answering Pipeline**

**Flow**: Question → Embed → Retrieve → Generate → Return

**Step-by-Step**:

1. **Embed Question** (same model as documents)
   - Ensures question and document embeddings are in same space
   - Takes ~50ms on CPU

2. **Retrieve Similar Chunks**
   - FAISS search: 384D dot product against all stored embeddings
   - Returns top-k=3 by default (configurable)
   - Filters by similarity threshold (≥ 0.5)

3. **Generate Answer**
   - Constructs prompt: `[System Rules] + [Retrieved Chunks] + [Question]`
   - Sends to LLM (OpenAI or local)
   - Returns coherent, factual answer

4. **Return Response**
   - Answer text
   - Retrieved chunks with scores (transparency)
   - Latency metrics (for monitoring)

---

### 6. **Rate Limiting**

**Algorithm: Token Bucket**

**Configuration**: 10 requests per 60 seconds per IP

**Logic**:
```
┌─────────────────────────────────────┐
│ Token Bucket (Capacity = 10)        │
│                                     │
│ Initial: 10 tokens                  │
│ Refill rate: 0.167 tokens/sec       │
│ (10 tokens per 60 seconds)          │
│                                     │
│ Request arrives → Check tokens      │
│ If tokens ≥ 1:                      │
│   Consume 1 token                   │
│   Request allowed                   │
│ Else:                               │
│   Request rejected (429)            │
└─────────────────────────────────────┘
```

**Why Token Bucket over sliding window**:
- Simpler implementation
- Allows burst traffic (all 10 tokens at once)
- More forgiving for legitimate traffic spikes

---

## Data Flow Examples

### Example 1: Document Upload

```
1. User: POST /documents/upload
   Content-Type: multipart/form-data
   File: compliance.pdf (2MB)

2. Server: Validate file
   ✓ File type: .pdf
   ✓ File size: 2MB < 50MB limit

3. Server: Save temp file
   Location: /tmp/tmpXYZ.pdf

4. Server: Queue background task
   Task: DocumentProcessor.process_document(tmpXYZ.pdf, compliance.pdf)

5. Server: Return immediately
   {"status": "processing", "document_name": "compliance.pdf", ...}

6. Background (async):
   Step 1: Extract text
   Output: 50,000 tokens

   Step 2: Chunk
   Output: 125 chunks (512 tokens each)

   Step 3: Embed
   Input: 125 chunk texts
   Output: 125 × 384D vectors

   Step 4: Ingest
   Save to: vector_store.faiss + metadata.pkl
   Done!
```

### Example 2: Question Answering

```
1. User: POST /qa/ask
   {"question": "What's the return policy?", "top_k": 3}

2. Server: Embed question
   Input: "What's the return policy?"
   Output: 1 × 384D vector

3. Server: Search vector store
   FAISS: Find 3 most similar chunks
   Results:
   - Chunk 5: similarity=0.92
   - Chunk 12: similarity=0.87
   - Chunk 8: similarity=0.83

4. Server: Check threshold
   ✓ All chunks > 0.5 threshold

5. Server: Generate answer
   Prompt:
   ```
   [System] Answer based only on provided context...
   
   [Context 1] "We accept returns within 30 days..."
   [Context 2] "Customers must provide proof of purchase..."
   [Context 3] "Damaged items not eligible for return..."
   
   [Question] What's the return policy?
   ```
   
   LLM Response: "Our return policy allows..."

6. Server: Return response
   {
     "answer": "Our return policy allows...",
     "retrieved_chunks": [
       {"chunk_id": 5, "similarity_score": 0.92, ...}
       ...
     ],
     "latency_ms": 245.5,
     "model_used": "gpt-3.5-turbo"
   }
```

---

## Performance Characteristics

### Latency Breakdown (typical)

```
Document Upload:
- File validation: 10ms
- Save to disk: 50ms
- Background queue: 5ms
- Total response: 65ms
- Async processing: 30-60 seconds

Question Answering:
- Embed question: 50ms
- Vector search: 5ms (for 1000 vectors)
- LLM call: 200ms (remote API)
- Total: ~255ms

Document Indexing (per document):
- Text extraction: 100ms
- Chunking: 50ms
- Embedding 125 chunks: 500ms
- FAISS ingestion: 50ms
- Total: ~700ms
```

### Memory Usage

```
Embedding Service:
- Model weights: 80MB
- Runtime buffer: ~20MB
- Total: ~100MB

Vector Store (for 1000 chunks):
- FAISS index: 1000 × 384 × 4 bytes = 1.5MB
- Metadata dict: ~50KB
- Total: ~1.6MB

In-Memory (when processing):
- Chunk texts (125 × 1500 chars): ~200KB
- Embeddings buffer: 125 × 384 × 4 bytes = 200KB
- Total: ~400KB

Total for 10,000 documents (~125k chunks):
- Model + Service: 100MB
- Vector store: 15MB
- Metadata: 500KB
- Total: ~115MB (very small!)
```

---

## Known Limitations & Future Improvements

### Current Limitations

1. **Local Vector Store**
   - Single machine only
   - Not suitable for >10M embeddings
   - No built-in replication

2. **Simple Rate Limiting**
   - In-memory only (lost on restart)
   - No distributed rate limiting
   - IP-based (struggles with corporate proxies)

3. **Fixed Chunk Size**
   - May not work well for all document types
   - No adaptive chunking based on content

### Future Improvements

1. **Distributed Vector Store**
   - Switch to Pinecone/Weaviate for cloud deployment
   - Enable horizontal scaling

2. **Approximate Nearest Neighbor Search**
   - Use HNSW index for 1M+ chunks
   - Trade accuracy for speed

3. **Advanced Chunking**
   - Semantic-aware chunking
   - Document structure preservation

4. **Caching**
   - Cache frequent questions
   - Cache embeddings

5. **Monitoring & Observability**
   - Latency tracking
   - Cache hit rates
   - LLM token usage

---

## Configuration & Tuning

### Adjustable Parameters (in `config.py`)

```python
# Chunking
CHUNK_SIZE = 512          # tokens
CHUNK_OVERLAP = 100       # tokens

# Retrieval
TOP_K_RETRIEVAL = 3       # chunks to retrieve
SIMILARITY_THRESHOLD = 0.5 # minimum similarity

# Rate Limiting
RATE_LIMIT_REQUESTS = 10   # per window
RATE_LIMIT_WINDOW_SECONDS = 60

# LLM
LLM_TEMPERATURE = 0.3     # lower = more factual
LLM_MAX_TOKENS = 500
```

### Performance Tuning

**For latency optimization**:
- Reduce `TOP_K_RETRIEVAL` to 1-2 (fewer LLM tokens)
- Increase `CHUNK_SIZE` (fewer chunks to search)
- Use approximate FAISS index

**For accuracy optimization**:
- Increase `TOP_K_RETRIEVAL` to 5-10
- Decrease `CHUNK_OVERLAP`  (more unique chunks)
- Lower `SIMILARITY_THRESHOLD`

**For resource optimization**:
- Reduce `EMBEDDING_DIMENSION` (quantize embeddings)
- Decrease `CHUNK_SIZE` (smaller metadata)
- Increase `CHUNK_OVERLAP` (fewer total chunks)
