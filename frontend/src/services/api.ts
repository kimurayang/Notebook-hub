const API_URL = 'http://localhost:8000';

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

  const response = await fetch(`${API_URL}${endpoint}`, config);
  
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(error.detail || 'Network response was not ok');
  }

  return response.json();
}

export const api = {
  login: (formData: FormData) => 
    request<{ access_token: string; token_type: string }>('/login', {
      method: 'POST',
      body: formData,
    }),
    
  getTickets: (token: string, params: string = '') => 
    request<any[]>(`/api/v1/tickets/${params}`, { token }),
    
  getTicket: (id: number, token: string) => 
    request<any>(`/api/v1/tickets/${id}`, { token }),
    
  createTicket: (data: any, token: string) => 
    request<any>('/api/v1/tickets/', {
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
};
