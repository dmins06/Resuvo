import io
import sys
from collections.abc import Generator
from pathlib import Path
from typing import Any

import docx
import pypdf
import pytest
from sqlalchemy.orm import Session, sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config.settings import get_settings  # noqa: E402
from app.infrastructure.database.seed import seed_defaults  # noqa: E402
from app.infrastructure.database.session import configure_engine, init_db  # noqa: E402


def _escape_pdf_literal(text: str) -> str:
    """Escape characters that have special meaning inside PDF literal strings."""
    ascii_safe = text.encode("latin-1", errors="replace").decode("latin-1")
    return (
        ascii_safe.replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
    )


def _assemble_pdf_from_streams(page_streams: list[bytes]) -> bytes:
    """Assemble a minimal valid PDF 1.4 document with Helvetica font and exact xref offsets."""
    # Object 1: Catalog, Object 2: Pages, Object 3: Font, then pairs of (Page, Content)
    num_pages = len(page_streams)
    page_obj_ids = [4 + idx * 2 for idx in range(num_pages)]
    kids_ref = " ".join(f"{pid} 0 R" for pid in page_obj_ids)

    objects: list[tuple[int, bytes]] = [
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, f"<< /Type /Pages /Kids [{kids_ref}] /Count {num_pages} >>".encode("ascii")),
        (3, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"),
    ]

    for idx, stream in enumerate(page_streams):
        page_id = 4 + idx * 2
        content_id = page_id + 1
        page_dict = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>"
        ).encode("ascii")
        content_obj = (
            f"<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream
            + b"\nendstream"
        )
        objects.append((page_id, page_dict))
        objects.append((content_id, content_obj))

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")

    offsets: dict[int, int] = {}
    for obj_id, body in objects:
        offsets[obj_id] = buf.tell()
        buf.write(f"{obj_id} 0 obj\n".encode("ascii"))
        buf.write(body)
        buf.write(b"\nendobj\n")

    xref_offset = buf.tell()
    total_objs = len(objects) + 1
    buf.write(f"xref\n0 {total_objs}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for obj_id in range(1, total_objs):
        buf.write(f"{offsets[obj_id]:010d} 00000 n \n".encode("ascii"))

    buf.write(
        f"trailer\n<< /Size {total_objs} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return buf.getvalue()


def make_sample_pdf_bytes(text: str) -> bytes:
    """Generate a valid PDF 1.4 byte payload containing embedded Helvetica text."""
    raw_lines = text.splitlines() if text else [""]
    lines_per_page = 50
    chunks = [
        raw_lines[i : i + lines_per_page]
        for i in range(0, len(raw_lines), lines_per_page)
    ] or [[""]]

    page_streams: list[bytes] = []
    for chunk in chunks:
        commands = ["BT", "/F1 10 Tf", "14 TL", "50 760 Td"]
        for idx, line in enumerate(chunk):
            escaped = _escape_pdf_literal(line)
            if idx == 0:
                commands.append(f"({escaped}) Tj")
            else:
                commands.append(f"T* ({escaped}) Tj")
        commands.append("ET")
        page_streams.append("\n".join(commands).encode("latin-1"))

    pdf_bytes = _assemble_pdf_from_streams(page_streams)

    # Sanity verification with pypdf.PdfReader when text is non-empty
    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) == len(page_streams)
    return pdf_bytes


def make_blank_pdf_bytes() -> bytes:
    """Generate a valid PDF 1.4 document with a single blank page and no extractable text."""
    return _assemble_pdf_from_streams([b""])


def make_sample_docx_bytes(
    paragraphs: list[str],
    tables: list[list[list[str]]] | None = None,
) -> bytes:
    """Generate a valid DOCX byte payload containing paragraphs and optional tables."""
    document = docx.Document()
    for para in paragraphs:
        document.add_paragraph(para)

    if tables:
        for table_rows in tables:
            if not table_rows:
                continue
            num_cols = max(len(row) for row in table_rows)
            if num_cols == 0:
                continue
            table = document.add_table(rows=len(table_rows), cols=num_cols)
            for r_idx, row_values in enumerate(table_rows):
                for c_idx, cell_value in enumerate(row_values):
                    table.cell(r_idx, c_idx).text = cell_value

    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


@pytest.fixture
def temp_storage_dir(tmp_path: Path) -> Path:
    """Create an isolated temporary upload storage directory."""
    storage_dir = tmp_path / "storage" / "uploads"
    storage_dir.mkdir(parents=True, exist_ok=True)
    return storage_dir


@pytest.fixture
def isolated_db(
    tmp_path: Path,
    temp_storage_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[sessionmaker[Session], None, None]:
    """Configure an isolated temporary SQLite database initialized and seeded with defaults."""
    db_path = tmp_path / "resuvo_test.db"
    db_url = f"sqlite:///{db_path}"

    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("STORAGE_PROVIDER", "local")
    monkeypatch.setenv("STORAGE_DIR", str(temp_storage_dir))
    monkeypatch.setenv("OPEN_DATA_PROVIDER", "offline")
    monkeypatch.setenv("AI_PROVIDER", "rule_based")

    get_settings.cache_clear()
    engine, session_factory = configure_engine(db_url)
    init_db(engine)

    with session_factory() as db:
        seed_defaults(db)

    try:
        yield session_factory
    finally:
        engine.dispose()
        get_settings.cache_clear()


@pytest.fixture
def db_session(isolated_db: sessionmaker[Session]) -> Generator[Session, None, None]:
    """Yield a scoped SQLAlchemy session bound to the isolated test database."""
    with isolated_db() as session:
        yield session


@pytest.fixture
def client(isolated_db: sessionmaker[Session]) -> Generator[Any, None, None]:
    """Lazily import FastAPI app and yield a TestClient backed by the isolated test DB."""
    from app.main import app
    from fastapi.testclient import TestClient

    with TestClient(app) as test_client:
        yield test_client
