"""Soft Structuralism motion, Double-Bezel depth, and fluid micro-interactions."""

import streamlit as st

MOTION_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

:root {
    --mm-canvas: #F7F8FC;
    --mm-sidebar: #1C1740;
    --mm-sidebar-active: #5B4BC4;
    --mm-surface: #FFFFFF;
    --mm-lavender-soft: #EEF0FF;
    --mm-lavender-pill: #F1EEFF;
    --mm-indigo-deep: #251F5C;
    --mm-indigo-metric: #6D5BD0;
    --mm-blue-accent: #4F7DF3;
    --mm-text-primary: #1E1B4B;
    --mm-text-secondary: #475569;
    --mm-text-muted: #64748B;
    --mm-border-hairline: rgba(109, 91, 208, 0.13);
    --mm-shadow-soft: 0 12px 34px -12px rgba(28, 23, 64, 0.10), 0 2px 6px rgba(28, 23, 64, 0.04);
    --mm-ease: cubic-bezier(0.32, 0.72, 0, 1);
}

.stApp {
    background:
        radial-gradient(880px 360px at 85% -8%, rgba(109, 91, 208, 0.07), transparent 60%),
        radial-gradient(720px 320px at 22% 0%, rgba(79, 125, 243, 0.05), transparent 55%),
        var(--mm-canvas);
    color: var(--mm-text-primary);
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}

.block-container {
    padding-top: 1.2rem;
    padding-bottom: 2.5rem;
    max-width: 1320px;
}

/* Deep Indigo Left Workspace Sidebar */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #1E1947 0%, #171336 100%) !important;
    border-right: 1px solid rgba(255, 255, 255, 0.07);
}
section[data-testid="stSidebar"] * {
    color: #E2E8F0;
}
section[data-testid="stSidebar"] .stButton > button {
    justify-content: flex-start;
    text-align: left;
    background: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
    color: #CBD5E1;
    font-weight: 500;
    padding: 0.58rem 0.9rem;
    transition: transform 0.25s var(--mm-ease), background-color 0.25s var(--mm-ease), color 0.2s ease !important;
}
section[data-testid="stSidebar"] .stButton > button:hover {
    background: rgba(255, 255, 255, 0.08);
    color: #FFFFFF;
    transform: translateX(3px);
}
section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
    background: linear-gradient(90deg, #6354CC 0%, #5242BA 100%) !important;
    color: #FFFFFF !important;
    border: 1px solid rgba(255, 255, 255, 0.14) !important;
    box-shadow: 0 8px 20px -6px rgba(91, 75, 196, 0.65);
}

/* Top Platform Header */
.mm-topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.35rem 0 1.05rem 0;
    margin-bottom: 1.25rem;
    border-bottom: 1px solid rgba(30, 27, 75, 0.08);
}
.mm-topbar-title {
    font-size: 0.98rem;
    font-weight: 700;
    color: #1E293B;
    letter-spacing: -0.01em;
}

/* Disable Streamlit's stale-element opacity dimming during live fragment refreshes (stops 2s blinking) */
[data-stale="true"],
.element-container[data-stale="true"],
[data-testid="stVerticalBlock"] [data-stale="true"] {
    opacity: 1 !important;
    transition: none !important;
}
[data-testid="stStatusWidget"] {
    visibility: hidden;
}

/* Page Headings */
.mm-page-h1 {
    font-size: 2rem;
    font-weight: 800;
    letter-spacing: -0.03em;
    color: var(--mm-indigo-deep);
    margin: 0 0 0.25rem 0;
    line-height: 1.18;
}
.mm-page-sub {
    font-size: 0.95rem;
    color: var(--mm-text-muted);
    margin: 0 0 1.35rem 0;
}

/* Double-Bezel Card Shell */
.mm-bezel {
    background: rgba(109, 91, 208, 0.045);
    border: 1px solid rgba(109, 91, 208, 0.11);
    border-radius: 18px;
    padding: 5px;
    margin-bottom: 1.1rem;
    transition: transform 0.35s var(--mm-ease), box-shadow 0.35s var(--mm-ease);
}
.mm-bezel:hover {
    transform: translateY(-2px);
}
.mm-card-core {
    background: var(--mm-surface);
    border-radius: 13px;
    padding: 1.25rem 1.4rem;
    box-shadow: var(--mm-shadow-soft);
    border: 1px solid rgba(255, 255, 255, 0.9);
}

