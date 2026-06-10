from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
import re

import pandas as pd
from docx import Document
from pptx import Presentation


@dataclass
class DocumentChunk:
    source: str
    section: str
    text: str
    metadata: dict


def clean_text(value) -> str:
    if value is None:
        return ""
    text = str(value).replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def row_to_text(row: dict, source: str, sheet: str) -> str:
    parts = []
    for k, v in row.items():
        k = clean_text(k)
        v = clean_text(v)
        if k and v and v.lower() != "nan":
            parts.append(f"{k}: {v}")
    return f"Source: {source}; Sheet/Table: {sheet}; " + "; ".join(parts)


def load_excel(path: Path) -> list[DocumentChunk]:
    chunks: list[DocumentChunk] = []
    sheets = pd.read_excel(path, sheet_name=None, dtype=str)
    for sheet_name, df in sheets.items():
        df = df.dropna(how="all")
        if df.empty:
            continue
        df.columns = [clean_text(c) for c in df.columns]
        for idx, row in df.iterrows():
            row_dict = {c: clean_text(row.get(c)) for c in df.columns}
            text = row_to_text(row_dict, path.name, sheet_name)
            if len(text) > 30:
                chunks.append(DocumentChunk(
                    source=path.name,
                    section=sheet_name,
                    text=text,
                    metadata={"file": path.name, "type": "xlsx", "sheet": sheet_name, "row": int(idx) + 2, **row_dict},
                ))
    return chunks


def load_docx(path: Path) -> list[DocumentChunk]:
    doc = Document(path)
    chunks: list[DocumentChunk] = []

    # Paragraph chunks
    buffer: list[str] = []
    section = "paragraphs"
    for para in doc.paragraphs:
        txt = clean_text(para.text)
        if not txt:
            continue
        if len(" ".join(buffer)) + len(txt) > 1200 and buffer:
            chunks.append(DocumentChunk(path.name, section, " ".join(buffer), {"file": path.name, "type": "docx", "section": section}))
            buffer = []
        buffer.append(txt)
    if buffer:
        chunks.append(DocumentChunk(path.name, section, " ".join(buffer), {"file": path.name, "type": "docx", "section": section}))

    # Table row chunks. This is important for provider/office lookup questions.
    for table_i, table in enumerate(doc.tables, start=1):
        rows = []
        for row in table.rows:
            cells = [clean_text(c.text) for c in row.cells]
            if any(cells):
                rows.append(cells)
        if not rows:
            continue
        headers = rows[0]
        table_name = f"DOCX Table {table_i}"
        # Try to use preceding table label when present in text.
        for data_i, cells in enumerate(rows[1:], start=2):
            row_dict = {headers[i] if i < len(headers) else f"Column {i+1}": cells[i] if i < len(cells) else "" for i in range(max(len(headers), len(cells)))}
            text = row_to_text(row_dict, path.name, table_name)
            chunks.append(DocumentChunk(
                source=path.name,
                section=table_name,
                text=text,
                metadata={"file": path.name, "type": "docx", "table": table_name, "row": data_i, **row_dict},
            ))
    return chunks


def load_pptx(path: Path) -> list[DocumentChunk]:
    prs = Presentation(path)
    chunks: list[DocumentChunk] = []
    for i, slide in enumerate(prs.slides, start=1):
        texts = []
        for shape in slide.shapes:
            if hasattr(shape, "text"):
                txt = clean_text(shape.text)
                if txt:
                    texts.append(txt)
        if texts:
            text = f"Source: {path.name}; Slide: {i}; " + " | ".join(texts)
            chunks.append(DocumentChunk(path.name, f"slide_{i}", text, {"file": path.name, "type": "pptx", "slide": i}))
    return chunks


def load_all(data_dir: Path) -> list[DocumentChunk]:
    chunks: list[DocumentChunk] = []
    for path in sorted(data_dir.glob("*")):
        suffix = path.suffix.lower()
        if suffix == ".xlsx":
            chunks.extend(load_excel(path))
        elif suffix == ".docx":
            chunks.extend(load_docx(path))
        elif suffix == ".pptx":
            chunks.extend(load_pptx(path))
    return chunks
