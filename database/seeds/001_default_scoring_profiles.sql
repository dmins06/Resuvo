-- Resuvo (P04) Default Seeds: 10 Provisional Scoring Profiles + ESCO Data Source
-- Idempotent seed script compatible with PostgreSQL.

-- 1. Default ESCO Open Data Source
INSERT INTO data_sources (
    id,
    name,
    provider_type,
    base_url,
    is_enabled,
    status,
    dataset_version,
    attribution_text,
    config_json
)
VALUES (
    '10000000-0000-4000-8000-000000000001',
    'ESCO',
    'open_data',
    'https://ec.europa.eu/esco/api',
    TRUE,
    'ACTIVE',
    'ESCO v1.1.x',
    'European Skills, Competences, Qualifications and Occupations (ESCO) — European Commission',
    '{"language": "en", "cache_enabled": true}'::jsonb
)
ON CONFLICT (name) DO NOTHING;

-- 2. Ten Provisional Scoring Profiles (5 career levels x 2 scan types, version=1)
INSERT INTO scoring_profiles (id, name, scan_type, career_level, version, is_active, is_provisional, description)
VALUES
    ('20000000-0000-4000-8000-000000000001', 'Quick Scan - INTERN (Provisional)', 'QUICK_SCAN', 'INTERN', 1, TRUE, TRUE, 'Provisional Quick Scan weights tailored for Internship candidates.'),
    ('20000000-0000-4000-8000-000000000002', 'Quick Scan - FRESHER (Provisional)', 'QUICK_SCAN', 'FRESHER', 1, TRUE, TRUE, 'Provisional Quick Scan weights tailored for Fresher candidates.'),
    ('20000000-0000-4000-8000-000000000003', 'Quick Scan - JUNIOR (Provisional)', 'QUICK_SCAN', 'JUNIOR', 1, TRUE, TRUE, 'Provisional Quick Scan weights tailored for Junior candidates.'),
    ('20000000-0000-4000-8000-000000000004', 'Quick Scan - MIDDLE (Provisional)', 'QUICK_SCAN', 'MIDDLE', 1, TRUE, TRUE, 'Provisional Quick Scan weights tailored for Middle-level candidates.'),
    ('20000000-0000-4000-8000-000000000005', 'Quick Scan - SENIOR (Provisional)', 'QUICK_SCAN', 'SENIOR', 1, TRUE, TRUE, 'Provisional Quick Scan weights tailored for Senior candidates.'),
    ('20000000-0000-4000-8000-000000000006', 'Deep Scan - INTERN (Provisional)', 'DEEP_SCAN', 'INTERN', 1, TRUE, TRUE, 'Provisional Deep Scan JD-match weights tailored for Internship candidates.'),
    ('20000000-0000-4000-8000-000000000007', 'Deep Scan - FRESHER (Provisional)', 'DEEP_SCAN', 'FRESHER', 1, TRUE, TRUE, 'Provisional Deep Scan JD-match weights tailored for Fresher candidates.'),
    ('20000000-0000-4000-8000-000000000008', 'Deep Scan - JUNIOR (Provisional)', 'DEEP_SCAN', 'JUNIOR', 1, TRUE, TRUE, 'Provisional Deep Scan JD-match weights tailored for Junior candidates.'),
    ('20000000-0000-4000-8000-000000000009', 'Deep Scan - MIDDLE (Provisional)', 'DEEP_SCAN', 'MIDDLE', 1, TRUE, TRUE, 'Provisional Deep Scan JD-match weights tailored for Middle-level candidates.'),
    ('20000000-0000-4000-8000-000000000010', 'Deep Scan - SENIOR (Provisional)', 'DEEP_SCAN', 'SENIOR', 1, TRUE, TRUE, 'Provisional Deep Scan JD-match weights tailored for Senior candidates.')
ON CONFLICT (scan_type, career_level, version) DO NOTHING;

