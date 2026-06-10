from __future__ import annotations

import logging
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import polars as pl
import streamlit as st

from config import DATA_ROOT, QUERY_TTL_SECONDS, SUPPORTED_EXTENSIONS, UPLOAD_DIR
from utils import file_token, sql_identifier


LOGGER = logging.getLogger("enterprise_dashboard.data_loader")


@dataclass(frozen=True)
class DataSource:
    label: str
    path: Path
    extension: str
    token: str


@dataclass(frozen=True)
class ColumnInfo:
    name: str
    duckdb_type: str
    semantic_type: str


def discover_sources() -> list[DataSource]:
    sources: list[DataSource] = []
    for path in DATA_ROOT.rglob("*"):
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
            rel = path.relative_to(DATA_ROOT)
            sources.append(
                DataSource(
                    label=str(rel),
                    path=path,
                    extension=path.suffix.lower(),
                    token=file_token(path),
                )
            )
    return sorted(sources, key=lambda item: (item.extension != ".parquet", item.label.lower()))


def save_uploaded_file(uploaded_file: Any) -> DataSource:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = UPLOAD_DIR / uploaded_file.name
    with path.open("wb") as file:
        shutil.copyfileobj(uploaded_file, file)
    return DataSource(path.name, path, path.suffix.lower(), file_token(path))


@st.cache_resource(show_spinner=False)
def get_connection() -> duckdb.DuckDBPyConnection:
    conn = duckdb.connect(database=":memory:", read_only=False)
    conn.execute("PRAGMA threads=4")
    conn.execute("PRAGMA enable_object_cache=true")
    conn.execute("SET preserve_insertion_order=false")
    return conn


def relation_sql(source: DataSource) -> str:
    path = str(source.path.resolve()).replace("\\", "/").replace("'", "''")
    if source.extension == ".parquet":
        return f"read_parquet('{path}', union_by_name=true)"
    if source.extension == ".csv":
        return f"read_csv_auto('{path}', all_varchar=false, ignore_errors=true, union_by_name=true, sample_size=200000)"
    if source.extension in {".xlsx", ".xls"}:
        parquet_path = prepare_excel_source(source)
        return f"read_parquet('{str(parquet_path).replace('\\', '/').replace(chr(39), chr(39) * 2)}')"
    raise ValueError(f"Unsupported file type: {source.extension}")


@st.cache_data(show_spinner="Preparing Excel source...", ttl=QUERY_TTL_SECONDS)
def prepare_excel_source(source: DataSource) -> Path:
    output_dir = UPLOAD_DIR / "_excel_cache"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{source.path.stem}_{source.token}.parquet"
    if output_path.exists():
        return output_path
    df = pl.read_excel(source.path)
    df.write_parquet(output_path)
    return output_path


@st.cache_data(show_spinner="Inspecting schema...", ttl=QUERY_TTL_SECONDS)
def get_schema(source_label: str, source_path: str, source_ext: str, source_token: str) -> list[ColumnInfo]:
    source = DataSource(source_label, Path(source_path), source_ext, source_token)
    conn = get_connection()
    rel = relation_sql(source)
    rows = conn.execute(f"DESCRIBE SELECT * FROM {rel}").fetchall()
    return [
        ColumnInfo(name=row[0], duckdb_type=str(row[1]), semantic_type=semantic_type(str(row[0]), str(row[1])))
        for row in rows
    ]


def semantic_type(column: str, duckdb_type: str) -> str:
    name = column.lower()
    dtype = duckdb_type.upper()
    if any(token in name for token in ("lat", "latitude")):
        return "latitude"
    if any(token in name for token in ("lon", "lng", "long", "longitude")):
        return "longitude"
    if "DATE" in dtype or "TIME" in dtype or any(token in name for token in ("date", "created", "updated")):
        return "date"
    if any(token in dtype for token in ("INT", "DOUBLE", "FLOAT", "DECIMAL", "NUMERIC", "REAL")):
        return "numeric"
    return "categorical"


def polars_lazy_schema(source: DataSource) -> dict[str, str]:
    try:
        if source.extension == ".parquet":
            return {name: str(dtype) for name, dtype in pl.scan_parquet(source.path).collect_schema().items()}
        if source.extension == ".csv":
            return {name: str(dtype) for name, dtype in pl.scan_csv(source.path, infer_schema_length=10_000).collect_schema().items()}
    except Exception as exc:
        LOGGER.warning("Polars schema inspection failed: %s", exc)
    return {}


@st.cache_data(show_spinner=False, ttl=QUERY_TTL_SECONDS, max_entries=256)
def query_df_cached(sql: str, source_token: str) -> pd.DataFrame:
    _ = source_token
    conn = get_connection()
    return conn.execute(sql).fetchdf()


@st.cache_data(show_spinner=False, ttl=QUERY_TTL_SECONDS, max_entries=128)
def scalar_cached(sql: str, source_token: str) -> Any:
    _ = source_token
    conn = get_connection()
    return conn.execute(sql).fetchone()[0]


def build_projection(columns: list[str]) -> str:
    return ", ".join(sql_identifier(column) for column in columns)
