import io
import os
import base64 as _b64
import pathlib
import threading
import time
import re as _re
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import LinearSegmentedColormap
import streamlit as st
import av, cv2
from streamlit_webrtc import webrtc_streamer, WebRtcMode
from streamlit_autorefresh import st_autorefresh
from gemini_analyzer import analyze_frame
from voice_alerts import play_alert
from signal_controller import TrafficSignalController
from arduino_controller import ArduinoController
import state  # persistent shared state — survives Streamlit reruns

# ── Inline SVG badge system ──────────────────────────────────────────────────
# Each badge is a navy+gold circle with a globe grid pattern and a white icon.
# Completely self-contained — no external files needed.

def _svg_badge(icon_path: str, size: int = 36, label: str = "") -> str:
    """Generate an inline SVG badge matching the GANDALF navy+gold aesthetic.
    `icon_path` is the SVG <path d="..."> for the inner icon.
    """
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 100 100">
  <defs>
    <radialGradient id="bg" cx="50%" cy="40%" r="50%">
      <stop offset="0%" stop-color="#243658"/>
      <stop offset="100%" stop-color="#141D33"/>
    </radialGradient>
  </defs>
  <!-- Outer gold ring -->
  <circle cx="50" cy="50" r="48" fill="none" stroke="#C5A55A" stroke-width="3.5"/>
  <!-- Navy fill -->
  <circle cx="50" cy="50" r="45" fill="url(#bg)"/>
  <!-- Inner gold ring -->
  <circle cx="50" cy="50" r="42" fill="none" stroke="#C5A55A" stroke-width="0.8" opacity="0.5"/>
  <!-- Globe grid lines -->
  <ellipse cx="50" cy="50" rx="30" ry="30" fill="none" stroke="#C5A55A" stroke-width="0.5" opacity="0.18"/>
  <ellipse cx="50" cy="50" rx="18" ry="30" fill="none" stroke="#C5A55A" stroke-width="0.4" opacity="0.15"/>
  <ellipse cx="50" cy="50" rx="30" ry="18" fill="none" stroke="#C5A55A" stroke-width="0.4" opacity="0.15"/>
  <line x1="20" y1="50" x2="80" y2="50" stroke="#C5A55A" stroke-width="0.4" opacity="0.12"/>
  <line x1="50" y1="20" x2="50" y2="80" stroke="#C5A55A" stroke-width="0.4" opacity="0.12"/>
  <!-- Icon -->
  <g transform="translate(50,50) scale(0.45)" fill="#FFFFFF" stroke="none">
    {icon_path}
  </g>
  <!-- Shield at bottom -->
  <path d="M50 82 L44 76 Q44 72 50 70 Q56 72 56 76 Z" fill="#C5A55A" opacity="0.6"/>
  <circle cx="50" cy="75" r="2" fill="#141D33"/>
