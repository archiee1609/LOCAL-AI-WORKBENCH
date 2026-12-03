"""
Reusable UI component renderers, dual-mode theme resolvers, and HTML helpers.
Contains Light/Dark dynamic CSS generation, Windows XP style progress bar, and thinking badges.
"""

import html
from typing import Dict, Optional


def resolve_theme_mode(preferred_mode: Optional[str], runtime_theme_type: Optional[str] = None) -> str:
    """Resolve active UI appearance ('dark' or 'light') from preference and runtime context."""
    normalized = (preferred_mode or "auto").strip().lower()
    if normalized in ("light", "dark"):
        return normalized
    if runtime_theme_type in ("light", "dark"):
        return str(runtime_theme_type)
    return "dark"


def get_theme_palette(theme_mode: str) -> Dict[str, str]:
    """Return theme palette tokens and dynamic background settings for Dark or Light mode."""
    mode = "light" if str(theme_mode).strip().lower() == "light" else "dark"
    if mode == "light":
        return {
            "mode": "light",
            "app_bg_color": "#f8fafc",
            "app_bg_image": (
                "radial-gradient(circle at 12% 14%, rgba(239, 68, 68, 0.06) 0%, transparent 40%), "
                "radial-gradient(circle at 88% 85%, rgba(79, 70, 229, 0.08) 0%, transparent 42%), "
                "linear-gradient(180deg, rgba(248, 250, 252, 0.66) 0%, rgba(241, 245, 249, 0.86) 100%), "
                "url('/app/static/light_neural_bg.jpg')"
            ),
            "background_asset": "/app/static/light_neural_bg.jpg",
            "bottom_bg": "linear-gradient(180deg, rgba(248, 250, 252, 0.0) 0%, rgba(241, 245, 249, 0.92) 38%)",
            "sidebar_bg": "rgba(255, 255, 255, 0.90)",
            "sidebar_border": "rgba(148, 163, 184, 0.28)",
            "sidebar_shadow": "4px 0 20px rgba(15, 23, 42, 0.06)",
            "sidebar_radio_bg": "rgba(241, 245, 249, 0.88)",
            "sidebar_radio_text": "#475569",
            "sidebar_radio_hover_bg": "rgba(79, 70, 229, 0.06)",
            "sidebar_radio_active_text": "#4338ca",
            "sidebar_radio_active_bg": "linear-gradient(135deg, rgba(79, 70, 229, 0.12) 0%, rgba(14, 165, 233, 0.10) 100%)",
            "sidebar_radio_active_border": "rgba(79, 70, 229, 0.35)",
            "sidebar_radio_active_shadow": "0 2px 10px rgba(79, 70, 229, 0.10)",
            "scrollbar_track": "rgba(241, 245, 249, 0.65)",
            "scrollbar_thumb": "rgba(148, 163, 184, 0.50)",
            "scrollbar_hover": "#4f46e5",
            "surface_glass": "rgba(255, 255, 255, 0.90)",
            "surface_card": "rgba(255, 255, 255, 0.94)",
            "surface_soft": "rgba(248, 250, 252, 0.92)",
            "surface_elevated": "#ffffff",
            "surface_code": "#f1f5f9",
            "border_glass": "rgba(148, 163, 184, 0.34)",
            "border_subtle": "rgba(203, 213, 225, 0.72)",
            "border_focus": "#4f46e5",
            "text_headline": "#0f172a",
            "text_body": "#1e293b",
            "text_secondary": "#334155",
            "text_muted": "#64748b",
            "text_code": "#4338ca",
            "card_shadow": "0 4px 18px rgba(15, 23, 42, 0.06), inset 0 1px 0 rgba(255, 255, 255, 0.85)",
            "brand_title_gradient": "linear-gradient(135deg, #0284c7 0%, #4f46e5 55%, #dc2626 100%)",
            "hero_shadow": "0 0 24px rgba(239, 68, 68, 0.25), 0 8px 24px rgba(15, 23, 42, 0.14)",
            "pill_success_bg": "#ecfdf5",
            "pill_success_fg": "#047857",
            "pill_success_bd": "#a7f3d0",
            "pill_indigo_bg": "#eef2ff",
            "pill_indigo_fg": "#4338ca",
            "pill_indigo_bd": "#c7d2fe",
            "pill_warning_bg": "#fffbeb",
            "pill_warning_fg": "#b45309",
            "pill_warning_bd": "#fde68a",
            "pill_neutral_bg": "#f1f5f9",
            "pill_neutral_fg": "#475569",
            "pill_neutral_bd": "#cbd5e1",
            "pill_error_bg": "#fef2f2",
            "pill_error_fg": "#dc2626",
            "btn_primary_bg": "linear-gradient(135deg, #4f46e5 0%, #0284c7 100%)",
            "btn_primary_shadow": "0 4px 14px rgba(79, 70, 229, 0.28)",
            "btn_secondary_bg": "rgba(255, 255, 255, 0.94)",
            "btn_secondary_border": "rgba(148, 163, 184, 0.42)",
            "btn_secondary_text": "#1e293b",
            "btn_secondary_hover_bg": "#f1f5f9",
            "btn_secondary_hover_border": "#4f46e5",
            "btn_secondary_hover_text": "#3730a3",
            "chat_user_bg": "linear-gradient(135deg, rgba(238, 242, 255, 0.96) 0%, rgba(224, 231, 255, 0.94) 100%)",
            "chat_user_border": "rgba(99, 102, 241, 0.30)",
            "chat_assistant_bg": "linear-gradient(135deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.95) 100%)",
            "chat_assistant_border": "rgba(148, 163, 184, 0.32)",
            "chat_input_bg": "rgba(255, 255, 255, 0.96)",
            "chat_input_border": "rgba(99, 102, 241, 0.38)",
            "chat_input_shadow": "0 8px 26px rgba(15, 23, 42, 0.08), 0 0 0 1px rgba(148, 163, 184, 0.15)",
            "dock_bg": "rgba(241, 245, 249, 0.96)",
            "dock_border": "rgba(99, 102, 241, 0.35)",
            "dock_text": "#3730a3",
            "popover_bg": "#ffffff",
            "option_text": "#1e293b",
            "option_hover_bg": "rgba(79, 70, 229, 0.10)",
            "option_hover_text": "#4338ca",
            "tab_active_color": "#4f46e5",
            "thinking_bg": "#f8fafc",
            "thinking_border": "#cbd5e1",
            "thinking_text": "#334155",
            "winxp_bg": "#f8fafc",
            "winxp_border": "#cbd5e1",
            "winxp_title": "#1e293b",
            "winxp_track_bg": "#ffffff",
            "winxp_gap": "#ffffff",
            "winxp_pct": "#334155",
            "winxp_detail": "#64748b",
            "role_badge_admin_bg": "rgba(245, 158, 11, 0.14)",
            "role_badge_admin_fg": "#b45309",
            "role_badge_user_bg": "rgba(14, 165, 233, 0.14)",
            "role_badge_user_fg": "#0369a1",
            "chart_bar_primary": "#4f46e5",
            "chart_bar_secondary": "#0284c7",
            "chart_axis_label": "#475569",
            "chart_axis_title": "#334155",
            "chart_grid": "rgba(148, 163, 184, 0.25)",
            "theme_color_meta": "#f8fafc",
        }

    return {
        "mode": "dark",
        "app_bg_color": "#060911",
        "app_bg_image": (
            "radial-gradient(circle at 14% 12%, rgba(239, 68, 68, 0.10) 0%, transparent 42%), "
            "radial-gradient(circle at 86% 88%, rgba(56, 189, 248, 0.12) 0%, transparent 44%), "
            "linear-gradient(180deg, rgba(6, 9, 17, 0.60) 0%, rgba(6, 9, 17, 0.88) 100%), "
            "url('/app/static/cyber_neural_bg.jpg')"
        ),
        "background_asset": "/app/static/cyber_neural_bg.jpg",
        "bottom_bg": "linear-gradient(180deg, rgba(6, 9, 17, 0.0) 0%, rgba(6, 9, 17, 0.88) 38%)",
        "sidebar_bg": "rgba(8, 12, 22, 0.94)",
        "sidebar_border": "rgba(56, 189, 248, 0.20)",
        "sidebar_shadow": "4px 0 24px rgba(0, 0, 0, 0.60)",
        "sidebar_radio_bg": "rgba(15, 23, 42, 0.65)",
        "sidebar_radio_text": "#94a3b8",
        "sidebar_radio_hover_bg": "rgba(255, 255, 255, 0.06)",
        "sidebar_radio_active_text": "#38bdf8",
        "sidebar_radio_active_bg": "linear-gradient(135deg, rgba(6, 182, 212, 0.22) 0%, rgba(99, 102, 241, 0.28) 100%)",
        "sidebar_radio_active_border": "rgba(56, 189, 248, 0.45)",
        "sidebar_radio_active_shadow": "0 0 16px rgba(6, 182, 212, 0.30)",
        "scrollbar_track": "rgba(8, 12, 22, 0.50)",
        "scrollbar_thumb": "rgba(56, 189, 248, 0.35)",
        "scrollbar_hover": "#00f2fe",
        "surface_glass": "rgba(13, 20, 36, 0.88)",
        "surface_card": "rgba(15, 23, 42, 0.86)",
        "surface_soft": "rgba(15, 23, 42, 0.68)",
        "surface_elevated": "rgba(24, 34, 53, 0.94)",
        "surface_code": "rgba(15, 23, 42, 0.92)",
        "border_glass": "rgba(56, 189, 248, 0.25)",
        "border_subtle": "rgba(148, 163, 184, 0.20)",
        "border_focus": "#00f2fe",
        "text_headline": "#f8fafc",
        "text_body": "#e2e8f0",
        "text_secondary": "#cbd5e1",
        "text_muted": "#94a3b8",
        "text_code": "#38bdf8",
        "card_shadow": "0 8px 28px 0 rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(255, 255, 255, 0.08)",
        "brand_title_gradient": "linear-gradient(135deg, #38bdf8 0%, #818cf8 50%, #c084fc 100%)",
        "hero_shadow": "0 0 28px rgba(239, 68, 68, 0.48), 0 0 50px rgba(0, 0, 0, 0.55)",
        "pill_success_bg": "rgba(16, 185, 129, 0.16)",
        "pill_success_fg": "#34d399",
        "pill_success_bd": "rgba(52, 211, 153, 0.35)",
        "pill_indigo_bg": "rgba(99, 102, 241, 0.18)",
        "pill_indigo_fg": "#a5b4fc",
        "pill_indigo_bd": "rgba(165, 180, 252, 0.35)",
        "pill_warning_bg": "rgba(245, 158, 11, 0.16)",
        "pill_warning_fg": "#fbbf24",
        "pill_warning_bd": "rgba(251, 191, 36, 0.35)",
        "pill_neutral_bg": "rgba(255, 255, 255, 0.06)",
        "pill_neutral_fg": "#cbd5e1",
        "pill_neutral_bd": "rgba(255, 255, 255, 0.14)",
        "pill_error_bg": "rgba(239, 68, 68, 0.16)",
        "pill_error_fg": "#f87171",
        "btn_primary_bg": "linear-gradient(135deg, #06b6d4 0%, #4f46e5 50%, #9333ea 100%)",
        "btn_primary_shadow": "0 4px 16px rgba(6, 182, 212, 0.35)",
        "btn_secondary_bg": "rgba(15, 23, 42, 0.85)",
        "btn_secondary_border": "rgba(56, 189, 248, 0.30)",
        "btn_secondary_text": "#e2e8f0",
        "btn_secondary_hover_bg": "rgba(24, 34, 53, 0.94)",
        "btn_secondary_hover_border": "#00f2fe",
        "btn_secondary_hover_text": "#38bdf8",
        "chat_user_bg": "linear-gradient(135deg, rgba(24, 34, 53, 0.92) 0%, rgba(42, 38, 92, 0.88) 100%)",
        "chat_user_border": "rgba(99, 102, 241, 0.35)",
        "chat_assistant_bg": "linear-gradient(135deg, rgba(13, 20, 36, 0.93) 0%, rgba(10, 24, 38, 0.90) 100%)",
        "chat_assistant_border": "rgba(6, 182, 212, 0.30)",
        "chat_input_bg": "rgba(10, 16, 30, 0.94)",
        "chat_input_border": "rgba(56, 189, 248, 0.50)",
        "chat_input_shadow": "0 8px 28px rgba(0, 0, 0, 0.50), 0 0 20px rgba(56, 189, 248, 0.22), inset 0 1px 0 rgba(255, 255, 255, 0.14)",
        "dock_bg": "rgba(15, 23, 42, 0.92)",
        "dock_border": "rgba(56, 189, 248, 0.45)",
        "dock_text": "#38bdf8",
        "popover_bg": "rgba(10, 16, 30, 0.97)",
        "option_text": "#cbd5e1",
        "option_hover_bg": "rgba(6, 182, 212, 0.20)",
        "option_hover_text": "#38bdf8",
        "tab_active_color": "#00f2fe",
        "thinking_bg": "rgba(15, 23, 42, 0.88)",
        "thinking_border": "rgba(56, 189, 248, 0.30)",
        "thinking_text": "#e2e8f0",
        "winxp_bg": "rgba(13, 20, 36, 0.90)",
        "winxp_border": "rgba(56, 189, 248, 0.30)",
        "winxp_title": "#f8fafc",
        "winxp_track_bg": "#0f172a",
        "winxp_gap": "#0f172a",
        "winxp_pct": "#e2e8f0",
        "winxp_detail": "#94a3b8",
        "role_badge_admin_bg": "rgba(245, 158, 11, 0.20)",
        "role_badge_admin_fg": "#fbbf24",
        "role_badge_user_bg": "rgba(56, 189, 248, 0.18)",
        "role_badge_user_fg": "#38bdf8",
        "chart_bar_primary": "#00f2fe",
        "chart_bar_secondary": "#38bdf8",
        "chart_axis_label": "#94a3b8",
        "chart_axis_title": "#cbd5e1",
        "chart_grid": "rgba(56, 189, 248, 0.12)",
        "theme_color_meta": "#060911",
    }


