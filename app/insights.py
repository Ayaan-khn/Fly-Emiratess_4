from __future__ import annotations

import pandas as pd

from analytics import (
    airport_performance,
    category_delay,
    delay_reason_breakdown,
    flight_kpis,
    monthly_trends,
    route_performance,
    top_categories,
    trend_summary,
    weekday_trends,
)
from data_loader import DataSource
from filters import FilterContext
from utils import human_number, percentage


def first_value(df: pd.DataFrame, column: str, default: str = "N/A") -> str:
    return str(df.iloc[0][column]) if not df.empty and column in df else default


def generate_insights(source: DataSource, context: FilterContext) -> list[str]:
    insights: list[str] = []
    kpis = flight_kpis(source, context)
    total = float(kpis.get("total_flights", 0) or 0)

    if total <= 0:
        return ["No records match the active filter selection."]

    insights.append(
        f"{kpis['most_active_airline']} handled {percentage(kpis['most_active_airline_share'])} of filtered flight volume."
    )
    insights.append(
        f"{kpis['most_active_airport']} is the busiest origin airport with {percentage(kpis['most_active_airport_share'])} of departures."
    )
    insights.append(
        f"On-time arrival performance is {percentage(kpis['on_time_percentage'])}, while delayed arrivals account for {percentage(kpis['delay_percentage'])}."
    )
    insights.append(
        f"Cancellation rate is {percentage(kpis['cancel_percentage'])}, representing {human_number(kpis['cancelled_flights'])} cancelled flights."
    )
    insights.append(
        f"Average arrival delay is {float(kpis['avg_arrival_delay'] or 0):.2f} minutes across completed flights."
    )

    airlines_by_delay = category_delay(source, context, "AIRLINE_NAME", top_n=5, min_flights=1_000)
    if not airlines_by_delay.empty:
        worst = airlines_by_delay.iloc[0]
        best = airlines_by_delay.sort_values("on_time_rate", ascending=False).iloc[0]
        insights.append(
            f"{worst['category']} has the highest average arrival delay among high-volume airlines at {float(worst['avg_arrival_delay']):.2f} minutes."
        )
        insights.append(
            f"{best['category']} leads high-volume airline reliability with an on-time rate of {percentage(best['on_time_rate'])}."
        )

    airports = airport_performance(source, context, top_n=25, min_flights=1_000)
    if not airports.empty:
        busiest_airport = airports.sort_values("total_flights", ascending=False).iloc[0]
        delayed_airport = airports.sort_values("avg_arrival_delay", ascending=False).iloc[0]
        insights.append(
            f"{busiest_airport['airport_name']} is the busiest origin airport with {human_number(busiest_airport['total_flights'])} flights."
        )
        insights.append(
            f"{delayed_airport['airport_name']} shows the highest average arrival delay among major airports at {float(delayed_airport['avg_arrival_delay']):.2f} minutes."
        )

    routes = route_performance(source, context, top_n=20, min_flights=100)
    if not routes.empty:
        busiest_route = routes.sort_values("total_flights", ascending=False).iloc[0]
        worst_route = routes.sort_values("avg_arrival_delay", ascending=False).iloc[0]
        best_route = routes.sort_values("on_time_rate", ascending=False).iloc[0]
        insights.append(
            f"{busiest_route['ROUTE']} is the highest-traffic route with {human_number(busiest_route['total_flights'])} flights."
        )
        insights.append(
            f"{best_route['ROUTE']} is the strongest route by on-time rate at {percentage(best_route['on_time_rate'])}."
        )
        insights.append(
            f"{worst_route['ROUTE']} has the highest average route delay at {float(worst_route['avg_arrival_delay']):.2f} minutes."
        )

    days = weekday_trends(source, context)
    if not days.empty:
        busiest_day = days.sort_values("total_flights", ascending=False).iloc[0]
        worst_day = days.sort_values("avg_arrival_delay", ascending=False).iloc[0]
        insights.append(
            f"{busiest_day['DAY_NAME']} has the highest traffic volume with {human_number(busiest_day['total_flights'])} flights."
        )
        insights.append(
            f"{worst_day['DAY_NAME']} has the highest average arrival delay at {float(worst_day['avg_arrival_delay']):.2f} minutes."
        )

    months = monthly_trends(source, context)
    if not months.empty:
        peak_month = months.sort_values("total_flights", ascending=False).iloc[0]
        delay_month = months.sort_values("avg_arrival_delay", ascending=False).iloc[0]
        trend = trend_summary(months, "total_flights")
        insights.append(
            f"{peak_month['MONTH_NAME']} is the peak traffic month with {human_number(peak_month['total_flights'])} flights."
        )
        insights.append(
            f"{delay_month['MONTH_NAME']} has the highest average arrival delay at {float(delay_month['avg_arrival_delay']):.2f} minutes."
        )
        insights.append(
            f"Traffic trend is {trend['direction'].lower()} across the selected period with {percentage(trend['change_percent'])} period change."
        )

    reasons = delay_reason_breakdown(source, context)
    if not reasons.empty:
        leading_reason = reasons.iloc[0]
        insights.append(
            f"{leading_reason['reason']} is the largest recorded delay driver, contributing {percentage(leading_reason['share'])} of tracked delay minutes."
        )

    time_of_day = top_categories(source, context, "TIME_OF_DAY", 6)
    if not time_of_day.empty:
        busiest_time = time_of_day.iloc[0]
        insights.append(
            f"{busiest_time['category']} is the busiest departure window with {human_number(busiest_time['records'])} flights."
        )

    return insights[:20]
