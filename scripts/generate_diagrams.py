"""Deterministic source-to-diagram generator and Kroki SVG renderer for Resuvo (P04)."""

from __future__ import annotations

import argparse
import ast
import sys
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

import httpx

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from generate_erd import generate_erd  # noqa: E402

ROOT_DIR = SCRIPTS_DIR.parent
BACKEND_APP_DIR = ROOT_DIR / "backend" / "app"
DIAGRAMS_DIR = ROOT_DIR / "docs" / "diagrams"
UML_DIR = DIAGRAMS_DIR / "uml"
GENERATED_DIR = DIAGRAMS_DIR / "generated"

KROKI_BASE_URL = "https://kroki.io"
KROKI_TIMEOUT_SECONDS = 30.0
KROKI_MAX_RETRIES = 3


@dataclass
class ClassSpec:
    module_group: str
    name: str
    bases: list[str] = field(default_factory=list)
    fields: list[tuple[str, str]] = field(default_factory=list)
    methods: list[str] = field(default_factory=list)


def _format_ast_expr(node: ast.AST | None) -> str:
    if node is None:
        return ""
    try:
        raw = ast.unparse(node)
    except Exception:
        return "Any"
    # Keep PlantUML attribute types concise and free of curly braces
    cleaned = raw.replace("{", "(").replace("}", ")").replace('"', "'")
    if len(cleaned) > 36:
        return cleaned[:33] + "..."
    return cleaned


def _module_group_for_file(py_path: Path) -> str:
    rel = py_path.relative_to(BACKEND_APP_DIR)
    parts = list(rel.parts)
    if parts[0] == "modules" and len(parts) >= 2 and not parts[1].endswith(".py"):
        return f"app.modules.{parts[1]}"
    if parts[0] == "infrastructure" and len(parts) >= 2 and not parts[1].endswith(".py"):
        return f"app.infrastructure.{parts[1]}"
    if parts[0] == "api" and len(parts) >= 2 and not parts[1].endswith(".py"):
        return f"app.api.{parts[1]}"
    if parts[0] in {"core", "config"} and not parts[0].endswith(".py"):
        return f"app.{parts[0]}"
    return "app"


def _collect_classes_from_ast() -> list[ClassSpec]:
    specs: list[ClassSpec] = []
    for py_path in sorted(BACKEND_APP_DIR.rglob("*.py")):
        if "__pycache__" in py_path.parts:
            continue
        tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
        module_group = _module_group_for_file(py_path)

        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            bases = [_format_ast_expr(b) for b in node.bases if _format_ast_expr(b)]
            fields: list[tuple[str, str]] = []
            methods: list[str] = []

            for item in node.body:
                if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                    field_name = item.target.id
                    if not field_name.startswith("__"):
                        fields.append((field_name, _format_ast_expr(item.annotation)))
                elif isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef):
                    if item.name.startswith("__") and item.name != "__init__":
                        continue
                    prefix = "-" if item.name.startswith("_") else "+"
                    arg_names = [a.arg for a in item.args.args if a.arg not in {"self", "cls"}]
                    sig = ", ".join(arg_names[:4])
                    if len(arg_names) > 4:
                        sig += ", ..."
                    methods.append(f"{prefix}{item.name}({sig})")

            specs.append(
                ClassSpec(
                    module_group=module_group,
                    name=node.name,
                    bases=bases,
                    fields=fields,
                    methods=methods,
                )
            )
    return specs


