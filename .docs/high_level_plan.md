# 🎯 Project Goal

Build a **multi-user RAG chatbot** where:

* Users sign up & log in
* Upload documents (PDF, DOCX, TXT, CSV, HTML, images)
* Documents are processed & indexed
* Users ask questions
* Answers are generated from their documents (RAG)
* Each user has isolated knowledge

Think:

👉 “Chat with your own documents” SaaS

---

# 🧱 Core Architecture

## 🔹 1. Frontend

✅ Next.js + shadcn UI
✅ better SEO & structure


---

## 🔹 2. Backend API

Since you're strong in Python:

✅ **FastAPI** → async, fast, modern
(or Django if you want full ecosystem)

Handles:

* authentication (JWT)
* file upload
* ingestion pipeline
* query handling
* chat history
* usage limits

---

## 🔹 3. File Processing Pipeline

### Supported file types

Start with:

✔ PDF
✔ DOCX
✔ TXT
✔ Markdown
✔ CSV
✔ HTML

### Processing Steps

1️⃣ Upload file
2️⃣ Extract text
3️⃣ Clean & normalize
4️⃣ Chunk text
5️⃣ Create embeddings
6️⃣ Store vectors

---

## 🔹 4. Document Loaders

Use:

* PyMuPDF (fast PDF parsing)
* python-docx
* pandas (CSV)
* BeautifulSoup (HTML)
* pytesseract (optional OCR)

Or simply:

👉 **LangChain document loaders** (fast to implement)

---

## 🔹 5. Chunking Strategy

Use:

* RecursiveCharacterTextSplitter
* chunk size: 500–800 tokens
* overlap: 100 tokens

Why?

✔ preserves context
✔ improves retrieval quality

---

## 🔹 6. Embedding Model (LOW COST OPTIONS)

### 💰 FREE / CHEAP OPTIONS

### ✅ Option 1 (Best free)

**sentence-transformers**

```
all-MiniLM-L6-v2
```

✔ fast
✔ free
✔ good quality

### ✅ Option 2 (better quality)

```
BAAI/bge-small-en
```

### ❌ Avoid initially:

OpenAI embeddings (cost)
unless you want best performance

👉 Recommendation: **bge-small-en**

---

## 🔹 7. Vector Database Options

### 🥇 Best for your use case:

### ✅ ChromaDB

✔ free
✔ local storage
✔ simple
✔ great for portfolio

### Alternatives:

* FAISS (faster but manual)
* Weaviate (cloud optional)
* Qdrant (very good, production ready)

👉 Recommendation: **ChromaDB**

---

## 🔹 8. Retrieval Strategy

Start simple:

### Standard Retrieval

Top-K similarity search

Then upgrade to:

⭐ MMR retrieval
⭐ Hybrid search (later)
⭐ Reranking (advanced)

---

## 🔹 9. LLM Options (Low Cost)

### 💰 FREE options:

#### Run locally (if machine supports):

* Mistral 7B
* Llama 3 8B
* Phi-3 mini

(using Ollama)

### 💰 VERY CHEAP API options:

* OpenRouter
* Groq (extremely cheap & fast)
* Together.ai

👉 Recommendation:

⭐ **Groq + Llama 3**
⭐ blazing fast
⭐ extremely cheap

---

# 🔐 Multi-User Isolation (Important for Portfolio)

Design vector storage like:

```
/vector_db/
   user_1/
   user_2/
```

OR store metadata:

```
user_id
document_id
filename
```

This shows real SaaS architecture understanding.

---

# 🧠 Query Flow

When user asks a question:

1️⃣ Convert question → embedding
2️⃣ Retrieve top chunks
3️⃣ Build prompt with context
4️⃣ Send to LLM
5️⃣ Return grounded answer

---

# 🗄 Database Design

Use PostgreSQL.

### Tables

### Users

* id
* email
* password

### Documents

* id
* user_id
* filename
* upload_date

### ChatSessions

* id
* user_id
* created_at

### Messages

* session_id
* role
* content

---

# ⭐ Features That Will Impress Recruiters

## MVP (must have)

✅ Upload docs
✅ Ask questions
✅ chat history
✅ multi-user
✅ document management

---

## Level 2 (after MVP)

⭐ source citations
⭐ highlight source text
⭐ multi-document querying
⭐ conversation memory

---

## Level 3 (advanced wow features)

🔥 document summarization
🔥 semantic search UI
🔥 hybrid search
🔥 reranking
🔥 role-based prompts
🔥 shareable knowledge base

---

# 🛠 Suggested Tech Stack (Portfolio Ready)

### Frontend

Next.js + Tailwind + shadcn

### Backend

FastAPI

### AI stack

LangChain or LlamaIndex
SentenceTransformers
ChromaDB

### LLM

Groq (Llama 3)

### Infra

Docker
AWS EC2 (optional)

---

# 🗺 Development Roadmap

## Phase 1 — Core RAG

✅ file upload
✅ text extraction
✅ embeddings
✅ retrieval
✅ answer generation

---

## Phase 2 — Multi-user SaaS

✅ auth
✅ user document isolation
✅ chat sessions

---

## Phase 3 — UX & polish

✅ source citations
✅ loading indicators
✅ conversation history

---

## Phase 4 — Advanced

✅ summarization
✅ semantic search
✅ reranking
