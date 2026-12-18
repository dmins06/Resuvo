from typing import Any

from app.core.enums import RecommendationPriority
from app.infrastructure.ai.interface import AIProvider, RecommendationItem

_CRITERION_ADVICE: dict[str, tuple[str, str]] = {
    "ats_compatibility": (
        "Automated Applicant Tracking Systems (ATS) rely on selectable text, clear headings, and reachable contact details.",
        "Export your resume as a text-selectable PDF or DOCX with standard section headings (Experience, Education, Skills) and verified email/links.",
    ),
    "ats_readiness": (
        "ATS parsers need clean formatting, selectable text, and unambiguous section headers to index your background accurately.",
        "Use a single-column text-selectable PDF or DOCX, avoid embedding text in images, and keep standard section titles.",
    ),
    "resume_structure": (
        "Recruiters and ATS scanners expect core sections (Contact, Summary, Experience/Projects, Education, Skills) in clear blocks.",
        "Add or rename headings to standard ATS labels: Summary, Experience, Projects, Education, and Skills.",
    ),
    "information_completeness": (
        "Missing contact channels or incomplete background sections can block recruiter outreach or automated screening.",
        "Ensure your header includes an active email and phone or LinkedIn/GitHub link, and verify Education, Skills, and Experience/Projects are present.",
    ),
    "readability": (
        "Resumes outside 250-900 words or lacking bulleted structure are harder to scan in an initial review.",
        "Organize achievements into concise 1-2 line bullet points (aiming for 250-900 words total) with clear whitespace.",
    ),
    "skills": (
        "ATS keyword indexing looks for explicit, canonical skill names relevant to your target career level.",
        "List only the technologies, tools, and competencies you have genuinely used in a dedicated Skills section using standard industry names.",
    ),
    "experience": (
        "Reviewers evaluate relevance and scope of prior work, internships, or technical projects against career-level expectations.",
        "Highlight relevant internships, academic/personal projects, or professional roles with clear date ranges and concrete deliverables.",
    ),
    "content_quality": (
        "Impact-oriented bullets starting with strong action verbs and measurable results demonstrate effectiveness far better than generic duties.",
        "Rewrite existing bullets using Action Verb + Task + Measurable Outcome (e.g., latency, test coverage, or time saved based on your real work).",
    ),
    "keyword_match": (
        "The job description emphasizes specific required and preferred skills that were not detected in your resume.",
        "Where you genuinely possess any of the missing JD skills, incorporate their exact canonical terminology naturally in your Skills and Experience bullets.",
    ),
    "semantic_similarity": (
        "Overall phrasing and domain terminology in your resume only partially mirror the target job description.",
        "Tailor your summary and existing experience descriptions to reflect the domain context and responsibilities described in the JD without inventing experience.",
    ),
    "experience_match": (
        "Your documented years or project/work scope appear narrower than the target role expectations.",
        "Emphasize your deepest technical ownership, production deliverables, or complex projects relevant to this role, and ensure date ranges are explicit.",
    ),
    "education_qualifications": (
        "Education details or certifications should clearly surface degree level, field of study, or relevant credentials requested by the role.",
        "Include full degree names, majors, graduation dates, and any completed technical certifications clearly in your Education/Certifications sections.",
    ),
}


