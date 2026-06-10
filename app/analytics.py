from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from config import DELAY_COMPONENTS, DELAY_LABELS, MAX_EXPORT_ROWS
from data_loader import ColumnInfo, DataSource, query_df_cached, relation_sql, scalar_cached
from filters import FilterContext, append_condition, where_clause
from utils import sql_identifier


def total_records(source: DataSource) -> int:
    return int(scalar_cached(f"SELECT COUNT(*) FROM {relation_sql(source)}", source.token))


def filtered_records(source: DataSource, context: FilterContext) -> int:
    return int(scalar_cached(f"SELECT COUNT(*) FROM {relation_sql(source)} {where_clause(context)}", source.token))


def flight_kpis(source: DataSource, context: FilterContext) -> dict[str, Any]:
    rel = relation_sql(source)
    sql = f"""
        SELECT
            COUNT(*) AS total_flights,
            SUM(IS_ON_TIME_ARRIVAL) AS on_time_flights,
            SUM(IS_ARRIVAL_DELAYED_15) AS delayed_flights,
            SUM(IS_CANCELLED) AS cancelled_flights,
            SUM(IS_DIVERTED) AS diverted_flights,
            SUM(COMPLETED_FLIGHT) AS completed_flights,
            AVG(CASE WHEN COMPLETED_FLIGHT = 1 THEN ARRIVAL_DELAY END) AS avg_arrival_delay,
            AVG(CASE WHEN COMPLETED_FLIGHT = 1 THEN DEPARTURE_DELAY END) AS avg_departure_delay,
            AVG(CASE WHEN COMPLETED_FLIGHT = 1 THEN DISTANCE END) AS avg_distance,
            SUM(AIRLINE_DELAY + AIR_SYSTEM_DELAY + LATE_AIRCRAFT_DELAY + WEATHER_DELAY + SECURITY_DELAY) AS delay_minutes
        FROM {rel}
        {where_clause(context)}
    """
    kpis = query_df_cached(sql, source.token).iloc[0].fillna(0).to_dict()
    total = float(kpis.get("total_flights", 0) or 0)
    completed = float(kpis.get("completed_flights", 0) or 0)
    kpis["delay_percentage"] = round(float(kpis.get("delayed_flights", 0) or 0) / completed * 100, 2) if completed else 0
    kpis["cancel_percentage"] = round(float(kpis.get("cancelled_flights", 0) or 0) / total * 100, 2) if total else 0
    kpis["on_time_percentage"] = round(float(kpis.get("on_time_flights", 0) or 0) / completed * 100, 2) if completed else 0

    airline = top_categories(source, context, "AIRLINE_NAME", 1)
    airport = top_categories(source, context, "ORIGIN_AIRPORT_NAME", 1)
    kpis["most_active_airline"] = airline.iloc[0]["category"] if not airline.empty else "N/A"
    kpis["most_active_airline_share"] = round(float(airline.iloc[0]["records"]) / total * 100, 2) if total and not airline.empty else 0
    kpis["most_active_airport"] = airport.iloc[0]["category"] if not airport.empty else "N/A"
    kpis["most_active_airport_share"] = round(float(airport.iloc[0]["records"]) / total * 100, 2) if total and not airport.empty else 0
    return kpis


def top_categories(source: DataSource, context: FilterContext, column: str, top_n: int = 15) -> pd.DataFrame:
    sql = f"""
        SELECT
            CAST({sql_identifier(column)} AS VARCHAR) AS category,
            COUNT(*) AS records
        FROM {relation_sql(source)}
        {where_clause(context)}
        GROUP BY 1
        ORDER BY records DESC
        LIMIT {top_n}
    """
    return query_df_cached(sql, source.token)


def category_delay(source: DataSource, context: FilterContext, column: str, top_n: int = 15, min_flights: int = 1_000) -> pd.DataFrame:
    sql = f"""
        SELECT
            CAST({sql_identifier(column)} AS VARCHAR) AS category,
            COUNT(*) AS records,
            AVG(CASE WHEN COMPLETED_FLIGHT = 1 THEN ARRIVAL_DELAY END) AS avg_arrival_delay,
            AVG(CASE WHEN COMPLETED_FLIGHT = 1 THEN DEPARTURE_DELAY END) AS avg_departure_delay,
            SUM(IS_ARRIVAL_DELAYED_15) * 100.0 / NULLIF(SUM(COMPLETED_FLIGHT), 0) AS delay_rate,
            SUM(IS_ON_TIME_ARRIVAL) * 100.0 / NULLIF(SUM(COMPLETED_FLIGHT), 0) AS on_time_rate,
            SUM(IS_CANCELLED) * 100.0 / NULLIF(COUNT(*), 0) AS cancellation_rate
        FROM {relation_sql(source)}
        {where_clause(context)}
        GROUP BY 1
        HAVING COUNT(*) >= {min_flights}
        ORDER BY avg_arrival_delay DESC
        LIMIT {top_n}
    """
    return query_df_cached(sql, source.token).fillna(0)


