from __future__ import annotations

import streamlit as st

from config import THEMES, Theme


def apply_theme(theme_name: str) -> Theme:
    theme = THEMES[theme_name]
    st.markdown(
        f"""
        <style>
          :root {{
            --app-bg: {theme.background};
            --app-surface: {theme.surface};
            --app-text: {theme.text};
            --app-muted: {theme.muted};
            --app-border: {theme.border};
            --app-primary: {theme.primary};
            --app-secondary: {theme.secondary};
            --app-danger: {theme.danger};
          }}

          .stApp {{
            background:
              radial-gradient(circle at 12% 0%, rgba(37,99,235,.10), transparent 32%),
              linear-gradient(180deg, var(--app-bg), var(--app-bg));
            color: var(--app-text);
          }}

          .block-container {{
            max-width: 1540px;
            padding-top: 1.1rem;
            padding-bottom: 2rem;
          }}

          [data-testid="stSidebar"] {{
            background: color-mix(in srgb, var(--app-surface) 92%, transparent);
            border-right: 1px solid var(--app-border);
            backdrop-filter: blur(18px);
          }}

          [data-testid="stSidebar"] * {{
            color: var(--app-text) !important;
          }}

          [data-testid="stSidebar"] p,
          [data-testid="stSidebar"] label,
          [data-testid="stSidebar"] span {{
            color: var(--app-text) !important;
          }}

          .hero-shell {{
            background: linear-gradient(135deg, color-mix(in srgb, var(--app-surface) 92%, transparent), color-mix(in srgb, var(--app-primary) 12%, var(--app-surface)));
            border: 1px solid var(--app-border);
            border-radius: 12px;
            padding: 18px 20px;
            margin-bottom: 14px;
            box-shadow: 0 18px 45px rgba(15, 23, 42, .08);
          }}

          .hero-title {{
            font-size: 1.7rem;
            font-weight: 780;
            letter-spacing: 0;
            margin-bottom: 2px;
            color: var(--app-text);
          }}

          .hero-subtitle {{
            color: var(--app-muted);
            font-size: .95rem;
          }}

          [data-testid="stMetric"] {{
            background: color-mix(in srgb, var(--app-surface) 94%, transparent);
            border: 1px solid var(--app-border);
            border-radius: 10px;
            padding: 14px 16px;
            box-shadow: 0 8px 24px rgba(15,23,42,.06);
          }}

          [data-testid="stMetricLabel"] p {{
            color: var(--app-muted) !important;
            font-weight: 600;
          }}

          [data-testid="stMetricValue"] {{
            color: var(--app-text) !important;
          }}

          [data-baseweb="select"],
          [data-baseweb="select"] > div,
          [data-baseweb="input"],
          [data-baseweb="textarea"],
          [data-baseweb="popover"],
          [data-baseweb="menu"],
          [role="listbox"] {{
            background-color: var(--app-surface) !important;
            color: var(--app-text) !important;
            border-color: var(--app-border) !important;
          }}

          [data-baseweb="select"] span,
          [data-baseweb="select"] div,
          [data-baseweb="input"] input,
          [data-baseweb="textarea"] textarea,
          [role="option"],
          [role="listbox"] * {{
            color: var(--app-text) !important;
            -webkit-text-fill-color: var(--app-text) !important;
          }}

          input::placeholder,
          textarea::placeholder {{
            color: var(--app-muted) !important;
            opacity: 1 !important;
          }}

          div[data-baseweb="tag"] {{
            background: color-mix(in srgb, var(--app-primary) 18%, var(--app-surface)) !important;
            border: 1px solid var(--app-border) !important;
          }}

          div[data-baseweb="tag"] span {{
            color: var(--app-text) !important;
          }}

          .section-title {{
            font-weight: 760;
            font-size: 1.08rem;
            margin: .5rem 0 .25rem;
            color: var(--app-text);
          }}

          .section-caption {{
            color: var(--app-muted);
            font-size: .88rem;
            margin-top: -.25rem;
            margin-bottom: .45rem;
          }}

          .insight-card {{
            background: color-mix(in srgb, var(--app-surface) 94%, transparent);
            border: 1px solid var(--app-border);
            border-radius: 10px;
            padding: 12px 14px;
            margin-bottom: 8px;
            color: var(--app-text);
          }}

          .filter-chip {{
            display: inline-block;
            border: 1px solid var(--app-border);
            border-radius: 999px;
            padding: 5px 10px;
            background: color-mix(in srgb, var(--app-primary) 12%, var(--app-surface));
            color: var(--app-text);
            font-size: .82rem;
            width: 100%;
          }}

          .filter-empty {{
            color: var(--app-muted);
            font-size: .86rem;
          }}

          .stDataFrame, [data-testid="stDataFrame"] {{
            border: 1px solid var(--app-border);
            border-radius: 8px;
          }}

          button[kind="primary"], .stButton button {{
            border-radius: 8px !important;
          }}
        </style>
        """,
        unsafe_allow_html=True,
    )
    return theme