/* Stat Cards Grid */
.mm-stat-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 1rem;
    margin-bottom: 1.25rem;
}
.mm-stat-grid--3 {
    grid-template-columns: repeat(3, minmax(0, 1fr));
}
@media (max-width: 960px) {
    .mm-stat-grid, .mm-stat-grid--3 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 560px) {
    .mm-stat-grid, .mm-stat-grid--3 { grid-template-columns: 1fr; }
}
.mm-stat-bezel {
    background: rgba(109, 91, 208, 0.04);
    border: 1px solid rgba(109, 91, 208, 0.11);
    border-radius: 16px;
    padding: 4px;
    transition: transform 0.35s var(--mm-ease), box-shadow 0.35s var(--mm-ease);
}
.mm-stat-bezel:hover {
    transform: translateY(-3px);
}
.mm-stat-core {
    background: #FFFFFF;
    border-radius: 12px;
    padding: 1.15rem 1.3rem;
    box-shadow: var(--mm-shadow-soft);
}
.mm-stat-label {
    font-size: 0.9rem;
    font-weight: 700;
    color: #1E293B;
    margin-bottom: 0.6rem;
}
.mm-stat-val {
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-variant-numeric: tabular-nums;
    font-size: 2rem;
    font-weight: 800;
    color: var(--mm-indigo-metric);
    line-height: 1.05;
}

/* How MeetMind Works Step Pills */
.mm-steps-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.65rem;
    margin: 0.85rem 0 0.25rem 0;
}
.mm-step-pill {
    background: var(--mm-lavender-pill);
    color: #5B4BC4;
    border: 1px solid rgba(109, 91, 208, 0.16);
    border-radius: 9px;
    padding: 0.55rem 0.95rem;
    font-size: 0.84rem;
    font-weight: 700;
    transition: transform 0.25s var(--mm-ease), background-color 0.25s ease;
}
.mm-step-pill:hover {
    transform: translateY(-2px);
    background: #E5E0FF;
}

