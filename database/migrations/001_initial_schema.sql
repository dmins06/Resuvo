-- Resuvo (P04) Initial PostgreSQL Schema
-- Creates all 13 core tables, constraints, and indexes.

CREATE TABLE IF NOT EXISTS users (
    id VARCHAR(36) PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(255) NOT NULL DEFAULT '',
    role VARCHAR(50) NOT NULL DEFAULT 'CANDIDATE',
    target_career_level VARCHAR(50) NOT NULL DEFAULT 'JUNIOR',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users (email);
CREATE INDEX IF NOT EXISTS idx_users_role ON users (role);

CREATE TABLE IF NOT EXISTS resumes (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    current_version_id VARCHAR(36) NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_resumes_user_id ON resumes (user_id);
CREATE INDEX IF NOT EXISTS idx_resumes_current_version_id ON resumes (current_version_id);

CREATE TABLE IF NOT EXISTS resume_versions (
    id VARCHAR(36) PRIMARY KEY,
    resume_id VARCHAR(36) NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    version_number INTEGER NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    mime_type VARCHAR(128) NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    storage_path VARCHAR(512) NOT NULL,
    file_hash VARCHAR(128) NOT NULL,
    raw_text TEXT NOT NULL DEFAULT '',
    parsed_json JSONB NULL,
    parse_warnings JSONB NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_resume_versions_resume_version UNIQUE (resume_id, version_number)
);

CREATE INDEX IF NOT EXISTS idx_resume_versions_resume_id ON resume_versions (resume_id);
CREATE INDEX IF NOT EXISTS idx_resume_versions_file_hash ON resume_versions (file_hash);

CREATE TABLE IF NOT EXISTS job_descriptions (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    company VARCHAR(255) NULL,
    raw_text TEXT NOT NULL,
    career_level VARCHAR(50) NOT NULL,
    parsed_json JSONB NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_job_descriptions_user_id ON job_descriptions (user_id);
CREATE INDEX IF NOT EXISTS idx_job_descriptions_career_level ON job_descriptions (career_level);

CREATE TABLE IF NOT EXISTS scoring_profiles (
    id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    scan_type VARCHAR(50) NOT NULL,
    career_level VARCHAR(50) NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_provisional BOOLEAN NOT NULL DEFAULT TRUE,
    description TEXT NULL,
    created_by VARCHAR(36) NULL REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_scoring_profiles_scan_level_version UNIQUE (scan_type, career_level, version)
);

CREATE INDEX IF NOT EXISTS idx_scoring_profiles_lookup ON scoring_profiles (scan_type, career_level, is_active);
CREATE INDEX IF NOT EXISTS idx_scoring_profiles_created_by ON scoring_profiles (created_by);

CREATE TABLE IF NOT EXISTS scoring_weights (
    id VARCHAR(36) PRIMARY KEY,
    profile_id VARCHAR(36) NOT NULL REFERENCES scoring_profiles(id) ON DELETE CASCADE,
    criterion_key VARCHAR(100) NOT NULL,
    criterion_label VARCHAR(255) NOT NULL,
    weight DOUBLE PRECISION NOT NULL,
    description TEXT NULL,
    CONSTRAINT uq_scoring_weights_profile_criterion UNIQUE (profile_id, criterion_key)
);

CREATE INDEX IF NOT EXISTS idx_scoring_weights_profile_id ON scoring_weights (profile_id);

CREATE TABLE IF NOT EXISTS analysis_sessions (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    resume_id VARCHAR(36) NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    resume_version_id VARCHAR(36) NOT NULL REFERENCES resume_versions(id) ON DELETE CASCADE,
    job_description_id VARCHAR(36) NULL REFERENCES job_descriptions(id) ON DELETE SET NULL,
    scoring_profile_id VARCHAR(36) NOT NULL REFERENCES scoring_profiles(id),
    scan_type VARCHAR(50) NOT NULL,
    career_level VARCHAR(50) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'PENDING',
    retry_count INTEGER NOT NULL DEFAULT 0,
    error_message TEXT NULL,
    started_at TIMESTAMPTZ NULL,
    completed_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_analysis_sessions_user_id ON analysis_sessions (user_id);
CREATE INDEX IF NOT EXISTS idx_analysis_sessions_resume_id ON analysis_sessions (resume_id);
CREATE INDEX IF NOT EXISTS idx_analysis_sessions_resume_version_id ON analysis_sessions (resume_version_id);
CREATE INDEX IF NOT EXISTS idx_analysis_sessions_job_description_id ON analysis_sessions (job_description_id);
CREATE INDEX IF NOT EXISTS idx_analysis_sessions_scoring_profile_id ON analysis_sessions (scoring_profile_id);
CREATE INDEX IF NOT EXISTS idx_analysis_sessions_status ON analysis_sessions (status);
CREATE INDEX IF NOT EXISTS idx_analysis_sessions_created_at ON analysis_sessions (created_at DESC);

CREATE TABLE IF NOT EXISTS analysis_results (
    id VARCHAR(36) PRIMARY KEY,
    session_id VARCHAR(36) NOT NULL UNIQUE REFERENCES analysis_sessions(id) ON DELETE CASCADE,
    overall_score DOUBLE PRECISION NOT NULL,
    keyword_match_score DOUBLE PRECISION NULL,
    semantic_similarity_score DOUBLE PRECISION NULL,
    experience_match_score DOUBLE PRECISION NULL,
    criterion_scores_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    matched_skills_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    missing_skills_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    strengths_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    issues_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    explanation TEXT NULL,
    open_data_source VARCHAR(100) NULL,
    open_data_version VARCHAR(100) NULL,
    ai_provider_used VARCHAR(100) NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_analysis_results_session_id ON analysis_results (session_id);

CREATE TABLE IF NOT EXISTS recommendations (
    id VARCHAR(36) PRIMARY KEY,
    analysis_result_id VARCHAR(36) NOT NULL REFERENCES analysis_results(id) ON DELETE CASCADE,
    issue TEXT NOT NULL,
    criterion VARCHAR(100) NOT NULL,
    evidence TEXT NULL,
    explanation TEXT NOT NULL,
    suggested_improvement TEXT NOT NULL,
    priority VARCHAR(50) NOT NULL,
    source VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_recommendations_analysis_result_id ON recommendations (analysis_result_id);
CREATE INDEX IF NOT EXISTS idx_recommendations_priority ON recommendations (priority);

CREATE TABLE IF NOT EXISTS skills (
    id VARCHAR(36) PRIMARY KEY,
    canonical_uri VARCHAR(512) NOT NULL UNIQUE,
    preferred_label VARCHAR(255) NOT NULL,
    alt_labels_json JSONB NULL,
    skill_type VARCHAR(100) NULL,
    description TEXT NULL,
    provider_source VARCHAR(100) NOT NULL DEFAULT 'ESCO',
    dataset_version VARCHAR(100) NULL,
    cached_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_skills_canonical_uri ON skills (canonical_uri);
CREATE INDEX IF NOT EXISTS idx_skills_preferred_label ON skills (preferred_label);

CREATE TABLE IF NOT EXISTS occupations (
    id VARCHAR(36) PRIMARY KEY,
    canonical_uri VARCHAR(512) NOT NULL UNIQUE,
    preferred_label VARCHAR(255) NOT NULL,
    isco_group VARCHAR(100) NULL,
    description TEXT NULL,
    provider_source VARCHAR(100) NOT NULL DEFAULT 'ESCO',
    dataset_version VARCHAR(100) NULL,
    cached_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_occupations_canonical_uri ON occupations (canonical_uri);
CREATE INDEX IF NOT EXISTS idx_occupations_preferred_label ON occupations (preferred_label);

CREATE TABLE IF NOT EXISTS occupation_skills (
    id VARCHAR(36) PRIMARY KEY,
    occupation_id VARCHAR(36) NOT NULL REFERENCES occupations(id) ON DELETE CASCADE,
    skill_id VARCHAR(36) NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    relation_type VARCHAR(50) NOT NULL,
    CONSTRAINT uq_occupation_skills_occ_skill UNIQUE (occupation_id, skill_id)
);

CREATE INDEX IF NOT EXISTS idx_occupation_skills_occupation_id ON occupation_skills (occupation_id);
CREATE INDEX IF NOT EXISTS idx_occupation_skills_skill_id ON occupation_skills (skill_id);

CREATE TABLE IF NOT EXISTS data_sources (
    id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    provider_type VARCHAR(50) NOT NULL,
    base_url VARCHAR(512) NOT NULL,
    is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    status VARCHAR(50) NOT NULL DEFAULT 'ACTIVE',
    dataset_version VARCHAR(100) NULL,
    attribution_text TEXT NULL,
    config_json JSONB NULL,
    last_checked_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_data_sources_name ON data_sources (name);
