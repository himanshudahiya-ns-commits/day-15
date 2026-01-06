# 📄 AI-Free Document Q&A System

> **Full-text search across your documents using PostgreSQL - no LLMs, no embeddings, just pure database power.**

## 🎯 What This Is

A production-grade document search system that lets you:
- Upload PDF, DOCX, and TXT files
- Search with Google-like queries
- See **highlighted matches** in context
- Save frequently-used searches
- Track document processing in real-time

**Zero AI/ML dependencies** - powered entirely by PostgreSQL's battle-tested full-text search (`tsvector`, `ts_rank`, `ts_headline`).

---

## 🏗️ Architecture

```
┌─────────────┐
│   Nginx     │  ← Reverse proxy (port 80)
│  (Gateway)  │
└──────┬──────┘
       │
    ┌──┴────────────────┐
    │                   │
┌───▼────┐      ┌──────▼────┐
│ React  │      │  FastAPI  │
│Frontend│      │  Backend  │
│:3000   │      │  :8000    │
└────────┘      └─────┬─────┘
                      │
        ┌─────────────┼─────────────┐
        │             │             │
    ┌───▼──┐    ┌────▼─────┐  ┌───▼────┐
    │Redis │    │PostgreSQL│  │ Celery │
    │ :6379│    │   :5432  │  │ Worker │
    └──────┘    └──────────┘  └────────┘
```

### Components

| Service | Purpose | Technology |
|---------|---------|------------|
| **Frontend** | Document upload UI, search interface | React 18, react-dropzone |
| **Backend** | REST API, document parsing | FastAPI, SQLAlchemy |
| **Database** | Full-text search, storage | PostgreSQL 15 w/ tsvector |
| **Worker** | Async document processing | Celery |
| **Queue** | Job queue for workers | Redis |
| **Proxy** | Route traffic, rate limiting | Nginx |

---

## 🚀 Quick Start

### Prerequisites
- Docker & Docker Compose
- 4GB+ RAM (for all services)

### 1. Clone & Configure

```bash
cd /Users/himanshu.dahiya/Desktop/dev/Day15

# Copy environment file
cp .env.example .env

# Edit if needed (default values work for local dev)
nano .env
```

### 2. Launch Everything

```bash
# Build and start all services
docker-compose up --build

# Or run in background
docker-compose up -d
```

**Services will start:**
- Frontend: http://localhost (via Nginx)
- Backend API: http://localhost/api
- PostgreSQL: localhost:5432
- Redis: localhost:6379

### 3. Verify Health

```bash
# Check all containers are running
docker-compose ps

# Test backend health
curl http://localhost/api/health
```

---

## 📖 How to Use

### Upload Documents

1. Open http://localhost
2. Drag & drop files (PDF, DOCX, TXT)
3. Watch real-time processing progress
4. Wait for status: **indexed** ✅

### Search

**Basic search:**
```
docker compose
```

**AND search (all words must match):**
```
docker AND nginx AND proxy
```

**OR search (any word matches):**
```
kubernetes OR docker OR containerd
```

**Phrase search:**
```
"error handling"
```

### Save Searches

Click **⭐ Save Query** after searching to bookmark useful queries like:
- "Security vulnerabilities"
- "API documentation"
- "Configuration examples"

---

## 🔍 How Search Works (The Magic)

### 1. **Document Upload**
```
File → FastAPI → Celery Worker → Parse text → PostgreSQL
```

### 2. **Text Extraction**
| Format | Library | Strategy |
|--------|---------|----------|
| PDF | pdfplumber | Extract text per page |
| DOCX | python-docx | Parse XML structure |
| TXT | chardet | Auto-detect encoding |

### 3. **Indexing (PostgreSQL)**

Extracted text is converted to `tsvector`:

```sql
-- Automatically triggered on INSERT
UPDATE document_text 
SET search_vector = to_tsvector('english', text);
```

**What this does:**
- Tokenizes: `"Docker Compose setup"` → `['docker', 'compos', 'setup']`
- Removes stop words: `the`, `is`, `and`
- Stems words: `running` → `run`
- Creates searchable index

### 4. **Searching**

