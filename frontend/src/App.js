import React, { useState, useCallback, useEffect } from 'react';
import { useDropzone } from 'react-dropzone';
import './App.css';
import * as api from './api';

function App() {
  // State
  const [documents, setDocuments] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchOperator, setSearchOperator] = useState('AND');
  const [searchResults, setSearchResults] = useState(null);
  const [savedQueries, setSavedQueries] = useState([]);
  const [isSearching, setIsSearching] = useState(false);
  const [error, setError] = useState(null);
  const [showSaveQuery, setShowSaveQuery] = useState(false);
  const [queryName, setQueryName] = useState('');

  // Load documents and saved queries on mount
  useEffect(() => {
    loadDocuments();
    loadSavedQueries();
    
    // Poll document status every 2 seconds
    const interval = setInterval(() => {
      loadDocuments();
    }, 2000);
    
    return () => clearInterval(interval);
  }, []);

  const loadDocuments = async () => {
    try {
      const docs = await api.listDocuments();
      setDocuments(docs);
    } catch (err) {
      console.error('Failed to load documents:', err);
    }
  };

  const loadSavedQueries = async () => {
    try {
      const queries = await api.listSavedQueries();
      setSavedQueries(queries);
    } catch (err) {
      console.error('Failed to load saved queries:', err);
    }
  };

  // File upload
  const onDrop = useCallback(async (acceptedFiles) => {
    setError(null);
    
    for (const file of acceptedFiles) {
      try {
        await api.uploadDocument(file);
        await loadDocuments();
      } catch (err) {
        setError(`Failed to upload ${file.name}: ${err.response?.data?.detail || err.message}`);
      }
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf'],
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
      'text/plain': ['.txt']
    },
    maxSize: 52428800 // 50MB
  });

  // Search
  const handleSearch = async (e) => {
    e?.preventDefault();
    
    if (!searchQuery.trim()) return;
    
    setIsSearching(true);
    setError(null);
    
    try {
      const results = await api.searchDocuments(searchQuery, searchOperator);
      setSearchResults(results);
    } catch (err) {
      setError(`Search failed: ${err.response?.data?.detail || err.message}`);
      setSearchResults(null);
    } finally {
      setIsSearching(false);
    }
  };

  // Save query
  const handleSaveQuery = async () => {
    if (!queryName.trim() || !searchQuery.trim()) return;
    
    try {
      await api.saveQuery(queryName, searchQuery);
      await loadSavedQueries();
      setQueryName('');
      setShowSaveQuery(false);
    } catch (err) {
      setError(`Failed to save query: ${err.response?.data?.detail || err.message}`);
    }
  };

  // Use saved query
  const handleUseSavedQuery = async (query) => {
    setSearchQuery(query.query_text);
    await api.useSavedQuery(query.id);
    
    // Automatically search
    setIsSearching(true);
    try {
      const results = await api.searchDocuments(query.query_text, searchOperator);
      setSearchResults(results);
    } catch (err) {
      setError(`Search failed: ${err.response?.data?.detail || err.message}`);
    } finally {
      setIsSearching(false);
    }
  };

  // Delete document
  const handleDeleteDocument = async (docId) => {
    if (!window.confirm('Delete this document?')) return;
    
    try {
      await api.deleteDocument(docId);
      await loadDocuments();
    } catch (err) {
      setError(`Failed to delete: ${err.response?.data?.detail || err.message}`);
    }
  };

  // Delete saved query
  const handleDeleteQuery = async (queryId, e) => {
    e.stopPropagation();
    if (!window.confirm('Delete this saved query?')) return;
    
    try {
      await api.deleteSavedQuery(queryId);
      await loadSavedQueries();
    } catch (err) {
      setError(`Failed to delete query: ${err.response?.data?.detail || err.message}`);
    }
  };

  return (
    <div className="app">
      <header className="header">
        <h1>📄 Document Q&A System</h1>
        <p>AI-free full-text search powered by PostgreSQL</p>
      </header>

      <div className="container">
        {error && <div className="error">⚠️ {error}</div>}

        <div className="main-grid">
          <div className="main-content">
            {/* Upload Section */}
            <section className="upload-section">
              <h2>📤 Upload Documents</h2>
              <div {...getRootProps()} className={`dropzone ${isDragActive ? 'active' : ''}`}>
                <input {...getInputProps()} />
                <div className="dropzone-content">
                  <div className="upload-icon">📁</div>
                  <p>
                    {isDragActive
                      ? 'Drop files here...'
                      : 'Drag & drop files here, or click to select'}
                  </p>
                  <span>Supports: PDF, DOCX, TXT (max 50MB)</span>
                </div>
              </div>
            </section>

            {/* Search Section */}
            <section className="search-section">
              <h2>🔍 Search Documents</h2>
              
              <form onSubmit={handleSearch} className="search-bar">
                <input
                  type="text"
                  className="search-input"
                  placeholder='Try: "docker compose nginx" or "error handling"'
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
                <button type="submit" className="btn btn-primary" disabled={isSearching}>
                  {isSearching ? 'Searching...' : 'Search'}
                </button>
              </form>

              <div className="search-options">
                <label>
                  <input
                    type="radio"
                    value="AND"
                    checked={searchOperator === 'AND'}
                    onChange={(e) => setSearchOperator(e.target.value)}
                  />
                  Match ALL words
                </label>
                <label>
                  <input
                    type="radio"
                    value="OR"
                    checked={searchOperator === 'OR'}
                    onChange={(e) => setSearchOperator(e.target.value)}
                  />
                  Match ANY word
                </label>
                
                {searchQuery && (
                  <button
                    className="btn btn-secondary"
                    onClick={() => setShowSaveQuery(!showSaveQuery)}
                    style={{ marginLeft: 'auto', padding: '0.5rem 1rem' }}
                  >
                    ⭐ Save Query
                  </button>
                )}
              </div>

              {showSaveQuery && (
                <div className="save-query-form">
                  <input
                    type="text"
                    className="form-input"
                    placeholder="Query name (e.g., 'Docker configs')"
                    value={queryName}
                    onChange={(e) => setQueryName(e.target.value)}
                  />
                  <button className="btn btn-primary" onClick={handleSaveQuery}>
                    Save
                  </button>
                </div>
              )}

              {/* Search Results */}
              {searchResults && (
                <div className="search-results">
                  <div className="search-meta">
                    <span>
                      Found <strong>{searchResults.total}</strong> results
                    </span>
                    <span>in {searchResults.took_ms}ms</span>
                  </div>

                  {searchResults.results.length > 0 ? (
                    searchResults.results.map((result, idx) => (
                      <div key={idx} className="result-card">
                        <div className="result-header">
                          <div className="result-title">{result.document_name}</div>
                          <div className="result-page">Page {result.page_number}</div>
                        </div>
                        <div
                          className="result-snippet"
                          dangerouslySetInnerHTML={{ __html: result.snippet }}
                        />
                      </div>
                    ))
                  ) : (
                    <div className="empty-state">
                      <div className="empty-state-icon">🔍</div>
                      <p>No results found</p>
                    </div>
                  )}
                </div>
              )}
            </section>
          </div>

          {/* Sidebar */}
          <aside className="sidebar">
            {/* Documents List */}
            <div className="card">
              <h3>📚 Documents ({documents.length})</h3>
              
              {documents.length > 0 ? (
                <div>
                  {documents.slice(0, 10).map((doc) => (
                    <div key={doc.id} className="document-item">
                      <div className="document-info">
                        <div className="document-name">{doc.filename}</div>
                        <div className="document-status">
                          <span className={`status-badge status-${doc.status}`}>
                            {doc.status}
                          </span>
                          {doc.status === 'parsing' && (
                            <span style={{ fontSize: '0.75rem', color: '#718096' }}>
                              {doc.progress}%
                            </span>
                          )}
                        </div>
                        {(doc.status === 'parsing' || doc.status === 'uploaded') && (
                          <div className="progress-bar">
                            <div
                              className="progress-fill"
                              style={{ width: `${doc.progress}%` }}
                            />
                          </div>
                        )}
                      </div>
                      <button
                        className="btn btn-danger"
                        style={{ padding: '0.4rem 0.8rem', fontSize: '0.8rem' }}
                        onClick={() => handleDeleteDocument(doc.id)}
                      >
                        🗑️
                      </button>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="empty-state">
                  <p>No documents uploaded yet</p>
                </div>
              )}
            </div>

            {/* Saved Queries */}
            <div className="card">
              <h3>⭐ Saved Queries ({savedQueries.length})</h3>
              
              {savedQueries.length > 0 ? (
                <div>
                  {savedQueries.map((query) => (
                    <div
                      key={query.id}
                      className="query-item"
                      onClick={() => handleUseSavedQuery(query)}
                    >
                      <div className="query-name">{query.query_name}</div>
                      <div className="query-text">"{query.query_text}"</div>
                      <button
                        className="btn btn-danger"
                        style={{
                          padding: '0.3rem 0.6rem',
                          fontSize: '0.75rem',
                          marginTop: '0.5rem'
                        }}
                        onClick={(e) => handleDeleteQuery(query.id, e)}
                      >
                        Delete
                      </button>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="empty-state">
                  <p>No saved queries yet</p>
                </div>
              )}
            </div>
          </aside>
        </div>
      </div>
    </div>
  );
}

export default App;
