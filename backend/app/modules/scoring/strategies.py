import re
from abc import ABC, abstractmethod
from collections.abc import Sequence

from app.core.enums import CareerLevel
from app.modules.open_data.interface import NormalizedSkill
from app.modules.parsing.schemas import ParsedJobDescription, ParsedResume
from app.modules.scoring.schemas import CriterionEvaluation
from app.modules.scoring.semantic import SemanticMatcher, TfidfSemanticMatcher

_ACTION_VERBS = frozenset(
    {
        "achieved", "architected", "automated", "built", "collaborated", "created", "delivered",
        "deployed", "designed", "developed", "drove", "engineered", "enhanced", "established",
        "evaluated", "executed", "implemented", "improved", "increased", "integrated", "launched",
        "led", "maintained", "migrated", "modeled", "monitored", "optimized", "orchestrated",
        "owned", "reduced", "refactored", "researched", "resolved", "scaled", "shipped",
        "streamlined", "tested", "trained", "transformed",
    }
)

_QUANTIFIED_METRIC_RE = re.compile(
    r"(?:\b\d+(?:\.\d+)?%|\$\s*\d+(?:,\d{3})*(?:\.\d+)?[kKmMbB]?|\b\d+(?:,\d{3})*\+?\s*(?:users|requests|rps|ms|seconds|hours|days|clients|customers|models|services|endpoints|tests|projects)\b|\b[1-9]\d*x\b)",
    re.IGNORECASE,
)

_DEGREE_RE = re.compile(
    r"\b(?:bachelor|master|ph\.?d|doctorate|b\.?s\.?c?|m\.?s\.?c?|b\.?tech|m\.?tech|associate|computer science|software engineering|data science|information technology)\b",
    re.IGNORECASE,
)

_CAREER_EXPECTED_SKILLS: dict[CareerLevel, int] = {
    CareerLevel.INTERN: 5,
    CareerLevel.FRESHER: 6,
    CareerLevel.JUNIOR: 8,
    CareerLevel.MIDDLE: 10,
    CareerLevel.SENIOR: 12,
}

_CAREER_EXPECTED_YEARS: dict[CareerLevel, float] = {
    CareerLevel.INTERN: 0.0,
    CareerLevel.FRESHER: 0.0,
    CareerLevel.JUNIOR: 1.0,
    CareerLevel.MIDDLE: 3.0,
    CareerLevel.SENIOR: 5.0,
}


def _clamp_score(value: float) -> float:
    return round(max(0.0, min(100.0, value)), 2)


def _evaluate_ats_compatibility(parsed_resume: ParsedResume) -> CriterionEvaluation:
    score = 100.0
    issues: list[str] = []
    strengths: list[str] = []
    evidence_parts: list[str] = []

    if parsed_resume.is_scanned_suspect:
        score -= 55.0
        issues.append("Low extractable text (<30 non-whitespace chars); file appears scanned or image-only.")
        evidence_parts.append("scanned_suspect=True")
    else:
        strengths.append("Resume text is machine-readable for ATS parsers.")
        evidence_parts.append(f"extractable_words={parsed_resume.word_count}")

    if parsed_resume.prompt_injection_flags:
        score -= 10.0
        issues.append("Suspicious instruction-like text detected; sanitized safely.")
        evidence_parts.append(f"injection_flags={len(parsed_resume.prompt_injection_flags)}")

    if not parsed_resume.contact.email:
        score -= 15.0
        issues.append("Missing email address for candidate reachability.")
    else:
        evidence_parts.append("email=present")

    if not parsed_resume.contact.phone and not parsed_resume.contact.has_links:
        score -= 10.0
        issues.append("No phone number or professional profile links detected.")
    else:
        evidence_parts.append("secondary_contact=present")

    if len(parsed_resume.sections_detected) < 3:
        score -= 20.0
        issues.append(
            f"Only {len(parsed_resume.sections_detected)} standard section headings detected; ATS parsing confidence is reduced."
        )
    else:
        strengths.append(f"Detected {len(parsed_resume.sections_detected)} clear ATS section headings.")
        evidence_parts.append(f"sections={','.join(parsed_resume.sections_detected)}")

    if "\ufffd" in parsed_resume.raw_text:
        score -= 15.0
        issues.append("Broken or non-decodable Unicode replacement characters detected.")

    return CriterionEvaluation(
        name="ats_compatibility",
        score=_clamp_score(score),
        evidence="; ".join(evidence_parts) if evidence_parts else "Basic ATS checks completed.",
        issues=issues,
        strengths=strengths,
    )


