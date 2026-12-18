"""Validate all Resuvo Mermaid, PlantUML, and generated SVG diagrams."""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DIAGRAMS_DIR = ROOT_DIR / "docs" / "diagrams"
UML_DIR = DIAGRAMS_DIR / "uml"
GENERATED_DIR = DIAGRAMS_DIR / "generated"

EXPECTED_HAND_MERMAID = [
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

EXPECTED_GENERATED_MERMAID = [
    "erd.mmd",
    "module-dependencies.mmd",
]

EXPECTED_UML_PUML = [
    "use-case.puml",
    "activity.puml",
    "sequence.puml",
    "class.puml",
    "state-machine.puml",
    "component.puml",
    "deployment.puml",
]

EXPECTED_GENERATED_PUML = [
    "class-diagram.puml",
]

EXPECTED_SVGS = [
    "01-bfd.svg",
    "02-context.svg",
    "03-dfd-level-0.svg",
    "04-dfd-level-1.svg",
    "11-architecture.svg",
    "erd.svg",
    "module-dependencies.svg",
    "uml-use-case.svg",
    "uml-activity.svg",
    "uml-sequence.svg",
    "uml-class.svg",
    "uml-state-machine.svg",
    "uml-component.svg",
    "uml-deployment.svg",
    "code-class-diagram.svg",
]

VALID_MERMAID_DIRECTIVES = (
    "flowchart TD",
    "flowchart LR",
    "sequenceDiagram",
    "classDiagram",
    "stateDiagram-v2",
    "erDiagram",
)

FORBIDDEN_TERMS = (
    "atsify",
    "mimeme",
    "/api/v1/analyses",
    "/api/v1/jobs",
)
HAND_REQUIRED_MARKER = "Proposed Implementation Model"
AUTO_REQUIRED_MARKER = "Auto-generated"

_ER_REL_RE = re.compile(r"^\s*[A-Za-z0-9_]+\s+[|}{o.]+--[|}{o.]+\s+[A-Za-z0-9_]+")

EXPECTED_TABLES = [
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


def _strip_mermaid_comments(lines: list[str]) -> list[str]:
    return [line for line in lines if line.strip() and not line.strip().startswith("%%")]


def _check_forbidden_terms(content: str) -> list[str]:
    errors: list[str] = []
    lower_content = content.lower()
    for term in FORBIDDEN_TERMS:
        if term in lower_content:
            errors.append(f"Forbidden legacy term or drifted route `{term}` found")
    return errors


def _check_mermaid_structure(directive: str, body_lines: list[str]) -> list[str]:
    errors: list[str] = []
    pairs = {"(": ")", "[": "]", "{": "}"}
    closing = {")": "(", "]": "[", "}": "{"}
    stack: list[tuple[str, int]] = []

    in_er_entity = False
    block_depth = 0
    in_note_block = False

    for idx, raw_line in enumerate(body_lines, start=1):
        stripped = raw_line.strip()

        if stripped.count('"') % 2 != 0:
            errors.append(f"Line {idx}: unbalanced double quotes in `{stripped}`")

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


def validate_mermaid_file(path: Path, required_marker: str) -> list[str]:
    errors: list[str] = []
    if not path.exists():
        return [f"Missing diagram file: {path}"]

    content = path.read_text(encoding="utf-8")
    if required_marker not in content:
        errors.append(f"Missing required header marker `{required_marker}`")

    errors.extend(_check_forbidden_terms(content))

    code_lines = _strip_mermaid_comments(content.splitlines())
    if not code_lines:
        return [*errors, "Diagram contains no Mermaid statements"]

    first_directive = code_lines[0].strip()
    if first_directive not in VALID_MERMAID_DIRECTIVES:
        errors.append(
            f"Invalid Mermaid directive `{first_directive}`; expected one of {VALID_MERMAID_DIRECTIVES}"
        )
        return errors

    errors.extend(_check_mermaid_structure(first_directive, code_lines[1:]))

    if path.name == "09-state-machine.mmd":
        for transition in (
            "PENDING --> PROCESSING",
            "PENDING --> FAILED",
            "PROCESSING --> COMPLETED",
            "PROCESSING --> FAILED",
            "FAILED --> PENDING",
        ):
            if transition not in content:
                errors.append(f"State machine missing required transition `{transition}`")

    if path.name in {"10-erd.mmd", "erd.mmd"}:
        for table in EXPECTED_TABLES:
            if not re.search(rf"^\s*{re.escape(table)}\s*\{{", content, re.MULTILINE):
                errors.append(f"ERD missing entity definition for table `{table}`")

    return errors


def validate_puml_file(path: Path, required_marker: str | None = None) -> list[str]:
    errors: list[str] = []
    if not path.exists():
        return [f"Missing PlantUML file: {path}"]

    content = path.read_text(encoding="utf-8")
    if required_marker and required_marker not in content:
        errors.append(f"Missing required header marker `{required_marker}`")

    errors.extend(_check_forbidden_terms(content))

    non_empty = [line.strip() for line in content.splitlines() if line.strip() and not line.strip().startswith("'")]
    if not non_empty:
        return [*errors, "PlantUML file is empty"]
    if non_empty[0] != "@startuml":
        errors.append(f"PlantUML must start with `@startuml`, found `{non_empty[0]}`")
    if non_empty[-1] != "@enduml":
        errors.append(f"PlantUML must end with `@enduml`, found `{non_empty[-1]}`")

    brace_depth = 0
    for idx, line in enumerate(non_empty, start=1):
        if line.count('"') % 2 != 0:
            errors.append(f"Line {idx}: unbalanced double quotes in `{line}`")
        in_quotes = False
        for ch in line:
            if ch == '"':
                in_quotes = not in_quotes
                continue
            if in_quotes:
                continue
            if ch == "{":
                brace_depth += 1
            elif ch == "}":
                brace_depth -= 1
                if brace_depth < 0:
                    errors.append(f"Line {idx}: unmatched `}}` in `{line}`")
                    brace_depth = 0

    if brace_depth != 0:
        errors.append(f"Unclosed `{{` brace(s) in PlantUML (depth={brace_depth})")

    if path.name == "state-machine.puml":
        for transition in (
            "PENDING --> PROCESSING",
            "PENDING --> FAILED",
            "PROCESSING --> COMPLETED",
            "PROCESSING --> FAILED",
            "FAILED --> PENDING",
        ):
            if transition not in content:
                errors.append(f"PlantUML state machine missing transition `{transition}`")

    return errors


def validate_svg_file(path: Path) -> list[str]:
    if not path.exists():
        return [f"Missing generated SVG file: {path}"]
    content = path.read_text(encoding="utf-8")
    stripped = content.lstrip()
    if not (stripped.startswith("<svg") or stripped.startswith("<?xml")):
        return ["SVG file does not start with `<svg` or `<?xml`"]
    try:
        root = ET.fromstring(stripped)
    except ET.ParseError as exc:
        return [f"Invalid SVG XML: {exc}"]
    if not root.tag.lower().endswith("svg"):
        return [f"Unexpected SVG root tag `{root.tag}`"]
    return []


def main() -> int:
    if not DIAGRAMS_DIR.exists():
        print(f"[FAIL] Diagrams directory not found: {DIAGRAMS_DIR}", file=sys.stderr)
        return 1

    all_errors: list[str] = []

    def _run_batch(label: str, base_dir: Path, files: list[str], validator) -> None:
        for filename in files:
            target = base_dir / filename
            errs = validator(target)
            if errs:
                for err in errs:
                    all_errors.append(f"{label}/{filename}: {err}")
            else:
                print(f"[OK] {label}/{filename}")

    _run_batch(
        "docs/diagrams",
        DIAGRAMS_DIR,
        EXPECTED_HAND_MERMAID,
        lambda p: validate_mermaid_file(p, HAND_REQUIRED_MARKER),
    )
    _run_batch(
        "docs/diagrams/generated",
        GENERATED_DIR,
        EXPECTED_GENERATED_MERMAID,
        lambda p: validate_mermaid_file(p, AUTO_REQUIRED_MARKER),
    )
    _run_batch(
        "docs/diagrams/uml",
        UML_DIR,
        EXPECTED_UML_PUML,
        lambda p: validate_puml_file(p),
    )
    _run_batch(
        "docs/diagrams/generated",
        GENERATED_DIR,
        EXPECTED_GENERATED_PUML,
        lambda p: validate_puml_file(p, AUTO_REQUIRED_MARKER),
    )
    _run_batch(
        "docs/diagrams/generated",
        GENERATED_DIR,
        EXPECTED_SVGS,
        validate_svg_file,
    )

    if all_errors:
        print("\nDiagram validation failed:", file=sys.stderr)
        for err in all_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    total = (
        len(EXPECTED_HAND_MERMAID)
        + len(EXPECTED_GENERATED_MERMAID)
        + len(EXPECTED_UML_PUML)
        + len(EXPECTED_GENERATED_PUML)
        + len(EXPECTED_SVGS)
    )
    print(f"\nAll {total} Resuvo diagrams and generated SVGs validated successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