def build_streamlit_theme_css(theme_mode: str) -> str:
    """Build complete CSS stylesheet with dynamic mode background and CSS variables."""
    p = get_theme_palette(theme_mode)
    return f"""
<style>
    :root {{
        --app-bg-color: {p['app_bg_color']};
        --app-bg-image: {p['app_bg_image']};
        --bottom-bg: {p['bottom_bg']};
        --sidebar-bg: {p['sidebar_bg']};
        --sidebar-border: {p['sidebar_border']};
        --sidebar-shadow: {p['sidebar_shadow']};
        --sidebar-radio-bg: {p['sidebar_radio_bg']};
        --sidebar-radio-text: {p['sidebar_radio_text']};
        --sidebar-radio-hover-bg: {p['sidebar_radio_hover_bg']};
        --sidebar-radio-active-text: {p['sidebar_radio_active_text']};
        --sidebar-radio-active-bg: {p['sidebar_radio_active_bg']};
        --sidebar-radio-active-border: {p['sidebar_radio_active_border']};
        --sidebar-radio-active-shadow: {p['sidebar_radio_active_shadow']};
        --scrollbar-track: {p['scrollbar_track']};
        --scrollbar-thumb: {p['scrollbar_thumb']};
        --scrollbar-hover: {p['scrollbar_hover']};
        --surface-glass: {p['surface_glass']};
        --surface-card: {p['surface_card']};
        --surface-soft: {p['surface_soft']};
        --surface-elevated: {p['surface_elevated']};
        --surface-code: {p['surface_code']};
        --border-glass: {p['border_glass']};
        --border-subtle: {p['border_subtle']};
        --border-focus: {p['border_focus']};
        --text-headline: {p['text_headline']};
        --text-body: {p['text_body']};
        --text-secondary: {p['text_secondary']};
        --text-muted: {p['text_muted']};
        --text-code: {p['text_code']};
        --card-shadow: {p['card_shadow']};
        --brand-title-gradient: {p['brand_title_gradient']};
        --hero-shadow: {p['hero_shadow']};
        --pill-success-bg: {p['pill_success_bg']};
        --pill-success-fg: {p['pill_success_fg']};
        --pill-success-bd: {p['pill_success_bd']};
        --pill-indigo-bg: {p['pill_indigo_bg']};
        --pill-indigo-fg: {p['pill_indigo_fg']};
        --pill-indigo-bd: {p['pill_indigo_bd']};
        --pill-warning-bg: {p['pill_warning_bg']};
        --pill-warning-fg: {p['pill_warning_fg']};
        --pill-warning-bd: {p['pill_warning_bd']};
        --pill-neutral-bg: {p['pill_neutral_bg']};
        --pill-neutral-fg: {p['pill_neutral_fg']};
        --pill-neutral-bd: {p['pill_neutral_bd']};
        --pill-error-bg: {p['pill_error_bg']};
        --pill-error-fg: {p['pill_error_fg']};
        --btn-primary-bg: {p['btn_primary_bg']};
        --btn-primary-shadow: {p['btn_primary_shadow']};
        --btn-secondary-bg: {p['btn_secondary_bg']};
        --btn-secondary-border: {p['btn_secondary_border']};
        --btn-secondary-text: {p['btn_secondary_text']};
        --btn-secondary-hover-bg: {p['btn_secondary_hover_bg']};
        --btn-secondary-hover-border: {p['btn_secondary_hover_border']};
        --btn-secondary-hover-text: {p['btn_secondary_hover_text']};
        --chat-user-bg: {p['chat_user_bg']};
        --chat-user-border: {p['chat_user_border']};
        --chat-assistant-bg: {p['chat_assistant_bg']};
        --chat-assistant-border: {p['chat_assistant_border']};
        --chat-input-bg: {p['chat_input_bg']};
        --chat-input-border: {p['chat_input_border']};
        --chat-input-shadow: {p['chat_input_shadow']};
        --dock-bg: {p['dock_bg']};
        --dock-border: {p['dock_border']};
        --dock-text: {p['dock_text']};
        --popover-bg: {p['popover_bg']};
        --option-text: {p['option_text']};
        --option-hover-bg: {p['option_hover_bg']};
        --option-hover-text: {p['option_hover_text']};
        --tab-active-color: {p['tab_active_color']};
        --thinking-bg: {p['thinking_bg']};
        --thinking-border: {p['thinking_border']};
        --thinking-text: {p['thinking_text']};
        --winxp-bg: {p['winxp_bg']};
        --winxp-border: {p['winxp_border']};
        --winxp-title: {p['winxp_title']};
        --winxp-track-bg: {p['winxp_track_bg']};
        --winxp-gap: {p['winxp_gap']};
        --winxp-pct: {p['winxp_pct']};
        --winxp-detail: {p['winxp_detail']};
        --role-badge-admin-bg: {p['role_badge_admin_bg']};
        --role-badge-admin-fg: {p['role_badge_admin_fg']};
        --role-badge-user-bg: {p['role_badge_user_bg']};
        --role-badge-user-fg: {p['role_badge_user_fg']};
    }}

    * {{
        font-family: 'Plus Jakarta Sans', system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        -webkit-font-smoothing: antialiased;
        -moz-osx-font-smoothing: grayscale;
    }}

    code, pre, [class*="stCode"], kbd {{
        font-family: 'JetBrains Mono', monospace !important;
    }}

    /* Lock Root Viewport & Prevent Edge/Chrome Overscroll Bounce from Detaching Fixed Docks */
    html, body, #root {{
        overflow: hidden !important;
        height: 100% !important;
        max-height: 100% !important;
        overscroll-behavior: none !important;
    }}

    /* Dynamic App Background & Theme Palette */
    .stApp, [data-testid="stApp"] {{
        position: fixed !important;
        inset: 0 !important;
        overflow: hidden !important;
        overscroll-behavior: none !important;
        background-color: var(--app-bg-color) !important;
        background-image: var(--app-bg-image) !important;
        background-size: cover !important;
        background-position: center center !important;
        background-attachment: scroll !important;
        color: var(--text-body) !important;
        transition: background-color 0.25s ease, color 0.2s ease !important;
    }}

    [data-testid="stHeader"] {{
        background: transparent !important;
        color: var(--text-body) !important;
    }}
    [data-testid="stHeader"] button, [data-testid="stHeader"] svg {{
        color: var(--text-body) !important;
        fill: currentColor;
    }}

    [data-testid="stBottom"], [data-testid="stBottom"] > div {{
        background: var(--bottom-bg) !important;
    }}

    [data-testid="stMain"], [data-testid="stAppScrollToBottomContainer"], [data-testid="stSidebarContent"] {{
        overscroll-behavior: contain !important;
    }}

    .main .block-container {{
        padding-top: 1.25rem;
        padding-bottom: 2.5rem;
        max-width: 1280px;
    }}

    /* Headings & Text Color Overrides for Contrast Across Both Modes */
    h1, h2, h3, h4, h5, h6 {{
        color: var(--text-headline) !important;
        font-weight: 700 !important;
        letter-spacing: -0.015em;
    }}
    .stMarkdown p, .stMarkdown li {{
        color: var(--text-body) !important;
    }}
    .stMarkdown code {{
        background: var(--surface-code) !important;
        color: var(--text-code) !important;
        border: 1px solid var(--border-subtle) !important;
        border-radius: 0.35rem;
        padding: 0.1rem 0.35rem;
    }}
    [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p, .stCaptionContainer {{
        color: var(--text-muted) !important;
    }}
    [data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] p, [data-testid="stCheckbox"] label span {{
        color: var(--text-body) !important;
    }}

    /* Sidebar Styling */
    [data-testid="stSidebar"] {{
        background: var(--sidebar-bg) !important;
        backdrop-filter: blur(8px) !important;
        -webkit-backdrop-filter: blur(8px) !important;
        border-right: 1px solid var(--sidebar-border) !important;
        box-shadow: var(--sidebar-shadow) !important;
    }}

    [data-testid="stSidebar"] > div:first-child {{
        padding-top: 1.25rem;
        padding-left: 1rem;
        padding-right: 1rem;
    }}

    [data-testid="stSidebar"] hr {{
        margin: 0.85rem 0;
        border-color: var(--border-subtle) !important;
    }}

    /* Navigation Radio Pills in Sidebar */
    [data-testid="stSidebar"] div[data-testid="stRadio"] > div[role="radiogroup"] {{
        background: var(--sidebar-radio-bg) !important;
        padding: 0.35rem;
        border-radius: 0.85rem;
        gap: 0.3rem;
        border: 1px solid var(--border-glass) !important;
    }}

    [data-testid="stSidebar"] div[data-testid="stRadio"] label {{
        border-radius: 0.65rem;
        padding: 0.55rem 0.95rem !important;
        font-weight: 600;
        font-size: 0.88rem;
        color: var(--sidebar-radio-text) !important;
        transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
        cursor: pointer;
        border: 1px solid transparent;
        background: transparent;
    }}

    [data-testid="stSidebar"] div[data-testid="stRadio"] label:hover {{
        color: var(--text-headline) !important;
        background: var(--sidebar-radio-hover-bg) !important;
        border-color: var(--border-glass) !important;
    }}

    [data-testid="stSidebar"] div[data-testid="stRadio"] label[data-checked="true"],
    [data-testid="stSidebar"] div[data-testid="stRadio"] input:checked + div {{
        color: var(--sidebar-radio-active-text) !important;
        font-weight: 700;
        background: var(--sidebar-radio-active-bg) !important;
        border: 1px solid var(--sidebar-radio-active-border) !important;
        box-shadow: var(--sidebar-radio-active-shadow) !important;
    }}

    /* Theme Switcher & Segmented Control */
    [data-testid="stSegmentedControl"] {{
        background: var(--sidebar-radio-bg) !important;
        border: 1px solid var(--border-glass) !important;
        border-radius: 0.7rem !important;
        padding: 2px !important;
    }}
    [data-testid="stSegmentedControl"] button {{
        color: var(--text-muted) !important;
        border-radius: 0.55rem !important;
        font-size: 0.76rem !important;
        font-weight: 600 !important;
    }}
    [data-testid="stSegmentedControl"] button[aria-checked="true"],
    [data-testid="stSegmentedControl"] button[aria-pressed="true"] {{
        background: var(--surface-card) !important;
        color: var(--text-headline) !important;
        border: 1px solid var(--border-glass) !important;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.12) !important;
    }}

    /* Scrollbars */
    ::-webkit-scrollbar {{
        width: 6px;
        height: 6px;
    }}
    ::-webkit-scrollbar-track {{
        background: var(--scrollbar-track);
    }}
    ::-webkit-scrollbar-thumb {{
        background: var(--scrollbar-thumb);
        border-radius: 9999px;
    }}
    ::-webkit-scrollbar-thumb:hover {{
        background: var(--scrollbar-hover);
    }}

    /* Top Brand Bar */
    .brand-container {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 0.75rem;
        padding: 0.95rem 1.45rem;
        background: var(--surface-glass) !important;
        border: 1px solid var(--border-glass) !important;
        border-radius: 1.15rem;
        margin-bottom: 1.25rem;
        box-shadow: var(--card-shadow) !important;
    }}
    .brand-title {{
        font-size: 1.15rem;
        font-weight: 800;
        color: var(--text-headline);
        letter-spacing: -0.015em;
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 0.55rem;
    }}
    .brand-pill {{
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
        padding: 0.28rem 0.75rem;
        font-size: 0.74rem;
        font-weight: 700;
        border-radius: 9999px;
        line-height: 1.2;
        letter-spacing: 0.02em;
        white-space: nowrap;
        flex-shrink: 0;
    }}
    .pill-success {{
        background: var(--pill-success-bg) !important;
        color: var(--pill-success-fg) !important;
        border: 1px solid var(--pill-success-bd) !important;
    }}
    .pill-indigo, .pill-primary {{
        background: var(--pill-indigo-bg) !important;
        color: var(--pill-indigo-fg) !important;
        border: 1px solid var(--pill-indigo-bd) !important;
    }}
    .pill-warning {{
        background: var(--pill-warning-bg) !important;
        color: var(--pill-warning-fg) !important;
        border: 1px solid var(--pill-warning-bd) !important;
    }}
    .pill-neutral {{
        background: var(--pill-neutral-bg) !important;
        color: var(--pill-neutral-fg) !important;
        border: 1px solid var(--pill-neutral-bd) !important;
    }}

    /* Shared Adaptive Surface & Typography Utilities for HTML Cards */
    .lenai-card {{
        background: var(--surface-card);
        border: 1px solid var(--border-glass);
        border-radius: 12px;
        box-shadow: var(--card-shadow);
    }}
    .lenai-subcard {{
        background: var(--surface-soft);
        border: 1px solid var(--border-subtle);
        border-radius: 10px;
    }}
    .lenai-title {{
        color: var(--text-headline);
    }}
    .lenai-body {{
        color: var(--text-body);
    }}
    .lenai-muted {{
        color: var(--text-muted);
    }}
    .lenai-code-badge {{
        color: var(--text-code);
        background: var(--surface-code);
        border: 1px solid var(--border-subtle);
        padding: 2px 6px;
        border-radius: 4px;
    }}
    .lenai-brand-grad {{
        background: var(--brand-title-gradient);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }}

    /* Cards & Containers */
    .stCard, .workbench-card {{
        background: var(--surface-card) !important;
        border: 1px solid var(--border-glass) !important;
        border-radius: 1rem;
        padding: 1.35rem;
        box-shadow: var(--card-shadow) !important;
        margin-bottom: 1rem;
        transition: border-color 0.15s ease, transform 0.15s ease;
    }}
    .workbench-card:hover {{
        border-color: var(--border-focus) !important;
        transform: translateY(-1.5px);
    }}

    /* Primary & Secondary Action Buttons */
    button[kind="primary"] {{
        background: var(--btn-primary-bg) !important;
        border: none !important;
        color: #ffffff !important;
        font-weight: 700 !important;
        border-radius: 0.75rem !important;
        padding: 0.55rem 1.25rem !important;
        box-shadow: var(--btn-primary-shadow) !important;
        transition: transform 0.15s ease, box-shadow 0.15s ease !important;
        letter-spacing: 0.01em;
    }}
    button[kind="primary"]:hover {{
        transform: translateY(-1.5px);
    }}
    button[kind="primary"]:active {{
        transform: translateY(0);
    }}

    button[kind="secondary"] {{
        border-radius: 0.75rem !important;
        border: 1px solid var(--btn-secondary-border) !important;
        background: var(--btn-secondary-bg) !important;
        color: var(--btn-secondary-text) !important;
        font-weight: 600 !important;
        transition: border-color 0.15s ease, color 0.15s ease, transform 0.15s ease !important;
    }}
    button[kind="secondary"]:hover {{
        border-color: var(--btn-secondary-hover-border) !important;
        background: var(--btn-secondary-hover-bg) !important;
        color: var(--btn-secondary-hover-text) !important;
        transform: translateY(-1.5px);
    }}

    /* Starter Prompt Cards */
    .starter-btn {{
        text-align: left;
        width: 100%;
        border-radius: 1rem !important;
        border: 1px solid var(--border-glass) !important;
        background: var(--surface-card) !important;
        padding: 1.1rem 1.3rem !important;
        transition: border-color 0.15s ease, transform 0.15s ease !important;
        box-shadow: var(--card-shadow) !important;
        color: var(--text-body) !important;
    }}
    .starter-btn:hover {{
        border-color: var(--border-focus) !important;
        background: var(--surface-elevated) !important;
        transform: translateY(-2px);
    }}

    /* Chat Messages */
    [data-testid="stChatMessage"] {{
        border-radius: 1.15rem;
        padding: 1.25rem 1.55rem;
        margin-bottom: 1.1rem;
        line-height: 1.65;
        contain: layout style;
        transition: border-color 0.15s ease;
        color: var(--text-body) !important;
    }}
    [data-testid="stChatMessage"]:hover {{
        box-shadow: var(--card-shadow);
    }}

    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {{
        background: var(--chat-user-bg) !important;
        border: 1px solid var(--chat-user-border) !important;
        border-left: 4.5px solid #6366f1 !important;
        color: var(--text-headline) !important;
    }}
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) {{
        background: var(--chat-assistant-bg) !important;
        border: 1px solid var(--chat-assistant-border) !important;
        border-left: 4.5px solid #0284c7 !important;
        color: var(--text-body) !important;
    }}

    /* Chat Input Bar */
    [data-testid="stChatInput"] {{
        border-radius: 1.5rem !important;
        border: 1.5px solid var(--chat-input-border) !important;
        background: var(--chat-input-bg) !important;
        backdrop-filter: blur(8px) !important;
        -webkit-backdrop-filter: blur(8px) !important;
        box-shadow: var(--chat-input-shadow) !important;
        transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
    }}
    [data-testid="stChatInput"]:hover,
    [data-testid="stChatInput"]:focus-within {{
        border-color: var(--border-focus) !important;
    }}
    [data-testid="stChatInput"] textarea {{
        color: var(--text-headline) !important;
        padding-right: 215px !important;
    }}
    [data-testid="stChatInput"] textarea::placeholder {{
        color: var(--text-muted) !important;
        opacity: 1 !important;
    }}
    [data-testid="stChatInput"] button[data-testid="stChatInputSubmitButton"] {{
        background: var(--btn-primary-bg) !important;
        color: #ffffff !important;
        border-radius: 50% !important;
        border: none !important;
    }}

    /* Bottom Chat Model Selector Dock */
    .st-key-chat_model_dock {{
        position: fixed !important;
        right: auto !important;
        bottom: auto !important;
        z-index: 9999 !important;
        width: 165px !important;
        height: 32px !important;
        margin: 0 !important;
        padding: 0 !important;
        visibility: hidden;
        opacity: 0;
        pointer-events: none;
        transition: opacity 0.12s ease;
    }}
    .st-key-chat_model_dock.dock-aligned {{
        visibility: visible !important;
        opacity: 1 !important;
        pointer-events: auto !important;
    }}
    .st-key-chat_model_dock div[data-testid="stSelectbox"] {{
        margin: 0 !important;
        padding: 0 !important;
        width: 165px !important;
        min-width: 120px !important;
        max-width: 165px !important;
        height: 32px !important;
    }}
    .st-key-chat_model_dock div[data-testid="stSelectbox"] div[data-baseweb="select"] {{
        border-radius: 9999px !important;
        border: 1.5px solid var(--dock-border) !important;
        background: var(--dock-bg) !important;
        font-weight: 700 !important;
        font-size: 0.78rem !important;
        color: var(--dock-text) !important;
        height: 30px !important;
        min-height: 30px !important;
        transition: all 0.2s ease !important;
        padding: 0 6px !important;
    }}
    .st-key-chat_model_dock div[data-testid="stSelectbox"] div[data-baseweb="select"]:hover {{
        border-color: var(--border-focus) !important;
        background: var(--surface-elevated) !important;
    }}
    .st-key-chat_model_dock div[data-testid="stSelectbox"] div[data-baseweb="select"] > div {{
        padding-top: 0 !important;
        padding-bottom: 0 !important;
        min-height: 28px !important;
        height: 28px !important;
    }}

    /* Dropdown Menus, Popovers & Selectboxes */
    div[data-baseweb="select"] {{
        background: var(--surface-soft) !important;
        border: 1px solid var(--border-glass) !important;
        border-radius: 0.75rem !important;
        color: var(--text-headline) !important;
    }}
    div[data-baseweb="select"] span, div[data-baseweb="select"] div {{
        color: var(--text-body) !important;
    }}
    div[data-baseweb="popover"], div[data-baseweb="menu"], [data-testid="stPopoverBody"] {{
        background: var(--popover-bg) !important;
        border: 1px solid var(--border-glass) !important;
        box-shadow: var(--card-shadow) !important;
        border-radius: 0.85rem !important;
        color: var(--text-body) !important;
    }}
    [data-testid="stPopoverBody"] [data-testid="stHorizontalBlock"] {{
        gap: 0.35rem !important;
        align-items: center !important;
    }}
    [data-testid="stPopoverBody"] [data-testid="stHorizontalBlock"] button {{
        padding: 0.35rem 0.4rem !important;
        min-height: 2.25rem !important;
    }}
    li[role="option"] {{
        color: var(--option-text) !important;
        font-weight: 500 !important;
    }}
    li[role="option"]:hover, li[aria-selected="true"] {{
        background: var(--option-hover-bg) !important;
        color: var(--option-hover-text) !important;
        font-weight: 700 !important;
    }}

    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {{
        gap: 1.25rem;
        border-bottom: 1.5px solid var(--border-subtle) !important;
        padding-bottom: 0.35rem;
    }}
    .stTabs [data-baseweb="tab"] {{
        font-weight: 600;
        font-size: 0.92rem;
        color: var(--text-muted) !important;
        padding: 0.6rem 0.65rem;
        border: none !important;
        background: transparent !important;
        transition: all 0.2s ease;
        border-radius: 0.5rem;
    }}
    .stTabs [data-baseweb="tab"]:hover {{
        color: var(--tab-active-color) !important;
        background: var(--sidebar-radio-hover-bg) !important;
    }}
    .stTabs [aria-selected="true"] {{
        color: var(--tab-active-color) !important;
        border-bottom: 2.5px solid var(--tab-active-color) !important;
        background: transparent !important;
    }}

    /* Expanders & Accordions */
    [data-testid="stExpander"] {{
        background: var(--surface-card) !important;
        border: 1px solid var(--border-glass) !important;
        border-radius: 0.95rem !important;
        margin-bottom: 0.85rem !important;
        box-shadow: var(--card-shadow) !important;
    }}
    [data-testid="stExpander"] summary, [data-testid="stExpander"] summary p {{
        color: var(--text-body) !important;
        font-weight: 600 !important;
    }}
    [data-testid="stExpander"]:hover {{
        border-color: var(--border-focus) !important;
    }}

    /* Alerts & Forms */
    [data-testid="stAlert"] p, [data-testid="stAlert"] span {{
        color: var(--text-body) !important;
    }}
    [data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea {{
        background: var(--surface-soft) !important;
        border: 1px solid var(--border-glass) !important;
        color: var(--text-headline) !important;
        border-radius: 0.75rem !important;
    }}
    [data-testid="stTextInput"] input::placeholder, [data-testid="stTextArea"] textarea::placeholder {{
        color: var(--text-muted) !important;
        opacity: 1 !important;
    }}
    [data-testid="stTextInput"] input:focus, [data-testid="stTextArea"] textarea:focus {{
        border-color: var(--border-focus) !important;
    }}

    /* Animations */
    @keyframes quantumPulse {{
        0%, 100% {{
            box-shadow: 0 0 25px rgba(239, 68, 68, 0.38), 0 0 46px rgba(99, 102, 241, 0.24);
            transform: scale(1);
        }}
        50% {{
            box-shadow: 0 0 40px rgba(239, 68, 68, 0.56), 0 0 68px rgba(99, 102, 241, 0.36);
            transform: scale(1.03);
        }}
    }}
    @keyframes orbSpin {{
        from {{ transform: rotate(0deg); }}
        to {{ transform: rotate(360deg); }}
    }}

    /* Thinking & Analysing Animation */
    .ai-thinking-box {{
        display: inline-flex;
        align-items: center;
        gap: 0.65rem;
        padding: 0.45rem 1.05rem;
        border-radius: 9999px;
        background: var(--thinking-bg);
        border: 1px solid var(--thinking-border);
        color: var(--thinking-text);
        font-size: 0.85rem;
        font-weight: 500;
        margin: 0.25rem 0;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08);
        animation: subtlePulse 2.4s infinite ease-in-out;
    }}

    .ai-thinking-dots {{
        display: inline-flex;
        align-items: center;
        gap: 0.3rem;
    }}

    .ai-thinking-dot {{
        width: 7px;
        height: 7px;
        background-color: #6366f1;
        border-radius: 50%;
        display: inline-block;
        animation: aiBounce 1.4s infinite ease-in-out both;
    }}

    .ai-thinking-dot:nth-child(1) {{
        animation-delay: -0.32s;
    }}

    .ai-thinking-dot:nth-child(2) {{
        animation-delay: -0.16s;
    }}

    @keyframes aiBounce {{
        0%, 80%, 100% {{
            transform: scale(0.35);
            opacity: 0.3;
        }}
        40% {{
            transform: scale(1.15);
            opacity: 1;
            background-color: #4f46e5;
        }}
    }}

    .ai-analysing-shimmer {{
        display: inline-flex;
        align-items: center;
        background: linear-gradient(90deg, #4f46e5 0%, #06b6d4 50%, #4f46e5 100%);
        background-size: 200% auto;
        color: transparent;
        -webkit-background-clip: text;
        background-clip: text;
        font-weight: 600;
        animation: aiShimmer 2.2s linear infinite;
    }}

    .ai-processing-text {{
        color: #4f46e5;
        font-weight: 600;
        letter-spacing: -0.01em;
    }}

    @keyframes aiShimmer {{
        to {{
            background-position: 200% center;
        }}
    }}

    @keyframes subtlePulse {{
        0%, 100% {{
            box-shadow: 0 0 0 0 rgba(99, 102, 241, 0.22);
            border-color: var(--thinking-border);
        }}
        50% {{
            box-shadow: 0 0 0 6px rgba(99, 102, 241, 0);
            border-color: var(--border-glass);
        }}
    }}

    /* Windows XP Classic Marquee Animation */
    @keyframes winxp-marq {{
        0% {{ background-position: 0 0; }}
        100% {{ background-position: 100px 0; }}
    }}
</style>
"""