def _normalize_skill_set(
    raw_skills: Sequence[str],
    normalized_skills: Sequence[NormalizedSkill] | None = None,
) -> set[str]:
    result: set[str] = {s.strip().lower() for s in raw_skills if s.strip()}
    if normalized_skills:
        for item in normalized_skills:
            if item.preferred_label.strip():
                result.add(item.preferred_label.strip().lower())
            if item.raw_name.strip():
                result.add(item.raw_name.strip().lower())
            for alias in item.aliases:
                if alias.strip():
                    result.add(alias.strip().lower())
    return result


class ScoringStrategy(ABC):
    """Abstract base strategy for evaluating a parsed resume."""

    @abstractmethod
    def evaluate(
        self,
        parsed_resume: ParsedResume,
        career_level: CareerLevel = CareerLevel.JUNIOR,
        parsed_jd: ParsedJobDescription | None = None,
        normalized_cv_skills: Sequence[NormalizedSkill] | None = None,
        normalized_jd_required: Sequence[NormalizedSkill] | None = None,
        normalized_jd_preferred: Sequence[NormalizedSkill] | None = None,
    ) -> dict[str, CriterionEvaluation]:
        """Return a mapping of criterion name to CriterionEvaluation."""


class QuickScanStrategy(ScoringStrategy):
    """Evaluates a resume standalone across 7 ATS and quality criteria."""

    CRITERIA = (
        "ats_compatibility",
        "resume_structure",
        "information_completeness",
        "readability",
        "skills",
        "experience",
        "content_quality",
    )

    def evaluate(
        self,
        parsed_resume: ParsedResume,
        career_level: CareerLevel = CareerLevel.JUNIOR,
        parsed_jd: ParsedJobDescription | None = None,
        normalized_cv_skills: Sequence[NormalizedSkill] | None = None,
        normalized_jd_required: Sequence[NormalizedSkill] | None = None,
        normalized_jd_preferred: Sequence[NormalizedSkill] | None = None,
    ) -> dict[str, CriterionEvaluation]:
        ats_eval = _evaluate_ats_compatibility(parsed_resume)
        structure_eval = self._evaluate_structure(parsed_resume)
        completeness_eval = self._evaluate_completeness(parsed_resume)
        readability_eval = self._evaluate_readability(parsed_resume)
        skills_eval = self._evaluate_skills(parsed_resume, career_level, normalized_cv_skills)
        experience_eval = self._evaluate_experience(parsed_resume, career_level)
        quality_eval = self._evaluate_content_quality(parsed_resume)

        return {
            "ats_compatibility": ats_eval,
            "resume_structure": structure_eval,
            "information_completeness": completeness_eval,
            "readability": readability_eval,
            "skills": skills_eval,
            "experience": experience_eval,
            "content_quality": quality_eval,
        }

    @staticmethod
    def _evaluate_structure(parsed_resume: ParsedResume) -> CriterionEvaluation:
        detected = set(parsed_resume.sections_detected)
        has_contact = bool(parsed_resume.contact.email or parsed_resume.contact.phone)
        has_summary = "summary" in detected or bool(parsed_resume.summary)
        has_exp_or_proj = "experience" in detected or "projects" in detected
        has_edu = "education" in detected or bool(parsed_resume.education)
        has_skills = "skills" in detected or len(parsed_resume.skills) >= 3

        checks = [
            ("contact", has_contact, 20.0),
            ("summary", has_summary, 15.0),
            ("experience/projects", has_exp_or_proj, 25.0),
            ("education", has_edu, 20.0),
            ("skills", has_skills, 20.0),
        ]
        score = sum(weight for _, present, weight in checks if present)
        missing = [label for label, present, _ in checks if not present]
        present_list = [label for label, present, _ in checks if present]

        issues = [f"Missing or unrecognized '{m}' section." for m in missing]
        strengths = [f"Contains clear standard ATS sections: {', '.join(present_list)}."] if present_list else []

        return CriterionEvaluation(
            name="resume_structure",
            score=_clamp_score(score),
            evidence=f"present={present_list}, missing={missing}",
            issues=issues,
            strengths=strengths,
        )

    @staticmethod
    def _evaluate_completeness(parsed_resume: ParsedResume) -> CriterionEvaluation:
        checks = [
            ("email", bool(parsed_resume.contact.email), 25.0),
            ("phone_or_links", bool(parsed_resume.contact.phone or parsed_resume.contact.has_links), 15.0),
            ("education_details", len(parsed_resume.education) > 0, 20.0),
            ("skills_list", len(parsed_resume.skills) >= 3, 20.0),
            ("experience_or_project_details", len(parsed_resume.experience) > 0 or len(parsed_resume.projects) > 0, 20.0),
        ]
        score = sum(w for _, ok, w in checks if ok)
        missing = [name for name, ok, _ in checks if not ok]

        issues = [f"Incomplete resume field: {m}." for m in missing]
        strengths = ["Core candidate contact and background information is complete."] if not missing else []

        return CriterionEvaluation(
            name="information_completeness",
            score=_clamp_score(score),
            evidence=f"completed_checks={5 - len(missing)}/5, missing={missing}",
            issues=issues,
            strengths=strengths,
        )

    @staticmethod
    def _evaluate_readability(parsed_resume: ParsedResume) -> CriterionEvaluation:
        wc = parsed_resume.word_count
        bc = parsed_resume.bullet_count
        lc = max(1, parsed_resume.line_count)
        issues: list[str] = []
        strengths: list[str] = []

        if 250 <= wc <= 900:
            wc_score = 45.0
            strengths.append(f"Word count ({wc}) is within the ideal 250-900 range.")
        elif 150 <= wc < 250 or 900 < wc <= 1200:
            wc_score = 30.0
            issues.append(f"Word count ({wc}) is slightly outside the ideal 250-900 range.")
        elif wc == 0:
            wc_score = 0.0
            issues.append("No readable words extracted from resume.")
        else:
            wc_score = 15.0
            issues.append(f"Word count ({wc}) is {'too brief' if wc < 150 else 'too dense'} for quick ATS/recruiter review.")

        if bc >= 6:
            bullet_score = 35.0
            strengths.append(f"Uses {bc} structured bullet points for scannability.")
        elif bc >= 3:
            bullet_score = 22.0
            issues.append(f"Only {bc} bullet points detected; consider breaking dense prose into bullets.")
        else:
            bullet_score = 8.0
            issues.append("Very few bullet points detected; dense paragraphs reduce readability.")

        avg_words_per_line = wc / lc
        if 4.0 <= avg_words_per_line <= 18.0 and wc > 0:
            density_score = 20.0
        elif wc > 0:
            density_score = 10.0
            issues.append("Line density is uneven; aim for concise, focused bullet lines.")
        else:
            density_score = 0.0

        return CriterionEvaluation(
            name="readability",
            score=_clamp_score(wc_score + bullet_score + density_score),
            evidence=f"word_count={wc}, bullet_count={bc}, line_count={parsed_resume.line_count}, avg_words_per_line={avg_words_per_line:.1f}",
            issues=issues,
            strengths=strengths,
        )

    @staticmethod
    def _evaluate_skills(
        parsed_resume: ParsedResume,
        career_level: CareerLevel,
        normalized_cv_skills: Sequence[NormalizedSkill] | None,
    ) -> CriterionEvaluation:
        expected = _CAREER_EXPECTED_SKILLS.get(career_level, 8)
        if normalized_cv_skills:
            distinct_labels = list(dict.fromkeys(s.preferred_label for s in normalized_cv_skills))
            types = {s.skill_type for s in normalized_cv_skills}
        else:
            distinct_labels = list(dict.fromkeys(parsed_resume.skills))
            types = {"extracted"} if distinct_labels else set()

        count = len(distinct_labels)
        coverage_ratio = min(1.0, count / max(1, expected))
        diversity_bonus = 15.0 if len(types) >= 2 else (5.0 if count >= 4 else 0.0)
        score = _clamp_score(coverage_ratio * 85.0 + diversity_bonus)

        issues: list[str] = []
        strengths: list[str] = []
        if count < expected:
            issues.append(
                f"Detected {count} recognized skills, below the {expected}+ benchmark for {career_level.value} level."
            )
        else:
            strengths.append(f"Strong skill coverage ({count} recognized skills) for {career_level.value} level.")

        return CriterionEvaluation(
            name="skills",
            score=score,
            evidence=f"skill_count={count}, expected_for_{career_level.value}={expected}, skill_types={sorted(types)}",
            issues=issues,
            strengths=strengths,
        )

    @staticmethod
    def _evaluate_experience(
        parsed_resume: ParsedResume,
        career_level: CareerLevel,
    ) -> CriterionEvaluation:
        exp_items = len(parsed_resume.experience)
        proj_items = len(parsed_resume.projects)
        years = parsed_resume.estimated_years_experience
        expected_years = _CAREER_EXPECTED_YEARS.get(career_level, 1.0)
        issues: list[str] = []
        strengths: list[str] = []

        if career_level in (CareerLevel.INTERN, CareerLevel.FRESHER):
            # Projects, internships, and coursework/experience lines count strongly and positively
            combined_items = exp_items + proj_items
            item_score = min(70.0, combined_items * 15.0)
            bonus = 30.0 if (years >= 0.3 or proj_items >= 2 or exp_items >= 2) else (15.0 if combined_items > 0 else 0.0)
            score = _clamp_score(item_score + bonus)
            if combined_items == 0:
                issues.append("No internships, work experience, or technical projects detected.")
            else:
                strengths.append(
                    f"Shows {proj_items} project line(s) and {exp_items} experience line(s), suitable for {career_level.value}."
                )
        else:
            years_ratio = (
                min(1.0, years / expected_years)
                if expected_years > 0
                else (1.0 if years > 0 else 0.5)
            )
            years_score = years_ratio * 60.0
            detail_score = min(40.0, (exp_items * 6.0) + (proj_items * 3.0))
            score = _clamp_score(years_score + detail_score)
            if years < expected_years:
                issues.append(
                    f"Estimated {years:.1f} years of experience is below typical {expected_years:.1f}+ years for {career_level.value}."
                )
            else:
                strengths.append(f"Estimated {years:.1f} years of experience aligns with {career_level.value} expectations.")
            if exp_items == 0:
                issues.append("No dedicated Work Experience entries detected.")

        return CriterionEvaluation(
            name="experience",
            score=score,
            evidence=f"estimated_years={years}, experience_lines={exp_items}, project_lines={proj_items}, career_level={career_level.value}",
            issues=issues,
            strengths=strengths,
        )

    @staticmethod
    def _evaluate_content_quality(parsed_resume: ParsedResume) -> CriterionEvaluation:
        text = parsed_resume.raw_text
        words_lower = set(re.findall(r"\b[a-z]+\b", text.lower()))
        action_verbs_used = sorted(words_lower.intersection(_ACTION_VERBS))
        metrics_found = _QUANTIFIED_METRIC_RE.findall(text)

        verb_score = min(45.0, len(action_verbs_used) * 9.0)
        metric_score = min(40.0, len(metrics_found) * 13.5)
        bullet_clarity = 15.0 if parsed_resume.bullet_count >= 4 else (8.0 if parsed_resume.bullet_count > 0 else 0.0)
        score = _clamp_score(verb_score + metric_score + bullet_clarity)

        issues: list[str] = []
        strengths: list[str] = []
        if len(action_verbs_used) < 3:
            issues.append("Few strong action verbs detected (e.g., built, designed, optimized, implemented).")
        else:
            strengths.append(f"Uses action-oriented phrasing ({', '.join(action_verbs_used[:5])}).")

        if len(metrics_found) == 0:
            issues.append("No quantified impact metrics (%, $, counts, latency/scale KPIs) detected.")
        else:
            strengths.append(f"Includes {len(metrics_found)} quantified metric(s) demonstrating measurable impact.")

        return CriterionEvaluation(
            name="content_quality",
            score=score,
            evidence=f"action_verbs={len(action_verbs_used)}, quantified_metrics={len(metrics_found)}, bullets={parsed_resume.bullet_count}",
            issues=issues,
            strengths=strengths,
        )