-- 3. Scoring Weights for QUICK_SCAN Profiles (7 criteria per level, sum = 1.00)
INSERT INTO scoring_weights (id, profile_id, criterion_key, criterion_label, weight, description)
VALUES
    -- INTERN QUICK_SCAN
    ('30000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000001', 'ats_compatibility', 'ATS Compatibility', 0.15, 'Machine-readable layout, standard headings, and absence of parser blockers.'),
    ('30000000-0000-4000-8000-000000000002', '20000000-0000-4000-8000-000000000001', 'resume_structure', 'Resume Structure', 0.18, 'Logical section ordering and clear hierarchy.'),
    ('30000000-0000-4000-8000-000000000003', '20000000-0000-4000-8000-000000000001', 'information_completeness', 'Information Completeness', 0.20, 'Presence of contact details, education, skills, and projects.'),
    ('30000000-0000-4000-8000-000000000004', '20000000-0000-4000-8000-000000000001', 'readability', 'Readability & Formatting', 0.10, 'Concise bullet points and clean typography.'),
    ('30000000-0000-4000-8000-000000000005', '20000000-0000-4000-8000-000000000001', 'skills', 'Skills Presentation', 0.22, 'Relevant technical and foundational skills coverage.'),
    ('30000000-0000-4000-8000-000000000006', '20000000-0000-4000-8000-000000000001', 'experience', 'Experience & Projects', 0.05, 'Academic projects, internships, or extracurricular work.'),
    ('30000000-0000-4000-8000-000000000007', '20000000-0000-4000-8000-000000000001', 'content_quality', 'Content Quality & Impact', 0.10, 'Action verbs and clear outcome descriptions.'),

    -- FRESHER QUICK_SCAN
    ('30000000-0000-4000-8000-000000000008', '20000000-0000-4000-8000-000000000002', 'ats_compatibility', 'ATS Compatibility', 0.14, 'Machine-readable layout, standard headings, and absence of parser blockers.'),
    ('30000000-0000-4000-8000-000000000009', '20000000-0000-4000-8000-000000000002', 'resume_structure', 'Resume Structure', 0.16, 'Logical section ordering and clear hierarchy.'),
    ('30000000-0000-4000-8000-000000000010', '20000000-0000-4000-8000-000000000002', 'information_completeness', 'Information Completeness', 0.18, 'Presence of contact details, education, skills, and projects.'),
    ('30000000-0000-4000-8000-000000000011', '20000000-0000-4000-8000-000000000002', 'readability', 'Readability & Formatting', 0.08, 'Concise bullet points and clean typography.'),
    ('30000000-0000-4000-8000-000000000012', '20000000-0000-4000-8000-000000000002', 'skills', 'Skills Presentation', 0.22, 'Relevant technical and foundational skills coverage.'),
    ('30000000-0000-4000-8000-000000000013', '20000000-0000-4000-8000-000000000002', 'experience', 'Experience & Projects', 0.12, 'Internships, capstones, and early practical work.'),
    ('30000000-0000-4000-8000-000000000014', '20000000-0000-4000-8000-000000000002', 'content_quality', 'Content Quality & Impact', 0.10, 'Action verbs and measurable outcomes.'),

    -- JUNIOR QUICK_SCAN
    ('30000000-0000-4000-8000-000000000015', '20000000-0000-4000-8000-000000000003', 'ats_compatibility', 'ATS Compatibility', 0.14, 'Machine-readable layout, standard headings, and absence of parser blockers.'),
    ('30000000-0000-4000-8000-000000000016', '20000000-0000-4000-8000-000000000003', 'resume_structure', 'Resume Structure', 0.13, 'Logical section ordering and clear hierarchy.'),
    ('30000000-0000-4000-8000-000000000017', '20000000-0000-4000-8000-000000000003', 'information_completeness', 'Information Completeness', 0.10, 'Presence of essential contact, role, and skill metadata.'),
    ('30000000-0000-4000-8000-000000000018', '20000000-0000-4000-8000-000000000003', 'readability', 'Readability & Formatting', 0.10, 'Concise bullet points and scannable layout.'),
    ('30000000-0000-4000-8000-000000000019', '20000000-0000-4000-8000-000000000003', 'skills', 'Skills Presentation', 0.20, 'Role-relevant technical skills and tooling.'),
    ('30000000-0000-4000-8000-000000000020', '20000000-0000-4000-8000-000000000003', 'experience', 'Experience & Projects', 0.18, 'Demonstrated production or project delivery experience.'),
    ('30000000-0000-4000-8000-000000000021', '20000000-0000-4000-8000-000000000003', 'content_quality', 'Content Quality & Impact', 0.15, 'Quantified results and strong action phrasing.'),

    -- MIDDLE QUICK_SCAN
    ('30000000-0000-4000-8000-000000000022', '20000000-0000-4000-8000-000000000004', 'ats_compatibility', 'ATS Compatibility', 0.12, 'Machine-readable layout, standard headings, and absence of parser blockers.'),
    ('30000000-0000-4000-8000-000000000023', '20000000-0000-4000-8000-000000000004', 'resume_structure', 'Resume Structure', 0.10, 'Logical section ordering and clear hierarchy.'),
    ('30000000-0000-4000-8000-000000000024', '20000000-0000-4000-8000-000000000004', 'information_completeness', 'Information Completeness', 0.07, 'Presence of essential contact, role, and career timeline metadata.'),
    ('30000000-0000-4000-8000-000000000025', '20000000-0000-4000-8000-000000000004', 'readability', 'Readability & Formatting', 0.08, 'Concise bullet points and scannable layout.'),
    ('30000000-0000-4000-8000-000000000026', '20000000-0000-4000-8000-000000000004', 'skills', 'Skills Presentation', 0.18, 'Core domain and architectural skills.'),
    ('30000000-0000-4000-8000-000000000027', '20000000-0000-4000-8000-000000000004', 'experience', 'Experience & Projects', 0.25, 'Consistent ownership and delivery across roles.'),
    ('30000000-0000-4000-8000-000000000028', '20000000-0000-4000-8000-000000000004', 'content_quality', 'Content Quality & Impact', 0.20, 'Quantified business and engineering impact.'),

    -- SENIOR QUICK_SCAN
    ('30000000-0000-4000-8000-000000000029', '20000000-0000-4000-8000-000000000005', 'ats_compatibility', 'ATS Compatibility', 0.10, 'Machine-readable layout, standard headings, and absence of parser blockers.'),
    ('30000000-0000-4000-8000-000000000030', '20000000-0000-4000-8000-000000000005', 'resume_structure', 'Resume Structure', 0.09, 'Executive-ready section hierarchy.'),
    ('30000000-0000-4000-8000-000000000031', '20000000-0000-4000-8000-000000000005', 'information_completeness', 'Information Completeness', 0.05, 'Presence of essential contact and leadership timeline details.'),
    ('30000000-0000-4000-8000-000000000032', '20000000-0000-4000-8000-000000000005', 'readability', 'Readability & Formatting', 0.08, 'Crisp, high-signal formatting.'),
    ('30000000-0000-4000-8000-000000000033', '20000000-0000-4000-8000-000000000005', 'skills', 'Skills Presentation', 0.16, 'Strategic technical, leadership, and domain skills.'),
    ('30000000-0000-4000-8000-000000000034', '20000000-0000-4000-8000-000000000005', 'experience', 'Experience & Projects', 0.28, 'Senior scope, system ownership, and leadership track record.'),
    ('30000000-0000-4000-8000-000000000035', '20000000-0000-4000-8000-000000000005', 'content_quality', 'Content Quality & Impact', 0.24, 'Quantified strategic, organizational, and technical outcomes.')