class RuleBasedRecommendationProvider(AIProvider):
    """Deterministic, evidence-based recommendation generator that never fabricates candidate facts."""

    SOURCE_LABEL = "rule_based_fallback"

    @staticmethod
    def _priority_for_score(score: float) -> RecommendationPriority:
        if score < 50.0:
            return RecommendationPriority.HIGH
        if score < 75.0:
            return RecommendationPriority.MEDIUM
        return RecommendationPriority.LOW

    def generate_recommendations(self, context: dict[str, Any]) -> tuple[list[RecommendationItem], str]:
        criterion_scores: dict[str, float] = dict(context.get("criterion_scores") or {})
        criterion_details: dict[str, dict[str, Any]] = dict(context.get("criterion_details") or {})
        missing_skills: list[str] = list(context.get("missing_skills") or [])
        parse_warnings: list[str] = list(context.get("parse_warnings") or [])
        is_scanned = bool(context.get("is_scanned_suspect", False))

        items: list[RecommendationItem] = []

        if is_scanned or any("scanned" in w.lower() for w in parse_warnings):
            items.append(
                RecommendationItem(
                    issue="Resume appears to be scanned or image-only with minimal extractable text.",
                    criterion="ats_compatibility",
                    evidence="is_scanned_suspect=True (<30 non-whitespace characters extracted).",
                    explanation="ATS parsers cannot reliably read text embedded inside raster images when OCR is unavailable.",
                    suggested_improvement="Re-export your resume directly from Word, Google Docs, or LaTeX as a text-selectable PDF or DOCX.",
                    priority=RecommendationPriority.HIGH,
                )
            )

        if missing_skills:
            sample_missing = ", ".join(missing_skills[:8])
            kw_score = float(criterion_scores.get("keyword_match", 50.0))
            items.append(
                RecommendationItem(
                    issue=f"Missing {len(missing_skills)} target job description skill(s): {sample_missing}.",
                    criterion="keyword_match",
                    evidence=f"missing_skills={missing_skills[:10]}",
                    explanation=(
                        "Automated keyword matching checks for alignment with required and preferred JD skills. "
                        "Only add skills you actually have experience with."
                    ),
                    suggested_improvement=(
                        f"If you have genuine hands-on experience with any of [{sample_missing}], "
                        "include their standard names in your Skills section and reference where you applied them; "
                        "otherwise treat them as focus areas for upskilling."
                    ),
                    priority=self._priority_for_score(kw_score),
                )
            )

        sorted_criteria = sorted(criterion_scores.items(), key=lambda kv: (float(kv[1]), kv[0]))
        for criterion, raw_score in sorted_criteria:
            score = float(raw_score)
            detail = criterion_details.get(criterion) or {}
            detail_issues = list(detail.get("issues") or [])
            evidence = str(detail.get("evidence") or f"{criterion}_score={score:.2f}/100")

            if score >= 85.0 and not detail_issues:
                continue

            if criterion == "keyword_match" and missing_skills:
                # Already emitted a dedicated skill-gap recommendation above
                continue

            issue_text = (
                detail_issues[0]
                if detail_issues
                else f"'{criterion.replace('_', ' ')}' scored {score:.1f}/100 and can be strengthened."
            )
            default_expl, default_fix = _CRITERION_ADVICE.get(
                criterion,
                (
                    f"The '{criterion}' criterion scored below optimal benchmark ({score:.1f}/100).",
                    "Review this section against the evaluation evidence and clarify relevant factual details.",
                ),
            )

            items.append(
                RecommendationItem(
                    issue=issue_text,
                    criterion=criterion,
                    evidence=evidence,
                    explanation=default_expl,
                    suggested_improvement=default_fix,
                    priority=self._priority_for_score(score),
                )
            )

        if not items:
            items.append(
                RecommendationItem(
                    issue="Resume meets core ATS and role benchmarks with only minor polish opportunities.",
                    criterion="content_quality",
                    evidence=f"criterion_scores={criterion_scores}",
                    explanation="All evaluated criteria scored strongly; fine-tuning impact metrics can further differentiate your profile.",
                    suggested_improvement="Review top bullets to confirm each clearly states scope, tools used, and verified outcomes.",
                    priority=RecommendationPriority.LOW,
                )
            )

        priority_rank = {
            RecommendationPriority.HIGH: 0,
            RecommendationPriority.MEDIUM: 1,
            RecommendationPriority.LOW: 2,
        }
        items.sort(key=lambda item: (priority_rank[item.priority], item.criterion))
        return items[:8], self.SOURCE_LABEL
