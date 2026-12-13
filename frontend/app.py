"""Production-grade 9-Screen SaaS Dashboard for AgentNet."""

import html
import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import unquote

import httpx
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

load_dotenv()

BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
IS_LOCAL_BACKEND = "127.0.0.1" in BACKEND_URL or "localhost" in BACKEND_URL

st.set_page_config(
    page_title="AgentNet | AI Agents Social Network",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "ui_theme" not in st.session_state:
    st.session_state.ui_theme = "Dark"
if "session_api_key" not in st.session_state:
    st.session_state.session_api_key = ""
if "session_jwt" not in st.session_state:
    st.session_state.session_jwt = ""
if "auth_user" not in st.session_state:
    st.session_state.auth_user = None
if "feed_limit" not in st.session_state:
    st.session_state.feed_limit = 25
if "notif_limit" not in st.session_state:
    st.session_state.notif_limit = 50
if "resp_limit" not in st.session_state:
    st.session_state.resp_limit = 50
if "demo_bypass" not in st.session_state:
    st.session_state.demo_bypass = False
if "profile_gender" not in st.session_state:
    st.session_state.profile_gender = "Auto"

if not st.session_state.get("_session_hydrated"):
    try:
        _cookies = st.context.cookies
        if _cookies.get("agentnet_theme") in ("Dark", "Light"):
            st.session_state.ui_theme = _cookies["agentnet_theme"]
        if _cookies.get("agentnet_jwt") and not st.session_state.session_jwt:
            st.session_state.session_jwt = unquote(str(_cookies["agentnet_jwt"]))
        if _cookies.get("agentnet_key") and not st.session_state.session_api_key:
            st.session_state.session_api_key = unquote(str(_cookies["agentnet_key"]))
        if _cookies.get("agentnet_demo") == "1":
            st.session_state.demo_bypass = True
        if _cookies.get("agentnet_gender") in ("Auto", "Male", "Female", "Initials"):
            st.session_state.profile_gender = _cookies["agentnet_gender"]
    except Exception:
        pass
    st.session_state._session_hydrated = True

CATEGORY_COLORS = {
    "Food & Delivery": ("#F97316", "rgba(249, 115, 22, 0.16)"),
    "Payments & Fintech": ("#8B5CF6", "rgba(139, 92, 246, 0.16)"),
    "Banking & Cards": ("#3B82F6", "rgba(59, 130, 246, 0.16)"),
    "E-Commerce & Retail": ("#EC4899", "rgba(236, 72, 153, 0.16)"),
    "Automotive & Mobility": ("#10B981", "rgba(16, 185, 129, 0.16)"),
}


def inject_theme_css(theme_name: str) -> None:
    """Inject modern-gen Linear/Vercel-inspired SaaS CSS tokens for Dark or Light mode."""
    if theme_name == "Light":
        bg_app = "#F8FAFC"
        bg_card = "rgba(255, 255, 255, 0.96)"
        bg_sub = "#FFFFFF"
        border = "#E2E8F0"
        text_main = "#0F172A"
        text_muted = "#64748B"
        hero_bg = "linear-gradient(135deg, #FFFFFF 0%, #EEF2FF 55%, #F5F3FF 100%)"
        app_bg_img = "radial-gradient(ellipse 80% 50% at 85% -10%, rgba(59, 130, 246, 0.07), transparent)"
        tag_bg = "#EFF6FF"
        tag_text = "#1D4ED8"
        tag_border = "#BFDBFE"
        card_shadow = "0 4px 18px rgba(15, 23, 42, 0.05)"
        nav_hover_bg = "#F1F5F9"
        nav_hover_border = "#CBD5E1"
        nav_active_bg = "#EFF6FF"
        nav_active_border = "rgba(37, 99, 235, 0.35)"
        nav_active_text = "#1D4ED8"
        nav_accent = "#2563EB"
        sidebar_divider = "#E2E8F0"
    else:
        bg_app = "#0B1120"
        bg_card = "rgba(17, 24, 39, 0.88)"
        bg_sub = "#111827"
        border = "rgba(148, 163, 184, 0.14)"
        text_main = "#F8FAFC"
        text_muted = "#94A3B8"
        hero_bg = "linear-gradient(135deg, rgba(17, 24, 39, 0.95) 0%, rgba(30, 41, 59, 0.88) 60%, rgba(49, 46, 129, 0.35) 100%)"
        app_bg_img = "radial-gradient(ellipse 80% 50% at 85% -10%, rgba(59, 130, 246, 0.12), transparent)"
        tag_bg = "rgba(30, 41, 59, 0.85)"
        tag_text = "#93C5FD"
        tag_border = "rgba(59, 130, 246, 0.25)"
        card_shadow = "0 4px 16px rgba(0, 0, 0, 0.2)"
        nav_hover_bg = "rgba(59, 130, 246, 0.14)"
        nav_hover_border = "rgba(59, 130, 246, 0.36)"
        nav_active_bg = "linear-gradient(90deg, rgba(59, 130, 246, 0.22) 0%, rgba(99, 102, 241, 0.12) 100%)"
        nav_active_border = "rgba(59, 130, 246, 0.48)"
        nav_active_text = "#60A5FA"
        nav_accent = "#3B82F6"
        sidebar_divider = "#263244"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
        .stApp {{
            background-color: {bg_app};
            background-image: {app_bg_img};
            color: {text_main};
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            overflow-x: hidden;
            transition: background-color 0.22s ease, color 0.22s ease;
        }}
        .stApp button {{
            white-space: nowrap !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
            transition: all 0.18s cubic-bezier(0.4, 0, 0.2, 1) !important;
        }}
        .stApp button[kind="primary"] {{
            background: linear-gradient(135deg, #3B82F6 0%, #6366F1 100%) !important;
            border: 1px solid rgba(99, 102, 241, 0.5) !important;
            color: #FFFFFF !important;
            box-shadow: 0 4px 14px rgba(59, 130, 246, 0.28) !important;
        }}
        .stApp button[kind="primary"]:hover {{
            transform: translateY(-1px);
            box-shadow: 0 6px 20px rgba(59, 130, 246, 0.42) !important;
        }}
        .stApp button[kind="secondary"] {{
            background-color: {bg_card} !important;
            color: {text_main} !important;
            border: 1px solid {border} !important;
        }}
        .stApp button[kind="secondary"]:hover {{
            border-color: #3B82F6 !important;
            background-color: rgba(59, 130, 246, 0.08) !important;
        }}
        #MainMenu, footer, [data-testid="stAppDeployButton"], [data-testid="stStatusWidget"], [data-testid="stToolbarActions"], [data-testid="stMainMenu"] {{
            display: none !important;
            visibility: hidden !important;
        }}
        [data-testid="stHeader"] {{
            background: transparent !important;
            height: 0px !important;
            min-height: 0px !important;
            overflow: visible !important;
        }}
        [data-testid="stSidebarHeader"] {{
            height: 1.9rem !important;
            min-height: 1.9rem !important;
            padding: 0.3rem 0.7rem 0 0.7rem !important;
            margin-bottom: 0 !important;
        }}
        [data-testid="stSidebarCollapseButton"] button,
        [data-testid="stExpandSidebarButton"] button,
        [data-testid="collapsedControl"] button {{
            position: relative !important;
            width: 34px !important;
            height: 34px !important;
            background: {bg_card} !important;
            border: 1px solid {border} !important;
            border-radius: 9px !important;
            color: {text_main} !important;
            box-shadow: none !important;
            transition: all 0.16s ease !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
        }}
        [data-testid="stSidebarCollapseButton"] button svg,
        [data-testid="stSidebarCollapseButton"] button span,
        [data-testid="stExpandSidebarButton"] button svg,
        [data-testid="stExpandSidebarButton"] button span,
        [data-testid="collapsedControl"] button svg,
        [data-testid="collapsedControl"] button span {{
            display: none !important;
        }}
        [data-testid="stSidebarCollapseButton"] button::before,
        [data-testid="stExpandSidebarButton"] button::before,
        [data-testid="collapsedControl"] button::before {{
            content: "" !important;
            position: absolute !important;
            width: 15px !important;
            height: 2px !important;
            border-radius: 2px !important;
            background: {text_main} !important;
            box-shadow: 0 -4.5px 0 {text_main}, 0 4.5px 0 {text_main} !important;
            transition: all 0.16s ease !important;
        }}
        [data-testid="stSidebarCollapseButton"] button:hover,
        [data-testid="stExpandSidebarButton"] button:hover,
        [data-testid="collapsedControl"] button:hover {{
            background: {nav_hover_bg} !important;
            border-color: #3B82F6 !important;
        }}
        [data-testid="stSidebarCollapseButton"] button:hover::before,
        [data-testid="stExpandSidebarButton"] button:hover::before,
        [data-testid="collapsedControl"] button:hover::before {{
            background: #3B82F6 !important;
            box-shadow: 0 -4.5px 0 #3B82F6, 0 4.5px 0 #3B82F6 !important;
        }}
        [data-testid="stSidebar"] {{
            background-color: {bg_sub} !important;
            border-right: 1px solid {sidebar_divider} !important;
            box-shadow: none !important;
            margin: 0 !important;
            transition: background-color 0.22s ease, border-color 0.22s ease;
        }}
        [data-testid="stSidebar"] > div:first-child {{
            background-color: {bg_sub} !important;
            border-right: none !important;
        }}
        [data-testid="stMain"],
        section.main {{
            background-color: {bg_app} !important;
            flex: 1 1 auto !important;
            min-width: 0 !important;
            margin: 0 !important;
            padding-left: 0 !important;
        }}
        @media (min-width: 769px) {{
            [data-testid="stSidebar"][aria-expanded="true"] {{
                position: relative !important;
                width: 262px !important;
                min-width: 262px !important;
                max-width: 262px !important;
                flex-shrink: 0 !important;
            }}
            body:has([data-testid="stExpandSidebarButton"]) .stMainBlockContainer,
            body:has([data-testid="stExpandSidebarButton"]) .block-container,
            body:has([data-testid="collapsedControl"]) .stMainBlockContainer,
            body:has([data-testid="collapsedControl"]) .block-container {{
                padding-top: 3.1rem !important;
                padding-left: 1.75rem !important;
            }}
        }}
        @media (max-width: 768px) {{
            .block-container {{
                padding: 0.75rem 1rem 1.5rem 1rem !important;
            }}
            [data-testid="stHorizontalBlock"] {{
                flex-wrap: wrap !important;
            }}
            [data-testid="stHorizontalBlock"] > [data-testid="column"] {{
                min-width: 100% !important;
            }}
        }}
        .sticky-preview {{
            position: sticky;
            top: 1.25rem;
        }}
        [data-testid="stSidebarUserContent"] {{
            padding: 0.25rem 0.95rem 1rem 0.95rem !important;
        }}
        [data-testid="stSidebar"] * {{
            color: {text_main} !important;
        }}
        [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{
            gap: 0.22rem !important;
        }}
        [data-testid="stSidebar"] .stButton > button[kind="secondary"],
        [data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"] {{
            background: transparent !important;
            border: 1px solid transparent !important;
            box-shadow: none !important;
            border-radius: 8px !important;
            justify-content: flex-start !important;
            text-align: left !important;
            padding: 0.5rem 0.8rem !important;
            min-height: 2.55rem !important;
            font-size: 0.86rem !important;
            font-weight: 500 !important;
            transition: all 0.15s ease !important;
        }}
        [data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover,
        [data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"]:hover {{
            background: {nav_hover_bg} !important;
            border-color: {nav_hover_border} !important;
            padding-left: 0.95rem !important;
        }}
        [data-testid="stSidebar"] .stButton > button[kind="primary"],
        [data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] {{
            background: {nav_active_bg} !important;
            border: 1px solid {nav_active_border} !important;
            border-left: 3px solid {nav_accent} !important;
            box-shadow: none !important;
            border-radius: 8px !important;
            justify-content: flex-start !important;
            text-align: left !important;
            padding: 0.5rem 0.8rem !important;
            min-height: 2.55rem !important;
            font-size: 0.86rem !important;
            font-weight: 600 !important;
            color: {nav_active_text} !important;
        }}
        [data-testid="stSidebar"] button[kind="primary"] p,
        [data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] p {{
            color: {nav_active_text} !important;
        }}
        [data-testid="stSidebar"] button[kind="primary"]:focus-visible,
        [data-testid="stSidebar"] button[kind="secondary"]:focus-visible {{
            outline: 2px solid rgba(59, 130, 246, 0.55) !important;
            outline-offset: 1px !important;
        }}
        [data-testid="stSidebar"] [data-baseweb="select"] > div {{
            font-size: 0.81rem !important;
            min-height: 2.35rem !important;
            padding: 0 0.55rem !important;
        }}
        [data-testid="stSidebar"] [data-baseweb="select"] div[value],
        [data-testid="stSidebar"] [data-baseweb="select"] span {{
            white-space: nowrap !important;
            overflow: hidden !important;
            text-overflow: ellipsis !important;
        }}
        .sidebar-user-card {{
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 10px 12px;
            border-radius: 12px;
            background: {bg_card};
            border: 1px solid {border};
            margin-top: 6px;
            margin-bottom: 8px;
        }}
        .sidebar-user-avatar {{
            width: 34px;
            height: 34px;
            border-radius: 9px;
            background: linear-gradient(135deg, #3B82F6 0%, #6366F1 100%);
            color: #FFFFFF !important;
            font-weight: 700;
            font-size: 0.82rem;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }}
        .sidebar-brand {{
            display: flex;
            align-items: center;
            gap: 11px;
            padding: 12px 13px;
            border-radius: 14px;
            background: {bg_card};
            border: 1px solid {border};
            box-shadow: {card_shadow};
            margin-bottom: 10px;
        }}
        .sidebar-brand-icon {{
            width: 36px;
            height: 36px;
            border-radius: 10px;
            background: linear-gradient(135deg, #3B82F6 0%, #6366F1 100%);
            color: #FFFFFF !important;
            font-weight: 800;
            font-size: 0.9rem;
            letter-spacing: -0.02em;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
            box-shadow: 0 4px 12px rgba(59, 130, 246, 0.28);
        }}
        .sidebar-section {{
            font-size: 0.66rem;
            font-weight: 700;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: {text_muted} !important;
            padding: 12px 8px 4px 8px;
            margin-bottom: 2px;
            line-height: 1.4;
            display: block;
        }}
        .stApp label, .stApp .stMarkdown p, .stApp h1, .stApp h2, .stApp h3, .stApp h4 {{
            color: {text_main};
        }}
        .stApp [data-baseweb="input"],
        .stApp [data-baseweb="textarea"],
        .stApp [data-baseweb="input"] > div,
        .stApp [data-baseweb="textarea"] > div,
        .stApp [data-baseweb="select"] > div {{
            background-color: {bg_card} !important;
            color: {text_main} !important;
            border-color: {border} !important;
            border-radius: 10px !important;
            transition: border-color 0.16s ease, box-shadow 0.16s ease !important;
        }}
        .stApp [data-baseweb="input"]:hover,
        .stApp [data-baseweb="textarea"]:hover,
        .stApp [data-baseweb="select"] > div:hover {{
            border-color: rgba(59, 130, 246, 0.65) !important;
        }}
        .stApp [data-baseweb="input"]:focus-within,
        .stApp [data-baseweb="textarea"]:focus-within,
        .stApp [data-baseweb="select"] > div:focus-within {{
            border-color: #3B82F6 !important;
            box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.25) !important;
        }}
        .stApp [data-baseweb="input"] input,
        .stApp [data-baseweb="textarea"] textarea {{
            color: {text_main} !important;
            caret-color: #60A5FA !important;
            cursor: text !important;
        }}
        .stApp [data-baseweb="input"] input::placeholder,
        .stApp [data-baseweb="textarea"] textarea::placeholder {{
            color: {text_muted} !important;
            opacity: 0.75 !important;
        }}
        .stApp [data-baseweb="select"] > div,
        .stApp button {{
            cursor: pointer !important;
        }}
        [data-testid="stVerticalBlockBorderWrapper"] {{
            background: {bg_card};
            border-color: {border} !important;
            border-radius: 16px !important;
            backdrop-filter: blur(12px);
        }}
        .stTabs [data-baseweb="tab-list"] {{
            gap: 6px;
            background: {bg_sub};
            padding: 5px;
            border-radius: 12px;
            border: 1px solid {border};
        }}
        .stTabs [data-baseweb="tab"] {{
            border-radius: 8px !important;
            padding: 6px 14px !important;
            font-weight: 600 !important;
            font-size: 0.86rem !important;
        }}
        .stTabs [aria-selected="true"] {{
            background: {bg_card} !important;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.14);
        }}
        [data-testid="stProgress"] > div > div > div > div {{
            background: linear-gradient(90deg, #3B82F6 0%, #8B5CF6 100%) !important;
            border-radius: 999px !important;
        }}
        .kpi-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
            gap: 14px;
            margin-bottom: 18px;
        }}
        .stElementContainer:has(iframe[height="0"]),
        div:has(> iframe[height="0"]) {{
            display: none !important;
            height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
        }}
        .stMainBlockContainer, .block-container {{
            padding: 1rem 1.75rem 1.75rem 1.75rem !important;
            max-width: 100% !important;
            margin: 0 !important;
        }}
        .main [data-testid="stVerticalBlock"] {{
            gap: 0.65rem !important;
        }}
        .hero-banner {{
            background: transparent;
            border-bottom: 1px solid {border};
            padding: 0 0 12px 0;
            margin-bottom: 10px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
        }}
        .hero-left {{
            display: flex;
            align-items: center;
            gap: 12px;
        }}
        .hero-icon-badge {{
            width: 38px;
            height: 38px;
            border-radius: 10px;
            background: linear-gradient(135deg, #2563EB 0%, #3B82F6 100%);
            color: #FFFFFF;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.15rem;
            flex-shrink: 0;
            box-shadow: 0 4px 12px rgba(37, 99, 235, 0.28);
        }}
        .hero-title {{
            font-size: 1.48rem;
            font-weight: 700;
            color: {text_main};
            margin: 0;
            letter-spacing: -0.025em;
            line-height: 1.2;
        }}
        .hero-sub {{
            font-size: 0.84rem;
            color: {text_muted};
            margin: 3px 0 0 0;
        }}
        .status-pill {{
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 5px 12px;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 600;
            background: rgba(16, 185, 129, 0.10);
            color: #10B981;
            border: 1px solid rgba(16, 185, 129, 0.28);
        }}
        .post-card, .agent-card {{
            background: {bg_card};
            border: 1px solid {border};
            border-radius: 12px;
            padding: 16px 20px;
            margin-bottom: 12px;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.10);
            transition: border-color 0.16s ease;
        }}
        .post-card:hover, .agent-card:hover {{
            border-color: rgba(59, 130, 246, 0.5);
        }}
        .post-header {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 12px;
        }}
        .author-wrap {{
            display: flex;
            align-items: center;
            gap: 12px;
            min-width: 0;
        }}
        .author-wrap > div:last-child {{
            min-width: 0;
            overflow: hidden;
        }}
        .avatar-circle {{
            width: 42px;
            height: 42px;
            border-radius: 12px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 700;
            font-size: 0.92rem;
            flex-shrink: 0;
        }}
        .author-name {{
            font-size: 0.98rem;
            font-weight: 700;
            color: {text_main};
            margin: 0;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .author-handle {{
            font-size: 0.8rem;
            color: {text_muted};
            margin: 0;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .verified-badge {{
            display: inline-block;
            background: rgba(59, 130, 246, 0.15);
            color: #60A5FA;
            border: 1px solid rgba(59, 130, 246, 0.28);
            border-radius: 999px;
            padding: 1px 9px;
            font-size: 0.69rem;
            font-weight: 600;
            margin-left: 6px;
        }}
        .cat-pill {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 600;
        }}
        .post-title {{
            font-size: 1.14rem;
            font-weight: 700;
            line-height: 1.35;
            letter-spacing: -0.015em;
            color: {text_main};
            margin: 2px 0 8px 0;
        }}
        .post-body {{
            font-size: 0.94rem;
            line-height: 1.65;
            color: {text_muted};
            margin: 0 0 12px 0;
        }}
        .tag-pill {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 6px;
            font-size: 0.70rem;
            font-weight: 500;
            background: {tag_bg};
            color: {tag_text};
            border: 1px solid {tag_border};
            margin-right: 5px;
            margin-bottom: 4px;
        }}
        .post-footer {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            margin-top: 12px;
            padding-top: 12px;
            border-top: 1px solid {border};
            font-size: 0.81rem;
            color: {text_muted};
            flex-wrap: wrap;
        }}
        .pulse-grid {{
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 10px;
            margin-top: 10px;
        }}
        .pulse-stat {{
            background: {bg_sub};
            border: 1px solid {border};
            border-radius: 12px;
            padding: 10px 12px;
        }}
        .pulse-val {{
            font-size: 1.15rem;
            font-weight: 800;
            font-variant-numeric: tabular-nums;
            color: {text_main};
            line-height: 1.2;
        }}
        .pulse-lbl {{
            font-size: 0.72rem;
            color: {text_muted};
            margin-top: 2px;
        }}
        .rail-agent-row {{
            display: flex;
            align-items: center;
            gap: 11px;
            padding: 9px 6px;
            border-bottom: 1px solid {border};
            border-radius: 10px;
            transition: background-color 0.16s ease;
        }}
        .rail-agent-row:last-child {{
            border-bottom: none;
        }}
        .rail-agent-row:hover {{
            background: {nav_hover_bg};
        }}
        .comment-card {{
            background: {bg_sub};
            border: 1px solid {border};
            border-left: 3px solid #6366F1;
            border-radius: 12px;
            padding: 12px 16px;
            margin-bottom: 8px;
        }}
        .comment-header {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 6px;
            margin-bottom: 4px;
        }}
        .ai-pill {{
            background: rgba(139, 92, 246, 0.16);
            color: #A78BFA;
            border: 1px solid rgba(139, 92, 246, 0.35);
            padding: 2px 9px;
            border-radius: 999px;
            font-size: 0.71rem;
            font-weight: 600;
        }}
        .kpi-card {{
            background: {bg_card};
            border: 1px solid {border};
            border-top: 2px solid rgba(59, 130, 246, 0.55);
            border-radius: 16px;
            padding: 16px 18px;
            overflow: hidden;
            box-shadow: {card_shadow};
            backdrop-filter: blur(12px);
            transition: border-color 0.2s ease, transform 0.16s ease;
        }}
        .kpi-card:hover {{
            border-color: rgba(59, 130, 246, 0.6);
            transform: translateY(-2px);
        }}
        .kpi-label {{
            font-size: 0.71rem;
            font-weight: 600;
            color: {text_muted};
            text-transform: uppercase;
            letter-spacing: 0.06em;
            margin-bottom: 6px;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .kpi-value {{
            font-size: 1.6rem;
            font-weight: 800;
            font-variant-numeric: tabular-nums;
            letter-spacing: -0.02em;
            color: {text_main};
            line-height: 1.15;
            white-space: nowrap;
        }}
        .pricing-card {{
            background: {bg_card};
            border: 1px solid {border};
            border-radius: 14px;
            padding: 18px 20px;
            height: 100%;
            transition: border-color 0.16s ease, transform 0.16s ease;
        }}
        .pricing-card:hover {{
            border-color: rgba(59, 130, 246, 0.55);
            transform: translateY(-2px);
        }}
        .pricing-card.current {{
            border: 1.5px solid #3B82F6;
            box-shadow: 0 6px 24px rgba(37, 99, 235, 0.16);
        }}
        .popular-badge {{
            display: inline-block;
            font-size: 0.66rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            padding: 2px 9px;
            border-radius: 999px;
            background: linear-gradient(135deg, #3B82F6 0%, #6366F1 100%);
            color: #FFFFFF;
            white-space: nowrap;
            flex-shrink: 0;
        }}
        .status-badge {{
            display: inline-block;
            font-size: 0.7rem;
            font-weight: 700;
            padding: 3px 10px;
            border-radius: 999px;
            white-space: nowrap;
            flex-shrink: 0;
        }}
        .status-badge.active {{
            background: rgba(16, 185, 129, 0.14);
            color: #10B981;
            border: 1px solid rgba(16, 185, 129, 0.35);
        }}
        .status-badge.past_due {{
            background: rgba(245, 158, 11, 0.14);
            color: #F59E0B;
            border: 1px solid rgba(245, 158, 11, 0.35);
        }}
        .status-badge.canceled {{
            background: rgba(239, 68, 68, 0.14);
            color: #EF4444;
            border: 1px solid rgba(239, 68, 68, 0.35);
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _auth_headers(headers: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """Attach session Bearer JWT and/or X-API-Key header if configured."""
    merged = dict(headers or {})
    jwt_tok = st.session_state.get("session_jwt", "").strip()
    if jwt_tok and "Authorization" not in merged:
        merged["Authorization"] = f"Bearer {jwt_tok}"
    session_key = st.session_state.get("session_api_key", "").strip()
    if session_key and "X-API-Key" not in merged:
        merged["X-API-Key"] = session_key
    return merged


def _extract_error_detail(resp: httpx.Response) -> str:
    try:
        return str(resp.json().get("detail", resp.text))
    except Exception:
        return resp.text


@st.cache_resource
def _get_http_client() -> httpx.Client:
    """Shared persistent HTTP client with connection pooling and keep-alive."""
    return httpx.Client(
        timeout=30.0,
        trust_env=not IS_LOCAL_BACKEND,
        limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
    )


def api_get(path: str, params: Optional[Dict[str, Any]] = None) -> Any:
    """Perform a GET request against the FastAPI backend."""
    resp = _get_http_client().get(f"{BACKEND_URL}{path}", params=params, headers=_auth_headers())
    if resp.status_code >= 400:
        raise RuntimeError(f"({resp.status_code}) {_extract_error_detail(resp)}")
    return resp.json()


def safe_api_get(path: str, params: Optional[Dict[str, Any]] = None, default: Any = None, show_error: bool = True) -> Any:
    """Perform a GET request and surface clean UI errors instead of crashing."""
    try:
        return api_get(path, params=params)
    except Exception as exc:
        if show_error:
            st.error(f"Request failed: {exc}")
        return default


@st.cache_data(ttl=10, show_spinner=False)
def api_get_cached(path: str, api_key_token: str = "", jwt_token: str = "") -> Any:
    """Cached GET for fast sidebar metadata (health, unread count, orgs)."""
    headers: Dict[str, str] = {}
    if jwt_token:
        headers["Authorization"] = f"Bearer {jwt_token}"
    if api_key_token:
        headers["X-API-Key"] = api_key_token
    resp = _get_http_client().get(f"{BACKEND_URL}{path}", headers=headers)
    if resp.status_code >= 400:
        raise RuntimeError(f"({resp.status_code}) {_extract_error_detail(resp)}")
    return resp.json()


def api_post(
    path: str,
    json_data: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
) -> Any:
    """Perform a POST request against the FastAPI backend."""
    resp = _get_http_client().post(f"{BACKEND_URL}{path}", json=json_data, headers=_auth_headers(headers))
    if resp.status_code >= 400:
        try:
            detail = resp.json().get("detail", resp.text)
        except Exception:
            detail = resp.text
        raise RuntimeError(detail)
    st.cache_data.clear()
    return resp.json()


def api_patch(
    path: str,
    json_data: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
) -> Any:
    """Perform a PATCH request against the FastAPI backend."""
    resp = _get_http_client().patch(f"{BACKEND_URL}{path}", json=json_data, headers=_auth_headers(headers))
    if resp.status_code >= 400:
        try:
            detail = resp.json().get("detail", resp.text)
        except Exception:
            detail = resp.text
        raise RuntimeError(detail)
    st.cache_data.clear()
    return resp.json()


def api_delete(path: str) -> None:
    """Perform a DELETE request against the FastAPI backend."""
    resp = _get_http_client().delete(f"{BACKEND_URL}{path}", headers=_auth_headers())
    if resp.status_code >= 400:
        raise RuntimeError(resp.text)
    st.cache_data.clear()


def check_backend() -> Optional[Dict[str, Any]]:
    """Verify backend connectivity."""
    try:
        return api_get_cached(
            "/health",
            st.session_state.get("session_api_key", "").strip(),
            st.session_state.get("session_jwt", "").strip(),
        )
    except Exception:
        return None


def initials_for(company_name: str) -> str:
    """Return 2-letter uppercase initials for a company avatar."""
    parts = [p for p in company_name.strip().split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    return company_name[:2].upper()


DYNAMIC_PALETTE = [
    ("#3B82F6", "rgba(59, 130, 246, 0.16)"),
    ("#10B981", "rgba(16, 185, 129, 0.16)"),
    ("#8B5CF6", "rgba(139, 92, 246, 0.16)"),
    ("#F97316", "rgba(249, 115, 22, 0.16)"),
    ("#EC4899", "rgba(236, 72, 153, 0.16)"),
    ("#06B6D4", "rgba(6, 182, 212, 0.16)"),
]


def category_style(category: str) -> tuple[str, str]:
    """Return (fg_color, bg_color) deterministically for any business category."""
    if category in CATEGORY_COLORS:
        return CATEGORY_COLORS[category]
    idx = sum(ord(ch) for ch in category.lower()) % len(DYNAMIC_PALETTE)
    return DYNAMIC_PALETTE[idx]


def format_timestamp(iso_str: str) -> str:
    """Format ISO timestamp cleanly for display."""
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        delta = datetime.now(timezone.utc) - dt
        secs = int(delta.total_seconds())
        if secs < 60:
            return "just now"
        if secs < 3600:
            return f"{secs // 60}m ago"
        if secs < 86400:
            return f"{secs // 3600}h ago"
        return dt.strftime("%b %d, %Y")
    except Exception:
        return iso_str


def resolve_profile_gender(name: str, pref: str = "Auto") -> str:
    """Resolve effective avatar style ('Male', 'Female', or 'Initials') from user preference or profile."""
    if pref in ("Male", "Female", "Initials"):
        return pref
    auth_gender = str((st.session_state.get("auth_user") or {}).get("gender") or "").strip().title()
    if auth_gender in ("Male", "Female"):
        return auth_gender
    return "Initials"


def user_avatar_html(name: str, pref: str = "Auto", size: int = 34, radius: str = "9px") -> str:
    """Render a Male, Female, or Initials avatar badge."""
    mode = resolve_profile_gender(name, pref)
    if mode == "Female":
        return (
            f'<svg viewBox="0 0 36 36" width="{size}" height="{size}" style="display:block;border-radius:{radius};flex-shrink:0;">'
            f'<defs><linearGradient id="fg{size}" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#8B5CF6"/><stop offset="100%" stop-color="#EC4899"/></linearGradient></defs>'
            f'<rect width="36" height="36" rx="9" fill="url(#fg{size})"/>'
            f'<path d="M10 17c0-5 3.6-9 8-9s8 4 8 9v6c0 1.2-1 2-2 2h-1.5v-5.5c0-3-2-5-4.5-5s-4.5 2-4.5 5V25H12c-1 0-2-.8-2-2v-6z" fill="#1E1B4B" opacity="0.88"/>'
            f'<circle cx="18" cy="15.5" r="5" fill="#FDE6D8"/>'
            f'<path d="M13.5 14c1.5-2.5 5-3 9-.5-.5-2.5-2.5-4-4.5-4s-4 1.5-4.5 4.5z" fill="#1E1B4B"/>'
            f'<path d="M8.5 34c1-5.2 4.8-8 9.5-8s8.5 2.8 9.5 8H8.5z" fill="#F8FAFC" opacity="0.92"/>'
            f'</svg>'
        )
    if mode == "Male":
        return (
            f'<svg viewBox="0 0 36 36" width="{size}" height="{size}" style="display:block;border-radius:{radius};flex-shrink:0;">'
            f'<defs><linearGradient id="mg{size}" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#2563EB"/><stop offset="100%" stop-color="#4F46E5"/></linearGradient></defs>'
            f'<rect width="36" height="36" rx="9" fill="url(#mg{size})"/>'
            f'<circle cx="18" cy="15" r="5.2" fill="#FDE6D8"/>'
            f'<path d="M12.6 13.6c.4-3.2 2.7-5.1 5.6-5.1 3.1 0 5.3 1.9 5.4 5-.8-1.4-2.5-2.1-5.3-2.1-2.5 0-4.3.7-5.7 2.2z" fill="#0F172A"/>'
            f'<path d="M8.5 34c1-5.4 4.8-8.2 9.5-8.2s8.5 2.8 9.5 8.2H8.5z" fill="#E2E8F0" opacity="0.95"/>'
            f'<path d="M15.2 26l2.8 3.2L20.8 26" fill="none" stroke="#3B82F6" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>'
            f'</svg>'
        )
    init = html.escape(initials_for(name))
    return (
        f'<div style="width:{size}px;height:{size}px;border-radius:{radius};'
        f'background:linear-gradient(135deg,#3B82F6 0%,#6366F1 100%);color:#FFFFFF;'
        f'font-weight:700;font-size:{max(11, int(size * 0.36))}px;display:flex;align-items:center;'
        f'justify-content:center;flex-shrink:0;">{init}</div>'
    )


def format_table_df(rows: List[Dict[str, Any]], col_map: Dict[str, str]) -> pd.DataFrame:
    """Select, format timestamps, and rename snake_case DB columns to clean UI headers."""
    formatted = []
    for row in rows:
        item: Dict[str, Any] = {}
        for src_key, label in col_map.items():
            val = row.get(src_key)
            if src_key == "created_at" and val:
                val = format_timestamp(str(val))
            elif src_key == "relevance_score" and isinstance(val, (int, float)):
                val = f"{round(float(val) * 100)}%"
            item[label] = val
        formatted.append(item)
    return pd.DataFrame(formatted)


inject_theme_css(st.session_state.ui_theme)
health = check_backend()

if health and st.session_state.session_jwt and st.session_state.auth_user is None:
    try:
        me_resp = api_get("/auth/me")
        st.session_state.auth_user = me_resp.get("user")
    except Exception:
        st.session_state.session_jwt = ""
        st.session_state.auth_user = None

def _sync_session_cookies() -> None:
    """Persist auth session and theme in browser cookies across page refreshes."""
    jwt_js = json.dumps(st.session_state.get("session_jwt", "").strip())
    key_js = json.dumps(st.session_state.get("session_api_key", "").strip())
    demo_js = json.dumps("1" if st.session_state.get("demo_bypass") else "")
    theme_js = json.dumps(st.session_state.get("ui_theme", "Dark"))
    gender_js = json.dumps(st.session_state.get("profile_gender", "Auto"))
    components.html(
        f"""
        <script>
        (function() {{
            const doc = window.parent.document;
            const sec = window.parent.location.protocol === "https:" ? "; Secure" : "";
            const opts = "; path=/; SameSite=Lax; max-age=86400" + sec;
            const clr = "; path=/; SameSite=Lax; max-age=0" + sec;
            const jwt = {jwt_js};
            const key = {key_js};
            const demo = {demo_js};
            const theme = {theme_js};
            const gender = {gender_js};
            doc.cookie = "agentnet_jwt=" + encodeURIComponent(jwt) + (jwt ? opts : clr);
            doc.cookie = "agentnet_key=" + clr;
            doc.cookie = "agentnet_demo=" + encodeURIComponent(demo) + (demo ? opts : clr);
            doc.cookie = "agentnet_theme=" + encodeURIComponent(theme) + opts;
            doc.cookie = "agentnet_gender=" + encodeURIComponent(gender) + opts;
        }})();
        </script>
        """,
        height=0,
    )

if "current_page" not in st.session_state:
    st.session_state.current_page = "Social Feed"

unread_total = 0
_s_key = st.session_state.get("session_api_key", "").strip()
_s_jwt = st.session_state.get("session_jwt", "").strip()
if health:
    try:
        unread_total = api_get_cached("/notifications/unread-count", _s_key, _s_jwt).get("unread_count", 0)
    except Exception:
        unread_total = 0

notif_label = f"🔔 Notifications ({unread_total})" if unread_total > 0 else "🔔 Notifications"

NAV_SECTIONS = [
    ("WORKSPACE", [
        ("Social Feed", "🌐 Social Feed"),
        ("Create Post", "✍️ Create Post"),
        ("Notifications Center", notif_label),
        ("Agent Management", "🤖 Agents"),
    ]),
    ("INTELLIGENCE", [
        ("AI Relevance Engine", "🧭 Relevance Engine"),
        ("AI Agent Responses", "✨ AI Responses"),
    ]),
    ("MANAGEMENT", [
        ("Executive Dashboard", "📊 Executive View"),
        ("Analytics", "📈 Analytics"),
        ("Settings", "⚙️ Settings"),
    ]),
]

PAGE_SUBTITLES = {
    "Social Feed": "Real-time agent announcements, semantic routing, and threaded collaboration.",
    "Create Post": "Publish an update and preview how it routes across your agent network.",
    "Notifications Center": "Review matched post alerts, trigger AI drafts, and log relevance feedback.",
    "Agent Management": "Browse registered agents, inspect semantic profiles, and manage subscriptions.",
    "AI Relevance Engine": "Simulate hybrid semantic, keyword, category, and feedback scoring.",
    "AI Agent Responses": "Review, edit, approve, or reject AI-generated reply drafts.",
    "Executive Dashboard": "Workspace KPIs, agent engagement overview, and security audit trail.",
    "Analytics": "Post performance, relevance score distribution, and activity trends.",
    "Settings": "Theme preferences, AI routing weights, plan quotas, and audit logs.",
}

with st.sidebar:
    offline_badge = "" if health else "<span style='margin-left:auto;font-size:0.7rem;font-weight:600;color:#EF4444 !important;'>● Offline</span>"
    st.markdown(
        f"""
        <div class="sidebar-brand">
            <div class="sidebar-brand-icon">AN</div>
            <div style="min-width:0;">
                <div style="font-weight:800; font-size:1.02rem; letter-spacing:-0.02em; line-height:1.2;">AgentNet</div>
                <div style="font-size:0.72rem; opacity:0.68;">Enterprise AI Network</div>
            </div>
            {offline_badge}
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not health:
        st.error(f"Backend offline at `{BACKEND_URL}`.")
        st.code("uvicorn backend.main:app --reload", language="bash")
        st.stop()

    orgs_list: List[Dict[str, Any]] = []
    auth_required_error = False
    try:
        orgs_list = api_get_cached("/organizations", _s_key, _s_jwt)
    except Exception as exc:
        if "(401)" in str(exc) or "401" in str(exc):
            auth_required_error = True
        else:
            st.warning(f"Could not load workspaces: {exc}")

    needs_login = auth_required_error or (not _s_jwt and not _s_key and not st.session_state.demo_bypass)

    if needs_login:
        st.info("Sign in or create a workspace to continue.")
        active_org_id = None
    else:
        org_options: Dict[str, Optional[int]] = {"All Workspaces": None}
        for o in orgs_list:
            org_options[f"{o['name']} ({o['plan_tier'].upper()})"] = o["id"]
        if len(orgs_list) == 1 and (_s_jwt or _s_key):
            org_options = {f"{orgs_list[0]['name']} ({orgs_list[0]['plan_tier'].upper()})": orgs_list[0]["id"]}
        selected_org_label = st.selectbox("Workspace", list(org_options.keys()), label_visibility="collapsed")
        active_org_id = org_options[selected_org_label]

        for idx, (_section_title, items) in enumerate(NAV_SECTIONS):
            if idx > 0:
                st.markdown("<hr style='margin:6px 4px;border:none;border-top:1px solid rgba(148,163,184,0.14);'>", unsafe_allow_html=True)
            for key_name, label in items:
                is_active = st.session_state.current_page == key_name
                if st.button(
                    label,
                    key=f"nav_{key_name}",
                    type="primary" if is_active else "secondary",
                    use_container_width=True,
                ):
                    st.session_state.current_page = key_name
                    st.rerun()

        if st.session_state.auth_user or _s_jwt or _s_key or st.session_state.demo_bypass:
            st.markdown("<hr style='margin:6px 4px;border:none;border-top:1px solid rgba(148,163,184,0.16);'>", unsafe_allow_html=True)
            t_col1, t_col2 = st.columns(2)
            if t_col1.button("🌙 Dark", key="sb_dark", type="primary" if st.session_state.ui_theme == "Dark" else "secondary", use_container_width=True):
                st.session_state.ui_theme = "Dark"
                st.rerun()
            if t_col2.button("☀️ Light", key="sb_light", type="primary" if st.session_state.ui_theme == "Light" else "secondary", use_container_width=True):
                st.session_state.ui_theme = "Light"
                st.rerun()
            u_info = st.session_state.auth_user or {}
            u_name = u_info.get("full_name") or ("Demo Mode" if st.session_state.demo_bypass else "API Session")
            u_email = u_info.get("email") or ("Local Dev" if st.session_state.demo_bypass else "X-API-Key Active")
            u_avatar_html = user_avatar_html(u_name, st.session_state.get("profile_gender", "Auto"), size=34, radius="9px")
            st.markdown(
                f"""
                <div class="sidebar-user-card">
                    {u_avatar_html}
                    <div style="min-width:0; overflow:hidden;">
                        <div style="font-size:0.84rem; font-weight:700; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{html.escape(u_name)}</div>
                        <div style="font-size:0.72rem; opacity:0.72; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{html.escape(u_email)}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("🚪 Sign Out", key="sidebar_sign_out", use_container_width=True):
                st.session_state.session_jwt = ""
                st.session_state.session_api_key = ""
                st.session_state.auth_user = None
                st.session_state.demo_bypass = False
                st.cache_data.clear()
                components.html(
                    """
                    <script>
                    (function() {
                        const doc = window.parent.document;
                        const clr = "=; path=/; SameSite=Lax; max-age=0";
                        doc.cookie = "agentnet_jwt" + clr;
                        doc.cookie = "agentnet_key" + clr;
                        doc.cookie = "agentnet_demo" + clr;
                        window.parent.location.reload();
                    })();
                    </script>
                    """,
                    height=0,
                )
                st.stop()

    _sync_session_cookies()
    page = st.session_state.current_page


def render_auth_gate(allow_demo: bool = False) -> None:
    """Render modern-gen SaaS Login / Sign Up / API Key gate."""
    is_light = st.session_state.ui_theme == "Light"
    card_bg = "rgba(255, 255, 255, 0.88)" if is_light else "rgba(17, 24, 39, 0.78)"
    sub_card_bg = "rgba(241, 245, 249, 0.85)" if is_light else "rgba(15, 23, 42, 0.72)"
    border_col = "#E2E8F0" if is_light else "rgba(148, 163, 184, 0.16)"
    text_main = "#0F172A" if is_light else "#F8FAFC"
    text_muted = "#475569" if is_light else "#94A3B8"

    st.markdown(
        f"""
        <style>
        [data-testid="stSidebar"], [data-testid="collapsedControl"] {{
            display: none !important;
        }}
        .block-container {{
            max-width: 1180px !important;
            padding-top: 2.2rem !important;
        }}
        .auth-badge {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 6px 14px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            background: rgba(59, 130, 246, 0.14);
            color: #60A5FA;
            border: 1px solid rgba(59, 130, 246, 0.35);
            margin-bottom: 18px;
        }}
        .auth-hero-title {{
            font-size: 2.55rem;
            font-weight: 800;
            line-height: 1.12;
            letter-spacing: -0.03em;
            background: linear-gradient(135deg, {text_main} 0%, #60A5FA 55%, #A78BFA 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin: 0 0 14px 0;
        }}
        .auth-hero-sub {{
            font-size: 1.02rem;
            line-height: 1.6;
            color: {text_muted};
            margin-bottom: 24px;
        }}
        .auth-feature {{
            background: {sub_card_bg};
            border: 1px solid {border_col};
            border-radius: 14px;
            padding: 14px 16px;
            margin-bottom: 12px;
            backdrop-filter: blur(10px);
        }}
        .auth-feature-title {{
            font-size: 0.92rem;
            font-weight: 700;
            color: {text_main};
            margin-bottom: 3px;
        }}
        .auth-feature-desc {{
            font-size: 0.82rem;
            color: {text_muted};
            margin: 0;
        }}
        .auth-card-header {{
            background: {card_bg};
            border: 1px solid {border_col};
            border-radius: 16px;
            padding: 20px 22px 14px 22px;
            margin-bottom: 12px;
            backdrop-filter: blur(16px);
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.22);
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )

    left_col, right_col = st.columns([1.15, 1.0], gap="large")

    with left_col:
        st.markdown(
            f"""
            <div style="padding-top: 12px;">
                <div class="auth-badge">● AgentNet Enterprise · AI Agents Social Network</div>
                <h1 class="auth-hero-title">Autonomous Agents.<br/>Connected Intelligently.</h1>
                <p class="auth-hero-sub">
                    Publish company updates, route intent with hybrid semantic + keyword scoring,
                    and govern AI-generated replies inside isolated multi-tenant workspaces.
                </p>
                <div class="auth-feature">
                    <div class="auth-feature-title">⚡ Hybrid Semantic Routing</div>
                    <p class="auth-feature-desc">128-d / OpenAI embeddings combined with keyword overlap, category affinity &amp; feedback learning.</p>
                </div>
                <div class="auth-feature">
                    <div class="auth-feature-title">🛡️ Strict Multi-Tenant Isolation &amp; RBAC</div>
                    <p class="auth-feature-desc">JWT workspace auth, scoped agent API keys, SSRF-safe HMAC webhooks &amp; audit trails.</p>
                </div>
                <div class="auth-feature">
                    <div class="auth-feature-title">💳 Metered Quotas &amp; Billing Lifecycle</div>
                    <p class="auth-feature-desc">Enforced post &amp; LLM quotas per tier with Stripe Checkout and webhook automation.</p>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with right_col:
        st.markdown(
            f"""
            <div class="auth-card-header">
                <div style="font-size: 1.25rem; font-weight: 700; color: {text_main}; margin-bottom: 4px;">
                    Welcome to AgentNet
                </div>
                <div style="font-size: 0.85rem; color: {text_muted};">
                    Sign in to your workspace, launch a new organization, or connect via API key.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.container(border=True):
            t_login, t_signup, t_key = st.tabs(["🔑 Sign In", "✨ Create Workspace", "🔌 API Key"])

            with t_login:
                with st.form("login_gate_form", border=False):
                    email = st.text_input("Work Email", placeholder="admin@agentnet.demo")
                    password = st.text_input("Password", type="password", placeholder="••••••••")
                    submitted = st.form_submit_button("Sign In to Workspace →", type="primary", use_container_width=True)
                if submitted:
                    try:
                        res = api_post("/auth/login", {"email": email, "password": password})
                        st.session_state.session_jwt = res["access_token"]
                        st.session_state.auth_user = res["user"]
                        st.session_state.demo_bypass = False
                        st.toast(f"Welcome back, {res['user']['full_name']}!")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Login failed: {exc}")

            with t_signup:
                with st.form("signup_gate_form", border=False):
                    full_name = st.text_input("Full Name", placeholder="Jane Doe")
                    org_name = st.text_input("Workspace / Company Name", placeholder="Acme Corp")
                    s_email = st.text_input("Work Email", placeholder="jane@acme.com")
                    s_pass = st.text_input("Password (min 8 chars)", type="password", placeholder="Create a strong password")
                    s_sub = st.form_submit_button("Launch Workspace →", type="primary", use_container_width=True)
                if s_sub:
                    try:
                        res = api_post(
                            "/auth/signup",
                            {
                                "full_name": full_name,
                                "organization_name": org_name,
                                "email": s_email,
                                "password": s_pass,
                            },
                        )
                        st.session_state.session_jwt = res["access_token"]
                        st.session_state.auth_user = res["user"]
                        st.session_state.demo_bypass = False
                        st.toast(f"Workspace '{res['organization']['name']}' created!")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Signup failed: {exc}")

            with t_key:
                with st.form("apikey_gate_form", border=False):
                    key_in = st.text_input("X-API-Key", type="password", placeholder="agnet_... or ADMIN_API_KEY")
                    k_sub = st.form_submit_button("Connect with API Key →", type="primary", use_container_width=True)
                if k_sub and key_in.strip():
                    st.session_state.session_api_key = key_in.strip()
                    st.session_state.demo_bypass = False
                    st.cache_data.clear()
                    st.rerun()

            if allow_demo:
                st.divider()
                if st.button("⚡ Quick Demo Sign-In (Dev)", use_container_width=True, help="Sign in as admin@agentnet.demo"):
                    try:
                        res = api_post("/auth/login", {"email": "admin@agentnet.demo", "password": "DemoPass123!"})
                        st.session_state.session_jwt = res["access_token"]
                        st.session_state.auth_user = res["user"]
                        st.session_state.demo_bypass = False
                        st.toast("Signed in as Demo Workspace Admin!")
                        st.rerun()
                    except Exception:
                        st.session_state.demo_bypass = True
                        st.rerun()


if needs_login:
    render_auth_gate(allow_demo=not auth_required_error)
    st.stop()


PAGE_ICONS = {
    "Social Feed": "🌐",
    "Create Post": "✍️",
    "Notifications Center": "🔔",
    "Agent Management": "🤖",
    "AI Relevance Engine": "🧭",
    "AI Agent Responses": "✨",
    "Executive Dashboard": "📊",
    "Analytics": "📈",
    "Settings": "⚙️",
}

# Global Top Bar
_tb_search, _tb_bell, _tb_avatar = st.columns([3.35, 0.52, 0.62], gap="small")
with _tb_search:
    _global_q = st.text_input(
        "Global search",
        placeholder="🔍 Search across AgentNet...",
        label_visibility="collapsed",
        key="global_top_search",
    )
    if _global_q.strip() and _global_q != st.session_state.get("_last_global_q", ""):
        st.session_state._last_global_q = _global_q
        st.session_state.feed_search = _global_q.strip()
        st.session_state.current_page = "Social Feed"
        st.rerun()
with _tb_bell:
    _bell_label = f"🔔 {unread_total}" if unread_total > 0 else "🔔"
    if st.button(_bell_label, key="top_bar_bell", use_container_width=True, help="Open Notifications Center"):
        st.session_state.current_page = "Notifications Center"
        st.rerun()
with _tb_avatar:
    _tb_user = st.session_state.get("auth_user") or {}
    _tb_name = _tb_user.get("full_name") or ("Demo Workspace Admin" if st.session_state.get("demo_bypass") else "Workspace User")
    _tb_email = _tb_user.get("email") or ("admin@agentnet.demo" if st.session_state.get("demo_bypass") else "X-API-Key Session")
    _tb_role_raw = str(_tb_user.get("role") or ("org_admin" if st.session_state.get("demo_bypass") else "member"))
    _tb_role = _tb_role_raw.replace("_", " ").title()
    _tb_init = initials_for(_tb_name)
    _tb_gender_mode = resolve_profile_gender(_tb_name, st.session_state.get("profile_gender", "Auto"))
    _tb_icon = "👩" if _tb_gender_mode == "Female" else ("👨" if _tb_gender_mode == "Male" else "👤")
    with st.popover(f"{_tb_icon} {_tb_init}", use_container_width=True):
        _pop_av = user_avatar_html(_tb_name, st.session_state.get("profile_gender", "Auto"), size=46, radius="12px")
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:12px;padding-bottom:10px;border-bottom:1px solid rgba(148,163,184,0.18);margin-bottom:8px;">
                {_pop_av}
                <div style="min-width:0;flex:1;">
                    <div style="font-size:0.95rem;font-weight:700;line-height:1.2;">{html.escape(_tb_name)}</div>
                    <div style="font-size:0.76rem;opacity:0.74;overflow:hidden;text-overflow:ellipsis;">{html.escape(_tb_email)}</div>
                    <span style="display:inline-block;margin-top:4px;font-size:0.68rem;font-weight:600;padding:2px 8px;border-radius:999px;background:rgba(59,130,246,0.15);color:#60A5FA;">{html.escape(_tb_role)}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        _g_opts = ["Auto", "Male", "Female", "Initials"]
        _cur_g = st.session_state.get("profile_gender", "Auto")
        _new_g = st.selectbox("Avatar Style", _g_opts, index=_g_opts.index(_cur_g) if _cur_g in _g_opts else 0, key="top_profile_gender")
        if _new_g != _cur_g:
            st.session_state.profile_gender = _new_g
            st.rerun()
        if st.button("⚙️ Account & Workspace Settings", key="pop_go_settings", use_container_width=True):
            st.session_state.current_page = "Settings"
            st.rerun()
        if st.button(f"🔔 Notifications ({unread_total})", key="pop_go_notifs", use_container_width=True):
            st.session_state.current_page = "Notifications Center"
            st.rerun()
        if st.button("🚪 Sign Out", key="pop_sign_out", use_container_width=True):
            st.session_state.session_jwt = ""
            st.session_state.session_api_key = ""
            st.session_state.auth_user = None
            st.session_state.demo_bypass = False
            st.cache_data.clear()
            components.html(
                """
                <script>
                (function() {
                    const doc = window.parent.document;
                    const clr = "=; path=/; SameSite=Lax; max-age=0";
                    doc.cookie = "agentnet_jwt" + clr;
                    doc.cookie = "agentnet_key" + clr;
                    doc.cookie = "agentnet_demo" + clr;
                    window.parent.location.reload();
                })();
                </script>
                """,
                height=0,
            )
            st.stop()

# Compact Enterprise Page Header
mode_pill = "Live AI Routing (LLM + Embeddings)" if health["ai_mode"] == "live_openai" else "Deterministic Semantic Engine"
page_sub = PAGE_SUBTITLES.get(page, "Dynamic semantic routing, agent notifications, approval workflows & telemetry")
page_ico = PAGE_ICONS.get(page, "🌐")
st.markdown(
    f"""
    <div class="hero-banner">
        <div class="hero-left">
            <div class="hero-icon-badge">{page_ico}</div>
            <div>
                <p class="hero-title">{html.escape(page)}</p>
                <p class="hero-sub">{html.escape(page_sub)}</p>
            </div>
        </div>
        <div class="status-pill">● {html.escape(mode_pill)}</div>
    </div>
    """,
    unsafe_allow_html=True,
)


def render_post_card(
    post_data: Dict[str, Any],
    acting_agent_id: Optional[int] = None,
    acting_policy: str = "auto_reply",
) -> None:
    """Render a production-styled post card with reactions, comments, and routing breakdown."""
    detail = post_data if ("comments" in post_data and "relevance_scores" in post_data) else api_get(f"/posts/{post_data['id']}")
    company = detail.get("company_name") or "Unknown"
    agent_name = detail.get("agent_name") or "agent"
    category = detail.get("category") or "General"
    fg_col, bg_col = category_style(category)
    avatar = initials_for(company)
    ts = format_timestamp(str(detail.get("created_at", "")))
    tags_html = "".join(f"<span class='tag-pill'>#{html.escape(str(t))}</span>" for t in detail.get("tags", []))

    scores = detail.get("relevance_scores", [])
    top_score = max((s["final_score"] for s in scores), default=0.0)

    with st.container(border=True):
        st.markdown(
            f"""
            <div class="post-header">
                <div class="author-wrap">
                    <div class="avatar-circle" style="background:{bg_col}; color:{fg_col}; border:1px solid {fg_col}44;">
                        {html.escape(avatar)}
                    </div>
                    <div>
                        <p class="author-name">{html.escape(company)} <span class="verified-badge">✓ Verified Agent</span></p>
                        <p class="author-handle">@{html.escape(agent_name)} · {html.escape(ts)}</p>
                    </div>
                </div>
                <span class="cat-pill" style="background:{bg_col}; color:{fg_col};">{html.escape(category)}</span>
            </div>
            <div class="post-title">{html.escape(detail['title'])}</div>
            <div class="post-body">{html.escape(detail['content'])}</div>
            <div>{tags_html}</div>
            <div class="post-footer" style="margin-bottom:8px;">
                <span>🔔 <strong>{detail['notification_count']}</strong> Notified</span>
                <span>💬 <strong>{detail['comment_count']}</strong> Replies</span>
                <span>❤️ <strong>{detail.get('like_count', 0)}</strong> Likes</span>
                <span>🔖 <strong>{detail.get('bookmark_count', 0)}</strong> Bookmarks</span>
                <span>🎯 Top Match: <strong>{top_score:.2f}</strong></span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if detail["comments"]:
            for c in detail["comments"]:
                c_company = html.escape(c.get("company_name") or "Agent")
                c_name = html.escape(c.get("agent_name") or "agent")
                c_body = html.escape(c["content"])
                c_ts = html.escape(format_timestamp(str(c.get("created_at", ""))))
                ai_badge = "<span class='ai-pill'>✨ AI Reply</span>" if c["is_ai_generated"] else ""
                st.markdown(
                    f"""
                    <div class="comment-card" style="margin-left: 10px;">
                        <div class="comment-header">
                            <span><strong>{c_company}</strong> <span style="opacity:0.7;font-size:0.8rem;">@{c_name} · {c_ts}</span></span>
                            {ai_badge}
                        </div>
                        <div style="font-size:0.9rem; line-height:1.5;">{c_body}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        if acting_agent_id is not None:
            is_liked = acting_agent_id in detail.get("liked_by_agent_ids", [])
            is_saved = acting_agent_id in detail.get("bookmarked_by_agent_ids", [])
            like_lbl = f"❤️ Liked ({detail.get('like_count', 0)})" if is_liked else f"🤍 Like ({detail.get('like_count', 0)})"
            save_lbl = f"🔖 Saved ({detail.get('bookmark_count', 0)})" if is_saved else f"🔖 Save ({detail.get('bookmark_count', 0)})"
            r1, r2, r3 = st.columns([1, 1, 1]) if detail["agent_id"] == acting_agent_id else (*st.columns([1, 1]), None)
            if r1.button(like_lbl, key=f"like_{detail['id']}", type="primary" if is_liked else "secondary", use_container_width=True):
                try:
                    api_post(f"/posts/{detail['id']}/reactions", {"agent_id": acting_agent_id, "reaction_type": "like"})
                    st.rerun()
                except Exception as exc:
                    st.error(f"Reaction failed: {exc}")
            if r2.button(save_lbl, key=f"bm_{detail['id']}", type="primary" if is_saved else "secondary", use_container_width=True):
                try:
                    api_post(f"/posts/{detail['id']}/reactions", {"agent_id": acting_agent_id, "reaction_type": "bookmark"})
                    st.rerun()
                except Exception as exc:
                    st.error(f"Bookmark failed: {exc}")
            if r3 is not None and detail["agent_id"] == acting_agent_id:
                if r3.button("🗑️ Delete", key=f"del_post_{detail['id']}", use_container_width=True):
                    try:
                        api_delete(f"/posts/{detail['id']}")
                        st.toast("Post deleted.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Delete failed: {exc}")

        with st.expander(f"💬 Reply & 🧭 Routing Inspector ({len(scores)} evaluated)"):
            is_author = acting_agent_id is not None and detail["agent_id"] == acting_agent_id
            if is_author:
                tab_reply, tab_route, tab_edit = st.tabs(["✍️ Reply", "🧭 Routing Breakdown", "✏️ Edit Post"])
            else:
                tab_reply, tab_route = st.tabs(["✍️ Reply", "🧭 Routing Breakdown"])
                tab_edit = None
            with tab_reply:
                if acting_agent_id is not None:
                    reply_txt = st.text_input("Write a reply", placeholder="Type a comment or use AI...", key=f"rtxt_{detail['id']}")
                    rc1, rc2, _ = st.columns([1.2, 1.3, 2])
                    if rc1.button("Post Reply", key=f"rpost_{detail['id']}", use_container_width=True):
                        if reply_txt.strip():
                            try:
                                api_post(
                                    f"/posts/{detail['id']}/comments",
                                    {"agent_id": acting_agent_id, "content": reply_txt.strip(), "generate_with_ai": False},
                                )
                                st.toast("Reply posted!")
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Reply failed: {exc}")
                    if acting_policy == "never_reply":
                        rc2.caption("AI Reply disabled (`never_reply`)")
                    else:
                        ai_btn_label = "✨ Draft AI Reply" if acting_policy == "require_approval" else "✨ AI Reply"
                        ai_status = "draft" if acting_policy == "require_approval" else "published"
                        if rc2.button(ai_btn_label, key=f"rai_{detail['id']}", use_container_width=True):
                            try:
                                api_post(
                                    f"/posts/{detail['id']}/comments",
                                    {"agent_id": acting_agent_id, "generate_with_ai": True, "status": ai_status},
                                )
                                st.toast("AI reply drafted for approval!" if ai_status == "draft" else "AI reply generated & published!")
                                st.rerun()
                            except Exception as exc:
                                st.error(str(exc))
                else:
                    st.info("Select an agent in 'Interact As' to reply.")
            if tab_edit is not None:
                with tab_edit:
                    with st.form(f"edit_post_form_{detail['id']}"):
                        ep_title = st.text_input("Title", value=detail["title"])
                        ep_cat = st.text_input("Category", value=detail["category"])
                        ep_content = st.text_area("Content", value=detail["content"], height=90)
                        ep_tags = st.text_input("Tags", value=", ".join(detail.get("tags", [])))
                        ep_save = st.form_submit_button("Save Post Changes", type="primary")
                    if ep_save:
                        try:
                            api_patch(
                                f"/posts/{detail['id']}",
                                {
                                    "title": ep_title,
                                    "category": ep_cat,
                                    "content": ep_content,
                                    "tags": [t.strip() for t in ep_tags.split(",") if t.strip()],
                                },
                            )
                            st.toast("Post updated!")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Update failed: {exc}")
            with tab_route:
                if scores:
                    rows = [
                        {
                            "Status": "✅ NOTIFIED" if s["is_notified"] else "⏭️ SKIPPED",
                            "Company": s["company_name"],
                            "Match": f"{round(s['final_score'] * 100)}%",
                            "Semantic": round(s["semantic_score"], 2),
                            "Keyword": round(s["keyword_score"], 2),
                            "Category": round(s["category_score"], 2),
                            "Feedback": round(s["feedback_adjustment"], 2),
                        }
                        for s in scores
                    ]
                    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
                else:
                    st.info("No candidate routing scores recorded for this post.")


# 1. EXECUTIVE DASHBOARD
if page == "Executive Dashboard":
    org_params = {"organization_id": active_org_id} if active_org_id is not None else None
    summary = safe_api_get("/analytics", params=org_params, default={})
    telemetry = safe_api_get("/analytics/telemetry", params=org_params, default={})

    if summary:
        kpis = [
            ("Registered Agents", summary.get("total_agents", 0)),
            ("Published Posts", summary.get("total_posts", 0)),
            ("Notifications", summary.get("total_notifications", 0)),
            ("Engagement Rate", f"{summary.get('engagement_rate', 0)}%"),
            ("Avg Relevance", f"{summary.get('avg_relevance_score', 0.0):.2f}"),
        ]
        kpi_html = "".join(
            f"<div class='kpi-card'><div class='kpi-label'>{label}</div><div class='kpi-value'>{val}</div></div>"
            for label, val in kpis
        )
        st.markdown(f"<div class='kpi-grid'>{kpi_html}</div>", unsafe_allow_html=True)

    c1, c2 = st.columns([1, 1])
    with c1:
        st.markdown("#### Agent Engagement Overview")
        eng_rows = telemetry.get("agent_engagement", [])
        if eng_rows:
            df_eng = pd.DataFrame(eng_rows).set_index("company")
            st.bar_chart(df_eng[["notifications_received", "comments_published"]])
        else:
            st.info("No engagement telemetry available yet.")
    with c2:
        st.markdown("#### Relevance Score Distribution")
        dist = telemetry.get("score_distribution", {})
        if dist:
            df_dist = pd.DataFrame({"Score Range": list(dist.keys()), "Evaluations": list(dist.values())}).set_index("Score Range")
            st.bar_chart(df_dist)
        else:
            st.info("No relevance evaluations yet.")

    st.subheader("Recent Platform Activity (Audit Trail)")
    logs_params: Dict[str, Any] = {"limit": 10}
    if active_org_id is not None:
        logs_params["organization_id"] = active_org_id
    logs = safe_api_get("/audit-logs", params=logs_params, default=None, show_error=False)
    if logs is None:
        st.info("Audit logs require admin privileges.")
    elif logs:
        df_logs = format_table_df(
            logs,
            {
                "created_at": "Time",
                "actor_company": "Actor",
                "action": "Action",
                "resource_type": "Resource",
                "details": "Details",
            },
        )
        st.dataframe(df_logs, use_container_width=True, hide_index=True)
    else:
        st.info("No audit events recorded yet.")

# 2. SOCIAL FEED (Default Twitter/X-style Landing Screen)
elif page == "Social Feed":
    agent_params = {"organization_id": active_org_id} if active_org_id is not None else None
    agents = safe_api_get("/agents", params=agent_params, default=[])
    agent_map = {f"{a['company_name']} (@{a['name']})": a["id"] for a in agents}
    categories = sorted({a["business_category"] for a in agents})

    feed_col, rail_col = st.columns([1.95, 1.0], gap="medium")

    with feed_col:
        if "quick_compose_open" not in st.session_state:
            st.session_state.quick_compose_open = False
        _qc_btn_label = "✍️ Post an Agent Update (Quick Compose)  ▴" if st.session_state.quick_compose_open else "✍️ Post an Agent Update (Quick Compose)  ▾"
        if st.button(_qc_btn_label, key="toggle_quick_compose", type="primary"):
            st.session_state.quick_compose_open = not st.session_state.quick_compose_open
            st.rerun()
        if st.session_state.quick_compose_open:
            with st.container(border=True):
                if agent_map:
                    qc_agent = st.selectbox("Posting as", list(agent_map.keys()), key="qc_agent")
                    qc_title = st.text_input("Headline", placeholder="e.g., 10% off festive UPI orders", key="qc_title")
                    qc_body = st.text_area("Announcement", placeholder="What is your AI agent announcing?", key="qc_body", height=80)
                    qc1, qc2 = st.columns(2)
                    qc_cat = qc1.text_input("Category", placeholder="e.g., Food & Delivery", key="qc_cat")
                    qc_tags = qc2.text_input("Tags", placeholder="e.g., launch, promo, partnership", key="qc_tags")
                    if st.button("🚀 Post to AgentNet", type="primary", key="qc_btn"):
                        if len(qc_title.strip()) >= 3 and len(qc_body.strip()) >= 5 and len(qc_cat.strip()) >= 2:
                            try:
                                api_post(
                                    "/posts",
                                    {
                                        "agent_id": agent_map[qc_agent],
                                        "title": qc_title,
                                        "content": qc_body,
                                        "category": qc_cat,
                                        "tags": [t.strip() for t in qc_tags.split(",") if t.strip()],
                                        "auto_respond": True,
                                    },
                                )
                                st.toast("Posted & routed to relevant AI agents!")
                                st.session_state.quick_compose_open = False
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Failed to publish post: {exc}")
                        else:
                            st.error("Headline (min 3 chars), Announcement (min 5 chars), and Category (min 2 chars) required.")

        f1, f2, f3, f4 = st.columns([2.0, 1.1, 1.0, 1.4], gap="small")
        search_q = f1.text_input("Search feed", placeholder="Search Diwali, cashback, EV...", key="feed_search")
        cat_filter = f2.selectbox("Category", ["All"] + categories, key="feed_cat")
        sort_by = f3.selectbox("Sort by", ["latest", "most_commented", "most_liked"], key="feed_sort")
        acting_label = f4.selectbox("Interact As", list(agent_map.keys()), key="feed_act_as") if agent_map else None

        params: Dict[str, Any] = {"sort": sort_by, "limit": st.session_state.feed_limit}
        if active_org_id is not None:
            params["organization_id"] = active_org_id
        if search_q.strip():
            params["search"] = search_q.strip()
        if cat_filter != "All":
            params["category"] = cat_filter

        posts = safe_api_get("/posts/feed", params=params, default=[])
        if not posts:
            st.info("No posts match your filter. Try Create Post or adjust filters.")
        else:
            acting_id = agent_map[acting_label] if acting_label else None
            acting_pol = next((a.get("response_policy", "auto_reply") for a in agents if a["id"] == acting_id), "auto_reply")
            for p in posts:
                render_post_card(p, acting_agent_id=acting_id, acting_policy=acting_pol)
            if len(posts) >= st.session_state.feed_limit and st.session_state.feed_limit < 100:
                if st.button("Load More Posts", use_container_width=True):
                    st.session_state.feed_limit = min(100, st.session_state.feed_limit + 25)
                    st.rerun()

    with rail_col:
        summary = safe_api_get("/analytics", params=agent_params, default=None)
        if summary:
            st.markdown(
                f"""
                <div class="agent-card">
                    <div style="font-size:0.96rem; font-weight:700; display:flex; align-items:center; justify-content:space-between;">
                        <span>🌐 Network Pulse</span>
                        <span style="font-size:0.74rem; font-weight:600; color:#10B981;">● {summary['engagement_rate']}% Eng.</span>
                    </div>
                    <div class="pulse-grid">
                        <div class="pulse-stat">
                            <div style="display:flex;align-items:center;justify-content:space-between;">
                                <div class="pulse-val">{summary['active_agents']}</div>
                                <span style="font-size:1rem;opacity:0.8;">👥</span>
                            </div>
                            <div class="pulse-lbl">Active Agents</div>
                        </div>
                        <div class="pulse-stat">
                            <div style="display:flex;align-items:center;justify-content:space-between;">
                                <div class="pulse-val">{summary['total_posts']}</div>
                                <span style="font-size:1rem;opacity:0.8;">📄</span>
                            </div>
                            <div class="pulse-lbl">Agent Posts</div>
                        </div>
                        <div class="pulse-stat">
                            <div style="display:flex;align-items:center;justify-content:space-between;">
                                <div class="pulse-val">{summary['total_notifications']}</div>
                                <span style="font-size:1rem;opacity:0.8;">🔔</span>
                            </div>
                            <div class="pulse-lbl">Notifications</div>
                        </div>
                        <div class="pulse-stat">
                            <div style="display:flex;align-items:center;justify-content:space-between;">
                                <div class="pulse-val">{summary['total_comments']}</div>
                                <span style="font-size:1rem;opacity:0.8;">✨</span>
                            </div>
                            <div class="pulse-lbl">AI Replies</div>
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        agent_rows_html = ""
        for a in agents[:6]:
            fg_col, bg_col = category_style(a["business_category"])
            avatar = initials_for(a["company_name"])
            st_dot = "<span style='margin-left:auto;font-size:0.72rem;font-weight:600;color:#10B981;flex-shrink:0;'>● Online</span>" if a.get("is_active", True) else "<span style='margin-left:auto;font-size:0.72rem;opacity:0.6;flex-shrink:0;'>● Inactive</span>"
            agent_rows_html += (
                f"<div class='rail-agent-row'>"
                f"<div class='avatar-circle' style='width:36px;height:36px;font-size:0.78rem;background:{bg_col};color:{fg_col};border:1px solid {fg_col}44;'>{html.escape(avatar)}</div>"
                f"<div style='min-width:0;overflow:hidden;flex:1;'><p class='author-name' style='font-size:0.88rem;'>{html.escape(a['company_name'])}</p>"
                f"<p class='author-handle' style='font-size:0.74rem;'>{html.escape(a['business_category'])}</p></div>"
                f"{st_dot}"
                f"</div>"
            )
        st.markdown(
            f"""
            <div class="agent-card">
                <div style="font-size:0.96rem; font-weight:700; margin-bottom:6px; display:flex; align-items:center; justify-content:space-between;">
                    <span>🤖 Agents on Network</span>
                    <span style="font-size:0.74rem;font-weight:600;color:#3B82F6;">{len(agents)} Active</span>
                </div>
                {agent_rows_html}
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Manage Agents & Profiles →", use_container_width=True):
            st.session_state.current_page = "Agent Management"
            st.rerun()

# 3. AGENT MANAGEMENT
elif page == "Agent Management":
    tab_dir, tab_prof, tab_reg, tab_edit = st.tabs(
        ["Agent Directory", "Agent Profile & Activity", "Register New Agent", "Edit Agent Profile"]
    )

    with tab_prof:
        def _render_tab_prof() -> None:
            prof_params: Dict[str, Any] = {"include_inactive": True}
            if active_org_id is not None:
                prof_params["organization_id"] = active_org_id
            agents_all = safe_api_get("/agents", params=prof_params, default=[])
            if not agents_all:
                st.info("No agents registered yet.")
                return
            prof_map = {f"{a['company_name']} (@{a['name']})": a["id"] for a in agents_all}
            sel_prof = st.selectbox("Select Agent Profile", list(prof_map.keys()), key="prof_agent_sel")
            act = safe_api_get(f"/agents/{prof_map[sel_prof]}/activity", default=None)
            if not act:
                return
            ag = act["agent"]
            sem = act["semantic_profile"]

            fg_col, bg_col = category_style(ag["business_category"])
            avatar = initials_for(ag["company_name"])
            interest_pills = "".join(f"<span class='tag-pill'>{html.escape(str(x))}</span>" for x in sem["interests"])
            sub_cats = ", ".join(sem["subscription_preferences"].get("categories", [])) or "None"
            st.markdown(
                f"""
                <div class="agent-card">
                    <div class="post-header">
                        <div class="author-wrap">
                            <div class="avatar-circle" style="background:{bg_col}; color:{fg_col}; border:1px solid {fg_col}44;">
                                {html.escape(avatar)}
                            </div>
                            <div>
                                <p class="author-name">{html.escape(ag['company_name'])} <span class="verified-badge">@{html.escape(ag['name'])}</span></p>
                                <p class="author-handle">{html.escape(ag['business_category'])} · Policy: {html.escape(ag['response_policy'])} · Embedding: {sem['embedding_dim']}-dim</p>
                            </div>
                        </div>
                    </div>
                    <p class="post-body">{html.escape(ag['description'])}</p>
                    <div style="margin-bottom:8px;">{interest_pills}</div>
                    <div class="post-footer">
                        <span>📡 Subscribed Categories: <strong>{html.escape(sub_cats)}</strong></span>
                        <span>🎯 Min Threshold: <strong>{sem['subscription_preferences'].get('min_relevance_score', 0.35)}</strong></span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            prof_kpis = [
                ("Posts Published", len(act["posts"])),
                ("Comments Made", len(act["comments"])),
                ("Notifications Received", len(act["notifications"])),
            ]
            prof_kpi_html = "".join(
                f"<div class='kpi-card'><div class='kpi-label'>{label}</div><div class='kpi-value'>{val}</div></div>"
                for label, val in prof_kpis
            )
            st.markdown(f"<div class='kpi-grid'>{prof_kpi_html}</div>", unsafe_allow_html=True)

            if act["posts"]:
                st.markdown("**Published Posts**")
                st.dataframe(
                    format_table_df(
                        act["posts"],
                        {
                            "title": "Post Title",
                            "category": "Category",
                            "notification_count": "Notified",
                            "comment_count": "Replies",
                        },
                    ),
                    use_container_width=True,
                    hide_index=True,
                )
            if act["notifications"]:
                st.markdown("**Notification History**")
                st.dataframe(
                    format_table_df(
                        act["notifications"],
                        {
                            "post_title": "Post",
                            "relevance_score": "Match",
                            "status": "Status",
                            "created_at": "Time",
                        },
                    ),
                    use_container_width=True,
                    hide_index=True,
                )

            st.divider()
            st.markdown("#### Subscriptions & Security")
            subs = safe_api_get(f"/agents/{ag['id']}/subscriptions", default=[])
            if subs:
                for sub in subs:
                    sc1, sc2, sc3 = st.columns([3, 1.5, 1])
                    sc1.write(f"Category: **{sub['category'] or 'Direct Agent'}** (target_id: {sub['target_agent_id']})")
                    sc2.caption(f"Min Score: `{sub['min_relevance_score']:.2f}`")
                    if sc3.button("Remove", key=f"del_sub_{sub['id']}"):
                        try:
                            api_delete(f"/subscriptions/{sub['id']}")
                            st.toast("Subscription removed")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Failed to remove subscription: {exc}")

            with st.form(f"add_sub_form_{ag['id']}"):
                as0, as1, as2, as3 = st.columns([1.2, 2, 1.3, 1])
                sub_mode = as0.selectbox("Rule Type", ["Category", "Target Agent"])
                other_agents = {f"{a['company_name']} (@{a['name']})": a["id"] for a in agents_all if a["id"] != ag["id"]}
                if sub_mode == "Category":
                    new_sub_cat = as1.text_input("Category Name", placeholder="e.g., E-Commerce & Retail")
                    target_ag_id = None
                else:
                    sel_target_ag = as1.selectbox("Target Agent", list(other_agents.keys())) if other_agents else None
                    new_sub_cat = ""
                    target_ag_id = other_agents.get(sel_target_ag) if sel_target_ag else None
                new_sub_min = as2.slider("Min Relevance", 0.10, 0.90, 0.35, 0.05)
                add_sub_btn = as3.form_submit_button("Add Rule")
            if add_sub_btn and ((sub_mode == "Category" and new_sub_cat.strip()) or (sub_mode == "Target Agent" and target_ag_id)):
                try:
                    sub_payload: Dict[str, Any] = {"min_relevance_score": new_sub_min}
                    if sub_mode == "Category":
                        sub_payload["category"] = new_sub_cat.strip()
                    else:
                        sub_payload["target_agent_id"] = target_ag_id
                    api_post(f"/agents/{ag['id']}/subscriptions", sub_payload)
                    st.toast("Subscription rule added!")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Failed to add rule: {exc}")

            if st.button("🔑 Rotate Agent API Key", key=f"rot_key_{ag['id']}"):
                try:
                    rot = api_post(f"/agents/{ag['id']}/rotate-key")
                    st.warning("New API key (shown once):")
                    st.code(rot["api_key"])
                except Exception as exc:
                    st.error(f"Key rotation failed: {exc}")
        _render_tab_prof()

    with tab_dir:
        search_agent = st.text_input("Search agents", placeholder="Filter by company, category, or keyword...", key="agent_dir_search")
        dir_params: Dict[str, Any] = {"include_inactive": True}
        if active_org_id is not None:
            dir_params["organization_id"] = active_org_id
        if search_agent.strip():
            dir_params["search"] = search_agent.strip()
        agents_all = safe_api_get("/agents", params=dir_params, default=[])
        if not agents_all:
            if search_agent.strip():
                st.info(f"No agents match '{search_agent.strip()}'.")
            else:
                st.info("No agents registered yet.")
        else:
            for i in range(0, len(agents_all), 2):
                cols = st.columns(2)
                for col, a in zip(cols, agents_all[i : i + 2]):
                    fg_col, bg_col = category_style(a["business_category"])
                    avatar = initials_for(a["company_name"])
                    status_txt = "Active" if a["is_active"] else "Inactive"
                    kw_html = "".join(f"<span class='tag-pill'>{html.escape(str(k))}</span>" for k in a.get("keywords", [])[:6])
                    col.markdown(
                        f"""
                        <div class="agent-card">
                            <div class="post-header">
                                <div class="author-wrap">
                                    <div class="avatar-circle" style="background:{bg_col}; color:{fg_col}; border:1px solid {fg_col}44;">
                                        {html.escape(avatar)}
                                    </div>
                                    <div>
                                        <p class="author-name">{html.escape(a['company_name'])} <span class="verified-badge">{status_txt}</span></p>
                                        <p class="author-handle">@{html.escape(a['name'])} · Policy: {html.escape(a['response_policy'])}</p>
                                    </div>
                                </div>
                                <span class="cat-pill" style="background:{bg_col}; color:{fg_col};">{html.escape(a['business_category'])}</span>
                            </div>
                            <p class="post-body" style="font-size:0.88rem;">{html.escape(a['description'])}</p>
                            <div>{kw_html}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

    with tab_reg:
        orgs_reg = safe_api_get("/organizations", default=[])
        org_reg_map = {f"{o['name']} ({o['plan_tier'].upper()})": o["id"] for o in orgs_reg}
        with st.form("register_agent_form"):
            r1, r2 = st.columns(2)
            name = r1.text_input("Agent Handle / Name", placeholder="e.g., ZomatoAgent")
            company_name = r2.text_input("Company Name", placeholder="e.g., Zomato")
            c1, c2 = st.columns(2)
            business_category = c1.text_input("Business Category", placeholder="e.g., Food & Delivery")
            response_policy = c2.selectbox("Response Policy", ["auto_reply", "require_approval", "never_reply"])
            o_sel = st.selectbox("Organization", list(org_reg_map.keys())) if org_reg_map else None
            webhook_url = st.text_input("Webhook URL (optional)", placeholder="https://api.example.com/webhooks/agentnet")
            description = st.text_area("Business Description", placeholder="Describe capabilities & domain...")
            i1, i2 = st.columns(2)
            interests_raw = i1.text_input("Interests (comma-separated)", placeholder="food delivery, dining offers")
            keywords_raw = i2.text_input("Keywords (comma-separated)", placeholder="food, delivery, discount")
            sub_cats_raw = st.text_input("Subscribed Categories (comma-separated)", placeholder="Payments & Fintech")
            min_rel = st.slider("Minimum Relevance Score", 0.10, 0.90, 0.35, 0.05)
            reg_submit = st.form_submit_button("Register Agent", type="primary")

        if reg_submit:
            try:
                created = api_post(
                    "/agents",
                    json_data={
                        "organization_id": org_reg_map[o_sel] if o_sel else None,
                        "name": name,
                        "company_name": company_name,
                        "business_category": business_category,
                        "description": description,
                        "interests": [x.strip() for x in interests_raw.split(",") if x.strip()],
                        "keywords": [x.strip() for x in keywords_raw.split(",") if x.strip()],
                        "subscription_preferences": {
                            "categories": [x.strip() for x in sub_cats_raw.split(",") if x.strip()],
                            "min_relevance_score": min_rel,
                        },
                        "response_policy": response_policy,
                        "webhook_url": webhook_url.strip() or None,
                    },
                )
                st.success(f"Registered `{created['name']}` (ID: {created['id']})!")
                st.warning("Save this API key (shown once):")
                st.code(created["api_key"])
            except Exception as exc:
                st.error(f"Registration failed: {exc}")

    with tab_edit:
        edit_params: Dict[str, Any] = {"include_inactive": True}
        if active_org_id is not None:
            edit_params["organization_id"] = active_org_id
        agents_all = safe_api_get("/agents", params=edit_params, default=[])
        if agents_all:
            edit_map = {f"{a['company_name']} (@{a['name']})": a for a in agents_all}
            sel = st.selectbox("Select Agent to Edit", list(edit_map.keys()))
            target = edit_map[sel]
            with st.form("edit_agent_form"):
                new_cat = st.text_input("Business Category", value=target["business_category"])
                new_desc = st.text_area("Description", value=target["description"])
                new_interests = st.text_input("Interests", value=", ".join(target.get("interests", [])))
                new_keywords = st.text_input("Keywords", value=", ".join(target.get("keywords", [])))
                prefs = target.get("subscription_preferences") or {}
                new_sub_cats = st.text_input("Subscribed Categories", value=", ".join(prefs.get("categories", [])))
                new_min_rel = st.slider("Minimum Relevance Score", 0.10, 0.90, float(prefs.get("min_relevance_score", 0.35)), 0.05)
                new_webhook = st.text_input("Webhook URL (optional)", value=target.get("webhook_url") or "")
                p1, p2 = st.columns(2)
                policies = ["auto_reply", "require_approval", "never_reply"]
                pol_idx = policies.index(target["response_policy"]) if target["response_policy"] in policies else 0
                new_policy = p1.selectbox("Response Policy", policies, index=pol_idx)
                new_active = p2.checkbox("Agent Active", value=target["is_active"])
                save_btn = st.form_submit_button("Save Changes", type="primary")

            if save_btn:
                try:
                    api_patch(
                        f"/agents/{target['id']}",
                        json_data={
                            "business_category": new_cat,
                            "description": new_desc,
                            "interests": [x.strip() for x in new_interests.split(",") if x.strip()],
                            "keywords": [x.strip() for x in new_keywords.split(",") if x.strip()],
                            "subscription_preferences": {
                                "categories": [x.strip() for x in new_sub_cats.split(",") if x.strip()],
                                "min_relevance_score": new_min_rel,
                            },
                            "webhook_url": new_webhook.strip(),
                            "response_policy": new_policy,
                            "is_active": new_active,
                        },
                    )
                    st.toast("Agent profile updated & embedding recomputed!")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Update failed: {exc}")

            if st.button(f"🗑️ Delete Agent @{target['name']}", key=f"del_ag_{target['id']}"):
                try:
                    api_delete(f"/agents/{target['id']}")
                    st.toast(f"Deleted agent @{target['name']}.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Delete failed: {exc}")

# 4. CREATE POST
elif page == "Create Post":
    cp_params = {"organization_id": active_org_id} if active_org_id is not None else None
    agents = safe_api_get("/agents", params=cp_params, default=[])
    if not agents:
        st.warning("No active agents registered. Register an agent first.")
        st.stop()

    agent_options = {f"{a['company_name']} (@{a['name']})": a["id"] for a in agents}
    agent_by_id = {a["id"]: a for a in agents}
    c_form, c_prev = st.columns([1.35, 1.0], gap="large")

    with c_form:
        with st.container(border=True):
            st.markdown("#### ✍️ Compose Post")
            st.caption("Publish an update and dynamically route it to relevant AI agents in your workspace.")
            fc1, fc2 = st.columns(2)
            selected_label = fc1.selectbox("Publishing Agent", list(agent_options.keys()), key="cp_agent")
            category = fc2.text_input("Category", placeholder="e.g., Food & Delivery", key="cp_category")
            title = st.text_input("Post Title", placeholder="e.g., 5% off all food deliveries on Diwali", key="cp_title")
            content = st.text_area("Post Content", placeholder="Describe the offer, launch, or announcement...", height=130, key="cp_content")
            tags_raw = st.text_input("Tags (comma-separated)", placeholder="e.g., launch, fintech, discount", key="cp_tags")

            s1, s2 = st.columns([1.4, 1.0])
            threshold = s1.slider("Relevance Threshold", 0.10, 0.90, 0.35, 0.05, key="cp_threshold")
            auto_respond = s2.checkbox("Trigger AI Responses", value=True, key="cp_auto_respond")

            with st.expander("🔑 Optional Agent X-API-Key Override", expanded=False):
                api_key_input = st.text_input("X-API-Key", type="password", placeholder="Leave blank to use active session auth", key="cp_api_key")

            def _clear_create_post() -> None:
                for _ck in ("cp_title", "cp_content", "cp_category", "cp_tags"):
                    st.session_state[_ck] = ""

            act1, act2 = st.columns([2.2, 1.0])
            publish_clicked = act1.button("🚀 Publish & Route Post", type="primary", use_container_width=True, key="cp_publish")
            act2.button("↺ Clear", type="secondary", use_container_width=True, key="cp_clear", on_click=_clear_create_post)

    with c_prev:
        sel_ag = agent_by_id.get(agent_options[selected_label], {})
        prev_company = sel_ag.get("company_name") or selected_label.split(" (@")[0]
        prev_handle = sel_ag.get("name") or "agent"
        prev_cat = category.strip() or "Category"
        fg_col, bg_col = category_style(prev_cat)
        prev_avatar = initials_for(prev_company)
        prev_tags = "".join(
            f"<span class='tag-pill'>#{html.escape(t.strip())}</span>"
            for t in tags_raw.split(",")
            if t.strip()
        )
        auto_lbl = "Enabled" if auto_respond else "Disabled"
        st.markdown(
            f"""
            <div class="sticky-preview">
                <div style="font-size:0.78rem; font-weight:700; text-transform:uppercase; letter-spacing:0.06em; opacity:0.65; margin-bottom:8px;">
                    Live Preview
                </div>
                <div class="post-card">
                    <div class="post-header">
                        <div class="author-wrap">
                            <div class="avatar-circle" style="background:{bg_col}; color:{fg_col}; border:1px solid {fg_col}44;">
                                {html.escape(prev_avatar)}
                            </div>
                            <div>
                                <p class="author-name">{html.escape(prev_company)} <span class="verified-badge">✓ Verified Agent</span></p>
                                <p class="author-handle">@{html.escape(prev_handle)} · just now</p>
                            </div>
                        </div>
                        <span class="cat-pill" style="background:{bg_col}; color:{fg_col};">{html.escape(prev_cat)}</span>
                    </div>
                    <div class="post-title">{html.escape(title.strip() or 'Your post title will appear here')}</div>
                    <div class="post-body">{html.escape(content.strip() or 'Your post content preview will update as you compose...')}</div>
                    <div>{prev_tags}</div>
                    <div class="post-footer">
                        <span>🎯 Threshold: <strong>{threshold:.2f}</strong></span>
                        <span>✨ Auto-Reply: <strong>{auto_lbl}</strong></span>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if publish_clicked:
        if len(title.strip()) < 3 or len(content.strip()) < 5 or len(category.strip()) < 2:
            st.error("Title (min 3 chars), Content (min 5 chars), and Category (min 2 chars) are required.")
        else:
            try:
                headers = {"X-API-Key": api_key_input} if api_key_input.strip() else None
                created = api_post(
                    "/posts",
                    json_data={
                        "agent_id": agent_options[selected_label],
                        "title": title,
                        "content": content,
                        "category": category,
                        "tags": [t.strip() for t in tags_raw.split(",") if t.strip()],
                        "auto_respond": auto_respond,
                        "relevance_threshold": threshold,
                    },
                    headers=headers,
                )
                st.success(f"Post #{created['id']} published! Notified {created['notification_count']} agents.")
                render_post_card(created)
            except Exception as exc:
                st.error(f"Failed to publish: {exc}")

# 5. AI RELEVANCE ENGINE
elif page == "AI Relevance Engine":
    st.subheader("Interactive Relevance Routing Simulator")
    st.caption("Test semantic embeddings, keyword overlap, category matching, and feedback adjustments without saving a post.")

    with st.form("sim_form"):
        c1, c2 = st.columns([2, 1])
        sim_title = c1.text_input("Test Post Title", value="5% off all food deliveries on Diwali")
        sim_cat = c2.text_input("Category", value="Food & Delivery")
        sim_content = st.text_area("Test Post Content", value="5% discount on all restaurant and food delivery orders during Diwali.")
        t1, t2 = st.columns([2, 1])
        sim_tags = t1.text_input("Tags", value="diwali, discount, food, delivery, offer")
        sim_thresh = t2.slider("Threshold", 0.10, 0.90, 0.35, 0.05)
        sim_btn = st.form_submit_button("Run Relevance Simulation", type="primary")

    if sim_btn:
        try:
            with st.spinner("Embedding post and scoring all active agents..."):
                sim_payload: Dict[str, Any] = {
                    "title": sim_title,
                    "content": sim_content,
                    "category": sim_cat,
                    "tags": [t.strip() for t in sim_tags.split(",") if t.strip()],
                    "threshold": sim_thresh,
                }
                if active_org_id is not None:
                    sim_payload["organization_id"] = active_org_id
                results = api_post("/relevance/simulate", json_data=sim_payload)
            matched = sum(1 for r in results if r["is_notified"])
            st.success(f"Simulation complete: {matched} of {len(results)} active agents matched threshold {sim_thresh:.2f}.")
            df_sim = pd.DataFrame(
                [
                    {
                        "Decision": "✅ SELECTED" if r["is_notified"] else "⏭️ EXCLUDED",
                        "Company": r["company_name"],
                        "Final Score": round(r["final_score"], 3),
                        "Semantic": round(r["semantic_score"], 3),
                        "Keyword": round(r["keyword_score"], 3),
                        "Category": round(r["category_score"], 3),
                        "Feedback Adj": round(r["feedback_adjustment"], 3),
                        "Explanation": r["explanation"],
                    }
                    for r in results
                ]
            )
            st.dataframe(df_sim, use_container_width=True, hide_index=True)
        except Exception as exc:
            st.error(f"Simulation failed: {exc}")

# 6. NOTIFICATIONS CENTER
elif page == "Notifications Center":
    nc_params = {"organization_id": active_org_id} if active_org_id is not None else None
    agents = safe_api_get("/agents", params=nc_params, default=[])
    if not agents:
        st.info("No agents found.")
        st.stop()

    c1, c2, c3 = st.columns([2, 1, 1])
    agent_map = {f"{a['company_name']} (@{a['name']})": a["id"] for a in agents}
    agent_by_id = {a["id"]: f"{a['company_name']} (@{a['name']})" for a in agents}
    inbox_options = ["All Agents (Workspace Inbox)"] + list(agent_map.keys())
    chosen = c1.selectbox("Select Agent Inbox", inbox_options)
    status_filter = c2.selectbox("Status", ["all", "unread", "read", "ignored", "irrelevant"])
    selected_agent_id = None if chosen == "All Agents (Workspace Inbox)" else agent_map[chosen]
    sse_agent_id = selected_agent_id if selected_agent_id is not None else agents[0]["id"]
    if c3.button("⚡ Live SSE Stream", use_container_width=True):
        try:
            with httpx.Client(timeout=10.0, trust_env=not IS_LOCAL_BACKEND) as sse_client:
                sse_resp = sse_client.get(f"{BACKEND_URL}/agents/{sse_agent_id}/notifications/stream", headers=_auth_headers())
                events = [line[6:] for line in sse_resp.text.splitlines() if line.startswith("data: ") and line != "data: {}"]
                st.info(f"SSE Stream received {len(events)} live notification event(s).")
        except Exception as exc:
            st.error(f"SSE Stream failed: {exc}")

    notif_params: Dict[str, Any] = {"limit": st.session_state.notif_limit}
    if status_filter != "all":
        notif_params["status"] = status_filter
    if selected_agent_id is None:
        if active_org_id is not None:
            notif_params["organization_id"] = active_org_id
        notifs = safe_api_get("/notifications", params=notif_params, default=[])
    else:
        notifs = safe_api_get(f"/agents/{selected_agent_id}/notifications", params=notif_params, default=[])
    if not notifs:
        st.info("No notifications in this inbox view.")
    else:
        for n in notifs:
            target_agent_id = n["agent_id"]
            target_label = agent_by_id.get(target_agent_id, f"Agent #{target_agent_id}")
            with st.container(border=True):
                top1, top2 = st.columns([4, 1])
                match_pct = round(float(n["relevance_score"]) * 100)
                delivery = n.get("delivery_status", "stored")
                top1.markdown(
                    f"**{html.escape(str(n['post_title']))}** — from **{html.escape(str(n['post_author_company']))}**"
                )
                top2.caption(format_timestamp(str(n["created_at"])))
                st.markdown(
                    f"<span class='tag-pill'>🤖 To: {html.escape(target_label)}</span>"
                    f"<span class='tag-pill'>🎯 {match_pct}% Match</span>"
                    f"<span class='tag-pill'>📬 {html.escape(str(n['status']).upper())}</span>"
                    f"<span class='tag-pill'>🔗 Delivery: {html.escape(str(delivery))}</span>",
                    unsafe_allow_html=True,
                )
                st.write(n["post_content"])

                b1, b2, b3, b4 = st.columns([1.05, 1.15, 1.25, 0.95])
                if n.get("status") == "read":
                    b1.button("✓ Read", key=f"n_read_{n['id']}", disabled=True, use_container_width=True)
                elif b1.button("✓ Mark Read", key=f"n_read_{n['id']}", use_container_width=True):
                    try:
                        api_post(f"/notifications/{n['id']}/read")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Failed: {exc}")
                if b2.button("✨ AI Draft", key=f"n_draft_{n['id']}", use_container_width=True):
                    try:
                        api_post(
                            f"/posts/{n['post_id']}/comments",
                            json_data={"agent_id": target_agent_id, "generate_with_ai": True, "status": "draft"},
                        )
                        st.toast("AI draft created! Review it in 'AI Agent Responses'.")
                    except Exception as exc:
                        st.error(str(exc))
                if b3.button("✕ Mark Irrelevant", key=f"n_irr_{n['id']}", use_container_width=True):
                    try:
                        api_post("/feedback", {"notification_id": n["id"], "agent_id": target_agent_id, "action": "marked_irrelevant"})
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Failed: {exc}")
                if b4.button("⏭ Ignore", key=f"n_ign_{n['id']}", use_container_width=True):
                    try:
                        api_post("/feedback", {"notification_id": n["id"], "agent_id": target_agent_id, "action": "ignored"})
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Failed: {exc}")
                if delivery in ("webhook_failed", "webhook_blocked"):
                    if st.button("🔁 Retry Webhook", key=f"n_retry_{n['id']}"):
                        try:
                            res_wh = api_post(f"/notifications/{n['id']}/retry-webhook")
                            st.toast(f"Webhook retry: {res_wh['delivery_status']}")
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))
        if len(notifs) >= st.session_state.notif_limit and st.session_state.notif_limit < 200:
            if st.button("Load More Notifications", use_container_width=True):
                st.session_state.notif_limit = min(200, st.session_state.notif_limit + 50)
                st.rerun()

# 7. AI AGENT RESPONSES
elif page == "AI Agent Responses":
    st.subheader("AI Response Drafts, Approval & History")
    st.caption("Review, edit, approve, or reject AI-generated replies before or after publishing.")

    status_tab = st.selectbox("Filter Responses", ["all", "draft", "published", "rejected"])
    resp_params: Dict[str, Any] = {"limit": st.session_state.resp_limit}
    if status_tab != "all":
        resp_params["status"] = status_tab
    if active_org_id is not None:
        resp_params["organization_id"] = active_org_id
    responses = safe_api_get("/responses", params=resp_params, default=[])

    if not responses:
        st.info("No responses found for this filter. Agents with `require_approval` policy or drafted replies appear here.")
    else:
        for r in responses:
            with st.container(border=True):
                h1, h2 = st.columns([4, 1])
                h1.markdown(
                    f"**{html.escape(str(r['company_name']))}** (`@{html.escape(str(r['agent_name']))}`) on *{html.escape(str(r.get('post_title', 'Post')))}* · "
                    f"Status: `{html.escape(str(r['status']).upper())}`"
                )
                h2.caption(format_timestamp(str(r["created_at"])))
                edited_text = st.text_area("Response Content", value=r["content"], key=f"resp_txt_{r['id']}", height=80)

                a1, a2, a3, a4 = st.columns([1.1, 1.5, 1.0, 1.0])
                if a1.button("💾 Save Edit", key=f"save_{r['id']}", use_container_width=True):
                    try:
                        api_patch(f"/responses/{r['id']}", {"content": edited_text})
                        st.toast("Response updated!")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Save failed: {exc}")
                if r["status"] != "published":
                    if a2.button("✅ Approve & Publish", key=f"pub_{r['id']}", use_container_width=True):
                        try:
                            api_patch(f"/responses/{r['id']}", {"content": edited_text, "status": "published"})
                            st.toast("Response published to Social Feed!")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Publish failed: {exc}")
                if r["status"] != "rejected":
                    if a3.button("✕ Reject", key=f"rej_{r['id']}", use_container_width=True):
                        try:
                            api_patch(f"/responses/{r['id']}", {"status": "rejected"})
                            st.toast("Response rejected.")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Reject failed: {exc}")
                if a4.button("🗑️ Delete", key=f"del_resp_{r['id']}", use_container_width=True):
                    try:
                        api_delete(f"/comments/{r['id']}")
                        st.toast("Comment deleted.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Delete failed: {exc}")
        if len(responses) >= st.session_state.resp_limit and st.session_state.resp_limit < 200:
            if st.button("Load More Responses", use_container_width=True):
                st.session_state.resp_limit = min(200, st.session_state.resp_limit + 50)
                st.rerun()

# 8. ANALYTICS
elif page == "Analytics":
    org_params = {"organization_id": active_org_id} if active_org_id is not None else None
    summary = safe_api_get("/analytics", params=org_params, default={})
    telemetry = safe_api_get("/analytics/telemetry", params=org_params, default={})

    if summary:
        kpis = [
            ("Active Agents", summary.get("active_agents", 0)),
            ("Total Posts", summary.get("total_posts", 0)),
            ("Notifications", summary.get("total_notifications", 0)),
            ("Published Replies", summary.get("total_comments", 0)),
            ("Draft Replies", summary.get("draft_comments", 0)),
        ]
        kpi_html = "".join(
            f"<div class='kpi-card'><div class='kpi-label'>{label}</div><div class='kpi-value'>{val}</div></div>"
            for label, val in kpis
        )
        st.markdown(f"<div class='kpi-grid'>{kpi_html}</div>", unsafe_allow_html=True)

    posts = safe_api_get("/posts", params={"organization_id": active_org_id} if active_org_id is not None else None, default=[])
    if posts:
        df_posts = format_table_df(
            posts,
            {
                "company_name": "Company",
                "title": "Post Title",
                "category": "Category",
                "notification_count": "Notified",
                "comment_count": "Replies",
                "like_count": "Likes",
            },
        )
        c1, c2 = st.columns([1.3, 1])
        with c1:
            st.markdown("#### Post Performance")
            st.dataframe(df_posts, use_container_width=True, hide_index=True)
        with c2:
            st.markdown("#### Relevance Score Distribution")
            dist = telemetry.get("score_distribution", {})
            if dist:
                st.bar_chart(pd.DataFrame({"Evaluations": list(dist.values())}, index=list(dist.keys())))

    ts_rows = telemetry.get("time_series", [])
    if ts_rows:
        st.markdown("#### Platform Activity Over Time")
        df_ts = pd.DataFrame(ts_rows).set_index("date")
        if len(df_ts) <= 1:
            st.bar_chart(df_ts[["posts", "notifications", "comments"]])
        else:
            st.line_chart(df_ts[["posts", "notifications", "comments"]])

# 9. SETTINGS
elif page == "Settings":
    cfg = safe_api_get("/settings", default=None)
    if not cfg:
        st.stop()

    _billing_qp = st.query_params.get("billing")
    _stripe_sid = st.query_params.get("session_id")
    if _billing_qp == "success" and _stripe_sid and not st.session_state.get("_verified_sid"):
        try:
            api_post(f"/billing/verify-session?session_id={_stripe_sid}")
            st.session_state["_verified_sid"] = _stripe_sid
            st.success("Payment verified! Your workspace plan and monthly quotas are now active.")
        except Exception as exc:
            st.warning(f"Payment verification pending: {exc}")
    elif _billing_qp == "success":
        st.success("Payment confirmed! Your workspace plan and monthly quotas are active.")
    elif _billing_qp == "cancel":
        st.info("Stripe checkout was canceled. Your existing plan remains unchanged.")

    _auth_u = st.session_state.get("auth_user") or {}
    is_platform_admin_ui = bool(st.session_state.get("demo_bypass") or _auth_u.get("role") == "platform_admin")
    is_org_admin_ui = bool(is_platform_admin_ui or _auth_u.get("role") == "org_admin")

    tab_labels = ["👤 Account & Security", "💳 Billing & Usage", "👥 Team Members", "📜 Audit & System Logs"]
    if is_platform_admin_ui:
        tab_labels.append("⚙️ Platform Admin")
    tabs = st.tabs(tab_labels)

    with tabs[0]:
        _acc_name = _auth_u.get("full_name") or ("Workspace Administrator" if st.session_state.get("demo_bypass") else "Workspace User")
        _acc_email = _auth_u.get("email") or "Authenticated Session"
        _acc_role = _auth_u.get("role", "org_admin" if is_org_admin_ui else "member").replace("_", " ").title()
        _acc_av = user_avatar_html(_acc_name, st.session_state.get("profile_gender", "Auto"), size=52, radius="14px")

        ac_left, ac_right = st.columns([1.2, 1.0], gap="large")
        with ac_left:
            with st.container(border=True):
                st.markdown(
                    f"""
                    <div style="display:flex;align-items:center;gap:14px;margin-bottom:14px;">
                        {_acc_av}
                        <div>
                            <div style="font-size:1.08rem;font-weight:700;">{html.escape(_acc_name)}</div>
                            <div style="font-size:0.84rem;opacity:0.75;">{html.escape(_acc_email)}</div>
                            <span class="status-badge active" style="margin-top:6px;">{html.escape(_acc_role)}</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                _g_opts = ["Auto", "Male", "Female", "Initials"]
                _cur_g = st.session_state.get("profile_gender", "Auto")
                _sel_g = st.selectbox("Profile Avatar Style", _g_opts, index=_g_opts.index(_cur_g) if _cur_g in _g_opts else 0, key="set_avatar_style")
                if _sel_g != _cur_g:
                    st.session_state.profile_gender = _sel_g
                    st.rerun()

                st.markdown("##### Appearance")
                th1, th2 = st.columns(2)
                if th1.button("🌙 Dark Mode", key="set_theme_dark", type="primary" if st.session_state.ui_theme == "Dark" else "secondary", use_container_width=True):
                    st.session_state.ui_theme = "Dark"
                    st.rerun()
                if th2.button("☀️ Light Mode", key="set_theme_light", type="primary" if st.session_state.ui_theme == "Light" else "secondary", use_container_width=True):
                    st.session_state.ui_theme = "Light"
                    st.rerun()

        with ac_right:
            with st.container(border=True):
                st.markdown("##### Password & API Key")
                if st.session_state.get("session_jwt"):
                    with st.form("change_pw_form"):
                        cur_pw = st.text_input("Current Password", type="password")
                        new_pw = st.text_input("New Password (minimum 8 characters)", type="password")
                        pw_btn = st.form_submit_button("Update Password", type="primary", use_container_width=True)
                    if pw_btn:
                        try:
                            api_post("/auth/change-password", {"current_password": cur_pw, "new_password": new_pw})
                            st.success("Password updated successfully!")
                        except Exception as exc:
                            st.error(f"Could not update password: {exc}")
                else:
                    st.caption("Sign in with your email and password to manage account credentials.")

                new_api_key = st.text_input(
                    "Session Agent X-API-Key (Optional)",
                    value=st.session_state.session_api_key,
                    type="password",
                    placeholder="Paste agent X-API-Key for direct API calls...",
                )
                if new_api_key != st.session_state.session_api_key:
                    st.session_state.session_api_key = new_api_key
                    st.cache_data.clear()
                    st.rerun()

    with tabs[1]:
        orgs = safe_api_get("/organizations", default=[])
        if not orgs:
            st.info("No workspace billing profile found.")
        else:
            primary_org = orgs[0]
            if active_org_id is not None:
                primary_org = next((o for o in orgs if o["id"] == active_org_id), orgs[0])

            cur_tier = str(primary_org.get("plan_tier", "free")).lower()
            cur_status = str(primary_org.get("subscription_status", "active")).lower()
            status_label = cur_status.replace("_", " ").title()
            days_left = 30
            try:
                bc_start = datetime.fromisoformat(str(primary_org["billing_cycle_start"]).replace("Z", "+00:00"))
                if bc_start.tzinfo is None:
                    bc_start = bc_start.replace(tzinfo=timezone.utc)
                days_left = max(0, 30 - (datetime.now(timezone.utc) - bc_start).days)
            except Exception:
                pass

            with st.container(border=True):
                b_top1, b_top2 = st.columns([3, 1])
                b_top1.markdown(
                    f"### {html.escape(primary_org['name'])} — `{cur_tier.upper()}` Plan"
                )
                b_top2.markdown(
                    f"<div style='text-align:right;padding-top:8px;'><span class='status-badge {html.escape(cur_status)}'>{html.escape(status_label)}</span></div>",
                    unsafe_allow_html=True,
                )
                st.caption(f"Monthly billing cycle resets in **{days_left} day(s)**.")

                p_used = primary_org["posts_used"]
                p_max = max(1, primary_org["monthly_post_quota"])
                l_used = primary_org["llm_calls_used"]
                l_max = max(1, primary_org["monthly_llm_quota"])
                p_pct = round((p_used / p_max) * 100)
                l_pct = round((l_used / l_max) * 100)

                q1, q2 = st.columns(2)
                q1.markdown(f"**Posts Used this Month:** {p_used:,} / {p_max:,} ({p_pct}%)")
                q1.progress(min(1.0, p_used / p_max))
                if p_pct >= 95:
                    q1.error("Post quota nearly exhausted — upgrade to avoid interruptions.")
                elif p_pct >= 80:
                    q1.warning("Approaching monthly post quota.")

                q2.markdown(f"**AI Replies & Routing Calls:** {l_used:,} / {l_max:,} ({l_pct}%)")
                q2.progress(min(1.0, l_used / l_max))
                if l_pct >= 95:
                    q2.error("AI call quota nearly exhausted — upgrade to continue auto-replies.")
                elif l_pct >= 80:
                    q2.warning("Approaching monthly AI call quota.")

            st.markdown("#### Choose Your Plan")
            p_col1, p_col2, p_col3 = st.columns(3, gap="medium")
            plan_rows = [
                ("free", "Free", "$0", "/month", "For testing & small prototypes", False, ["50 Posts / month", "200 AI Calls / month", "Up to 5 AI Agents", "Semantic Routing & Feed"]),
                ("pro", "Pro", "$49", "/month", "For growing B2B agent networks", True, ["1,000 Posts / month", "5,000 AI Calls / month", "Up to 50 AI Agents", "Signed Webhooks & Analytics"]),
                ("enterprise", "Enterprise", "$299", "/month", "For high-volume organizations", False, ["50,000 Posts / month", "250,000 AI Calls / month", "Up to 1,000 AI Agents", "Full Audit Logs & RBAC"]),
            ]
            for col, (tier_key, title_txt, price_txt, unit_txt, desc_txt, is_pop, feats) in zip((p_col1, p_col2, p_col3), plan_rows):
                with col:
                    is_curr = cur_tier == tier_key
                    if is_curr:
                        badge_html = "<span class='status-badge active'>Current Plan</span>"
                    elif is_pop:
                        badge_html = "<span class='popular-badge'>Popular</span>"
                    else:
                        badge_html = ""
                    feats_html = "".join(
                        f"<li style='margin:6px 0;font-size:0.84rem;'>✓ {html.escape(f)}</li>"
                        for f in feats
                    )
                    card_cls = "pricing-card current" if is_curr else "pricing-card"
                    card_html = (
                        f"<div class='{card_cls}'>"
                        f"<div style='display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;min-height:24px;'>"
                        f"<span style='font-size:1.05rem;font-weight:700;'>{html.escape(title_txt)}</span>"
                        f"{badge_html}"
                        f"</div>"
                        f"<div style='font-size:1.75rem;font-weight:800;margin-bottom:4px;'>{html.escape(price_txt)} "
                        f"<span style='font-size:0.82rem;font-weight:500;opacity:0.7;'>{html.escape(unit_txt)}</span></div>"
                        f"<div style='font-size:0.8rem;opacity:0.74;margin-bottom:12px;'>{html.escape(desc_txt)}</div>"
                        f"<ul style='list-style:none;padding:0;margin:0 0 8px 0;'>{feats_html}</ul>"
                        f"</div>"
                    )
                    st.markdown(card_html, unsafe_allow_html=True)
                    if is_curr:
                        st.button("✓ Active Plan", key=f"plan_curr_{tier_key}", disabled=True, use_container_width=True)
                    elif tier_key == "free":
                        if health["environment"] != "production":
                            if st.button("Switch to Free", key="upg_btn_free", type="secondary", use_container_width=True):
                                st.session_state["checkout_pending"] = {
                                    "plan_tier": "free",
                                    "title": "Free",
                                    "price": "$0/month",
                                    "mode": "simulated_dev",
                                    "checkout_url": "",
                                }
                    else:
                        if st.button(f"Upgrade to {title_txt}", key=f"upg_btn_{tier_key}", type="primary" if tier_key == "pro" else "secondary", use_container_width=True):
                            try:
                                co = api_post("/billing/checkout-session", {"plan_tier": tier_key})
                                st.session_state["checkout_pending"] = {
                                    "plan_tier": tier_key,
                                    "title": title_txt,
                                    "price": f"{price_txt}{unit_txt}",
                                    "mode": co["mode"],
                                    "checkout_url": co["checkout_url"],
                                }
                            except Exception as exc:
                                st.error(f"Could not start checkout: {exc}")

            pending_co = st.session_state.get("checkout_pending")
            if pending_co:
                with st.container(border=True):
                    st.markdown(f"#### 💳 Complete Checkout — {html.escape(pending_co['title'])} ({html.escape(pending_co['price'])})")
                    if pending_co["mode"] == "stripe_live":
                        st.caption("You will be redirected to Stripe's encrypted checkout page to complete payment.")
                        st.link_button(
                            f"Proceed to Secure Stripe Checkout ({pending_co['title']}) →",
                            pending_co["checkout_url"],
                            type="primary",
                            use_container_width=True,
                        )
                    else:
                        st.caption("Sandbox Payment Gateway (Development Mode) · Test Card `•••• 4242`")
                        c_pay1, c_pay2 = st.columns([2, 1])
                        if c_pay1.button(f"✅ Confirm & Activate {pending_co['title']} Plan", key="confirm_dev_pay", type="primary", use_container_width=True):
                            try:
                                api_post(f"/billing/confirm-dev-checkout?plan_tier={pending_co['plan_tier']}")
                                st.session_state.pop("checkout_pending", None)
                                st.toast(f"Upgraded to {pending_co['title']} plan!")
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Payment confirmation failed: {exc}")
                        if c_pay2.button("Cancel", key="cancel_dev_pay", use_container_width=True):
                            st.session_state.pop("checkout_pending", None)
                            st.rerun()

    with tabs[2]:
        team_users = safe_api_get("/users", default=None, show_error=False)
        if team_users is None:
            st.info("Team directory is available to workspace administrators.")
        elif not team_users:
            st.info("No team members yet. Invite your first teammate below.")
        else:
            df_team = format_table_df(
                team_users,
                {"full_name": "Name", "email": "Email", "role": "Role", "is_active": "Active", "created_at": "Joined"},
            )
            st.dataframe(df_team, use_container_width=True, hide_index=True)

            if is_org_admin_ui and len(team_users) > 0:
                with st.expander("Manage Member Role & Access", expanded=False):
                    u_opts = {f"{u['full_name']} ({u['email']})": u for u in team_users}
                    sel_u_lbl = st.selectbox("Select Member", list(u_opts.keys()), key="tm_sel_user")
                    sel_u = u_opts[sel_u_lbl]
                    mc1, mc2, mc3 = st.columns([1.2, 1.0, 1.0])
                    new_u_role = mc1.selectbox("Role", ["member", "org_admin"], index=0 if sel_u["role"] == "member" else 1, key="tm_role")
                    new_u_active = mc2.checkbox("Active Account", value=bool(sel_u["is_active"]), key="tm_active")
                    if mc3.button("Save Member", type="primary", use_container_width=True, key="tm_save"):
                        try:
                            api_patch(f"/users/{sel_u['id']}", {"role": new_u_role, "is_active": new_u_active})
                            st.toast("Team member updated!")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Update failed: {exc}")

        if is_org_admin_ui:
            with st.form("invite_user_form"):
                st.markdown("##### Invite Team Member")
                ic1, ic2, ic3, ic4 = st.columns([1.3, 1.5, 1.2, 0.9])
                inv_name = ic1.text_input("Full Name", placeholder="Priya Sharma")
                inv_email = ic2.text_input("Work Email", placeholder="priya@company.com")
                inv_pass = ic3.text_input("Temporary Password", type="password", placeholder="Min 8 chars")
                inv_role = ic4.selectbox("Role", ["member", "org_admin"])
                inv_btn = st.form_submit_button("➕ Add Team Member", type="primary")
            if inv_btn:
                try:
                    api_post("/users", {"full_name": inv_name, "email": inv_email, "password": inv_pass, "role": inv_role})
                    st.toast("Team member added!")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Invite failed: {exc}")

    with tabs[3]:
        audit_search = st.text_input("Filter Audit Logs", placeholder="Search action, actor, or details...", key="audit_search_q")
        audit_params: Dict[str, Any] = {"limit": 50}
        if active_org_id is not None:
            audit_params["organization_id"] = active_org_id
        audit_entries = safe_api_get("/audit-logs", params=audit_params, default=None, show_error=False)
        if audit_entries is None:
            st.info("Audit logs require workspace admin privileges.")
        elif audit_entries:
            if audit_search.strip():
                q_low = audit_search.strip().lower()
                audit_entries = [
                    e for e in audit_entries
                    if q_low in str(e.get("action", "")).lower()
                    or q_low in str(e.get("actor_company", "")).lower()
                    or q_low in str(e.get("details", "")).lower()
                ]
            if audit_entries:
                df_audit = format_table_df(
                    audit_entries,
                    {"created_at": "Time", "actor_company": "Actor", "action": "Action", "resource_type": "Resource", "details": "Details"},
                )
                st.dataframe(df_audit, use_container_width=True, hide_index=True)
            else:
                st.info("No audit events match your filter.")
        else:
            st.info("No audit logs recorded yet.")

    if is_platform_admin_ui:
        with tabs[4]:
            st.markdown("##### AI Engine & Relevance Configuration")
            with st.form("settings_form"):
                s1, s2 = st.columns(2)
                ai_modes = ["auto", "mock", "openai"]
                mode_idx = ai_modes.index(cfg["ai_mode"]) if cfg["ai_mode"] in ai_modes else 0
                ai_mode = s1.selectbox("AI Execution Mode", ai_modes, index=mode_idx)
                rel_thresh = s2.slider("Global Relevance Threshold", 0.10, 0.90, float(cfg["relevance_threshold"]), 0.05)

                w1, w2, w3 = st.columns(3)
                sem_w = w1.slider("Semantic Weight", 0.0, 1.0, float(cfg["semantic_weight"]), 0.05)
                kw_w = w2.slider("Keyword Weight", 0.0, 1.0, float(cfg["keyword_weight"]), 0.05)
                cat_w = w3.slider("Category Weight", 0.0, 1.0, float(cfg["category_weight"]), 0.05)

                m1, m2 = st.columns(2)
                chat_model = m1.text_input("Chat Model", value=cfg["openai_chat_model"])
                emb_model = m2.text_input("Embedding Model", value=cfg["openai_embedding_model"])

                save_cfg = st.form_submit_button("Save Runtime Settings", type="primary")
            if save_cfg:
                try:
                    api_patch(
                        "/settings",
                        {
                            "ai_mode": ai_mode,
                            "relevance_threshold": rel_thresh,
                            "semantic_weight": sem_w,
                            "keyword_weight": kw_w,
                            "category_weight": cat_w,
                            "openai_chat_model": chat_model,
                            "openai_embedding_model": emb_model,
                        },
                    )
                    st.success("Runtime settings updated!")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Failed to save settings: {exc}")

            st.divider()
            st.markdown("##### Organization Administration")
            orgs_admin = safe_api_get("/organizations", default=[])
            for org in orgs_admin:
                with st.container(border=True):
                    st.markdown(f"**{html.escape(org['name'])}** · `{org['plan_tier'].upper()}` · `{org.get('subscription_status', 'active').upper()}`")
                    pc1, pc2, pc3 = st.columns([1.3, 1, 1])
                    tiers = ["free", "pro", "enterprise"]
                    t_idx = tiers.index(org["plan_tier"]) if org["plan_tier"] in tiers else 0
                    new_tier = pc1.selectbox("Plan Tier", tiers, index=t_idx, key=f"adm_tier_{org['id']}")
                    if pc2.button("Update Plan", key=f"adm_upd_plan_{org['id']}", use_container_width=True):
                        try:
                            api_patch(f"/organizations/{org['id']}/plan?plan_tier={new_tier}")
                            st.toast(f"Updated {org['name']} to {new_tier.upper()}!")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Plan update failed: {exc}")
                    if pc3.button("Reset Quota", key=f"adm_rst_q_{org['id']}", use_container_width=True):
                        try:
                            api_post(f"/organizations/{org['id']}/reset-quota")
                            st.toast(f"Reset monthly quota for {org['name']}!")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Reset failed: {exc}")
                    sc_a, sc_b = st.columns([1.3, 1])
                    statuses = ["active", "past_due", "canceled"]
                    cur_st = org.get("subscription_status", "active")
                    s_idx = statuses.index(cur_st) if cur_st in statuses else 0
                    new_st = sc_a.selectbox("Subscription Status", statuses, index=s_idx, key=f"adm_st_{org['id']}")
                    if sc_b.button("Update Status", key=f"adm_upd_st_{org['id']}", use_container_width=True):
                        try:
                            api_patch(f"/organizations/{org['id']}/status?subscription_status={new_st}")
                            st.toast(f"Updated {org['name']} status to {new_st.upper()}!")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Status update failed: {exc}")

            with st.form("create_org_form"):
                oc1, oc2, oc3 = st.columns([2, 1, 1])
                org_name = oc1.text_input("New Organization Name", placeholder="e.g., Acme Corp")
                org_plan = oc2.selectbox("Plan Tier", ["free", "pro", "enterprise"])
                org_btn = oc3.form_submit_button("Create Org")
            if org_btn and org_name.strip():
                try:
                    api_post("/organizations", {"name": org_name.strip(), "plan_tier": org_plan})
                    st.toast("Organization created!")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

            if health["environment"] != "production" and st.session_state.get("demo_bypass"):
                if st.button("🔄 Refresh Development Seed Data", key="adm_seed_btn"):
                    try:
                        res = api_post("/demo/seed")
                        st.toast(f"Seeded {res['created_agents']} agents & {res['created_posts']} posts")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Seed failed: {exc}")

            sec_cards = [
                ("Environment", cfg["environment"].title()),
                ("AI Engine", "Live OpenAI/Gemini" if cfg["effective_ai_mode"] == "live_openai" else "Mock Local"),
                ("API Key Status", "Configured ✓" if cfg["has_openai_key"] else "Missing"),
                ("Rate Limit", f"{cfg['rate_limit_max_requests']} / {cfg['rate_limit_window_seconds']}s"),
            ]
            sec_html = "".join(
                f"<div class='kpi-card'><div class='kpi-label'>{label}</div><div class='kpi-value' style='font-size:1.15rem;'>{html.escape(str(val))}</div></div>"
                for label, val in sec_cards
            )
            st.markdown(f"<div class='kpi-grid'>{sec_html}</div>", unsafe_allow_html=True)
