import io
import re
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

import docx
import pypdf
from pypdf.errors import FileNotDecryptedError, PdfReadError

from app.config.settings import Settings, get_settings
from app.core.errors import FileParsingError
from app.core.security import sanitize_untrusted_text
from app.modules.open_data.offline_fixture import get_all_offline_skills
from app.modules.parsing.schemas import ContactInfo, ParsedJobDescription, ParsedResume

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
ALLOWED_MIME_TYPES: dict[str, set[str]] = {
    ".pdf": {"application/pdf", "application/x-pdf"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
    },
}

SCANNED_PDF_WARNING = (
    "Scanned or image-only PDF detected; OCR is unavailable in the current configuration, "
    "so text extraction may be incomplete."
)

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?:\+\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)[\s.-]?|\d{2,4}[\s.-])\d{3,4}[\s.-]\d{3,4}\b|\+\d{8,15}\b")
_YEAR_RANGE_ONLY_RE = re.compile(r"^\s*(19|20)\d{2}\s*[-–—]\s*(19|20)\d{2}\s*$")
_LINKEDIN_RE = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_.-]+/?", re.IGNORECASE)
_GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_.-]+/?", re.IGNORECASE)

_BULLET_RE = re.compile(r"^\s*(?:[-*•▪◦‣–—]|\d+[.)])\s+\S")

_SECTION_HEADING_PATTERNS: dict[str, tuple[str, ...]] = {
    "summary": (
        "summary",
        "professional summary",
        "executive summary",
        "career summary",
        "profile",
        "objective",
        "career objective",
        "about me",
        "overview",
    ),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "employment history",
        "work history",
        "career history",
        "internships",
        "internship experience",
        "relevant experience",
    ),
    "education": (
        "education",
        "academic background",
        "academic qualifications",
        "educational background",
        "qualifications",
    ),
    "skills": (
        "skills",
        "technical skills",
        "core skills",
        "key skills",
        "core competencies",
        "competencies",
        "technologies",
        "tech stack",
        "tools & technologies",
        "programming languages",
    ),
    "projects": (
        "projects",
        "key projects",
        "personal projects",
        "academic projects",
        "selected projects",
        "notable projects",
    ),
    "certifications": (
        "certifications",
        "certificates",
        "licenses & certifications",
        "licenses and certifications",
        "professional certifications",
        "courses & certifications",
    ),
    "achievements": (
        "achievements",
        "awards",
        "honors",
        "honours",
        "honors & awards",
        "accomplishments",
        "awards & achievements",
    ),
}

_HEADING_LOOKUP: dict[str, str] = {
    alias: canonical
    for canonical, aliases in _SECTION_HEADING_PATTERNS.items()
    for alias in aliases
}

_MONTH_MAP: dict[str, int] = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

_DATE_RANGE_RE = re.compile(
    r"(?:(?P<sm>[A-Za-z]{3,9})\s+|(?P<sm_num>\d{1,2})/)?(?P<sy>(?:19|20)\d{2})"
    r"\s*(?:-|–|—|to)\s*"
    r"(?:(?P<present>present|current|now|ongoing)|(?:(?P<em>[A-Za-z]{3,9})\s+|(?P<em_num>\d{1,2})/)?(?P<ey>(?:19|20)\d{2}))",
    re.IGNORECASE,
)

_JD_YEARS_RE = re.compile(
    r"\b(?P<min_y>\d+(?:\.\d+)?)\s*(?:\+|(?:-|–|to)\s*\d+(?:\.\d+)?)?\s*\+?\s*years?"
    r"(?:\s+of)?(?:\s+(?:relevant|professional|work|industry|hands-on|software))*\s*(?:experience)?\b",
    re.IGNORECASE,
)

_EDU_KEYWORDS_RE = re.compile(
    r"\b(?:bachelor(?:'s)?|master(?:'s)?|ph\.?d\.?|doctorate|b\.?s\.?c?|m\.?s\.?c?|b\.?tech|m\.?tech|"
    r"associate degree|computer science|software engineering|information technology|data science|"
    r"engineering degree|university degree|equivalent experience)\b",
    re.IGNORECASE,
)

