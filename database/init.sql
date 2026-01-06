-- Enable necessary extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Documents table
CREATE TABLE documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    filename VARCHAR(255) NOT NULL,
    content_type VARCHAR(100) NOT NULL,
    file_size BIGINT NOT NULL,
    upload_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(20) DEFAULT 'uploaded' CHECK (status IN ('uploaded', 'parsing', 'indexed', 'failed')),
    progress INTEGER DEFAULT 0,
    error_message TEXT,
    total_pages INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Document text with full-text search vector
CREATE TABLE document_text (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    page_number INTEGER NOT NULL,
    text TEXT NOT NULL,
    search_vector tsvector,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Saved queries
CREATE TABLE saved_queries (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id VARCHAR(100),  -- For future user authentication
    query_name VARCHAR(255) NOT NULL,
    query_text TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_used TIMESTAMP
);

-- Create GIN index for full-text search (CRITICAL for performance)
CREATE INDEX idx_document_text_search_vector ON document_text USING GIN(search_vector);

-- Create index on document_id for faster joins
CREATE INDEX idx_document_text_document_id ON document_text(document_id);

-- Create index on status for filtering
CREATE INDEX idx_documents_status ON documents(status);

-- Create index on upload_time for sorting
CREATE INDEX idx_documents_upload_time ON documents(upload_time DESC);

-- Function to automatically update search_vector
CREATE OR REPLACE FUNCTION update_search_vector()
RETURNS TRIGGER AS $$
BEGIN
    NEW.search_vector := to_tsvector('english', NEW.text);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger to auto-update search_vector on insert/update
CREATE TRIGGER trigger_update_search_vector
    BEFORE INSERT OR UPDATE OF text
    ON document_text
    FOR EACH ROW
    EXECUTE FUNCTION update_search_vector();

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger for documents updated_at
CREATE TRIGGER trigger_documents_updated_at
    BEFORE UPDATE ON documents
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- View for search results with ranking
CREATE OR REPLACE VIEW search_results AS
SELECT 
    dt.id,
    dt.document_id,
    d.filename,
    d.content_type,
    dt.page_number,
    dt.text,
    dt.search_vector
FROM document_text dt
JOIN documents d ON dt.document_id = d.id
WHERE d.status = 'indexed';

-- Sample data for testing (optional)
COMMENT ON TABLE documents IS 'Stores document metadata and processing status';
COMMENT ON TABLE document_text IS 'Stores extracted text with full-text search vectors';
COMMENT ON TABLE saved_queries IS 'User saved search queries';
COMMENT ON COLUMN document_text.search_vector IS 'PostgreSQL tsvector for full-text search';
