"""3D motion, parallax, smooth loader, entrance reveals, and cursor-glow effects."""

import streamlit as st

MOTION_CSS = """
<style>
/* --- Smooth Top Pipeline Loader Bar --- */
.ma-loader-track {
    position: relative;
    width: 100%;
    height: 3px;
    border-radius: 999px;
    background: rgba(139, 92, 246, 0.16);
    overflow: hidden;
    margin-bottom: 0.85rem;
}
.ma-loader-bar {
    position: absolute;
    inset: 0;
    width: 38%;
    border-radius: 999px;
    background: linear-gradient(90deg, transparent, #8B5CF6, #3B82F6, #06B6D4, transparent);
    animation: ma-loader-sweep 2.2s cubic-bezier(0.4, 0, 0.2, 1) infinite;
    will-change: transform;
}
@keyframes ma-loader-sweep {
    0% { transform: translateX(-110%); }
    100% { transform: translateX(310%); }
}

/* --- 3D Perspective Stage & Intros --- */
.ma-3d-stage {
    perspective: 1200px;
    transform-style: preserve-3d;
}

.ma-3d-intro {
    transform-style: preserve-3d;
    animation: ma-intro-3d 0.75s cubic-bezier(0.22, 1, 0.36, 1) both;
    will-change: transform, opacity;
}

@keyframes ma-intro-3d {
    0% {
        opacity: 0;
        transform: perspective(1100px) translate3d(0, 22px, -55px) rotateX(10deg) rotateY(-3deg) scale(0.97);
    }
    100% {
        opacity: 1;
        transform: perspective(1100px) translate3d(0, 0, 0) rotateX(0deg) rotateY(0deg) scale(1);
    }
}

/* 3D Rotating AI Orbital Badge */
.ma-orb-wrap {
    position: relative;
    width: 52px;
    height: 52px;
    perspective: 500px;
    flex-shrink: 0;
}
.ma-orb-core {
    position: absolute;
    inset: 11px;
    border-radius: 999px;
    background: radial-gradient(circle at 32% 32%, #67E8F9, #3B82F6 52%, #7C3AED 100%);
    box-shadow: 0 0 22px rgba(56, 189, 248, 0.55), inset 0 0 10px rgba(255, 255, 255, 0.35);
}
.ma-orb-ring {
    position: absolute;
    inset: 0;
    border-radius: 999px;
    border: 1.5px solid rgba(167, 139, 250, 0.7);
    transform-style: preserve-3d;
    animation: ma-orbit-a 6s linear infinite;
}
.ma-orb-ring--b {
    inset: 4px;
    border-color: rgba(56, 189, 248, 0.75);
    animation: ma-orbit-b 4.5s linear infinite;
}
@keyframes ma-orbit-a {
    0% { transform: rotateX(64deg) rotateY(18deg) rotateZ(0deg); }
    100% { transform: rotateX(64deg) rotateY(18deg) rotateZ(360deg); }
}
@keyframes ma-orbit-b {
    0% { transform: rotateX(-58deg) rotateY(42deg) rotateZ(360deg); }
    100% { transform: rotateX(-58deg) rotateY(42deg) rotateZ(0deg); }
}

/* --- 3D Entrance Reveal & Scroll Depth --- */
.ma-reveal-card {
    transform-style: preserve-3d;
    transition:
        transform 0.28s cubic-bezier(0.22, 1, 0.36, 1),
        border-color 0.22s ease,
        box-shadow 0.24s ease,
        background-color 0.22s ease,
        opacity 0.4s ease;
    will-change: transform;
}
.ma-scroll-hidden {
    opacity: 0;
    transform: perspective(900px) translate3d(0, 20px, -24px) rotateX(6deg);
}
.ma-scroll-visible {
    opacity: 1;
    transform: perspective(900px) translate3d(0, 0, 0) rotateX(0deg);
}

/* --- 3D Hover & Micro-Interactions --- */
.ma-tilt-card {
    transform-style: preserve-3d;
    transition:
        transform 0.24s cubic-bezier(0.22, 1, 0.36, 1),
        box-shadow 0.24s ease,
        border-color 0.2s ease,
        background-color 0.2s ease;
    will-change: transform;
}
.ma-tilt-card:hover {
    transform: perspective(900px) translate3d(0, -4px, 14px) rotateX(1.5deg);
    box-shadow: 0 14px 32px rgba(8, 11, 24, 0.55), 0 0 24px rgba(139, 92, 246, 0.18);
}
.ma-utterance, .ma-action-card, .ma-list-item, .ma-kpi, .ma-summary-card {
    transform-style: preserve-3d;
    transition:
        transform 0.22s cubic-bezier(0.22, 1, 0.36, 1),
        box-shadow 0.22s ease,
        border-color 0.2s ease,
        background-color 0.2s ease;
}
.ma-kpi:hover {
    transform: perspective(800px) translate3d(0, -4px, 10px) rotateX(2deg);
    box-shadow: 0 12px 28px rgba(59, 130, 246, 0.18);
}
.ma-utterance:hover, .ma-action-card:hover, .ma-list-item:hover {
    transform: perspective(800px) translate3d(3px, -2px, 8px);
    box-shadow: 0 10px 24px rgba(8, 11, 24, 0.45);
}

/* Button Sheen Micro-Interaction */
div.stButton > button, div.stFormSubmitButton > button, div.stDownloadButton > button {
    position: relative;
    overflow: hidden;
    transition: transform 0.18s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.22s ease, border-color 0.2s ease !important;
}
div.stButton > button::after, div.stFormSubmitButton > button::after, div.stDownloadButton > button::after {
    content: "";
    position: absolute;
    top: 0;
    left: -120%;
    width: 65%;
    height: 100%;
    background: linear-gradient(110deg, transparent, rgba(255, 255, 255, 0.22), transparent);
    transition: left 0.45s ease;
    pointer-events: none;
}
div.stButton > button:hover::after, div.stFormSubmitButton > button:hover::after, div.stDownloadButton > button:hover::after {
    left: 140%;
}
div.stButton > button:hover, div.stFormSubmitButton > button:hover, div.stDownloadButton > button:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 22px rgba(139, 92, 246, 0.28);
}
div.stButton > button:active, div.stFormSubmitButton > button:active, div.stDownloadButton > button:active {
    transform: translateY(0) scale(0.985);
}

/* Pill Micro-Interactions */
.ma-pill {
    transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
}
.ma-pill:hover {
    transform: translateY(-1px);
    border-color: rgba(56, 189, 248, 0.65);
    box-shadow: 0 4px 14px rgba(56, 189, 248, 0.18);
}

/* --- Parallax Cosmic Background Orbs (injected inside stApp behind stMain) --- */
[data-testid="stMain"] {
    position: relative;
    z-index: 1;
    background: transparent !important;
}
.ma-parallax-bg {
    position: fixed;
    inset: 0;
    pointer-events: none;
    z-index: 0;
    overflow: hidden;
}
.ma-bg-orb {
    position: absolute;
    border-radius: 999px;
    filter: blur(70px);
    opacity: 0.34;
    will-change: transform;
}
.ma-bg-orb--1 {
    width: 460px;
    height: 460px;
    top: -120px;
    left: -80px;
    background: radial-gradient(circle, #8B5CF6, transparent 70%);
}
.ma-bg-orb--2 {
    width: 420px;
    height: 420px;
    top: 18%;
    right: -110px;
    background: radial-gradient(circle, #3B82F6, transparent 70%);
}
.ma-bg-orb--3 {
    width: 360px;
    height: 360px;
    bottom: -120px;
    left: 34%;
    background: radial-gradient(circle, #06B6D4, transparent 70%);
}

/* --- Custom Cursor Spotlight & Ring --- */
.ma-cursor-glow {
    position: fixed;
    width: 340px;
    height: 340px;
    border-radius: 999px;
    pointer-events: none;
    z-index: 9997;
    background: radial-gradient(circle, rgba(139, 92, 246, 0.16) 0%, rgba(56, 189, 248, 0.08) 38%, transparent 72%);
    transform: translate3d(-500px, -500px, 0);
    will-change: transform;
}
.ma-cursor-ring {
    position: fixed;
    width: 26px;
    height: 26px;
    border-radius: 999px;
    border: 1.5px solid rgba(167, 139, 250, 0.78);
    box-shadow: 0 0 14px rgba(56, 189, 248, 0.35);
    pointer-events: none;
    z-index: 9998;
    transform: translate3d(-500px, -500px, 0);
    transition: width 0.16s ease, height 0.16s ease, border-color 0.16s ease, background-color 0.16s ease;
    will-change: transform;
}
.ma-cursor-ring.is-hover {
    width: 40px;
    height: 40px;
    border-color: #38BDF8;
    background: rgba(56, 189, 248, 0.08);
}

@media (prefers-reduced-motion: reduce) {
    .ma-loader-bar, .ma-3d-intro, .ma-orb-ring, .ma-orb-ring--b {
        animation: none !important;
    }
    .ma-scroll-hidden {
        opacity: 1 !important;
        transform: none !important;
    }
    .ma-cursor-glow, .ma-cursor-ring {
        display: none !important;
    }
    .ma-tilt-card:hover, .ma-kpi:hover, .ma-utterance:hover, .ma-action-card:hover, .ma-list-item:hover {
        transform: none !important;
    }
}
</style>
"""

