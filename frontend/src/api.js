import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000/api';

const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Documents API
export const uploadDocument = async (file) => {
  const formData = new FormData();
  formData.append('file', file);
  
  const response = await api.post('/documents/upload', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};

export const getDocumentStatus = async (documentId) => {
  const response = await api.get(`/documents/${documentId}/status`);
  return response.data;
};

export const listDocuments = async (status = null, limit = 50, offset = 0) => {
  const params = { limit, offset };
  if (status) params.status = status;
  
  const response = await api.get('/documents', { params });
  return response.data;
};

export const deleteDocument = async (documentId) => {
  const response = await api.delete(`/documents/${documentId}`);
  return response.data;
};

// Search API
export const searchDocuments = async (query, operator = 'AND', limit = 20, offset = 0) => {
  const response = await api.post('/search', {
    query,
    operator,
    limit,
    offset,
  });
  return response.data;
};

// Saved Queries API
export const saveQuery = async (queryName, queryText, userId = null) => {
  const response = await api.post('/queries/save', {
    query_name: queryName,
    query_text: queryText,
    user_id: userId,
  });
  return response.data;
};

export const listSavedQueries = async (userId = null) => {
  const params = userId ? { user_id: userId } : {};
  const response = await api.get('/queries', { params });
  return response.data;
};

export const deleteSavedQuery = async (queryId) => {
  const response = await api.delete(`/queries/${queryId}`);
  return response.data;
};

export const useSavedQuery = async (queryId) => {
  const response = await api.put(`/queries/${queryId}/use`);
  return response.data;
};

// Health check
export const healthCheck = async () => {
  const response = await api.get('/health');
  return response.data;
};

export default api;