class DeepScanStrategy(ScoringStrategy):
    """Evaluates a resume against a target Job Description across 5 criteria."""

    CRITERIA = (
        "keyword_match",
        "semantic_similarity",
        "experience_match",
        "education_qualifications",
        "ats_readiness",
    )

    def __init__(self, semantic_matcher: SemanticMatcher | None = None) -> None:
        self._semantic_matcher = semantic_matcher or TfidfSemanticMatcher()

    def compute_skill_gap(
        self,
        parsed_resume: ParsedResume,
        parsed_jd: ParsedJobDescription,
        normalized_cv_skills: Sequence[NormalizedSkill] | None = None,
        normalized_jd_required: Sequence[NormalizedSkill] | None = None,
        normalized_jd_preferred: Sequence[NormalizedSkill] | None = None,
    ) -> tuple[list[str], list[str], list[str], list[str]]:
        """Return (matched_required, missing_required, matched_preferred, missing_preferred)."""
        cv_set = _normalize_skill_set(parsed_resume.skills, normalized_cv_skills)
        cv_text_lower = parsed_resume.raw_text.lower()

        req_labels = (
            list(dict.fromkeys(s.preferred_label for s in normalized_jd_required))
            if normalized_jd_required
            else list(parsed_jd.required_skills)
        )
        pref_labels = (
            list(dict.fromkeys(s.preferred_label for s in normalized_jd_preferred))
            if normalized_jd_preferred
            else list(parsed_jd.preferred_skills)
        )

        def _is_present(skill_label: str, norm_list: Sequence[NormalizedSkill] | None) -> bool:
            low = skill_label.strip().lower()
            if low in cv_set:
                return True
            if norm_list:
                for item in norm_list:
                    if item.preferred_label.strip().lower() == low:
                        for alias in item.aliases:
                            if alias.lower() in cv_set:
                                return True
            return bool(re.search(rf"(?<![A-Za-z0-9_+#.]){re.escape(low)}(?![A-Za-z0-9_+#.])", cv_text_lower))

        matched_req = [s for s in req_labels if _is_present(s, normalized_jd_required)]
        missing_req = [s for s in req_labels if s not in matched_req]

        matched_pref = [s for s in pref_labels if _is_present(s, normalized_jd_preferred)]
        missing_pref = [s for s in pref_labels if s not in matched_pref]

        return matched_req, missing_req, matched_pref, missing_pref

    def evaluate(
        self,
        parsed_resume: ParsedResume,
        career_level: CareerLevel = CareerLevel.JUNIOR,
        parsed_jd: ParsedJobDescription | None = None,
        normalized_cv_skills: Sequence[NormalizedSkill] | None = None,
        normalized_jd_required: Sequence[NormalizedSkill] | None = None,
        normalized_jd_preferred: Sequence[NormalizedSkill] | None = None,
    ) -> dict[str, CriterionEvaluation]:
        if parsed_jd is None:
            raise ValueError("DeepScanStrategy requires a ParsedJobDescription.")

        keyword_eval = self._evaluate_keyword_match(
            parsed_resume,
            parsed_jd,
            normalized_cv_skills,
            normalized_jd_required,
            normalized_jd_preferred,
        )
        semantic_eval = self._evaluate_semantic_similarity(parsed_resume, parsed_jd)
        exp_eval = self._evaluate_experience_match(parsed_resume, parsed_jd, career_level)
        edu_eval = self._evaluate_education(parsed_resume, parsed_jd)
        ats_eval = _evaluate_ats_compatibility(parsed_resume)
        ats_readiness = CriterionEvaluation(
            name="ats_readiness",
            score=ats_eval.score,
            evidence=ats_eval.evidence,
            issues=ats_eval.issues,
            strengths=ats_eval.strengths,
        )

        return {
            "keyword_match": keyword_eval,
            "semantic_similarity": semantic_eval,
            "experience_match": exp_eval,
            "education_qualifications": edu_eval,
            "ats_readiness": ats_readiness,
        }

    def _evaluate_keyword_match(
        self,
        parsed_resume: ParsedResume,
        parsed_jd: ParsedJobDescription,
        normalized_cv_skills: Sequence[NormalizedSkill] | None,
        normalized_jd_required: Sequence[NormalizedSkill] | None,
        normalized_jd_preferred: Sequence[NormalizedSkill] | None,
    ) -> CriterionEvaluation:
        matched_req, missing_req, matched_pref, missing_pref = self.compute_skill_gap(
            parsed_resume,
            parsed_jd,
            normalized_cv_skills,
            normalized_jd_required,
            normalized_jd_preferred,
        )
        total_req = len(matched_req) + len(missing_req)
        total_pref = len(matched_pref) + len(missing_pref)

        req_ratio = (len(matched_req) / total_req) if total_req > 0 else 1.0
        pref_ratio = (len(matched_pref) / total_pref) if total_pref > 0 else req_ratio

        # Domain keyword overlap as supporting signal (up to 15% when skills are sparse, or blended cleanly)
        cv_lower = parsed_resume.raw_text.lower()
        jd_keywords = parsed_jd.keywords[:20]
        kw_hits = sum(1 for kw in jd_keywords if kw.lower() in cv_lower)
        kw_ratio = (kw_hits / len(jd_keywords)) if jd_keywords else 0.0

        if total_req > 0 and total_pref > 0:
            skill_part = 0.70 * req_ratio + 0.30 * pref_ratio
            skill_score = (0.85 * skill_part + 0.15 * kw_ratio) * 100.0
        elif total_req > 0:
            skill_score = (0.85 * req_ratio + 0.15 * kw_ratio) * 100.0
        else:
            skill_score = kw_ratio * 100.0

        issues: list[str] = []
        strengths: list[str] = []
        if missing_req:
            issues.append(f"Missing required JD skills: {', '.join(missing_req[:8])}.")
        if matched_req:
            strengths.append(f"Matched {len(matched_req)}/{max(1, total_req)} required skills ({', '.join(matched_req[:6])}).")
        if missing_pref:
            issues.append(f"Missing preferred skills: {', '.join(missing_pref[:5])}.")

        return CriterionEvaluation(
            name="keyword_match",
            score=_clamp_score(skill_score),
            evidence=(
                f"required_matched={len(matched_req)}/{total_req}, "
                f"preferred_matched={len(matched_pref)}/{total_pref}, "
                f"domain_keywords={kw_hits}/{len(jd_keywords)}"
            ),
            issues=issues,
            strengths=strengths,
        )

    def _evaluate_semantic_similarity(
        self,
        parsed_resume: ParsedResume,
        parsed_jd: ParsedJobDescription,
    ) -> CriterionEvaluation:
        raw_sim = self._semantic_matcher.compute_similarity(parsed_resume.raw_text, parsed_jd.raw_text)
        # TF-IDF cosine similarity between CV and JD typically falls in 10..65% for strong matches;
        # map transparently while keeping monotonicity and bounded 0..100.
        issues: list[str] = []
        strengths: list[str] = []
        if raw_sim < 20.0:
            issues.append("Low textual/contextual alignment between resume phrasing and job description.")
        elif raw_sim >= 40.0:
            strengths.append(f"Strong semantic alignment ({raw_sim:.1f}%) with job description context.")

        return CriterionEvaluation(
            name="semantic_similarity",
            score=_clamp_score(raw_sim),
            evidence=f"tfidf_cosine_similarity={raw_sim:.2f}%",
            issues=issues,
            strengths=strengths,
        )

    @staticmethod
    def _evaluate_experience_match(
        parsed_resume: ParsedResume,
        parsed_jd: ParsedJobDescription,
        career_level: CareerLevel,
    ) -> CriterionEvaluation:
        cv_years = parsed_resume.estimated_years_experience
        req_years = parsed_jd.experience_years_required
        has_exp_or_proj = len(parsed_resume.experience) > 0 or len(parsed_resume.projects) > 0
        issues: list[str] = []
        strengths: list[str] = []

        # Never assume Senior requires management; evaluate IC technical years and delivery evidence fairly.
        if req_years is not None and req_years > 0:
            ratio = min(1.0, cv_years / req_years)
            base_score = ratio * 80.0
            relevance_bonus = 20.0 if len(parsed_resume.experience) >= 2 else (10.0 if has_exp_or_proj else 0.0)
            score = _clamp_score(base_score + relevance_bonus)
            if cv_years < req_years:
                issues.append(
                    f"Resume shows ~{cv_years:.1f} years vs {req_years:.1f}+ years requested in the JD."
                )
            else:
                strengths.append(f"Meets JD experience requirement (~{cv_years:.1f} yrs vs {req_years:.1f}+ yrs).")
        else:
            expected = _CAREER_EXPECTED_YEARS.get(career_level, 0.0)
            if career_level in (CareerLevel.INTERN, CareerLevel.FRESHER):
                item_count = len(parsed_resume.experience) + len(parsed_resume.projects)
                score = _clamp_score(min(100.0, 40.0 + item_count * 15.0))
                if item_count == 0:
                    issues.append("No relevant project or internship experience detected for entry-level JD.")
                else:
                    strengths.append("Includes relevant projects/internships aligned with entry-level expectations.")
            else:
                ratio = min(1.0, cv_years / max(1.0, expected))
                score = _clamp_score(ratio * 75.0 + (25.0 if has_exp_or_proj else 0.0))
                if cv_years < expected:
                    issues.append(f"Estimated {cv_years:.1f} years is below {expected:.1f}+ years typical for {career_level.value}.")
                else:
                    strengths.append(f"Experience (~{cv_years:.1f} yrs) aligns with {career_level.value} role.")

        return CriterionEvaluation(
            name="experience_match",
            score=score,
            evidence=f"cv_years={cv_years:.1f}, jd_required_years={req_years}, career_level={career_level.value}, exp_lines={len(parsed_resume.experience)}, proj_lines={len(parsed_resume.projects)}",
            issues=issues,
            strengths=strengths,
        )

    @staticmethod
    def _evaluate_education(
        parsed_resume: ParsedResume,
        parsed_jd: ParsedJobDescription,
    ) -> CriterionEvaluation:
        edu_text = " ".join(parsed_resume.education)
        cert_text = " ".join(parsed_resume.certifications)
        combined_cv_edu = f"{edu_text} {cert_text}".strip()
        has_cv_edu = bool(parsed_resume.education) or bool(_DEGREE_RE.search(parsed_resume.raw_text))
        has_certs = len(parsed_resume.certifications) > 0

        issues: list[str] = []
        strengths: list[str] = []

        if not parsed_jd.education_requirements:
            score = 85.0 if has_cv_edu else 55.0
            if has_certs:
                score = min(100.0, score + 15.0)
                strengths.append("Includes relevant certifications alongside academic background.")
            if not has_cv_edu:
                issues.append("No formal education section detected.")
            return CriterionEvaluation(
                name="education_qualifications",
                score=_clamp_score(score),
                evidence=f"jd_explicit_edu_reqs=0, cv_education_lines={len(parsed_resume.education)}, certifications={len(parsed_resume.certifications)}",
                issues=issues,
                strengths=strengths,
            )

        jd_edu_tokens = set(_DEGREE_RE.findall(" ".join(parsed_jd.education_requirements).lower()))
        cv_edu_tokens = set(_DEGREE_RE.findall(f"{combined_cv_edu} {parsed_resume.raw_text}".lower()))

        if jd_edu_tokens:
            overlap = len(jd_edu_tokens.intersection(cv_edu_tokens)) / len(jd_edu_tokens)
            score = 40.0 * (1.0 if has_cv_edu else 0.0) + 50.0 * overlap + (10.0 if has_certs else 0.0)
        else:
            score = (80.0 if has_cv_edu else 30.0) + (20.0 if has_certs else 0.0)

        if score >= 75.0:
            strengths.append("Education and qualifications align well with JD requirements.")
        else:
            issues.append("Education/certification details may not clearly reflect all JD qualification keywords.")

        return CriterionEvaluation(
            name="education_qualifications",
            score=_clamp_score(score),
            evidence=f"jd_edu_tokens={sorted(jd_edu_tokens)}, cv_edu_tokens={sorted(cv_edu_tokens)}, certifications={len(parsed_resume.certifications)}",
            issues=issues,
            strengths=strengths,
        )