def period_metrics(source: DataSource, context: FilterContext, grain: str = "month") -> pd.DataFrame:
    date_expr = f"DATE_TRUNC('{grain}', TRY_CAST(FLIGHT_DATE AS DATE))"
    where = append_condition(where_clause(context), "TRY_CAST(FLIGHT_DATE AS DATE) IS NOT NULL")
    sql = f"""
        SELECT
            {date_expr} AS period,
            COUNT(*) AS total_flights,
            SUM(IS_ON_TIME_ARRIVAL) AS on_time_flights,
            SUM(IS_ARRIVAL_DELAYED_15) AS delayed_flights,
            SUM(IS_CANCELLED) AS cancelled_flights,
            AVG(CASE WHEN COMPLETED_FLIGHT = 1 THEN ARRIVAL_DELAY END) AS avg_arrival_delay,
            SUM(AIRLINE_DELAY + AIR_SYSTEM_DELAY + LATE_AIRCRAFT_DELAY + WEATHER_DELAY + SECURITY_DELAY) AS delay_minutes
        FROM {relation_sql(source)}
        {where}
        GROUP BY 1
        ORDER BY 1
    """
    return query_df_cached(sql, source.token).fillna(0)


def monthly_trends(source: DataSource, context: FilterContext) -> pd.DataFrame:
    sql = f"""
        SELECT
            MONTH,
            MONTH_NAME,
            COUNT(*) AS total_flights,
            SUM(IS_ARRIVAL_DELAYED_15) AS delayed_flights,
            SUM(IS_CANCELLED) AS cancelled_flights,
            SUM(IS_ON_TIME_ARRIVAL) * 100.0 / NULLIF(SUM(COMPLETED_FLIGHT), 0) AS on_time_rate,
            AVG(CASE WHEN COMPLETED_FLIGHT = 1 THEN ARRIVAL_DELAY END) AS avg_arrival_delay
        FROM {relation_sql(source)}
        {where_clause(context)}
        GROUP BY 1, 2
        ORDER BY 1
    """
    return query_df_cached(sql, source.token).fillna(0)


def weekday_trends(source: DataSource, context: FilterContext) -> pd.DataFrame:
    sql = f"""
        SELECT
            DAY_OF_WEEK,
            DAY_NAME,
            COUNT(*) AS total_flights,
            SUM(IS_ARRIVAL_DELAYED_15) AS delayed_flights,
            SUM(IS_CANCELLED) AS cancelled_flights,
            SUM(IS_ON_TIME_ARRIVAL) * 100.0 / NULLIF(SUM(COMPLETED_FLIGHT), 0) AS on_time_rate,
            AVG(CASE WHEN COMPLETED_FLIGHT = 1 THEN ARRIVAL_DELAY END) AS avg_arrival_delay
        FROM {relation_sql(source)}
        {where_clause(context)}
        GROUP BY 1, 2
        ORDER BY 1
    """
    return query_df_cached(sql, source.token).fillna(0)


def delay_reason_breakdown(source: DataSource, context: FilterContext) -> pd.DataFrame:
    rel = relation_sql(source)
    where = where_clause(context)
    expressions = ", ".join(f"SUM({column}) AS {sql_identifier(column)}" for column in DELAY_COMPONENTS)
    totals = query_df_cached(f"SELECT {expressions} FROM {rel} {where}", source.token)
    rows = [
        {"reason": DELAY_LABELS[column], "delay_minutes": float(totals.loc[0, column] or 0)}
        for column in DELAY_COMPONENTS
    ]
    df = pd.DataFrame(rows).sort_values("delay_minutes", ascending=False)
    total = df["delay_minutes"].sum()
    df["share"] = np.where(total > 0, df["delay_minutes"] / total * 100, 0).round(2)
    return df


