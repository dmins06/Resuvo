import type {
  AnalysisDetailResponse,
  AnalysisStatus,
  AnalysisSummaryResponse,
  AuthResponse,
  CareerLevel,
  DataSourceResponse,
  JobDescriptionResponse,
  ResumeResponse,
  ResumeVersionResponse,
  ScanType,
  ScoringProfileResponse,
  ScoringWeightItem,
  StandardErrorPayload,
  SystemHealthResponse,
  UserResponse,
  UserRole,
} from '../types/api';

const TOKEN_STORAGE_KEY = 'resuvo_token';

const RAW_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) || '/api/v1';
const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, '');

export class ApiError extends Error {
  status: number;
  code: string;
  details?: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage quota / privacy mode errors
  }
}

export function getErrorMessage(err: unknown, fallback = 'An unexpected error occurred.'): string {
  if (err instanceof ApiError) {
    return err.message;
  }
  if (err instanceof Error && err.message) {
    return err.message;
  }
  return fallback;
}

async function parseErrorResponse(res: Response): Promise<ApiError> {
  let payload: unknown = null;
  const contentType = res.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    try {
      payload = await res.json();
    } catch {
      payload = null;
    }
  } else {
    try {
      const text = await res.text();
      if (text) {
        return new ApiError(res.status, `HTTP_${res.status}`, text);
      }
    } catch {
      // ignore
    }
  }

  if (payload && typeof payload === 'object') {
    const maybeStd = payload as Partial<StandardErrorPayload>;
    if (maybeStd.error && typeof maybeStd.error === 'object') {
      return new ApiError(
        res.status,
        maybeStd.error.code || `HTTP_${res.status}`,
        maybeStd.error.message || res.statusText || 'Request failed',
        maybeStd.error.details
      );
    }
    const maybeFastApi = payload as { detail?: unknown };
    if (typeof maybeFastApi.detail === 'string') {
      return new ApiError(res.status, `HTTP_${res.status}`, maybeFastApi.detail);
    }
    if (Array.isArray(maybeFastApi.detail) && maybeFastApi.detail.length > 0) {
      return new ApiError(
        res.status,
        'VALIDATION_ERROR',
        'Invalid request payload or parameters.',
        maybeFastApi.detail
      );
    }
  }

  return new ApiError(res.status, `HTTP_${res.status}`, res.statusText || 'Request failed');
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});

  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  if (!(options.body instanceof FormData) && options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
    });
  } catch (networkErr) {
    throw new ApiError(
      0,
      'NETWORK_ERROR',
      networkErr instanceof Error
        ? `Unable to reach the Resuvo API: ${networkErr.message}`
        : 'Unable to reach the Resuvo API. Ensure the backend server is running.'
    );
  }

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get('content-type') || '';
  if (!contentType.includes('application/json')) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export const api = {
  // --- Auth ---
  login(payload: { email: string; password: string }): Promise<AuthResponse> {
    return request<AuthResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  register(payload: {
    email: string;
    password: string;
    full_name: string;
    target_career_level?: CareerLevel;
  }): Promise<AuthResponse> {
    return request<AuthResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  // --- Users ---
  getMe(): Promise<UserResponse> {
    return request<UserResponse>('/users/me');
  },

  updateMe(payload: {
    full_name?: string;
    target_career_level?: CareerLevel;
  }): Promise<UserResponse> {
    return request<UserResponse>('/users/me', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  deleteMe(): Promise<void> {
    return request<void>('/users/me', {
      method: 'DELETE',
    });
  },

  // --- Resumes ---
  listResumes(): Promise<ResumeResponse[]> {
    return request<ResumeResponse[]>('/resumes');
  },

  getResume(id: string): Promise<ResumeResponse> {
    return request<ResumeResponse>(`/resumes/${encodeURIComponent(id)}`);
  },

  uploadResume(file: File, title?: string): Promise<ResumeResponse> {
    const formData = new FormData();
    formData.append('file', file);
    if (title && title.trim()) {
      formData.append('title', title.trim());
    }
    return request<ResumeResponse>('/resumes', {
      method: 'POST',
      body: formData,
    });
  },

  uploadResumeVersion(resumeId: string, file: File): Promise<ResumeVersionResponse> {
    const formData = new FormData();
    formData.append('file', file);
    return request<ResumeVersionResponse>(`/resumes/${encodeURIComponent(resumeId)}/versions`, {
      method: 'POST',
      body: formData,
    });
  },

  deleteResume(id: string): Promise<void> {
    return request<void>(`/resumes/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    });
  },

  // --- Job Descriptions ---
  listJobs(): Promise<JobDescriptionResponse[]> {
    return request<JobDescriptionResponse[]>('/jobs');
  },

  createJob(payload: {
    title: string;
    company?: string;
    raw_text: string;
    career_level?: CareerLevel;
  }): Promise<JobDescriptionResponse> {
    return request<JobDescriptionResponse>('/jobs', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  deleteJob(id: string): Promise<void> {
    return request<void>(`/jobs/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    });
  },

  // --- Analysis ---
  listAnalyses(filters?: {
    scan_type?: ScanType | '';
    career_level?: CareerLevel | '';
    status?: AnalysisStatus | '';
  }): Promise<AnalysisSummaryResponse[]> {
    const params = new URLSearchParams();
    if (filters?.scan_type) params.set('scan_type', filters.scan_type);
    if (filters?.career_level) params.set('career_level', filters.career_level);
    if (filters?.status) params.set('status', filters.status);
    const qs = params.toString();
    return request<AnalysisSummaryResponse[]>(`/analysis${qs ? `?${qs}` : ''}`);
  },

  getAnalysis(id: string): Promise<AnalysisDetailResponse> {
    return request<AnalysisDetailResponse>(`/analysis/${encodeURIComponent(id)}`);
  },

  runQuickScan(payload: {
    resume_id: string;
    resume_version_id?: string;
    career_level: CareerLevel;
  }): Promise<AnalysisDetailResponse> {
    return request<AnalysisDetailResponse>('/analysis/quick-scan', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  runDeepScan(payload: {
    resume_id: string;
    resume_version_id?: string;
    job_description_id: string;
    career_level: CareerLevel;
  }): Promise<AnalysisDetailResponse> {
    return request<AnalysisDetailResponse>('/analysis/deep-scan', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  // --- Admin ---
  listUsers(): Promise<UserResponse[]> {
    return request<UserResponse[]>('/admin/users');
  },

  updateUser(
    id: string,
    payload: { is_active?: boolean; role?: UserRole }
  ): Promise<UserResponse> {
    return request<UserResponse>(`/admin/users/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  listScoringProfiles(): Promise<ScoringProfileResponse[]> {
    return request<ScoringProfileResponse[]>('/admin/scoring-profiles');
  },

  updateScoringProfile(
    id: string,
    payload: {
      name?: string;
      description?: string;
      is_provisional?: boolean;
      weights: ScoringWeightItem[];
    }
  ): Promise<ScoringProfileResponse> {
    return request<ScoringProfileResponse>(`/admin/scoring-profiles/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  listDataSources(): Promise<DataSourceResponse[]> {
    return request<DataSourceResponse[]>('/admin/data-sources');
  },

  updateDataSource(
    id: string,
    payload: { is_enabled?: boolean }
  ): Promise<DataSourceResponse> {
    return request<DataSourceResponse>(`/admin/data-sources/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  getAdminHealth(): Promise<SystemHealthResponse> {
    return request<SystemHealthResponse>('/admin/health');
  },
};
