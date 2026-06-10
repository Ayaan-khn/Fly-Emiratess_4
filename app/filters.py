from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import pandas as pd
import streamlit as st

from config import FLIGHT_FILTER_COLUMNS, QUERY_TTL_SECONDS
from data_loader import ColumnInfo, DataSource, query_df_cached, relation_sql
from utils import safe_key, sql_identifier, sql_literal


@dataclass(frozen=True)
class FilterContext:
    filters: dict[str, list[str]]
    chart_filters: dict[str, list[str]]
    date_column: str | None
    date_range: tuple[date, date] | None
    search_term: str
    search_columns: list[str]


def init_filter_state() -> None:
    st.session_state.setdefault("filters", {})
    st.session_state.setdefault("chart_filters", {})


def merge_filters(context: FilterContext, exclude: str | None = None) -> dict[str, list[str]]:
    merged: dict[str, list[str]] = {}
    for source in (context.filters, context.chart_filters):
        for column, values in source.items():
            if column == exclude or not values:
                continue
            merged.setdefault(column, [])
            for value in values:
                if value not in merged[column]:
                    merged[column].append(value)
    return merged


def where_clause(context: FilterContext, exclude: str | None = None) -> str:
    conditions: list[str] = []

    for column, values in merge_filters(context, exclude).items():
        if values:
            escaped = ", ".join(sql_literal(value) for value in values)
            conditions.append(f"CAST({sql_identifier(column)} AS VARCHAR) IN ({escaped})")

    if context.date_column and context.date_range:
        start, end = context.date_range
        conditions.append(
            f"TRY_CAST({sql_identifier(context.date_column)} AS DATE) "
            f"BETWEEN DATE {sql_literal(start)} AND DATE {sql_literal(end)}"
        )

    if context.search_term and context.search_columns:
        like = sql_literal(f"%{context.search_term.lower()}%")
        search_parts = [
            f"LOWER(CAST({sql_identifier(column)} AS VARCHAR)) LIKE {like}"
            for column in context.search_columns
        ]
        conditions.append("(" + " OR ".join(search_parts) + ")")

    return "WHERE " + " AND ".join(conditions) if conditions else ""


def append_condition(base_where: str, condition: str) -> str:
    return f"{base_where} AND {condition}" if base_where else f"WHERE {condition}"


def categorical_columns(schema: list[ColumnInfo]) -> list[str]:
    return [column.name for column in schema if column.semantic_type in {"categorical", "date"}]


def default_filter_columns(schema: list[ColumnInfo]) -> list[str]:
    available = {column.name for column in schema}
    defaults = [column for column in FLIGHT_FILTER_COLUMNS if column in available]
    fallback = [column for column in categorical_columns(schema) if column not in defaults]
    return [*defaults, *fallback][:10]


@st.cache_data(show_spinner=False, ttl=QUERY_TTL_SECONDS, max_entries=512)
def filter_options_cached(sql: str, source_token: str) -> pd.DataFrame:
    return query_df_cached(sql, source_token)


def filter_options(source: DataSource, context: FilterContext, column: str, limit: int = 5_000) -> list[str]:
    rel = relation_sql(source)
    ident = sql_identifier(column)
    sql = f"""
        SELECT CAST({ident} AS VARCHAR) AS value, COUNT(*) AS records
        FROM {rel}
        {where_clause(context, exclude=column)}
        GROUP BY 1
        HAVING value IS NOT NULL AND value <> ''
        ORDER BY records DESC, value
        LIMIT {limit}
    """
    df = filter_options_cached(sql, source.token)
    return [str(value) for value in df["value"].dropna().tolist()]


def active_context(date_column: str | None, date_range: tuple[date, date] | None, search_columns: list[str], search_term: str) -> FilterContext:
    return FilterContext(
        filters=st.session_state.get("filters", {}),
        chart_filters=st.session_state.get("chart_filters", {}),
        date_column=date_column,
        date_range=date_range,
        search_term=search_term,
        search_columns=search_columns,
    )