</svg>'''
    encoded = _b64.b64encode(svg.encode()).decode()
    style = f'vertical-align:middle;margin-right:6px;'
    return f'<img src="data:image/svg+xml;base64,{encoded}" width="{size}" height="{size}" style="{style}" title="{label}">'

# ── Icon path data (simplified SVG paths centered at 0,0) ────────────────────
_ICONS = {
    # GANDALF header — cityscape + road
    "gandalf": '''<path d="M-40 10 L-40-15 L-35-15 L-35-5 L-28-5 L-28-25 L-22-25 L-22-5
        L-15-5 L-15-30 L-10-35 L-5-30 L-5-5 L0-5 L0-20 L5-20 L5-5 L12-5 L12-30 L18-30
        L18-5 L25-5 L25-20 L30-20 L30-5 L35-5 L35-15 L40-15 L40 10 Z" fill="#C5A55A" opacity="0.9"/>
        <path d="M-8 10 L-8 45 L-3 45 L0 25 L3 45 L8 45 L8 10 Z" fill="white" opacity="0.8"/>
        <line x1="-25" y1="10" x2="-8" y2="10" stroke="#C5A55A" stroke-width="2" opacity="0.5"/>
        <line x1="8" y1="10" x2="25" y2="10" stroke="#C5A55A" stroke-width="2" opacity="0.5"/>''',

    # Camera — surveillance camera on mount
    "camera": '''<rect x="-30" y="-25" width="40" height="28" rx="4" fill="white"/>
        <rect x="-26" y="-21" width="32" height="20" rx="2" fill="#243658"/>
        <circle cx="-10" cy="-11" r="7" fill="none" stroke="#C5A55A" stroke-width="2"/>
        <circle cx="-10" cy="-11" r="3" fill="#C5A55A"/>
        <rect x="10" y="-18" width="18" height="14" rx="2" fill="white" transform="rotate(15 19 -11)"/>
        <rect x="-8" y="3" width="4" height="20" fill="white"/>
        <rect x="-18" y="23" width="24" height="4" rx="2" fill="white"/>
        <circle cx="5" cy="-22" r="3" fill="#D44C2E"/>''',

    # Intersection — crossroads from above
    "intersection": '''<rect x="-40" y="-10" width="80" height="20" fill="white" opacity="0.9"/>
        <rect x="-10" y="-40" width="20" height="80" fill="white" opacity="0.9"/>
        <line x1="-40" y1="0" x2="-12" y2="0" stroke="#C5A55A" stroke-width="2" stroke-dasharray="4 3"/>
        <line x1="12" y1="0" x2="40" y2="0" stroke="#C5A55A" stroke-width="2" stroke-dasharray="4 3"/>
        <line x1="0" y1="-40" x2="0" y2="-12" stroke="#C5A55A" stroke-width="2" stroke-dasharray="4 3"/>
        <line x1="0" y1="12" x2="0" y2="40" stroke="#C5A55A" stroke-width="2" stroke-dasharray="4 3"/>
        <rect x="-12" y="-12" width="4" height="4" fill="#C5A55A" opacity="0.3"/>
        <rect x="8" y="-12" width="4" height="4" fill="#C5A55A" opacity="0.3"/>
        <rect x="-12" y="8" width="4" height="4" fill="#C5A55A" opacity="0.3"/>
        <rect x="8" y="8" width="4" height="4" fill="#C5A55A" opacity="0.3"/>''',

    # Car — sedan side view
    "car": '''<path d="M-35 5 L-35-2 Q-30-2 -25-10 L-10-15 Q0-18 15-15 L30-10 Q38-5 38 0
        L38 5 Q38 12 35 12 L30 12 Q28 12 28 8 Q28 4 24 4 Q20 4 20 8 Q20 12 18 12
        L-15 12 Q-17 12 -17 8 Q-17 4 -21 4 Q-25 4 -25 8 Q-25 12 -27 12 L-32 12
        Q-35 12 -35 5 Z" fill="#C5A55A"/>
        <circle cx="-21" cy="10" r="5" fill="#243658" stroke="white" stroke-width="1.5"/>
        <circle cx="24" cy="10" r="5" fill="#243658" stroke="white" stroke-width="1.5"/>
        <path d="M-22-10 Q-15-10 -8-15 L10-15 Q20-12 25-8 L-10-8 Z" fill="white" opacity="0.3"/>''',

    # Bus — long vehicle
    "bus": '''<rect x="-38" y="-18" width="76" height="32" rx="5" fill="#C5A55A"/>
        <rect x="-34" y="-14" width="14" height="14" rx="2" fill="#243658"/>
        <rect x="-16" y="-14" width="14" height="14" rx="2" fill="#243658"/>
        <rect x="2" y="-14" width="14" height="14" rx="2" fill="#243658"/>
        <rect x="20" y="-14" width="14" height="14" rx="2" fill="white" opacity="0.5"/>
        <circle cx="-24" cy="18" r="5" fill="#243658" stroke="white" stroke-width="1.5"/>
        <circle cx="24" cy="18" r="5" fill="#243658" stroke="white" stroke-width="1.5"/>
        <rect x="-38" y="4" width="76" height="3" fill="#B8963E"/>''',

    # Truck — box truck
    "truck": '''<rect x="-5" y="-20" width="43" height="34" rx="3" fill="#C5A55A"/>
        <rect x="-38" y="-12" width="33" height="26" rx="4" fill="white" opacity="0.9"/>
        <rect x="-34" y="-8" width="18" height="14" rx="2" fill="#243658"/>
        <rect x="-38" y="4" width="33" height="3" fill="#B8963E"/>
        <circle cx="-22" cy="18" r="5" fill="#243658" stroke="white" stroke-width="1.5"/>
        <circle cx="24" cy="18" r="5" fill="#243658" stroke="white" stroke-width="1.5"/>
        <circle cx="14" cy="18" r="5" fill="#243658" stroke="white" stroke-width="1.5"/>''',

    # Pedestrian — walking person
    "pedestrian": '''<circle cx="0" cy="-30" r="8" fill="white"/>
        <line x1="0" y1="-22" x2="0" y2="5" stroke="white" stroke-width="5" stroke-linecap="round"/>
        <line x1="0" y1="-15" x2="-18" y2="-2" stroke="white" stroke-width="4" stroke-linecap="round"/>
        <line x1="0" y1="-15" x2="15" y2="0" stroke="white" stroke-width="4" stroke-linecap="round"/>
        <line x1="0" y1="5" x2="-14" y2="30" stroke="white" stroke-width="4" stroke-linecap="round"/>
        <line x1="0" y1="5" x2="14" y2="30" stroke="white" stroke-width="4" stroke-linecap="round"/>''',

    # Police — badge/shield
    "police": '''<path d="M0-38 L22-22 L28 5 L18 28 L0 38 L-18 28 L-28 5 L-22-22 Z"
        fill="#C5A55A" stroke="white" stroke-width="2"/>
        <path d="M0-28 L15-16 L20 2 L12 20 L0 28 L-12 20 L-20 2 L-15-16 Z" fill="#243658"/>
        <polygon points="0,-16 4,-6 14,-6 6,1 9,12 0,6 -9,12 -6,1 -14,-6 -4,-6" fill="#C5A55A"/>''',

    # Ambulance — van with cross
    "ambulance": '''<rect x="-35" y="-15" width="55" height="30" rx="4" fill="white"/>
        <rect x="20" y="-10" width="18" height="25" rx="4" fill="white"/>
        <rect x="22" y="-6" width="14" height="12" rx="2" fill="#243658"/>
        <rect x="-8" y="-10" width="5" height="16" fill="#D44C2E"/>
        <rect x="-15" y="-4" width="18" height="5" fill="#D44C2E"/>
        <circle cx="-20" cy="18" r="5" fill="#243658" stroke="white" stroke-width="1.5"/>
        <circle cx="28" cy="18" r="5" fill="#243658" stroke="white" stroke-width="1.5"/>
        <rect x="-35" y="4" width="55" height="3" fill="#D44C2E" opacity="0.4"/>''',

    # Announce — megaphone/speaker
    "announce": '''<path d="M-10-25 L20-35 L20 35 L-10 25 Z" fill="#C5A55A"/>
        <rect x="-25" y="-15" width="15" height="30" rx="4" fill="white"/>
        <path d="M20-20 Q35-10 35 0 Q35 10 20 20" fill="none" stroke="white" stroke-width="4" opacity="0.6"/>
        <path d="M22-30 Q45-15 45 0 Q45 15 22 30" fill="none" stroke="white" stroke-width="3" opacity="0.35"/>
        <rect x="-20" y="15" width="6" height="15" rx="2" fill="white" opacity="0.6" transform="rotate(-15 -17 22)"/>''',
}

# ── File-based badge loader (uses actual images from assets/) ────────────────
_ASSETS_DIR = pathlib.Path(__file__).parent / "assets"
_ASSETS_DIR.mkdir(exist_ok=True)

# Base names (no extension) — loader will find .png, .jpg, .jpeg, .webp
_IMAGE_BASES = {
    "gandalf":      "Header",
    "camera":       "Live Camera",
    "intersection": "intersection map",
    "car":          "badge_cars",
    "bus":          "badge_buses",
    "truck":        "badge_trucks",
    "pedestrian":   "badge_pedestrians",
    "police":       "badge_police",
    "ambulance":    "badge_ambulances",
    "announce":     "badge_announce",
}
_IMG_EXTS = (".png", ".jpg", ".jpeg", ".webp")

def _find_image(base_name):
    """Find an image file in assets/ matching the base name with any supported extension."""
    for ext in _IMG_EXTS:
        p = _ASSETS_DIR / f"{base_name}{ext}"
        if p.exists():
            return p
    return None

def _file_badge(icon_key, size=36, label=""):
    """Try to load a badge image from assets/. Returns HTML <img> or None."""
    base = _IMAGE_BASES.get(icon_key)
    if not base:
        return None
    fpath = _find_image(base)
    if not fpath:
        return None
    data = fpath.read_bytes()
    encoded = _b64.b64encode(data).decode()
    ext = fpath.suffix.lstrip(".")
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
    style = "vertical-align:middle;margin-right:6px;border-radius:50%;object-fit:cover;"
    return f'<img src="data:{mime};base64,{encoded}" width="{size}" height="{size}" style="{style}" title="{label}">'

def _b(icon_key: str, size: int = 36, label: str = "") -> str:
    """Get badge: try image file first, fall back to inline SVG."""
    img = _file_badge(icon_key, size, label)
    if img:
        return img
    return _svg_badge(_ICONS.get(icon_key, ""), size, label)

# ── Page config & CSS ───────────────────────────────────────────────────────
st.set_page_config(page_title="Smart Traffic Analyzer", layout="wide", page_icon="◈")

# ── Non-blocking auto-refresh (every 5 s) ────────────────────────────────────────
st_autorefresh(interval=5000, key="traffic_refresh")

# Build header badge
_header_badge = _b("gandalf", 72, "G.A.N.D.A.L.F.")

st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800&family=DM+Sans:ital,opsz,wght@0,9..40,400;0,9..40,500;0,9..40,600;0,9..40,700;1,9..40,400&display=swap');

    .stApp {{
        background-color: #0F1628;
        font-family: 'DM Sans', -apple-system, BlinkMacSystemFont, sans-serif;
        color: #E8E4DF;
    }}

    /* ── Header ── */
    .header {{
        background: linear-gradient(135deg, #1B2A4A 0%, #243658 60%, #1B2A4A 100%);
        border: 1px solid #C5A55A44;
        border-radius: 16px;
        padding: 22px 32px;
        margin-bottom: 24px;
        display: flex;
        align-items: center;
        gap: 18px;
        box-shadow: 0 4px 24px rgba(0,0,0,0.35), inset 0 1px 0 rgba(197,165,90,0.1);
    }}
    .header img {{ border-radius: 50%; flex-shrink: 0; margin-right: 2px; }}
    .header-text h1 {{
        margin: 0;
        font-family: 'Barlow Condensed', 'Arial Narrow', sans-serif;
        font-size: 1.9rem;
        font-weight: 800;
        color: #FFFFFF;
        letter-spacing: 0.1em;
        text-transform: uppercase;
    }}
    .header-text .gold {{ color: #C5A55A; }}
    .header-text p {{
        margin: 5px 0 0 0;
        font-size: 0.82rem;
        color: #7D90B5;
        font-weight: 400;
        letter-spacing: 0.03em;
    }}

    /* ── Metric cards ── */
    [data-testid="metric-container"] {{
        background: linear-gradient(145deg, #1B2A4A, #182440);
        border: 1px solid #2A3D66;
        border-radius: 14px;
        padding: 18px 22px;
        box-shadow: 0 2px 10px rgba(0,0,0,0.25);
        transition: all 0.3s ease;
    }}
    [data-testid="metric-container"]:hover {{
        border-color: #C5A55A66;
        box-shadow: 0 6px 20px rgba(197,165,90,0.15);
        transform: translateY(-1px);
    }}
    [data-testid="stMetricLabel"] {{
        color: #7D90B5 !important;
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        font-weight: 600;
    }}
    [data-testid="stMetricValue"] {{
        color: #FFFFFF !important;
        font-family: 'DM Sans', sans-serif;
        font-size: 2.4rem;
        font-weight: 700;
    }}

    /* ── Section labels ── */
    .section-label {{
        color: #C5A55A;
        font-family: 'Barlow Condensed', 'Arial Narrow', sans-serif;
        font-size: 0.85rem;
        text-transform: uppercase;
        letter-spacing: 0.14em;
        font-weight: 700;
        margin: 28px 0 14px 0;
        display: flex;
        align-items: center;
        gap: 6px;
        padding-bottom: 8px;
        border-bottom: 1px solid #C5A55A22;
    }}

    /* ── Metric badge row ── */
    .metric-badge-row {{
        display: flex;
        align-items: center;
        gap: 8px;
        margin-bottom: 6px;
    }}
    .metric-badge-row .mlabel {{
        color: #93A3C4;
        font-size: 0.76rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        font-weight: 600;
    }}

    /* ── Buttons ── */
    .stButton > button {{
        background: linear-gradient(135deg, #C5A55A 0%, #A8893C 100%);
        color: #0F1628;
        border: none;
        border-radius: 10px;
        padding: 12px 28px;
        font-weight: 700;
        font-family: 'DM Sans', sans-serif;
        font-size: 0.88rem;
        transition: all 0.3s ease;
        letter-spacing: 0.02em;
        box-shadow: 0 2px 8px rgba(197,165,90,0.2);
    }}
    .stButton > button:hover {{
        background: linear-gradient(135deg, #D4B76A 0%, #C5A55A 100%);
        box-shadow: 0 6px 20px rgba(197,165,90,0.35);
        color: #0F1628;
        transform: translateY(-1px);
    }}

    /* ── Sidebar ── */
    [data-testid="stSidebar"] {{
        background: #111A2E !important;
        border-right: 1px solid #2A3D66;
    }}
    [data-testid="stSidebar"] .stMarkdown h2,
    [data-testid="stSidebar"] .stMarkdown h3 {{
        font-family: 'Barlow Condensed', 'Arial Narrow', sans-serif;
        color: #C5A55A;
        font-size: 1.1rem;
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }}
    [data-testid="stSidebar"] label {{
        color: #7D90B5 !important;
    }}

    /* ── Status bars ── */
    .stAlert {{
        border-radius: 10px !important;
        font-size: 0.88rem;
    }}

    /* ── Signal status bar ── */
    .signal-bar {{
        background: linear-gradient(145deg, #1B2A4A, #182440);
        border: 1px solid #2A3D66;
        border-radius: 12px;
        padding: 16px 24px;
        margin: 18px 0;
        font-size: 0.92rem;
        color: #D0C9C0;
        box-shadow: 0 2px 10px rgba(0,0,0,0.25);
        display: flex;
        align-items: center;
        gap: 16px;
        flex-wrap: wrap;
    }}
    .signal-bar strong {{ color: #C5A55A; }}
    .signal-bar .sig-group {{
        display: flex;
        align-items: center;
        gap: 6px;
    }}
    .signal-bar .dot {{
        display: inline-block;
        width: 11px; height: 11px;
        border-radius: 50%;
        vertical-align: middle;
    }}
    .dot-green  {{ background: #4CAF50; box-shadow: 0 0 8px #4CAF5088; }}
    .dot-yellow {{ background: #E5A63B; box-shadow: 0 0 8px #E5A63B88; }}
    .dot-red    {{ background: #D44C2E; box-shadow: 0 0 8px #D44C2E88; }}
    .dot-gray   {{ background: #5A6480; box-shadow: 0 0 4px #5A648044; }}

    .sep {{ color: #2A3D66; margin: 0 4px; }}

    /* ── Camera feed card ── */
    .cam-card {{
        background: linear-gradient(145deg, #1B2A4A, #182440);
        border: 1px solid #2A3D66;
        border-radius: 14px;
        padding: 10px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.35);
        position: relative;
        overflow: hidden;
    }}
    .cam-card::before {{
        content: '';
        position: absolute;
        top: 0; left: 0; right: 0;
        height: 3px;
        background: linear-gradient(90deg, transparent, #C5A55A66, transparent);
    }}
    .cam-card .cam-live-dot {{
        display: inline-block;
        width: 8px; height: 8px;
        background: #D44C2E;
        border-radius: 50%;
        margin-right: 6px;
        box-shadow: 0 0 6px #D44C2E88;
        animation: cam-pulse 2s infinite;
    }}
    @keyframes cam-pulse {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.4; }}
    }}
    .cam-card .cam-label {{
        color: #7D90B5;
        font-family: 'Barlow Condensed', sans-serif;
        font-size: 0.72rem;
        text-transform: uppercase;
        letter-spacing: 0.1em;
        padding: 6px 4px 8px 4px;
        display: flex;
        align-items: center;
    }}
    /* Style the webrtc video element */
    .cam-card iframe, .cam-card video {{
        border-radius: 8px !important;
        width: 100% !important;
    }}

    /* ── Map card ── */
    .map-card {{
        background: linear-gradient(145deg, #1B2A4A, #182440);
        border: 1px solid #2A3D66;
        border-radius: 14px;
        padding: 12px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.35);
    }}

    #MainMenu, footer {{ visibility: hidden; }}
</style>
<div class="header">
    {_header_badge}
    <div class="header-text">
        <h1><span class="gold">G.A.N.D.A.L.F.</span></h1>
        <p>Geospatial AI Network for Detection, Alerting, Lane Freedom &nbsp;·&nbsp; Powered by Gemini</p>
    </div>
</div>
""", unsafe_allow_html=True)

# ── Session state ────────────────────────────────────────────────────────────
if "controller"       not in st.session_state:
    st.session_state.controller       = TrafficSignalController()
if "last_alert_state" not in st.session_state:
    st.session_state.last_alert_state = None
if "arduino"          not in st.session_state:
    st.session_state.arduino          = None  # connected on demand via sidebar

# ── Sidebar: Arduino connection ───────────────────────────────────────────────
with st.sidebar:
    st.header("Arduino Link")
    available_ports = ArduinoController.list_ports()
    port_options    = ["(none)"] + available_ports
    selected_port   = st.selectbox("Serial port", port_options)

    if st.button("Connect"):
        if selected_port != "(none)":
            if st.session_state.arduino:
                st.session_state.arduino.close()
            st.session_state.arduino = ArduinoController(selected_port)
        else:
            st.warning("Select a port first.")

    ard = st.session_state.arduino
    if ard and ard.connected:
        st.success(f"Connected — {selected_port}")
        st.write(f"PIR sensor: {'**MOTION**' if ard.sensor_triggered else 'clear'}")
    else:
        st.info("Not connected")

# ── Constants ────────────────────────────────────────────────────────────────
_CALL_INTERVAL = 12.0          # every 12 seconds
_429_BACKOFF   = 120.0

# ── Sidebar: Mock Mode ───────────────────────────────────────────────────────
with st.sidebar:
    st.header("Testing")
    st.session_state["use_mock_analysis"] = st.checkbox("Enable Mock AI Analysis", value=st.session_state.get("use_mock_analysis", False))

# ── Drawing helpers ──────────────────────────────────────────────────────────
def _draw_boxes(img, analysis):
    h, w = img.shape[:2]
    for vehicle in analysis.get("vehicles", []):
        box = vehicle.get("box_2d", [])
        if len(box) == 4:
            y_min, x_min, y_max, x_max = box
            x1, y1 = int(x_min * w / 1000), int(y_min * h / 1000)
            x2, y2 = int(x_max * w / 1000), int(y_max * h / 1000)
            cv2.rectangle(img, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(img, vehicle.get("type", "vehicle"), (x1, max(y1 - 5, 0)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
    for ev in analysis.get("emergency_vehicles", []):
        box = ev.get("box_2d", [])
        if len(box) == 4:
            y_min, x_min, y_max, x_max = box
            x1, y1 = int(x_min * w / 1000), int(y_min * h / 1000)
            x2, y2 = int(x_max * w / 1000), int(y_max * h / 1000)
            cv2.rectangle(img, (x1, y1), (x2, y2), (0, 0, 255), 3)
            cv2.putText(img, ev.get("type", "emergency"), (x1, max(y1 - 5, 0)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
    for ped in analysis.get("pedestrians", []):
        box = ped.get("box_2d", [])
        if len(box) == 4:
            y_min, x_min, y_max, x_max = box
            x1, y1 = int(x_min * w / 1000), int(y_min * h / 1000)
            x2, y2 = int(x_max * w / 1000), int(y_max * h / 1000)
            color = (0, 0, 255) if ped.get("crossing") else (255, 165, 0)
            cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
            cv2.putText(img, "pedestrian", (x1, max(y1 - 5, 0)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

def _draw_map(analysis, signal):
    """Top-down intersection map — realistic asphalt road rendering."""
    fig, ax = plt.subplots(figsize=(3.2, 5))
    bg = '#0F1628'
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 15)
    ax.set_aspect('equal')
    ax.axis('off')

    # ── Asphalt road with subtle texture gradient ──
    # Dark asphalt base
    road_base = mpatches.FancyBboxPatch(
        (2.3, 0), 5.4, 15, boxstyle="square,pad=0",
        facecolor='#2C2C2C', edgecolor='none')
    ax.add_patch(road_base)
    # Slightly lighter inner road surface
    road_surface = mpatches.FancyBboxPatch(
        (2.5, 0), 5.0, 15, boxstyle="square,pad=0",
        facecolor='#383838', edgecolor='none')
    ax.add_patch(road_surface)
    # Asphalt noise texture overlay
    _rng = np.random.RandomState(42)  # deterministic for consistent look
    _noise = _rng.uniform(0.28, 0.42, (150, 50))
    ax.imshow(_noise, extent=[2.5, 7.5, 0, 15], aspect='auto',
              cmap='gray', alpha=0.15, zorder=1, interpolation='bilinear')

    # ── Curb / shoulder lines (solid white) ──
    ax.plot([2.5, 2.5], [0, 15], color='#FFFFFF', linewidth=2.0, alpha=0.5, zorder=2)
    ax.plot([7.5, 7.5], [0, 15], color='#FFFFFF', linewidth=2.0, alpha=0.5, zorder=2)
    # Thin curb shadow
    ax.plot([2.3, 2.3], [0, 15], color='#1A1A1A', linewidth=3, alpha=0.6, zorder=1)
    ax.plot([7.7, 7.7], [0, 15], color='#1A1A1A', linewidth=3, alpha=0.6, zorder=1)

    # ── Centre line (dashed yellow — realistic proportions) ──
    for y_start in np.arange(0, 15, 1.8):
        ax.plot([5, 5], [y_start, y_start + 1.0], color='#F0C54D',
                linewidth=2.5, solid_capstyle='butt', alpha=0.85, zorder=3)

    # ── Lane guide lines (dashed white, subtle) ──
    for lx in [3.75, 6.25]:
        for y_start in np.arange(0.5, 15, 2.4):
            ax.plot([lx, lx], [y_start, y_start + 0.6], color='#FFFFFF',
                    linewidth=0.8, alpha=0.2, zorder=3)

    # ── Direction arrows (painted road arrows) ──
    _arrow_kw = dict(arrowstyle='->', color='#FFFFFF', lw=2, mutation_scale=14)
    ax.annotate('', xy=(3.75, 13.0), xytext=(3.75, 10.5),
                arrowprops={**_arrow_kw, 'alpha': 0.3}, zorder=3)
    ax.annotate('', xy=(6.25, 2.0), xytext=(6.25, 4.5),
                arrowprops={**_arrow_kw, 'alpha': 0.3}, zorder=3)

    # ── Crosswalk (thick white zebra stripes — realistic) ──
    cw_y = 6.4
    for i in range(6):
        stripe = mpatches.Rectangle(
            (2.6, cw_y + i * 0.5), 4.8, 0.3,
            facecolor='#FFFFFF', alpha=0.75, edgecolor='none', zorder=4)
        ax.add_patch(stripe)
    # Crosswalk boundary lines
    ax.plot([2.5, 7.5], [cw_y - 0.1, cw_y - 0.1],
            color='#FFFFFF', linewidth=1.5, alpha=0.4, zorder=4)
    ax.plot([2.5, 7.5], [cw_y + 3.1, cw_y + 3.1],
            color='#FFFFFF', linewidth=1.5, alpha=0.4, zorder=4)

    # ── Traffic light (top-right) ──
    light_col = '#4CAF50' if signal.get('light_state', 'green') == 'green' else '#D44C2E'
    # Pole
    ax.plot([8.75, 8.75], [12.0, 13.2], color='#4A4A4A', linewidth=3, zorder=5)
    # Housing
    housing = mpatches.FancyBboxPatch(
        (8.15, 13.2), 1.2, 1.6, boxstyle="round,pad=0.1",
        facecolor='#1E1E1E', edgecolor='#555555', linewidth=1.2, zorder=6)
    ax.add_patch(housing)
    # Three light slots (red, yellow, green)
    for i, (cy, lc) in enumerate([
        (14.45, '#D44C2E'), (13.95, '#E5A63B'), (13.5, '#4CAF50')
    ]):
        is_active = (
            (i == 0 and signal.get('light_state') == 'red') or
            (i == 1 and signal.get('light_state') == 'yellow') or
            (i == 2 and signal.get('light_state') == 'green')
        )
        c_alpha = 1.0 if is_active else 0.15
        c = plt.Circle((8.75, cy), 0.3, color=lc, alpha=c_alpha, zorder=7)
        ax.add_patch(c)
        if is_active:
            glow = plt.Circle((8.75, cy), 0.5, color=lc, alpha=0.25, zorder=6)
            ax.add_patch(glow)

    # ── Walk / Don't Walk indicator (styled to match site) ──
    walk_on = signal.get('walk_sign', False)
    # Background panel — same style as site metric cards
    sign_bg = mpatches.FancyBboxPatch(
        (0.0, 6.2), 2.2, 1.8, boxstyle="round,pad=0.15",
        facecolor='#1B2A4A', edgecolor='#2A3D66', linewidth=1.2, zorder=6)
    ax.add_patch(sign_bg)
    # Top accent bar (gold, like site cards)
    accent_bar = mpatches.Rectangle(
        (0.15, 7.85), 1.9, 0.08,
        facecolor='#C5A55A' if walk_on else '#2A3D66',
        edgecolor='none', zorder=7)
    ax.add_patch(accent_bar)
    # Status dot
    dot_color = '#4CAF50' if walk_on else '#D44C2E'
    dot = plt.Circle((0.5, 7.5), 0.15, color=dot_color, zorder=7)
    ax.add_patch(dot)
    if walk_on:
        dot_glow = plt.Circle((0.5, 7.5), 0.25, color=dot_color, alpha=0.3, zorder=6)
        ax.add_patch(dot_glow)
    # Label text — clean, uppercase
    sign_text = 'WALK' if walk_on else 'STOP'
    text_color = '#FFFFFF' if walk_on else '#7D90B5'
    ax.text(1.35, 7.48, sign_text, ha='center', va='center',
            color=text_color, fontsize=7, fontweight='bold',
            fontfamily='sans-serif', zorder=7)
    # Sublabel
    sub = 'SAFE TO CROSS' if walk_on else 'DO NOT CROSS'
    ax.text(1.1, 6.9, sub, ha='center', va='center',
            color='#5A6480', fontsize=4.2, fontweight='normal',
            fontfamily='sans-serif', zorder=7)

    # ── Sensor indicator ──
    sensor_bg = mpatches.FancyBboxPatch(
        (0.0, 5.1), 2.2, 0.8, boxstyle="round,pad=0.1",
        facecolor='#1B2A4A', edgecolor='#2A3D66', linewidth=1, zorder=6)
    ax.add_patch(sensor_bg)
    ard_ref = st.session_state.get("arduino")
    pir_active = ard_ref and getattr(ard_ref, "sensor_triggered", False)
    sensor_label = "MOTION" if pir_active else "SENSOR"
    sensor_color = '#D44C2E' if pir_active else '#5A6480'
    # Sensor dot
    sd = plt.Circle((0.4, 5.5), 0.12, color=sensor_color, zorder=7)
    ax.add_patch(sd)
    ax.text(1.3, 5.5, sensor_label, ha='center', va='center',
            color=sensor_color, fontsize=5, fontweight='bold',
            fontfamily='sans-serif', zorder=7)

    # ── Vehicles on road ──
    v_labels = {'car': 'CAR', 'truck': 'TRK', 'bus': 'BUS',
                'ambulance': 'AMB', 'police': 'POL'}
    vehicles  = analysis.get('vehicles', [])
    emergency = analysis.get('emergency_vehicles', [])
    lane1_slots = [(3.75, 11.5), (3.75, 9.8)]
    lane2_slots = [(6.25, 3.5),  (6.25, 1.8)]
    slot1, slot2 = 0, 0
    for v in (vehicles + emergency):
        vtype = v.get('type', 'car')
        label = v_labels.get(vtype, 'CAR')
        is_em = vtype in ('ambulance', 'police')
        v_color = '#D44C2E' if is_em else '#C5A55A'
        v_bg = '#2A1215' if is_em else '#1B2A4A'
        if slot1 < len(lane1_slots):
            x, y = lane1_slots[slot1]; slot1 += 1
        elif slot2 < len(lane2_slots):
            x, y = lane2_slots[slot2]; slot2 += 1
        else:
            break
        ax.text(x, y, label, ha='center', va='center', fontsize=7.5,
                fontweight='bold', color=v_color, fontfamily='sans-serif',
                bbox=dict(boxstyle='round,pad=0.25', facecolor=v_bg,
                          edgecolor=v_color, lw=1.2, alpha=0.95), zorder=5)

    # ── Pedestrians on crosswalk ──
    ped_slots = [(3.2, 7.5), (4.4, 7.0), (5.6, 7.6), (6.6, 7.2)]
    for i, _ in enumerate(analysis.get('pedestrians', [])[:4]):
        px, py = ped_slots[i]
        ax.text(px, py, 'PED', ha='center', va='center', fontsize=6.5,
                fontweight='bold', color='#F0C54D', fontfamily='sans-serif',
                bbox=dict(boxstyle='round,pad=0.2', facecolor='#1B2A4A',
                          edgecolor='#F0C54D', lw=1, alpha=0.95), zorder=5)

    # ── Title bar ──
    ax.text(5, 14.7, 'INTERSECTION  ·  TOP DOWN', ha='center', va='center',
            color='#5A6480', fontsize=6.5, fontweight='bold',
            fontfamily='sans-serif', zorder=8)
    fig.tight_layout(pad=0.3)
    return fig

# ── Background analysis ──────────────────────────────────────────────────────
def _run_analysis(frame_bytes):
    with state.lock:
        state.api_calls_made += 1
    try:
        if st.session_state.get("use_mock_analysis", False):
            # Simulate a slight delay then return fake data
            time.sleep(0.5)
            import random
            result = {
                "vehicles": [{"type": "car", "box_2d": [400, 400, 600, 600]}] if random.random() > 0.5 else [],
                "emergency_vehicles": [],
                "pedestrians": [{"box_2d": [700, 300, 800, 400], "crossing": True}] if random.random() > 0.5 else [],
                "traffic_density": random.choice(["low", "medium", "high"]),
                "recommended_action": "Mock mode active",
                "emergency_priority": False
            }
        else:
            result = analyze_frame(frame_bytes)
            
        with state.lock:
            state.last_analysis     = result
            state.next_allowed_call = time.time() + _CALL_INTERVAL
            state.analysis_version += 1
    except Exception as e:
        err = str(e)
        print(f"Gemini analysis error: {e}")
        backoff = _CALL_INTERVAL
        if "429" in err or "RESOURCE_EXHAUSTED" in err:
            # Detect DAILY quota exhaustion vs per-minute rate limit
            if "PerDay" in err or "per_day" in err.lower():
                print("  → DAILY quota exhausted — stopping API calls")
                with state.lock:
                    state.daily_quota_hit = True
                    state.next_allowed_call = float('inf')  # never retry
                return
            # Per-minute limit: parse retry delay
            match = _re.search(r"retryDelay.*?(\d+)", err)
            backoff = float(match.group(1)) + 5 if match else _429_BACKOFF
            print(f"  → per-minute rate limit, backing off {backoff:.0f}s")
        with state.lock:
            state.next_allowed_call = time.time() + backoff
    finally:
        with state.lock:
            state.analyzing = False

def video_frame_callback(frame):
    img = frame.to_ndarray(format="bgr24")
    state.camera_active = True          # mark camera as live
    with state.lock:
        analysis = dict(state.last_analysis)
        ready = (time.time() >= state.next_allowed_call
                 and not state.analyzing
                 and not state.daily_quota_hit)
    if ready:
        resized = cv2.resize(img, (960, 540))
        _, buffer = cv2.imencode('.jpg', resized, [cv2.IMWRITE_JPEG_QUALITY, 90])
        with state.lock:
            state.analyzing = True
        state.executor.submit(_run_analysis, buffer.tobytes())
    _draw_boxes(img, analysis)
    return av.VideoFrame.from_ndarray(img, format="bgr24")

# ── UI Layout ────────────────────────────────────────────────────────────────
cam_col, map_col = st.columns([3, 2])

with cam_col:
    st.markdown(f'<p class="section-label">{_b("camera", 34, "Live Camera")} Live Camera Feed</p>', unsafe_allow_html=True)
    st.markdown('<div class="cam-card"><div class="cam-label"><span class="cam-live-dot"></span>LIVE</div>', unsafe_allow_html=True)
    webrtc_streamer(key="traffic-cam", mode=WebRtcMode.SENDRECV,
                    video_frame_callback=video_frame_callback)
    st.markdown('</div>', unsafe_allow_html=True)

with state.lock:
    analysis = dict(state.last_analysis)

# ── Merge Arduino PIR sensor into analysis ────────────────────────────────────
ard = st.session_state.arduino
if ard and ard.connected and ard.sensor_triggered:
    # PIR fired — inject a synthetic pedestrian so signal logic reacts
    if not analysis.get("pedestrians"):
        analysis = dict(analysis)
        analysis["pedestrians"] = [{"box_2d": [], "crossing": True, "source": "pir"}]

signal = st.session_state.controller.update(analysis, {}) if analysis else {
    "action": "idle", "light_state": "green", "walk_sign": False,
    "message": "Daily API quota exhausted (20/20). Restart tomorrow."
               if state.daily_quota_hit
               else ("Camera active — waiting for first analysis…"
                     if state.camera_active
                     else "Waiting for camera…")
}

# ── Send WALK / STOP to Arduino ───────────────────────────────────────────────
if ard and ard.connected:
    ard.send("WALK" if signal.get("walk_sign") else "STOP")

with map_col:
    st.markdown(f'<p class="section-label">{_b("intersection", 34, "Map")} Intersection Map</p>', unsafe_allow_html=True)
    fig = _draw_map(analysis, signal)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close(fig)
    buf.seek(0)
    st.markdown('<div class="map-card">', unsafe_allow_html=True)
    st.image(buf, width="stretch")
    st.markdown('</div>', unsafe_allow_html=True)

# ── Auto voice alerts ────────────────────────────────────────────────────────
if analysis:
    has_ambulance = any(e.get("type") == "ambulance"
                        for e in analysis.get("emergency_vehicles", []))
    has_cars = bool(analysis.get("vehicles"))
    has_peds = bool(analysis.get("pedestrians"))
    action   = signal.get("action")

    alert_state = f"{action}_{has_peds}_{has_cars}_{has_ambulance}"

    if alert_state != st.session_state.last_alert_state:
        st.session_state.last_alert_state = alert_state

        if has_ambulance:
            threading.Thread(target=play_alert, args=("do_not_cross",), daemon=True).start()
        elif has_peds and not has_cars:
            def _walk_alerts():
                play_alert("pedestrians_on_road")
                play_alert("walk")
            threading.Thread(target=_walk_alerts, daemon=True).start()
        elif has_peds and has_cars:
            def _wait_alerts():
                play_alert("pedestrians_on_road")
                play_alert("wait")
            threading.Thread(target=_wait_alerts, daemon=True).start()

# ── Metrics ──────────────────────────────────────────────────────────────────
vehicles  = analysis.get("vehicles", [])
emergency = analysis.get("emergency_vehicles", [])

cars       = sum(1 for v in vehicles if v.get("type") == "car")
buses      = sum(1 for v in vehicles if v.get("type") == "bus")
trucks     = sum(1 for v in vehicles if v.get("type") == "truck")
police     = sum(1 for e in emergency if e.get("type") == "police")
ambulances = sum(1 for e in emergency if e.get("type") == "ambulance")
peds       = len(analysis.get("pedestrians", []))

st.markdown(f'<p class="section-label">{_b("car", 30)} Vehicles Detected</p>', unsafe_allow_html=True)
c1, c2, c3 = st.columns(3)
with c1:
    st.markdown(f'<div class="metric-badge-row">{_b("car", 38, "Cars")}<span class="mlabel">Cars</span></div>', unsafe_allow_html=True)
    st.metric("Cars", cars, label_visibility="collapsed")
with c2:
    st.markdown(f'<div class="metric-badge-row">{_b("bus", 38, "Buses")}<span class="mlabel">Buses</span></div>', unsafe_allow_html=True)
    st.metric("Buses", buses, label_visibility="collapsed")
with c3:
    st.markdown(f'<div class="metric-badge-row">{_b("truck", 38, "Trucks")}<span class="mlabel">Trucks</span></div>', unsafe_allow_html=True)
    st.metric("Trucks", trucks, label_visibility="collapsed")

st.markdown(f'<p class="section-label">{_b("police", 30)} Priority</p>', unsafe_allow_html=True)
c4, c5, c6 = st.columns(3)
with c4:
    st.markdown(f'<div class="metric-badge-row">{_b("pedestrian", 38, "Pedestrians")}<span class="mlabel">Pedestrians</span></div>', unsafe_allow_html=True)
    st.metric("Pedestrians", peds, label_visibility="collapsed")
with c5:
    st.markdown(f'<div class="metric-badge-row">{_b("police", 38, "Police")}<span class="mlabel">Police</span></div>', unsafe_allow_html=True)
    st.metric("Police", police, label_visibility="collapsed")
with c6:
    st.markdown(f'<div class="metric-badge-row">{_b("ambulance", 38, "Ambulances")}<span class="mlabel">Ambulances</span></div>', unsafe_allow_html=True)
    st.metric("Ambulances", ambulances, label_visibility="collapsed")

# ── Signal status ─────────────────────────────────────────────────────────────
density = analysis.get("traffic_density", "") if analysis else ""
_density_dot = {"low": "dot-green", "medium": "dot-yellow", "high": "dot-red"}.get(density, "dot-gray")
_walk_dot    = "dot-green" if signal.get("walk_sign") else "dot-red"
_walk_label  = "WALK" if signal.get("walk_sign") else "DON'T WALK"

st.markdown(
    f'<div class="signal-bar">'
    f'<div class="sig-group"><span class="dot {_density_dot}"></span> <strong>Signal:</strong> {signal.get("message", "")}</div>'
    f'<span class="sep">|</span>'
    f'<div class="sig-group"><span class="dot {_walk_dot}"></span> <strong>Walk sign:</strong> {_walk_label}</div>'
    f'</div>',
    unsafe_allow_html=True
)

# ── API quota info ──────────────────────────────────────────────────────────────
with state.lock:
    _calls = state.api_calls_made
    _quota_hit = state.daily_quota_hit
if _quota_hit:
    st.error(f"✕ Daily API quota exhausted (20 RPD). Used {_calls} calls this session. Quota resets tomorrow.")
else:
    _secs_left = max(0, state.next_allowed_call - time.time())
    if _secs_left > 0 and _calls > 0:
        st.info(f"◷ Next API call in {_secs_left:.0f}s  ·  {_calls} calls this session  ·  Limit: 20/day")
    elif _calls > 0:
        st.success(f"✓ API ready  ·  {_calls} calls this session  ·  Limit: 20/day")

if st.button("Announce Status"):
    threading.Thread(target=play_alert, args=("status", signal.get("message", "")),
                     daemon=True).start()