def cancellation_reasons(source: DataSource, context: FilterContext) -> pd.DataFrame:
    where = append_condition(where_clause(context), "IS_CANCELLED = 1")
    sql = f"""
        SELECT CANCELLATION_REASON_DESC AS reason, COUNT(*) AS records
        FROM {relation_sql(source)}
        {where}
        GROUP BY 1
        ORDER BY records DESC
    """
    return query_df_cached(sql, source.token)


def route_performance(source: DataSource, context: FilterContext, top_n: int = 30, min_flights: int = 100) -> pd.DataFrame:
    sql = f"""
        SELECT
            ROUTE,
            ORIGIN_CITY,
            DESTINATION_CITY,
            COUNT(*) AS total_flights,
            SUM(IS_ON_TIME_ARRIVAL) * 100.0 / NULLIF(SUM(COMPLETED_FLIGHT), 0) AS on_time_rate,
            SUM(IS_ARRIVAL_DELAYED_15) * 100.0 / NULLIF(SUM(COMPLETED_FLIGHT), 0) AS delay_rate,
            SUM(IS_CANCELLED) * 100.0 / NULLIF(COUNT(*), 0) AS cancellation_rate,
            AVG(CASE WHEN COMPLETED_FLIGHT = 1 THEN ARRIVAL_DELAY END) AS avg_arrival_delay,
            AVG(CASE WHEN COMPLETED_FLIGHT = 1 THEN DISTANCE END) AS avg_distance
        FROM {relation_sql(source)}
        {where_clause(context)}
        GROUP BY 1, 2, 3
        HAVING COUNT(*) >= {min_flights}
        ORDER BY avg_arrival_delay DESC
        LIMIT {top_n}
    """
    return query_df_cached(sql, source.token).fillna(0)


def airport_performance(source: DataSource, context: FilterContext, top_n: int = 40, min_flights: int = 500) -> pd.DataFrame:
    sql = f"""
        SELECT
            ORIGIN_AIRPORT AS airport_code,
            ORIGIN_AIRPORT_NAME AS airport_name,
            ORIGIN_CITY AS city,
            ORIGIN_STATE AS state,
            COUNT(*) AS total_flights,
            SUM(IS_ON_TIME_ARRIVAL) * 100.0 / NULLIF(SUM(COMPLETED_FLIGHT), 0) AS on_time_rate,
            SUM(IS_ARRIVAL_DELAYED_15) * 100.0 / NULLIF(SUM(COMPLETED_FLIGHT), 0) AS delay_rate,
            SUM(IS_CANCELLED) * 100.0 / NULLIF(COUNT(*), 0) AS cancellation_rate,
            AVG(CASE WHEN COMPLETED_FLIGHT = 1 THEN ARRIVAL_DELAY END) AS avg_arrival_delay,
            AVG(ORIGIN_LATITUDE) AS lat,
            AVG(ORIGIN_LONGITUDE) AS lon
        FROM {relation_sql(source)}
        {where_clause(context)}
        GROUP BY 1, 2, 3, 4
        HAVING COUNT(*) >= {min_flights}
        ORDER BY total_flights DESC
        LIMIT {top_n}
    """
    return query_df_cached(sql, source.token).fillna(0)


def destination_airports(source: DataSource, context: FilterContext, top_n: int = 25) -> pd.DataFrame:
    sql = f"""
        SELECT
            DESTINATION_AIRPORT AS airport_code,
            DESTINATION_AIRPORT_NAME AS airport_name,
            DESTINATION_CITY AS city,
            DESTINATION_STATE AS state,
            COUNT(*) AS total_flights
        FROM {relation_sql(source)}
        {where_clause(context)}
        GROUP BY 1, 2, 3, 4
        ORDER BY total_flights DESC
        LIMIT {top_n}
    """
    return query_df_cached(sql, source.token)


