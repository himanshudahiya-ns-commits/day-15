from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from uuid import UUID


# Document schemas
class DocumentBase(BaseModel):
    filename: str
    content_type: str


class DocumentCreate(DocumentBase):
    file_size: int


class DocumentResponse(DocumentBase):
    id: UUID
    file_size: int
    upload_time: datetime
    status: str
    progress: int
    error_message: Optional[str] = None
    total_pages: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class DocumentStatus(BaseModel):
    id: UUID
    status: str
    progress: int
    error_message: Optional[str] = None


# Search schemas
class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    operator: str = Field(default="AND", pattern="^(AND|OR)$")
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class SearchResult(BaseModel):
    document_id: UUID
    document_name: str
    page_number: int
    snippet: str
    rank: float
    
    class Config:
        from_attributes = True


class SearchResponse(BaseModel):
    results: List[SearchResult]
    total: int
    query: str
    took_ms: float


# Saved query schemas
class SavedQueryCreate(BaseModel):
    query_name: str = Field(..., min_length=1, max_length=255)
    query_text: str = Field(..., min_length=1, max_length=500)
    user_id: Optional[str] = None


class SavedQueryResponse(SavedQueryCreate):
    id: UUID
    created_at: datetime
    last_used: Optional[datetime] = None
    
    class Config:
        from_attributes = True


# Health check
class HealthCheck(BaseModel):
    status: str
    database: str
    redis: str