def render_cascading_filters(source: DataSource, schema: list[ColumnInfo], base_context: FilterContext) -> None:
    available = categorical_columns(schema)
    selected_filter_columns = st.sidebar.multiselect(
        "Cascading Filters",
        available,
        default=[column for column in default_filter_columns(schema) if column in available][:8],
        help="Options are generated from the currently filtered dataset.",
    )

    single_select_mode = st.sidebar.toggle("Single select mode", value=False)
    filters = dict(st.session_state.get("filters", {}))

    for column in selected_filter_columns:
        context_for_options = FilterContext(
            filters=filters,
            chart_filters=base_context.chart_filters,
            date_column=base_context.date_column,
            date_range=base_context.date_range,
            search_term=base_context.search_term,
            search_columns=base_context.search_columns,
        )
        options = filter_options(source, context_for_options, column)
        existing = [value for value in filters.get(column, []) if value in options]

        with st.sidebar.expander(column.replace("_", " ").title(), expanded=False):
            action_1, action_2 = st.columns(2)
            if action_1.button("Select All", key=f"select_all_{safe_key(column)}", use_container_width=True):
                filters[column] = options
                st.rerun()
            if action_2.button("Clear", key=f"clear_{safe_key(column)}", use_container_width=True):
                filters[column] = []
                st.rerun()

            if single_select_mode:
                values = [""] + options
                selected = st.selectbox(
                    "Value",
                    values,
                    index=values.index(existing[0]) if existing else 0,
                    key=f"single_{safe_key(column)}",
                )
                filters[column] = [selected] if selected else []
            else:
                filters[column] = st.multiselect(
                    "Values",
                    options,
                    default=existing,
                    key=f"multi_{safe_key(column)}",
                )

    st.session_state["filters"] = {column: values for column, values in filters.items() if values}


def remove_filter_value(column: str, value: str, source_name: str) -> None:
    bucket_name = "chart_filters" if source_name == "chart" else "filters"
    bucket = dict(st.session_state.get(bucket_name, {}))
    values = [item for item in bucket.get(column, []) if item != value]
    if values:
        bucket[column] = values
    elif column in bucket:
        del bucket[column]
    st.session_state[bucket_name] = bucket


def render_active_filter_chips() -> None:
    filters = st.session_state.get("filters", {})
    chart_filters = st.session_state.get("chart_filters", {})
    chips: list[tuple[str, str, str]] = []
    for column, values in filters.items():
        chips.extend(("filter", column, value) for value in values)
    for column, values in chart_filters.items():
        chips.extend(("chart", column, value) for value in values)

    if not chips:
        st.markdown('<div class="filter-empty">No active filters</div>', unsafe_allow_html=True)
        return

    st.markdown('<div class="filter-strip">', unsafe_allow_html=True)
    for index, (source_name, column, value) in enumerate(chips[:30]):
        cols = st.columns([8, 1])
        cols[0].markdown(
            f'<span class="filter-chip">{source_name.title()}: {column.replace("_", " ")} = {value}</span>',
            unsafe_allow_html=True,
        )
        if cols[1].button("x", key=f"remove_{source_name}_{safe_key(column)}_{safe_key(value)}_{index}"):
            remove_filter_value(column, value, source_name)
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    c1, c2 = st.columns([1, 5])
    if c1.button("Clear All Filters", use_container_width=True):
        st.session_state["filters"] = {}
        st.session_state["chart_filters"] = {}
        st.rerun()
    if c2.button("Clear Chart Selections", use_container_width=True):
        st.session_state["chart_filters"] = {}
        st.rerun()


def update_chart_filter_from_event(event: Any, column: str | None, axis: str = "x") -> bool:
    if not column:
        return False
    try:
        points = event.selection.points
    except Exception:
        return False
    if not points:
        return False

    values: list[str] = []
    for point in points:
        custom = point.get("customdata")
        if isinstance(custom, list) and custom:
            values.append(str(custom[0]))
            continue
        raw = point.get(axis)
        if raw is None and axis == "x":
            raw = point.get("y")
        elif raw is None and axis == "y":
            raw = point.get("x")
        if raw is not None:
            values.append(str(raw))

    if values:
        selected = sorted(set(values))
        chart_filters = st.session_state.setdefault("chart_filters", {})
        if chart_filters.get(column) != selected:
            chart_filters[column] = selected
            return True
    return False
