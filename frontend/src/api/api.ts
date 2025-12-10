// src/api/api.ts
import axios from 'axios';

const API_BASE_URL = process.env.REACT_APP_API_BASE_URL || 'http://127.0.0.1:8001/api/v1';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

export type ApiError = {
  status?: number;
  message: string;
  source: string;
  raw?: any;
};

export type ProviderHealth = {
  ok: boolean;
  latency_ms: number | null;
  error: string | null;
};

export type HealthStatus = {
  orats: ProviderHealth;
  tradier: ProviderHealth;
  fred: ProviderHealth;
  news: ProviderHealth;
  llm: ProviderHealth;
};

const normalizeError = (error: any, source: string): ApiError => {
  if (error?.response) {
    const status = error.response.status;
    const message =
      error.response.data?.detail ||
      error.response.data?.error ||
      error.message ||
      'Request failed';
    console.error('API error', { source, status, error });
    return { status, message, source, raw: error.response.data };
  }
  if (error?.request) {
    console.error('API error', { source, status: 0, error });
    return { status: 0, message: error.message || 'Network error (no response)', source, raw: error };
  }
  console.error('API error', { source, status: undefined, error });
  return { status: undefined, message: error?.message || 'Unknown error', source, raw: error };
};

// Advisor endpoints
export const getAdvisorTrades = async (params: { symbol?: string; min_conviction?: number; limit?: number } = {}) => {
  try {
    const response = await apiClient.get('/advisor/trades', { params });
    return response.data;
  } catch (error: any) {
    throw normalizeError(error, 'trades');
  }
};

export const getAdvisorTradesByScanId = async (scan_id: number) => {
  try {
    const response = await apiClient.get(`/advisor/trades/${scan_id}`);
    return response.data;
  } catch (error: any) {
    throw normalizeError(error, 'trades');
  }
};

export const getAdvisorDebug = async (params: { symbols?: string; max_trades?: number } = {}) => {
  try {
    const response = await apiClient.get('/advisor/debug', { params });
    return response.data;
  } catch (error: any) {
    throw normalizeError(error, 'debug');
  }
};

// Positions endpoints
export const getOpenPositions = async (params: { symbol?: string; include_closed?: boolean } = {}) => {
  try {
    const response = await apiClient.get('/positions/open', { params });
    return response.data;
  } catch (error: any) {
    throw normalizeError(error, 'positions');
  }
};

export const executeRecommendation = async (data: { recommendation_id: number; quantity: number; execution_price: number }) => {
  const response = await apiClient.post('/positions/execute', data);
  return response.data;
};

export const updatePosition = async (data: { position_id: number; status?: string; notes?: string }) => {
  const response = await apiClient.post('/positions/update', data);
  return response.data;
};

// Settings endpoints
export const getSettings = async () => {
  try {
    const response = await apiClient.get('/settings');
    return response.data;
  } catch (error: any) {
    throw normalizeError(error, 'settings');
  }
};

export const updateSettings = async (data: any) => {
  try {
    const response = await apiClient.post('/settings', data);
    return response.data;
  } catch (error: any) {
    throw normalizeError(error, 'settings');
  }
};

export const getSymbols = async () => {
  try {
    const response = await apiClient.get('/settings/symbols');
    return response.data;
  } catch (error: any) {
    throw normalizeError(error, 'symbols');
  }
};

export const addOrUpdateSymbol = async (data: { ticker: string; name?: string; type: string; is_active: boolean }) => {
  const response = await apiClient.post('/settings/symbols', data);
  return response.data;
};

// Logs endpoints
export const getRecentLogs = async (params: { limit?: number; level?: string } = {}) => {
  try {
    const response = await apiClient.get('/logs/recent', { params });
    return response.data;
  } catch (error: any) {
    throw normalizeError(error, 'logs');
  }
};

// Control endpoints
export const getControlStatus = async () => {
  try {
    const response = await apiClient.get('/control/status');
    return response.data;
  } catch (error: any) {
    throw normalizeError(error, 'status');
  }
};

export const getHealth = async (): Promise<HealthStatus> => {
  try {
    const response = await apiClient.get('/control/health');
    return response.data;
  } catch (error: any) {
    throw normalizeError(error, 'health');
  }
};

export const toggleScan = async (enabled: boolean) => {
  const response = await apiClient.post('/control/scan-toggle', { scan_enabled: enabled });
  return response.data;
};

export const togglePanic = async (enabled: boolean) => {
  const response = await apiClient.post('/control/panic', { panic_mode: enabled });
  return response.data;
};

// Export endpoints
export const exportTodayRecommendations = async (format: 'json' | 'csv' = 'json') => {
  const response = await apiClient.get('/exports/recommendations/today', {
    params: { format },
    responseType: 'blob'
  });
  return response.data;
};

export const exportHistory = async (params: { start_date?: string; end_date?: string; symbol?: string; format?: string }) => {
  const response = await apiClient.get('/exports/history', {
    params,
    responseType: 'blob'
  });
  return response.data;
};

export { apiClient };