_INTERACTIVE_FX_SCRIPT = """
<script>
(function() {
  try {
    const doc = document;
    const win = window;
    if (!doc || !win) return;
    if (doc.getElementById("ma-fx-initialized")) return;

    const marker = doc.createElement("div");
    marker.id = "ma-fx-initialized";
    marker.style.display = "none";
    doc.body.appendChild(marker);

    const reduced = win.matchMedia && win.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const finePointer = win.matchMedia && win.matchMedia("(pointer: fine)").matches;

    // 1. Parallax cosmic background layer inside stApp
    if (!doc.getElementById("ma-parallax-bg")) {
      const appRoot = doc.querySelector('[data-testid="stApp"]') || doc.body;
      const bg = doc.createElement("div");
      bg.id = "ma-parallax-bg";
      bg.className = "ma-parallax-bg";
      bg.innerHTML = '<div class="ma-bg-orb ma-bg-orb--1"></div><div class="ma-bg-orb ma-bg-orb--2"></div><div class="ma-bg-orb ma-bg-orb--3"></div>';
      appRoot.prepend(bg);
    }

    if (reduced) return;

    const orbs = doc.querySelectorAll("#ma-parallax-bg .ma-bg-orb");
    let targetX = win.innerWidth * 0.5;
    let targetY = win.innerHeight * 0.3;
    let curX = targetX;
    let curY = targetY;
    let scrollY = 0;

    // 2. Cursor glow + halo ring (desktop fine pointer only)
    let glow = null;
    let ring = null;
    if (finePointer) {
      glow = doc.createElement("div");
      glow.className = "ma-cursor-glow";
      ring = doc.createElement("div");
      ring.className = "ma-cursor-ring";
      doc.body.appendChild(glow);
      doc.body.appendChild(ring);

      doc.addEventListener("pointermove", function(e) {
        targetX = e.clientX;
        targetY = e.clientY;
        const interactive = e.target && e.target.closest
          ? e.target.closest("button, a, input, textarea, [role='button'], .ma-kpi, .ma-utterance, .ma-action-card, .ma-tilt-card")
          : null;
        ring.classList.toggle("is-hover", Boolean(interactive));

        // 3D pointer tilt on hovered tilt-card / masthead
        const tiltEl = e.target && e.target.closest ? e.target.closest(".ma-tilt-card, .ma-kpi, .ma-summary-card") : null;
        if (tiltEl) {
          const rect = tiltEl.getBoundingClientRect();
          const px = (e.clientX - rect.left) / Math.max(rect.width, 1) - 0.5;
          const py = (e.clientY - rect.top) / Math.max(rect.height, 1) - 0.5;
          tiltEl.style.transform =
            "perspective(900px) translate3d(0, -4px, 14px) rotateX(" + (-py * 5).toFixed(2) + "deg) rotateY(" + (px * 6).toFixed(2) + "deg)";
        }
      }, { passive: true });

      doc.addEventListener("pointerout", function(e) {
        const tiltEl = e.target && e.target.closest ? e.target.closest(".ma-tilt-card, .ma-kpi, .ma-summary-card") : null;
        if (tiltEl && !tiltEl.contains(e.relatedTarget)) {
          tiltEl.style.transform = "";
        }
      }, { passive: true });
    }

    // 3. 3D Scroll Parallax & Entrance Reveal Observer
    function updateScrollEffects() {
      const scroller = doc.querySelector('[data-testid="stAppViewContainer"]') || doc.documentElement;
      scrollY = scroller ? scroller.scrollTop : (win.scrollY || 0);
      if (orbs.length >= 3) {
        const mx = (curX / Math.max(win.innerWidth, 1) - 0.5) * 36;
        const my = (curY / Math.max(win.innerHeight, 1) - 0.5) * 28;
        orbs[0].style.transform = "translate3d(" + (mx * 0.9).toFixed(1) + "px," + (my * 0.9 - scrollY * 0.08).toFixed(1) + "px,0)";
        orbs[1].style.transform = "translate3d(" + (-mx * 0.7).toFixed(1) + "px," + (-my * 0.7 - scrollY * 0.14).toFixed(1) + "px,0)";
        orbs[2].style.transform = "translate3d(" + (mx * 0.5).toFixed(1) + "px," + (my * 0.5 - scrollY * 0.05).toFixed(1) + "px,0)";
      }
    }

    const revealObserver = new IntersectionObserver(function(entries) {
      entries.forEach(function(entry) {
        if (entry.isIntersecting) {
          entry.target.classList.remove("ma-scroll-hidden");
          entry.target.classList.add("ma-scroll-visible");
          entry.target.dataset.maSeen = "1";
        }
      });
    }, { threshold: 0.06 });

    function observeCards() {
      const cards = doc.querySelectorAll(".ma-reveal-card:not([data-ma-seen])");
      cards.forEach(function(el) {
        const r = el.getBoundingClientRect();
        if (r.top > win.innerHeight * 0.96) {
          el.classList.add("ma-scroll-hidden");
        }
        revealObserver.observe(el);
      });
    }

    const domObserver = new MutationObserver(observeCards);
    domObserver.observe(doc.body, { childList: true, subtree: true });
    observeCards();

    doc.addEventListener("scroll", updateScrollEffects, { capture: true, passive: true });

    function tick() {
      curX += (targetX - curX) * 0.16;
      curY += (targetY - curY) * 0.16;
      if (glow && ring) {
        glow.style.transform = "translate3d(" + (curX - 170).toFixed(1) + "px," + (curY - 170).toFixed(1) + "px,0)";
        const half = ring.classList.contains("is-hover") ? 20 : 13;
        ring.style.transform = "translate3d(" + (curX - half).toFixed(1) + "px," + (curY - half).toFixed(1) + "px,0)";
      }
      updateScrollEffects();
      win.requestAnimationFrame(tick);
    }
    win.requestAnimationFrame(tick);
  } catch (_) {}
})();
</script>
"""


def inject_motion_effects() -> None:
    """Inject 3D CSS motion styles and idempotent cursor/parallax script."""
    st.markdown(MOTION_CSS, unsafe_allow_html=True)
    st.html(_INTERACTIVE_FX_SCRIPT, unsafe_allow_javascript=True)


def render_smooth_loader() -> None:
    """Render a non-blocking luminous top pipeline shimmer bar."""
    st.markdown(
        '<div class="ma-loader-track" aria-hidden="true"><div class="ma-loader-bar"></div></div>',
        unsafe_allow_html=True,
    )


def orb_3d_html() -> str:
    """Return markup for the 3D rotating AI orbital emblem."""
    return (
        '<div class="ma-orb-wrap" aria-hidden="true">'
        '<div class="ma-orb-ring"></div>'
        '<div class="ma-orb-ring ma-orb-ring--b"></div>'
        '<div class="ma-orb-core"></div>'
        '</div>'
    )