def generate_code_class_diagram(output_path: Path | None = None) -> Path:
    """Use Python AST over `backend/app/` to generate `docs/diagrams/generated/class-diagram.puml`."""
    target = output_path or (GENERATED_DIR / "class-diagram.puml")
    target.parent.mkdir(parents=True, exist_ok=True)

    specs = _collect_classes_from_ast()
    known_names = {c.name for c in specs}

    grouped: dict[str, list[ClassSpec]] = {}
    for spec in specs:
        grouped.setdefault(spec.module_group, []).append(spec)

    lines: list[str] = [
        "@startuml",
        "' Auto-generated from backend/app Python AST — DO NOT EDIT MANUALLY",
        "!theme plain",
        "left to right direction",
        "skinparam shadowing false",
        "skinparam classAttributeIconSize 0",
        "hide empty members",
        "",
        "title Resuvo (P04) — AST-Generated Backend Class Diagram",
        "",
    ]

    for group_name in sorted(grouped.keys()):
        lines.append(f'package "{group_name}" {{')
        for spec in sorted(grouped[group_name], key=lambda c: c.name):
            stereotype = ""
            if "ABC" in spec.bases:
                stereotype = " <<ABC>>"
            elif "Enum" in spec.bases:
                stereotype = " <<enumeration>>"
            elif "Base" in spec.bases:
                stereotype = " <<ORM>>"
            elif "BaseModel" in spec.bases or "BaseSettings" in spec.bases:
                stereotype = " <<schema>>"
            elif "AppError" in spec.bases or "Exception" in spec.bases:
                stereotype = " <<exception>>"

            keyword = "enum" if "Enum" in spec.bases else ("abstract class" if "ABC" in spec.bases else "class")
            lines.append(f"    {keyword} {spec.name}{stereotype} {{")
            for fname, ftype in spec.fields[:14]:
                lines.append(f"        +{fname}: {ftype}")
            if len(spec.fields) > 14:
                lines.append(f"        .. {len(spec.fields) - 14} more fields ..")
            for method_sig in spec.methods[:10]:
                lines.append(f"        {method_sig}")
            if len(spec.methods) > 10:
                lines.append(f"        .. {len(spec.methods) - 10} more methods ..")
            lines.append("    }")
        lines.append("}")
        lines.append("")

    inheritance_edges: set[tuple[str, str]] = set()
    for spec in specs:
        for base in spec.bases:
            simple_base = base.split(".")[-1]
            if simple_base in known_names and simple_base != spec.name:
                inheritance_edges.add((simple_base, spec.name))

    for base_name, child_name in sorted(inheritance_edges):
        lines.append(f"{base_name} <|-- {child_name}")

    lines.append("")
    lines.append("@enduml")
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def _resolve_import_group(module_name: str) -> str | None:
    if not module_name.startswith("app."):
        return None
    parts = module_name.split(".")
    if len(parts) >= 3 and parts[1] in {"modules", "infrastructure", "api"}:
        return f"app.{parts[1]}.{parts[2]}"
    if len(parts) >= 2 and parts[1] in {"core", "config"}:
        return f"app.{parts[1]}"
    if module_name == "app.main":
        return "app.main"
    return None


def _node_id(group: str) -> str:
    return group.replace(".", "_")


def generate_module_dependencies(output_path: Path | None = None) -> Path:
    """Use Python AST imports over `backend/app/` to generate `module-dependencies.mmd`."""
    target = output_path or (GENERATED_DIR / "module-dependencies.mmd")
    target.parent.mkdir(parents=True, exist_ok=True)

    nodes: set[str] = set()
    edges: set[tuple[str, str]] = set()

    for py_path in sorted(BACKEND_APP_DIR.rglob("*.py")):
        if "__pycache__" in py_path.parts:
            continue
        rel = py_path.relative_to(BACKEND_APP_DIR)
        if rel.parts == ("main.py",):
            src_group = "app.main"
        else:
            src_group = _module_group_for_file(py_path)
            if src_group == "app":
                continue

        nodes.add(src_group)
        tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
        for stmt in ast.walk(tree):
            if isinstance(stmt, ast.Import):
                for alias in stmt.names:
                    dst_group = _resolve_import_group(alias.name)
                    if dst_group and dst_group != src_group:
                        nodes.add(dst_group)
                        edges.add((src_group, dst_group))
            elif isinstance(stmt, ast.ImportFrom) and stmt.module:
                dst_group = _resolve_import_group(stmt.module)
                if dst_group and dst_group != src_group:
                    nodes.add(dst_group)
                    edges.add((src_group, dst_group))

    api_nodes = sorted(n for n in nodes if n.startswith("app.api.") or n == "app.main")
    module_nodes = sorted(n for n in nodes if n.startswith("app.modules."))
    infra_nodes = sorted(n for n in nodes if n.startswith("app.infrastructure."))
    core_nodes = sorted(n for n in nodes if n.startswith("app.core") or n.startswith("app.config"))

    lines: list[str] = [
        "%% Auto-generated from Python AST imports — DO NOT EDIT MANUALLY",
        "flowchart LR",
    ]

    def _emit_subgraph(sg_id: str, label: str, items: list[str]) -> None:
        if not items:
            return
        lines.append(f'    subgraph {sg_id}["{label}"]')
        for item in items:
            lines.append(f'        {_node_id(item)}["{item}"]')
        lines.append("    end")

    _emit_subgraph("API", "API & App Entrypoint", api_nodes)
    _emit_subgraph("Modules", "Application & Domain Modules", module_nodes)
    _emit_subgraph("Infrastructure", "Infrastructure Layer", infra_nodes)
    _emit_subgraph("Shared", "Core & Configuration", core_nodes)

    lines.append("")
    for src, dst in sorted(edges):
        lines.append(f"    {_node_id(src)} --> {_node_id(dst)}")

    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def validate_svg_text(svg_text: str, label: str) -> None:
    """Verify SVG content starts with `<svg` or `<?xml` and parses cleanly with ElementTree."""
    stripped = svg_text.lstrip()
    if not (stripped.startswith("<svg") or stripped.startswith("<?xml")):
        raise ValueError(f"{label}: rendered output does not start with <svg or <?xml")
    try:
        root = ET.fromstring(stripped)
    except ET.ParseError as exc:
        raise ValueError(f"{label}: invalid SVG XML ({exc})") from exc
    if not root.tag.lower().endswith("svg"):
        raise ValueError(f"{label}: root XML element is `{root.tag}`, expected `svg`")


