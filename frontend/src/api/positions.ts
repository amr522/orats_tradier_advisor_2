// src/api/positions.ts
import axios from 'axios';

const API_BASE_URL = process.env.REACT_APP_API_BASE_URL || 'http://127.0.0.1:8001/api/v1';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

// Get open positions
export const fetchPositions = async (params: { symbol?: string; strategy_type?: string; include_closed?: boolean } = {}) => {
  const response = await apiClient.get('/positions/open', { params });
  return response.data;
};

// Mark a recommendation as executed
export const executeRecommendation = async (data: { 
  recommendation_id: number; 
  quantity: number; 
  execution_price: number; 
  execution_time?: string 
}) => {
  const response = await apiClient.post('/positions/execute', data);
  return response.data;
};

// Update position status
export const updatePosition = async (data: { 
  position_id: number; 
  status?: string; 
  closed_time?: string; 
  realized_pnl_pct?: number; 
  notes?: string 
}) => {
  const response = await apiClient.post('/positions/update', data);
  return response.data;
};
