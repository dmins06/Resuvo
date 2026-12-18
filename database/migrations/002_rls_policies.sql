-- Resuvo (P04) Row Level Security (RLS) Policies for Supabase / PostgreSQL
-- Enforces strict per-user isolation on user-owned tables and admin role checks.

CREATE OR REPLACE FUNCTION public.is_admin()
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.users u
        WHERE u.id = auth.uid()::text
          AND u.role = 'ADMIN'
          AND u.is_active = TRUE
    );
$$;

-- Enable RLS across all tables
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE resumes ENABLE ROW LEVEL SECURITY;
ALTER TABLE resume_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_descriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE scoring_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE scoring_weights ENABLE ROW LEVEL SECURITY;
ALTER TABLE analysis_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE analysis_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE recommendations ENABLE ROW LEVEL SECURITY;
ALTER TABLE skills ENABLE ROW LEVEL SECURITY;
ALTER TABLE occupations ENABLE ROW LEVEL SECURITY;
ALTER TABLE occupation_skills ENABLE ROW LEVEL SECURITY;
ALTER TABLE data_sources ENABLE ROW LEVEL SECURITY;

-- users
DROP POLICY IF EXISTS users_select_own_or_admin ON users;
CREATE POLICY users_select_own_or_admin ON users
    FOR SELECT
    USING (id = auth.uid()::text OR public.is_admin());

DROP POLICY IF EXISTS users_update_own_or_admin ON users;
CREATE POLICY users_update_own_or_admin ON users
    FOR UPDATE
    USING (id = auth.uid()::text OR public.is_admin())
    WITH CHECK (id = auth.uid()::text OR public.is_admin());

DROP POLICY IF EXISTS users_delete_own_or_admin ON users;
CREATE POLICY users_delete_own_or_admin ON users
    FOR DELETE
    USING (id = auth.uid()::text OR public.is_admin());

-- resumes
DROP POLICY IF EXISTS resumes_owner_or_admin ON resumes;
CREATE POLICY resumes_owner_or_admin ON resumes
    FOR ALL
    USING (user_id = auth.uid()::text OR public.is_admin())
    WITH CHECK (user_id = auth.uid()::text OR public.is_admin());

-- resume_versions
DROP POLICY IF EXISTS resume_versions_owner_or_admin ON resume_versions;
CREATE POLICY resume_versions_owner_or_admin ON resume_versions
    FOR ALL
    USING (
        public.is_admin()
        OR EXISTS (
            SELECT 1 FROM resumes r
            WHERE r.id = resume_versions.resume_id
              AND r.user_id = auth.uid()::text
        )
    )
    WITH CHECK (
        public.is_admin()
        OR EXISTS (
            SELECT 1 FROM resumes r
            WHERE r.id = resume_versions.resume_id
              AND r.user_id = auth.uid()::text
        )
    );

-- job_descriptions
DROP POLICY IF EXISTS job_descriptions_owner_or_admin ON job_descriptions;
CREATE POLICY job_descriptions_owner_or_admin ON job_descriptions
    FOR ALL
    USING (user_id = auth.uid()::text OR public.is_admin())
    WITH CHECK (user_id = auth.uid()::text OR public.is_admin());

-- analysis_sessions
DROP POLICY IF EXISTS analysis_sessions_owner_or_admin ON analysis_sessions;
CREATE POLICY analysis_sessions_owner_or_admin ON analysis_sessions
    FOR ALL
    USING (user_id = auth.uid()::text OR public.is_admin())
    WITH CHECK (user_id = auth.uid()::text OR public.is_admin());

-- analysis_results
DROP POLICY IF EXISTS analysis_results_owner_or_admin ON analysis_results;
CREATE POLICY analysis_results_owner_or_admin ON analysis_results
    FOR ALL
    USING (
        public.is_admin()
        OR EXISTS (
            SELECT 1 FROM analysis_sessions s
            WHERE s.id = analysis_results.session_id
              AND s.user_id = auth.uid()::text
        )
    )
    WITH CHECK (
        public.is_admin()
        OR EXISTS (
            SELECT 1 FROM analysis_sessions s
            WHERE s.id = analysis_results.session_id
              AND s.user_id = auth.uid()::text
        )
    );