```sql
SELECT 
    d.filename,
    dt.page_number,
    ts_headline('english', dt.text, query) AS snippet,
    ts_rank(dt.search_vector, query) AS rank
FROM document_text dt
JOIN documents d ON dt.document_id = d.id
WHERE dt.search_vector @@ to_tsquery('english', 'docker & nginx')
ORDER BY rank DESC;
```

**Key functions:**
- `to_tsquery()` - Parse search terms
- `@@` - Match operator
- `ts_rank()` - Relevance score
- `ts_headline()` - Generate highlighted snippets

### 5. **Highlighting**

Backend returns:
```json
{
  "snippet": "Services are deployed using <b>Docker</b> Compose with <b>Nginx</b>..."
}
```

Frontend renders with custom styling (yellow highlight).

---

## 📁 Project Structure

```
Day15/
├── docker-compose.yml          # Orchestration
├── .env                        # Configuration
│
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py            # FastAPI app
│       ├── models.py          # SQLAlchemy models
│       ├── schemas.py         # Pydantic schemas
│       ├── parser.py          # Document parsing
│       ├── worker.py          # Celery tasks
│       ├── database.py        # DB connection
│       └── config.py          # Settings
│
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── public/
│   └── src/
│       ├── App.js             # Main component
│       ├── App.css            # Styles
│       ├── api.js             # API client
│       └── index.js
│
├── database/
│   └── init.sql               # Schema + indexes
│
└── nginx/
    └── nginx.conf             # Reverse proxy config
```

---

## 🛠️ Development

### Run Individual Services

**Backend only:**
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

**Frontend only:**
```bash
cd frontend
npm install
npm start
```

**Worker only:**
```bash
cd backend
celery -A app.worker.celery_app worker --loglevel=info
```

### Database Access

```bash
# Connect to PostgreSQL
docker exec -it doc_qa_postgres psql -U docqa -d docqa_db

# View indexed documents
SELECT filename, status, total_pages FROM documents;

# Test search manually
SELECT ts_headline('english', text, to_tsquery('docker'))
FROM document_text
WHERE search_vector @@ to_tsquery('docker')
LIMIT 3;
```

### View Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f backend
docker-compose logs -f worker

# Nginx access logs
docker-compose exec nginx tail -f /var/log/nginx/access.log
```

---

## 🔧 Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `POSTGRES_USER` | docqa | Database user |
| `POSTGRES_PASSWORD` | docqa_password | Database password |
| `POSTGRES_DB` | docqa_db | Database name |
| `REDIS_URL` | redis://redis:6379/0 | Redis connection |
| `MAX_UPLOAD_SIZE` | 52428800 | Max file size (50MB) |
| `UPLOAD_DIR` | /app/uploads | File storage path |

### Allowed File Types

Modify in [backend/app/config.py](backend/app/config.py):
```python
allowed_extensions: set = {".pdf", ".docx", ".txt"}
```

### Search Language

Change from English to another language in [backend/app/main.py](backend/app/main.py):
```python
to_tsvector('french', text)  # French
to_tsvector('spanish', text) # Spanish
```

[Full list of supported languages](https://www.postgresql.org/docs/current/textsearch-dictionaries.html)

---

## 📊 Database Schema

### `documents`
Stores document metadata and processing status.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| filename | VARCHAR(255) | Original filename |
| content_type | VARCHAR(100) | MIME type |
| file_size | BIGINT | Size in bytes |
| status | VARCHAR(20) | uploaded/parsing/indexed/failed |
| progress | INTEGER | Processing percentage (0-100) |
| total_pages | INTEGER | Page count |
| error_message | TEXT | Error details if failed |

### `document_text`
Stores extracted text with search vectors.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| document_id | UUID | FK to documents |
| page_number | INTEGER | Page/chunk number |
| text | TEXT | Extracted text |
| search_vector | TSVECTOR | Full-text search index |

**Indexes:**
- `GIN` index on `search_vector` (critical for performance)
- B-tree on `document_id` (for joins)

### `saved_queries`
User saved searches.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| query_name | VARCHAR(255) | Display name |
| query_text | TEXT | Search terms |
| user_id | VARCHAR(100) | Optional user identifier |
| last_used | TIMESTAMP | Last execution time |

---

## 🎨 Frontend Features

### Document Upload
- **Drag & drop** or click to select
- Real-time progress bars
- Status badges: uploaded → parsing → indexed
- Auto-refresh every 2 seconds

### Search Interface
- **AND** mode: all words must match
- **OR** mode: any word matches
- Live results with:
  - Document name
  - Page number
  - Highlighted snippet
  - Relevance score
- Query time display (ms)

### Saved Queries
- Quick-access panel
- Click to re-run
- Timestamp tracking

---

## 🔐 Security Notes

**For Production:**

1. **Change default passwords** in `.env`
2. **Configure CORS** in [backend/app/main.py](backend/app/main.py):
   ```python
   allow_origins=["https://yourdomain.com"]
   ```
3. **Enable HTTPS** in Nginx
4. **Add authentication** (JWT tokens)
5. **Limit upload sizes** per user
6. **Sanitize uploaded files** (virus scanning)

---

## 🐛 Troubleshooting

### Problem: Documents stuck in "parsing"

**Solution:**
```bash
# Check worker logs
docker-compose logs worker

