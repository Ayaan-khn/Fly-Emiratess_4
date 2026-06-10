from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from config import DAY_ORDER, MONTH_ORDER, Theme


def layout(fig: go.Figure, theme: Theme, height: int = 390) -> go.Figure:
    fig.update_layout(
        template=theme.plotly_template,
        colorway=list(theme.colors),
        height=height,
        margin=dict(l=20, r=20, t=46, b=34),
        paper_bgcolor=theme.surface,
        plot_bgcolor=theme.surface,
        font=dict(family="Inter, Segoe UI, Arial, sans-serif", size=12, color=theme.text),
        legend_title_text="",
        hovermode="closest",
    )
    fig.update_xaxes(gridcolor=theme.border, zeroline=False)
    fig.update_yaxes(gridcolor=theme.border, zeroline=False)
    return fig


def flights_over_time(df: pd.DataFrame, theme: Theme) -> go.Figure:
    fig = px.area(df, x="period", y="total_flights", labels={"period": "Period", "total_flights": "Flights"})
    fig.update_traces(line=dict(color=theme.primary, width=3), fillcolor=f"rgba(37,99,235,.18)")
    return layout(fig, theme, 380)


def delay_over_time(df: pd.DataFrame, theme: Theme) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df["period"], y=df["avg_arrival_delay"], mode="lines+markers", name="Avg Arrival Delay"))
    fig.add_trace(go.Bar(x=df["period"], y=df["delayed_flights"], name="Delayed Flights", yaxis="y2", opacity=.42))
    fig.update_layout(yaxis2=dict(overlaying="y", side="right", showgrid=False, title="Delayed Flights"))
    return layout(fig, theme, 400)


def cancellations_over_time(df: pd.DataFrame, theme: Theme) -> go.Figure:
    fig = px.bar(df, x="period", y="cancelled_flights", labels={"period": "Period", "cancelled_flights": "Cancelled Flights"})
    fig.update_traces(marker_color=theme.danger)
    return layout(fig, theme, 360)


def top_bar(df: pd.DataFrame, x: str, y: str, theme: Theme, color: str | None = None, height: int = 430) -> go.Figure:
    plot_df = df.sort_values(x, ascending=True)
    fig = px.bar(
        plot_df,
        x=x,
        y=y,
        orientation="h",
        color=color,
        color_continuous_scale="RdYlGn_r" if color else None,
        labels={x: x.replace("_", " ").title(), y: ""},
    )
    return layout(fig, theme, height)


def airline_status_stacked(df: pd.DataFrame, theme: Theme) -> go.Figure:
    fig = go.Figure()
    for column, name, color in [
        ("on_time", "On-Time", theme.secondary),
        ("delayed", "Delayed", theme.accent),
        ("cancelled", "Cancelled", theme.danger),
        ("diverted", "Diverted", theme.primary),
    ]:
        fig.add_trace(go.Bar(y=df["AIRLINE_NAME"], x=df[column], name=name, orientation="h", marker_color=color))
    fig.update_layout(barmode="stack")
    return layout(fig, theme, max(420, len(df) * 30 + 110))


def delay_reason_donut(df: pd.DataFrame, theme: Theme) -> go.Figure:
    fig = px.pie(df, names="reason", values="delay_minutes", hole=.55, color_discrete_sequence=list(theme.colors))
    return layout(fig, theme, 380)


def cancellation_pie(df: pd.DataFrame, theme: Theme) -> go.Figure:
    fig = px.pie(df, names="reason", values="records", color_discrete_sequence=list(theme.colors))
    return layout(fig, theme, 360)


def monthly_combo(df: pd.DataFrame, theme: Theme) -> go.Figure:
    plot_df = df.copy()
    plot_df["MONTH_NAME"] = pd.Categorical(plot_df["MONTH_NAME"], MONTH_ORDER, ordered=True)
    plot_df = plot_df.sort_values("MONTH_NAME")
    fig = go.Figure()
    fig.add_trace(go.Bar(x=plot_df["MONTH_NAME"], y=plot_df["total_flights"], name="Flights"))
    fig.add_trace(go.Scatter(x=plot_df["MONTH_NAME"], y=plot_df["avg_arrival_delay"], mode="lines+markers", name="Avg Delay", yaxis="y2"))
    fig.update_layout(yaxis2=dict(overlaying="y", side="right", showgrid=False, title="Avg Delay"))
    return layout(fig, theme, 400)


def weekday_bar(df: pd.DataFrame, theme: Theme) -> go.Figure:
    plot_df = df.copy()
    plot_df["DAY_NAME"] = pd.Categorical(plot_df["DAY_NAME"], DAY_ORDER, ordered=True)
    plot_df = plot_df.sort_values("DAY_NAME")
    fig = px.bar(
        plot_df,
        x="DAY_NAME",
        y="total_flights",
        color="avg_arrival_delay",
        color_continuous_scale="YlOrRd",
        labels={"DAY_NAME": "Day", "total_flights": "Flights"},
    )
    return layout(fig, theme, 360)