-- recommendations
DROP POLICY IF EXISTS recommendations_owner_or_admin ON recommendations;
CREATE POLICY recommendations_owner_or_admin ON recommendations
    FOR ALL
    USING (
        public.is_admin()
        OR EXISTS (
            SELECT 1
            FROM analysis_results ar
            JOIN analysis_sessions s ON s.id = ar.session_id
            WHERE ar.id = recommendations.analysis_result_id
              AND s.user_id = auth.uid()::text
        )
    )
    WITH CHECK (
        public.is_admin()
        OR EXISTS (
            SELECT 1
            FROM analysis_results ar
            JOIN analysis_sessions s ON s.id = ar.session_id
            WHERE ar.id = recommendations.analysis_result_id
              AND s.user_id = auth.uid()::text
        )
    );

-- scoring_profiles (read for authenticated users, write for admins)
DROP POLICY IF EXISTS scoring_profiles_read_authenticated ON scoring_profiles;
CREATE POLICY scoring_profiles_read_authenticated ON scoring_profiles
    FOR SELECT
    USING (auth.uid() IS NOT NULL);

DROP POLICY IF EXISTS scoring_profiles_admin_write ON scoring_profiles;
CREATE POLICY scoring_profiles_admin_write ON scoring_profiles
    FOR ALL
    USING (public.is_admin())
    WITH CHECK (public.is_admin());

-- scoring_weights (read for authenticated users, write for admins)
DROP POLICY IF EXISTS scoring_weights_read_authenticated ON scoring_weights;
CREATE POLICY scoring_weights_read_authenticated ON scoring_weights
    FOR SELECT
    USING (auth.uid() IS NOT NULL);

DROP POLICY IF EXISTS scoring_weights_admin_write ON scoring_weights;
CREATE POLICY scoring_weights_admin_write ON scoring_weights
    FOR ALL
    USING (public.is_admin())
    WITH CHECK (public.is_admin());

-- skills, occupations, occupation_skills (shared open-data cache: read authenticated, write admin)
DROP POLICY IF EXISTS skills_read_authenticated ON skills;
CREATE POLICY skills_read_authenticated ON skills
    FOR SELECT
    USING (auth.uid() IS NOT NULL);

DROP POLICY IF EXISTS skills_admin_write ON skills;
CREATE POLICY skills_admin_write ON skills
    FOR ALL
    USING (public.is_admin())
    WITH CHECK (public.is_admin());

DROP POLICY IF EXISTS occupations_read_authenticated ON occupations;
CREATE POLICY occupations_read_authenticated ON occupations
    FOR SELECT
    USING (auth.uid() IS NOT NULL);

DROP POLICY IF EXISTS occupations_admin_write ON occupations;
CREATE POLICY occupations_admin_write ON occupations
    FOR ALL
    USING (public.is_admin())
    WITH CHECK (public.is_admin());

DROP POLICY IF EXISTS occupation_skills_read_authenticated ON occupation_skills;
CREATE POLICY occupation_skills_read_authenticated ON occupation_skills
    FOR SELECT
    USING (auth.uid() IS NOT NULL);

DROP POLICY IF EXISTS occupation_skills_admin_write ON occupation_skills;
CREATE POLICY occupation_skills_admin_write ON occupation_skills
    FOR ALL
    USING (public.is_admin())
    WITH CHECK (public.is_admin());

-- data_sources (enabled visible to authenticated users, full management for admins)
DROP POLICY IF EXISTS data_sources_read_authenticated ON data_sources;
CREATE POLICY data_sources_read_authenticated ON data_sources
    FOR SELECT
    USING (auth.uid() IS NOT NULL AND (is_enabled = TRUE OR public.is_admin()));

DROP POLICY IF EXISTS data_sources_admin_write ON data_sources;
CREATE POLICY data_sources_admin_write ON data_sources
    FOR ALL
    USING (public.is_admin())
    WITH CHECK (public.is_admin());
