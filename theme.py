"""Dark theme setup. Streamlit reads .streamlit/config.toml when the server starts."""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from config import THEMES, C, rgba, theme_key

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


SITE_CSS = """<style>
/* Smooth scrolling for anchor links and programmatic scrolls, in every scrolling area */
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
  scroll-behavior: smooth;
}
.to-top { display: inline-block; margin: 6px 0 18px; text-decoration: none; font-weight: 600; font-size: 14px; }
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


def _native_is_dark() -> bool:
    """Streamlit's own base theme (from .streamlit/config.toml). Tables are drawn with it."""
    try:
        base = st.get_option("theme.base")
        if base:
            return base == "dark"
    except Exception:
        pass
    try:
        return st.context.theme.type != "light"
    except Exception:
        return True


def _accent_filter() -> str:
    """Shift Streamlit's own accent colour (#8fd3ff) to the theme's accent, for parts CSS can't recolour."""
    import colorsys
    def hls(h):
        return colorsys.rgb_to_hls(*(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    h0, l0, s0 = hls("#8fd3ff")
    h1, l1, s1 = hls(C.accent)
    if C.accent.lower() == "#8fd3ff":
        return "none"
    return f"hue-rotate({(h1 - h0) * 360:.0f}deg) saturate({s1 / s0:.2f}) brightness({l1 / l0:.2f})"


def table_inverted() -> bool:
    """True when tables must be flipped light<->dark to match the chosen theme."""
    return THEMES[theme_key()]["dark"] != _native_is_dark()


def table_color(hex_color: str) -> str:
    """Text colour to use inside tables, so it looks right after the table filter is applied."""
    if not table_inverted():
        return hex_color
    import colorsys
    h, l, s = colorsys.rgb_to_hls(*(int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    r, g, b = colorsys.hls_to_rgb(h, 1 - l, s)  # invert + hue-rotate(180) flips lightness, keeps hue
    return "#{:02x}{:02x}{:02x}".format(round(r * 255), round(g * 255), round(b * 255))


def _table_filter(key: str) -> str:
    """Tables are drawn on a canvas in Streamlit's own colours, so shift them to match the theme."""
    if table_inverted():
        flip = "invert(1) hue-rotate(180deg)"   # flip light<->dark, keep the hues
        return flip + {"sand": " sepia(.55) saturate(.95) brightness(1.04)", "daylight": " saturate(.6) brightness(1.04)"}.get(key, "")
    return {"graphite": "saturate(.3) brightness(.88)"}.get(key, "none")


def theme_css() -> str:
    """Recolour Streamlit's widgets for the chosen theme."""
    key = theme_key()
    acc, line, field, card = C.accent, C.line, C.field, C.card
    return f"""<style>
.stApp, [data-testid="stHeader"] {{ background: {C.bg} !important; color: {C.ink}; }}
.stApp a, .to-top {{ color: {acc} !important; }}
[data-testid="stCaptionContainer"], [data-testid="stWidgetLabel"] p, [data-testid="stMetricLabel"] p {{ color: {C.mute}; }}
[data-testid="stMetricValue"], [data-testid="stMetricValue"] *, [data-testid="stHeading"] *,
[data-testid="stRadioOption"] p, [data-testid="stCheckbox"] p, [data-testid="stExpander"] summary,
[data-testid="stExpander"] summary * {{ color: {C.ink} !important; }}
[data-testid="stHeader"] button, [data-testid="stHeader"] a, [data-testid="stToolbar"] * {{ color: {C.ink}; }}

/* cards, expanders, popovers */
[data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"],
[data-testid="stExpander"] details, [data-testid="stExpanderDetails"] {{ border-color: {line} !important; }}
[data-testid="stExpander"] details {{ background: {card}; }}
[data-testid="stExpander"] summary, [data-testid="stExpander"] details[open] > summary {{ background: {card} !important; }}
[data-testid="stExpander"] summary:hover {{ color: {acc}; }}
[data-testid="stPopoverBody"] {{ background: {card} !important; border-color: {line} !important; color: {C.ink}; }}

/* text fields, dropdowns, multiselect */
[data-testid="stTextInputRootElement"], [data-testid="stMultiSelect"] [role="group"],
[data-testid="stSelectbox"] [role="combobox"], [data-testid="stSelectbox"] div:has(> [role="combobox"]) {{
  background: {field} !important; border-color: {line} !important; color: {C.ink} !important; }}
[data-testid="stTextInputRootElement"] input, [data-testid="stMultiSelect"] input {{ color: {C.ink} !important;
  -webkit-text-fill-color: {C.ink}; background: transparent !important; }}
[data-testid="stMultiSelectTagsContainer"] span[role="button"], [data-testid="stMultiSelectTagsContainer"] > span,
[data-testid="stMultiSelectTagsContainer"] span:has(> span) {{ background: {acc} !important; color: {C.on_accent} !important; }}
[data-testid="stMultiSelectTagsContainer"] span * {{ color: {C.on_accent} !important; }}
ul[role="listbox"], [data-testid="stSelectboxVirtualDropdown"], div[data-baseweb="popover"] > div {{ background: {card} !important; color: {C.ink} !important; }}
li[role="option"]:hover, li[role="option"][aria-selected="true"] {{ background: {field} !important; }}

/* buttons */
[data-testid^="stBaseButton-secondary"] {{ background: {card} !important; border-color: {line} !important; color: {C.ink} !important; }}
[data-testid^="stBaseButton-secondary"]:hover {{ border-color: {acc} !important; color: {acc} !important; }}
[data-testid="stBaseButton-primary"] {{ background: {acc} !important; border-color: {acc} !important; color: {C.on_accent} !important; }}
[data-testid="stBaseButton-tertiary"] {{ color: {C.ink} !important; }}
[data-testid="stPopoverButton"][kind="secondary"] {{ background: {card} !important; border-color: {line} !important; }}
[data-testid="stPopoverButton"], [data-testid="stPopoverButton"] * {{ color: {C.ink} !important; }}
[data-testid="stPopoverButton"]:hover, [data-testid="stPopoverButton"]:hover * {{ color: {acc} !important; }}
[data-testid="stBaseButton-tertiary"]:hover {{ color: {acc} !important; }}

/* tabs (segmented controls) */
[data-testid="stButtonGroup"] button {{ background: {card} !important; border-color: {line} !important; color: {C.ink} !important; }}
[data-testid="stButtonGroup"] button[aria-checked="true"] {{ background: {rgba(acc, .16)} !important;
  border-color: {acc} !important; color: {acc} !important; }}
[data-testid="stButtonGroup"] button[aria-checked="true"] * {{ color: {acc} !important; }}

/* sliders, radios, toggles, progress */
[data-testid="stSlider"] [role="slider"] {{ background: {acc} !important; border-color: {acc} !important; }}
[data-testid="stSliderThumbValue"], [data-testid="stSliderThumbValue"] * {{ color: {acc} !important; }}
[data-testid="stSlider"] [data-orientation="horizontal"] > div:first-child {{ filter: {_accent_filter()}; }}
[data-testid="stSliderTickBar"] {{ color: {C.mute} !important; }}
[data-testid="stRadioOption"] > div > div:first-child {{ background: {card} !important; border-color: {line} !important; }}
[data-testid="stRadioOption"][data-selected="true"] > div > div:first-child {{ background: {acc} !important; border-color: {acc} !important; }}
[data-testid="stRadioOption"][data-selected="true"] > div > div:first-child > div {{ background: {C.bg} !important; }}
[data-testid="stCheckbox"] label > div:first-of-type {{ border-color: {line} !important; }}
[data-testid="stCheckbox"][data-selected="true"] label > div:first-of-type {{ background: {acc} !important; border-color: {acc} !important; }}
[data-testid="stProgressBarTrack"] {{ background: {field} !important; }}
[data-testid="stProgressBarTrack"] > div {{ background: {acc} !important; }}

/* alerts */
[data-testid="stAlertContainer"] {{ background: {rgba(acc, .10)} !important; color: {C.ink} !important; }}
[data-testid="stAlertContentWarning"] {{ color: {C.ink} !important; }}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) {{ background: {rgba("#e0a800", .16)} !important; }}
[data-testid="stAlertContainer"] p, [data-testid="stAlertContainer"] strong {{ color: {C.ink} !important; }}

/* tables are drawn on a canvas in Streamlit's own colours */
[data-testid="stDataFrame"] {{ filter: {_table_filter(key)}; }}
</style>"""


def apply_theme() -> None:
    st.markdown(theme_css(), unsafe_allow_html=True)


def set_theme() -> None:
    st.session_state.theme = st.session_state.w_theme
    st.query_params["theme"] = st.session_state.theme


def theme_picker() -> None:
    """The 🎨 Theme menu in the top bar."""
    keys = list(THEMES)
    with st.popover("🎨 Theme", width="stretch"):
        st.radio("Theme", keys, index=keys.index(theme_key()), key="w_theme", on_change=set_theme,
                 format_func=lambda k: THEMES[k]["label"], label_visibility="collapsed",
                 captions=["Dark" if THEMES[k]["dark"] else "Light" for k in keys])
        st.caption("Your choice is saved in the page link, so it stays when you refresh.")