def render_with_kroki(
    client: httpx.Client,
    diagram_type: str,
    source_path: Path,
    svg_output_path: Path,
) -> None:
    """Render a Mermaid or PlantUML file to SVG via Kroki with retries and XML validation."""
    source_text = source_path.read_text(encoding="utf-8")
    url = f"{KROKI_BASE_URL}/{diagram_type}/svg"

    last_error: Exception | None = None
    for attempt in range(1, KROKI_MAX_RETRIES + 1):
        try:
            response = client.post(url, json={"diagram_source": source_text})
            if 400 <= response.status_code < 500:
                raise RuntimeError(
                    f"Kroki rejected {source_path.relative_to(ROOT_DIR)} "
                    f"(HTTP {response.status_code}): {response.text[:400]}"
                )
            response.raise_for_status()
            validate_svg_text(response.text, str(svg_output_path.name))
            svg_output_path.parent.mkdir(parents=True, exist_ok=True)
            svg_output_path.write_text(response.text, encoding="utf-8")
            return
        except (httpx.HTTPError, ValueError) as exc:
            last_error = exc
            if attempt < KROKI_MAX_RETRIES:
                time.sleep(0.8 * attempt)

    raise RuntimeError(
        f"Failed to render {source_path.relative_to(ROOT_DIR)} via Kroki after {KROKI_MAX_RETRIES} attempts: {last_error}"
    )


def get_render_targets() -> list[tuple[str, Path, Path]]:
    """Return list of `(kroki_type, source_path, svg_output_path)` tuples."""
    return [
        ("mermaid", DIAGRAMS_DIR / "01-bfd.mmd", GENERATED_DIR / "01-bfd.svg"),
        ("mermaid", DIAGRAMS_DIR / "02-context.mmd", GENERATED_DIR / "02-context.svg"),
        ("mermaid", DIAGRAMS_DIR / "03-dfd-level-0.mmd", GENERATED_DIR / "03-dfd-level-0.svg"),
        ("mermaid", DIAGRAMS_DIR / "04-dfd-level-1.mmd", GENERATED_DIR / "04-dfd-level-1.svg"),
        ("mermaid", DIAGRAMS_DIR / "11-architecture.mmd", GENERATED_DIR / "11-architecture.svg"),
        ("mermaid", GENERATED_DIR / "erd.mmd", GENERATED_DIR / "erd.svg"),
        ("mermaid", GENERATED_DIR / "module-dependencies.mmd", GENERATED_DIR / "module-dependencies.svg"),
        ("plantuml", UML_DIR / "use-case.puml", GENERATED_DIR / "uml-use-case.svg"),
        ("plantuml", UML_DIR / "activity.puml", GENERATED_DIR / "uml-activity.svg"),
        ("plantuml", UML_DIR / "sequence.puml", GENERATED_DIR / "uml-sequence.svg"),
        ("plantuml", UML_DIR / "class.puml", GENERATED_DIR / "uml-class.svg"),
        ("plantuml", UML_DIR / "state-machine.puml", GENERATED_DIR / "uml-state-machine.svg"),
        ("plantuml", UML_DIR / "component.puml", GENERATED_DIR / "uml-component.svg"),
        ("plantuml", UML_DIR / "deployment.puml", GENERATED_DIR / "uml-deployment.svg"),
        ("plantuml", GENERATED_DIR / "class-diagram.puml", GENERATED_DIR / "code-class-diagram.svg"),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Resuvo diagrams and optional Kroki SVGs.")
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--render-svg",
        action="store_true",
        default=True,
        help="Render diagrams to SVG via Kroki (default).",
    )
    mode_group.add_argument(
        "--no-render",
        action="store_true",
        help="Generate source-to-diagram artifacts only without calling Kroki.",
    )
    args = parser.parse_args()

    erd_path = generate_erd()
    print(f"[OK] Generated {erd_path.relative_to(ROOT_DIR)}")

    class_puml_path = generate_code_class_diagram()
    print(f"[OK] Generated {class_puml_path.relative_to(ROOT_DIR)}")

    deps_mmd_path = generate_module_dependencies()
    print(f"[OK] Generated {deps_mmd_path.relative_to(ROOT_DIR)}")

    if args.no_render:
        print("Skipped Kroki SVG rendering (--no-render).")
        return 0

    targets = get_render_targets()
    with httpx.Client(timeout=KROKI_TIMEOUT_SECONDS) as client:
        for diagram_type, src_path, out_svg in targets:
            if not src_path.exists():
                print(f"[FAIL] Missing diagram source: {src_path}", file=sys.stderr)
                return 1
            render_with_kroki(client, diagram_type, src_path, out_svg)
            print(f"[OK] Rendered {out_svg.relative_to(ROOT_DIR)}")

    print(f"\nGenerated 3 source-driven diagrams and rendered {len(targets)} verified SVGs.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
