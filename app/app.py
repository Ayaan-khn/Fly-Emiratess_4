from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
import streamlit as st

from analytics import (
    anomaly_detection,
    approximate_duplicate_records,
    airport_performance,
    airport_traffic_matrix,
    cancellation_reasons,
    category_delay,
    column_profile,
    correlation_matrix,
    data_quality_score,
    delay_box_sample,
    delay_distribution,
    delay_reason_breakdown,
    destination_airports,
    distance_delay_scatter,
    duplicate_records,
    explorer_page,
    export_frame,
    filtered_records,
    flight_kpis,
    forecast,
    missing_profile,
    monthly_trends,
    period_metrics,
    route_performance,
    route_sankey,
    seasonal_heatmap,
    statistical_summary,
    status_by_airline,
    top_categories,
    total_records,
    trend_summary,
    weekday_trends,
)
from charts import (
    airline_status_stacked,
    anomaly_chart,
    airport_map,
    airport_scatter,
    cancellation_pie,
    cancellations_over_time,
    correlation_heatmap,
    delay_box,
    delay_distribution as delay_distribution_chart,
    delay_over_time,
    delay_reason_donut,
    distance_delay_scatter as distance_delay_scatter_chart,
    empty_chart,
    flights_over_time,
    monthly_combo,
    route_sankey as route_sankey_chart,
    route_treemap,
    seasonal_heatmap as seasonal_heatmap_chart,
    top_bar,
    traffic_matrix,
    weekday_bar,
)
from config import DEFAULT_PAGE_SIZE, MAX_EXPORT_ROWS, THEMES
from data_loader import ColumnInfo, DataSource, discover_sources, get_schema, polars_lazy_schema, save_uploaded_file
from filters import (
    FilterContext,
    active_context,
    init_filter_state,
    render_active_filter_chips,
    render_cascading_filters,
    update_chart_filter_from_event,
)
from insights import generate_insights
from theme import apply_theme
from utils import csv_bytes, excel_bytes, human_number, pdf_snapshot_bytes, percentage, setup_logging


REQUIRED_FLIGHT_COLUMNS = {
    "FLIGHT_DATE",
    "AIRLINE_NAME",
    "ORIGIN_AIRPORT",
    "ORIGIN_AIRPORT_NAME",
    "ORIGIN_CITY",
    "ORIGIN_STATE",
    "DESTINATION_AIRPORT",
    "DESTINATION_AIRPORT_NAME",
    "DESTINATION_CITY",
    "ROUTE",
    "ARRIVAL_DELAY",
    "DEPARTURE_DELAY",
    "DISTANCE",
    "IS_ON_TIME_ARRIVAL",
    "IS_ARRIVAL_DELAYED_15",
    "IS_CANCELLED",
    "IS_DIVERTED",
    "COMPLETED_FLIGHT",
}


setup_logging()
st.set_page_config(page_title="Airline Operations Command Center", layout="wide", initial_sidebar_state="expanded")
init_filter_state()


def choose_source() -> DataSource | None:
    sources = discover_sources()
    uploaded = st.sidebar.file_uploader("Upload CSV, Parquet, or Excel", type=["csv", "parquet", "xlsx", "xls"])
    if uploaded is not None:
        try:
            return save_uploaded_file(uploaded)
        except Exception as exc:
            st.sidebar.error(f"Upload failed: {exc}")

    if not sources:
        return None

    labels = [source.label for source in sources]
    default_index = next((i for i, source in enumerate(sources) if "flights_cleaned.parquet" in source.label), 0)
    selected = st.sidebar.selectbox("Dataset", labels, index=default_index)
    return sources[labels.index(selected)]


def schema_names(schema: list[ColumnInfo]) -> list[str]:
    return [column.name for column in schema]


def validate_flight_schema(schema: list[ColumnInfo]) -> list[str]:
    available = set(schema_names(schema))
    return sorted(REQUIRED_FLIGHT_COLUMNS - available)


def categorical_columns(schema: list[ColumnInfo]) -> list[str]:
    return [column.name for column in schema if column.semantic_type in {"categorical", "date"}]


