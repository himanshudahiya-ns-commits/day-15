from celery import Celery
from app.config import get_settings
from app.database import SessionLocal
from app.models import Document, DocumentText
from app.parser import DocumentParser
import os
from pathlib import Path

settings = get_settings()

# Initialize Celery
celery_app = Celery(
    'document_processor',
    broker=settings.redis_url,
    backend=settings.redis_url
)

celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
)


@celery_app.task(bind=True)
def process_document(self, document_id: str, file_path: str, content_type: str):
    """
    Background task to parse document and index in database
    
    Updates progress as it goes:
    - parsing (0-50%)
    - indexing (50-90%)
    - indexed (100%)
    """
    db = SessionLocal()
    
    try:
        # Get document from database
        document = db.query(Document).filter(Document.id == document_id).first()
        if not document:
            raise Exception(f"Document {document_id} not found")
        
        # Update status to parsing
        document.status = 'parsing'
        document.progress = 0
        db.commit()
        
        # Get total pages first
        total_pages = DocumentParser.get_page_count(file_path, content_type)
        document.total_pages = total_pages
        db.commit()
        
        # Parse document
        pages = DocumentParser.parse_document(file_path, content_type)
        
        if not pages:
            raise Exception("No text content extracted from document")
        
        # Index each page
        for idx, (page_num, text) in enumerate(pages):
            # Create document_text entry (trigger will auto-create search_vector)
            doc_text = DocumentText(
                document_id=document_id,
                page_number=page_num,
                text=text
            )
            db.add(doc_text)
            
            # Update progress
            progress = int(50 + (idx / len(pages)) * 50)
            document.progress = progress
            db.commit()
            
            # Update Celery task state for real-time monitoring
            self.update_state(
                state='PROGRESS',
                meta={
                    'current': idx + 1,
                    'total': len(pages),
                    'status': f'Indexing page {page_num}/{total_pages}'
                }
            )
        
        # Mark as indexed
        document.status = 'indexed'
        document.progress = 100
        db.commit()
        
        return {
            'status': 'indexed',
            'pages_processed': len(pages),
            'document_id': str(document_id)
        }
        
    except Exception as e:
        # Mark as failed
        if document:
            document.status = 'failed'
            document.error_message = str(e)
            db.commit()
        
        raise e
    
    finally:
        db.close()