_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have", "in", "is",
        "it", "its", "of", "on", "or", "that", "the", "this", "to", "was", "were", "will", "with",
        "you", "your", "our", "we", "they", "their", "them", "who", "what", "which", "using", "work",
        "working", "team", "role", "position", "company", "candidate", "ability", "strong", "good",
        "plus", "preferred", "required", "requirements", "responsibilities", "qualifications", "must",
        "should", "years", "year", "experience", "skills", "knowledge", "including", "such", "well",
        "across", "within", "about", "into", "more", "other", "also", "both", "all", "any", "etc",
    }
)


def _build_skill_patterns() -> list[tuple[str, re.Pattern[str], bool]]:
    """Build deterministic regex matchers for curated technical and soft skills."""
    patterns: list[tuple[str, re.Pattern[str], bool]] = []
    # Ambiguous lowercase words like "go" or "node" require case-sensitive or stricter matching
    case_sensitive_aliases = {"go", "r"}
    skip_ambiguous = {"node"}

    for rec in get_all_offline_skills():
        aliases = [rec.preferred_label, *rec.aliases]
        for alias in aliases:
            alias_clean = alias.strip()
            alias_low = alias_clean.lower()
            if not alias_clean or alias_low in skip_ambiguous:
                continue
            escaped = re.escape(alias_clean)
            if alias_low in case_sensitive_aliases:
                # Match capitalized "Go" only as standalone token in technical context
                pattern = re.compile(
                    rf"(?<![A-Za-z0-9_+#.]){re.escape(alias_clean.capitalize())}(?![A-Za-z0-9_+#]|\.[A-Za-z0-9])"
                )
                patterns.append((rec.preferred_label, pattern, True))
            else:
                pattern = re.compile(
                    rf"(?<![A-Za-z0-9_+#.]){escaped}(?![A-Za-z0-9_+#]|\.[A-Za-z0-9])",
                    re.IGNORECASE,
                )
                patterns.append((rec.preferred_label, pattern, False))

    # Extra common language/tech tokens that map cleanly
    patterns.append(("Go", re.compile(r"(?<![A-Za-z0-9_+#.])Go(?![A-Za-z0-9_+#]|\.[A-Za-z0-9])"), True))
    return patterns


_SKILL_PATTERNS = _build_skill_patterns()


def extract_skills_from_text(text: str) -> list[str]:
    """Extract canonical skill labels present in text using curated lexicon matching."""
    if not text.strip():
        return []
    found: list[str] = []
    seen: set[str] = set()
    for canonical, pattern, _ in _SKILL_PATTERNS:
        if canonical in seen:
            continue
        if pattern.search(text):
            seen.add(canonical)
            found.append(canonical)
    return found


def _extract_contact_info(text: str) -> ContactInfo:
    email_match = _EMAIL_RE.search(text)
    email = email_match.group(0) if email_match else None

    phone: str | None = None
    for candidate in _PHONE_RE.finditer(text):
        raw_phone = candidate.group(0).strip()
        if _YEAR_RANGE_ONLY_RE.match(raw_phone):
            continue
        digits = sum(ch.isdigit() for ch in raw_phone)
        if 8 <= digits <= 15:
            phone = raw_phone
            break

    linkedin_match = _LINKEDIN_RE.search(text)
    linkedin_url = linkedin_match.group(0) if linkedin_match else None

    github_match = _GITHUB_RE.search(text)
    github_url = github_match.group(0) if github_match else None

    return ContactInfo(
        email=email,
        phone=phone,
        linkedin_url=linkedin_url,
        github_url=github_url,
    )


def _classify_heading(line: str) -> str | None:
    cleaned = re.sub(r"^#+\s*", "", line.strip())
    cleaned = re.sub(r"[:\-–—]+$", "", cleaned).strip().lower()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned or len(cleaned) > 45:
        return None
    return _HEADING_LOOKUP.get(cleaned)


def _split_sections(lines: list[str]) -> tuple[dict[str, list[str]], list[str]]:
    sections: dict[str, list[str]] = {
        "summary": [],
        "education": [],
        "experience": [],
        "skills": [],
        "projects": [],
        "certifications": [],
        "achievements": [],
    }
    sections_detected: list[str] = []
    current_section: str | None = None

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        heading = _classify_heading(line)
        if heading is not None:
            current_section = heading
            if heading not in sections_detected:
                sections_detected.append(heading)
            continue
        if current_section is not None:
            sections[current_section].append(line)

    return sections, sections_detected