ON CONFLICT (profile_id, criterion_key) DO NOTHING;

-- 4. Scoring Weights for DEEP_SCAN Profiles (5 criteria per level, sum = 1.00)
INSERT INTO scoring_weights (id, profile_id, criterion_key, criterion_label, weight, description)
VALUES
    -- INTERN DEEP_SCAN
    ('40000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000006', 'keyword_match', 'Keyword & Skill Match', 0.30, 'Overlap with required JD skills and ESCO-normalized terms.'),
    ('40000000-0000-4000-8000-000000000002', '20000000-0000-4000-8000-000000000006', 'semantic_similarity', 'Semantic Alignment', 0.22, 'Contextual alignment between CV projects/coursework and JD.'),
    ('40000000-0000-4000-8000-000000000003', '20000000-0000-4000-8000-000000000006', 'experience_match', 'Experience Relevance', 0.10, 'Relevant internships, labs, or project experience.'),
    ('40000000-0000-4000-8000-000000000004', '20000000-0000-4000-8000-000000000006', 'education_qualifications', 'Education & Qualifications', 0.22, 'Degree alignment, coursework, and certifications.'),
    ('40000000-0000-4000-8000-000000000005', '20000000-0000-4000-8000-000000000006', 'ats_readiness', 'ATS Readiness', 0.16, 'Structural parseability and ATS compliance.'),

    -- FRESHER DEEP_SCAN
    ('40000000-0000-4000-8000-000000000006', '20000000-0000-4000-8000-000000000007', 'keyword_match', 'Keyword & Skill Match', 0.30, 'Overlap with required JD skills and ESCO-normalized terms.'),
    ('40000000-0000-4000-8000-000000000007', '20000000-0000-4000-8000-000000000007', 'semantic_similarity', 'Semantic Alignment', 0.23, 'Contextual alignment between CV content and JD responsibilities.'),
    ('40000000-0000-4000-8000-000000000008', '20000000-0000-4000-8000-000000000007', 'experience_match', 'Experience Relevance', 0.15, 'Internships, capstones, and early practical delivery.'),
    ('40000000-0000-4000-8000-000000000009', '20000000-0000-4000-8000-000000000007', 'education_qualifications', 'Education & Qualifications', 0.18, 'Academic degree and relevant certifications.'),
    ('40000000-0000-4000-8000-000000000010', '20000000-0000-4000-8000-000000000007', 'ats_readiness', 'ATS Readiness', 0.14, 'Structural parseability and ATS compliance.'),

    -- JUNIOR DEEP_SCAN
    ('40000000-0000-4000-8000-000000000011', '20000000-0000-4000-8000-000000000008', 'keyword_match', 'Keyword & Skill Match', 0.28, 'Overlap with required JD skills and ESCO-normalized terms.'),
    ('40000000-0000-4000-8000-000000000012', '20000000-0000-4000-8000-000000000008', 'semantic_similarity', 'Semantic Alignment', 0.24, 'Contextual alignment between CV experience and JD expectations.'),
    ('40000000-0000-4000-8000-000000000013', '20000000-0000-4000-8000-000000000008', 'experience_match', 'Experience Relevance', 0.22, 'Relevant production and project experience.'),
    ('40000000-0000-4000-8000-000000000014', '20000000-0000-4000-8000-000000000008', 'education_qualifications', 'Education & Qualifications', 0.12, 'Degree and domain certifications.'),
    ('40000000-0000-4000-8000-000000000015', '20000000-0000-4000-8000-000000000008', 'ats_readiness', 'ATS Readiness', 0.14, 'Structural parseability and ATS compliance.'),

    -- MIDDLE DEEP_SCAN
    ('40000000-0000-4000-8000-000000000016', '20000000-0000-4000-8000-000000000009', 'keyword_match', 'Keyword & Skill Match', 0.26, 'Overlap with required JD skills and ESCO-normalized terms.'),
    ('40000000-0000-4000-8000-000000000017', '20000000-0000-4000-8000-000000000009', 'semantic_similarity', 'Semantic Alignment', 0.24, 'Contextual alignment with role responsibilities and domain.'),
    ('40000000-0000-4000-8000-000000000018', '20000000-0000-4000-8000-000000000009', 'experience_match', 'Experience Relevance', 0.30, 'Depth of relevant experience, ownership, and impact.'),
    ('40000000-0000-4000-8000-000000000019', '20000000-0000-4000-8000-000000000009', 'education_qualifications', 'Education & Qualifications', 0.08, 'Relevant degrees and professional credentials.'),
    ('40000000-0000-4000-8000-000000000020', '20000000-0000-4000-8000-000000000009', 'ats_readiness', 'ATS Readiness', 0.12, 'Structural parseability and ATS compliance.'),

    -- SENIOR DEEP_SCAN
    ('40000000-0000-4000-8000-000000000021', '20000000-0000-4000-8000-000000000010', 'keyword_match', 'Keyword & Skill Match', 0.24, 'Overlap with strategic JD skills and ESCO-normalized terms.'),
    ('40000000-0000-4000-8000-000000000022', '20000000-0000-4000-8000-000000000010', 'semantic_similarity', 'Semantic Alignment', 0.25, 'Contextual alignment with senior architectural and leadership scope.'),
    ('40000000-0000-4000-8000-000000000023', '20000000-0000-4000-8000-000000000010', 'experience_match', 'Experience Relevance', 0.34, 'Senior domain ownership, scale, and measurable leadership outcomes.'),
    ('40000000-0000-4000-8000-000000000024', '20000000-0000-4000-8000-000000000010', 'education_qualifications', 'Education & Qualifications', 0.05, 'Academic credentials and executive/technical certifications.'),
    ('40000000-0000-4000-8000-000000000025', '20000000-0000-4000-8000-000000000010', 'ats_readiness', 'ATS Readiness', 0.12, 'Structural parseability and ATS compliance.')
ON CONFLICT (profile_id, criterion_key) DO NOTHING;