def status_by_airline(source: DataSource, context: FilterContext, top_n: int = 12) -> pd.DataFrame:
    sql = f"""
        WITH filtered AS (
            SELECT *
            FROM {relation_sql(source)}
            {where_clause(context)}
        ),
        ranked AS (
            SELECT AIRLINE_NAME, COUNT(*) AS total_flights
            FROM filtered
            GROUP BY 1
            ORDER BY total_flights DESC
            LIMIT {top_n}
        )
        SELECT
            f.AIRLINE_NAME,
            SUM(f.IS_ON_TIME_ARRIVAL) AS on_time,
            SUM(f.IS_ARRIVAL_DELAYED_15) AS delayed,
            SUM(f.IS_CANCELLED) AS cancelled,
            SUM(f.IS_DIVERTED) AS diverted
        FROM filtered f
        JOIN ranked r USING (AIRLINE_NAME)
        GROUP BY 1
        ORDER BY SUM(f.IS_ON_TIME_ARRIVAL + f.IS_ARRIVAL_DELAYED_15 + f.IS_CANCELLED + f.IS_DIVERTED) DESC
    """
    return query_df_cached(sql, source.token).fillna(0)

def seasonal_heatmap(source: DataSource, context: FilterContext, metric: str = "flights") -> pd.DataFrame:
    value_expr = "COUNT(*)" if metric == "flights" else "AVG(CASE WHEN COMPLETED_FLIGHT = 1 THEN ARRIVAL_DELAY END)"
    sql = f"""
        SELECT
            MONTH,
            MONTH_NAME,
            DAY_OF_WEEK,
            DAY_NAME,
            {value_expr} AS value
        FROM {relation_sql(source)}
        {where_clause(context)}
        GROUP BY 1, 2, 3, 4
        ORDER BY 1, 3
    """
    return query_df_cached(sql, source.token).fillna(0)


def airport_traffic_matrix(source: DataSource, context: FilterContext, top_n: int = 12) -> pd.DataFrame:
    sql = f"""
        WITH top_origins AS (
            SELECT ORIGIN_AIRPORT FROM {relation_sql(source)} {where_clause(context)}
            GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT {top_n}
        ),
        top_destinations AS (
            SELECT DESTINATION_AIRPORT FROM {relation_sql(source)} {where_clause(context)}
            GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT {top_n}
        )
        SELECT
            ORIGIN_AIRPORT AS origin,
            DESTINATION_AIRPORT AS destination,
            COUNT(*) AS flights
        FROM {relation_sql(source)}
        {where_clause(context)}
        AND ORIGIN_AIRPORT IN (SELECT ORIGIN_AIRPORT FROM top_origins)
        AND DESTINATION_AIRPORT IN (SELECT DESTINATION_AIRPORT FROM top_destinations)
        GROUP BY 1, 2
    """
    if "WHERE" not in where_clause(context):
        sql = sql.replace("AND ORIGIN_AIRPORT", "WHERE ORIGIN_AIRPORT")
    return query_df_cached(sql, source.token)


def route_sankey(source: DataSource, context: FilterContext, top_n: int = 20) -> pd.DataFrame:
    sql = f"""
        SELECT
            ORIGIN_AIRPORT AS source,
            DESTINATION_AIRPORT AS target,
            COUNT(*) AS flights
        FROM {relation_sql(source)}
        {where_clause(context)}
        GROUP BY 1, 2
        ORDER BY flights DESC
        LIMIT {top_n}
    """
    return query_df_cached(sql, source.token)


def delay_distribution(source: DataSource, context: FilterContext, column: str = "ARRIVAL_DELAY", bins: int = 45) -> pd.DataFrame:
    where = append_condition(where_clause(context), f"COMPLETED_FLIGHT = 1 AND TRY_CAST({sql_identifier(column)} AS DOUBLE) IS NOT NULL")
    sql = f"""
        SELECT TRY_CAST({sql_identifier(column)} AS DOUBLE) AS value
        FROM {relation_sql(source)}
        {where}
        LIMIT 250000
    """
    values = query_df_cached(sql, source.token)["value"].dropna()
    if values.empty:
        return pd.DataFrame(columns=["bin", "count"])
    counts, edges = np.histogram(values, bins=bins)
    return pd.DataFrame({"bin": edges[:-1], "count": counts})


def delay_box_sample(source: DataSource, context: FilterContext, top_n: int = 8) -> pd.DataFrame:
    sql = f"""
        WITH top_airlines AS (
            SELECT AIRLINE_NAME
            FROM {relation_sql(source)}
            {where_clause(context)}
            GROUP BY 1
            ORDER BY COUNT(*) DESC
            LIMIT {top_n}
        )
        SELECT AIRLINE_NAME, ARRIVAL_DELAY
        FROM {relation_sql(source)}
        {where_clause(context)}
        AND AIRLINE_NAME IN (SELECT AIRLINE_NAME FROM top_airlines)
        AND COMPLETED_FLIGHT = 1
        LIMIT 120000
    """
    if "WHERE" not in where_clause(context):
        sql = sql.replace("AND AIRLINE_NAME", "WHERE AIRLINE_NAME")
    return query_df_cached(sql, source.token)