# Restart worker
docker-compose restart worker
```

### Problem: Search returns no results

**Check:**
1. Document status is `indexed`
2. Search terms are spelled correctly
3. Try simpler queries (single words)

**Debug:**
```sql
-- Check if text was indexed
SELECT COUNT(*) FROM document_text WHERE search_vector IS NOT NULL;

-- Test search manually
SELECT * FROM document_text 
WHERE search_vector @@ to_tsquery('simple', 'yourword');
```

### Problem: Worker fails to parse PDF

**Common causes:**
- Scanned PDFs (image-only, no text layer)
- Encrypted/password-protected PDFs
- Corrupted files

**Solution:** Use OCR preprocessing or convert to text before upload.

---

## 📈 Performance Tips

### For Large Document Sets (1000+ docs)

1. **Increase PostgreSQL resources:**
   ```yaml
   # docker-compose.yml
   postgres:
     environment:
       POSTGRES_SHARED_BUFFERS: 256MB
       POSTGRES_WORK_MEM: 16MB
   ```

2. **Add pagination** to search results

3. **Scale workers:**
   ```bash
   docker-compose up --scale worker=4
   ```

4. **Add Redis persistence:**
   ```yaml
   redis:
     command: redis-server --appendonly yes
   ```

---

## 🧪 API Examples

### Upload Document
```bash
curl -X POST http://localhost/api/documents/upload \
  -F "file=@document.pdf"
```

### Search
```bash
curl -X POST http://localhost/api/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "docker compose",
    "operator": "AND",
    "limit": 10
  }'
```

### Save Query
```bash
curl -X POST http://localhost/api/queries/save \
  -H "Content-Type: application/json" \
  -d '{
    "query_name": "Docker searches",
    "query_text": "docker OR kubernetes"
  }'
```

### Get Document Status
```bash
curl http://localhost/api/documents/{document_id}/status
```

---

## 🎓 Learning Resources

**PostgreSQL Full-Text Search:**
- [Official Docs](https://www.postgresql.org/docs/current/textsearch.html)
- [ts_rank explained](https://www.postgresql.org/docs/current/textsearch-controls.html#TEXTSEARCH-RANKING)

**FastAPI:**
- [Documentation](https://fastapi.tiangolo.com/)
- [Background Tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/)

**Celery:**
- [Getting Started](https://docs.celeryproject.org/en/stable/getting-started/introduction.html)

---

## 📝 License

MIT License - feel free to use in commercial projects.

---

## 🤝 Contributing

1. Fork the repo
2. Create feature branch: `git checkout -b feature/amazing-feature`
3. Commit: `git commit -m 'Add amazing feature'`
4. Push: `git push origin feature/amazing-feature`
5. Open Pull Request

---

## 💬 Support

**Issues:** Open a GitHub issue
**Questions:** Check existing issues or create new one

---

## 🌟 Why No AI/LLMs?

**Advantages of this approach:**
- ✅ **No API costs** (OpenAI, etc.)
- ✅ **No rate limits**
- ✅ **Predictable, fast queries** (< 100ms)
- ✅ **Exact match guarantees**
- ✅ **No hallucinations**
- ✅ **Works offline**
- ✅ **GDPR-friendly** (data never leaves your infrastructure)

**When to use AI instead:**
- Semantic search ("find docs about X" without exact keywords)
- Question answering ("What is the deployment process?")
- Summarization
- Multi-language understanding

---

**Built with ❤️ using battle-tested technologies**