def _parse_month(name: str | None, num: str | None, default_month: int) -> int:
    if name:
        m = _MONTH_MAP.get(name.strip().lower())
        if m:
            return m
    if num:
        try:
            val = int(num)
            if 1 <= val <= 12:
                return val
        except ValueError:
            pass
    return default_month


def _estimate_years_from_lines(lines: Iterable[str]) -> float:
    now = datetime.now(UTC)
    now_ym = now.year * 12 + now.month
    intervals: list[tuple[int, int]] = []

    for line in lines:
        for match in _DATE_RANGE_RE.finditer(line):
            sy = int(match.group("sy"))
            sm = _parse_month(match.group("sm"), match.group("sm_num"), 1)
            start_ym = sy * 12 + sm

            if match.group("present"):
                end_ym = now_ym
            else:
                ey = int(match.group("ey"))
                em = _parse_month(match.group("em"), match.group("em_num"), 12)
                end_ym = ey * 12 + em

            if start_ym <= end_ym <= now_ym + 12 and (end_ym - start_ym) <= 600:
                intervals.append((start_ym, max(start_ym + 1, end_ym)))

    if not intervals:
        return 0.0

    intervals.sort()
    merged: list[tuple[int, int]] = [intervals[0]]
    for start, end in intervals[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))

    total_months = sum(end - start for start, end in merged)
    return round(total_months / 12.0, 1)


