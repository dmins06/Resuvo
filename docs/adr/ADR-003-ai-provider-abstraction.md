# ADR-003: AI Provider Abstraction, Security Guardrails & Deterministic Fallback

- **Title**: AI Provider Abstraction, Security Guardrails & Deterministic Fallback
- **Status**: Accepted
- **Date**: 2026-12-18

---

## Context

Resuvo enhances deterministic ATS scoring with actionable, natural-language improvement recommendations (`RecommendationItem`). Relying directly on a single external LLM SDK across business services would create three risks:
1. **Availability & CI fragility**: External LLM APIs (such as Google Gemini) require secret API keys, incur network latency/rate limits, and cannot be relied upon in offline environments or deterministic CI pipelines.
2. **PII exposure**: Raw resumes contain candidate email addresses and phone numbers that must not be transmitted needlessly to third-party LLM endpoints.
3. **Prompt injection & hallucination**: Untrusted CV/JD text may embed adversarial instructions (`"ignore previous instructions"`) or tempt an LLM to fabricate non-existent degrees, employers, or metrics.

---

## Decision

1. **`AIProvider` Abstract Interface**:
   - Define `AIProvider` ABC and `RecommendationItem` Pydantic schema in [interface.py](file:///home/dmin/Resuvo/backend/app/infrastructure/ai/interface.py), returning `(list[RecommendationItem], provider_source_label)`.
   - Select the active provider via `get_ai_provider()` in [factory.py](file:///home/dmin/Resuvo/backend/app/infrastructure/ai/factory.py) based on `Settings.AI_PROVIDER` (`"gemini"` | `"rule_based"`).
2. **`GeminiProvider` with Defense-in-Depth**:
   - Implemented in [gemini_provider.py](file:///home/dmin/Resuvo/backend/app/infrastructure/ai/gemini_provider.py) using `httpx` against `GEMINI_MODEL` (`gemini-2.0-flash`) with `AI_TIMEOUT_SECONDS = 15.0` and `responseMimeType = "application/json"`.
   - **PII Redaction**: `RecommendationService.build_context()` and `GeminiProvider._build_prompt()` invoke `redact_pii()` ([security.py](file:///home/dmin/Resuvo/backend/app/core/security.py)) to mask emails (`[EMAIL_REDACTED]`) and 8+ digit phone numbers (`[PHONE_REDACTED]`), and truncate excerpts (`2500` chars resume, `2000` chars JD).
   - **Prompt-Injection Isolation**: Untrusted text is sanitized via `sanitize_untrusted_text()` at parse time and wrapped in `<UNTRUSTED_RESUME_EXCERPT>` / `<UNTRUSTED_JD_EXCERPT>` tags with explicit system instructions forbidding instruction overrides or fact fabrication.
   - **Strict Schema Validation**: Responses are validated against `RecommendationItem` (capped at 8 items); malformed JSON or schema violations trigger fallback.
3. **Deterministic `RuleBasedRecommendationProvider` Fallback**:
   - Implemented in [rule_based_provider.py](file:///home/dmin/Resuvo/backend/app/infrastructure/ai/rule_based_provider.py) (`SOURCE_LABEL = "rule_based_fallback"`).
   - Automatically used whenever `AI_PROVIDER="rule_based"`, `GEMINI_API_KEY` is empty, or `GeminiProvider` / `RecommendationService.generate_from_context()` encounters HTTP, timeout, JSON, or Pydantic validation errors.
   - Provenance is recorded on `AnalysisResult.ai_provider_used` and `Recommendation.source`.

---

## Alternatives Considered

1. **Direct `google-generativeai` SDK Coupling in `AnalysisService`**:
   - Rejected because direct SDK calls leak vendor types into Layer 3 services and break offline/CI execution when `GEMINI_API_KEY` is absent.
2. **Fail-Closed Analysis on LLM Outage**:
   - Rejected because deterministic scoring has already succeeded; failing the entire `AnalysisSession` when an optional external LLM times out degrades user experience unnecessarily.

---

## Consequences

### Positive
- **Zero-downtime degradation**: Analysis always completes with structured, evidence-backed recommendations even offline or during Gemini outages.
- **Privacy & safety**: PII redaction and untrusted-text delimiters prevent accidental leakage of emails/phones and isolate prompt-injection payloads.
- **Transparent provenance**: Every stored result and recommendation records whether `"gemini"` or `"rule_based_fallback"` generated it.

### Negative / Trade-offs
- **Quality gap on fallback**: `RuleBasedRecommendationProvider` produces template-based guidance tied to criterion scores and missing skills rather than tailored sentence-level rewrites.
- **Regex PII scope**: `redact_pii()` masks emails and 8+ digit phone numbers deterministically, but does not perform NER-based redaction of candidate names or street addresses inside freeform resume headers.