def distance_delay_scatter(source: DataSource, context: FilterContext, top_n: int = 500) -> pd.DataFrame:
    sql = f"""
        SELECT
            ROUTE,
            AVG(DISTANCE) AS avg_distance,
            AVG(CASE WHEN COMPLETED_FLIGHT = 1 THEN ARRIVAL_DELAY END) AS avg_arrival_delay,
            COUNT(*) AS total_flights
        FROM {relation_sql(source)}
        {where_clause(context)}
        GROUP BY 1
        HAVING COUNT(*) >= 50
        ORDER BY total_flights DESC
        LIMIT {top_n}
    """
    return query_df_cached(sql, source.token).fillna(0)


def correlation_matrix(source: DataSource, context: FilterContext) -> pd.DataFrame:
    columns = ["DEPARTURE_DELAY", "ARRIVAL_DELAY", "TAXI_OUT", "TAXI_IN", "SCHEDULED_TIME", "ELAPSED_TIME", "AIR_TIME", "DISTANCE"]
    selected = ", ".join(f"TRY_CAST({column} AS DOUBLE) AS {column}" for column in columns)
    sql = f"""
        SELECT {selected}
        FROM {relation_sql(source)}
        {where_clause(context)}
        LIMIT 200000
    """
    sample = query_df_cached(sql, source.token)
    return sample.corr(numeric_only=True).round(3)


def duplicate_records(source: DataSource, context: FilterContext, columns: list[str]) -> int:
    hash_expr = "HASH(" + ", ".join(sql_identifier(column) for column in columns) + ")"
    sql = f"SELECT COUNT(*) - COUNT(DISTINCT {hash_expr}) FROM {relation_sql(source)} {where_clause(context)}"
    return int(scalar_cached(sql, source.token) or 0)


def approximate_duplicate_records(source: DataSource, context: FilterContext, columns: list[str]) -> int:
    hash_expr = "HASH(" + ", ".join(sql_identifier(column) for column in columns) + ")"
    sql = f"SELECT COUNT(*) - APPROX_COUNT_DISTINCT({hash_expr}) FROM {relation_sql(source)} {where_clause(context)}"
    return max(0, int(scalar_cached(sql, source.token) or 0))


def missing_profile(source: DataSource, context: FilterContext, columns: list[str]) -> pd.DataFrame:
    expressions = [
        f"SUM(CASE WHEN {sql_identifier(column)} IS NULL THEN 1 ELSE 0 END) AS {sql_identifier(column)}"
        for column in columns
    ]
    sql = f"SELECT COUNT(*) AS total_rows, {', '.join(expressions)} FROM {relation_sql(source)} {where_clause(context)}"
    result = query_df_cached(sql, source.token)
    total = int(result.loc[0, "total_rows"] or 0)
    rows = []
    for column in columns:
        missing = int(result.loc[0, column] or 0)
        rows.append({"column": column, "missing_values": missing, "missing_percent": round(missing / total * 100, 2) if total else 0})
    return pd.DataFrame(rows).sort_values("missing_percent", ascending=False)


def data_quality_score(missing: pd.DataFrame, duplicates: int, total_rows: int) -> float:
    missing_penalty = float(missing["missing_percent"].mean()) if not missing.empty else 0
    duplicate_penalty = duplicates / total_rows * 100 if total_rows else 0
    return round(max(0, 100 - missing_penalty - duplicate_penalty), 2)


def column_profile(source: DataSource, context: FilterContext, columns: list[ColumnInfo]) -> pd.DataFrame:
    rows = []
    for column in columns:
        ident = sql_identifier(column.name)
        sql = f"""
            SELECT
                COUNT(*) AS rows,
                SUM(CASE WHEN {ident} IS NULL THEN 1 ELSE 0 END) AS missing,
                APPROX_COUNT_DISTINCT({ident}) AS distinct_values
            FROM {relation_sql(source)}
            {where_clause(context)}
        """
        stats = query_df_cached(sql, source.token).iloc[0]
        rows.append(
            {
                "column": column.name,
                "type": column.duckdb_type,
                "semantic_type": column.semantic_type,
                "missing": int(stats["missing"] or 0),
                "distinct_values": int(stats["distinct_values"] or 0),
            }
        )
    return pd.DataFrame(rows)