class ResumeParserService:
    """Validates and extracts structured information from PDF and DOCX resumes."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def validate_upload(
        self,
        content: bytes,
        filename: str,
        content_type: str | None = None,
    ) -> str:
        """Validate extension, size, MIME type, and file magic bytes; return normalized extension."""
        if not content:
            raise FileParsingError("Uploaded file is empty.")

        if len(content) > self._settings.MAX_UPLOAD_SIZE:
            raise FileParsingError(
                f"File size ({len(content)} bytes) exceeds maximum allowed limit of "
                f"{self._settings.MAX_UPLOAD_SIZE} bytes."
            )

        ext = Path(filename or "").suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise FileParsingError(
                f"Unsupported file extension '{ext or 'unknown'}'. Only .pdf and .docx files are allowed."
            )

        if content_type:
            normalized_mime = content_type.split(";")[0].strip().lower()
            allowed_mimes = ALLOWED_MIME_TYPES[ext]
            if normalized_mime and normalized_mime not in allowed_mimes:
                raise FileParsingError(
                    f"Unsupported MIME type '{normalized_mime}' for '{ext}' upload."
                )

        if ext == ".pdf":
            if not (content.lstrip().startswith(b"%PDF") or b"%PDF" in content[:1024]):
                raise FileParsingError("Invalid PDF file signature (missing %PDF magic bytes).")
        elif ext == ".docx" and not content.startswith(b"PK\x03\x04"):
            raise FileParsingError("Invalid DOCX file signature (missing PK zip magic bytes).")

        return ext

    def _extract_pdf_text(self, content: bytes) -> tuple[str, bool, list[str]]:
        warnings: list[str] = []
        try:
            reader = pypdf.PdfReader(io.BytesIO(content))
            if reader.is_encrypted:
                raise FileParsingError("Password-protected PDF files are not supported.")

            page_texts: list[str] = []
            for page in reader.pages:
                text = page.extract_text() or ""
                if text.strip():
                    page_texts.append(text)
            combined = "\n".join(page_texts)
        except FileParsingError:
            raise
        except FileNotDecryptedError as exc:
            raise FileParsingError("Password-protected PDF files are not supported.") from exc
        except (PdfReadError, Exception) as exc:
            raise FileParsingError("Failed to read PDF file. The file may be corrupted or malformed.") from exc

        non_ws_count = len(re.sub(r"\s+", "", combined))
        is_scanned = non_ws_count < 30
        if is_scanned:
            warnings.append(SCANNED_PDF_WARNING)

        return combined, is_scanned, warnings

    def _extract_docx_text(self, content: bytes) -> tuple[str, bool, list[str]]:
        warnings: list[str] = []
        try:
            document = docx.Document(io.BytesIO(content))
            chunks: list[str] = []
            for paragraph in document.paragraphs:
                if paragraph.text and paragraph.text.strip():
                    chunks.append(paragraph.text.strip())

            for table in document.tables:
                for row in table.rows:
                    seen_cells: list[str] = []
                    for cell in row.cells:
                        cell_text = cell.text.strip()
                        if cell_text and cell_text not in seen_cells:
                            seen_cells.append(cell_text)
                    if seen_cells:
                        chunks.append(" | ".join(seen_cells))

            combined = "\n".join(chunks)
        except Exception as exc:
            raise FileParsingError("Failed to read DOCX file. The file may be corrupted or malformed.") from exc

        if len(re.sub(r"\s+", "", combined)) < 10:
            warnings.append("DOCX file contains very little extractable text.")

        return combined, False, warnings

    def parse_bytes(
        self,
        content: bytes,
        filename: str,
        content_type: str | None = None,
    ) -> ParsedResume:
        """Validate, extract, sanitize, and structure a resume file from bytes."""
        ext = self.validate_upload(content, filename, content_type)
        if ext == ".pdf":
            raw_extracted, is_scanned, warnings = self._extract_pdf_text(content)
        else:
            raw_extracted, is_scanned, warnings = self._extract_docx_text(content)

        return self.parse_text(
            raw_extracted,
            is_scanned_suspect=is_scanned,
            initial_warnings=warnings,
        )

    def parse_file(
        self,
        file_path: str | Path,
        content_type: str | None = None,
    ) -> ParsedResume:
        """Read a resume from disk and parse it."""
        path = Path(file_path)
        if not path.is_file():
            raise FileParsingError(f"Resume file not found: {path.name}")
        return self.parse_bytes(path.read_bytes(), path.name, content_type=content_type)

    def parse(
        self,
        content: bytes | str,
        filename: str = "resume.pdf",
        content_type: str | None = None,
    ) -> ParsedResume:
        """Convenience dispatcher supporting both file bytes and raw text."""
        if isinstance(content, str):
            return self.parse_text(content)
        return self.parse_bytes(content, filename=filename, content_type=content_type)

    def parse_text(
        self,
        raw_text: str,
        is_scanned_suspect: bool = False,
        initial_warnings: list[str] | None = None,
    ) -> ParsedResume:
        """Sanitize and structure already-extracted resume text without fabricating missing fields."""
        cleaned_text, injection_flags = sanitize_untrusted_text(raw_text or "")
        warnings = list(initial_warnings or [])

        if injection_flags:
            warnings.append(
                "Potential prompt-injection pattern detected in resume text; directives were ignored."
            )

        lines = [line.rstrip() for line in cleaned_text.splitlines() if line.strip()]
        sections, sections_detected = _split_sections(lines)
        contact = _extract_contact_info(cleaned_text)

        skills = extract_skills_from_text(cleaned_text)
        word_count = len(re.findall(r"\b\w+\b", cleaned_text))
        bullet_count = sum(1 for line in lines if _BULLET_RE.match(line))
        line_count = len(lines)

        exp_lines = sections["experience"]
        if exp_lines:
            estimated_years = _estimate_years_from_lines(exp_lines)
        else:
            non_edu_lines = [line for line in lines if line not in sections["education"]]
            estimated_years = _estimate_years_from_lines(non_edu_lines)

        return ParsedResume(
            contact=contact,
            summary=" ".join(sections["summary"]).strip(),
            education=sections["education"],
            experience=sections["experience"],
            skills=skills,
            projects=sections["projects"],
            certifications=sections["certifications"],
            achievements=sections["achievements"],
            sections_detected=sections_detected,
            word_count=word_count,
            bullet_count=bullet_count,
            line_count=line_count,
            estimated_years_experience=estimated_years,
            parse_warnings=warnings,
            prompt_injection_flags=injection_flags,
            is_scanned_suspect=is_scanned_suspect,
            raw_text=cleaned_text,
        )


class JobDescriptionParser:
    """Sanitizes and extracts structured requirements from a job description."""

    _REQUIRED_HEADING_RE = re.compile(
        r"^(?:#+\s*)?(?:required|must[\s-]have|minimum\s+qualifications?|requirements?|what\s+you\s+bring|qualifications?)\s*:?$",
        re.IGNORECASE,
    )
    _PREFERRED_HEADING_RE = re.compile(
        r"^(?:#+\s*)?(?:preferred|nice[\s-]to[\s-]have|bonus|desired|good[\s-]to[\s-]have|preferred\s+qualifications?)\s*:?$",
        re.IGNORECASE,
    )
    _RESP_HEADING_RE = re.compile(
        r"^(?:#+\s*)?(?:responsibilities|what\s+you(?:'ll|\s+will)\s+do|role\s+overview|duties|key\s+responsibilities)\s*:?$",
        re.IGNORECASE,
    )

    def parse(self, raw_text: str, title: str = "") -> ParsedJobDescription:
        cleaned_text, flags_text = sanitize_untrusted_text(raw_text or "")
        cleaned_title, flags_title = sanitize_untrusted_text(title or "")
        all_flags = list(dict.fromkeys([*flags_text, *flags_title]))

        lines = [line.strip() for line in cleaned_text.splitlines() if line.strip()]
        required_lines: list[str] = []
        preferred_lines: list[str] = []
        responsibility_lines: list[str] = []
        education_reqs: list[str] = []

        mode = "general"
        for line in lines:
            heading_candidate = re.sub(r"[:\-–—]+$", "", line).strip()
            if self._REQUIRED_HEADING_RE.match(line) or self._REQUIRED_HEADING_RE.match(heading_candidate):
                mode = "required"
                continue
            if self._PREFERRED_HEADING_RE.match(line) or self._PREFERRED_HEADING_RE.match(heading_candidate):
                mode = "preferred"
                continue
            if self._RESP_HEADING_RE.match(line) or self._RESP_HEADING_RE.match(heading_candidate):
                mode = "responsibilities"
                continue

            if mode == "required":
                required_lines.append(line)
            elif mode == "preferred":
                preferred_lines.append(line)
            elif mode == "responsibilities":
                responsibility_lines.append(line)

            if _EDU_KEYWORDS_RE.search(line):
                education_reqs.append(line)

        all_skills = extract_skills_from_text(cleaned_text)

        if required_lines or preferred_lines:
            req_skills = extract_skills_from_text("\n".join(required_lines))
            pref_skills = extract_skills_from_text("\n".join(preferred_lines))
            # Include any remaining skills extracted outside labeled blocks in required if req_skills empty
            if not req_skills:
                pref_set = set(pref_skills)
                req_skills = [s for s in all_skills if s not in pref_set]
        else:
            req_skills = list(all_skills)
            pref_skills = []

        # Deduplicate preferred skills already in required
        req_set = set(req_skills)
        pref_skills = [s for s in pref_skills if s not in req_set]

        # Ensure all_skills is ordered union of req + pref + any remaining
        union_skills = list(dict.fromkeys([*req_skills, *pref_skills, *all_skills]))

        years_found: list[float] = []
        for match in _JD_YEARS_RE.finditer(cleaned_text):
            try:
                val = float(match.group("min_y"))
                if 0.0 <= val <= 30.0:
                    years_found.append(val)
            except (TypeError, ValueError):
                continue
        experience_years_required = min(years_found) if years_found else None

        keywords = self._extract_keywords(cleaned_text, union_skills)

        return ParsedJobDescription(
            title=cleaned_title,
            required_skills=req_skills,
            preferred_skills=pref_skills,
            all_skills=union_skills,
            experience_years_required=experience_years_required,
            education_requirements=list(dict.fromkeys(education_reqs)),
            responsibilities=responsibility_lines,
            keywords=keywords,
            prompt_injection_flags=all_flags,
            raw_text=cleaned_text,
        )

    @staticmethod
    def _extract_keywords(text: str, extracted_skills: list[str], max_keywords: int = 25) -> list[str]:
        tokens = re.findall(r"\b[A-Za-z][A-Za-z0-9.+#/-]{2,}\b", text.lower())
        counts: dict[str, int] = {}
        for tok in tokens:
            cleaned = tok.strip(".,;:!?()[]{}")
            if len(cleaned) < 3 or cleaned in _STOPWORDS:
                continue
            counts[cleaned] = counts.get(cleaned, 0) + 1

        ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        keywords: list[str] = list(extracted_skills)
        seen = {k.lower() for k in keywords}
        for word, _ in ranked:
            if word not in seen:
                seen.add(word)
                keywords.append(word)
            if len(keywords) >= max_keywords:
                break
        return keywords
