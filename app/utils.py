from __future__ import annotations

import hashlib
import io
import logging
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


LOGGER = logging.getLogger("enterprise_dashboard")


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def file_token(path: Path) -> str:
    stat = path.stat()
    raw = f"{path.resolve()}::{stat.st_size}::{stat.st_mtime_ns}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def sql_identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def sql_literal(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, (datetime, date)):
        return "'" + value.isoformat().replace("'", "''") + "'"
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)) and not pd.isna(value):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def normalize_label(value: Any) -> str:
    if value is None or pd.isna(value):
        return "Unknown"
    text = str(value).strip()
    return text if text else "Unknown"


def safe_key(label: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_]+", "_", label).strip("_").lower()


def human_number(value: int | float) -> str:
    value = float(value or 0)
    if abs(value) >= 1_000_000_000:
        return f"{value / 1_000_000_000:.2f}B"
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.2f}M"
    if abs(value) >= 1_000:
        return f"{value / 1_000:.2f}K"
    return f"{value:,.0f}"


def percentage(value: float | int) -> str:
    return f"{float(value or 0):.2f}%"


def csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def excel_bytes(df: pd.DataFrame, sheet_name: str = "export") -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="xlsxwriter") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet_name[:31])
    return buffer.getvalue()


def pdf_snapshot_bytes(title: str, metrics: dict[str, Any], table: pd.DataFrame) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    story: list[Any] = [Paragraph(title, styles["Title"]), Spacer(1, 12)]

    metric_rows = [["Metric", "Value"], *[[key, str(value)] for key, value in metrics.items()]]
    metric_table = Table(metric_rows, hAlign="LEFT")
    metric_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story += [metric_table, Spacer(1, 18)]

    preview = table.head(25).astype(str)
    if not preview.empty:
        rows = [preview.columns.tolist(), *preview.values.tolist()]
        data_table = Table(rows, repeatRows=1)
        data_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story += [Paragraph("Filtered Data Preview", styles["Heading2"]), data_table]

    doc.build(story)
    return buffer.getvalue()


def ordered_unique(values: Iterable[Any], limit: int = 10_000) -> list[str]:
    seen: set[str] = set()
    output: list[str] = []
    for value in values:
        label = normalize_label(value)
        if label not in seen:
            seen.add(label)
            output.append(label)
        if len(output) >= limit:
            break
    return output
