export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface RegisterResponse extends TokenResponse {
  user: {
    id: string;
    email: string;
    full_name: string | null;
    role: string;
    organization_id: string;
    organization_name: string;
  };
}

export interface UploadResponse {
  doc_id: string;
  task_id: string;
  filename: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}
