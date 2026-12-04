"""Dark theme setup. Streamlit reads .streamlit/config.toml when the server starts."""
from __future__ import annotations

from pathlib import Path

import streamlit as st

THEME = """[theme]
base = "dark"
primaryColor = "#8fd3ff"
backgroundColor = "#0a2540"
secondaryBackgroundColor = "#123559"
textColor = "#f2f7fc"
"""


def ensure_theme_file(app_dir: Path) -> None:
    """Create .streamlit/config.toml next to app.py if it's missing, so the next start is dark."""
    theme_file = app_dir / ".streamlit" / "config.toml"
    if not theme_file.exists():
        try:
            theme_file.parent.mkdir(exist_ok=True)
            theme_file.write_text(THEME)
        except Exception:
            pass


def light_theme_notice(app_dir: Path) -> None:
    """Explain how to switch to dark if the app is still showing the light theme."""
    try:
        light = st.context.theme.type == "light"
    except Exception:
        light = False
    if light:
        st.info(f"**Dark theme is ready.** Stop the app (Ctrl+C in the terminal), then start it again from its "
                f"folder: `cd {app_dir}` and `streamlit run app.py`. If it's still light, open the "
                f"⋮ menu (top right) → Settings → choose Dark.")


SITE_CSS = """<style>
/* Smooth scrolling for anchor links and programmatic scrolls, in every scrolling area */
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
  scroll-behavior: smooth;
}
.to-top { display: inline-block; margin: 6px 0 18px; color: #8fd3ff !important; text-decoration: none;
  font-weight: 600; font-size: 14px; }
.to-top:hover { text-decoration: underline; }
@media (prefers-reduced-motion: no-preference) {
  /* the page settles in gently when it loads or you switch tabs */
  [data-testid="stMainBlockContainer"] { animation: st-fade-in .45s ease-out both; }
  /* cards and charts fade up as they scroll into view (browsers with scroll-driven animations) */
  @supports (animation-timeline: view()) {
    [data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div,
    [data-testid="stExpander"] {
      animation: st-reveal linear both;
      animation-timeline: view();
      animation-range: entry 0% entry 35%;
    }
  }
}
@keyframes st-fade-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
@keyframes st-reveal { from { opacity: .15; transform: translateY(18px); } to { opacity: 1; transform: none; } }
@media (prefers-reduced-motion: reduce) {
  html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] { scroll-behavior: auto; }
}
</style>
<div id="app-top"></div>"""


def inject_css() -> None:
    """Smooth scrolling and gentle fade-ins across the whole site."""
    st.markdown(SITE_CSS, unsafe_allow_html=True)