def metric_delta(periods: pd.DataFrame, column: str) -> str | None:
    if periods.empty or len(periods) < 2 or column not in periods:
        return None
    previous = float(periods.iloc[-2][column] or 0)
    current = float(periods.iloc[-1][column] or 0)
    if previous == 0:
        return None
    return f"{((current - previous) / previous * 100):+.1f}% vs prior period"


def selectable_chart(fig: Any, key: str, filter_column: str | None = None, axis: str = "x") -> None:
    try:
        event = st.plotly_chart(
            fig,
            width="stretch",
            key=key,
            on_select="rerun",
            selection_mode=("points", "box", "lasso"),
        )
        if update_chart_filter_from_event(event, filter_column, axis=axis):
            st.rerun()
    except TypeError:
        st.plotly_chart(fig, width="stretch", key=key)


def section_header(title: str, caption: str) -> None:
    st.markdown(f'<div class="section-title">{title}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="section-caption">{caption}</div>', unsafe_allow_html=True)


def render_kpi_cards(kpis: dict[str, Any], monthly: pd.DataFrame, total_rows: int, remaining_rows: int, quality: float) -> None:
    filtered_out = max(total_rows - remaining_rows, 0)
    row1 = st.columns(4)
    row1[0].metric("Total Flights", human_number(kpis["total_flights"]), metric_delta(monthly, "total_flights"))
    row1[1].metric("On-Time Flights", human_number(kpis["on_time_flights"]), percentage(kpis["on_time_percentage"]))
    row1[2].metric("Delayed Flights", human_number(kpis["delayed_flights"]), percentage(kpis["delay_percentage"]))
    row1[3].metric("Cancelled Flights", human_number(kpis["cancelled_flights"]), percentage(kpis["cancel_percentage"]))

    row2 = st.columns(4)
    row2[0].metric("Average Arrival Delay", f"{float(kpis['avg_arrival_delay']):.2f} min", metric_delta(monthly, "avg_arrival_delay"))
    row2[1].metric("Most Active Airline", str(kpis["most_active_airline"]), percentage(kpis["most_active_airline_share"]))
    row2[2].metric("Most Active Airport", str(kpis["most_active_airport"]), percentage(kpis["most_active_airport_share"]))
    row2[3].metric("Data Quality Score", percentage(quality), f"{human_number(filtered_out)} filtered out")


def render_insights_panel(source: DataSource, context: FilterContext) -> None:
    section_header("Key Insights", "Automatically generated from active filters and current operational performance.")
    insights = generate_insights(source, context)
    cols = st.columns(2)
    for index, insight in enumerate(insights):
        cols[index % 2].markdown(f'<div class="insight-card">{insight}</div>', unsafe_allow_html=True)


with st.sidebar:
    theme_name = st.radio("Theme", list(THEMES), horizontal=True)
theme = apply_theme(theme_name)

