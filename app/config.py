from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = PROJECT_ROOT / "data"
UPLOAD_DIR = PROJECT_ROOT / "app" / "uploads"

SUPPORTED_EXTENSIONS = {".csv", ".parquet", ".xlsx", ".xls"}
DEFAULT_PAGE_SIZE = 100
MAX_EXPORT_ROWS = 100_000
TOP_N_DEFAULT = 15
QUERY_TTL_SECONDS = 300

DATE_NAME_HINTS = ("date", "time", "created", "updated", "month", "year")
LOCATION_HINTS = ("country", "state", "city", "area", "region", "airport", "origin", "destination")
LATITUDE_HINTS = ("lat", "latitude")
LONGITUDE_HINTS = ("lon", "lng", "long", "longitude")

FLIGHT_DATE_COLUMN = "FLIGHT_DATE"

FLIGHT_FILTER_COLUMNS = [
    "AIRLINE_NAME",
    "ORIGIN_STATE",
    "ORIGIN_CITY",
    "ORIGIN_AIRPORT_NAME",
    "DESTINATION_STATE",
    "DESTINATION_CITY",
    "DESTINATION_AIRPORT_NAME",
    "MONTH_NAME",
    "DAY_NAME",
    "TIME_OF_DAY",
    "DELAY_SEVERITY",
    "CANCELLATION_REASON_DESC",
]

STATUS_COLUMNS = [
    "IS_ON_TIME_ARRIVAL",
    "IS_ARRIVAL_DELAYED_15",
    "IS_CANCELLED",
    "IS_DIVERTED",
]

DELAY_COMPONENTS = [
    "AIRLINE_DELAY",
    "AIR_SYSTEM_DELAY",
    "LATE_AIRCRAFT_DELAY",
    "WEATHER_DELAY",
    "SECURITY_DELAY",
]

DELAY_LABELS = {
    "AIRLINE_DELAY": "Airline",
    "AIR_SYSTEM_DELAY": "Air System",
    "LATE_AIRCRAFT_DELAY": "Late Aircraft",
    "WEATHER_DELAY": "Weather",
    "SECURITY_DELAY": "Security",
}

MONTH_ORDER = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]

DAY_ORDER = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]


@dataclass(frozen=True)
class Theme:
    name: str
    background: str
    surface: str
    text: str
    muted: str
    border: str
    primary: str
    secondary: str
    accent: str
    danger: str
    plotly_template: str
    colors: tuple[str, ...]


THEMES: dict[str, Theme] = {
    "Light": Theme(
        name="Light",
        background="#f8fafc",
        surface="#ffffff",
        text="#0f172a",
        muted="#64748b",
        border="#e2e8f0",
        primary="#2563eb",
        secondary="#0f766e",
        accent="#f59e0b",
        danger="#dc2626",
        plotly_template="plotly_white",
        colors=("#2563eb", "#0f766e", "#f59e0b", "#dc2626", "#7c3aed", "#0891b2"),
    ),
    "Dark": Theme(
        name="Dark",
        background="#0b1120",
        surface="#111827",
        text="#e5e7eb",
        muted="#9ca3af",
        border="#263244",
        primary="#60a5fa",
        secondary="#2dd4bf",
        accent="#fbbf24",
        danger="#fb7185",
        plotly_template="plotly_dark",
        colors=("#60a5fa", "#2dd4bf", "#fbbf24", "#fb7185", "#a78bfa", "#22d3ee"),
    ),
}