def render_thinking_badge(phase: str = "thinking", details: str = "") -> str:
    """Renders animated thinking/processing/analysing status badge."""
    if phase == "analysing":
        text = details or "Analysing prompt & context..."
        return f'<div class="ai-thinking-box"><span class="ai-thinking-dots"><span class="ai-thinking-dot"></span><span class="ai-thinking-dot"></span><span class="ai-thinking-dot"></span></span><span class="ai-analysing-shimmer">{text}</span></div>'
    elif phase == "processing":
        text = details or "Processing workspace data..."
        return f'<div class="ai-thinking-box"><span class="ai-thinking-dots"><span class="ai-thinking-dot"></span><span class="ai-thinking-dot"></span><span class="ai-thinking-dot"></span></span><span class="ai-processing-text">{text}</span></div>'
    else:
        text = details or "Thinking..."
        return f'<div class="ai-thinking-box"><span class="ai-thinking-dots"><span class="ai-thinking-dot"></span><span class="ai-thinking-dot"></span><span class="ai-thinking-dot"></span></span><span>{text}</span></div>'


def render_winxp_progress_bar(
    percent: float = 0.0,
    status: str = "downloading",
    detail: str = "",
    is_indeterminate: bool = False
) -> str:
    """
    Renders an authentic Windows XP style segmented green progress bar.
    Displays:
    - Status: Downloading... (with animated or filled green blocks)
    - Status: Complete (Green Tick)
    """
    clamped_pct = max(0.0, min(100.0, float(percent or 0.0)))
    is_stopped = status.lower() in ["stopped", "paused", "cancelled"]
    is_complete = not is_stopped and (status.lower() == "complete" or clamped_pct >= 100.0)

    # Status header
    if is_complete:
        status_html = (
            '<div style="display:flex;align-items:center;gap:7px;">'
            '<span style="font-weight:700;color:var(--winxp-title, #1e293b);font-size:0.9rem;">Status:</span>'
            '<span style="font-weight:800;color:#10b981;font-size:0.92rem;">Complete</span>'
            '<span style="display:inline-flex;align-items:center;justify-content:center;width:20px;height:20px;background:#10b981;color:white;border-radius:50%;font-size:12px;font-weight:900;box-shadow:0 1px 3px rgba(16,185,129,0.4);">✔</span>'
            '</div>'
        )
        pct_label = '<span style="font-family:monospace;font-weight:800;color:#10b981;font-size:0.85rem;">100.0%</span>'
    elif is_stopped:
        status_html = (
            '<div style="display:flex;align-items:center;gap:6px;">'
            '<span style="font-weight:700;color:var(--winxp-title, #1e293b);font-size:0.9rem;">Status:</span>'
            '<span style="font-weight:700;color:#d97706;font-size:0.92rem;">Stopped</span>'
            '<span style="display:inline-flex;align-items:center;justify-content:center;width:18px;height:18px;background:#f59e0b;color:white;border-radius:50%;font-size:10px;font-weight:900;">⏹</span>'
            '</div>'
        )
        pct_label = f'<span style="font-family:monospace;font-weight:700;color:#d97706;font-size:0.85rem;">{clamped_pct:.1f}%</span>'
    else:
        status_html = (
            '<div style="display:flex;align-items:center;gap:6px;">'
            '<span style="font-weight:700;color:var(--winxp-title, #1e293b);font-size:0.9rem;">Status:</span>'
            '<span style="font-weight:700;color:#0284c7;font-size:0.92rem;">Downloading...</span>'
            '</div>'
        )
        pct_label = f'<span style="font-family:monospace;font-weight:700;color:var(--winxp-pct, #334155);font-size:0.85rem;">{clamped_pct:.1f}%</span>'

    if is_stopped:
        fill_div = (
            f'<div style="width:{clamped_pct:.1f}%;height:100%;'
            f'background:repeating-linear-gradient(to right, #f59e0b 0px, #f59e0b 8px, var(--winxp-gap, #ffffff) 8px, var(--winxp-gap, #ffffff) 10px);'
            f'box-shadow:inset 0 2px 2px rgba(255,255,255,0.65), inset 0 -2px 2px rgba(120,60,0,0.45);'
            f'border-radius:1px;"></div>'
        )
    elif is_indeterminate and not is_complete:
        fill_div = (
            '<div style="width:100%;height:100%;'
            'background:repeating-linear-gradient(to right, #43be1a 0px, #43be1a 8px, var(--winxp-gap, #ffffff) 8px, var(--winxp-gap, #ffffff) 10px);'
            'box-shadow:inset 0 2px 2px rgba(255,255,255,0.65), inset 0 -2px 2px rgba(0,60,0,0.45);'
            'animation:winxp-marq 1.6s infinite linear;"></div>'
        )
    else:
        fill_div = (
            f'<div style="width:{clamped_pct:.1f}%;height:100%;'
            f'background:repeating-linear-gradient(to right, #43be1a 0px, #43be1a 8px, var(--winxp-gap, #ffffff) 8px, var(--winxp-gap, #ffffff) 10px);'
            f'box-shadow:inset 0 2px 2px rgba(255,255,255,0.65), inset 0 -2px 2px rgba(0,60,0,0.45);'
            f'border-radius:1px;transition:width 0.25s ease-out;"></div>'
        )

    detail_html = ""
    if detail:
        safe_detail = html.escape(str(detail))
        detail_html = f'<div style="font-size:0.75rem;color:var(--winxp-detail, #64748b);margin-top:5px;font-family:monospace;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">{safe_detail}</div>'

    html_code = (
        f'<div style="background:var(--winxp-bg, #f8fafc);border:1px solid var(--winxp-border, #cbd5e1);border-radius:6px;padding:10px 12px;margin:8px 0;box-shadow:0 1px 2px rgba(0,0,0,0.04);">'
        f'<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;">'
        f'{status_html}'
        f'{pct_label}'
        f'</div>'
        f'<div style="width:100%;height:22px;background:var(--winxp-track-bg, #ffffff);border:2px solid #7f9db9;border-radius:3px;box-shadow:inset 1px 1px 2px rgba(0,0,0,0.3);padding:2px;box-sizing:border-box;overflow:hidden;">'
        f'{fill_div}'
        f'</div>'
        f'{detail_html}'
        f'</div>'
    )
    return html_code