st.markdown(
    """
    <div class="hero-shell">
      <div class="hero-title">Airline Operations Command Center</div>
      <div class="hero-subtitle">Executive performance monitoring for flight reliability, delays, cancellations, airports, and routes.</div>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    source = choose_source()

if source is None:
    st.error("No supported dataset found. Add CSV, Parquet, or Excel files under the data folder.")
    st.stop()

schema = get_schema(source.label, str(source.path), source.extension, source.token)
missing_required = validate_flight_schema(schema)
if missing_required:
    st.error("The selected dataset is missing required flight analytics columns.")
    st.write(pd.DataFrame({"missing_column": missing_required}))
    st.stop()

available_columns = schema_names(schema)
cat_cols = categorical_columns(schema)

with st.sidebar:
    st.caption(f"Source: {source.label}")
    st.caption("Engine: DuckDB SQL + Polars LazyFrame schema")
    nav = st.radio(
        "Navigation",
        [
            "Executive Dashboard",
            "Flight Trends",
            "Airline & Route Performance",
            "Airport Network",
            "Delay & Cancellation Analytics",
            "Advanced Analytics",
            "Data Overview",
            "Data Explorer & Reporting",
        ],
    )
    st.divider()
    date_range: tuple[date, date] | None = None
    selected_dates = st.date_input("Flight Date Range", value=())
    if isinstance(selected_dates, tuple) and len(selected_dates) == 2:
        date_range = selected_dates
    search_columns = st.multiselect("Search Columns", cat_cols, default=[col for col in ["AIRLINE_NAME", "ORIGIN_AIRPORT_NAME", "DESTINATION_AIRPORT_NAME", "ROUTE"] if col in cat_cols])
    search_term = st.text_input("Search")

base_context = active_context("FLIGHT_DATE", date_range, search_columns, search_term)
render_cascading_filters(source, schema, base_context)
context = active_context("FLIGHT_DATE", date_range, search_columns, search_term)

with st.spinner("Running optimized DuckDB queries..."):
    total = total_records(source)
    remaining = filtered_records(source, context)
    kpis = flight_kpis(source, context)
    monthly = monthly_trends(source, context)
    missing = missing_profile(source, context, available_columns[:30])
    duplicate_estimate = approximate_duplicate_records(source, context, available_columns)
    quality = data_quality_score(missing, duplicate_estimate, remaining)

render_kpi_cards(kpis, monthly, total, remaining, quality)
render_active_filter_chips()

if nav == "Executive Dashboard":
    render_insights_panel(source, context)

    left, right = st.columns([1.25, 1])
    with left:
        section_header("Flights Over Time", "How total traffic changes across the selected operating period.")
        periods = period_metrics(source, context, "month")
        selectable_chart(flights_over_time(periods, theme), "exec_flights_over_time")
    with right:
        section_header("Delay Reason Breakdown", "Which operational delay categories consume the most delay minutes.")
        reasons = delay_reason_breakdown(source, context)
        selectable_chart(delay_reason_donut(reasons, theme), "exec_delay_reason")

    left, right = st.columns(2)
    with left:
        section_header("Airline Status Mix", "How on-time, delayed, cancelled, and diverted flights compare by airline.")
        status = status_by_airline(source, context, 12)
        selectable_chart(airline_status_stacked(status, theme), "exec_status_airline", filter_column="AIRLINE_NAME", axis="y")
    with right:
        section_header("Monthly Reliability", "Volume and average delay by calendar month.")
        selectable_chart(monthly_combo(monthly, theme), "exec_monthly")

elif nav == "Flight Trends":
    periods = period_metrics(source, context, "month")
    left, right = st.columns(2)
    with left:
        section_header("Flights Over Time", "Monthly traffic volume.")
        selectable_chart(flights_over_time(periods, theme), "trend_flights")
    with right:
        section_header("Delays Over Time", "Average arrival delay and delayed-flight volume.")
        selectable_chart(delay_over_time(periods, theme), "trend_delay")

    left, right = st.columns(2)
    with left:
        section_header("Cancellations Over Time", "Cancelled-flight trend by month.")
        selectable_chart(cancellations_over_time(periods, theme), "trend_cancel")
    with right:
        section_header("Day Of Week Trends", "Traffic and delay pressure by weekday.")
        days = weekday_trends(source, context)
        selectable_chart(weekday_bar(days, theme), "trend_weekday")

    section_header("Seasonal Heatmap", "Month-by-weekday operating pattern for traffic volume.")
    heatmap = seasonal_heatmap(source, context, "flights")
    selectable_chart(seasonal_heatmap_chart(heatmap, theme), "trend_seasonality")

elif nav == "Airline & Route Performance":
    top_n = st.slider("Top N", 5, 40, 15)
    left, right = st.columns(2)
    with left:
        section_header("Flights By Airline", "Which airlines operate the most flights.")
        airlines = top_categories(source, context, "AIRLINE_NAME", top_n)
        selectable_chart(top_bar(airlines, "records", "category", theme, height=480), "airline_volume", filter_column="AIRLINE_NAME", axis="y")
    with right:
        section_header("Worst Airlines By Delay", "High-volume airlines ranked by average arrival delay.")
        worst_airlines = category_delay(source, context, "AIRLINE_NAME", top_n, min_flights=1_000)
        selectable_chart(top_bar(worst_airlines, "avg_arrival_delay", "category", theme, color="delay_rate", height=480), "airline_delay", filter_column="AIRLINE_NAME", axis="y")

    left, right = st.columns(2)
    routes = route_performance(source, context, 30, 100)
    with left:
        section_header("Route Performance", "Routes with the highest average delay among meaningful traffic lanes.")
        st.dataframe(routes, width="stretch", hide_index=True)
    with right:
        section_header("Route Traffic Treemap", "How route volume and delay concentrate across city pairs.")
        selectable_chart(route_treemap(routes, theme), "route_treemap")

    section_header("Route Flow Sankey", "Top origin-to-destination airport flows.")
    sankey = route_sankey(source, context, 25)
    selectable_chart(route_sankey_chart(sankey, theme), "route_sankey")

elif nav == "Airport Network":
    top_n = st.slider("Top Airports", 10, 60, 25)
    airports = airport_performance(source, context, top_n, min_flights=500)
    destinations = destination_airports(source, context, top_n)

    left, right = st.columns(2)
    with left:
        section_header("Top Origin Airports", "Busiest departure airports.")
        origin_df = airports.rename(columns={"airport_name": "category", "total_flights": "records"})
        selectable_chart(top_bar(origin_df, "records", "category", theme, height=520), "airport_origin", filter_column="ORIGIN_AIRPORT_NAME", axis="y")
    with right:
        section_header("Top Destination Airports", "Busiest arrival airports.")
        dest_df = destinations.rename(columns={"airport_name": "category", "total_flights": "records"})
        selectable_chart(top_bar(dest_df, "records", "category", theme, height=520), "airport_destination", filter_column="DESTINATION_AIRPORT_NAME", axis="y")

    left, right = st.columns(2)
    with left:
        section_header("Airport Performance Scatter", "Which airports combine high volume with high delay.")
        selectable_chart(airport_scatter(airports, theme), "airport_scatter", filter_column="ORIGIN_AIRPORT_NAME")
    with right:
        section_header("Geographic Flight Map", "Airport traffic and delay by location.")
        selectable_chart(airport_map(airports, theme), "airport_map", filter_column="ORIGIN_AIRPORT_NAME")

    section_header("Airport Traffic Heatmap", "Top origin-destination airport pair density.")
    matrix = airport_traffic_matrix(source, context, 12)
    selectable_chart(traffic_matrix(matrix, theme), "airport_matrix")

elif nav == "Delay & Cancellation Analytics":
    left, right = st.columns(2)
    with left:
        section_header("Delay Distribution", "How arrival delays are distributed across completed flights.")
        dist = delay_distribution(source, context, "ARRIVAL_DELAY")
        selectable_chart(delay_distribution_chart(dist, theme), "delay_hist")
    with right:
        section_header("Arrival Delay Box Plot", "Delay spread by major airline.")
        box = delay_box_sample(source, context)
        selectable_chart(delay_box(box, theme), "delay_box", filter_column="AIRLINE_NAME", axis="x")

    left, right = st.columns(2)
    with left:
        section_header("Delay Reason Breakdown", "Recorded delay minutes by cause.")
        reasons = delay_reason_breakdown(source, context)
        selectable_chart(delay_reason_donut(reasons, theme), "delay_reason")
    with right:
        section_header("Cancellation Reasons", "Why flights were cancelled.")
        cancellations = cancellation_reasons(source, context)
        selectable_chart(cancellation_pie(cancellations, theme), "cancel_reason")

    section_header("Distance Versus Delay", "Whether longer routes show stronger delay pressure.")
    scatter = distance_delay_scatter(source, context)
    selectable_chart(distance_delay_scatter_chart(scatter, theme), "distance_delay", filter_column="ROUTE")

elif nav == "Advanced Analytics":
    periods = period_metrics(source, context, "month")
    anomalies = anomaly_detection(periods, "avg_arrival_delay")
    trend = trend_summary(periods, "total_flights")
    future = forecast(periods, "total_flights")

    cols = st.columns(4)
    cols[0].metric("Trend Direction", trend["direction"])
    cols[1].metric("Trend Slope", trend["slope"])
    cols[2].metric("Traffic Change", percentage(trend["change_percent"]))
    cols[3].metric("Anomaly Months", human_number(int(anomalies["is_anomaly"].sum()) if not anomalies.empty else 0))

    left, right = st.columns(2)
    with left:
        section_header("Anomaly Detection", "Months with unusually high or low delay behavior.")
        selectable_chart(anomaly_chart(anomalies, theme), "advanced_anomaly")
    with right:
        section_header("Traffic Forecast", "Simple trend-based forecast for future flight volume.")
        selectable_chart(forecastcd (periods.reset_index(drop=True), future, theme), "advanced_forecast")

    left, right = st.columns(2)
    with left:
        section_header("Correlation Heatmap", "Operational relationships between delay, taxi, time, and distance metrics.")
        corr = correlation_matrix(source, context)
        selectable_chart(correlation_heatmap(corr, theme), "advanced_corr")
    with right:
        section_header("Statistical Summary", "Distribution statistics for key operational measures.")
        stats = statistical_summary(source, context)
        st.dataframe(stats, width="stretch", hide_index=True)

elif nav == "Data Overview":
    section_header("Data Quality Overview", "Schema, missing values, duplicates, and column profiling.")
    overview = pd.DataFrame(
        {
            "item": ["Source", "Records Remaining", "Records Filtered Out", "Columns", "Approx Duplicate Records"],
            "value": [source.label, f"{remaining:,}", f"{max(total - remaining, 0):,}", len(schema), f"{duplicate_estimate:,}"],
        }
    )
    st.dataframe(overview, width="stretch", hide_index=True)
    if st.button("Run Exact Duplicate Check", help="Computes a full-row hash across the active filtered dataset. Use only when needed."):
        with st.spinner("Computing exact duplicate records with DuckDB..."):
            exact_duplicates = duplicate_records(source, context, available_columns)
        st.metric("Exact Duplicate Records", f"{exact_duplicates:,}")

    left, right = st.columns(2)
    with left:
        section_header("Missing Values", "Null coverage for the first 30 columns.")
        st.dataframe(missing, width="stretch", hide_index=True)
    with right:
        section_header("Column Profiling", "Type and cardinality profile.")
        profile = column_profile(source, context, schema[:25])
        st.dataframe(profile, width="stretch", hide_index=True)

    section_header("Data Dictionary", "DuckDB and Polars type detection.")
    dictionary = pd.DataFrame([column.__dict__ for column in schema])
    polars_schema = polars_lazy_schema(source)
    dictionary["polars_type"] = dictionary["name"].map(polars_schema).fillna("")
    st.dataframe(dictionary, width="stretch", hide_index=True)

else:
    section_header("Data Explorer", "Server-side pagination, sorting, search, active filters, and exports.")
    selected_columns = st.multiselect("Columns", available_columns, default=available_columns[:14])
    col1, col2, col3, col4 = st.columns(4)
    page_size = col1.selectbox("Page Size", [25, 50, 100, 250, 500], index=[25, 50, 100, 250, 500].index(DEFAULT_PAGE_SIZE))
    page = col2.number_input("Page", min_value=1, value=1, step=1)
    sort_column = col3.selectbox("Sort Column", ["None", *selected_columns])
    sort_ascending = col4.toggle("Ascending", value=True)

    page_df = explorer_page(source, context, selected_columns, int(page), int(page_size), None if sort_column == "None" else sort_column, sort_ascending)
    st.dataframe(page_df, width="stretch", hide_index=True)

    section_header("Reporting Exports", f"Exports are generated from current filters and capped at {MAX_EXPORT_ROWS:,} rows.")
    export_df = export_frame(source, context, selected_columns)
    e1, e2, e3 = st.columns(3)
    e1.download_button("Export CSV", csv_bytes(export_df), "filtered_flights.csv", "text/csv", use_container_width=True)
    e2.download_button("Export Excel", excel_bytes(export_df), "filtered_flights.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
    pdf_metrics = {
        "Records Remaining": f"{remaining:,}",
        "Records Filtered Out": f"{max(total - remaining, 0):,}",
        "On-Time Rate": percentage(kpis["on_time_percentage"]),
        "Delay Rate": percentage(kpis["delay_percentage"]),
        "Data Quality": percentage(quality),
    }
    e3.download_button(
        "Export PDF Snapshot",
        pdf_snapshot_bytes("Airline Operations Snapshot", pdf_metrics, export_df),
        "airline_operations_snapshot.pdf",
        "application/pdf",
        use_container_width=True,
    )