def seasonal_heatmap(df: pd.DataFrame, theme: Theme) -> go.Figure:
    pivot = df.pivot_table(index="DAY_NAME", columns="MONTH_NAME", values="value", aggfunc="sum").reindex(index=DAY_ORDER, columns=MONTH_ORDER)
    fig = px.imshow(pivot, aspect="auto", color_continuous_scale="Blues", labels=dict(color="Value"))
    return layout(fig, theme, 430)


def traffic_matrix(df: pd.DataFrame, theme: Theme) -> go.Figure:
    pivot = df.pivot_table(index="origin", columns="destination", values="flights", aggfunc="sum").fillna(0)
    fig = px.imshow(pivot, aspect="auto", color_continuous_scale="Blues", labels=dict(color="Flights"))
    return layout(fig, theme, 520)


def delay_distribution(df: pd.DataFrame, theme: Theme) -> go.Figure:
    fig = px.bar(df, x="bin", y="count", labels={"bin": "Arrival Delay", "count": "Flights"})
    fig.update_traces(marker_color=theme.primary)
    return layout(fig, theme, 360)


def delay_box(df: pd.DataFrame, theme: Theme) -> go.Figure:
    fig = px.box(df, x="AIRLINE_NAME", y="ARRIVAL_DELAY", points=False, labels={"AIRLINE_NAME": "Airline", "ARRIVAL_DELAY": "Arrival Delay"})
    fig.update_xaxes(tickangle=-35)
    return layout(fig, theme, 460)


def route_treemap(df: pd.DataFrame, theme: Theme) -> go.Figure:
    fig = px.treemap(df, path=["ORIGIN_CITY", "DESTINATION_CITY", "ROUTE"], values="total_flights", color="avg_arrival_delay", color_continuous_scale="YlOrRd")
    return layout(fig, theme, 520)


def route_sankey(df: pd.DataFrame, theme: Theme) -> go.Figure:
    labels = sorted(set(df["source"]).union(set(df["target"])))
    index = {label: i for i, label in enumerate(labels)}
    fig = go.Figure(
        go.Sankey(
            node=dict(label=labels, pad=14, thickness=16, color=theme.primary),
            link=dict(
                source=[index[value] for value in df["source"]],
                target=[index[value] for value in df["target"]],
                value=df["flights"],
                color="rgba(96,165,250,.32)",
            ),
        )
    )
    return layout(fig, theme, 520)


def airport_scatter(df: pd.DataFrame, theme: Theme) -> go.Figure:
    fig = px.scatter(
        df,
        x="total_flights",
        y="avg_arrival_delay",
        size="total_flights",
        color="on_time_rate",
        hover_name="airport_name",
        color_continuous_scale="RdYlGn",
        labels={"total_flights": "Flights", "avg_arrival_delay": "Avg Arrival Delay", "on_time_rate": "On-Time Rate"},
    )
    return layout(fig, theme, 430)


def airport_map(df: pd.DataFrame, theme: Theme) -> go.Figure:
    fig = px.scatter_map(
        df,
        lat="lat",
        lon="lon",
        size="total_flights",
        color="avg_arrival_delay",
        hover_name="airport_name",
        hover_data=["airport_code", "city", "state", "total_flights", "on_time_rate"],
        color_continuous_scale="YlOrRd",
        zoom=3,
        height=520,
    )
    fig.update_layout(map_style="carto-positron" if theme.name == "Light" else "carto-darkmatter")
    return layout(fig, theme, 520)


def distance_delay_scatter(df: pd.DataFrame, theme: Theme) -> go.Figure:
    fig = px.scatter(
        df,
        x="avg_distance",
        y="avg_arrival_delay",
        size="total_flights",
        hover_name="ROUTE",
        color="total_flights",
        color_continuous_scale="Blues",
        labels={"avg_distance": "Average Distance", "avg_arrival_delay": "Average Arrival Delay"},
    )
    return layout(fig, theme, 420)


def correlation_heatmap(df: pd.DataFrame, theme: Theme) -> go.Figure:
    fig = px.imshow(df, text_auto=True, aspect="auto", zmin=-1, zmax=1, color_continuous_scale="RdBu")
    return layout(fig, theme, 520)


def anomaly_chart(df: pd.DataFrame, theme: Theme) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df["period"], y=df["avg_arrival_delay"], mode="lines+markers", name="Avg Delay"))
    anomalies = df[df["is_anomaly"]]
    if not anomalies.empty:
        fig.add_trace(
            go.Scatter(
                x=anomalies["period"],
                y=anomalies["avg_arrival_delay"],
                mode="markers",
                marker=dict(color=theme.danger, size=13, symbol="x"),
                name="Anomaly",
            )
        )
    return layout(fig, theme, 390)


def forecast_chart(history: pd.DataFrame, forecast_df: pd.DataFrame, theme: Theme) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=history.index, y=history["total_flights"], mode="lines+markers", name="Actual Flights"))
    if not forecast_df.empty:
        fig.add_trace(
            go.Scatter(
                x=forecast_df["period_index"],
                y=forecast_df["forecast"],
                mode="lines+markers",
                line=dict(dash="dash"),
                name="Forecast",
            )
        )
    return layout(fig, theme, 390)


def empty_chart(message: str, theme: Theme) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=message, x=.5, y=.5, showarrow=False, font=dict(size=16, color=theme.muted))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return layout(fig, theme, 320)
