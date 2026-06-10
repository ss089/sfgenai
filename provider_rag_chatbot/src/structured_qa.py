from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import pandas as pd
from docx import Document


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(s).lower())


def clean(s) -> str:
    if s is None:
        return ""
    return re.sub(r"\s+", " ", str(s).replace("\xa0", " ")).strip()


def _docx_tables(path: Path) -> list[pd.DataFrame]:
    doc = Document(path)
    dfs = []
    for table in doc.tables:
        rows = [[clean(cell.text) for cell in row.cells] for row in table.rows]
        rows = [r for r in rows if any(r)]
        if len(rows) >= 2:
            headers = rows[0]
            width = len(headers)
            data = [r[:width] + [""] * max(0, width - len(r)) for r in rows[1:]]
            dfs.append(pd.DataFrame(data, columns=headers))
    return dfs


def _load_structured(data_dir: Path) -> dict[str, pd.DataFrame]:
    out: dict[str, pd.DataFrame] = {}

    # Excel sheets
    xlsx_files = list(data_dir.glob("*.xlsx"))
    if xlsx_files:
        sheets = pd.read_excel(xlsx_files[0], sheet_name=None, dtype=str)
        for name, df in sheets.items():
            df = df.dropna(how="all")
            df.columns = [clean(c) for c in df.columns]
            out[name] = df.fillna("").map(clean)

    # DOCX provider/facility mini directory tables
    for docx in data_dir.glob("*.docx"):
        for i, df in enumerate(_docx_tables(docx), start=1):
            if "Provider ID" in df.columns:
                out["Docx Provider Directory"] = df
            elif "Org ID" in df.columns or "Office Name" in df.columns:
                out["Docx Clinic Facilities Directory"] = df
    return out


def _find_col(df: pd.DataFrame, candidates: list[str]) -> Optional[str]:
    wanted = {norm(c) for c in candidates}
    for col in df.columns:
        if norm(col) in wanted:
            return col
    for col in df.columns:
        n = norm(col)
        if any(w in n for w in wanted):
            return col
    return None


def answer_structured(question: str, data_dir: Path) -> Optional[str]:
    """High-precision answers for ID/provider/office/manager lookup questions."""
    q = question.strip()
    qn = norm(q)
    data = _load_structured(data_dir)

    # Pattern: What is the Office Name for Provider ID P-203?
    m = re.search(r"provider\s*id\s*([A-Za-z]-?\d+|\d+|P\d+)", q, flags=re.I)
    if m and "office" in qn:
        provider_id = m.group(1).upper().replace("P", "P-") if re.fullmatch(r"P\d+", m.group(1).upper()) else m.group(1).upper()
        provider_tables = [df for name, df in data.items() if _find_col(df, ["Provider ID", "ID"])]
        facility_tables = [df for name, df in data.items() if _find_col(df, ["Org ID", "ID"]) and _find_col(df, ["Office Name"])]
        for pdf in provider_tables:
            pid_col = _find_col(pdf, ["Provider ID", "ID"])
            node_col = _find_col(pdf, ["Primary Node Code", "Cardio Department Name(s)", "Ortho Department Name(s)"])
            name_col = _find_col(pdf, ["Provider Name"])
            if not pid_col or not node_col:
                continue
            hit = pdf[pdf[pid_col].str.upper().str.strip() == provider_id]
            if hit.empty:
                continue
            provider = clean(hit.iloc[0].get(name_col, "")) if name_col else ""
            node = clean(hit.iloc[0][node_col])
            for fdf in facility_tables:
                office_col = _find_col(fdf, ["Office Name"])
                org_col = _find_col(fdf, ["Org ID", "ID"])
                dept_col = _find_col(fdf, ["Cardio Department Name(s)", "Ortho Department Name(s)"])
                if not office_col:
                    continue
                # Match either exact org/node code or department text.
                mask = pd.Series([False] * len(fdf))
                if org_col:
                    mask |= fdf[org_col].astype(str).map(lambda x: norm(x) == norm(node))
                if dept_col:
                    mask |= fdf[dept_col].astype(str).map(lambda x: norm(x) in norm(node) or norm(node) in norm(x))
                if mask.any():
                    office = clean(fdf.loc[mask, office_col].iloc[0])
                    return f"Provider ID {provider_id} ({provider}) is associated with office: {office}."

    # Pattern: Which Providers work at the office managed by Zorblax_Prime?
    if ("provider" in qn and "managedby" in qn) or ("provider" in qn and "manager" in qn):
        m = re.search(r"managed\s+by\s+([A-Za-z_\- ]+)[?]?$", q, flags=re.I)
        manager = clean(m.group(1)).replace("_", " ") if m else None
        if manager:
            answers = []
            facility_tables = [
                (name, df) for name, df in data.items()
                if _find_col(df, ["Clinic Manager"]) and _find_col(df, ["Office Name"])
            ]
            for fname, fdf in facility_tables:
                mgr_col = _find_col(fdf, ["Clinic Manager"])
                office_col = _find_col(fdf, ["Office Name"])
                dept_col = _find_col(fdf, ["Cardio Department Name(s)", "Ortho Department Name(s)"])
                org_col = _find_col(fdf, ["Org ID", "ID"])
                matches = fdf[fdf[mgr_col].map(norm) == norm(manager)]
                for _, facility in matches.iterrows():
                    office = clean(facility[office_col])
                    dept = clean(facility.get(dept_col, "")) if dept_col else ""
                    org = clean(facility.get(org_col, "")) if org_col else ""
                    providers = []
                    for pname, pdf in data.items():
                        p_name_col = _find_col(pdf, ["Provider Name"])
                        p_dept_col = _find_col(pdf, ["Primary Node Code", "Cardio Department Name(s)", "Ortho Department Name(s)"])
                        if not p_name_col or not p_dept_col:
                            continue
                        for _, row in pdf.iterrows():
                            pdept = clean(row[p_dept_col])
                            # Match compact docx NODE code or detailed Excel department names.
                            if (org and norm(org) and norm(org) in norm(pdept)) or (dept and norm(dept) and (norm(dept) in norm(pdept) or norm(pdept) in norm(dept))):
                                providers.append(clean(row[p_name_col]))
                    providers = sorted(set(p for p in providers if p))
                    if providers:
                        answers.append((fname, office, providers))

            if answers:
                # Prefer the compact DOCX directory when it has an exact answer; also include richer Excel matches.
                lines = [f"The office managed by {manager} has these provider matches:"]
                for fname, office, providers in answers:
                    lines.append(f"- {office} ({fname}): {', '.join(providers)}")
                return "\n".join(lines)

    return None
