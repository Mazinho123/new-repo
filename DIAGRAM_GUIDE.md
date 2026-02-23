# Architecture Diagram Guide for draw.io

This document explains how to recreate the system architecture in draw.io.

## How to Use

1. Go to https://draw.io
2. Create a new blank diagram
3. Use the shapes and connections described below
4. Recreate the architecture as shown in ARCHITECTURE.md

## Components to Draw

### Layer 1: User Interface
- **Client Request** (Rectangle) → User/API Consumer

### Layer 2: API Gateway
- **FastAPI Application** (Large Rectangle)
  - Contains Rate Limiter middleware
  - Contains Route handlers

### Layer 3: Processing Routes
Inside the FastAPI Application, create two main paths:

#### Path A: Document Upload
1. **Upload Endpoint** (Rectangle) → "POST /documents/upload"
2. **File Validation** (Diamond) → Check file type/size
3. **Temp Storage** (Cylinder) → Temporary file storage
4. **Background Queue** (Rounded Rectangle) → Task queue
5. **Document Processor** (Rectangle) with sub-steps:
   - Text Extraction (using PyPDF2 or file read)
   - Text Chunking (512 tokens, 20% overlap)
   - Embedding Generation (sentence-transformers)
   - Vector Store Ingestion (FAISS)
6. **Vector Store** (Cylinder) → FAISS index
7. **Metadata Store** (Cylinder) → metadata.pkl

#### Path B: Question Answering
1. **Q&A Endpoint** (Rectangle) → "POST /qa/ask"
2. **Question Embedding** (Rectangle) → Convert question to 384D vector
3. **Vector Search** (Rectangle) → FAISS similarity search
4. **Chunk Retrieval** (Rectangle) → Get top-k chunks
5. **Threshold Filter** (Diamond) → Check similarity > 0.5
6. **LLM Service** (Rectangle) → Call OpenAI/Ollama API
7. **Response Builder** (Rectangle) → Format response
8. **Return Response** (Rectangle) → Send to user

### Layer 4: Data Stores
- **FAISS Index** (Cylinder) → vector_store.faiss (binary)
- **Metadata** (Cylinder) → metadata.pkl (pickle)

### Layer 5: External Services
- **Embedding Model** (Rectangle) → sentence-transformers (local)
- **LLM API** (Rectangle) → OpenAI or Ollama (configurable)

## Connection Flow

### Upload Flow
```
Client → Upload Endpoint → Validation → Temp Storage → 
Background Queue → Processor → [Extract, Chunk, Embed, Ingest] → 
Vector Store & Metadata → Response
```

### Question Flow
```
Client → Q&A Endpoint → Embed Question → Vector Search → 
Get Chunks → Filter → LLM API → Response Builder → 
Return to Client
```

## Visual Styling Tips

1. **Color coding**:
   - Blue: API Endpoints
   - Green: Processing steps
   - Yellow: Storage
   - Orange: External services
   - Red: Errors/Filters

2. **Arrows**:
   - Solid arrows: Normal flow
   - Dashed arrows: Conditional/Optional
   - Bold arrows: Critical path

3. **Shapes**:
   - Rectangles: Processes/Services
   - Cylinders: Data storage
   - Diamonds: Decision points
   - Rounded rectangles: Queues/Async tasks

## Alternative: ASCII Diagram

For documentation without draw.io, use ASCII art:

```
┌─────────────────────────────────────────────────────┐
│                    User Client                      │
└──────────────────┬──────────────────────────────────┘
                   │
        ┌──────────┴──────────┐
        ↓                     ↓
    ┌─────────┐         ┌─────────┐
    │ Upload  │         │ Q&A Ask │
    │  Docs   │         │ Question│
    └────┬────┘         └────┬────┘
         │                   │
         ├─→ Validate ───┐   │
         │               ↓   ↓
         │          ┌──────────────┐
         │          │ Embed (same  │
         │          │   model)     │
         │          └──────┬───────┘
         │                 │
         ├─→ Chunk ────┐   ├─→ Search FAISS
         │             ↓   │   │
         ├─→ Embed ──→ ┌──────────────┐
         │             │ FAISS Index  │
         │             │ (384D vectors)│
         │             └──────────────┘
         │                   │
         ├─→ Store ─────────→ ┌──────────────┐
         │                   │  Metadata    │
         └─────────────────→ │  (pickle)    │
                             └──────────────┘
                                   │
                             ┌─────┴──────┐
                             ↓            ↓
                          Filter    LLM API
                            │            │
                            └─────┬──────┘
                                  ↓
                           ┌─────────────┐
                           │  Response   │
                           │  + Metrics  │
                           └──────┬──────┘
                                  ↓
                            Return to Client
```

## Sequence Diagram Example

For showing timing and interactions:

```
Client         FastAPI    Processor    FAISS    OpenAI
  │               │             │         │         │
  ├─POST /ask ──→ │             │         │         │
  │               ├─embed ─────→│         │         │
  │               │  question   │         │         │
  │               ├─search ────────────→  │         │
  │               │             │    results        │
  │               ├─retrieve ─────────────→response │
  │               │  chunks               │         │
  │               ├─LLM call ──────────────────────→│
  │               │             │         │      response
  │               │             │         │         │
  │ ← response ── │ ← builder ──│         │         │
  │               │             │         │         │
```

## Key Metrics to Label

Add labels showing:
- **Latency**: 50ms (embed), 5ms (search), 200ms (LLM)
- **Memory**: 80MB (model), 2MB (10k vectors)
- **Throughput**: 100 docs/sec, ~300ms per Q&A
- **Scalability**: Up to 1M vectors

This makes the diagram more informative for interviews.
