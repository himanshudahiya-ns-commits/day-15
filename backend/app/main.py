from fastapi import FastAPI, UploadFile, File, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text, func
from typing import List
import os
import time
from pathlib import Path
import uuid
from datetime import datetime

from app.database import get_db, engine, Base
from app.models import Document, DocumentText, SavedQuery
from app.schemas import (
    DocumentResponse, DocumentStatus, SearchRequest, SearchResponse, 
    SearchResult, SavedQueryCreate, SavedQueryResponse, HealthCheck
)
from app.config import get_settings
from app.worker import process_document

settings = get_settings()

# Create tables
Base.metadata.create_all(bind=engine)

# Create uploads directory
os.makedirs(settings.upload_dir, exist_ok=True)

app = FastAPI(
    title=settings.app_name,
    description="AI-free Document Q&A with PostgreSQL Full-Text Search",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Health check
@app.get("/health", response_model=HealthCheck)
async def health_check(db: Session = Depends(get_db)):
    """Check system health"""
    try:
        # Test database
        db.execute(text("SELECT 1"))
        db_status = "healthy"
    except Exception as e:
        db_status = f"unhealthy: {str(e)}"
    
    # Test Redis (Celery)
    try:
        from app.worker import celery_app
        celery_app.control.ping(timeout=1)
        redis_status = "healthy"
    except:
        redis_status = "unhealthy"
    
    return {
        "status": "healthy" if db_status == "healthy" and redis_status == "healthy" else "degraded",
        "database": db_status,
        "redis": redis_status
    }


# Document upload
@app.post("/documents/upload", response_model=DocumentResponse)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Upload a document (PDF, DOCX, TXT)
    Starts background processing automatically
    """
    # Validate file extension
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in settings.allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"File type {file_ext} not allowed. Allowed: {settings.allowed_extensions}"
        )
    
    # Read file content
    content = await file.read()
    file_size = len(content)
    
    # Validate file size
    if file_size > settings.max_upload_size:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Max size: {settings.max_upload_size / 1024 / 1024}MB"
        )
    
    # Create document record
    document = Document(
        filename=file.filename,
        content_type=file.content_type or "application/octet-stream",
        file_size=file_size,
        status='uploaded'
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    
    # Save file to disk
    file_path = Path(settings.upload_dir) / f"{document.id}{file_ext}"
    with open(file_path, 'wb') as f:
        f.write(content)
    
    # Start background processing
    process_document.delay(
        str(document.id),
        str(file_path),
        file.content_type or "application/octet-stream"
    )
    
    return document


# Get document status
@app.get("/documents/{document_id}/status", response_model=DocumentStatus)
async def get_document_status(document_id: str, db: Session = Depends(get_db)):
    """Get processing status of a document"""
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    return {
        "id": document.id,
        "status": document.status,
        "progress": document.progress,
        "error_message": document.error_message
    }


# List documents
@app.get("/documents", response_model=List[DocumentResponse])
async def list_documents(
    status: str = Query(None, regex="^(uploaded|parsing|indexed|failed)$"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """List all documents with optional status filter"""
    query = db.query(Document)
    
    if status:
        query = query.filter(Document.status == status)
    
    documents = query.order_by(Document.upload_time.desc()).offset(offset).limit(limit).all()
    return documents


# Delete document
@app.delete("/documents/{document_id}")
async def delete_document(document_id: str, db: Session = Depends(get_db)):
    """Delete a document and all its indexed text"""
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Delete file from disk
    file_path = Path(settings.upload_dir) / f"{document_id}"
    for ext in settings.allowed_extensions:
        potential_file = file_path.with_suffix(ext)
        if potential_file.exists():
            potential_file.unlink()
    
    # Delete from database (cascade will delete document_text)
    db.delete(document)
    db.commit()
    
    return {"message": "Document deleted successfully"}


# Search with highlighting
@app.post("/search", response_model=SearchResponse)
async def search_documents(
    search: SearchRequest,
    db: Session = Depends(get_db)
):
    """
    Full-text search across all indexed documents
    
    Uses PostgreSQL's:
    - to_tsquery() for query parsing
    - @@ operator for matching
    - ts_rank() for relevance scoring
    - ts_headline() for snippet highlighting
    """
    start_time = time.time()
    
    # Build ts_query based on operator
    if search.operator == "AND":
        # Replace spaces with & for AND
        ts_query = " & ".join(search.query.split())
    else:
        # Replace spaces with | for OR
        ts_query = " | ".join(search.query.split())
    
    # Search query with ranking and highlighting
    sql = text("""
        SELECT 
            dt.document_id,
            d.filename,
            dt.page_number,
            ts_headline('english', dt.text, to_tsquery('english', :query),
                'StartSel=<b>, StopSel=</b>, MaxWords=50, MinWords=25') as snippet,
            ts_rank(dt.search_vector, to_tsquery('english', :query)) as rank
        FROM document_text dt
        JOIN documents d ON dt.document_id = d.id
        WHERE dt.search_vector @@ to_tsquery('english', :query)
        AND d.status = 'indexed'
        ORDER BY rank DESC
        LIMIT :limit OFFSET :offset
    """)
    
    # Count total results
    count_sql = text("""
        SELECT COUNT(*)
        FROM document_text dt
        JOIN documents d ON dt.document_id = d.id
        WHERE dt.search_vector @@ to_tsquery('english', :query)
        AND d.status = 'indexed'
    """)
    
    try:
        # Execute search
        results = db.execute(
            sql,
            {"query": ts_query, "limit": search.limit, "offset": search.offset}
        ).fetchall()
        
        # Get total count
        total = db.execute(count_sql, {"query": ts_query}).scalar()
        
        # Format results
        search_results = [
            SearchResult(
                document_id=row[0],
                document_name=row[1],
                page_number=row[2],
                snippet=row[3],
                rank=row[4]
            )
            for row in results
        ]
        
        took_ms = (time.time() - start_time) * 1000
        
        return SearchResponse(
            results=search_results,
            total=total,
            query=search.query,
            took_ms=round(took_ms, 2)
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Search error: {str(e)}. Try simpler search terms."
        )


# Saved queries
@app.post("/queries/save", response_model=SavedQueryResponse)
async def save_query(query: SavedQueryCreate, db: Session = Depends(get_db)):
    """Save a search query for later use"""
    saved_query = SavedQuery(
        query_name=query.query_name,
        query_text=query.query_text,
        user_id=query.user_id
    )
    db.add(saved_query)
    db.commit()
    db.refresh(saved_query)
    return saved_query


@app.get("/queries", response_model=List[SavedQueryResponse])
async def list_saved_queries(
    user_id: str = Query(None),
    db: Session = Depends(get_db)
):
    """List all saved queries"""
    query = db.query(SavedQuery)
    
    if user_id:
        query = query.filter(SavedQuery.user_id == user_id)
    
    queries = query.order_by(SavedQuery.created_at.desc()).all()
    return queries


@app.delete("/queries/{query_id}")
async def delete_saved_query(query_id: str, db: Session = Depends(get_db)):
    """Delete a saved query"""
    saved_query = db.query(SavedQuery).filter(SavedQuery.id == query_id).first()
    if not saved_query:
        raise HTTPException(status_code=404, detail="Query not found")
    
    db.delete(saved_query)
    db.commit()
    return {"message": "Query deleted successfully"}


@app.put("/queries/{query_id}/use")
async def use_saved_query(query_id: str, db: Session = Depends(get_db)):
    """Update last_used timestamp for a saved query"""
    saved_query = db.query(SavedQuery).filter(SavedQuery.id == query_id).first()
    if not saved_query:
        raise HTTPException(status_code=404, detail="Query not found")
    
    saved_query.last_used = datetime.utcnow()
    db.commit()
    return {"message": "Query timestamp updated"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
