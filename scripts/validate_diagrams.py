"""Validate all 13 Resuvo Mermaid diagrams for existence, directives, markers, syntax balance, and naming."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DIAGRAMS_DIR = ROOT_DIR / "docs" / "diagrams"

EXPECTED_DIAGRAMS = [
    "01-bfd.mmd",
    "02-context.mmd",
    "03-dfd-level-0.mmd",
    "04-dfd-level-1.mmd",
    "05-use-case.mmd",
    "06-activity.mmd",
    "07-sequence.mmd",
    "08-class.mmd",
    "09-state-machine.mmd",
    "10-erd.mmd",
    "11-architecture.mmd",
    "12-component.mmd",
    "13-deployment.mmd",
]

VALID_DIRECTIVES = (
    "flowchart TD",
    "flowchart LR",
    "sequenceDiagram",
    "classDiagram",
    "stateDiagram-v2",
    "erDiagram",
)

FORBIDDEN_TERMS = ("atsify", "mimeme")
REQUIRED_MARKER = "Proposed Implementation Model"

# Matches erDiagram relationship lines like: users ||--o{ resumes : "owns"
_ER_REL_RE = re.compile(r"^\s*[A-Za-z0-9_]+\s+[|}{o.]+--[|}{o.]+\s+[A-Za-z0-9_]+")


def _strip_comments(lines: list[str]) -> list[str]:
    """Return non-empty lines excluding Mermaid %% comments."""
    cleaned: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("%%"):
            continue
        cleaned.append(line)
    return cleaned


def _check_balanced_quotes_and_brackets(directive: str, body_lines: list[str]) -> list[str]:
    """Check balanced quotes, brackets/braces, and block keywords."""
    errors: list[str] = []
    pairs = {"(": ")", "[": "]", "{": "}"}
    closing = {")": "(", "]": "[", "}": "{"}
    stack: list[tuple[str, int]] = []

    in_er_entity = False
    block_depth = 0
    in_note_block = False

    for idx, raw_line in enumerate(body_lines, start=1):
        stripped = raw_line.strip()

        # Check double quotes balance on each line
        quote_count = stripped.count('"')
        if quote_count % 2 != 0:
            errors.append(f"Line {idx}: unbalanced double quotes in `{stripped}`")

        # Handle erDiagram entity blocks and relationship cardinality symbols separately
        if directive == "erDiagram":
            if _ER_REL_RE.match(stripped):
                continue
            if re.match(r"^[A-Za-z0-9_]+\s*\{$", stripped):
                if in_er_entity:
                    errors.append(f"Line {idx}: nested erDiagram entity block `{stripped}`")
                in_er_entity = True
                continue
            if stripped == "}":
                if not in_er_entity:
                    errors.append(f"Line {idx}: unexpected `}}` outside erDiagram entity block")
                in_er_entity = False
                continue

        # Track block keywords (subgraph/alt/loop/opt/par/note ... end)
        if directive in ("flowchart TD", "flowchart LR"):
            if re.match(r"^subgraph\b", stripped):
                block_depth += 1
            elif stripped == "end":
                block_depth -= 1
                if block_depth < 0:
                    errors.append(f"Line {idx}: unexpected `end` without matching `subgraph`")
        elif directive == "sequenceDiagram":
            if re.match(r"^(alt|loop|opt|par|critical|break)\b", stripped):
                block_depth += 1
            elif stripped == "end":
                block_depth -= 1
                if block_depth < 0:
                    errors.append(f"Line {idx}: unexpected `end` without matching sequence block")
        elif directive == "stateDiagram-v2":
            if re.match(r"^note\s+(left|right)\s+of\b", stripped) and ":" not in stripped:
                in_note_block = True
            elif stripped == "end note":
                if not in_note_block:
                    errors.append(f"Line {idx}: unexpected `end note` without matching `note`")
                in_note_block = False

        # Scan characters for balanced (), [], {} (ignoring quote-enclosed strings if desired,
        # while still checking brackets outside quotes and verifying quotes didn't hide unclosed structural tokens)
        in_quotes = False
        for ch in stripped:
            if ch == '"':
                in_quotes = not in_quotes
                continue
            if in_quotes:
                continue
            if ch in pairs:
                stack.append((ch, idx))
            elif ch in closing:
                expected_open = closing[ch]
                if not stack or stack[-1][0] != expected_open:
                    errors.append(f"Line {idx}: unmatched closing `{ch}` in `{stripped}`")
                else:
                    stack.pop()

    for open_ch, line_no in stack:
        errors.append(f"Line {line_no}: unclosed `{open_ch}`")

    if in_er_entity:
        errors.append("Unclosed erDiagram entity block missing `}`")
    if block_depth != 0:
        errors.append(f"Unbalanced block nesting (remaining depth={block_depth})")
    if in_note_block:
        errors.append("Unclosed stateDiagram-v2 `note` block missing `end note`")

    return errors


def validate_diagram(path: Path) -> list[str]:
    """Validate a single Mermaid diagram file and return a list of error strings."""
    errors: list[str] = []
    if not path.exists():
        return [f"Missing diagram file: {path}"]

    content = path.read_text(encoding="utf-8")
    lines = content.splitlines()

    if REQUIRED_MARKER not in content:
        errors.append(f"Missing required header marker `{REQUIRED_MARKER}`")

    lower_content = content.lower()
    for term in FORBIDDEN_TERMS:
        if term in lower_content:
            errors.append(f"Forbidden legacy name `{term}` found")

    code_lines = _strip_comments(lines)
    if not code_lines:
        errors.append("Diagram contains no Mermaid statements")
        return errors

    first_directive = code_lines[0].strip()
    if first_directive not in VALID_DIRECTIVES:
        errors.append(
            f"Invalid Mermaid directive `{first_directive}`; expected one of {VALID_DIRECTIVES}"
        )
        return errors

    errors.extend(_check_balanced_quotes_and_brackets(first_directive, code_lines[1:]))

    # Domain-specific checks
    if path.name == "09-state-machine.mmd":
        required_transitions = [
            "PENDING --> PROCESSING",
            "PENDING --> FAILED",
            "PROCESSING --> COMPLETED",
            "PROCESSING --> FAILED",
        ]
        for transition in required_transitions:
            if transition not in content:
                errors.append(f"State machine missing required transition `{transition}`")

    if path.name == "10-erd.mmd":
        expected_tables = [
            "users",
            "resumes",
            "resume_versions",
            "job_descriptions",
            "scoring_profiles",
            "scoring_weights",
            "analysis_sessions",
            "analysis_results",
            "recommendations",
            "skills",
            "occupations",
            "occupation_skills",
            "data_sources",
        ]
        for table in expected_tables:
            if not re.search(rf"^\s*{re.escape(table)}\s*\{{", content, re.MULTILINE):
                errors.append(f"ERD missing entity definition for table `{table}`")

    return errors


def main() -> int:
    if not DIAGRAMS_DIR.exists():
        print(f"[FAIL] Diagrams directory not found: {DIAGRAMS_DIR}", file=sys.stderr)
        return 1

    all_errors: list[str] = []
    for filename in EXPECTED_DIAGRAMS:
        diagram_path = DIAGRAMS_DIR / filename
        file_errors = validate_diagram(diagram_path)
        if file_errors:
            for err in file_errors:
                all_errors.append(f"{filename}: {err}")
        else:
            print(f"[OK] {filename}")

    if all_errors:
        print("\nDiagram validation failed:", file=sys.stderr)
        for err in all_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"\nAll {len(EXPECTED_DIAGRAMS)} Resuvo Mermaid diagrams validated successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
