const API_URL = 'http://127.0.0.1:8051';

interface RequestOptions extends RequestInit {
  token?: string;
}

async function request<T>(endpoint: string, options: RequestOptions = {}): Promise<T> {
  const { token, ...rest } = options;
  const headers = new Headers(rest.headers || {});
  
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  if (!(rest.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const config: RequestInit = {
    ...rest,
    headers,
  };

  const cleanEndpoint = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  const url = `${API_URL}${cleanEndpoint}`;

  try {
    const response = await fetch(url, config);
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({ detail: 'Unknown API Error' }));
      throw new Error(errorData.detail || `Server responded with ${response.status}`);
    }
    return response.json();
  } catch (err: any) {
    if (err.name === 'TypeError' && err.message === 'Failed to fetch') {
      throw new Error(`Cannot connect to Backend API at ${API_URL}. Is the server running?`);
    }
    throw err;
  }
}

export const api = {
  login: (formData: FormData) => 
    request<{ access_token: string; token_type: string }>('/login', {
      method: 'POST',
      body: formData,
    }),
    
  getTickets: (token: string, query: string = '') => 
    request<any[]>(`/api/v1/tickets${query}`, { token }), // 移除多餘斜線

  exportTickets: async (token: string, query: string = '') => {
    const response = await fetch(`${API_URL}/api/v1/tickets/export/excel${query}`, {
      headers: { 'Authorization': `Bearer ${token}` },
    });
    if (!response.ok) throw new Error('Export failed');
    return response.blob();
  },
    
  getTicket: (id: number, token: string) => 
    request<any>(`/api/v1/tickets/${id}`, { token }),
    
  createTicket: (data: any, token: string) => 
    request<any>('/api/v1/tickets', { // 移除多餘斜線
      method: 'POST',
      body: JSON.stringify(data),
      token,
    }),
    
  updateSubTask: (id: number, data: any, token: string) => 
    request<any>(`/api/v1/sub_tasks/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
      token,
    }),

  updateTicket: (id: number, data: any, token: string) =>
    request<any>(`/api/v1/tickets/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
      token,
    }),
    
  deleteTicket: (id: number, token: string) => 
    request<any>(`/api/v1/tickets/${id}`, {
      method: 'DELETE',
      token,
    }),

  deleteTicketComments: (id: number, token: string) =>
    request<any>(`/api/v1/tickets/${id}/comments`, {
      method: 'DELETE',
      token,
    }),

  getProjects: (token: string) => 
    request<any[]>('/api/v1/projects', { token }), // 移除多餘斜線

  createProject: (data: any, token: string) => 
    request<any>('/api/v1/projects', { // 移除多餘斜線
      method: 'POST',
      body: JSON.stringify(data),
      token,
    }),

  deleteProject: (id: number, token: string) => 
    request<any>(`/api/v1/projects/${id}`, {
      method: 'DELETE',
      token,
    }),

  updateProject: (id: number, data: any, token: string) => 
    request<any>(`/api/v1/projects/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
      token,
    }),

  triggerEsas: (token: string) =>
    request<any>('/api/v1/tickets/trigger-esas', {
      method: 'POST',
      token,
    }),
};

