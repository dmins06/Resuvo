export const UserRole = {
  CANDIDATE: 'CANDIDATE',
  ADMIN: 'ADMIN',
} as const;
export type UserRole = (typeof UserRole)[keyof typeof UserRole];

export const CareerLevel = {
  INTERN: 'INTERN',
  FRESHER: 'FRESHER',
  JUNIOR: 'JUNIOR',
  MIDDLE: 'MIDDLE',
  SENIOR: 'SENIOR',
} as const;
export type CareerLevel = (typeof CareerLevel)[keyof typeof CareerLevel];

export const ScanType = {
  QUICK_SCAN: 'QUICK_SCAN',
  DEEP_SCAN: 'DEEP_SCAN',
} as const;
export type ScanType = (typeof ScanType)[keyof typeof ScanType];

export const AnalysisStatus = {
  PENDING: 'PENDING',
  PROCESSING: 'PROCESSING',
  COMPLETED: 'COMPLETED',
  FAILED: 'FAILED',
} as const;
export type AnalysisStatus = (typeof AnalysisStatus)[keyof typeof AnalysisStatus];

export const RecommendationPriority = {
  HIGH: 'HIGH',
  MEDIUM: 'MEDIUM',
  LOW: 'LOW',
} as const;
export type RecommendationPriority =
  (typeof RecommendationPriority)[keyof typeof RecommendationPriority];

export interface UserResponse {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  target_career_level: CareerLevel;
  is_active: boolean;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: UserResponse;
}

export interface ParsedResume {
  raw_text?: string;
  sections?: Record<string, string>;
  skills?: string[];
  word_count?: number;
  section_count?: number;
  bullet_count?: number;
  quantified_achievements_count?: number;
  contact_info?: Record<string, unknown>;
  [key: string]: unknown;
}

export interface ResumeVersionResponse {
  id: string;
  resume_id: string;
  version_number: number;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  parse_warnings: string[];
  parsed_json?: ParsedResume;
  created_at: string;
}

export interface ResumeResponse {
  id: string;
  user_id: string;
  title: string;
  current_version_id: string | null;
  latest_version_number?: number;
  original_filename?: string;
  created_at: string;
  updated_at: string;
  versions?: ResumeVersionResponse[];
}

export interface JobDescriptionResponse {
  id: string;
  user_id: string;
  title: string;
  company?: string | null;
  raw_text: string;
  career_level?: CareerLevel | null;
  parsed_json?: Record<string, unknown> | null;
  created_at: string;
}

export interface CriterionScoreItem {
  key: string;
  label: string;
  score: number;
  weight: number;
  weighted_contribution: number;
  evidence: string;
}

export interface RecommendationResponse {
  id: string;
  issue: string;
  criterion: string;
  evidence: string;
  explanation: string;
  suggested_improvement: string;
  priority: RecommendationPriority;
  source: string;
}

export interface AnalysisSummaryResponse {
  id: string;
  scan_type: ScanType;
  career_level: CareerLevel;
  status: AnalysisStatus;
  resume_id: string;
  resume_title?: string | null;
  resume_version_id: string;
  job_description_id?: string | null;
  scoring_profile_id: string;
  scoring_profile_version?: number;
  overall_score?: number | null;
  keyword_match_score?: number | null;
  semantic_similarity_score?: number | null;
  created_at: string;
  completed_at?: string | null;
}

export interface AnalysisDetailResponse extends AnalysisSummaryResponse {
  experience_match_score?: number | null;
  criterion_scores: CriterionScoreItem[];
  matched_skills: string[];
  missing_skills: string[];
  strengths: string[];
  issues: string[];
  explanation?: string | null;
  open_data_source?: string | null;
  open_data_version?: string | null;
  ai_provider_used?: string | null;
  error_message?: string | null;
  recommendations: RecommendationResponse[];
}

export interface ScoringWeightItem {
  id?: string;
  criterion_key: string;
  criterion_label: string;
  weight: number;
  description?: string | null;
}

export interface ScoringProfileResponse {
  id: string;
  name: string;
  scan_type: ScanType;
  career_level: CareerLevel;
  version: number;
  is_active: boolean;
  is_provisional: boolean;
  description?: string | null;
  created_at: string;
  weights: ScoringWeightItem[];
}

export interface DataSourceResponse {
  id: string;
  name: string;
  provider_type: string;
  base_url: string;
  is_enabled: boolean;
  status: string;
  dataset_version: string;
  attribution_text: string;
  last_checked_at?: string | null;
}

export interface SystemHealthResponse {
  status: string;
  app: string;
  version: string;
  database: string;
  ai_provider: string;
  open_data_provider: string;
  total_users: number;
  total_resumes: number;
  total_analyses: number;
  active_scoring_profiles: number;
}

export interface StandardErrorPayload {
  error: {
    code: string;
    message: string;
    details?: unknown;
  };
}
