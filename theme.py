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