/* Primary Gradient CTA Buttons */
div.stButton > button[kind="primary"],
div.stFormSubmitButton > button[kind="primary"] {
    background: linear-gradient(90deg, #6E4CF2 0%, #4E7DF3 100%) !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
    box-shadow: 0 10px 22px -8px rgba(91, 75, 196, 0.55) !important;
    transition: transform 0.28s var(--mm-ease), box-shadow 0.28s var(--mm-ease) !important;
}
div.stButton > button[kind="primary"]:hover,
div.stFormSubmitButton > button[kind="primary"]:hover {
    transform: translateY(-2px);
    box-shadow: 0 14px 28px -8px rgba(78, 125, 243, 0.65) !important;
}
div.stButton > button:active,
div.stFormSubmitButton > button:active {
    transform: scale(0.98) !important;
}

/* Light-Mode Transcript & Action Cards */
.ma-transcript-feed { display: flex; flex-direction: column; gap: 0.6rem; }
.ma-utterance {
    background: #FFFFFF;
    border: 1px solid rgba(109, 91, 208, 0.14);
    border-left: 3px solid var(--utt-accent, #6D5BD0);
    border-radius: 11px;
    padding: 0.8rem 0.95rem;
    box-shadow: 0 4px 14px -6px rgba(28, 23, 64, 0.08);
    transition: transform 0.25s var(--mm-ease), border-color 0.2s ease;
}
.ma-utterance:hover {
    transform: translateY(-2px);
    border-color: var(--utt-accent, #6D5BD0);
}
.ma-utterance-meta {
    display: flex; align-items: center; justify-content: space-between;
    gap: 0.5rem; margin-bottom: 0.35rem;
}
.ma-meta-left { display: inline-flex; align-items: center; gap: 0.45rem; flex-wrap: wrap; }
.ma-speaker {
    display: inline-flex; align-items: center; gap: 0.4rem;
    font-size: 0.76rem; font-weight: 700;
    padding: 0.16rem 0.55rem 0.16rem 0.24rem; border-radius: 999px; border: 1px solid transparent;
}
.ma-avatar {
    display: inline-flex; align-items: center; justify-content: center;
    width: 19px; height: 19px; border-radius: 999px; font-size: 0.65rem; font-weight: 700; color: #FFFFFF;
}
.ma-speaker-anon {
    color: #334155; background: #F1F5F9; border-color: #E2E8F0; padding-left: 0.55rem;
}
.ma-lang-pill {
    font-family: 'JetBrains Mono', monospace; font-size: 0.67rem; font-weight: 600;
    padding: 0.12rem 0.46rem; border-radius: 6px;
    background: #F1EEFF; border: 1px solid rgba(109, 91, 208, 0.25); color: #5B4BC4;
}
.ma-ts { font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; color: #64748B; }
.ma-utterance-body { font-size: 0.92rem; line-height: 1.55; color: #1E293B; }
.ma-tr-box {
    margin-top: 0.45rem; padding: 0.45rem 0.7rem; border-radius: 8px;
    background: #F5F7FF; border: 1px solid rgba(79, 125, 243, 0.20);
    font-size: 0.87rem; line-height: 1.48; color: #1E3A8A;
    display: flex; align-items: baseline; gap: 0.45rem; flex-wrap: wrap;
}
.ma-tr-label {
    font-family: 'JetBrains Mono', monospace; font-size: 0.65rem; font-weight: 700;
    text-transform: uppercase; padding: 0.08rem 0.38rem; border-radius: 5px;
    background: #DBEAFE; color: #1D4ED8;
}
.ma-mark { background: #FDE68A; color: #1E1B4B; padding: 0.04rem 0.22rem; border-radius: 4px; }

/* Action Cards */
.ma-action-list { display: flex; flex-direction: column; gap: 0.6rem; }
.ma-action-card {
    background: #FFFFFF;
    border: 1px solid rgba(109, 91, 208, 0.14);
    border-left: 3px solid var(--card-accent, #6D5BD0);
    border-radius: 11px;
    padding: 0.8rem 0.95rem;
    box-shadow: 0 4px 14px -6px rgba(28, 23, 64, 0.08);
    transition: transform 0.25s var(--mm-ease), border-color 0.2s ease;
}
.ma-action-card:hover { transform: translateY(-2px); border-color: var(--card-accent, #6D5BD0); }
.ma-action-top { display: flex; align-items: center; gap: 0.48rem; flex-wrap: wrap; margin-bottom: 0.35rem; }
.ma-prio-pill {
    font-family: 'JetBrains Mono', monospace; font-size: 0.67rem; font-weight: 700;
    letter-spacing: 0.04em; padding: 0.14rem 0.52rem; border-radius: 999px; border: 1px solid transparent;
}
.ma-owner-chip {
    display: inline-flex; align-items: center; gap: 0.35rem; font-size: 0.76rem; font-weight: 600;
    color: #312E81; background: #EEF2FF; border: 1px solid #C7D2FE;
    padding: 0.12rem 0.52rem 0.12rem 0.2rem; border-radius: 999px;
}
.ma-owner-dot {
    display: inline-flex; align-items: center; justify-content: center;
    width: 18px; height: 18px; border-radius: 999px;
    background: linear-gradient(135deg, #6D5BD0, #4F7DF3); color: #FFFFFF; font-size: 0.62rem; font-weight: 700;
}
.ma-action-top .ma-ts { margin-left: auto; }
.ma-action-task { font-size: 0.93rem; font-weight: 500; line-height: 1.48; color: #1E293B; }

.ma-empty {
    background: #FFFFFF;
    border: 1px dashed rgba(109, 91, 208, 0.28);
    border-radius: 12px;
    padding: 1.05rem 1.2rem;
}
.ma-empty-title { font-weight: 700; font-size: 0.92rem; color: #1E1B4B; margin-bottom: 0.2rem; }
.ma-empty-sub { font-size: 0.84rem; color: #64748B; }

/* Fact & Reminder Cards */
.ma-list { display: flex; flex-direction: column; gap: 0.5rem; }
.ma-list-item {
    background: #FFFFFF; border: 1px solid rgba(109, 91, 208, 0.12);
    border-radius: 10px; padding: 0.68rem 0.9rem; font-size: 0.89rem; color: #1E293B;
    box-shadow: 0 3px 10px -6px rgba(28, 23, 64, 0.07);
}
.ma-list-item--fact { border-left: 3px solid #4F7DF3; }
.ma-list-item--reminder { border-left: 3px solid #6D5BD0; }
.ma-summary-card {
    background: linear-gradient(135deg, #F5F3FF 0%, #EFF6FF 100%);
    border: 1px solid rgba(109, 91, 208, 0.22);
    border-left: 4px solid #6D5BD0;
    border-radius: 12px; padding: 1rem 1.15rem;
    color: #1E1B4B; font-size: 0.94rem; line-height: 1.6;
}

/* Subtle Static Accent Track (no blinking/sweeping loop) */
.ma-loader-track {
    position: relative; width: 100%; height: 2px; border-radius: 999px;
    background: linear-gradient(90deg, rgba(109, 91, 208, 0.35), rgba(79, 125, 243, 0.45), rgba(109, 91, 208, 0.12));
    overflow: hidden; margin-bottom: 0.75rem;
}
.ma-loader-bar {
    display: none;
}

@media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
        animation: none !important;
        transition: none !important;
    }
}
</style>
"""


def inject_motion_effects() -> None:
    """Inject Soft Structuralism CSS styles and fluid transitions."""
    st.markdown(MOTION_CSS, unsafe_allow_html=True)


def render_smooth_loader() -> None:
    """Render a subtle non-blocking top shimmer indicator."""
    st.markdown(
        '<div class="ma-loader-track" aria-hidden="true"><div class="ma-loader-bar"></div></div>',
        unsafe_allow_html=True,
    )