def explorer_page(
    source: DataSource,
    context: FilterContext,
    columns: list[str],
    page: int,
    page_size: int,
    sort_column: str | None,
    sort_ascending: bool,
) -> pd.DataFrame:
    projection = ", ".join(sql_identifier(column) for column in columns)
    order = f"ORDER BY {sql_identifier(sort_column)} {'ASC' if sort_ascending else 'DESC'}" if sort_column else ""
    offset = max(page - 1, 0) * page_size
    sql = f"""
        SELECT {projection}
        FROM {relation_sql(source)}
        {where_clause(context)}
        {order}
        LIMIT {page_size}
        OFFSET {offset}
    """
    return query_df_cached(sql, source.token)


def export_frame(source: DataSource, context: FilterContext, columns: list[str]) -> pd.DataFrame:
    projection = ", ".join(sql_identifier(column) for column in columns)
    sql = f"""
        SELECT {projection}
        FROM {relation_sql(source)}
        {where_clause(context)}
        LIMIT {MAX_EXPORT_ROWS}
    """
    return query_df_cached(sql, source.token)


def anomaly_detection(series: pd.DataFrame, value_column: str = "avg_arrival_delay") -> pd.DataFrame:
    if series.empty or value_column not in series:
        return pd.DataFrame()
    df = series.copy()
    mean = df[value_column].mean()
    std = df[value_column].std(ddof=0)
    df["z_score"] = 0 if std == 0 or pd.isna(std) else ((df[value_column] - mean) / std).round(2)
    df["is_anomaly"] = df["z_score"].abs() >= 2
    return df


def trend_summary(series: pd.DataFrame, value_column: str = "total_flights") -> dict[str, Any]:
    if len(series) < 2 or value_column not in series:
        return {"direction": "Insufficient data", "slope": 0.0, "change_percent": 0.0}
    y = series[value_column].astype(float).to_numpy()
    x = np.arange(len(y))
    slope = float(np.polyfit(x, y, 1)[0])
    first = y[0] if y[0] else 1
    change = float((y[-1] - y[0]) / first * 100)
    direction = "Increasing" if slope > 0 else "Decreasing" if slope < 0 else "Flat"
    return {"direction": direction, "slope": round(slope, 4), "change_percent": round(change, 2)}


def forecast(series: pd.DataFrame, value_column: str = "total_flights", periods: int = 6) -> pd.DataFrame:
    if len(series) < 2 or value_column not in series:
        return pd.DataFrame()
    y = series[value_column].astype(float).to_numpy()
    x = np.arange(len(y))
    slope, intercept = np.polyfit(x, y, 1)
    future_x = np.arange(len(y), len(y) + periods)
    return pd.DataFrame({"period_index": future_x, "forecast": np.maximum(0, intercept + slope * future_x).round(2)})


def statistical_summary(source: DataSource, context: FilterContext) -> pd.DataFrame:
    columns = ["ARRIVAL_DELAY", "DEPARTURE_DELAY", "DISTANCE", "TAXI_OUT", "TAXI_IN", "AIR_TIME"]
    expressions = []
    for column in columns:
        ident = sql_identifier(column)
        expressions.extend(
            [
                f"AVG({ident}) AS {column}_mean",
                f"MEDIAN({ident}) AS {column}_median",
                f"STDDEV({ident}) AS {column}_stddev",
                f"MIN({ident}) AS {column}_min",
                f"MAX({ident}) AS {column}_max",
            ]
        )
    sql = f"SELECT {', '.join(expressions)} FROM {relation_sql(source)} {where_clause(context)}"
    row = query_df_cached(sql, source.token).iloc[0].fillna(0)
    output = []
    for column in columns:
        output.append(
            {
                "metric": column,
                "mean": round(float(row[f"{column}_mean"]), 2),
                "median": round(float(row[f"{column}_median"]), 2),
                "stddev": round(float(row[f"{column}_stddev"]), 2),
                "min": round(float(row[f"{column}_min"]), 2),
                "max": round(float(row[f"{column}_max"]), 2),
            }
        )
    return pd.DataFrame(output)
