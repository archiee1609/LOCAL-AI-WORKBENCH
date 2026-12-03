"""
LenAI – Your Intelligence. Your Way - Streamlit Application
A unified, private, offline AI workbench running natively on your local hardware.
Includes Chat, AI Tool Memory Hub, Coding Agent, Vision, and Tools.
"""

import sys
import os
import asyncio
import threading
import queue
import json
import uuid
import datetime
import time
import hashlib
import re
from pathlib import Path
from typing import List, Dict, Any, Optional

import streamlit as st
from PIL import Image, ImageFile
ImageFile.LOAD_TRUNCATED_IMAGES = True

# Ensure backend modules are discoverable
ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# If user executes `python streamlit_app.py` directly, start Ollama and launch Streamlit runner
try:
    import streamlit.runtime
    is_in_streamlit_runtime = streamlit.runtime.exists()
except Exception:
    is_in_streamlit_runtime = False

if not is_in_streamlit_runtime and __name__ == "__main__":
    import subprocess
    from app.services.ollama_service import ollama_service

    print("========================================================")
    print("          LENAI – YOUR INTELLIGENCE. YOUR WAY           ")
    print("========================================================")
    print("[*] Checking local Ollama engine...")
    try:
        asyncio.run(ollama_service.ensure_running())
        print("[+] Ollama service is online!")
    except Exception as e:
        print(f"[!] Ollama status notice: {e}")

    print("[*] Launching LenAI – Your Intelligence. Your Way via Streamlit at http://127.0.0.1:8501...")
    script_path = str(Path(__file__).resolve())
    cmd = [sys.executable, "-m", "streamlit", "run", script_path, "--server.port", "8501"] + sys.argv[1:]
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        proc = subprocess.run(cmd, env=env)
        sys.exit(proc.returncode)
    except KeyboardInterrupt:
        print("\n[*] LenAI stopped.")
        sys.exit(0)

from app.core.config import settings
from app.core.system_info import get_system_summary
from app.core.resource_balancer import get_current_load_profile, get_live_telemetry, check_system_headroom
from app.database.connection import db
from app.database.migrations import run_migrations
from app.services.ollama_service import ollama_service
from app.services.tool_registry import tool_registry
from app.services.web_search_service import web_search_service
from app.services.coding_agent_service import coding_agent_service
from app.services.document_service import process_uploaded_files, extract_file_data
from app.services.model_download_service import model_download_manager, parse_model_names
from app.services.model_recommendation_service import model_recommendation_service
from app.services.account_service import account_service
from app.services.audit_service import audit_service, estimate_tokens
from app.services.lenovo_kb_service import lenovo_kb_service, parse_prv_command
from app.services.psref_service import (
    psref_service,
    detect_psref_intent,
    format_psref_markdown,
    format_psref_llm_context,
)
from app.services.sop_policy_service import sop_policy_service
from app.services.context_router import select_relevant_chat_history, build_context_scope_note
from app.services.smart_model_router import (
    AUTO_MODEL_OPTION,
    is_auto_model_selection,
    smart_model_router,
)
from app.core.load_balancer import load_balancer

@st.cache_data(ttl=30)
def get_cached_system_info():
    return get_system_summary()

@st.cache_data(ttl=6)
def get_cached_load_profile():
    return get_current_load_profile(get_live_telemetry(force_refresh=False))

# Helper to execute async functions in Streamlit safely with a shared persistent event loop
try:
    from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx
except ImportError:
    try:
        from streamlit.runtime.scriptrunner_utils.script_run_context import add_script_run_ctx, get_script_run_ctx
    except ImportError:
        add_script_run_ctx = None
        get_script_run_ctx = None

@st.cache_resource
def _get_shared_async_loop():
    """Creates a single persistent background asyncio event loop thread for async service calls."""
    loop = asyncio.new_event_loop()
    ready = threading.Event()
    def _run_loop():
        asyncio.set_event_loop(loop)
        ready.set()
        loop.run_forever()
    t = threading.Thread(target=_run_loop, name="isotope-async-loop", daemon=True)
    t.start()
    ready.wait(timeout=2.0)
    return loop

def run_async(coro):
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            shared_loop = _get_shared_async_loop()
            return asyncio.run_coroutine_threadsafe(coro, shared_loop).result()
        return loop.run_until_complete(coro)
    except RuntimeError:
        shared_loop = _get_shared_async_loop()
        return asyncio.run_coroutine_threadsafe(coro, shared_loop).result()

# Page Configuration
st.set_page_config(
    page_title="LenAI – Your Intelligence. Your Way",
    page_icon=str(ROOT_DIR / "static" / "lenai_logo_sm.png") if (ROOT_DIR / "static" / "lenai_logo_sm.png").exists() else "⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# PWA Installability & Font Injection (Runs once per browser window via singleton guard)
def inject_pwa_support():
    pwa_code = """
    <script>
    (function() {
        try {
            const win = window.parent || window;
            if (win.__isotopePwaInitialized) return;
            win.__isotopePwaInitialized = true;

            const doc = win.document;
            if (!doc || !doc.head) return;

            if (!doc.querySelector('#isotope-google-fonts')) {
                const fontLink = doc.createElement('link');
                fontLink.id = 'isotope-google-fonts';
                fontLink.rel = 'stylesheet';
                fontLink.href = 'https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;600;700&display=swap';
                doc.head.appendChild(fontLink);
            }

            if (!doc.querySelector('link[rel="manifest"]')) {
                const link = doc.createElement('link');
                link.rel = 'manifest';
                link.href = '/app/static/manifest.webmanifest';
                doc.head.appendChild(link);
            }

            if (!doc.querySelector('link[rel="apple-touch-icon"]')) {
                const iconLink = doc.createElement('link');
                iconLink.rel = 'apple-touch-icon';
                iconLink.href = '/app/static/icons/icon-192.png';
                doc.head.appendChild(iconLink);
            }

            if (!doc.querySelector('meta[name="theme-color"]')) {
                const meta = doc.createElement('meta');
                meta.name = 'theme-color';
                meta.content = '#4f46e5';
                doc.head.appendChild(meta);
            }

            if ('serviceWorker' in win.navigator) {
                win.navigator.serviceWorker.register('/app/static/sw.js', { scope: '/' })
                    .catch(err => console.debug('[Streamlit PWA] SW notice:', err));
            }
        } catch(e) {
            console.debug('[Streamlit PWA] Notice:', e);
        }
    })();
    </script>
    """
    import streamlit.components.v1 as components
    components.html(pwa_code, height=0, width=0)

inject_pwa_support()

# Auto-Dock Model Selector directly inside st.chat_input (Zoom/Transform/Resize-Safe rAF + Feedback Compensation)
def inject_chatbox_model_dock():
    dock_code = """
    <script>
    (function() {
        try {
            const win = window.parent || window;
            const doc = win.document;
            if (!doc) return;

            // Clean up any previous dock controller before attaching (prevents listener leaks across reruns)
            if (win.__isotopeDockController && typeof win.__isotopeDockController.cleanup === 'function') {
                win.__isotopeDockController.cleanup();
            }

            let lastVisible = null;
            let lastDockEl = null;
            let rafId = null;
            let observedChatInput = null;
            let observedBottom = null;

            function alignModelDockNow() {
                rafId = null;
                try {
                    // Clamp any root document scroll/overscroll so fixed viewport coordinates stay locked to stApp
                    if (win.scrollY !== 0 || win.scrollX !== 0 || doc.documentElement.scrollTop !== 0 || (doc.body && doc.body.scrollTop !== 0)) {
                        win.scrollTo(0, 0);
                        doc.documentElement.scrollTop = 0;
                        if (doc.body) doc.body.scrollTop = 0;
                    }

                    const modelDock = doc.querySelector('.st-key-chat_model_dock');
                    if (!modelDock) {
                        lastDockEl = null;
                        lastVisible = false;
                        return;
                    }

                    const chatInput = doc.querySelector('[data-testid="stChatInput"]');
                    if (!chatInput) {
                        if (lastVisible !== false) {
                            modelDock.classList.remove('dock-aligned');
                            lastVisible = false;
                        }
                        return;
                    }

                    // Rescue dock if previously reparented inside stChatInput so React never unmounts it
                    if (chatInput.contains(modelDock)) {
                        const mainContainer = doc.querySelector('.main .block-container') || doc.body;
                        mainContainer.appendChild(modelDock);
                    }

                    // Observe chatInput & stBottom resize dynamically (including post-login mount)
                    if (resizeObserver) {
                        if (observedChatInput !== chatInput) {
                            if (observedChatInput) resizeObserver.unobserve(observedChatInput);
                            resizeObserver.observe(chatInput);
                            observedChatInput = chatInput;
                        }
                        const bottomEl = chatInput.closest('[data-testid="stBottom"]');
                        if (bottomEl && observedBottom !== bottomEl) {
                            if (observedBottom) resizeObserver.unobserve(observedBottom);
                            resizeObserver.observe(bottomEl);
                            observedBottom = bottomEl;
                        }
                    }

                    const chatRect = chatInput.getBoundingClientRect();
                    if (chatRect.width < 260 || chatRect.height === 0) {
                        modelDock.classList.remove('dock-aligned');
                        lastVisible = false;
                        return;
                    }

                    // Strictly pick the RIGHT-side Send/Stop button (never the left '+' upload button)
                    let submitBtn = chatInput.querySelector('[data-testid="stChatInputSubmitButton"]') ||
                                    chatInput.querySelector('[data-testid="stChatInputStopButton"]') ||
                                    chatInput.querySelector('button[aria-label="Send message"]') ||
                                    chatInput.querySelector('button[aria-label="Stop message"]');

                    if (submitBtn) {
                        const sr = submitBtn.getBoundingClientRect();
                        if (sr.width === 0 || sr.left <= chatRect.left + chatRect.width * 0.45) {
                            submitBtn = null;
                        }
                    }
                    if (!submitBtn) {
                        const rightBtns = Array.from(chatInput.querySelectorAll('button')).filter(function(b) {
                            const r = b.getBoundingClientRect();
                            return r.width > 0 && r.height > 0 && r.left > chatRect.left + chatRect.width * 0.45;
                        });
                        if (rightBtns.length > 0) {
                            rightBtns.sort(function(a, b) {
                                return b.getBoundingClientRect().right - a.getBoundingClientRect().right;
                            });
                            submitBtn = rightBtns[0];
                        }
                    }

                    const isNewEl = (lastDockEl !== modelDock);
                    lastDockEl = modelDock;

                    // Measure true rendered scale (handles browser zoom, CSS zoom, and ancestor transforms)
                    let actualRect = modelDock.getBoundingClientRect();
                    const layoutW = modelDock.offsetWidth || 165;
                    const layoutH = modelDock.offsetHeight || 32;
                    const scaleX = (actualRect.width > 0 && layoutW > 0) ? (actualRect.width / layoutW) : 1;
                    const scaleY = (actualRect.height > 0 && layoutH > 0) ? (actualRect.height / layoutH) : 1;
                    const dockW = actualRect.width || (165 * scaleX);
                    const dockH = actualRect.height || (32 * scaleY);

                    let wantLeft;
                    let wantTop;
                    if (submitBtn) {
                        const btnRect = submitBtn.getBoundingClientRect();
                        wantLeft = btnRect.left - dockW - (8 * scaleX);
                        wantTop = btnRect.top + (btnRect.height - dockH) / 2;
                    } else {
                        wantLeft = chatRect.right - dockW - (52 * scaleX);
                        wantTop = chatRect.bottom - (14 * scaleY) - dockH;
                    }

                    // Keep strictly bounded inside stChatInput so it can never drift below or outside the chatbar
                    const minLeft = chatRect.left + Math.max(44 * scaleX, chatRect.width - dockW - 104 * scaleX);
                    const maxLeft = chatRect.right - dockW - (44 * scaleX);
                    if (maxLeft > minLeft) {
                        wantLeft = Math.min(Math.max(wantLeft, minLeft), maxLeft);
                    }
                    const minTop = chatRect.top + (4 * scaleY);
                    const maxTop = chatRect.bottom - dockH - (4 * scaleY);
                    if (maxTop >= minTop) {
                        wantTop = Math.min(Math.max(wantTop, minTop), maxTop);
                    }
                    wantLeft = Math.round(wantLeft);
                    wantTop = Math.round(wantTop);

                    // Initialize style coordinates cleanly if missing or newly mounted
                    let curStyleLeft = parseFloat(modelDock.style.left);
                    let curStyleTop = parseFloat(modelDock.style.top);
                    if (isNewEl || Number.isNaN(curStyleLeft) || Number.isNaN(curStyleTop)) {
                        curStyleLeft = Math.round(wantLeft / scaleX);
                        curStyleTop = Math.round(wantTop / scaleY);
                        modelDock.style.left = curStyleLeft + 'px';
                        modelDock.style.top = curStyleTop + 'px';
                        actualRect = modelDock.getBoundingClientRect();
                    }

                    // Feedback compensation corrects any CSS zoom, DPI scaling, or transform/scroll offset
                    const errX = wantLeft - actualRect.left;
                    const errY = wantTop - actualRect.top;
                    if (Math.abs(errX) > 0.5) {
                        modelDock.style.left = (curStyleLeft + errX / scaleX).toFixed(2) + 'px';
                    }
                    if (Math.abs(errY) > 0.5) {
                        modelDock.style.top = (curStyleTop + errY / scaleY).toFixed(2) + 'px';
                    }

                    if (isNewEl || lastVisible !== true || !modelDock.classList.contains('dock-aligned')) {
                        modelDock.classList.add('dock-aligned');
                        lastVisible = true;
                    }
                } catch(e) {
                    console.debug('[Model Dock] Notice:', e);
                }
            }

            function scheduleAlign() {
                if (rafId !== null) return;
                rafId = win.requestAnimationFrame(alignModelDockNow);
            }

            function onScrollOrViewportChange() {
                alignModelDockNow();
                scheduleAlign();
            }

            let resizeObserver = null;
            if (typeof win.ResizeObserver === 'function') {
                resizeObserver = new win.ResizeObserver(onScrollOrViewportChange);
                if (doc.body) resizeObserver.observe(doc.body);
                const appRoot = doc.querySelector('[data-testid="stApp"]');
                if (appRoot) resizeObserver.observe(appRoot);
                const bottomRoot = doc.querySelector('[data-testid="stBottom"]');
                if (bottomRoot) {
                    resizeObserver.observe(bottomRoot);
                    observedBottom = bottomRoot;
                }
            }

            let mutObserver = null;
            if (doc.body && typeof win.MutationObserver === 'function') {
                mutObserver = new win.MutationObserver(function(mutations) {
                    for (let i = 0; i < mutations.length; i++) {
                        if (mutations[i].addedNodes.length > 0 || mutations[i].removedNodes.length > 0) {
                            scheduleAlign();
                            break;
                        }
                    }
                });
                mutObserver.observe(doc.body, { childList: true, subtree: true });
            }

            win.addEventListener('resize', onScrollOrViewportChange, { passive: true });
            win.addEventListener('scroll', onScrollOrViewportChange, { passive: true, capture: true });
            doc.addEventListener('scroll', onScrollOrViewportChange, { passive: true, capture: true });
            win.addEventListener('wheel', scheduleAlign, { passive: true, capture: true });
            win.addEventListener('touchmove', onScrollOrViewportChange, { passive: true, capture: true });
            doc.addEventListener('transitionend', scheduleAlign, { passive: true, capture: true });
            if (win.visualViewport) {
                win.visualViewport.addEventListener('resize', onScrollOrViewportChange, { passive: true });
                win.visualViewport.addEventListener('scroll', onScrollOrViewportChange, { passive: true });
            }
            const intervalId = win.setInterval(alignModelDockNow, 150);

            win.__isotopeDockController = {
                cleanup: function() {
                    if (rafId !== null) {
                        win.cancelAnimationFrame(rafId);
                        rafId = null;
                    }
                    if (mutObserver) mutObserver.disconnect();
                    if (resizeObserver) resizeObserver.disconnect();
                    win.removeEventListener('resize', onScrollOrViewportChange);
                    win.removeEventListener('scroll', onScrollOrViewportChange, { capture: true });
                    doc.removeEventListener('scroll', onScrollOrViewportChange, { capture: true });
                    win.removeEventListener('wheel', scheduleAlign, { capture: true });
                    win.removeEventListener('touchmove', onScrollOrViewportChange, { capture: true });
                    doc.removeEventListener('transitionend', scheduleAlign, { capture: true });
                    if (win.visualViewport) {
                        win.visualViewport.removeEventListener('resize', onScrollOrViewportChange);
                        win.visualViewport.removeEventListener('scroll', onScrollOrViewportChange);
                    }
                    win.clearInterval(intervalId);
                }
            };

            alignModelDockNow();
        } catch(e) {
            console.debug('[Model Dock] Init notice:', e);
        }
    })();
    </script>
    """
    import streamlit.components.v1 as components
    components.html(dock_code, height=0, width=0)

from app.core.ui_components import (
    build_streamlit_theme_css,
    get_theme_palette,
    render_thinking_badge,
    render_winxp_progress_bar,
    resolve_theme_mode,
)


def is_report_content(content: str) -> bool:
    """Detects whether a message contains an executive or technical report."""
    if not content or not isinstance(content, str):
        return False
    indicators = [
        content.startswith("## 📄"),
        content.startswith("# 🏛️"),
        "EXECUTIVE STRATEGIC REPORT" in content.upper(),
        "EXECUTIVE PERFORMANCE & KPI DASHBOARD" in content.upper(),
        "📄 Executive Report" in content,
        "# Executive Summary" in content,
        "## Executive Summary" in content,
        "### Executive Summary" in content,
        "## 1. Executive Performance" in content,
        "# 1. Executive Performance" in content,
        "1. Executive Performance & KPI Dashboard" in content,
        "# Actionable Recommendations" in content,
        "## Actionable Recommendations" in content,
        "## Key Findings" in content,
        "# Key Findings" in content,
        ("WLAN REPORT" in content.upper() and ("DISCONNECT" in content.upper() or "SUMMARY" in content.upper())),
        "WLAN NETWORK DIAGNOSTICS" in content.upper(),
        "NETWORK STABILITY REPORT" in content.upper(),
        "TECHNICAL DIAGNOSTIC" in content.upper(),
        "CUSTOMER REMEDIATION" in content.upper(),
    ]
    return any(indicators)


def detect_report_request(
    prompt: str,
    attached_docs_context: List[str],
    history_messages: List[Dict[str, Any]]
) -> Tuple[bool, str, str, str]:
    """
    Detects whether the user is requesting an executive or technical report,
    or asking for a downloadable PDF / report file.
    Returns (is_report, title, scope, context_str).
    """
    p_strip = prompt.strip()
    p_lower = p_strip.lower()

    # 1. Explicit /report command
    if p_strip.startswith("/report"):
        raw_rep = p_strip[7:].strip()
        if raw_rep.startswith(":"):
            raw_rep = raw_rep[1:].strip()
        if " -- " in raw_rep:
            title, scope = raw_rep.split(" -- ", 1)
        else:
            title, scope = (raw_rep or "Executive Strategic Report"), ""
        context_str = "\n\n".join(attached_docs_context)
        return True, title, scope, context_str

    # 2. Natural language report & export intents
    report_keywords = [
        "downloadable pdf", "downloadable report", "downloadable file", "download pdf",
        "export as pdf", "export to pdf", "create a pdf", "generate a pdf",
        "generate a report", "generate an executive report", "generate report",
        "executive report", "technical report", "customer report", "diagnostic report",
        "share it to the customer", "share with the customer", "share with customer",
        "give a downloadable", "provide a downloadable",
        "wlan report", "network report"
    ]

    has_keyword = any(k in p_lower for k in report_keywords)
    if has_keyword:
        # Determine appropriate title
        if "wlan" in p_lower or any("wlan" in c.lower() for c in attached_docs_context):
            title = "WLAN Technical Diagnostics & Network Stability Report"
        elif any("inventory" in c.lower() for c in attached_docs_context):
            title = "Executive Strategic Report: Retail Inventory & Supply Chain Performance"
        elif "sales" in p_lower or any("sales" in c.lower() for c in attached_docs_context):
            title = "Executive Sales & Revenue Performance Report"
        else:
            words = [w for w in p_strip.split() if w.lower() not in ["give", "a", "the", "and", "so", "that", "i", "can", "to", "please", "analyse", "analyze"]]
            title = (" ".join(words[:6])).title()
            if not title or len(title) < 5:
                title = "Executive Technical & Strategic Performance Report"

        scope = p_strip
        if attached_docs_context:
            context_str = "\n\n".join(attached_docs_context)
        else:
            prev_assist = [m for m in history_messages if m.get("role") == "assistant" and m.get("content")]
            context_str = prev_assist[-1]["content"] if prev_assist else ""

        return True, title, scope, context_str

    return False, "", "", ""


@st.cache_data(show_spinner=False)
def get_cached_report_bundle(markdown_content: str, default_title: str = "Executive Report") -> Dict[str, Any]:
    """Caches the generated report file bytes so downloads are instantaneous."""
    from app.services.report_export_service import export_report_bundle
    return export_report_bundle(markdown_content, default_title)


def render_report_export_toolbar(markdown_content: str, default_title: str = "Executive Report", key_prefix: str = "rep"):
    """Renders a sleek download toolbar with buttons for PDF, Word, Excel, PPTX, Markdown, and ZIP bundle."""
    try:
        bundle = get_cached_report_bundle(markdown_content, default_title)
    except Exception as e:
        st.caption(f"Export service unavailable: {e}")
        return

    st.markdown("""
    <div style="margin-top: 0.85rem; margin-bottom: 0.35rem; display: flex; align-items: center; justify-content: space-between; border-top: 1px dashed var(--border-subtle); padding-top: 0.65rem;">
        <span class="lenai-body" style="font-size: 0.8rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em;">
            📥 Download Report Files
        </span>
        <span class="lenai-muted" style="font-size: 0.72rem;">
            PDF • Word (.docx) • Excel (.xlsx) • PowerPoint (.pptx) • Markdown • All (.zip)
        </span>
    </div>
    """, unsafe_allow_html=True)

    c1, c2, c3, c4, c5, c6 = st.columns([1.1, 1.1, 1.1, 1.1, 1.1, 1.2])

    # 1. PDF
    with c1:
        pdf_item = bundle.get("pdf", {})
        if "bytes" in pdf_item:
            st.download_button(
                label=f"📕 PDF ({pdf_item['size_kb']} KB)",
                data=pdf_item["bytes"],
                file_name=pdf_item["filename"],
                mime=pdf_item["mime"],
                key=f"{key_prefix}_pdf",
                use_container_width=True
            )
        else:
            st.button("📕 PDF", disabled=True, key=f"{key_prefix}_pdf_dis", use_container_width=True)

    # 2. Word (.docx)
    with c2:
        docx_item = bundle.get("docx", {})
        if "bytes" in docx_item:
            st.download_button(
                label=f"📘 Word ({docx_item['size_kb']} KB)",
                data=docx_item["bytes"],
                file_name=docx_item["filename"],
                mime=docx_item["mime"],
                key=f"{key_prefix}_docx",
                use_container_width=True
            )
        else:
            st.button("📘 Word", disabled=True, key=f"{key_prefix}_docx_dis", use_container_width=True)

    # 3. Excel (.xlsx)
    with c3:
        xlsx_item = bundle.get("xlsx", {})
        if "bytes" in xlsx_item:
            st.download_button(
                label=f"📊 Excel ({xlsx_item['size_kb']} KB)",
                data=xlsx_item["bytes"],
                file_name=xlsx_item["filename"],
                mime=xlsx_item["mime"],
                key=f"{key_prefix}_xlsx",
                use_container_width=True
            )
        else:
            st.button("📊 Excel", disabled=True, key=f"{key_prefix}_xlsx_dis", use_container_width=True)

    # 4. PowerPoint (.pptx)
    with c4:
        pptx_item = bundle.get("pptx", {})
        if "bytes" in pptx_item:
            st.download_button(
                label=f"📙 PPT ({pptx_item['size_kb']} KB)",
                data=pptx_item["bytes"],
                file_name=pptx_item["filename"],
                mime=pptx_item["mime"],
                key=f"{key_prefix}_pptx",
                use_container_width=True
            )
        else:
            st.button("📙 PPT", disabled=True, key=f"{key_prefix}_pptx_dis", use_container_width=True)

    # 5. Markdown (.md)
    with c5:
        md_item = bundle.get("md", {})
        if "bytes" in md_item:
            st.download_button(
                label=f"📝 Markdown ({md_item['size_kb']} KB)",
                data=md_item["bytes"],
                file_name=md_item["filename"],
                mime=md_item["mime"],
                key=f"{key_prefix}_md",
                use_container_width=True
            )
        else:
            st.button("📝 Markdown", disabled=True, key=f"{key_prefix}_md_dis", use_container_width=True)

    # 6. All Formats (.zip)
    with c6:
        zip_item = bundle.get("zip", {})
        if "bytes" in zip_item:
            st.download_button(
                label=f"📦 All (.zip)",
                data=zip_item["bytes"],
                file_name=zip_item["filename"],
                mime=zip_item["mime"],
                key=f"{key_prefix}_zip",
                use_container_width=True
            )
        else:
            st.button("📦 All (.zip)", disabled=True, key=f"{key_prefix}_zip_dis", use_container_width=True)


def render_executive_report_view(report_content: str, default_title: str = "Executive Report", key_prefix: str = "rep"):
    """
    Renders a comprehensive, board-ready executive report view with:
    - Executive Header Banner & C-Suite Classification
    - 4-Up Visual KPI Dashboard with color status pills
    - Color-coded markdown tables and styled risk matrices
    - Native Mermaid architecture diagrams
    - Instant 6-format download toolbar (PDF, Word, Excel, PPTX, Markdown, ZIP)
    """
    from app.services.report_generator_service import parse_kpi_cards_from_report, style_report_markdown
    
    # Extract clean title from content if present
    extracted_title = default_title
    for line in report_content.splitlines()[:5]:
        line_clean = line.strip()
        if line_clean.startswith("# 🏛️") or line_clean.startswith("## 📄") or line_clean.startswith("# "):
            candidate = re.sub(r'^#+\s*(?:🏛️|📄)?\s*(?:EXECUTIVE\s*(?:STRATEGIC)?\s*REPORT:?)?\s*', '', line_clean, flags=re.IGNORECASE).strip()
            if candidate:
                extracted_title = candidate
                break

    # Parse KPI Dashboard cards
    kpis = parse_kpi_cards_from_report(report_content)
    
    # Render Executive Dashboard Banner
    st.markdown("""
    <div class="lenai-subcard" style="border-radius: 12px; padding: 0.85rem 1.1rem; margin-bottom: 0.85rem;">
        <div style="display: flex; justify-content: space-between; align-items: center;">
            <div style="display: flex; align-items: center; gap: 8px;">
                <span style="font-size: 1.15rem;">📊</span>
                <span class="lenai-title" style="font-size: 0.85rem; font-weight: 800; letter-spacing: 0.05em; text-transform: uppercase;">
                    Executive Performance & KPI Dashboard
                </span>
            </div>
            <span class="brand-pill pill-indigo" style="font-size: 0.7rem; padding: 2px 8px;">
                CONFIDENTIAL // BOARD ACCESS
            </span>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # Render 4-up KPI Cards
    if kpis:
        cols = st.columns(len(kpis))
        for idx, card in enumerate(kpis):
            with cols[idx]:
                c_color = card.get("color", "#10b981")
                st.markdown(f"""
                <div class="lenai-card" style="border-top: 3.5px solid {c_color}; border-radius: 10px; padding: 0.85rem 0.95rem; margin-bottom: 0.85rem; min-height: 105px;">
                    <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 0.35rem; gap: 4px;">
                        <span class="lenai-muted" style="font-size: 0.73rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.03em; line-height: 1.2;">
                            {card['title']}
                        </span>
                        <span style="font-size: 0.65rem; font-weight: 800; color: {c_color}; background: {c_color}20; border: 1px solid {c_color}45; padding: 2px 6px; border-radius: 9999px; white-space: nowrap;">
                            {card['badge']}
                        </span>
                    </div>
                    <div class="lenai-title" style="font-size: 1.6rem; font-weight: 800; line-height: 1.15; margin-bottom: 0.2rem;">
                        {card['value']}
                    </div>
                    <div class="lenai-muted" style="font-size: 0.72rem; font-weight: 500;">
                        {card['target']}
                    </div>
                </div>
                """, unsafe_allow_html=True)

    # Style markdown with color badges and render
    styled_content = style_report_markdown(report_content)
    st.markdown(styled_content, unsafe_allow_html=True)

    # Render Export Toolbar
    render_report_export_toolbar(report_content, default_title=extracted_title, key_prefix=key_prefix)


# Initialize Database and Ensure Migrations
@st.cache_resource
def initialize_system():
    run_async(run_migrations())
    try:
        sop_policy_service.sync_documents(force=False)
    except Exception:
        pass
    return True

initialize_system()

# Ensure Background Engines (Ollama)
@st.cache_resource
def ensure_background_engines():
    """Auto-starts Ollama on first application load."""
    if not run_async(ollama_service.is_server_reachable(timeout=2.0)):
        run_async(ollama_service.start_service())
    return True

ensure_background_engines()

# High-Performance Cached Engine Status
@st.cache_data(ttl=60, show_spinner=False)
def get_cached_engine_status():
    m_list = run_async(ollama_service.list_models())
    if m_list:
        return True, {"reachable": True, "version": "online"}, m_list
    o_health = run_async(ollama_service.check_health(timeout=1.2))
    o_online = bool(o_health.get("reachable", False))
    return o_online, o_health, []

@st.cache_data(ttl=60, show_spinner=False)
def get_cached_models():
    _, _, m_list = get_cached_engine_status()
    return m_list

ollama_online, ollama_health, models_list = get_cached_engine_status()
model_names = [m.name for m in models_list] if models_list else ["gemma4:12b"]
selectable_models = [AUTO_MODEL_OPTION] + model_names


def _resolve_turn_model(
    prompt_text: str,
    *,
    has_images: bool = False,
    has_documents: bool = False,
    grounded_hints: Optional[Dict[str, bool]] = None,
    status_slot=None,
) -> Dict[str, Any]:
    """Resolves the Ollama model for the active turn, running Smart Auto-Selection when enabled."""
    if not is_auto_model_selection(selected_model):
        return {
            "model": selected_model,
            "auto_selected": False,
            "reason": "",
            "analysis": None,
            "used_llm": False,
            "classifier_model": "manual",
        }
    if status_slot is not None:
        status_slot.markdown(
            render_thinking_badge("analysing", "Understanding query with local LLM & selecting best model..."),
            unsafe_allow_html=True,
        )
    route = run_async(
        smart_model_router.analyze_and_select(
            prompt_text,
            models=models_list or model_names,
            has_images=has_images,
            has_documents=has_documents,
            grounded_hints=grounded_hints,
        )
    )
    chosen = route.get("selected_model") or (model_names[0] if model_names else "gemma4:12b")
    st.session_state["last_auto_model"] = chosen
    st.session_state["last_auto_reason"] = route.get("reason", "")
    return {
        "model": chosen,
        "auto_selected": True,
        "reason": route.get("reason", ""),
        "analysis": route.get("analysis"),
        "used_llm": bool(route.get("used_llm")),
        "classifier_model": route.get("classifier_model", "heuristic"),
    }

# User Preferences Persistence (batched & direct sync SQLite WAL to prevent thread/connection churn)
DEFAULT_SYSTEM_INSTRUCTION = settings.default_system_instruction

@st.cache_data(ttl=20, show_spinner=False)
def get_all_preferences() -> Dict[str, str]:
    try:
        rows = db._fetchall_sync("SELECT key, value FROM user_preferences")
        return {r["key"]: r["value"] for r in rows if r.get("value") is not None}
    except Exception:
        return {}

def get_preference(key: str, default: str = "") -> str:
    prefs = get_all_preferences()
    val = prefs.get(key)
    return val if val is not None else default

def set_preference(key: str, value: str) -> None:
    try:
        db._execute_sync(
            """
            INSERT INTO user_preferences (key, value, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = CURRENT_TIMESTAMP
            """,
            (key, str(value))
        )
        get_all_preferences.clear()
    except Exception:
        pass

# ---------------------------------------------------------
# CONVERSATION & CHAT HISTORY HELPERS (ChatGPT & Gemini Style)
# ---------------------------------------------------------
_PIN_COL_ENSURED_PATHS: set[str] = set()

def _ensure_conversations_pin_column() -> None:
    """Lazily adds is_pinned to conversations for live hot-reloaded processes."""
    db_key = str(getattr(db, "db_path", ""))
    if db_key in _PIN_COL_ENSURED_PATHS:
        return
    try:
        cols = [r["name"] for r in db._fetchall_sync("PRAGMA table_info(conversations)")]
        if cols and "is_pinned" not in cols:
            db._execute_sync("ALTER TABLE conversations ADD COLUMN is_pinned INTEGER DEFAULT 0")
    except Exception:
        pass
    _PIN_COL_ENSURED_PATHS.add(db_key)

def get_conversations(limit: int = 50, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Fetches conversations strictly isolated to the specified user (Rule 2 & Rule 3).
    Pinned chats are returned first, followed by most recently updated.
    Always reads fresh SQLite WAL state (<0.5ms) so FastAPI / multi-tab edits are never stale.
    """
    if not user_id:
        return []
    _ensure_conversations_pin_column()
    try:
        rows = db._fetchall_sync(
            """
            SELECT c.*, COUNT(m.id) AS msg_count
            FROM conversations c
            LEFT JOIN messages m ON c.id = m.conversation_id
            WHERE c.user_id = ?
            GROUP BY c.id
            ORDER BY COALESCE(c.is_pinned, 0) DESC, c.updated_at DESC
            LIMIT ?
            """,
            (user_id, limit)
        )
        return [dict(r) for r in rows]
    except Exception:
        return []

def create_new_conversation(title: str = "New Chat", model: str = "", user_id: Optional[str] = None) -> str:
    conv_id = str(uuid.uuid4())
    now = datetime.datetime.now().isoformat()
    m_name = model or "gemma4:12b"
    u_id = user_id or ""
    try:
        db._execute_sync(
            """
            INSERT INTO conversations (id, title, model, system_prompt, temperature, context_length, created_at, updated_at, user_id)
            VALUES (?, ?, ?, '', 0.7, 8192, ?, ?, ?)
            """,
            (conv_id, title, m_name, now, now, u_id)
        )
    except Exception:
        try:
            db._execute_sync(
                """
                INSERT INTO conversations (id, title, model, system_prompt, temperature, context_length, created_at, updated_at)
                VALUES (?, ?, ?, '', 0.7, 8192, ?, ?)
                """,
                (conv_id, title, m_name, now, now)
            )
        except Exception:
            pass
    return conv_id

def load_conversation_messages(conv_id: str, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Loads conversation messages with strict ownership check.
    If user_id is provided, verifies that the conversation belongs to the user.
    """
    try:
        if user_id:
            check_owner = db._fetchone_sync(
                "SELECT id FROM conversations WHERE id = ? AND user_id = ?",
                (conv_id, user_id)
            )
            if not check_owner:
                return []
        rows = db._fetchall_sync(
            "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
            (conv_id,)
        )
        msgs = []
        for r in rows:
            imgs = []
            try:
                imgs = json.loads(r["images_json"] or "[]")
            except Exception:
                pass
            msgs.append({
                "id": r["id"],
                "role": r["role"],
                "content": r["content"],
                "images": imgs,
                "created_at": r["created_at"]
            })
        return msgs
    except Exception:
        return []

def save_chat_message(conv_id: str, role: str, content: str, images: Optional[List[str]] = None) -> str:
    msg_id = str(uuid.uuid4())
    now = datetime.datetime.now().isoformat()
    imgs_json = json.dumps(images or [])
    try:
        db._execute_sync(
            """
            INSERT INTO messages (id, conversation_id, role, content, images_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (msg_id, conv_id, role, content, imgs_json, now)
        )
        db._execute_sync(
            "UPDATE conversations SET updated_at = ? WHERE id = ?",
            (now, conv_id)
        )
    except Exception:
        pass
    return msg_id

def delete_conversation(conv_id: str, user_id: Optional[str] = None) -> None:
    """Deletes conversation and associated messages, isolated strictly to owning user."""
    try:
        if user_id:
            db._execute_sync(
                "DELETE FROM messages WHERE conversation_id IN (SELECT id FROM conversations WHERE id = ? AND user_id = ?)",
                (conv_id, user_id)
            )
            db._execute_sync(
                "DELETE FROM conversations WHERE id = ? AND user_id = ?",
                (conv_id, user_id)
            )
        else:
            db._execute_sync("DELETE FROM messages WHERE conversation_id = ?", (conv_id,))
            db._execute_sync("DELETE FROM conversations WHERE id = ?", (conv_id,))
    except Exception:
        pass

def update_conversation_title(conv_id: str, new_title: str, user_id: Optional[str] = None) -> bool:
    """Renames a conversation (scoped to owning user when user_id is provided)."""
    cleaned_title = (new_title or "").strip()
    if not cleaned_title:
        return False
    now = datetime.datetime.now().isoformat()
    try:
        if user_id:
            db._execute_sync(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                (cleaned_title, now, conv_id, user_id)
            )
        else:
            db._execute_sync(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
                (cleaned_title, now, conv_id)
            )
        return True
    except Exception:
        return False

def toggle_conversation_pin(conv_id: str, is_pinned: bool, user_id: Optional[str] = None) -> bool:
    """Pins or unpins a conversation without altering its chronological timestamp."""
    _ensure_conversations_pin_column()
    pin_val = 1 if is_pinned else 0
    try:
        if user_id:
            db._execute_sync(
                "UPDATE conversations SET is_pinned = ? WHERE id = ? AND user_id = ?",
                (pin_val, conv_id, user_id)
            )
        else:
            db._execute_sync(
                "UPDATE conversations SET is_pinned = ? WHERE id = ?",
                (pin_val, conv_id)
            )
        return True
    except Exception:
        return False

# Load Stored Memories
@st.cache_data(ttl=20, show_spinner=False)
def load_memories() -> List[Dict[str, Any]]:
    try:
        return db._fetchall_sync("SELECT * FROM user_memories ORDER BY updated_at DESC")
    except Exception:
        return []

stored_memories = load_memories()
active_memories = [m for m in stored_memories if m["enabled"]]

# Load persisted preferences and initialize session state before rendering
saved_sys_inst = get_preference("system_instruction", DEFAULT_SYSTEM_INSTRUCTION)
if saved_sys_inst and (
    "<domain_3_visual_direction_and_image_generation>" in saved_sys_inst
    or saved_sys_inst.lstrip().startswith(("You are Isotope,", "You are LNX (Lenovo Neural eXperience),", "You are NEXORA (Next-generation neural operations),"))
):
    # Auto-migrate legacy brand / bloated default prompt to streamlined LenAI prompt
    saved_sys_inst = DEFAULT_SYSTEM_INSTRUCTION
    set_preference("system_instruction", DEFAULT_SYSTEM_INSTRUCTION)
saved_model = get_preference("selected_model", "")
if get_preference("smart_auto_default_v1", "") != "1":
    # Enable Smart Auto-Select by default once while preserving any subsequent user override
    saved_model = AUTO_MODEL_OPTION
    set_preference("selected_model", AUTO_MODEL_OPTION)
    set_preference("smart_auto_default_v1", "1")
elif is_auto_model_selection(saved_model):
    saved_model = AUTO_MODEL_OPTION
try:
    saved_temp = float(get_preference("temperature", "0.7"))
except Exception:
    saved_temp = 0.7
try:
    saved_ctx = int(get_preference("context_tokens", "8192"))
except Exception:
    saved_ctx = 8192

if "selected_model_val" not in st.session_state:
    if saved_model and saved_model in selectable_models:
        st.session_state["selected_model_val"] = saved_model
    else:
        st.session_state["selected_model_val"] = AUTO_MODEL_OPTION

if "temperature_val" not in st.session_state:
    st.session_state["temperature_val"] = min(max(saved_temp, 0.0), 1.0)

if "context_tokens_val" not in st.session_state:
    st.session_state["context_tokens_val"] = saved_ctx

if "sys_inst_val" not in st.session_state:
    st.session_state["sys_inst_val"] = saved_sys_inst

if "enable_web_search_val" not in st.session_state:
    saved_search_pref = get_preference("enable_web_search", "true").lower() == "true"
    st.session_state["enable_web_search_val"] = saved_search_pref

# Active inference parameters used across modules
selected_model = st.session_state["selected_model_val"]
temperature = float(st.session_state["temperature_val"])
context_tokens = int(st.session_state["context_tokens_val"])
system_instruction = st.session_state["sys_inst_val"]

# Active UI Theme Resolution (Auto / Dark / Light) & Dynamic Background Injection
_auth_user_ctx = st.session_state.get("authenticated_user") or {}
_auth_uname = str(_auth_user_ctx.get("username", "") or "")
_theme_pref_key = f"ui_theme:{_auth_uname}" if _auth_uname else "ui_theme"
if "ui_theme_pref" not in st.session_state or (
    _auth_uname and st.session_state.get("_ui_theme_owner") != _auth_uname
):
    _saved_theme_pref = get_preference(_theme_pref_key, "") or get_preference("ui_theme", "auto")
    st.session_state["ui_theme_pref"] = _saved_theme_pref if _saved_theme_pref in ("auto", "dark", "light") else "auto"
    st.session_state["_ui_theme_owner"] = _auth_uname

try:
    _runtime_theme_type = getattr(getattr(st.context, "theme", None), "type", None)
except Exception:
    _runtime_theme_type = None

active_ui_theme = resolve_theme_mode(st.session_state.get("ui_theme_pref", "auto"), _runtime_theme_type)
theme_palette = get_theme_palette(active_ui_theme)
st.markdown(build_streamlit_theme_css(active_ui_theme), unsafe_allow_html=True)

_THEME_MODE_LABELS = {"dark": "🌙 Dark", "light": "☀️ Light", "auto": "🖥️ Auto"}


def _apply_theme_choice(widget_key: str) -> None:
    chosen = st.session_state.get(widget_key)
    if chosen not in ("dark", "light", "auto"):
        return
    st.session_state["ui_theme_pref"] = chosen
    set_preference(_theme_pref_key, chosen)
    if _theme_pref_key != "ui_theme":
        set_preference("ui_theme", chosen)


def _render_theme_switcher(widget_key: str) -> None:
    current_pref = st.session_state.get("ui_theme_pref", "auto")
    if st.session_state.get(widget_key) != current_pref:
        st.session_state[widget_key] = current_pref
    st.segmented_control(
        "Theme Mode",
        options=["dark", "light", "auto"],
        selection_mode="single",
        required=True,
        format_func=lambda opt: _THEME_MODE_LABELS.get(opt, opt),
        key=widget_key,
        on_change=_apply_theme_choice,
        args=(widget_key,),
        label_visibility="collapsed",
        width="stretch",
    )


def render_login_portal():
    """
    Renders the enterprise login portal backed by Account Management.xlsx.
    Requires username and password authentication before any app modules or data load.
    Rules for Account Management:
      1. Only Admin can add or remove user
      2. Every user should have separate workspace
      3. Multiple user should be able to login and use application
      4. Use a load balancer to smooth operation
      5. Use this excel sheet as the database for user management
    """
    _, _, col_theme_top = st.columns([3.0, 1.5, 1.8])
    with col_theme_top:
        _render_theme_switcher("login_theme_selector")

    st.markdown(f"""
    <div style="text-align: center; margin-top: 0.75rem; margin-bottom: 1.25rem;">
        <div style="display: inline-block; margin-bottom: 0.85rem;">
            <img src="/app/static/lenai_logo_sm.png" alt="LenAI Logo" style="width: 82px; height: 82px; border-radius: 50%; box-shadow: {theme_palette['hero_shadow']}; border: 1.5px solid rgba(248, 113, 113, 0.48); object-fit: cover;">
        </div>
        <h1 class="lenai-title" style="font-weight: 800; margin: 0; font-size: 1.95rem; font-family: 'JetBrains Mono', monospace; letter-spacing: -0.02em;">
            LenAI <span class="lenai-brand-grad">– Your Intelligence. Your Way</span>
        </h1>
        <p class="lenai-muted" style="font-size: 0.92rem; margin-top: 0.35rem; font-weight: 500;">
            Neural Multi-User Studio • 100% Private & Air-Gapped Local Engine
        </p>
    </div>
    """, unsafe_allow_html=True)

    _, col_form, _ = st.columns([1, 1.4, 1])
    with col_form:
        st.markdown("""
        <div class="lenai-card" style="border-radius: 16px; padding: 1.35rem 1.6rem 0.6rem; margin-bottom: 1rem;">
            <div style="display: flex; align-items: center; gap: 0.55rem; margin-bottom: 0.25rem;">
                <span style="font-size: 1.25rem;">🔐</span>
                <span class="lenai-title" style="font-weight: 800; font-size: 1.15rem; font-family: 'JetBrains Mono', monospace;">Account Sign In</span>
            </div>
            <div class="lenai-muted" style="font-size: 0.82rem; margin-bottom: 0.5rem;">
                Authenticate credentials configured in <code class="lenai-code-badge">Account Management.xlsx</code>.
            </div>
        </div>
        """, unsafe_allow_html=True)

        with st.form("workbench_login_form", clear_on_submit=False):
            default_user = st.query_params.get("user", "")
            uname_val = st.text_input("Username", value=default_user, placeholder="Enter username (e.g. achakrabort4, crakha1, admin)", key="input_uname")
            pass_val = st.text_input("Password", type="password", placeholder="Enter your password", key="input_pword")
            login_btn = st.form_submit_button("Sign In to LenAI", type="primary", use_container_width=True)

            if login_btn:
                if not uname_val.strip() or not pass_val.strip():
                    st.error("Please enter both username and password.")
                else:
                    authenticated = account_service.authenticate(uname_val.strip(), pass_val.strip())
                    if authenticated:
                        st.session_state["authenticated_user"] = authenticated
                        st.session_state["session_id"] = load_balancer.register_session(authenticated["username"], authenticated["name"], authenticated["role"])
                        audit_service.record_event(
                            username=authenticated["username"],
                            user_role=authenticated["role"],
                            event_type="login",
                            details="Streamlit portal sign in",
                        )
                        tool_registry.set_active_workspace(authenticated["workspace_path"])
                        st.session_state.pop("active_conv_id", None)
                        st.session_state.pop("loaded_conv_id", None)
                        st.session_state["messages"] = []
                        st.success(f"Welcome back, {authenticated['name']}!")
                        time.sleep(0.3)
                        st.rerun()
                    else:
                        st.error("Invalid username or password. Please verify credentials in 'Account Management.xlsx'.")

        st.caption("🔑 Forgot your password? Contact your Administrator to reset it via Account Management.")

# ---------------------------------------------------------
# AUTHENTICATION & MULTI-USER SESSION STATE (Account Management.xlsx)
# ---------------------------------------------------------
if not st.session_state.get("authenticated_user"):
    render_login_portal()
    st.stop()

current_user = st.session_state["authenticated_user"]
tool_registry.set_active_workspace(current_user["workspace_path"])
user_role = str(current_user.get("role", "User"))
is_admin = user_role.lower() == "admin"
curr_uname = current_user.get("username", "")

# Keep load_balancer session alive for active logged-in users
_active_sess_id = st.session_state.get("session_id")
if not _active_sess_id or not any(s.get("session_id") == _active_sess_id for s in load_balancer.get_active_sessions()):
    st.session_state["session_id"] = load_balancer.register_session(
        curr_uname or "user",
        current_user.get("name", curr_uname or "User"),
        user_role,
    )
else:
    load_balancer.update_activity(_active_sess_id)

# ---------------------------------------------------------
# SIDEBAR NAVIGATION & INFERENCE CONTROLS
# ---------------------------------------------------------
with st.sidebar:
    st.markdown("""
    <div style="display: flex; align-items: center; gap: 0.65rem; margin-bottom: 0.65rem;">
        <img src="/app/static/lenai_logo_sm.png" alt="LenAI Logo" style="width: 36px; height: 36px; border-radius: 50%; object-fit: cover; border: 1.5px solid rgba(248, 113, 113, 0.50); box-shadow: 0 0 12px rgba(239, 68, 68, 0.42); flex-shrink: 0;">
        <div>
            <div class="lenai-title" style="font-weight: 800; font-size: 1.05rem; line-height: 1.15; font-family: 'JetBrains Mono', monospace;">LenAI</div>
            <div class="lenai-muted" style="font-size: 0.72rem; font-weight: 500;">Your Intelligence. Your Way</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    _render_theme_switcher("sidebar_theme_selector")

    # User Profile & Workspace Card
    role_badge = "👑 Admin" if is_admin else "👤 User"
    badge_bg = theme_palette["role_badge_admin_bg"] if is_admin else theme_palette["role_badge_user_bg"]
    badge_color = theme_palette["role_badge_admin_fg"] if is_admin else theme_palette["role_badge_user_fg"]
    user_initials = "".join([part[0].upper() for part in current_user.get("name", "User").split()[:2]]) or "U"

    st.markdown(f"""
    <div class="lenai-card" style="padding: 0.75rem 0.85rem; margin-top: 0.45rem; margin-bottom: 0.65rem;">
        <div style="display: flex; align-items: center; gap: 0.65rem;">
            <div style="width: 36px; height: 36px; border-radius: 10px; background: linear-gradient(135deg, #06b6d4 0%, #7c3aed 100%); color: white; display: flex; align-items: center; justify-content: center; font-weight: 700; font-size: 0.85rem; box-shadow: 0 0 10px rgba(6, 182, 212, 0.35); flex-shrink: 0;">
                {user_initials}
            </div>
            <div style="flex-grow: 1; min-width: 0;">
                <div style="display: flex; align-items: center; justify-content: space-between; gap: 4px;">
                    <span class="lenai-title" style="font-weight: 700; font-size: 0.86rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">{current_user.get('name', 'User')}</span>
                    <span style="background: {badge_bg}; color: {badge_color}; border: 1px solid {badge_color}44; font-size: 0.68rem; font-weight: 700; padding: 2px 6px; border-radius: 5px; flex-shrink: 0;">{role_badge}</span>
                </div>
                <div class="lenai-muted" style="font-size: 0.72rem; margin-top: 1px; display: flex; align-items: center; gap: 4px;">
                    <span>@{current_user.get('username', 'user')}</span>
                    <span>•</span>
                    <span style="font-family: monospace; font-size: 0.68rem;">workspace/{current_user.get('username', 'user')}</span>
                </div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    def _start_new_chat_session() -> None:
        """Creates a fresh isolated conversation for the active user and switches to it."""
        target_model = st.session_state.get("selected_model_val", AUTO_MODEL_OPTION)
        new_conv_id = create_new_conversation("New Chat", target_model, user_id=curr_uname)
        st.session_state["active_conv_id"] = new_conv_id
        st.session_state["messages"] = []
        st.session_state["loaded_conv_id"] = new_conv_id
        st.session_state.pop("renaming_conv_id", None)
        st.session_state.pop("autoplay_video_key", None)
        st.rerun()

    # Action Row: + New Chat & Sign Out
    col_sn1, col_sn2 = st.columns([1.6, 1])
    with col_sn1:
        if st.button("➕ New Chat", key="sidebar_new_chat_btn", use_container_width=True, type="primary"):
            _start_new_chat_session()
    with col_sn2:
        if st.button("🚪 Log Out", key="btn_logout", use_container_width=True, help="Log out and return to login screen"):
            sess_id = st.session_state.get("session_id")
            if sess_id:
                load_balancer.unregister_session(sess_id)
            audit_service.record_event(
                username=curr_uname or "user",
                user_role=user_role,
                event_type="logout",
                details="Streamlit portal sign out",
            )
            st.session_state["authenticated_user"] = None
            st.session_state["session_id"] = None
            st.session_state.pop("active_conv_id", None)
            st.session_state.pop("loaded_conv_id", None)
            st.session_state["messages"] = []
            st.query_params.clear()
            st.rerun()

    # Module Navigation
    # Rule 1: Only Admin can access Account Management, Usage Audit & System Settings
    if is_admin:
        default_nav = ["💬 Chat", "🎬 Part Removal Videos", "📚 Lenovo Tips & Issues", "📜 SOPs & Policies", "👥 Account Management", "📊 Audit & Analytics"]
    else:
        default_nav = ["💬 Chat", "🎬 Part Removal Videos", "📚 Lenovo Tips & Issues", "📜 SOPs & Policies"]

    ALL_MODULE_PAGES = [
        "💬 Chat",
        "🎬 Part Removal Videos",
        "📚 Lenovo Tips & Issues",
        "📜 SOPs & Policies",
        "👥 Account Management" if is_admin else None,
        "📊 Audit & Analytics" if is_admin else None,
        "🧠 AI Tool Memory Hub" if is_admin else None,
        "💻 Autonomous Coding Agent",
        "👁️ Vision Multimodal",
        "⚙️ Diagnostics & Models" if is_admin else None,
    ]
    ALL_MODULE_PAGES = [p for p in ALL_MODULE_PAGES if p]
    show_all_modules = st.query_params.get("show_all") in ["1", "true"]
    nav_options = ALL_MODULE_PAGES if show_all_modules else default_nav

    req_page = st.query_params.get("page")
    page_idx = 0
    if req_page:
        for i, opt in enumerate(nav_options):
            if (
                req_page.lower() in opt.lower()
                or (req_page.lower() in ["prv", "video", "videos"] and "part removal" in opt.lower())
                or (req_page.lower() in ["kb", "tips", "lenovo"] and "lenovo" in opt.lower())
                or (req_page.lower() in ["sop", "sops", "policy", "policies"] and "sop" in opt.lower())
                or (req_page.lower() in ["more", "settings"] and is_admin and "account management" in opt.lower())
                or (req_page.lower() in ["chat", "studio"] and "chat" in opt.lower())
            ):
                page_idx = i
                break

    selected_page = st.radio(
        "Navigation",
        nav_options,
        index=page_idx,
        label_visibility="collapsed"
    )

    st.divider()

    # Fetch Conversations for History Panel (Isolated strictly per user, Rule 2 & 3)
    all_conversations = get_conversations(35, user_id=curr_uname)
    if not all_conversations:
        init_id = create_new_conversation("New Chat", model_names[0] if model_names else "gemma4:12b", user_id=curr_uname)
        st.session_state["active_conv_id"] = init_id
        all_conversations = get_conversations(35, user_id=curr_uname)

    req_conv = st.query_params.get("conv")
    if req_conv and any(c["id"] == req_conv for c in all_conversations):
        st.session_state["active_conv_id"] = req_conv

    if "active_conv_id" not in st.session_state or not any(c["id"] == st.session_state["active_conv_id"] for c in all_conversations):
        st.session_state["active_conv_id"] = all_conversations[0]["id"]
        st.session_state["messages"] = load_conversation_messages(st.session_state["active_conv_id"], user_id=curr_uname)
        st.session_state["loaded_conv_id"] = st.session_state["active_conv_id"]

    if "loaded_conv_id" not in st.session_state or st.session_state["loaded_conv_id"] != st.session_state["active_conv_id"]:
        st.session_state["messages"] = load_conversation_messages(st.session_state["active_conv_id"], user_id=curr_uname)
        st.session_state["loaded_conv_id"] = st.session_state["active_conv_id"]

    # Service Status Pills (Compact footer)
    st.markdown("##### 📡 System Status")
    if ollama_online:
        st.markdown('<span class="brand-pill pill-success">🟢 Ollama Online</span>', unsafe_allow_html=True)
    else:
        st.markdown('<span class="brand-pill pill-warning">🔴 Ollama Offline</span>', unsafe_allow_html=True)

    if not ollama_online:
        if st.button("▶ Start Ollama", use_container_width=True):
            with st.spinner("Booting local Ollama engine..."):
                run_async(ollama_service.start_service())
                st.rerun()

    # Live Auto Load Balancer Telemetry Card (Low-overhead 30s refresh so idle polling never stalls chat)
    @st.fragment(run_every="30s")
    def render_sidebar_balancer_widget():
        try:
            live_tele = get_live_telemetry(force_refresh=False)
            lb_profile = get_current_load_profile(live_tele)
            lb_tier_badge = lb_profile.get("badge", "⚡ Balanced")
            lb_tier_color = lb_profile.get("color", "#0284c7")
            lb_tele = lb_profile.get("telemetry", {})
            lb_cpu = lb_tele.get("cpu", {})
            lb_mem = lb_tele.get("memory", {})
            lb_accel = lb_tele.get("accelerator", {})
            lb_threads = lb_profile.get("optimal_threads", 4)
            lb_safe_ctx = lb_profile.get("max_safe_context", 4096)
            lb_ram_used = round(lb_mem.get("total_gb", 0) - lb_mem.get("available_gb", 0), 1)
            lb_vram_pct = lb_accel.get("vram_percent_used", 0.0)
            lb_gpu_util = lb_accel.get("gpu_util_percent", 0.0)

            gpu_line = f" • VRAM: <b>{lb_vram_pct:.1f}%</b>" if lb_vram_pct > 0 else ""
            if lb_gpu_util > 0:
                gpu_line += f" <span style='color: #059669;'>({lb_gpu_util:.0f}% GPU)</span>"

            st.markdown(f"""
            <div class="lenai-card" style="margin-top: 0.65rem; border-radius: 10px; padding: 0.55rem 0.75rem;">
                <div class="lenai-title" style="display: flex; justify-content: space-between; align-items: center; font-size: 0.74rem; font-weight: 700; margin-bottom: 3px;">
                    <span>⚡ Auto Balancer</span>
                    <span style="color: {lb_tier_color}; font-weight: 700;">{lb_tier_badge}</span>
                </div>
                <div class="lenai-muted" style="font-size: 0.71rem; line-height: 1.35;">
                    CPU: <b class="lenai-title">{lb_cpu.get('percent_used', 0.0)}%</b> • RAM: <b class="lenai-title">{lb_ram_used}/{lb_mem.get('total_gb', 0)} GB</b>{gpu_line}<br>
                    Allocation: <b style="color: #0284c7;">{lb_threads} Cores</b> • Safe Ctx: <b style="color: #9333ea;">{lb_safe_ctx} tok</b>
                </div>
            </div>
            """, unsafe_allow_html=True)
        except Exception:
            pass

    render_sidebar_balancer_widget()

    st.caption(f"🧠 {len(active_memories)} active memories injected into prompts")

# =========================================================
# REUSABLE SECTION RENDERERS (MEMORIES, TOOLS, DIAGNOSTICS)
# =========================================================
def render_memory_hub_section():
    st.markdown("#### 🧠 AI Tool Memory Hub")
    st.caption("Import, synchronize, and activate guidelines from ChatGPT, Claude, Cursor, Copilot, and Gemini into your local LLM inference.")

    cur_stored = load_memories()
    cur_active = [m for m in cur_stored if m["enabled"]]

    # Stats Row
    s1, s2, s3, s4 = st.columns(4)
    with s1:
        st.metric("Total Memories", len(cur_stored))
    with s2:
        st.metric("Active in Prompts", len(cur_active), delta=f"{len(cur_active)} active")
    with s3:
        unique_tools = len(set((m.get("source_tool") or "custom").lower() for m in cur_stored))
        st.metric("Connected AI Tools", unique_tools if cur_stored else 1)
    with s4:
        st.metric("Local Sync Status", "🟢 Synced with Ollama")

    st.markdown("---")

    # 1-Click Import Presets
    st.markdown("##### ⚡ 1-Click Quick Import Presets")
    presets = [
        {
            "tool": "chatgpt",
            "name": "ChatGPT Instructions",
            "desc": "Concise, typed code, architectural reasoning before diffs.",
            "content": "Always provide concise, production-ready code with type annotations.\nPrefer modern standard libraries over unnecessary external packages.\nExplain the architectural reasoning before providing code diffs."
        },
        {
            "tool": "claude",
            "name": "Claude Project Memory",
            "desc": "Clean Architecture, separation of concerns, and type safety.",
            "content": "Adhere to Clean Architecture principles.\nSeparate domain logic, controllers, and data storage access.\nTreat documentation and type safety as first-class citizens."
        },
        {
            "tool": "cursor",
            "name": "Cursor Rules",
            "desc": "Minimal non-destructive edits and explicit TypeScript types.",
            "content": "Never rewrite entire files when single function changes suffice.\nUse explicit TypeScript types instead of 'any'.\nEnsure all FastAPI endpoints have request and response Pydantic models."
        },
        {
            "tool": "copilot",
            "name": "GitHub Copilot Instructions",
            "desc": "Python 3.12+ strict typing, pytest suites, and SQLite WAL.",
            "content": "Python 3.12+ with strict typing and pytest suites.\nReact 18 with functional components, Tailwind utility classes, and TypeScript.\nSQLite with WAL mode and transaction isolation."
        }
    ]

    cols = st.columns(4)
    for i, p in enumerate(presets):
        with cols[i]:
            st.markdown(f"**{p['name']}**")
            st.caption(p["desc"])
            if st.button(f"Import {p['tool'].title()}", key=f"import_preset_{p['tool']}", use_container_width=True):
                new_id = str(uuid.uuid4())
                now = datetime.datetime.now().isoformat()
                db._execute_sync(
                    "INSERT INTO user_memories (id, key, content, source_tool, category, enabled, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 1, ?, ?)",
                    (new_id, f"{p['tool'].title()} Instructions", p["content"], p["tool"], "instructions", now, now)
                )
                load_memories.clear()
                st.toast(f"Imported {p['name']} successfully!", icon="🧠")
                st.rerun()

    st.markdown("---")

    # Add Custom Memory Form
    with st.expander("➕ Add Custom Memory Rule", expanded=False):
        with st.form("add_memory_form"):
            col_k, col_s, col_c = st.columns([2, 1, 1])
            with col_k:
                new_key = st.text_input("Memory Key / Title", placeholder="e.g. FastAPI Coding Guidelines")
            with col_s:
                new_source = st.selectbox("Source Tool", ["chatgpt", "claude", "cursor", "copilot", "gemini", "custom"])
            with col_c:
                new_cat = st.selectbox("Category", ["instructions", "rules", "persona", "tech_stack", "general"])
            
            new_content = st.text_area("Memory Content / Rules", placeholder="Type or paste memory guidelines here...", height=100)
            submit_mem = st.form_submit_button("Save to Memory Hub", type="primary")

            if submit_mem and new_key and new_content:
                new_id = str(uuid.uuid4())
                now = datetime.datetime.now().isoformat()
                db._execute_sync(
                    "INSERT INTO user_memories (id, key, content, source_tool, category, enabled, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 1, ?, ?)",
                    (new_id, new_key.strip(), new_content.strip(), new_source, new_cat, now, now)
                )
                load_memories.clear()
                st.toast(f"Added memory: {new_key}", icon="✅")
                st.rerun()

    # Stored Memories List
    st.markdown(f"##### 📚 Stored Memories ({len(cur_stored)})")
    if not cur_stored:
        st.info("No memories stored yet. Click one of the 1-click presets above to import guidelines!")
    else:
        for mem in cur_stored:
            with st.container():
                col_info, col_toggle, col_del = st.columns([5, 1, 1])
                with col_info:
                    status_dot = "🟢" if mem["enabled"] else "⚪"
                    source_tag = mem.get("source_tool", "custom").upper()
                    st.markdown(f"**{status_dot} {mem['key']}** `{source_tag}` `{mem.get('category', 'general')}`")
                    st.code(mem["content"], language="text")
                with col_toggle:
                    toggle_label = "Mute" if mem["enabled"] else "Activate"
                    if st.button(toggle_label, key=f"tog_{mem['id']}", use_container_width=True):
                        new_state = 0 if mem["enabled"] else 1
                        db._execute_sync("UPDATE user_memories SET enabled = ?, updated_at = ? WHERE id = ?", (new_state, datetime.datetime.now().isoformat(), mem["id"]))
                        load_memories.clear()
                        st.rerun()
                with col_del:
                    if st.button("Delete", key=f"del_mem_{mem['id']}", use_container_width=True):
                        db._execute_sync("DELETE FROM user_memories WHERE id = ?", (mem["id"],))
                        load_memories.clear()
                        st.rerun()


@st.cache_data(ttl=20)
def get_cached_recommendations_data(installed_names_tuple: tuple):
    return model_recommendation_service.get_recommendations(installed_models=list(installed_names_tuple))

def render_model_recommendations_section(models_list, key_prefix="rec", compact=False):
    """
    Renders an interactive, hardware-aware recommendation interface advising users
    which LLMs to download based on their CPU cores, host RAM, and GPU VRAM capacity.
    """
    installed_names = tuple(sorted([m.name for m in models_list]))
    rec_data = get_cached_recommendations_data(installed_names)
    spec = rec_data.system_spec
    primary = rec_data.primary_recommendation
    recs = rec_data.recommendations

    tier_color = "#059669" if spec.tier == "ULTRA" else ("#0284c7" if spec.tier == "BALANCED" else "#d97706")

    # Header Card
    st.markdown(
        f'<div class="lenai-subcard" style="padding: 0.85rem 1rem; margin-top: 0.5rem; margin-bottom: 0.85rem;">'
        f'<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.35rem;">'
        f'<span class="lenai-title" style="font-weight: 800; font-size: 0.92rem; display: flex; align-items: center; gap: 6px;">'
        f'💡 Hardware-Tuned LLM Advisor'
        f'</span>'
        f'<span class="lenai-code-badge" style="font-size: 0.72rem; font-weight: 700; color: {tier_color}; padding: 2px 8px; border-radius: 9999px;">'
        f'{spec.tier_badge}'
        f'</span>'
        f'</div>'
        f'<div class="lenai-muted" style="font-size: 0.78rem; line-height: 1.4;">'
        f'<b>Detected Hardware:</b> {spec.cpu_name} ({spec.cpu_cores} threads) • {spec.ram_total_gb:.1f} GB RAM ({spec.ram_available_gb:.1f} GB Free) • '
        f'<b>{spec.gpu_name}</b> ({spec.vram_gb:.1f} GB VRAM{" Unified" if spec.is_unified_memory else ""})'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    # 1. Primary Recommendation Hero Box
    if primary:
        col_hero1, col_hero2 = st.columns([3.2, 1.8])
        with col_hero1:
            hero_html = (
                f'<div class="lenai-card" style="border: 1.5px solid #10b981; border-radius: 8px; padding: 0.75rem 0.9rem; margin-bottom: 0.6rem;">'
                f'<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 2px;">'
                f'<span style="font-size: 0.72rem; font-weight: 700; color: #10b981; text-transform: uppercase; letter-spacing: 0.04em;">'
                f'★ #1 Top Recommendation For Your System'
                f'</span>'
                f'<span class="brand-pill pill-success" style="font-size: 0.7rem; padding: 1px 6px; border-radius: 4px;">'
                f'{primary.fit_badge}'
                f'</span>'
                f'</div>'
                f'<div style="display: flex; align-items: baseline; gap: 8px;">'
                f'<span class="lenai-title" style="font-size: 1rem; font-weight: 800;">{primary.name}</span>'
                f'<code class="lenai-code-badge" style="font-size: 0.78rem; padding: 1px 5px; border-radius: 4px;">{primary.tag}</code>'
                f'</div>'
                f'<div class="lenai-body" style="font-size: 0.78rem; margin-top: 3px; line-height: 1.35;">'
                f'<b>Why it fits:</b> {primary.reason}'
                f'</div>'
                f'<div class="lenai-muted" style="font-size: 0.72rem; margin-top: 5px;">'
                f'Size: <b>{primary.download_size}</b> • Mode: <b>{primary.execution_mode}</b>'
                f'</div>'
                f'</div>'
            )
            st.markdown(hero_html, unsafe_allow_html=True)
        with col_hero2:
            st.markdown("<div style='height: 4px;'></div>", unsafe_allow_html=True)
            if primary.is_installed:
                st.markdown(
                    f'<div class="pill-success" style="text-align: center; padding: 0.65rem 0.5rem; border-radius: 8px; font-weight: 700; font-size: 0.8rem;">'
                    f'✅ Already Installed<br><span style="font-size: 0.7rem; font-weight: 400;">Ready to chat</span>'
                    f'</div>',
                    unsafe_allow_html=True
                )
            else:
                if st.button(f"⚡ 1-Click Install Top Pick", key=f"{key_prefix}_hero_dl_{primary.tag}", type="primary", use_container_width=True):
                    model_download_manager.start_download(primary.tag)
                    st.success(f"Started downloading '{primary.tag}' in background!")
                    time.sleep(0.3)
                    st.rerun()

                if st.button(f"+ Add '{primary.tag}' to Queue", key=f"{key_prefix}_hero_q_{primary.tag}", use_container_width=True):
                    curr = parse_model_names(st.session_state.get("multi_pull_input", ""))
                    if primary.tag not in curr:
                        curr.append(primary.tag)
                        st.session_state["multi_pull_input"] = ", ".join(curr)
                    st.rerun()

    # 2. Categorized Recommendations Explorer
    with st.expander("🔍 Explore Recommended Models by Use-Case", expanded=not compact):
        cat_tabs = st.tabs([
            "🏆 Daily Driver",
            "💻 Coding & Dev",
            "🧠 Deep Reasoning",
            "⚡ Fast & Light",
            "👁️ Vision Multimodal"
        ])

        categories_map = [
            ("daily_driver", cat_tabs[0]),
            ("coding", cat_tabs[1]),
            ("reasoning", cat_tabs[2]),
            ("lightweight", cat_tabs[3]),
            ("vision", cat_tabs[4])
        ]

        for cat_key, tab_container in categories_map:
            with tab_container:
                cat_models = [r for r in recs if r.category == cat_key]
                if not cat_models:
                    st.info("No specific models in this category for this profile.")
                    continue

                for r in cat_models:
                    c_info, c_action = st.columns([3.3, 1.7])
                    with c_info:
                        installed_badge = " <span style='color: #10b981; font-size: 0.72rem; font-weight: 700;'>[Installed ✅]</span>" if r.is_installed else ""
                        st.markdown(
                            f"**{r.name}** (`{r.tag}`){installed_badge} &nbsp; "
                            f"<span class='brand-pill pill-indigo' style='font-size: 0.7rem; padding: 1px 5px; border-radius: 4px;'>{r.fit_badge}</span><br>"
                            f"<span class='lenai-muted' style='font-size: 0.78rem;'>{r.description}</span><br>"
                            f"<span style='font-size: 0.75rem; color: #0284c7;'><b>Hardware Fit:</b> {r.reason}</span><br>"
                            f"<span class='lenai-muted' style='font-size: 0.7rem;'>Download: {r.download_size} • Params: {r.parameter_size} • Mode: {r.execution_mode}</span>",
                            unsafe_allow_html=True
                        )
                    with c_action:
                        if r.is_installed:
                            st.button("✅ Installed", key=f"{key_prefix}_inst_{cat_key}_{r.tag}", disabled=True, use_container_width=True)
                        else:
                            btn_c1, btn_c2 = st.columns([1.2, 1])
                            with btn_c1:
                                if st.button("📥 Download", key=f"{key_prefix}_dl_{cat_key}_{r.tag}", type="primary", use_container_width=True):
                                    model_download_manager.start_download(r.tag)
                                    st.success(f"Queued '{r.tag}' for download!")
                                    time.sleep(0.3)
                                    st.rerun()
                            with btn_c2:
                                if st.button("+ Queue", key=f"{key_prefix}_q_{cat_key}_{r.tag}", use_container_width=True):
                                    curr = parse_model_names(st.session_state.get("multi_pull_input", ""))
                                    if r.tag not in curr:
                                        curr.append(r.tag)
                                        st.session_state["multi_pull_input"] = ", ".join(curr)
                                    st.rerun()
                    st.divider()


def render_diagnostics_section():
    st.markdown("#### ⚙️ Diagnostics & Engine Health")
    st.caption("Monitor host platform architecture, hardware acceleration, Ollama server, vector memory, and storage.")

    # 1. Host Platform & Compute Hardware Card
    sys_sum = get_cached_system_info()
    os_name = sys_sum.get("os_friendly", "Unknown OS")
    arch = sys_sum.get("architecture", "")
    cpu = sys_sum.get("cpu", {})
    mem = sys_sum.get("memory", {})
    accel = sys_sum.get("accelerator", {})

    col_h1, col_h2, col_h3 = st.columns(3)
    with col_h1:
        st.markdown(f"**Host OS:**\n{os_name} (`{arch}`)")
    with col_h2:
        st.markdown(f"**CPU Cores & Threads:**\n{cpu.get('logical_cores', 1)} Threads ({cpu.get('physical_cores', 1)} Cores)")
    with col_h3:
        st.markdown(f"**System RAM:**\n{mem.get('total_gb', 0)} GB Total ({mem.get('available_gb', 0)} GB Free)")

    adapters = sys_sum.get("detected_adapters", [])
    adapters_html = ""
    if adapters:
        adapter_badges = " ".join([f"<code class='lenai-code-badge' style='font-size: 0.78rem; margin-right: 4px;'>{a}</code>" for a in adapters])
        adapters_html = f"<div class='lenai-muted' style='margin-top: 6px; font-size: 0.82rem;'><b>Display Adapters:</b> {adapter_badges}</div>"

    accel_box_html = (
        f'<div class="lenai-subcard" style="padding: 0.75rem 1rem; margin-bottom: 1.25rem;">'
        f'<div><span class="lenai-title" style="font-weight: 600;">⚡ Primary Accelerator:</span> '
        f'<span style="color: #0284c7; font-weight: 600;">{accel.get("name", "CPU")}</span> — '
        f'<span class="lenai-muted" style="font-size: 0.88rem;">{accel.get("details", "")}</span></div>'
        f'{adapters_html}'
        f'</div>'
    )
    st.markdown(accel_box_html, unsafe_allow_html=True)

    # 2. Real-Time Resource Telemetry & Auto-Balancing Governor
    @st.fragment(run_every="6s")
    def render_live_resource_governor():
        live_tele = get_live_telemetry(force_refresh=False)
        lb_prof = get_current_load_profile(live_tele)
        lb_cpu_pct = live_tele.get("cpu", {}).get("percent_used", 0.0)
        lb_mem = live_tele.get("memory", {})
        lb_mem_pct = lb_mem.get("percent_used", 0.0)
        lb_avail_ram = lb_mem.get("available_gb", 0.0)

        accel = live_tele.get("accelerator", {})
        lb_vram_pct = accel.get("vram_percent_used", 0.0)
        total_vram = accel.get("total_vram_gb", 0.0)
        used_vram = accel.get("used_vram_gb", 0.0)
        free_vram = accel.get("free_vram_gb", 0.0)
        free_vram_mb = accel.get("free_vram_mb", 0.0)
        gpu_util_pct = accel.get("gpu_util_percent", 0.0)
        gpu_temp = accel.get("temperature_c", 0.0)

        head_c1, head_c2 = st.columns([3, 1])
        with head_c1:
            st.markdown("##### ⚡ Auto Load Balancer & Real-Time Resource Governor")
        with head_c2:
            st.markdown('<div style="text-align: right; padding-top: 4px;"><span class="brand-pill pill-success" style="font-size: 0.72rem;">🟢 Real-Time (2s)</span></div>', unsafe_allow_html=True)

        col_g1, col_g2, col_g3 = st.columns(3)
        with col_g1:
            st.metric("CPU Utilization", f"{lb_cpu_pct:.1f}%")
            st.progress(min(max(lb_cpu_pct / 100.0, 0.0), 1.0))
        with col_g2:
            st.metric("System RAM Used", f"{lb_mem_pct:.1f}%", f"{lb_avail_ram:.1f} GB Free", delta_color="off")
            st.progress(min(max(lb_mem_pct / 100.0, 0.0), 1.0))
        with col_g3:
            if total_vram > 0:
                if free_vram < 1.0 and free_vram_mb > 0:
                    free_lbl = f"{free_vram_mb:.0f} MB Free"
                else:
                    free_lbl = f"{free_vram:.1f} GB Free"

                vram_delta = f"{free_lbl} • {gpu_util_pct:.0f}% GPU"
            else:
                vram_delta = "Unified / CPU"

            st.metric("VRAM / Memory Load", f"{lb_vram_pct:.1f}%", vram_delta, delta_color="off")
            st.progress(min(max(lb_vram_pct / 100.0, 0.0), 1.0))

        vram_info = f"<b>Live VRAM:</b> {used_vram:.2f} / {total_vram:.2f} GB ({lb_vram_pct:.1f}%)" if total_vram > 0 else ""
        gpu_info = f" • <b>GPU Core:</b> {gpu_util_pct:.0f}%" if gpu_util_pct > 0 else ""
        temp_info = f" • <b>Temp:</b> {gpu_temp:.0f}°C" if gpu_temp > 0 else ""

        profile_card_html = (
            f'<div class="lenai-card" style="padding: 0.85rem 1.1rem; margin-top: 0.5rem; margin-bottom: 1.25rem;">'
            f'<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.35rem;">'
            f'<span class="lenai-title" style="font-weight: 700; font-size: 0.9rem;">'
            f'Active Balance Profile: <span style="color: {lb_prof["color"]};">{lb_prof["title"]}</span>'
            f'</span>'
            f'<span class="brand-pill pill-success" style="font-size: 0.75rem;">Automatic Balancing Active</span>'
            f'</div>'
            f'<div class="lenai-muted" style="font-size: 0.82rem; line-height: 1.45;">'
            f'{lb_prof["description"]}<br>'
            f'{vram_info}{gpu_info}{temp_info}'
            + (f'<br>' if vram_info else '')
            + f'<b>Auto-Allocated:</b> {lb_prof["optimal_threads"]} CPU Threads • Batch Size: {lb_prof["prompt_batch_size"]} • Safe Context Ceiling: {lb_prof["max_safe_context"]} tokens'
            f'</div>'
            f'</div>'
        )
        st.markdown(profile_card_html, unsafe_allow_html=True)

    render_live_resource_governor()

    col_d1, col_d2 = st.columns(2)

    with col_d1:
        st.markdown("##### 🤖 Ollama Engine")
        st.write(f"**Endpoint:** `{settings.ollama_base_url}`")
        st.write(f"**Status:** {'🟢 Online & Healthy' if ollama_online else '🔴 Unreachable'}")
        st.write(f"**Installed Models:** {len(models_list)}")
        
        if not ollama_online:
            if st.button("🚀 Start Ollama Engine", key="diag_start_ollama", type="primary"):
                with st.spinner("Booting local Ollama engine..."):
                    run_async(ollama_service.start_service())
                    st.rerun()

        # Installed models details table with Remove Model feature
        if models_list:
            with st.expander("📦 Installed Models Management", expanded=True):
                for m in models_list:
                    size_gb = round(getattr(m, "size", 0) / (1024**3), 2)
                    col_m_info, col_m_del = st.columns([3.6, 1.4])
                    with col_m_info:
                        st.markdown(f"• **`{m.name}`** <span style='color: #64748b; font-size: 0.82rem;'>({size_gb} GB)</span>", unsafe_allow_html=True)
                    with col_m_del:
                        with st.popover("🗑️ Remove", use_container_width=True):
                            st.write(f"Delete model **`{m.name}`**?")
                            st.caption(f"Frees {size_gb} GB from Ollama storage.")
                            if st.button("⚠️ Confirm Delete", key=f"del_confirm_{m.name}", type="primary", use_container_width=True):
                                try:
                                    run_async(ollama_service.delete_model(m.name))
                                    st.success(f"Model '{m.name}' removed.")
                                    get_cached_models.clear(); get_cached_engine_status.clear()
                                    time.sleep(0.3)
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"Failed to remove model: {e}")

        # Hardware-Aware Model Advisor
        render_model_recommendations_section(models_list, key_prefix="diag")

        # State tracking for multi-pull input
        if "multi_pull_input" not in st.session_state:
            st.session_state["multi_pull_input"] = ""

        # Quick-add pills for popular models
        st.markdown("<div style='font-size: 0.78rem; font-weight: 700; color: #64748b; margin-bottom: 4px; text-transform: uppercase; letter-spacing: 0.04em;'>⚡ Quick-Queue Popular Models (Click to Add):</div>", unsafe_allow_html=True)
        qcols = st.columns(6)
        quick_models = ["qwen2.5:14b", "llama3.2:latest", "deepseek-r1:14b", "gemma2:9b", "mistral:7b", "phi4:14b"]
        for i, qm in enumerate(quick_models):
            with qcols[i]:
                if st.button(f"+ {qm}", key=f"quick_model_{qm}", use_container_width=True):
                    current_models = parse_model_names(st.session_state["multi_pull_input"])
                    if qm not in current_models:
                        current_models.append(qm)
                        st.session_state["multi_pull_input"] = ", ".join(current_models)
                    st.rerun()

        # Multi-model pull form
        with st.form("pull_model_form"):
            new_model_name = st.text_input(
                "Install New Model(s) from Ollama Registry (Batch / Multiple Models Supported)",
                value=st.session_state.get("multi_pull_input", ""),
                placeholder="e.g. qwen2.5:14b, llama3.2:latest, mistral:7b (separated by commas, spaces, or newlines)",
                help="Enter one or multiple model tags separated by commas, spaces, or newlines to download simultaneously in parallel."
            )
            parsed_targets = parse_model_names(new_model_name)
            num_targets = len(parsed_targets)
            btn_label = f"📥 Pull {num_targets} Models in Parallel" if num_targets > 1 else "📥 Pull Model via Ollama"
            pull_btn = st.form_submit_button(btn_label, use_container_width=True)

        if pull_btn and parsed_targets:
            model_download_manager.start_multiple_downloads(parsed_targets)
            st.session_state["multi_pull_input"] = ""
            st.rerun()

        # Background Download Monitor (polls at 2s only while active downloads exist)
        _dl_poll_interval = "2s" if model_download_manager.get_active_jobs() else None
        @st.fragment(run_every=_dl_poll_interval)
        def render_download_progress_monitor():
            all_jobs = model_download_manager.get_all_active_or_recent_jobs()
            if not all_jobs:
                return

            active_jobs = [j for j in all_jobs if j["status"] == "downloading"]
            finished_jobs = [j for j in all_jobs if j["status"] in ["complete", "stopped", "error"]]

            st.write("")
            st.divider()

            # Clean native Streamlit header with count pills
            active_badge = f"<span class='brand-pill pill-indigo' style='font-size: 0.72rem; padding: 2px 8px; vertical-align: middle; margin-left: 6px;'>{len(active_jobs)} Active</span>" if active_jobs else ""
            finished_badge = f"<span class='brand-pill pill-success' style='font-size: 0.72rem; padding: 2px 8px; vertical-align: middle; margin-left: 6px;'>{len(finished_jobs)} Finished</span>" if finished_jobs else ""
            st.markdown(f"##### 📥 Background Model Downloads {active_badge} {finished_badge}", unsafe_allow_html=True)

            # Global action buttons when multiple downloads exist
            if len(all_jobs) > 1:
                c_all_stop, c_all_dism = st.columns([1, 1])
                with c_all_stop:
                    if active_jobs:
                        if st.button("⏹️ Stop All Active Downloads", key="btn_stop_all_dls", type="secondary", use_container_width=True):
                            model_download_manager.stop_all_downloads()
                            st.rerun()
                with c_all_dism:
                    if finished_jobs:
                        if st.button("✔ Dismiss All Finished", key="btn_dism_all_finished", type="primary", use_container_width=True):
                            model_download_manager.dismiss_all_finished()
                            get_cached_models.clear(); get_cached_engine_status.clear()
                            st.rerun()

            # Render individual progress card for each model
            for job in all_jobs:
                m_name = job["model"]
                st_val = job["status"]
                pct = job.get("percent", 0.0)
                detail = job.get("detail", "")
                is_ind = job.get("is_indeterminate", False)

                col_j_title, col_j_badge = st.columns([3.5, 1.5])
                with col_j_title:
                    st.markdown(f"📦 **`{m_name}`**")
                with col_j_badge:
                    if st_val == "downloading":
                        st.markdown("<div style='text-align: right;'><span class='brand-pill pill-indigo' style='font-size: 0.72rem; padding: 2px 8px;'>🔵 Downloading</span></div>", unsafe_allow_html=True)
                    elif st_val == "complete":
                        st.markdown("<div style='text-align: right;'><span class='brand-pill pill-success' style='font-size: 0.72rem; padding: 2px 8px;'>🟢 Complete</span></div>", unsafe_allow_html=True)
                    elif st_val == "stopped":
                        st.markdown("<div style='text-align: right;'><span class='brand-pill pill-warning' style='font-size: 0.72rem; padding: 2px 8px;'>🟠 Stopped</span></div>", unsafe_allow_html=True)
                    else:
                        st.markdown("<div style='text-align: right;'><span style='font-size: 0.72rem; padding: 2px 8px; border-radius: 9999px; background: var(--pill-error-bg); color: var(--pill-error-fg); font-weight: 700;'>🔴 Error</span></div>", unsafe_allow_html=True)

                if st_val == "downloading":
                    col_pb, col_stop = st.columns([4.0, 1.0])
                    with col_pb:
                        st.markdown(
                            render_winxp_progress_bar(
                                percent=pct,
                                status="downloading",
                                detail=detail,
                                is_indeterminate=is_ind
                            ),
                            unsafe_allow_html=True
                        )
                    with col_stop:
                        st.write("")
                        st.write("")
                        if st.button("⏹️ Stop", key=f"stop_dl_btn_{m_name}", type="secondary", use_container_width=True):
                            model_download_manager.stop_download(m_name)
                            st.rerun()

                elif st_val == "complete":
                    col_pb, col_ack = st.columns([4.0, 1.0])
                    with col_pb:
                        st.markdown(
                            render_winxp_progress_bar(
                                percent=100.0,
                                status="complete",
                                detail=f"Model '{m_name}' successfully installed and ready for inference.",
                                is_indeterminate=False
                            ),
                            unsafe_allow_html=True
                        )
                    with col_ack:
                        st.write("")
                        st.write("")
                        if st.button("✔ Dismiss", key=f"ack_dl_btn_{m_name}", type="primary", use_container_width=True):
                            model_download_manager.dismiss_job(m_name)
                            get_cached_models.clear(); get_cached_engine_status.clear()
                            st.rerun()

                elif st_val == "stopped":
                    col_pb, col_ack = st.columns([4.0, 1.0])
                    with col_pb:
                        st.markdown(
                            render_winxp_progress_bar(
                                percent=pct,
                                status="stopped",
                                detail=f"Download stopped by user ({pct:.1f}%).",
                                is_indeterminate=False
                            ),
                            unsafe_allow_html=True
                        )
                    with col_ack:
                        st.write("")
                        st.write("")
                        if st.button("✕ Dismiss", key=f"dismiss_stopped_{m_name}", use_container_width=True):
                            model_download_manager.dismiss_job(m_name)
                            st.rerun()

                elif st_val == "error":
                    col_err, col_ack = st.columns([4.0, 1.0])
                    with col_err:
                        st.error(f"❌ Failed to download '{m_name}': {job.get('error', 'Unknown error')}")
                    with col_ack:
                        if st.button("✕ Dismiss", key=f"dismiss_err_{m_name}", use_container_width=True):
                            model_download_manager.dismiss_job(m_name)
                            st.rerun()

        render_download_progress_monitor()

    with col_d2:
        st.markdown("##### 🛡️ LenAI Engine Health")
        st.write(f"**Chat & Inference:** 🟢 Online (`{selected_model}`)")
        st.write(f"**Web Search Engine:** {'🟢 Online & Active' if settings.enable_web_search else '🟠 Offline / Privacy Mode'}")
        st.write(f"**Active Workspace:** `{settings.workspace_root.name}`")
        st.write(f"**Local Database:** `Connected (SQLite WAL Mode)`")
        st.info("💡 LenAI is optimized for high-speed local inference, autonomous coding, report synthesis, and live web search.")

    st.markdown("---")
    st.markdown("##### 💾 Storage & Data Persistence")
    col_s1, col_s2 = st.columns(2)
    with col_s1:
        st.markdown(f"**SQLite Database Path:**\n`{settings.db_path}`")
    with col_s2:
        st.markdown(f"**Workspace Root:**\n`{settings.workspace_root}`")


# ---------------------------------------------------------
# TOP BRAND BANNER
# ---------------------------------------------------------
active_dls = model_download_manager.get_active_jobs()
if len(active_dls) == 1:
    active_dl_html = f'<span class="brand-pill pill-indigo">⬇️ Downloading {active_dls[0]["model"]} ({active_dls[0]["percent"]:.0f}%)</span>'
elif len(active_dls) > 1:
    models_summary = ", ".join(f'{d["model"]} ({d["percent"]:.0f}%)' for d in active_dls[:2])
    extra = f" +{len(active_dls)-2}" if len(active_dls) > 2 else ""
    active_dl_html = f'<span class="brand-pill pill-indigo">⬇️ Downloading {len(active_dls)} models: {models_summary}{extra}</span>'
else:
    active_dl_html = ""

brand_banner_html = (
    '<div class="brand-container">'
    '<div style="display: flex; align-items: center; gap: 0.85rem;">'
    '<img src="/app/static/lenai_logo_sm.png" alt="LenAI Logo" style="width: 40px; height: 40px; border-radius: 50%; box-shadow: 0 0 14px rgba(239, 68, 68, 0.45); border: 1.5px solid rgba(248, 113, 113, 0.50); object-fit: cover;">'
    '<div>'
    '<div class="brand-title">'
    '<span class="lenai-brand-grad" style="font-weight: 800; letter-spacing: -0.01em; white-space: nowrap;">LenAI – Your Intelligence. Your Way</span>'
    '<span class="brand-pill pill-success">100% Private</span>'
    f'<span class="brand-pill pill-indigo">{selected_model}</span>'
    f'{active_dl_html}'
    '</div>'
    '<p class="lenai-muted" style="font-size: 0.8rem; margin: 0.2rem 0 0 0;">'
    'Your Intelligence. Your Way with air-gapped reasoning, autonomous coding agents, executive reports, and memory sync.'
    '</p>'
    '</div>'
    '</div>'
    '<div style="display: flex; gap: 0.5rem; align-items: center; flex-wrap: wrap;">'
    f'<span class="brand-pill pill-indigo">🧠 {len(active_memories)} Memories Active</span>'
    f'<span class="brand-pill pill-success">{"🟢 Neural Core Ready" if ollama_online else "🔴 Core Offline"}</span>'
    '</div>'
    '</div>'
)
st.markdown(brand_banner_html, unsafe_allow_html=True)

# =========================================================

def _format_compact_number(val: int) -> str:
    if val >= 1_000_000:
        return f"{val / 1_000_000:.1f}M"
    if val >= 1_000:
        return f"{val / 1_000:.1f}K"
    return str(val)


def render_admin_audit_dashboard(key_prefix: str = "audit", show_title: bool = True):
    """
    Admin-only Usage Audit & Analytics Dashboard.
    Tracks active users, adoption, logins, feature/model utilization, latency, and audit events.
    """
    if current_user.get("role", "").lower() != "admin":
        st.warning("⚠️ Access Restricted: Only Admin accounts can access Usage Audit & Analytics (Rule 1).")
        st.stop()

    import pandas as pd
    import altair as alt

    if show_title:
        st.markdown("### 📊 Usage Audit & User Analytics Dashboard")
        st.caption("Track application adoption, active users, feature usage, model distribution, latency, and security audit trail.")

    # Top filter & export bar
    ctl_col1, ctl_col2, ctl_col3 = st.columns([2.2, 1.0, 1.4])
    window_map = {
        "Last 24 Hours": 1,
        "Last 7 Days": 7,
        "Last 30 Days": 30,
        "All Time": None,
    }
    with ctl_col1:
        selected_window = st.selectbox(
            "Audit Timeframe",
            options=list(window_map.keys()),
            index=2,
            key=f"{key_prefix}_window_select",
        )
    with ctl_col2:
        st.markdown("<div style='height: 27px;'></div>", unsafe_allow_html=True)
        if st.button("🔄 Refresh", key=f"{key_prefix}_refresh_btn", use_container_width=True):
            st.rerun()

    users = account_service.get_all_users(include_passwords=False)
    active_sess = load_balancer.get_active_sessions()
    analytics = audit_service.get_dashboard_analytics(
        days=window_map[selected_window],
        users=users,
        active_sessions=active_sess,
        event_limit=200,
    )
    summary = analytics["summary"]
    per_user = analytics["per_user_stats"]
    daily_rows = analytics["daily_activity"]
    model_rows = analytics["model_usage"]
    recent_events = analytics["recent_events"]

    with ctl_col3:
        st.markdown("<div style='height: 27px;'></div>", unsafe_allow_html=True)
        csv_bytes = audit_service.export_audit_csv(recent_events, per_user)
        st.download_button(
            label="📥 Export Audit CSV",
            data=csv_bytes,
            file_name=f"lenai_usage_audit_{datetime.datetime.now().strftime('%Y%m%d_%H%M')}.csv",
            mime="text/csv",
            key=f"{key_prefix}_export_csv",
            use_container_width=True,
        )

    # Row 1: User Adoption KPIs ("How many users are using this app?")
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.metric(
            "Registered Accounts",
            summary["registered_users_count"],
            help="Total accounts configured in Account Management.xlsx",
        )
    with k2:
        st.metric(
            "Users Using App (All-Time)",
            summary["lifetime_active_users"],
            delta=f"{summary['adoption_rate_pct']}% adoption",
            delta_color="off",
            help="Unique users with recorded logins, prompts, or active sessions",
        )
    with k3:
        st.metric(
            f"Active Users ({selected_window})",
            summary["active_users_in_period"],
            help="Unique users active in the selected audit timeframe",
        )
    with k4:
        st.metric(
            "Currently Online",
            summary["online_users_count"],
            delta=f"{summary['active_sessions_count']} session(s)",
            delta_color="off",
        )

    # Row 2: Activity & Performance KPIs
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.metric(
            "Tracked Prompts & Actions",
            summary["total_actions"],
            delta=f"{summary['total_saved_conversations']} saved chats",
            delta_color="off",
        )
    with m2:
        st.metric("Sign-Ins (Window)", summary["total_logins"])
    with m3:
        st.metric("Estimated Tokens", _format_compact_number(summary["total_tokens_est"]))
    with m4:
        st.metric(
            "Avg Response Latency",
            f"{summary['avg_latency_ms']} ms" if summary["avg_latency_ms"] > 0 else "—",
            delta=f"{summary['error_rate_pct']}% error rate",
            delta_color="off",
        )

    st.markdown("---")

    # Charts Row 1: Daily Trend + Usage by User
    c_chart1, c_chart2 = st.columns(2)
    with c_chart1:
        st.markdown("##### 📈 Daily Activity & Active Users")
        if daily_rows:
            df_daily = pd.DataFrame(daily_rows)
            chart_daily = (
                alt.Chart(df_daily)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, color=theme_palette["chart_bar_primary"])
                .encode(
                    x=alt.X("Date:N", title="Date", axis=alt.Axis(labelColor=theme_palette["chart_axis_label"], titleColor=theme_palette["chart_axis_title"])),
                    y=alt.Y("Actions:Q", title="Prompts & Actions", axis=alt.Axis(labelColor=theme_palette["chart_axis_label"], titleColor=theme_palette["chart_axis_title"], gridColor=theme_palette["chart_grid"])),
                    tooltip=["Date:N", "Actions:Q", "Logins:Q", "Unique Users:Q", "Est. Tokens:Q"],
                )
                .properties(height=250)
                .configure(background="transparent")
                .configure_view(strokeWidth=0)
            )
            st.altair_chart(chart_daily, use_container_width=True)
        else:
            st.info("No usage activity recorded in this timeframe yet. Send a chat message or sign in to generate live trend data.")

    with c_chart2:
        st.markdown("##### 👤 Activity Volume by User")
        df_users = pd.DataFrame(per_user)
        if not df_users.empty:
            df_users["Total Activity"] = df_users["Usage Actions"] + df_users["Logins"]
            chart_users = (
                alt.Chart(df_users)
                .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
                .encode(
                    x=alt.X("Total Activity:Q", title="Total Interactions (Actions + Logins)", axis=alt.Axis(labelColor=theme_palette["chart_axis_label"], titleColor=theme_palette["chart_axis_title"], gridColor=theme_palette["chart_grid"])),
                    y=alt.Y("Username:N", sort="-x", title="User", axis=alt.Axis(labelColor=theme_palette["chart_axis_title"], titleColor=theme_palette["chart_axis_title"])),
                    color=alt.Color("Status:N", scale=alt.Scale(
                        domain=["🟢 Online", "🔵 Active User", "⚪ Unused"],
                        range=["#10b981", theme_palette["chart_bar_secondary"], "#64748b"]
                    ), legend=alt.Legend(orient="bottom", title=None, columns=3, labelColor=theme_palette["chart_axis_title"])),
                    tooltip=["Name:N", "Username:N", "Status:N", "Logins:Q", "Usage Actions:Q", "Prompts History:Q", "Est. Tokens:Q"],
                )
                .properties(height=250)
                .configure(background="transparent")
                .configure_view(strokeWidth=0)
            )
            st.altair_chart(chart_users, use_container_width=True)

    # Charts Row 2: Model Usage Distribution
    st.markdown("##### 🤖 Model Usage Distribution")
    if model_rows:
        df_models = pd.DataFrame(model_rows)
        chart_models = (
            alt.Chart(df_models)
            .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4, color=theme_palette["chart_bar_secondary"])
            .encode(
                x=alt.X("Requests:Q", title="Requests / Chats", axis=alt.Axis(labelColor=theme_palette["chart_axis_label"], titleColor=theme_palette["chart_axis_title"], gridColor=theme_palette["chart_grid"])),
                y=alt.Y("Model:N", sort="-x", title="", axis=alt.Axis(labelColor=theme_palette["chart_axis_title"])),
                tooltip=["Model:N", "Requests:Q", "Est. Tokens:Q", "Avg Latency (ms):Q"],
            )
            .properties(height=220)
            .configure(background="transparent")
            .configure_view(strokeWidth=0)
        )
        st.altair_chart(chart_models, use_container_width=True)
    else:
        st.info("No model usage recorded yet.")

    st.markdown("---")

    # Per-User Adoption & Usage Audit Table
    st.markdown("##### 👥 User Adoption & Usage Breakdown")
    u_filter = st.radio(
        "Filter Accounts",
        options=["All Users", "Active / Using App", "Unused Accounts"],
        horizontal=True,
        key=f"{key_prefix}_user_filter",
    )
    filtered_user_rows = []
    for u in per_user:
        if u_filter == "Active / Using App" and not u["has_used"]:
            continue
        if u_filter == "Unused Accounts" and u["has_used"]:
            continue
        filtered_user_rows.append({
            "Name": u["Name"],
            "Username": u["Username"],
            "Role": u["Role"],
            "Status": u["Status"],
            "Logins": u["Logins"],
            "Tracked Actions": u["Usage Actions"],
            "Saved Chats": u["Saved Chats"],
            "Prompt History": u["Prompts History"],
            "Est. Tokens": u["Est. Tokens"],
            "Avg Latency (ms)": u["Avg Latency (ms)"],
            "Errors": u["Errors"],
            "Top Model": u["Top Model"],
            "Last Active": u["Last Active"],
        })
    if filtered_user_rows:
        st.dataframe(filtered_user_rows, use_container_width=True, hide_index=True)
    else:
        st.info("No accounts match the selected filter.")

    # Recent Audit Trail
    with st.expander("🧾 Detailed Audit Event Trail", expanded=False):
        if recent_events:
            fc1, fc2, fc3 = st.columns(3)
            ev_users = sorted({str(e.get("username", "")) for e in recent_events if e.get("username")})
            ev_types = sorted({str(e.get("event_type", "")) for e in recent_events if e.get("event_type")})
            with fc1:
                sel_u = st.selectbox("User", ["All"] + ev_users, key=f"{key_prefix}_log_user")
            with fc2:
                sel_t = st.selectbox("Event Type", ["All"] + ev_types, key=f"{key_prefix}_log_type")
            with fc3:
                sel_s = st.selectbox("Status", ["All", "success", "error"], key=f"{key_prefix}_log_status")

            trail_rows = []
            for ev in recent_events:
                if sel_u != "All" and ev.get("username") != sel_u:
                    continue
                if sel_t != "All" and ev.get("event_type") != sel_t:
                    continue
                if sel_s != "All" and ev.get("status") != sel_s:
                    continue
                trail_rows.append({
                    "Timestamp": str(ev.get("created_at", ""))[:19].replace("T", " "),
                    "User": f"@{ev.get('username', '')}",
                    "Role": ev.get("user_role", ""),
                    "Event": ev.get("event_type", ""),
                    "Model": ev.get("model_used") or "—",
                    "Tokens": ev.get("tokens_est", 0),
                    "Latency (ms)": ev.get("duration_ms", 0),
                    "Status": ev.get("status", ""),
                    "Details": ev.get("details", ""),
                })
            if trail_rows:
                st.dataframe(trail_rows, use_container_width=True, hide_index=True)
            else:
                st.info("No audit events match the selected filters.")
        else:
            st.info("No detailed audit events recorded yet. Logins, chats, reports, coding runs, searches, and admin actions will appear here automatically.")


def _collect_kb_assets(kb_matches: List[Dict[str, Any]], max_images: int = 3) -> List[Dict[str, str]]:
    """Collects unique existing extracted SOP image files and data URIs attached to matched KB records."""
    import base64
    out: List[Dict[str, str]] = []
    seen_paths: set = set()
    for idx, item in enumerate(kb_matches, start=1):
        for ast_item in item.get("assets", []) or []:
            p = str(ast_item.get("path") or "").strip()
            if p and p not in seen_paths and os.path.exists(p):
                seen_paths.add(p)
                fmt = str(ast_item.get("format") or "png").lower()
                mime = "image/jpeg" if fmt in ("jpg", "jpeg") else f"image/{fmt}"
                try:
                    raw_b = Path(p).read_bytes()
                    data_uri = f"data:{mime};base64,{base64.b64encode(raw_b).decode('utf-8')}"
                except Exception:
                    data_uri = ""
                out.append({
                    "path": p,
                    "data_uri": data_uri,
                    "caption": f"[KB-{idx}] {item.get('title', 'SOP Image')[:90]} ({item.get('source_file', '')})",
                })
                if len(out) >= max_images:
                    return out
    return out


def _build_kb_citations_markdown(
    kb_matches: List[Dict[str, Any]],
    max_items: int = 6,
    video_bundle: Optional[Dict[str, Any]] = None,
) -> str:
    """Builds concise clickable citation footer referencing matched internal Lenovo resources."""
    if not kb_matches and not video_bundle:
        return ""
    c_lines: List[str] = []
    if kb_matches:
        c_lines.append(f"\n\n---\n**📚 Lenovo Tips & Resources Citations ({min(len(kb_matches), max_items)} match(es)):**")
        for idx, item in enumerate(kb_matches[:max_items], start=1):
            bits = [f"`{item.get('source_file', '')}`"]
            if item.get("issue_code"):
                bits.append(f"ID `{item['issue_code']}`")
            if item.get("machine_types"):
                bits.append(f"MT `{item['machine_types']}`")
            if item.get("fru_parts"):
                bits.append(f"FRU `{item['fru_parts']}`")
            if item.get("pd_code"):
                bits.append(f"PD `{item['pd_code']}`")
            if item.get("confirmed_qi"):
                bits.append(f"Confirmed QI: {item['confirmed_qi']}")
            links = item.get("links") or []
            link_md = ""
            if links and links[0].get("url"):
                resolved_u = _rewrite_support_url_for_display(links[0]["url"])
                link_md = f" — [Open Reference]({resolved_u})"
            c_lines.append(f"- **[KB-{idx}]** {item.get('title', 'Tip')} ({' • '.join(bits)}){link_md}")
    if video_bundle:
        if not c_lines:
            c_lines.append("\n\n---")
        rec = video_bundle.get("recommended_video")
        if rec and rec.get("url"):
            sol_lbl = video_bundle.get("solution_id") or "Video Guide"
            res_url = video_bundle.get("resolved_url") or rec["url"]
            c_lines.append(
                f"\n- **🎬 Redirected Video Stream ({sol_lbl}):** "
                f"[▶ Play {rec['title']}]({rec['url']}) • [Support Page]({res_url})"
            )
        elif video_bundle.get("resolved_url") or video_bundle.get("original_url"):
            sol_lbl = video_bundle.get("solution_id") or "Video Guide"
            res_url = video_bundle.get("resolved_url") or video_bundle.get("original_url")
            entry_t = video_bundle.get("entry_title") or "Lenovo Video Guide"
            c_lines.append(
                f"\n- **🎬 Video Guide Reference ({sol_lbl}):** [{entry_t}]({res_url})"
            )
        for man in (video_bundle.get("manuals") or [])[:2]:
            if man.get("url"):
                c_lines.append(f"- **📘 Hardware Maintenance Manual:** [{man.get('title', 'HMM PDF')}]({man['url']})")
    return "\n".join(c_lines)


def _format_kb_offline_fallback(
    query: str,
    kb_matches: List[Dict[str, Any]],
    video_bundle: Optional[Dict[str, Any]] = None,
) -> str:
    """Formats structured Lenovo KB troubleshooting cards when local LLM is offline or skipped."""
    if not kb_matches and not (video_bundle and video_bundle.get("videos")):
        return f"No matching records found in `Tips & Resources` for `{query}`."
    lines = [f"### 📚 Lenovo Tips & Resources Matches for: `{query}`\n"]
    if video_bundle and video_bundle.get("recommended_video"):
        rec = video_bundle["recommended_video"]
        lines.append(
            f"**🎬 Matched Part Removal Video:** **{rec.get('title', 'Video')}** "
            f"([▶ Direct Video]({rec.get('url', '')}) • [Redirected Support Page]({video_bundle.get('resolved_url', '')}))\n"
        )
        if video_bundle.get("videos"):
            lines.append(f"- **Available Component Videos ({len(video_bundle['videos'])}):** " + ", ".join(v.get("title", "") for v in video_bundle["videos"][:12]) + (" ..." if len(video_bundle["videos"]) > 12 else ""))
        for man in (video_bundle.get("manuals") or [])[:2]:
            lines.append(f"- **Hardware Maintenance Manual:** [{man.get('title', 'HMM PDF')}]({man.get('url', '')})")
        lines.append("")
    for idx, item in enumerate(kb_matches[:6], start=1):
        lines.append(f"#### [KB-{idx}] {item.get('title', 'Untitled')} ({item.get('source_label', '')})")
        meta = []
        if item.get("model_names"):
            meta.append(f"**Models:** {item['model_names'][:180]}")
        if item.get("machine_types"):
            meta.append(f"**MT:** `{item['machine_types']}`")
        if item.get("confirmed_qi"):
            meta.append(f"**Confirmed QI:** {item['confirmed_qi']}")
        if item.get("issue_status"):
            meta.append(f"**Status:** {item['issue_status']}")
        if meta:
            lines.append(" • ".join(meta) + "\n")
        if item.get("root_cause"):
            lines.append(f"- **Root Cause:** {item['root_cause']}")
        if item.get("resolution"):
            lines.append(f"- **Resolution / Tip:** {item['resolution']}")
        parts = [
            f"`{lbl}: {item[k]}`"
            for lbl, k in [("FRU", "fru_parts"), ("Buffer", "buffer_parts"), ("PD", "pd_code"), ("QDTS", "qdts_code")]
            if item.get(k)
        ]
        if parts:
            lines.append("- **Parts & Codes:** " + " • ".join(parts))
        for lk in item.get("links") or []:
            if lk.get("url"):
                lines.append(f"- **Link:** [{lk.get('label', 'Reference Link')}]({_rewrite_support_url_for_display(lk['url'])})")
        lines.append(f"- **Source:** `{item.get('source_file', '')}` ({item.get('sheet_name', '')}, Row {item.get('row_number', '')})\n")
    return "\n".join(lines)


from app.services.lenovo_kb_service import (
    KB_VIDEO_INTENT_RE as _KB_VIDEO_INTENT_RE,
    KB_VIDEO_META_COMMENT_RE as _KB_VIDEO_META_COMMENT_RE,
    LENOVO_SOLUTION_URL_RE as _LENOVO_SOLUTION_URL_RE,
    DIRECT_VIDEO_LINK_RE as _DIRECT_VIDEO_LINK_RE,
    extract_kb_video_meta_from_text as _extract_kb_video_meta_svc,
    find_kb_video_targets as _find_kb_video_targets,
    is_video_only_kb_entry as _is_video_only_kb_entry,
    resolve_chat_kb_videos as _resolve_chat_kb_videos_svc,
    rewrite_support_url_for_display as _rewrite_support_url_for_display,
)


def _ensure_kb_video_resolver():
    """Ensures `lenovo_kb_service` exposes `resolve_solution_videos` even in hot-reloaded workers."""
    global lenovo_kb_service
    if not hasattr(lenovo_kb_service, "resolve_solution_videos"):
        import importlib
        import app.services.lenovo_kb_service as _kb_mod
        importlib.reload(_kb_mod)
        lenovo_kb_service = _kb_mod.lenovo_kb_service
    return lenovo_kb_service


def _resolve_chat_kb_videos(
    query: str,
    kb_matches: List[Dict[str, Any]],
    require_video_intent: bool = True,
) -> Optional[Dict[str, Any]]:
    """Delegates to backend KB video resolver using the hot-reloaded service instance."""
    return _resolve_chat_kb_videos_svc(
        query,
        kb_matches,
        require_video_intent=require_video_intent,
        svc=_ensure_kb_video_resolver(),
    )


def _format_resolved_video_llm_context(video_bundle: Dict[str, Any]) -> str:
    """Formats resolved direct video URLs and manuals into the LLM system prompt."""
    if not video_bundle:
        return ""
    lines = [
        "### Resolved Part Removal Video Stream (Already Verified & Auto-Playing Inline):",
        f"- **Model / Guide:** {video_bundle.get('entry_title', 'Lenovo Part Removal Video')}",
        f"- **Redirected Page:** {video_bundle.get('resolved_url', video_bundle.get('original_url', ''))}",
    ]
    rec = video_bundle.get("recommended_video")
    if rec:
        lines.append(f"- **Auto-Selected Video:** `{rec.get('title', 'Video')}` -> {rec.get('url', '')}")
    vids = video_bundle.get("videos") or []
    if vids:
        sample = ", ".join(v.get("title", "") for v in vids[:15] if v.get("title"))
        lines.append(f"- **All Extracted Part Videos ({len(vids)} total):** {sample}")
    for man in (video_bundle.get("manuals") or [])[:2]:
        lines.append(f"- **Hardware Maintenance Manual (PDF):** {man.get('title', 'HMM')} -> {man.get('url', '')}")
    lines.append(
        "- **Instruction:** Tell the user directly which component video was matched and is now playing below the response, list a few helpful prerequisite steps if relevant (e.g., disable built-in battery / ESD precaution), and do NOT say you cannot open links or play videos."
    )
    return "\n".join(lines)


def _build_kb_video_metadata_comment(video_bundle: Optional[Dict[str, Any]]) -> str:
    """Embeds a tiny invisible JSON comment so chat messages preserve playable video metadata across reruns/reloads."""
    if not video_bundle or not (video_bundle.get("resolved_url") or video_bundle.get("original_url")):
        return ""
    payload = {
        "entry_title": str(video_bundle.get("entry_title") or "")[:120],
        "solution_id": str(video_bundle.get("solution_id") or "")[:32],
        "original_url": str(video_bundle.get("original_url") or "")[:240],
        "resolved_url": str(video_bundle.get("resolved_url") or "")[:240],
        "query_hint": str(video_bundle.get("query_hint") or "")[:180],
    }
    rec = video_bundle.get("recommended_video") or {}
    if rec.get("url"):
        payload["recommended_url"] = str(rec["url"])[:320]
        payload["recommended_title"] = str(rec.get("title") or "")[:120]
    return "\n\n<!-- kb_video_meta:" + json.dumps(payload, separators=(",", ":")) + " -->"


def _strip_kb_video_meta_comment(content: str) -> str:
    return _KB_VIDEO_META_COMMENT_RE.sub("", content or "").strip()


def _extract_kb_video_meta_from_text(content: str, user_prompt: str = "") -> Optional[Dict[str, Any]]:
    """Extracts persisted video bundle metadata from saved assistant markdown only when a video was requested."""
    return _extract_kb_video_meta_svc(
        content,
        user_prompt=user_prompt,
        svc=_ensure_kb_video_resolver(),
    )


def _render_kb_video_player(
    bundle_or_meta: Dict[str, Any],
    key_prefix: str,
    autoplay: bool = False,
) -> None:
    """Renders an interactive inline HTML5/YouTube video player with component switcher."""
    if not bundle_or_meta:
        return

    videos = list(bundle_or_meta.get("videos") or [])
    manuals = list(bundle_or_meta.get("manuals") or [])
    resolved_url = bundle_or_meta.get("resolved_url") or bundle_or_meta.get("original_url") or ""
    best_idx = int(bundle_or_meta.get("best_index") or 0)
    err_msg = str(bundle_or_meta.get("error") or "")

    # Re-hydrate full part list dynamically if loaded from DB history (hits 1-hour cache in <1ms when warm)
    if not videos and resolved_url:
        try:
            svc = _ensure_kb_video_resolver()
            res = svc.resolve_solution_videos(
                resolved_url,
                query_hint=str(bundle_or_meta.get("query_hint") or ""),
            )
            videos = res.get("videos") or []
            manuals = res.get("manuals") or manuals
            best_idx = int(res.get("best_index") or 0)
            resolved_url = res.get("resolved_url") or resolved_url
            err_msg = str(res.get("error") or "")
        except Exception:
            pass

    if not videos and bundle_or_meta.get("recommended_url"):
        videos = [{
            "title": bundle_or_meta.get("recommended_title") or "Part Removal Video",
            "url": bundle_or_meta["recommended_url"],
            "video_type": "mp4",
            "action_type": "removal",
        }]
        best_idx = 0

    entry_title = bundle_or_meta.get("entry_title") or "Lenovo Part Removal Video"
    sol_id = bundle_or_meta.get("solution_id") or ""
    sol_badge = f" (`{sol_id}`)" if sol_id else ""

    if videos:
        with st.container(border=True):
            st.markdown(f"**🎬 {entry_title}{sol_badge} — Auto-Matched Video Player**")
            if len(videos) > 1:
                safe_default = best_idx if 0 <= best_idx < len(videos) else 0
                sel_idx = st.selectbox(
                    f"Component Video ({len(videos)} part videos on this page)",
                    options=list(range(len(videos))),
                    index=safe_default,
                    format_func=lambda i: (
                        f"▶ {videos[i].get('title', 'Video')} "
                        f"[{str(videos[i].get('action_type', 'guide')).title()}]"
                    ),
                    key=f"{key_prefix}_part_sel",
                )
            else:
                sel_idx = 0

            chosen = videos[sel_idx]
            prev_sel_key = f"{key_prefix}_prev_sel"
            part_changed = (prev_sel_key in st.session_state and st.session_state[prev_sel_key] != sel_idx)
            st.session_state[prev_sel_key] = sel_idx

            play_now = bool(autoplay or part_changed)
            st.video(chosen["url"], autoplay=play_now)

            link_bits = [f"[⬇ Direct MP4 / Video Link]({chosen['url']})"]
            if resolved_url:
                link_bits.append(f"[🔗 Redirected Support Page ({sol_id or 'Lenovo'})]({resolved_url})")
            for man in manuals[:1]:
                if man.get("url"):
                    link_bits.append(f"[📘 {man.get('title', 'HMM PDF')}]({man['url']})")
            st.caption(" • ".join(link_bits))
    elif resolved_url:
        note = f" ({err_msg})" if err_msg else ""
        st.info(f"🔗 Redirected support link ready{note}: [{resolved_url}]({resolved_url})")


def render_part_removal_video_explorer():
    """Dedicated Part Removal Videos search tool supporting exact Model Name, MT, MTM, HT ID & Part filtering."""
    st.markdown("### 🎬 Part Removal Video Finder")
    st.caption(
        "Search Lenovo Part Removal & Replacement Videos by exact **Model Name**, **Machine Type (MT)**, **MTM** (auto-bridged via PSREF), "
        "or **Solution ID (`HT...`)** — or type `/prv <model or MTM>` directly inside Chat."
    )

    kb_svc = _ensure_kb_video_resolver()
    stats = kb_svc.get_stats()
    video_count = int((stats.get("by_type") or {}).get("video_guide", 0))

    m1, m2, m3 = st.columns(3)
    with m1:
        st.metric("Indexed Video Guides", f"{video_count:,}")
    with m2:
        st.metric("Chat Tag Shortcut", "/prv <model | MTM>")
    with m3:
        st.metric("KB Sync Status", "Live / Auto-Synced" if video_count else "Empty")

    c_q, c_part, c_lim = st.columns([2.4, 1.2, 0.7])
    with c_q:
        prv_query = st.text_input(
            "Model Name, Machine Type (MT), MTM, or Solution ID",
            placeholder="e.g. ThinkPad T14 Gen 4, 83HX00A5IN, Yoga 7 14IML9, Legion 9 16IRX8, 21CB, HT513651",
            key="prv_explorer_query",
        )
    with c_part:
        part_choices = [
            "All Parts",
            "Battery",
            "SSD / Storage",
            "RAM / Memory",
            "Keyboard",
            "Fan / Thermal",
            "LCD / Display / Screen",
            "Base Cover / Bottom Case",
            "Motherboard / System Board",
            "WiFi / Wireless",
            "Touchpad / Trackpad",
            "Hinge / Bezel",
            "CMOS / Coin Cell",
        ]
        sel_part = st.selectbox("Component / Part Filter", options=part_choices, index=0, key="prv_part_filter")
    with c_lim:
        prv_limit = st.selectbox("Results", options=[10, 20, 40], index=0, key="prv_limit_select")

    part_hint_val = "" if sel_part == "All Parts" else sel_part.split("/")[0].strip().lower()
    use_live_psref = bool(st.session_state.get("enable_web_search_val", True))
    results = kb_svc.search_part_removal_videos(
        query=prv_query,
        limit=prv_limit,
        min_score=15.0,
        psref_lookup_fn=psref_service.lookup_sync if use_live_psref else None,
        part_hint=part_hint_val,
    )

    if prv_query.strip() and st.session_state.get("_last_logged_prv_q") != prv_query.strip():
        st.session_state["_last_logged_prv_q"] = prv_query.strip()
        audit_service.record_event(
            username=curr_uname,
            user_role=user_role,
            event_type="prv",
            details=f"PRV Explorer query: {prv_query.strip()[:80]} ({len(results)} hits)",
        )

    if not results:
        st.warning(
            "No matching Part Removal Video models found for that query. "
            "Try entering a shorter family name (e.g. `ThinkPad T14`, `IdeaPad Slim 5`, `Yoga 7`), a 4-char MT (`21CB`), or a 10-char MTM (`83HX00A5IN`)."
        )
        return

    top_item = results[0]
    if prv_query.strip():
        has_exact = any(r.get("exact_match") for r in results)
        if not has_exact:
            st.info(
                f"No exact match found for `{prv_query.strip()}` in the indexed video workbook — "
                f"showing the **closest {len(results)} matching series** below."
            )

    # Track selected candidate for inline playback when multiple sibling models match
    sel_state_key = "prv_selected_entry_id"
    if st.session_state.get("_prv_last_q") != f"{prv_query}|{sel_part}":
        st.session_state["_prv_last_q"] = f"{prv_query}|{sel_part}"
        st.session_state[sel_state_key] = top_item["id"]

    active_id = st.session_state.get(sel_state_key) or top_item["id"]
    active_item = next((r for r in results if r["id"] == active_id), top_item)

    if prv_query.strip() or active_id != top_item["id"]:
        st.markdown(f"#### Selected Model: **{active_item.get('model_names', active_item.get('title'))}**")
        meta_bits = []
        if active_item.get("exact_match"):
            meta_bits.append(f"✅ **{active_item.get('match_reason', 'Exact Match')}**")
        else:
            meta_bits.append(f"🔎 **{active_item.get('match_reason', 'Closest Match')}**")
        if active_item.get("machine_types"):
            meta_bits.append(f"MT: `{active_item['machine_types']}`")
        if active_item.get("issue_code"):
            meta_bits.append(f"Solution: `{active_item['issue_code']}`")
        st.caption(" • ".join(meta_bits))

        hint_str = f"{prv_query.strip()} {part_hint_val}".strip() or str(active_item.get("model_names") or "")
        vid_bundle = _resolve_chat_kb_videos(hint_str, [active_item], require_video_intent=False)
        if vid_bundle:
            _render_kb_video_player(
                vid_bundle,
                key_prefix=f"prv_player_{active_item['id']}",
                autoplay=False,
            )

    st.markdown(f"##### Matching Models ({len(results)})")
    for idx, item in enumerate(results, start=1):
        badge = "✅ Exact" if item.get("exact_match") else "🔎 Closest"
        mt_str = f" • MT: `{item['machine_types'][:45]}`" if item.get("machine_types") else ""
        ht_str = f" • `{item['issue_code']}`" if item.get("issue_code") else ""
        is_sel = item["id"] == active_item["id"] and (bool(prv_query.strip()) or active_id != top_item["id"])
        with st.container(border=True):
            c_info, c_btn = st.columns([4.2, 1.1])
            with c_info:
                st.markdown(f"**{idx}. {item.get('model_names') or item.get('title')}** — {badge}{ht_str}{mt_str}")
                if item.get("links"):
                    u_disp = _rewrite_support_url_for_display(item["links"][0]["url"])
                    st.caption(f"[🔗 Support Link]({u_disp}) • Score `{item.get('score', 0)}`")
            with c_btn:
                btn_lbl = "▶ Playing" if is_sel else "🎬 Load Videos"
                if st.button(btn_lbl, key=f"prv_pick_{item['id']}_{idx}", type="primary" if is_sel else "secondary", use_container_width=True):
                    st.session_state[sel_state_key] = item["id"]
                    st.rerun()


def render_lenovo_kb_explorer():
    """Searchable Lenovo Tips & Resources Knowledge Base Explorer + Admin Folder Sync Controls."""
    is_admin_user = current_user.get("role", "").lower() == "admin"
    st.markdown("### 📚 Lenovo Tips & Resources Knowledge Base")
    st.caption(
        "Instant offline troubleshooting across Lenovo AP Known Issues, Known Tips, LEAP Tips, and Thursday Tech Tips. "
        "Files in <code>Tips &amp; Resources</code> auto-sync whenever added or updated.",
        unsafe_allow_html=True,
    )

    stats = lenovo_kb_service.get_stats()
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.metric("Indexed KB Records", f"{stats['total_entries']:,}", help="Deduplicated across all Tips & Resources workbooks and documents")
    with k2:
        st.metric("Confirmed QI Issues", f"{stats['confirmed_qi_count']:,}")
    with k3:
        st.metric("Source Files", len(stats["sources"]))
    with k4:
        last_sync_disp = (stats.get("last_synced_at") or "Not synced")[:16].replace("T", " ")
        st.metric("Last Folder Sync", last_sync_disp)

    st.markdown("<div style='height: 6px;'></div>", unsafe_allow_html=True)

    # Search & Filters
    kb_query = st.text_input(
        "🔍 Search Lenovo Model, Machine Type (MT), FRU / PD / APTT Code, or Symptom",
        placeholder="e.g. SLIM 3 15IAH8, 21CB, ThinkPad T14 Gen 6, POST 2100, bezel peel, 5B11Q02019, APTT0819...",
        key="kb_explorer_query",
    )
    f1, f2, f3, f4 = st.columns([1.4, 1.3, 1.0, 0.9])
    type_options = {
        "all": "All Resource Types",
        "known_issue": "🛠️ AP Known Issues",
        "known_tip": "💡 Known Tips",
        "leap_tip": "🚀 LEAP Tips",
        "tech_tip": "📅 Thursday Tech Tips",
        "video_guide": "🎬 Part Removal Videos",
        "document": "📄 Documents & PDFs",
    }
    with f1:
        sel_type = st.selectbox(
            "Source Category",
            options=list(type_options.keys()),
            format_func=lambda k: type_options[k],
            key="kb_filter_type",
        )
    with f2:
        seg_opts = ["all"] + stats.get("segments", [])
        sel_seg = st.selectbox(
            "Segment",
            options=seg_opts,
            format_func=lambda k: "All Segments" if k == "all" else k,
            key="kb_filter_segment",
        )
    with f3:
        confirmed_only = st.checkbox("Confirmed QI Only", value=False, key="kb_filter_qi")
    with f4:
        res_limit = st.selectbox("Max Results", options=[15, 30, 50, 100], index=0, key="kb_filter_limit")

    matches = lenovo_kb_service.search(
        query=kb_query,
        limit=res_limit,
        source_type=None if sel_type == "all" else sel_type,
        segment=None if sel_seg == "all" else sel_seg,
        confirmed_only=confirmed_only,
    )

    if kb_query.strip() and st.session_state.get("_last_logged_kb_q") != kb_query.strip():
        st.session_state["_last_logged_kb_q"] = kb_query.strip()
        audit_service.record_event(
            username=curr_uname,
            user_role=user_role,
            event_type="tips",
            details=f"KB Explorer query: {kb_query.strip()[:80]} ({len(matches)} hits)",
        )

    st.markdown(f"##### Showing **{len(matches)}** matching record(s)")
    if not matches:
        st.info("No matching Lenovo tips or known issues found for these filters. Try broadening your model name, MT code, or keyword.")
    else:
        for idx, item in enumerate(matches, start=1):
            mt_badge = f" • MT: {item['machine_types'][:35]}" if item.get("machine_types") else ""
            qi_badge = " • ✅ Confirmed QI" if (item.get("confirmed_qi") or "").strip().lower() == "yes" else ""
            header_lbl = f"{idx}. [{item['source_label']}] {item.get('title', 'Untitled')[:110]}{mt_badge}{qi_badge}"
            with st.expander(header_lbl, expanded=(bool(kb_query.strip()) and idx <= 2)):
                c_m1, c_m2 = st.columns([2.2, 1.2])
                with c_m1:
                    if item.get("model_names"):
                        st.markdown(f"**Product / Models:** {item['model_names']}")
                    if item.get("symptoms") and item["symptoms"] != item.get("title"):
                        st.markdown(f"**Issue / Symptoms:**\n{item['symptoms']}")
                    if item.get("root_cause"):
                        st.markdown(f"**Root Cause:** {item['root_cause']}")
                    if item.get("resolution"):
                        st.markdown(f"**Verified Resolution / Tip:**\n{item['resolution']}")
                with c_m2:
                    meta_lines = [
                        f"**Source File(s):** {', '.join(item.get('source_files') or [item.get('source_file', '')])}",
                    ]
                    if item.get("issue_code"):
                        meta_lines.append(f"**Issue / Tip Code:** `{item['issue_code']}`")
                    if item.get("machine_types"):
                        meta_lines.append(f"**Machine Types (MT):** `{item['machine_types']}`")
                    if item.get("segment"):
                        meta_lines.append(f"**Segment:** {item['segment']} ({item.get('vendor') or 'Lenovo'})")
                    if item.get("impact"):
                        meta_lines.append(f"**Impact:** {item['impact']}")
                    if item.get("issue_status"):
                        meta_lines.append(f"**Status / Quarter:** {item['issue_status']}")
                    if item.get("record_date"):
                        meta_lines.append(f"**Updated / Created:** {item['record_date']}")
                    if item.get("fru_parts"):
                        meta_lines.append(f"**ImpactFRU:** `{item['fru_parts']}`")
                    if item.get("buffer_parts"):
                        meta_lines.append(f"**Buffer Parts:** `{item['buffer_parts']}`")
                    if item.get("pd_code"):
                        meta_lines.append(f"**PD Code:** `{item['pd_code']}`")
                    if item.get("qdts_code"):
                        meta_lines.append(f"**QDTS#:** `{item['qdts_code']}`")
                    if item.get("extra_notes"):
                        meta_lines.append(f"**Notes:** {item['extra_notes']}")
                    st.markdown("\n\n".join(meta_lines))

                if item.get("links"):
                    st.markdown("**Official Reference Links:**")
                    for lk in item["links"]:
                        if lk.get("url"):
                            disp_u = _rewrite_support_url_for_display(lk["url"])
                            st.markdown(f"- [{lk.get('label', 'Open Document')}]({disp_u})")

                _exp_v_targets = _find_kb_video_targets([item])
                if _exp_v_targets:
                    _vid_key = f"kb_exp_play_{item['id']}"
                    _vid_auto_key = f"kb_exp_autoplay_{item['id']}"
                    _auto_expand_vid = bool(kb_query.strip()) and idx <= 2
                    if _auto_expand_vid or st.session_state.get(_vid_key):
                        _exp_v_bundle = _resolve_chat_kb_videos(
                            kb_query.strip() or item.get("title", ""),
                            [item],
                            require_video_intent=False,
                        )
                        if _exp_v_bundle:
                            _render_kb_video_player(
                                _exp_v_bundle,
                                key_prefix=f"kb_exp_{item['id']}_{idx}",
                                autoplay=bool(st.session_state.pop(_vid_auto_key, False)),
                            )
                    else:
                        if st.button("🎬 Load & Play Part Removal Video(s)", key=f"btn_play_{item['id']}_{idx}"):
                            st.session_state[_vid_key] = True
                            st.session_state[_vid_auto_key] = True
                            st.rerun()

                item_assets = [a for a in (item.get("assets") or []) if a.get("path") and os.path.exists(a["path"])]
                if item_assets:
                    st.markdown("**Attached Troubleshooting Visuals:**")
                    img_cols = st.columns(min(len(item_assets), 3))
                    for a_i, ast_obj in enumerate(item_assets):
                        img_cols[a_i % len(img_cols)].image(
                            ast_obj["path"],
                            caption=f"Row {ast_obj.get('row', '')} ({ast_obj.get('format', 'img').upper()})",
                            use_container_width=True,
                        )

    st.markdown("---")
    kb_table = [
        {
            "File Name": s["file_name"],
            "Size (KB)": round((s["file_size"] or 0) / 1024, 1),
            "Records Parsed": s["record_count"],
            "SOP Images": s["asset_count"],
            "Status": s["status"],
            "Last Synced": (s.get("last_synced_at") or "")[:19].replace("T", " "),
        }
        for s in stats["sources"]
    ]
    _render_folder_sync_panel(
        expander_title="📂 Tips & Resources Folder Status & Periodic Updates",
        monitored_dir=stats["kb_dir"],
        src_table=kb_table,
        is_admin_user=is_admin_user,
        sync_btn_key="btn_force_kb_sync",
        uploader_label="Admin Upload: Add or Replace Resource (.xlsx, .csv, .pdf, .docx, .md, .txt)",
        uploader_key="kb_admin_resource_uploader",
        upload_btn_key="btn_kb_upload_save",
        upload_btn_label="📥 Save & Index Uploaded Resource(s)",
        audit_event_type="tips",
        sync_fn=lambda: lenovo_kb_service.sync_knowledge_base(force=True),
        upload_fn=lambda name, data: lenovo_kb_service.save_uploaded_resource(name, data),
        sync_details_fn=lambda res: f"Admin manual KB sync: {res.get('entries_count', 0)} records",
        sync_toast_fn=lambda res: (
            f"Synced {res.get('entries_count', 0)} KB records from {res.get('sources_count', 0)} files!",
            "📚",
        ),
        restricted_msg="Folder re-sync and resource uploads are restricted to Admin accounts. Files updated inside `Tips & Resources` are indexed automatically.",
    )


def _render_folder_sync_panel(
    *,
    expander_title: str,
    monitored_dir: str,
    src_table: list,
    is_admin_user: bool,
    sync_btn_key: str,
    uploader_label: str,
    uploader_key: str,
    upload_btn_key: str,
    upload_btn_label: str,
    audit_event_type: str,
    sync_fn,
    upload_fn,
    sync_details_fn,
    sync_toast_fn,
    restricted_msg: str,
):
    """Shared folder status table + Admin-only force re-sync and upload panel."""
    with st.expander(expander_title, expanded=False):
        st.caption(f"Monitored Directory: `{monitored_dir}`")
        if src_table:
            st.dataframe(src_table, width="stretch", hide_index=True)

        if is_admin_user:
            c_sync, c_up = st.columns([1.0, 2.0])
            with c_sync:
                if st.button("🔄 Force Re-Sync Folder Now", key=sync_btn_key, width="stretch", type="primary"):
                    sync_res = sync_fn()
                    audit_service.record_event(
                        username=curr_uname,
                        user_role=user_role,
                        event_type=audit_event_type,
                        details=sync_details_fn(sync_res),
                    )
                    toast_msg, toast_icon = sync_toast_fn(sync_res)
                    st.toast(toast_msg, icon=toast_icon)
                    st.rerun()
            with c_up:
                up_files = st.file_uploader(
                    uploader_label,
                    accept_multiple_files=True,
                    key=uploader_key,
                )
                if up_files and st.button(upload_btn_label, key=upload_btn_key):
                    saved_names = []
                    for uf in up_files:
                        try:
                            up_res = upload_fn(uf.name, uf.getvalue())
                            saved_names.append(up_res["saved_file"])
                        except Exception as up_err:
                            st.error(f"Failed saving {uf.name}: {up_err}")
                    if saved_names:
                        audit_service.record_event(
                            username=curr_uname,
                            user_role=user_role,
                            event_type=audit_event_type,
                            details=f"Admin uploaded {audit_event_type} file(s): {', '.join(saved_names)}",
                        )
                        st.success(f"Uploaded & indexed: {', '.join(saved_names)}")
                        st.rerun()
        else:
            st.info(restricted_msg)


def render_sop_policies_explorer():
    """Dedicated searchable Lenovo SOPs & Policies Explorer with visual policy chart previews."""
    is_admin_user = current_user.get("role", "").lower() == "admin"
    st.markdown("### 📜 SOPs & Policies")
    st.caption(
        "Browse and search official Lenovo standard operating procedures, warranty rules, escalation workflows, "
        "and visual policy guides indexed from `SOPs & Policies`."
    )

    stats = sop_policy_service.get_stats()
    by_cat = stats.get("by_category", {})
    pol_docs = by_cat.get("policy", {}).get("documents", 0)
    sop_docs = by_cat.get("sop", {}).get("documents", 0)
    last_sync_disp = (stats.get("last_synced_at") or "Not synced")[:16].replace("T", " ")

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.metric("Indexed Documents", stats["total_files"])
    with k2:
        st.metric("Indexed Sections", f"{stats['total_chunks']:,}")
    with k3:
        st.metric("Policies / SOPs", f"{pol_docs} / {sop_docs}", help="Indexed Policy documents / SOP documents")
    with k4:
        st.metric("Last Folder Sync", last_sync_disp)

    st.markdown("<div style='height: 6px;'></div>", unsafe_allow_html=True)

    sop_query = st.text_input(
        "🔍 Search SOPs, Policies, Rules, or Keywords",
        placeholder="e.g. battery policy, dead pixel, ADP, restricted party screening, technical escalation, CEC...",
        key="sop_explorer_query",
    )

    cat_options = {
        "all": "All Categories",
        "policy": "📜 Policies",
        "sop": "📋 SOPs & Processes",
        "guideline": "📘 Guidelines & References",
    }
    doc_options = ["all"] + [f["filename"] for f in stats.get("files", [])]
    f1, f2, f3 = st.columns([1.2, 1.8, 0.9])
    with f1:
        sel_cat = st.selectbox(
            "Category",
            options=list(cat_options.keys()),
            format_func=lambda k: cat_options[k],
            key="sop_filter_category",
        )
    with f2:
        sel_doc = st.selectbox(
            "Document",
            options=doc_options,
            format_func=lambda k: "All Documents" if k == "all" else k,
            key="sop_filter_file",
        )
    with f3:
        res_limit = st.selectbox(
            "Max Sections",
            options=[20, 40, 80, 150],
            index=0,
            key="sop_filter_limit",
        )

    matches = sop_policy_service.browse(
        query=sop_query,
        category=sel_cat,
        source_file=sel_doc,
        limit=res_limit,
    )

    clean_q = sop_query.strip()
    if clean_q and st.session_state.get("_last_logged_sop_q") != clean_q:
        st.session_state["_last_logged_sop_q"] = clean_q
        audit_service.record_event(
            username=curr_uname,
            user_role=user_role,
            event_type="sop",
            details=f"SOP & Policies query: {clean_q[:80]} ({len(matches)} hits)",
        )

    st.markdown(f"##### Showing **{len(matches)}** matching section(s)")
    if not matches:
        st.info("No matching SOPs or policies found for these filters. Try broadening your keyword or selecting All Documents.")
    else:
        badge_map = {
            "policy": "📜 Policy",
            "sop": "📋 SOP",
            "guideline": "📘 Guideline",
        }
        for idx, item in enumerate(matches, start=1):
            cat_key = (item.get("category") or "guideline").lower()
            cat_badge = badge_map.get(cat_key, "📄 Document")
            src_name = item.get("source_file", "")
            page_ref = item.get("page_ref", "")
            ref_txt = f" • {page_ref}" if page_ref else ""
            header_lbl = f"{idx}. [{cat_badge}] {item.get('title', 'Untitled')} ({src_name}{ref_txt})"
            auto_open = (bool(clean_q) and idx <= 2) or (sel_doc != "all" and idx == 1)
            with st.expander(header_lbl, expanded=auto_open):
                meta_parts = [f"Source: `{src_name}`", f"Category: {cat_badge}"]
                if page_ref:
                    meta_parts.append(f"Section: {page_ref}")
                if clean_q and item.get("score"):
                    meta_parts.append(f"Relevance: `{item['score']}`")
                st.caption(" • ".join(meta_parts))

                img_path = item.get("image_path") or ""
                if img_path and os.path.exists(img_path):
                    st.image(
                        img_path,
                        caption=f"{item.get('title', '')} ({src_name})",
                        width="stretch",
                        alt=item.get("title", "SOP policy image"),
                    )
                    if item.get("content"):
                        st.markdown(f"**Extracted Text / Policy Notes:**\n\n{item['content']}")
                elif item.get("content"):
                    st.markdown(item["content"])

    st.markdown("---")
    sop_table = [
        {
            "File Name": f["filename"],
            "Size (KB)": round((f.get("size") or 0) / 1024, 1),
            "Indexed Chunks": int(f.get("chunk_count") or 0),
            "Last Synced": (f.get("synced_at") or "")[:19].replace("T", " "),
        }
        for f in stats.get("files", [])
    ]
    _render_folder_sync_panel(
        expander_title="📂 SOPs & Policies Folder Status & Periodic Updates",
        monitored_dir=stats["sop_dir"],
        src_table=sop_table,
        is_admin_user=is_admin_user,
        sync_btn_key="btn_force_sop_sync",
        uploader_label="Admin Upload: Add or Replace SOP / Policy (.pdf, .png, .jpg, .docx, .xlsx, .csv, .md, .txt)",
        uploader_key="sop_admin_uploader",
        upload_btn_key="btn_sop_upload_save",
        upload_btn_label="📥 Save & Index Uploaded Document(s)",
        audit_event_type="sop",
        sync_fn=lambda: sop_policy_service.sync_documents(force=True),
        upload_fn=lambda name, data: sop_policy_service.save_uploaded_document(name, data),
        sync_details_fn=lambda res: f"Admin manual SOP sync: {res.get('chunks', 0)} chunks from {res.get('files', 0)} files",
        sync_toast_fn=lambda res: (
            f"Synced {res.get('chunks', 0)} SOP/Policy sections from {res.get('files', 0)} files!",
            "📜",
        ),
        restricted_msg="Folder re-sync and document uploads are restricted to Admin accounts. Files added to `SOPs & Policies` are indexed automatically.",
    )


def render_settings_section():
    """Admin-only System Settings, Model Inference, AI Memory Hub & Diagnostics."""
    if current_user.get("role", "").lower() != "admin":
        st.warning("⚠️ Access Restricted: Only Admin accounts can access Settings (Rule 1).")
        st.stop()

    st.markdown("### ⚙️ Settings — Workspace, Engines & Preferences")
    st.caption("Configure local model inference parameters, system instructions, AI tool memories, and engine health.")

    req_tab = st.query_params.get("tab")
    tab_titles = [
        "🤖 Model & Inference",
        "🧠 AI Memory Hub",
        "⚡ Engines & Diagnostics"
    ]
    if req_tab:
        matched = [t for t in tab_titles if req_tab.lower() in t.lower()]
        if matched:
            other = [t for t in tab_titles if t != matched[0]]
            tab_titles = [matched[0]] + other

    tabs = st.tabs(tab_titles)
    for title, t_obj in zip(tab_titles, tabs):
        if "Model" in title:
            tab_inf = t_obj
        elif "Memory" in title:
            tab_mem = t_obj
        elif "Diagnostics" in title:
            tab_diag = t_obj

    with tab_inf:
        st.markdown("#### 🎨 Appearance & Theme")
        col_th_l, col_th_r = st.columns([1.5, 1])
        with col_th_l:
            _render_theme_switcher("settings_theme_selector")
        with col_th_r:
            st.caption(
                f"Active: **{'Light Mode' if active_ui_theme == 'light' else 'Dark Mode'}** • Background: `{Path(theme_palette['background_asset']).name}`"
            )

        st.markdown("#### 🤖 Model Inference Parameters")
        st.caption("Configure the active local model, inference temperature, context capacity, and core instructions.")

        # Hardware-Aware LLM Suggestions
        with st.expander("💡 Hardware-Tuned Model Advisor (Suggested Models for Your PC)", expanded=False):
            render_model_recommendations_section(models_list, key_prefix="inf", compact=True)

        col_inf_left, col_inf_right = st.columns([1.5, 1])

        with col_inf_left:
            def on_settings_model_change():
                new_m = st.session_state.get("settings_model_select")
                if new_m:
                    set_preference("selected_model", new_m)
                    st.session_state["selected_model_val"] = new_m
                    st.session_state["chat_model_selector"] = new_m

            s_idx = selectable_models.index(selected_model) if selected_model in selectable_models else 0
            cur_sel_model = st.selectbox(
                "Active Model",
                options=selectable_models,
                index=s_idx,
                key="settings_model_select",
                on_change=on_settings_model_change,
                help="Keep ✨ Auto (Smart) enabled to let a fast local LLM pick the best model per query, or pin a specific model."
            )

            # Model Specification Pill & Hardware Fit Card
            specs_info = {
                AUTO_MODEL_OPTION: ("Adaptive Local Routing", "All Installed Models", "Vision / Code / Reasoning", "Uses a fast local LLM to understand query complexity and auto-select the best model per prompt"),
                "llama3.2:latest": ("3.2B Parameters", "2.0 GB", "100% GPU VRAM Fit", "Fastest reasoning, lightweight & responsive"),
                "gemma4:12b": ("11.9B Parameters", "7.4 GB", "100% GPU VRAM Fit", "Excellent multi-step reasoning, coding, and instruction following"),
                "gpt-oss:20b": ("20.9B Parameters", "13.8 GB", "Safe Attention Active", "Deep architectural reasoning, complex multi-turn logic"),
                "gpt-oss:latest": ("20.9B Parameters", "13.8 GB", "Safe Attention Active", "Deep architectural reasoning, complex multi-turn logic"),
            }
            spec = specs_info.get(cur_sel_model, ("Local LLM", "Ollama Managed", "CUDA Accelerated", "Local offline model"))

            st.markdown(f"""
            <div class="lenai-subcard" style="border-radius: 0.75rem; padding: 0.85rem 1rem; margin: 0.4rem 0 1rem 0;">
                <div style="display: flex; gap: 0.45rem; flex-wrap: wrap; margin-bottom: 0.4rem;">
                    <span class="brand-pill pill-indigo">{spec[0]}</span>
                    <span class="brand-pill pill-success">{spec[1]}</span>
                    <span class="brand-pill pill-indigo">{spec[2]}</span>
                </div>
                <div class="lenai-muted" style="font-size: 0.82rem;">{spec[3]}</div>
            </div>
            """, unsafe_allow_html=True)

            def on_settings_temp_change():
                new_t = st.session_state.get("settings_temp_slider", 0.7)
                set_preference("temperature", str(new_t))
                st.session_state["temperature_val"] = new_t

            st.slider(
                "Temperature",
                min_value=0.0,
                max_value=1.0,
                value=min(max(temperature, 0.0), 1.0),
                step=0.05,
                key="settings_temp_slider",
                on_change=on_settings_temp_change,
                help="Higher values make output more random/creative; lower values make it more focused and deterministic."
            )
            st.caption(
                "🎯 **0.0 - 0.2**: Code generation & math • "
                "⚖️ **0.3 - 0.7**: Balanced analysis • "
                "🎨 **0.8 - 1.0**: Creative brainstorming"
            )

            def on_settings_ctx_change():
                new_c = st.session_state.get("settings_ctx_select", 8192)
                set_preference("context_tokens", str(new_c))
                st.session_state["context_tokens_val"] = new_c

            ctx_options = [2048, 4096, 8192, 16384, 32768]
            ctx_idx = ctx_options.index(context_tokens) if context_tokens in ctx_options else 2
            st.selectbox(
                "Context Length",
                options=ctx_options,
                index=ctx_idx,
                key="settings_ctx_select",
                on_change=on_settings_ctx_change,
                help="Context window token capacity allocated for prompt, memories, and document context."
            )

            def on_settings_web_search_change():
                new_s = st.session_state.get("settings_web_search_toggle", True)
                set_preference("enable_web_search", "true" if new_s else "false")
                st.session_state["enable_web_search_val"] = new_s

            st.checkbox(
                "🌐 Live Web Search & Citations",
                value=st.session_state.get("enable_web_search_val", True),
                key="settings_web_search_toggle",
                on_change=on_settings_web_search_change,
                help="Retrieves real-time facts, news, and Wikipedia data alongside local LLM inferences."
            )

        with col_inf_right:
            st.markdown("##### 🛡️ Hardware & Acceleration")
            sys_info = get_cached_system_info()
            accel = sys_info.get("accelerator", {})
            cpu = sys_info.get("cpu", {})
            mem = sys_info.get("memory", {})
            os_name = sys_info.get("os_friendly", "Unknown OS")
            arch = sys_info.get("architecture", "")

            accel_name = accel.get("name", "Local Compute Engine")
            accel_details = accel.get("details", "Hardware acceleration active.")

            adapters = sys_info.get("detected_adapters", [])
            other_adapters = [a for a in adapters if a.lower() not in accel_name.lower() and a.lower() not in accel_details.lower()]
            other_adapters_html = ""
            if other_adapters:
                other_adapters_html = f'<div class="lenai-muted" style="font-size: 0.82rem; margin-bottom: 0.45rem;"><b>Other Adapters:</b> {", ".join(other_adapters)}</div>'

            lb_prof = get_cached_load_profile()
            card_html = (
                f'<div class="lenai-card" style="border-radius: 0.75rem; padding: 1.1rem;">'
                f'<div class="lenai-title" style="font-weight: 700; font-size: 0.95rem; margin-bottom: 0.75rem; display: flex; align-items: center; justify-content: space-between;">'
                f'<span>⚡ {accel_name}</span>'
                f'<span class="brand-pill pill-primary" style="font-size: 0.72rem; padding: 2px 8px;">{arch}</span>'
                f'</div>'
                f'<div class="lenai-body" style="font-size: 0.82rem; margin-bottom: 0.45rem;"><b>Platform:</b> {os_name}</div>'
                f'<div class="lenai-body" style="font-size: 0.82rem; margin-bottom: 0.45rem;"><b>Compute Device:</b> {accel_details}</div>'
                f'{other_adapters_html}'
                f'<div class="lenai-body" style="font-size: 0.82rem; margin-bottom: 0.45rem;"><b>Host RAM:</b> {mem.get("total_gb", 0)} GB Total ({mem.get("available_gb", 0)} GB Available)</div>'
                f'<div class="lenai-body" style="font-size: 0.82rem; margin-bottom: 0.45rem;"><b>Engine Host:</b> <code class="lenai-code-badge">http://127.0.0.1:11434</code></div>'
                f'<div style="font-size: 0.82rem; color: #0284c7; margin-bottom: 0.45rem;"><b>Load Balancer:</b> <span class="brand-pill pill-primary" style="font-size: 0.72rem; padding: 2px 7px;">{lb_prof["badge"]} Active</span> <span class="lenai-muted" style="font-size: 0.78rem;">({lb_prof["optimal_threads"]} Cores, Batch {lb_prof["prompt_batch_size"]})</span></div>'
                f'<div style="font-size: 0.82rem; color: #10b981; margin-bottom: 0.45rem;"><b>Safe Flash Attention:</b> <span class="brand-pill pill-success">Active & Protected</span></div>'
                f'<div class="lenai-muted" style="font-size: 0.78rem; line-height: 1.45; margin-top: 0.6rem; padding-top: 0.5rem; border-top: 1px solid var(--border-subtle);"><code class="lenai-code-badge">OLLAMA_FLASH_ATTENTION=false</code> prevents hybrid VRAM/RAM split buffer overruns across Windows, macOS, and Linux.</div>'
                f'</div>'
            )
            st.markdown(card_html, unsafe_allow_html=True)

        st.markdown("---")
        st.markdown("##### 📜 Core System Instruction")
        st.caption("Custom instruction prepended to all inference prompts. Saved permanently across sessions.")

        def on_settings_sys_inst_change():
            new_si = st.session_state.get("settings_sys_inst_input", "").strip()
            if new_si:
                set_preference("system_instruction", new_si)
                st.session_state["sys_inst_val"] = new_si

        sys_inst_text = st.text_area(
            "System Instruction",
            value=system_instruction,
            key="settings_sys_inst_input",
            height=140,
            on_change=on_settings_sys_inst_change,
            help="Custom system instruction. Automatically saved to database and remembered across sessions."
        )

        col_save, col_reset, col_sp = st.columns([1.2, 1.2, 3])
        with col_save:
            if st.button("💾 Save Instruction", use_container_width=True, type="primary"):
                curr_val = st.session_state.get("settings_sys_inst_input", sys_inst_text).strip()
                set_preference("system_instruction", curr_val)
                st.session_state["sys_inst_val"] = curr_val
                st.toast("System instruction permanently saved!", icon="💾")
        with col_reset:
            if st.button("↺ Reset to Default", use_container_width=True):
                set_preference("system_instruction", DEFAULT_SYSTEM_INSTRUCTION)
                st.session_state["sys_inst_val"] = DEFAULT_SYSTEM_INSTRUCTION
                st.session_state["settings_sys_inst_input"] = DEFAULT_SYSTEM_INSTRUCTION
                st.toast("Reset to default system instruction!", icon="↺")
                st.rerun()

    with tab_mem:
        render_memory_hub_section()

    with tab_diag:
        render_diagnostics_section()

    st.markdown("---")
    with st.expander("ℹ️ Account Management Rules & Governance", expanded=False):
        rules = account_service.get_governance_rules()
        if rules:
            for r in rules:
                if "Rule for" in r:
                    st.markdown(f"**{r}**")
                else:
                    st.markdown(f"- {r}")
        else:
            st.markdown("""
            - 1. Only Admin can add or remove user
            - 2. Every user should have separate workspace (`workspace/<username>`)
            - 3. Multiple users can log in and use application concurrently
            - 4. Use a load balancer to smooth operation
            - 5. Use `Account Management.xlsx` as the sole database
            """)

        st.divider()
        st.markdown("**Registered User Accounts:**")
        users_list = account_service.get_all_users()
        for u in users_list:
            role_icon = "👑" if u.get("role", "").lower() == "admin" else "👤"
            st.markdown(f"- {role_icon} **{u['name']}** (`@{u['username']}`) — *{u['role']}*")


def render_account_management_section():
    """
    Dedicated Account Management, Usage Audit & Multi-User Load Balancer Studio.
    Implements enterprise governance backed directly by Account Management.xlsx.
    """
    if current_user.get("role", "").lower() != "admin":
        st.warning("⚠️ Access Restricted: Only Admin accounts can access Account Management (Rule 1).")
        st.stop()

    st.markdown("### 👥 Account Management & Load Balancer Hub")
    st.caption("Live user administration backed directly by <code>Account Management.xlsx</code>, usage audit analytics, and multi-user load balancing.", unsafe_allow_html=True)

    users = account_service.get_all_users(include_passwords=True)
    stats = load_balancer.get_stats()

    # 4 KPI Metrics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Users (Excel DB)", len(users))
    with col2:
        st.metric("Active Sessions", stats["active_sessions"])
    with col3:
        st.metric("Concurrency Capacity", f"{stats['max_concurrency']} slots")
    with col4:
        st.metric("Hardware Load Profile", stats["hardware_profile"])

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    admin_tab_titles = [
        "👥 User Accounts (Excel DB)",
        "📊 Usage Audit & Analytics",
        "⚙️ Settings",
        "⚡ Multi-User Load Balancer",
        "📜 System Rules & Governance"
    ]
    req_admin_page = (st.query_params.get("page") or "").lower()
    req_admin_tab = (st.query_params.get("tab") or "").lower()
    if req_admin_page in ["settings", "more"] or any(k in req_admin_tab for k in ["setting", "model", "memory", "diagnostic"]):
        admin_tab_titles = ["⚙️ Settings"] + [t for t in admin_tab_titles if t != "⚙️ Settings"]

    admin_tabs = st.tabs(admin_tab_titles)
    tab_map = dict(zip(admin_tab_titles, admin_tabs))
    tab_users = tab_map["👥 User Accounts (Excel DB)"]
    tab_audit = tab_map["📊 Usage Audit & Analytics"]
    tab_settings = tab_map["⚙️ Settings"]
    tab_lb = tab_map["⚡ Multi-User Load Balancer"]
    tab_rules = tab_map["📜 System Rules & Governance"]

    with tab_users:
        st.markdown("#### 📋 Registered User Accounts")
        st.caption("User details are persisted strictly in <code>Account Management.xlsx</code>. No separate database is used (Rule 5).", unsafe_allow_html=True)

        user_rows = []
        for u in users:
            ws_exists = Path(u["workspace_path"]).exists()
            user_rows.append({
                "Name": u["name"],
                "Username": f"@{u['username']}",
                "Role": u["role"],
                "Password": "●●●●●●●●" if u["username"] != "admin" else u["password"],
                "Workspace Path": u["workspace_path"],
                "Workspace Status": "Active ✅" if ws_exists else "Provisioning..."
            })
        st.dataframe(user_rows, use_container_width=True)

        col_add, col_pwd, col_del = st.columns(3)
        with col_add:
            with st.expander("➕ Add New User (Admin Only)", expanded=False):
                with st.form("add_user_form", clear_on_submit=True):
                    new_name = st.text_input("Full Name", placeholder="e.g. Sarah Connor")
                    new_uname = st.text_input("Username", placeholder="e.g. sconnor")
                    new_pass = st.text_input("Password", type="password", placeholder="Enter secure password")
                    new_role = st.selectbox("Role", ["User", "Admin"])
                    submit_add = st.form_submit_button("Create User & Provision Workspace", type="primary")

                    if submit_add:
                        if not new_name or not new_uname or not new_pass:
                            st.error("Please fill in all required fields.")
                        else:
                            try:
                                res = account_service.add_user(
                                    name=new_name,
                                    username=new_uname,
                                    password=new_pass,
                                    role=new_role,
                                    actor_role=current_user.get("role", "User")
                                )
                                audit_service.record_event(
                                    username=curr_uname or "admin",
                                    user_role=user_role,
                                    event_type="admin_user_add",
                                    details=f"Added user @{res['username']} ({res['role']})",
                                )
                                st.success(f"User @{res['username']} created successfully! Isolated workspace provisioned at '{res['workspace_path']}'.")
                                time.sleep(0.5)
                                st.rerun()
                            except Exception as ex:
                                st.error(f"Error adding user: {ex}")

        with col_pwd:
            with st.expander("🔑 Change / Reset Password (Admin Only)", expanded=False):
                with st.form("update_password_form", clear_on_submit=True):
                    all_usernames = [u["username"] for u in users]
                    target_pwd_user = st.selectbox(
                        "Select User Account",
                        options=all_usernames,
                        format_func=lambda x: f"@{x}",
                        key="upd_pwd_target_user",
                    )
                    upd_pass_1 = st.text_input("New Password", type="password", placeholder="Minimum 3 characters", key="upd_pwd_new")
                    upd_pass_2 = st.text_input("Confirm New Password", type="password", placeholder="Re-enter new password", key="upd_pwd_confirm")
                    submit_pwd = st.form_submit_button("Update Password in Excel DB", type="primary")

                    if submit_pwd:
                        if not upd_pass_1 or len(upd_pass_1.strip()) < 3:
                            st.error("New password must be at least 3 characters long.")
                        elif upd_pass_1.strip() != upd_pass_2.strip():
                            st.error("Passwords do not match. Please confirm carefully.")
                        else:
                            try:
                                upd_res = account_service.update_password(
                                    username=target_pwd_user,
                                    new_password=upd_pass_1,
                                    actor_role=current_user.get("role", "User"),
                                )
                                audit_service.record_event(
                                    username=curr_uname or "admin",
                                    user_role=user_role,
                                    event_type="admin_password_update",
                                    details=f"Updated password for @{upd_res['username']}",
                                )
                                st.success(f"Password updated for @{upd_res['username']} in Account Management.xlsx!")
                                time.sleep(0.5)
                                st.rerun()
                            except Exception as ex:
                                st.error(f"Error updating password: {ex}")

        with col_del:
            with st.expander("🗑️ Remove User (Admin Only)", expanded=False):
                removable_users = [u["username"] for u in users if u["username"].lower() != current_user.get("username", "").lower()]
                if not removable_users:
                    st.info("No removable accounts available.")
                else:
                    target_to_remove = st.selectbox("Select User to Remove", removable_users)
                    if st.button(f"Delete @{target_to_remove} from Excel DB", type="secondary"):
                        try:
                            account_service.remove_user(
                                username=target_to_remove,
                                actor_role=current_user.get("role", "User")
                            )
                            audit_service.record_event(
                                username=curr_uname or "admin",
                                user_role=user_role,
                                event_type="admin_user_remove",
                                details=f"Removed user @{target_to_remove}",
                            )
                            st.success(f"User @{target_to_remove} successfully removed from Account Management.xlsx.")
                            time.sleep(0.5)
                            st.rerun()
                        except Exception as ex:
                            st.error(f"Error removing user: {ex}")

    with tab_audit:
        render_admin_audit_dashboard(key_prefix="acct_audit", show_title=False)

    with tab_settings:
        render_settings_section()

    with tab_lb:
        st.markdown("#### ⚡ Real-Time Multi-User Load Balancer")
        st.caption("Coordinates concurrent user requests, prevents hardware starvation, and dynamically manages GPU/CPU thread budgeting.")

        lcol1, lcol2, lcol3 = st.columns(3)
        with lcol1:
            st.metric("Active Inference Slots", f"{stats['active_requests']} / {stats['max_concurrency']}")
        with lcol2:
            st.metric("Queued Requests", stats["queued_requests"])
        with lcol3:
            st.metric("Total Completed Tasks", stats["total_completed_requests"])

        st.markdown("##### 👥 Active Multi-User Sessions")
        active_sess = load_balancer.get_active_sessions()
        if active_sess:
            sess_data = [
                {
                    "Username": f"@{s['username']}",
                    "Name": s["name"],
                    "Role": s["role"],
                    "Session ID": s["session_id"],
                    "Last Active": datetime.datetime.fromtimestamp(s["last_active"]).strftime("%H:%M:%S")
                }
                for s in active_sess
            ]
            st.dataframe(sess_data, use_container_width=True)
        else:
            st.info("No active sessions currently tracked.")

        st.markdown("##### 📊 System Telemetry & Headroom")
        telemetry = get_live_telemetry()
        st.json({
            "CPU Utilization": f"{telemetry['cpu']['percent_used']}%",
            "RAM Available": f"{telemetry['memory']['available_gb']} GB / {telemetry['memory']['total_gb']} GB",
            "Accelerator": telemetry["accelerator"]["name"],
            "VRAM Free": f"{telemetry['accelerator']['free_vram_gb']} GB / {telemetry['accelerator']['total_vram_gb']} GB",
            "Load Profile Tier": stats["hardware_profile"]
        })

    with tab_rules:
        st.markdown("#### 📜 Account Management Rules (From Excel Column F)")
        st.markdown("""
        The following 5 governance rules are defined directly within <code>Account Management.xlsx</code> and enforced across the platform:
        """, unsafe_allow_html=True)

        rules = [
            ("Rule 1: Only Admin can add or remove user", "Enforced", "Non-admin users cannot access the Account Management studio or trigger add/remove actions via UI or API."),
            ("Rule 2: Every user should have separate workspace", "Enforced", "Each user is automatically assigned an isolated directory at <code>workspace/&lt;username&gt;</code> with strict sandbox checks."),
            ("Rule 3: Multiple users can log in and use application", "Enforced", "Concurrent sessions and chat histories are isolated per username without collisions."),
            ("Rule 4: Use a load balancer to smooth operation", "Enforced", "The MultiUserLoadBalancer dynamically schedules Ollama LLM requests based on hardware headroom."),
            ("Rule 5: Use this Excel sheet as the database for user management", "Enforced", "User credentials, roles, and profiles are read and saved exclusively in <code>Account Management.xlsx</code> without a SQLite users table.")
        ]
        for title, status_text, desc in rules:
            st.markdown(f"""
            <div class="lenai-subcard" style="border-left: 4px solid #10b981; border-radius: 8px; padding: 0.75rem 1rem; margin-bottom: 0.75rem;">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <span class="lenai-title" style="font-weight: 700;">{title}</span>
                    <span class="brand-pill pill-success" style="font-weight: 700; font-size: 0.75rem; padding: 2px 8px; border-radius: 6px;">{status_text} ✅</span>
                </div>
                <div class="lenai-muted" style="font-size: 0.85rem; margin-top: 4px;">{desc}</div>
            </div>
            """, unsafe_allow_html=True)


# TAB 1: CHAT / STUDIO
# =========================================================
if selected_page in ["💬 Chat", "💬 All-in-One Studio", "Chat", "All-in-One Studio"]:
    active_conv_meta = next((c for c in all_conversations if c["id"] == st.session_state["active_conv_id"]), None)
    is_active_pinned = bool(active_conv_meta.get("is_pinned", 0)) if active_conv_meta else False
    active_title = active_conv_meta["title"] if active_conv_meta else "New Chat"

    chat_header_c1, chat_header_c_hist = st.columns([4.8, 1.5])
    with chat_header_c1:
        st.markdown(f"### 💬 {'📌 ' if is_active_pinned else ''}{active_title}")
        _last_auto_disp = st.session_state.get("last_auto_model")
        _active_model_disp = (
            f"{selected_model} • Last: `{_last_auto_disp}`"
            if is_auto_model_selection(selected_model) and _last_auto_disp
            else f"`{selected_model}`"
        )
        st.caption(f"Session `{st.session_state['active_conv_id'][:8]}` • {len(st.session_state.messages)} msgs • Active: {_active_model_disp}")
    with chat_header_c_hist:
        with st.popover(f"🕒 Recent Chats ({len(all_conversations)})", use_container_width=True):
            if st.button("➕ New Chat", key="header_new_chat_btn", type="primary", use_container_width=True):
                _start_new_chat_session()
            hist_filter = st.text_input(
                "Filter chats",
                placeholder="🔍 Filter chat history...",
                key="header_chat_history_filter",
                label_visibility="collapsed",
            ).strip().lower()
            filtered_convs = [
                c for c in all_conversations
                if not hist_filter or hist_filter in (c.get("title") or "New Chat").lower()
            ]
            with st.container(height=270):
                if not filtered_convs:
                    st.caption("No matching chats found.")
                for conv in filtered_convs:
                    cid = conv["id"]
                    is_active = (cid == st.session_state["active_conv_id"])
                    is_pinned = bool(conv.get("is_pinned", 0))
                    raw_t = conv.get("title") or "New Chat"
                    col_c1, col_pin, col_ren, col_del = st.columns([4.1, 0.85, 0.85, 0.85])
                    with col_c1:
                        prefix = ("▸ " if is_active else "") + ("📌 " if is_pinned else "")
                        max_title_len = 18 if is_pinned else 20
                        display_t = raw_t if len(raw_t) <= max_title_len else raw_t[:max_title_len - 2] + "..."
                        label = f"{prefix}{display_t}" if prefix else f"  {display_t}"
                        if st.button(
                            label,
                            key=f"ch_{cid}",
                            use_container_width=True,
                            help=f"{raw_t}\n{'Pinned • ' if is_pinned else ''}Model: {conv.get('model', 'gemma4:12b')} • Messages: {conv.get('msg_count', 0)}"
                        ):
                            st.session_state.pop("renaming_conv_id", None)
                            st.session_state["active_conv_id"] = cid
                            st.session_state["messages"] = load_conversation_messages(cid, user_id=curr_uname)
                            st.session_state["loaded_conv_id"] = cid
                            st.rerun()
                    with col_pin:
                        if st.button(
                            "📌",
                            key=f"pin_{cid}",
                            type="primary" if is_pinned else "secondary",
                            help="Unpin chat" if is_pinned else "Pin chat",
                            use_container_width=True,
                        ):
                            toggle_conversation_pin(cid, not is_pinned, user_id=curr_uname)
                            st.rerun()
                    with col_ren:
                        if st.button("✏️", key=f"ren_{cid}", help="Rename chat", use_container_width=True):
                            if st.session_state.get("renaming_conv_id") == cid:
                                st.session_state.pop("renaming_conv_id", None)
                            else:
                                st.session_state["renaming_conv_id"] = cid
                            st.rerun()
                    with col_del:
                        if st.button("✕", key=f"del_{cid}", help="Delete chat", use_container_width=True):
                            if st.session_state.get("renaming_conv_id") == cid:
                                st.session_state.pop("renaming_conv_id", None)
                            delete_conversation(cid, user_id=curr_uname)
                            rem = [c for c in all_conversations if c["id"] != cid]
                            if is_active:
                                if rem:
                                    st.session_state["active_conv_id"] = rem[0]["id"]
                                    st.session_state["messages"] = load_conversation_messages(rem[0]["id"], user_id=curr_uname)
                                    st.session_state["loaded_conv_id"] = rem[0]["id"]
                                else:
                                    new_id = create_new_conversation("New Chat", selected_model, user_id=curr_uname)
                                    st.session_state["active_conv_id"] = new_id
                                    st.session_state["messages"] = []
                                    st.session_state["loaded_conv_id"] = new_id
                            st.rerun()
                    if st.session_state.get("renaming_conv_id") == cid:
                        ren_col_in, ren_col_ok, ren_col_cancel = st.columns([4.8, 0.95, 0.95])
                        with ren_col_in:
                            new_title_val = st.text_input(
                                "Rename chat",
                                value=raw_t,
                                key=f"rename_input_{cid}",
                                max_chars=80,
                                placeholder="Enter chat title...",
                                label_visibility="collapsed",
                            )
                        with ren_col_ok:
                            if st.button("✓", key=f"save_ren_{cid}", help="Save title", use_container_width=True):
                                if update_conversation_title(cid, new_title_val, user_id=curr_uname):
                                    st.session_state.pop("renaming_conv_id", None)
                                    st.rerun()
                                else:
                                    st.warning("Chat title cannot be empty.")
                        with ren_col_cancel:
                            if st.button("✕", key=f"cancel_ren_{cid}", help="Cancel rename", use_container_width=True):
                                st.session_state.pop("renaming_conv_id", None)
                                st.rerun()

    # Display clean empty-state hero if no messages
    if not st.session_state.messages:
        st.markdown(f"""
        <div style="text-align: center; padding: 1.6rem 1rem 1.1rem 1rem;">
            <div style="position: relative; display: inline-block; margin-bottom: 1rem;">
                <img src="/app/static/lenai_logo_sm.png" alt="LenAI Logo" style="width: 84px; height: 84px; border-radius: 50%; box-shadow: {theme_palette['hero_shadow']}; border: 1.5px solid rgba(248, 113, 113, 0.48); object-fit: cover;">
            </div>
            <h2 class="lenai-title" style="font-weight: 800; margin-bottom: 0.35rem; font-family: 'JetBrains Mono', monospace; letter-spacing: -0.02em;">
                LenAI <span class="lenai-brand-grad">READY</span>
            </h2>
            <p class="lenai-muted" style="font-size: 0.88rem; max-width: 520px; margin: 0 auto 1.3rem auto; line-height: 1.55;">
                Local-first private workstation. Zero cloud telemetry. Connected to autonomous coding agents, live web search, and active memory sync.
            </p>
        </div>
        """, unsafe_allow_html=True)

    # Render Conversation History (window long threads UI for snappy reruns while keeping full context)
    _msgs_all = st.session_state.messages
    _hist_start_idx = 0
    if len(_msgs_all) > 40:
        show_earlier = st.checkbox(
            f"📜 Show earlier messages ({len(_msgs_all) - 40} older hidden for fast chat rendering)",
            value=False,
            key=f"show_older_{st.session_state.get('active_conv_id', 'cur')}",
        )
        if not show_earlier:
            _hist_start_idx = len(_msgs_all) - 40

    for idx in range(_hist_start_idx, len(_msgs_all)):
        msg = _msgs_all[idx]
        # Skip empty / blank assistant messages
        _msg_txt = str(msg.get("content") or "")
        if msg.get("role") == "assistant" and not _msg_txt.strip():
            continue
        with st.chat_message(msg["role"]):
            if msg.get("images"):
                cols_hist = st.columns(min(len(msg["images"]), 3))
                for i, img_data in enumerate(msg["images"]):
                    cols_hist[i % len(cols_hist)].image(img_data, use_container_width=True)
            if msg.get("role") == "assistant" and is_report_content(_msg_txt):
                render_executive_report_view(_msg_txt, default_title=active_title, key_prefix=f"hist_rep_{idx}")
            else:
                st.markdown(_msg_txt, unsafe_allow_html=True)
            if msg.get("role") == "assistant" and (
                "kb_video_meta:" in _msg_txt
                or "lenovo.com" in _msg_txt.lower()
                or "youtu" in _msg_txt.lower()
                or ".mp4" in _msg_txt.lower()
                or "Redirected Video Stream" in _msg_txt
            ):
                _curr_conv_id = st.session_state.get("active_conv_id", "default")
                _hist_vid_key = f"{_curr_conv_id}:{idx}"
                _prev_user_prompt = ""
                if idx > 0 and _msgs_all[idx - 1].get("role") == "user":
                    _prev_user_prompt = str(_msgs_all[idx - 1].get("content") or "")
                _hist_video_bundle = (
                    (st.session_state.get("msg_video_bundles") or {}).get(_hist_vid_key)
                    or _extract_kb_video_meta_from_text(_msg_txt, user_prompt=_prev_user_prompt)
                )
                if _hist_video_bundle:
                    _should_autoplay = (st.session_state.get("autoplay_video_key") == _hist_vid_key)
                    if _should_autoplay:
                        st.session_state["autoplay_video_key"] = ""
                    _render_kb_video_player(
                        _hist_video_bundle,
                        key_prefix=f"chat_vid_{_curr_conv_id}_{idx}",
                        autoplay=_should_autoplay,
                    )
            if msg.get("role") == "assistant":
                _hist_route_key = f"{st.session_state.get('active_conv_id', 'default')}:{idx}"
                _hist_route = (st.session_state.get("msg_route_meta") or {}).get(_hist_route_key)
                if _hist_route:
                    st.caption(f"🤖 Auto-selected: {_hist_route}")

    # Dockable Chatbox Model Selector Container (Auto-docked directly inside st.chat_input via JS)
    def on_chat_model_change():
        new_m = st.session_state.get("chat_model_selector")
        if new_m:
            set_preference("selected_model", new_m)
            st.session_state["selected_model_val"] = new_m
            st.session_state["settings_model_select"] = new_m

    cur_idx = selectable_models.index(selected_model) if selected_model in selectable_models else 0
    with st.container(key="chat_model_dock"):
        st.selectbox(
            "Active Model",
            options=selectable_models,
            index=cur_idx,
            key="chat_model_selector",
            on_change=on_chat_model_change,
            label_visibility="collapsed",
            help="Auto-select best local model via local LLM query analysis, or switch manually"
        )
    inject_chatbox_model_dock()

    # Chat Input Box (Native attachment support for uploading up to 5 files)
    default_prompt = st.session_state.pop("prompt_input", "")
    chat_submission = st.chat_input(
        "Ask anything, enter an MTM (e.g. 83J2003NIN) for PSREF specs, /prv, /tips, /search, /report, /code, /pull...",
        accept_file="multiple",
        key="main_chat_input"
    )

    # Extract submission content from chat input
    user_text = ""
    incoming_files = []

    if chat_submission is not None:
        if hasattr(chat_submission, "text"):
            user_text = chat_submission.text or ""
        elif isinstance(chat_submission, dict):
            user_text = chat_submission.get("text", "")
        elif isinstance(chat_submission, str):
            user_text = chat_submission

        if hasattr(chat_submission, "files"):
            incoming_files = list(chat_submission.files or [])
        elif isinstance(chat_submission, dict):
            incoming_files = list(chat_submission.get("files", []))

    # Cap to maximum 5 files at once
    if len(incoming_files) > 5:
        st.toast("⚠️ Maximum 5 files can be attached at once. Processing the first 5 files.", icon="⚠️")
        incoming_files = incoming_files[:5]

    prompt_to_use = user_text or default_prompt
    if not prompt_to_use.strip() and incoming_files:
        prompt_to_use = "Please review, summarize, and analyze the attached document(s)."

    if prompt_to_use or incoming_files:
        # Process attached files (up to 5) via document service
        file_proc = process_uploaded_files(incoming_files, max_files=5)
        attached_images_b64 = file_proc["attached_images_b64"]
        raw_images_b64 = file_proc["raw_images_b64"]
        attached_docs_context = file_proc["attached_docs_context"]
        pills_summary = file_proc["pills_summary"]
        collapsible_html = file_proc["collapsible_html"]

        # Prepare saved and displayed message
        display_parts = []
        if pills_summary:
            display_parts.append(pills_summary + "\n")
        display_parts.append(prompt_to_use)
        if collapsible_html:
            display_parts.append(collapsible_html)

        final_user_content = "\n".join(display_parts)

        # Check if conversation needs an automatic descriptive title (like ChatGPT / Gemini)
        if active_title in ["New Chat", "New Conversation"] and not st.session_state.messages:
            auto_title = prompt_to_use.replace("/image", "").replace("/report", "").replace("/code", "").replace("/pull", "").replace("/prv", "").replace("/tips", "").replace("/psref", "").strip()[:32]
            if auto_title:
                update_conversation_title(st.session_state["active_conv_id"], auto_title)

        # Save user message to persistent SQLite
        save_chat_message(st.session_state["active_conv_id"], "user", final_user_content, attached_images_b64)

        st.session_state.messages.append({
            "role": "user",
            "content": final_user_content,
            "images": attached_images_b64,
            "raw_images": raw_images_b64
        })

        with st.chat_message("user"):
            if attached_images_b64:
                cols_img = st.columns(min(len(attached_images_b64), 3))
                for i, img_uri in enumerate(attached_images_b64):
                    cols_img[i % len(cols_img)].image(img_uri, use_container_width=True)
            st.markdown(final_user_content, unsafe_allow_html=True)

        # Assistant processing
        t_action_start = time.perf_counter()
        with st.chat_message("assistant"):
            # Notice if user types deprecated /image command
            if prompt_to_use.strip().startswith("/image"):
                response_text = "ℹ️ **Image generation has been removed.** LenAI is focused on conversational Chat, Autonomous Coding (`/code`), Executive Reports (`/report`), and Live Web Search (`/search`)."
                st.info(response_text)
                save_chat_message(st.session_state["active_conv_id"], "assistant", response_text)
                st.session_state.messages.append({"role": "assistant", "content": response_text})

            # Check for report generation command or natural language report/PDF request
            is_rep, report_title, rep_scope, rep_attached_ctx = detect_report_request(
                prompt_to_use, attached_docs_context, st.session_state.messages
            )

            if prompt_to_use.strip().startswith("/image"):
                pass

            elif is_rep and not prompt_to_use.strip().lower().startswith(("/tips", "/kb", "!tips", "!kb", "/psref", "!psref", "/sop", "!sop", "/policy", "!policy")):
                status_box = st.empty()
                status_box.markdown(
                    render_thinking_badge("analysing", f"Evaluating technical architecture and diagnostics for '{report_title}'..."),
                    unsafe_allow_html=True
                )
                
                from app.services.report_generator_service import (
                    EXECUTIVE_SYSTEM_PROMPT, build_executive_report_prompt, style_report_markdown
                )

                _rep_route = _resolve_turn_model(
                    prompt_to_use,
                    has_documents=bool(rep_attached_ctx),
                    status_slot=status_box,
                )
                _rep_model = _rep_route["model"]

                status_box.markdown(
                    render_thinking_badge("processing", f"Synthesizing customer-ready executive report with {_rep_model}..."),
                    unsafe_allow_html=True
                )

                exec_prompt = build_executive_report_prompt(
                    report_title=report_title,
                    scope=rep_scope,
                    active_memories=active_memories,
                    attached_context=rep_attached_ctx
                )

                try:
                    response = run_async(ollama_service.generate(
                        model=_rep_model,
                        prompt=exec_prompt,
                        system=EXECUTIVE_SYSTEM_PROMPT,
                        temperature=0.3,
                        context_length=max(context_tokens, 8192)
                    ))
                    rep_text = getattr(response, "response", None) or (response.get("response") if isinstance(response, dict) else str(response))
                    rep_text = rep_text.strip()
                    status_box.empty()
                    render_executive_report_view(rep_text, default_title=report_title, key_prefix="live_rep")
                    if _rep_route["auto_selected"]:
                        _rep_msg_key = f"{st.session_state['active_conv_id']}:{len(st.session_state.messages)}"
                        st.session_state.setdefault("msg_route_meta", {})[_rep_msg_key] = _rep_route["reason"]
                        st.caption(f"🤖 Auto-selected: {_rep_route['reason']}")
                    save_chat_message(st.session_state["active_conv_id"], "assistant", rep_text)
                    st.session_state.messages.append({"role": "assistant", "content": rep_text})
                    audit_service.record_event(
                        username=curr_uname,
                        user_role=user_role,
                        event_type="report",
                        model_used=_rep_model,
                        conversation_id=st.session_state["active_conv_id"],
                        tokens_est=estimate_tokens(prompt_to_use) + estimate_tokens(rep_text),
                        duration_ms=int((time.perf_counter() - t_action_start) * 1000),
                        details=f"Report: {report_title[:80]}",
                    )
                except Exception as e:
                    status_box.empty()
                    err_msg = f"⚠️ Could not generate report with `{_rep_model}`: {str(e)}"
                    st.error(err_msg)
                    save_chat_message(st.session_state["active_conv_id"], "assistant", err_msg)
                    st.session_state.messages.append({"role": "assistant", "content": err_msg})
                    audit_service.record_event(
                        username=curr_uname,
                        user_role=user_role,
                        event_type="report",
                        model_used=_rep_model,
                        conversation_id=st.session_state["active_conv_id"],
                        duration_ms=int((time.perf_counter() - t_action_start) * 1000),
                        status="error",
                        details=str(e)[:180],
                    )

            # Check for inline /code command
            elif prompt_to_use.strip().startswith("/code "):
                code_task = prompt_to_use.strip()[6:].strip()
                status_box = st.empty()
                status_box.markdown(
                    render_thinking_badge("analysing", f"Analysing workspace files for task: '{code_task}'..."),
                    unsafe_allow_html=True
                )

                task_res = run_async(coding_agent_service.create_task(
                    task_description=code_task,
                    workspace_path=str(current_user.get("workspace_path", settings.workspace_root))
                ))
                coding_prompt = f"You are an expert autonomous software engineer. The user requested:\n{code_task}\n\nProvide an execution plan and code implementation."
                _code_route = _resolve_turn_model(prompt_to_use, status_slot=status_box)
                _code_model = _code_route["model"]

                status_box.markdown(
                    render_thinking_badge("processing", f"Drafting syntax-safe unified diff with {_code_model}..."),
                    unsafe_allow_html=True
                )

                plan_parts = []
                async def stream_coding_plan():
                    async for chunk in ollama_service.chat_stream(
                        model=_code_model,
                        messages=[{"role": "user", "content": coding_prompt}],
                        temperature=0.2
                    ):
                        plan_parts.append(chunk)
                run_async(stream_coding_plan())
                plan_response = "".join(plan_parts) if plan_parts else "Coding plan generated."
                run_async(coding_agent_service.submit_plan_and_diff(task_res.id, plan_response, ["workspace"], plan_response))
                out = f"### 💻 Coding Agent Plan (Task `{task_res.id[:8]}`)\n\n**Objective:** {code_task}\n\n{plan_response}"
                status_box.empty()
                st.markdown(out)
                if _code_route["auto_selected"]:
                    _code_msg_key = f"{st.session_state['active_conv_id']}:{len(st.session_state.messages)}"
                    st.session_state.setdefault("msg_route_meta", {})[_code_msg_key] = _code_route["reason"]
                    st.caption(f"🤖 Auto-selected: {_code_route['reason']}")
                save_chat_message(st.session_state["active_conv_id"], "assistant", out)
                st.session_state.messages.append({"role": "assistant", "content": out})
                audit_service.record_event(
                    username=curr_uname,
                    user_role=user_role,
                    event_type="code",
                    model_used=_code_model,
                    conversation_id=st.session_state["active_conv_id"],
                    tokens_est=estimate_tokens(prompt_to_use) + estimate_tokens(plan_response),
                    duration_ms=int((time.perf_counter() - t_action_start) * 1000),
                    details=f"Inline /code: {code_task[:80]}",
                )

            # Check for inline /pull or /install command
            elif prompt_to_use.strip().startswith(("/pull ", "/install ")):
                pull_target_raw = prompt_to_use.strip().split(maxsplit=1)[1].strip()
                parsed_pulls = parse_model_names(pull_target_raw)
                if not parsed_pulls:
                    parsed_pulls = [pull_target_raw]

                if len(parsed_pulls) > 1:
                    model_download_manager.start_multiple_downloads(parsed_pulls)
                    models_badges = " • ".join(f"`{m}`" for m in parsed_pulls)
                    out_msg = (
                        f"### 📦 Multi-Model Background Download Started\n\n"
                        f"Initiated concurrent background downloads for **{len(parsed_pulls)} models**:\n\n"
                        f"{models_badges}\n\n"
                        f"- ⚡ All models are downloading concurrently in independent background threads.\n"
                        f"- 📊 Monitor live WinXP progress bars and cancel/stop controls in **More → Engines & Diagnostics**."
                    )
                    st.markdown(out_msg)
                    save_chat_message(st.session_state["active_conv_id"], "assistant", out_msg)
                    st.session_state.messages.append({"role": "assistant", "content": out_msg})
                    audit_service.record_event(
                        username=curr_uname,
                        user_role=user_role,
                        event_type="pull",
                        model_used=", ".join(parsed_pulls),
                        conversation_id=st.session_state["active_conv_id"],
                        details=f"Multi-model pull ({len(parsed_pulls)})",
                    )
                else:
                    pull_target = parsed_pulls[0]
                    status_box = st.empty()
                    pull_state = {"status": "downloading", "pct": 0.0}
                    
                    async def chat_pull_stream():
                        status_box.markdown(
                            render_winxp_progress_bar(
                                percent=0.0,
                                status="downloading",
                                detail=f"Contacting Ollama registry for '{pull_target}'...",
                                is_indeterminate=True
                            ),
                            unsafe_allow_html=True
                        )
                        async for chunk in ollama_service.pull_model(pull_target):
                            st_val = chunk.get("status", "downloading")
                            completed = chunk.get("completed", 0)
                            total = chunk.get("total", 0)
                            pct = chunk.get("percent")

                            if pct is not None:
                                pull_state["pct"] = float(pct)
                                is_ind = False
                            elif total and completed and total > 0:
                                pull_state["pct"] = round((completed / total) * 100, 1)
                                is_ind = False
                            else:
                                is_ind = (st_val != "success")

                            detail_str = st_val
                            if total > 0:
                                comp_mb = round(completed / (1024 * 1024), 1)
                                tot_mb = round(total / (1024 * 1024), 1)
                                detail_str = f"{st_val} ({comp_mb} MB / {tot_mb} MB)"

                            if st_val == "success":
                                pull_state["status"] = "complete"
                                pull_state["pct"] = 100.0
                                status_box.markdown(
                                    render_winxp_progress_bar(
                                        percent=100.0,
                                        status="complete",
                                        detail=f"Model '{pull_target}' successfully installed.",
                                        is_indeterminate=False
                                    ),
                                    unsafe_allow_html=True
                                )
                                break
                            else:
                                pull_state["status"] = "downloading"
                                status_box.markdown(
                                    render_winxp_progress_bar(
                                        percent=pull_state["pct"],
                                        status="downloading",
                                        detail=detail_str,
                                        is_indeterminate=is_ind
                                    ),
                                    unsafe_allow_html=True
                                )

                    try:
                        run_async(chat_pull_stream())
                        final_html = render_winxp_progress_bar(
                            percent=100.0,
                            status="complete",
                            detail=f"Model '{pull_target}' successfully installed into local registry.",
                            is_indeterminate=False
                        )
                        status_box.markdown(final_html, unsafe_allow_html=True)
                        out_msg = f"### 📦 Model Download\n\n{final_html}\n\nModel `{pull_target}` is now installed and ready for inference."
                        save_chat_message(st.session_state["active_conv_id"], "assistant", out_msg)
                        st.session_state.messages.append({"role": "assistant", "content": out_msg})
                        audit_service.record_event(
                            username=curr_uname,
                            user_role=user_role,
                            event_type="pull",
                            model_used=pull_target,
                            conversation_id=st.session_state["active_conv_id"],
                            duration_ms=int((time.perf_counter() - t_action_start) * 1000),
                            details=f"Pulled model {pull_target}",
                        )
                    except Exception as e:
                        status_box.empty()
                        err_msg = f"❌ Failed to download model `{pull_target}`: {e}"
                        st.error(err_msg)
                        save_chat_message(st.session_state["active_conv_id"], "assistant", err_msg)
                        st.session_state.messages.append({"role": "assistant", "content": err_msg})
                        audit_service.record_event(
                            username=curr_uname,
                            user_role=user_role,
                            event_type="pull",
                            model_used=pull_target,
                            conversation_id=st.session_state["active_conv_id"],
                            duration_ms=int((time.perf_counter() - t_action_start) * 1000),
                            status="error",
                            details=str(e)[:180],
                        )

            # Direct Lenovo PSREF Specification lookup (standalone MT/MTM or /psref command)
            elif (psref_direct := detect_psref_intent(prompt_to_use)) and psref_direct.get("explicit"):
                status_box = st.empty()
                status_box.markdown(
                    render_thinking_badge("analysing", f"Looking up Lenovo PSREF specifications for '{psref_direct['code']}' ..."),
                    unsafe_allow_html=True,
                )
                if st.session_state.get("enable_web_search_val", True):
                    psref_res = psref_service.lookup_sync(psref_direct["code"])
                else:
                    psref_res = psref_service.get_cached(psref_direct["code"]) or {
                        "found": False,
                        "requested_code": psref_direct["code"],
                        "error": "Web Search is disabled in Settings and this code is not in local PSREF cache.",
                    }
                out_msg = format_psref_markdown(psref_res)
                status_box.markdown(out_msg, unsafe_allow_html=True)
                save_chat_message(st.session_state["active_conv_id"], "assistant", out_msg)
                st.session_state.messages.append({"role": "assistant", "content": out_msg})
                audit_service.record_event(
                    username=curr_uname,
                    user_role=user_role,
                    event_type="psref",
                    model_used="psref-live",
                    conversation_id=st.session_state["active_conv_id"],
                    tokens_est=estimate_tokens(prompt_to_use) + estimate_tokens(out_msg),
                    duration_ms=int((time.perf_counter() - t_action_start) * 1000),
                    status="success" if psref_res.get("found") else "error",
                    details=f"PSREF {psref_direct.get('lookup_type', '').upper()}: {psref_direct['code']}",
                )

            # Direct Part Removal Video command (/prv <model | MT | MTM | HT ID> [part])
            elif (prv_cmd := parse_prv_command(prompt_to_use)) is not None:
                prv_q = prv_cmd["query"]
                if not prv_q:
                    out_msg = (
                        "### 🎬 Part Removal Video Search (`/prv`)\n\n"
                        "Enter a **Model Name**, **Machine Type (MT)**, **10-char MTM**, or **HT Solution ID**, optionally followed by a component name:\n"
                        "- `/prv ThinkPad T14 Gen 4`\n"
                        "- `/prv ThinkPad X1 Carbon Gen 12 battery`\n"
                        "- `/prv 83HX00A5IN`\n"
                        "- `/prv 21CB keyboard`\n\n"
                        "You can also open **🎬 Part Removal Videos** from the left sidebar to browse and filter visually."
                    )
                    st.markdown(out_msg)
                    save_chat_message(st.session_state["active_conv_id"], "assistant", out_msg)
                    st.session_state.messages.append({"role": "assistant", "content": out_msg})
                else:
                    status_box = st.empty()
                    status_box.markdown(
                        render_thinking_badge("analysing", f"Searching Part Removal Videos for '{prv_q[:45]}' ..."),
                        unsafe_allow_html=True,
                    )
                    _kb_svc = _ensure_kb_video_resolver()
                    use_live = bool(st.session_state.get("enable_web_search_val", True))
                    prv_matches = _kb_svc.search_part_removal_videos(
                        prv_q,
                        limit=6,
                        min_score=15.0,
                        psref_lookup_fn=psref_service.lookup_sync if use_live else None,
                        part_hint=prv_cmd["part_hint"],
                    )
                    prv_bundle = _resolve_chat_kb_videos(prv_q, prv_matches, require_video_intent=False) if prv_matches else None

                    if prv_matches:
                        top_m = prv_matches[0]
                        exact_lbl = f"✅ {top_m.get('match_reason', 'Exact Match')}" if top_m.get("exact_match") else f"🔎 {top_m.get('match_reason', 'Closest Match')} *(exact sub-model not listed in workbook)*"
                        lines_prv = [
                            f"### 🎬 Part Removal Video: **{top_m.get('model_names') or top_m.get('title')}**",
                            f"- **Match:** {exact_lbl}" + (f" • **MT:** `{top_m['machine_types']}`" if top_m.get("machine_types") else "") + (f" • **ID:** `{top_m['issue_code']}`" if top_m.get("issue_code") else ""),
                        ]
                        if prv_bundle and prv_bundle.get("recommended_video"):
                            rec_v = prv_bundle["recommended_video"]
                            lines_prv.append(
                                f"- **Matched Video:** **{rec_v.get('title', 'Video')}** "
                                f"([▶ Direct Video]({rec_v.get('url', '')}) • [Support Page]({prv_bundle.get('resolved_url', '')}))"
                            )
                            if prv_bundle.get("videos"):
                                avail = ", ".join(v.get("title", "") for v in prv_bundle["videos"][:12] if v.get("title"))
                                if len(prv_bundle["videos"]) > 12:
                                    avail += f" (+{len(prv_bundle['videos']) - 12} more)"
                                lines_prv.append(f"- **All Component Videos ({len(prv_bundle['videos'])}):** {avail}")
                        elif top_m.get("links"):
                            disp_u = _rewrite_support_url_for_display(top_m["links"][0]["url"])
                            lines_prv.append(f"- **Support Guide Link:** [{top_m.get('issue_code') or 'Open Video Guide'}]({disp_u})")
                        if len(prv_matches) > 1:
                            alt_bits = []
                            for am in prv_matches[1:4]:
                                alt_u = _rewrite_support_url_for_display(am["links"][0]["url"]) if am.get("links") else ""
                                mt_hint = f" (`{am['machine_types'][:24]}`)" if am.get("machine_types") else ""
                                if alt_u:
                                    alt_bits.append(f"[{am.get('model_names', 'Model')}]({alt_u}){mt_hint}")
                                else:
                                    alt_bits.append(f"{am.get('model_names', 'Model')}{mt_hint}")
                            lines_prv.append("- **Other Close Matches:** " + " • ".join(alt_bits))
                        lines_prv.append(_build_kb_citations_markdown([], video_bundle=prv_bundle).lstrip("\n"))
                        out_msg = "\n".join(x for x in lines_prv if x)
                        _vid_meta_comment = _build_kb_video_metadata_comment(prv_bundle)
                        if _vid_meta_comment:
                            out_msg += _vid_meta_comment
                    else:
                        out_msg = f"⚠️ No Part Removal Video entry matched `{prv_q}`. Open **🎬 Part Removal Videos** in the sidebar to browse or try a shorter model name / 4-char Machine Type."

                    status_box.markdown(out_msg, unsafe_allow_html=True)
                    if prv_bundle:
                        _new_msg_key = f"{st.session_state['active_conv_id']}:{len(st.session_state.messages)}"
                        st.session_state.setdefault("msg_video_bundles", {})[_new_msg_key] = prv_bundle
                        if prv_bundle.get("videos"):
                            st.session_state["autoplay_video_key"] = _new_msg_key
                    save_chat_message(st.session_state["active_conv_id"], "assistant", out_msg)
                    st.session_state.messages.append({"role": "assistant", "content": out_msg})
                    audit_service.record_event(
                        username=curr_uname,
                        user_role=user_role,
                        event_type="prv",
                        model_used="prv-direct",
                        conversation_id=st.session_state["active_conv_id"],
                        tokens_est=estimate_tokens(prompt_to_use) + estimate_tokens(out_msg),
                        duration_ms=int((time.perf_counter() - t_action_start) * 1000),
                        status="success" if prv_matches else "miss",
                        details=f"/prv: {prv_q[:70]} ({len(prv_matches)} hits)",
                    )

            # Standard Chat Inference
            else:
                # 1. Build context with Active Memories from ChatGPT, Claude, Cursor, etc.
                memory_lines = []
                for m in active_memories:
                    src = m.get("source_tool", "custom").upper()
                    memory_lines.append(f"- [{src}] {m['key']}: {m['content']}")
                
                # Only persist system instruction if it changed from saved DB preference
                if system_instruction != saved_sys_inst:
                    set_preference("system_instruction", system_instruction)
                
                effective_system = system_instruction
                if memory_lines:
                    effective_system += "\n\n### Active Long-Term Memories & AI Tool Guidelines:\n" + "\n".join(memory_lines)

                clean_prompt = prompt_to_use.strip()
                explicit_kb = clean_prompt.lower().startswith(("/tips ", "/kb ", "!tips ", "!kb "))
                kb_query_target = clean_prompt.split(maxsplit=1)[1].strip() if explicit_kb else clean_prompt
                kb_matches = []
                kb_citations_md = ""
                kb_matched_assets = []
                kb_video_bundle = None
                _kb_svc = _ensure_kb_video_resolver()
                kb_intent = _kb_svc.detect_chat_kb_intent(clean_prompt)
                wants_tips = bool(kb_intent.get("show_tips"))
                wants_video = bool(kb_intent.get("show_video"))

                response_placeholder = st.empty()

                # Automatic Lenovo PSREF lookup whenever user enters an MTM or asks MT specs
                psref_intent = detect_psref_intent(clean_prompt)
                psref_res: Optional[Dict[str, Any]] = None
                psref_citations_md = ""
                if psref_intent:
                    response_placeholder.markdown(
                        render_thinking_badge("analysing", f"Looking up Lenovo PSREF for '{psref_intent['code']}' ..."),
                        unsafe_allow_html=True,
                    )
                    if st.session_state.get("enable_web_search_val", True):
                        psref_res = psref_service.lookup_sync(psref_intent["code"])
                    else:
                        psref_res = psref_service.get_cached(psref_intent["code"])
                    if psref_res and psref_res.get("found"):
                        _psref_ctx = format_psref_llm_context(psref_res)
                        if _psref_ctx:
                            effective_system += f"\n\n---\n{_psref_ctx}"
                        if psref_intent.get("wants_specs"):
                            psref_citations_md = (
                                f"\n\n---\n**📋 Official PSREF Source:** "
                                f"[{psref_res.get('product_name', psref_intent['code'])} ({psref_res.get('model_code') or psref_res.get('machine_type')})]"
                                f"({psref_res.get('psref_url', 'https://psref.lenovo.com/')})"
                            )
                        # Enrich KB/Video query with PSREF product name & Machine Type when MTM was supplied
                        if (wants_tips or wants_video) and psref_res.get("machine_type"):
                            kb_query_target = f"{kb_query_target} {psref_res.get('product_name', '')} {psref_res.get('machine_type', '')}".strip()

                # Internal Lenovo Tips & Resources KB / Video lookup (strictly on user request)
                if wants_tips or wants_video:
                    badge_msg = (
                        f"Searching Lenovo Part Removal Videos for '{kb_query_target[:42]}' ..."
                        if (wants_video and not wants_tips)
                        else f"Searching Lenovo Tips & Resources KB for '{kb_query_target[:42]}' ..."
                    )
                    response_placeholder.markdown(
                        render_thinking_badge("analysing", badge_msg),
                        unsafe_allow_html=True,
                    )
                    try:
                        if wants_video and not wants_tips:
                            kb_matches = _kb_svc.search_part_removal_videos(
                                kb_query_target,
                                limit=6,
                                min_score=12.0,
                                psref_lookup_fn=psref_service.lookup_sync if st.session_state.get("enable_web_search_val", True) else None,
                            )
                            kb_video_bundle = _resolve_chat_kb_videos(
                                kb_query_target,
                                kb_matches,
                                require_video_intent=False,
                            )
                            if kb_video_bundle:
                                _vid_ctx_str = _format_resolved_video_llm_context(kb_video_bundle)
                                if _vid_ctx_str:
                                    effective_system += f"\n\n---\n{_vid_ctx_str}"
                            elif kb_matches:
                                effective_system += f"\n\n---\n{_kb_svc.format_context_for_llm(kb_query_target, kb_matches[:2])}"
                            kb_citations_md = _build_kb_citations_markdown(
                                [],
                                video_bundle=kb_video_bundle,
                            )
                        else:
                            raw_kb_matches = _kb_svc.search(
                                kb_query_target,
                                limit=12 if not wants_video else 8,
                                min_score=10.0 if explicit_kb else 25.0,
                            )
                            if wants_video:
                                kb_matches = raw_kb_matches[:6]
                                kb_video_bundle = _resolve_chat_kb_videos(
                                    kb_query_target,
                                    kb_matches,
                                    require_video_intent=False,
                                )
                            else:
                                kb_matches = [
                                    m for m in raw_kb_matches
                                    if not _is_video_only_kb_entry(m)
                                ][:6]
                                kb_video_bundle = None

                            if kb_matches:
                                kb_ctx_str = _kb_svc.format_context_for_llm(kb_query_target, kb_matches)
                                effective_system += f"\n\n---\n{kb_ctx_str}"
                                kb_matched_assets = _collect_kb_assets(kb_matches)
                            if kb_video_bundle:
                                _vid_ctx_str = _format_resolved_video_llm_context(kb_video_bundle)
                                if _vid_ctx_str:
                                    effective_system += f"\n\n{_vid_ctx_str}"
                            if kb_matches or kb_video_bundle:
                                kb_citations_md = _build_kb_citations_markdown(
                                    kb_matches, video_bundle=kb_video_bundle
                                )
                    except Exception:
                        kb_matches = []
                        kb_video_bundle = None

                # Internal Lenovo SOPs & Policies lookup + Smart Local-LLM Model Auto-Selection
                sop_intent = sop_policy_service.detect_chat_sop_intent(clean_prompt)
                _chat_route = _resolve_turn_model(
                    clean_prompt,
                    has_images=bool(raw_images_b64),
                    has_documents=bool(attached_docs_context),
                    grounded_hints={
                        "show_sop": bool(sop_intent.get("show_sop")),
                        "show_tips": wants_tips,
                        "show_video": wants_video,
                        "has_psref": bool(psref_res and psref_res.get("found")),
                    },
                    status_slot=response_placeholder,
                )
                turn_model = _chat_route["model"]
                _llm_ana = _chat_route.get("analysis") or {}
                if (
                    not sop_intent.get("show_sop")
                    and _chat_route.get("used_llm")
                    and _llm_ana.get("needs_sop")
                    and _llm_ana.get("task_category") == "lenovo_support"
                    and not explicit_kb
                    and not wants_tips
                    and not wants_video
                    and not clean_prompt.lower().startswith(("/tips", "/kb", "/psref", "/prv", "/search", "/code"))
                ):
                    sop_intent = {"show_sop": True, "explicit": False, "query": clean_prompt}

                sop_matches: List[Dict[str, Any]] = []
                sop_citations_md = ""
                sop_image_items: List[Tuple[str, str]] = []
                if sop_intent.get("show_sop"):
                    response_placeholder.markdown(
                        render_thinking_badge("analysing", f"Searching SOPs & Policies for '{sop_intent['query'][:42]}' ..."),
                        unsafe_allow_html=True,
                    )
                    try:
                        sop_matches = sop_policy_service.search(sop_intent["query"], limit=5)
                        if sop_matches:
                            _sop_ctx = sop_policy_service.format_context_for_llm(sop_intent["query"], sop_matches)
                            if _sop_ctx:
                                effective_system += f"\n\n---\n{_sop_ctx}"
                            sop_citations_md = sop_policy_service.format_sop_citations_markdown(sop_matches)
                            seen_img_uris: Set[str] = set()
                            for sm in sop_matches:
                                uri = sm.get("image_data_uri") or ""
                                if uri and uri not in seen_img_uris:
                                    seen_img_uris.add(uri)
                                    sop_image_items.append((uri, str(sm.get("title") or sm.get("source_file") or "Policy")))
                    except Exception:
                        sop_matches = []

                # Check for live web search intent or explicit /search command
                search_query_target = None
                if clean_prompt.startswith(("/search ", "!search ", "/web ")):
                    search_query_target = clean_prompt.split(maxsplit=1)[1].strip()
                elif (
                    not explicit_kb
                    and not wants_tips
                    and not wants_video
                    and not sop_matches
                    and not (psref_res and psref_res.get("found"))
                    and st.session_state.get("enable_web_search_val", True)
                ):
                    search_query_target = web_search_service.detect_search_intent(clean_prompt)

                search_citations_md = ""

                if search_query_target:
                    response_placeholder.markdown(
                        render_thinking_badge("analysing", f"Searching live web & Wikipedia for '{search_query_target[:42]}' ..."),
                        unsafe_allow_html=True
                    )
                    try:
                        search_results = run_async(web_search_service.search(search_query_target, max_results=5))
                        if search_results:
                            search_ctx_str = web_search_service.format_search_context(search_query_target, search_results)
                            effective_system += f"\n\n---\n{search_ctx_str}"
                            c_items = []
                            for idx, res_item in enumerate(search_results, start=1):
                                t = res_item.get("title", "Source")
                                u = res_item.get("url", "#")
                                s = res_item.get("source", "web")
                                c_items.append(f"- **[{idx}]** [{t}]({u}) • `{s}`")
                            search_citations_md = "\n\n---\n**🌐 Verified Web Sources & Citations:**\n" + "\n".join(c_items)
                    except Exception as s_err:
                        pass

                # Format conversation history for Ollama (retain only topic-relevant prior turns like ChatGPT/Gemini)
                prior_history = list(st.session_state.messages[:-1])
                current_user_turn = st.session_state.messages[-1:]
                has_fresh_ctx = bool(
                    kb_matches
                    or kb_video_bundle
                    or sop_matches
                    or (psref_res and psref_res.get("found"))
                    or search_query_target
                    or attached_docs_context
                )
                routed_hist = select_relevant_chat_history(
                    clean_prompt,
                    prior_history,
                    has_fresh_context=has_fresh_ctx,
                )
                scope_note = build_context_scope_note(routed_hist["topic_shifted"])
                if scope_note:
                    effective_system += f"\n\n---\n{scope_note}"

                ollama_messages = [{"role": "system", "content": effective_system}]
                for m in routed_hist["messages"] + current_user_turn:
                    msg_item = {"role": m["role"], "content": _strip_kb_video_meta_comment(m["content"])}
                    if m.get("raw_images"):
                        msg_item["images"] = m["raw_images"]
                    ollama_messages.append(msg_item)

                full_response_parts = []

                # Phase 1: Analysing animation
                response_placeholder.markdown(
                    render_thinking_badge("analysing", f"Analysing prompt with {len(active_memories)} active memories..."),
                    unsafe_allow_html=True
                )

                try:
                    # Phase 2: Thinking animation
                    _think_lbl = (
                        f"Auto-selected {turn_model} ({_chat_route['reason'].split(' -> ')[0]}) • Thinking..."
                        if _chat_route["auto_selected"]
                        else f"Thinking ({turn_model})..."
                    )
                    response_placeholder.markdown(
                        render_thinking_badge("thinking", _think_lbl),
                        unsafe_allow_html=True
                    )

                    thinking_parts = []
                    full_response_parts = []

                    # Phase 3: Token streaming from Ollama dispatched onto shared persistent background event loop
                    stream_q = queue.Queue()
                    stream_done = object()
                    stream_err = []

                    async def _stream_producer():
                        try:
                            async for event in ollama_service.chat_stream_detailed(
                                model=turn_model,
                                messages=ollama_messages,
                                temperature=temperature,
                                context_length=context_tokens
                            ):
                                stream_q.put(event)
                        except Exception as ex:
                            stream_err.append(ex)
                        finally:
                            stream_q.put(stream_done)

                    stream_future = asyncio.run_coroutine_threadsafe(_stream_producer(), _get_shared_async_loop())

                    last_ui_flush = 0.0
                    dirty_phase = None

                    def _flush_interval_for_len(chars_len: int) -> float:
                        return 0.14 if chars_len > 1800 else 0.08

                    while True:
                        try:
                            ev = stream_q.get(timeout=0.03)
                        except queue.Empty:
                            now_ts = time.perf_counter()
                            cur_len = sum(len(p) for p in full_response_parts)
                            if dirty_phase and (now_ts - last_ui_flush) >= _flush_interval_for_len(cur_len):
                                if dirty_phase == "content" and full_response_parts:
                                    response_placeholder.markdown("".join(full_response_parts) + "▌")
                                elif dirty_phase == "thinking" and thinking_parts:
                                    recent_th = "".join(thinking_parts)[-90:].replace("\n", " ").strip()
                                    response_placeholder.markdown(
                                        render_thinking_badge("thinking", f"Reasoning ({turn_model}): {recent_th}..."),
                                        unsafe_allow_html=True
                                    )
                                last_ui_flush = now_ts
                                dirty_phase = None
                            if stream_future.done() and stream_q.empty():
                                break
                            continue

                        if ev is stream_done:
                            break

                        ev_type = ev.get("type")
                        if ev_type == "thinking":
                            thinking_parts.append(ev.get("text", ""))
                            dirty_phase = "thinking"
                        elif ev_type == "content":
                            full_response_parts.append(ev.get("text", ""))
                            dirty_phase = "content"

                        # Drain any immediately queued chunks before rendering
                        while True:
                            try:
                                next_ev = stream_q.get_nowait()
                                if next_ev is stream_done:
                                    ev = stream_done
                                    break
                                if next_ev.get("type") == "thinking":
                                    thinking_parts.append(next_ev.get("text", ""))
                                    if dirty_phase != "content":
                                        dirty_phase = "thinking"
                                elif next_ev.get("type") == "content":
                                    full_response_parts.append(next_ev.get("text", ""))
                                    dirty_phase = "content"
                            except queue.Empty:
                                break

                        now_ts = time.perf_counter()
                        if ev is stream_done:
                            break
                        cur_len = sum(len(p) for p in full_response_parts)
                        if dirty_phase and (now_ts - last_ui_flush) >= _flush_interval_for_len(cur_len):
                            if dirty_phase == "content" and full_response_parts:
                                response_placeholder.markdown("".join(full_response_parts) + "▌")
                            elif dirty_phase == "thinking" and thinking_parts:
                                recent_th = "".join(thinking_parts)[-90:].replace("\n", " ").strip()
                                response_placeholder.markdown(
                                    render_thinking_badge("thinking", f"Reasoning ({turn_model}): {recent_th}..."),
                                    unsafe_allow_html=True
                                )
                            last_ui_flush = now_ts
                            dirty_phase = None

                    try:
                        stream_future.result(timeout=2.0)
                    except Exception:
                        pass
                    if stream_err:
                        raise stream_err[0]

                    final_preview = "".join(full_response_parts)
                    if not final_preview and thinking_parts:
                        final_preview = f"**Diagnostic Analysis & Findings:**\n\n{''.join(thinking_parts).strip()}"
                    if final_preview:
                        response_placeholder.markdown(final_preview)

                    full_response = "".join(full_response_parts).strip()
                    if not full_response and thinking_parts:
                        full_response = f"**Diagnostic Analysis & Findings:**\n\n{''.join(thinking_parts).strip()}"

                    if not full_response:
                        full_response = "⚠️ The inference completed without generating content. Please retry or adjust model parameters."

                    if kb_citations_md and kb_citations_md not in full_response:
                        full_response += kb_citations_md

                    if sop_citations_md and sop_citations_md not in full_response:
                        full_response += sop_citations_md

                    if psref_citations_md and psref_citations_md not in full_response:
                        full_response += psref_citations_md

                    if search_citations_md and search_citations_md not in full_response:
                        full_response += search_citations_md

                    _vid_meta_comment = _build_kb_video_metadata_comment(kb_video_bundle)
                    if _vid_meta_comment and "<!-- kb_video_meta:" not in full_response:
                        full_response += _vid_meta_comment

                    assistant_img_items = [
                        (a["data_uri"], a.get("caption", ""))
                        for a in kb_matched_assets
                        if a.get("data_uri")
                    ] + sop_image_items
                    assistant_images = [uri for uri, _ in assistant_img_items]

                    if is_report_content(full_response):
                        response_placeholder.empty()
                        render_executive_report_view(full_response, default_title=active_title, key_prefix="live_chat_rep")
                    else:
                        response_placeholder.markdown(full_response, unsafe_allow_html=True)

                    if assistant_img_items:
                        cols_kb_img = st.columns(min(len(assistant_img_items), 3))
                        for k_i, (k_uri, k_cap) in enumerate(assistant_img_items):
                            cols_kb_img[k_i % len(cols_kb_img)].image(k_uri, caption=k_cap, use_container_width=True)

                    _new_msg_key = f"{st.session_state['active_conv_id']}:{len(st.session_state.messages)}"
                    if kb_video_bundle:
                        st.session_state.setdefault("msg_video_bundles", {})[_new_msg_key] = kb_video_bundle
                        if kb_video_bundle.get("videos"):
                            st.session_state["autoplay_video_key"] = _new_msg_key
                    if _chat_route["auto_selected"]:
                        st.session_state.setdefault("msg_route_meta", {})[_new_msg_key] = _chat_route["reason"]
                        st.caption(f"🤖 Auto-selected: {_chat_route['reason']}")

                    save_chat_message(st.session_state["active_conv_id"], "assistant", full_response, assistant_images)
                    st.session_state.messages.append({"role": "assistant", "content": full_response, "images": assistant_images})
                    _ev_kind = (
                        "search"
                        if search_query_target
                        else (
                            "sop"
                            if sop_matches
                            else ("tips" if (explicit_kb or kb_matches or kb_video_bundle) else "chat")
                        )
                    )
                    _ev_detail = (
                        f"Web search: {search_query_target[:60]}"
                        if search_query_target
                        else (
                            f"SOPs & Policies ({len(sop_matches)} matches): {sop_intent['query'][:45]}"
                            if sop_matches
                            else (
                                f"Lenovo KB ({len(kb_matches)} matches): {kb_query_target[:50]}"
                                if (explicit_kb or kb_matches or kb_video_bundle)
                                else (f"{len(incoming_files)} attachment(s)" if incoming_files else "Chat completion")
                            )
                        )
                    )
                    audit_service.record_event(
                        username=curr_uname,
                        user_role=user_role,
                        event_type=_ev_kind,
                        model_used=turn_model,
                        conversation_id=st.session_state["active_conv_id"],
                        tokens_est=estimate_tokens(prompt_to_use) + estimate_tokens("".join(thinking_parts)) + estimate_tokens(full_response),
                        duration_ms=int((time.perf_counter() - t_action_start) * 1000),
                        details=_ev_detail,
                    )

                except Exception as e:
                    err_msg = str(e).strip()
                    if psref_res and psref_res.get("found") and not (wants_tips or wants_video):
                        fallback_md = format_psref_markdown(psref_res)
                        fallback_md += f"\n\n> ℹ️ *Displayed verified Lenovo PSREF specifications directly (Local LLM unavailable: {err_msg[:120] or type(e).__name__}).*"
                        response_placeholder.markdown(fallback_md, unsafe_allow_html=True)
                        save_chat_message(st.session_state["active_conv_id"], "assistant", fallback_md)
                        st.session_state.messages.append({"role": "assistant", "content": fallback_md})
                        audit_service.record_event(
                            username=curr_uname,
                            user_role=user_role,
                            event_type="psref",
                            model_used="psref-live",
                            conversation_id=st.session_state["active_conv_id"],
                            tokens_est=estimate_tokens(prompt_to_use) + estimate_tokens(fallback_md),
                            duration_ms=int((time.perf_counter() - t_action_start) * 1000),
                            details=f"PSREF fallback ({psref_intent['code'] if psref_intent else ''})",
                        )
                    elif sop_matches and sop_intent.get("show_sop"):
                        fallback_md = sop_policy_service.format_sop_offline_fallback(sop_intent["query"], sop_matches)
                        fallback_md += f"\n\n> ℹ️ *Displayed verified records directly from `SOPs & Policies` (Local LLM unavailable: {err_msg[:120] or type(e).__name__}).*"
                        assistant_images = [uri for uri, _ in sop_image_items]
                        response_placeholder.markdown(fallback_md, unsafe_allow_html=True)
                        if sop_image_items:
                            cols_sop_img = st.columns(min(len(sop_image_items), 3))
                            for s_i, (s_uri, s_cap) in enumerate(sop_image_items):
                                cols_sop_img[s_i % len(cols_sop_img)].image(s_uri, caption=s_cap, use_container_width=True)
                        save_chat_message(st.session_state["active_conv_id"], "assistant", fallback_md, assistant_images)
                        st.session_state.messages.append({"role": "assistant", "content": fallback_md, "images": assistant_images})
                        audit_service.record_event(
                            username=curr_uname,
                            user_role=user_role,
                            event_type="sop",
                            model_used="offline-sop",
                            conversation_id=st.session_state["active_conv_id"],
                            tokens_est=estimate_tokens(prompt_to_use) + estimate_tokens(fallback_md),
                            duration_ms=int((time.perf_counter() - t_action_start) * 1000),
                            details=f"Offline SOP fallback ({len(sop_matches)} matches)",
                        )
                    elif (kb_matches or (kb_video_bundle and kb_video_bundle.get("videos"))) and (
                        wants_tips or wants_video
                    ):
                        fallback_matches = kb_matches if wants_tips else []
                        fallback_md = _format_kb_offline_fallback(kb_query_target, fallback_matches, video_bundle=kb_video_bundle)
                        fallback_md += f"\n\n> ℹ️ *Displayed verified offline records directly from `Tips & Resources` (Local LLM unavailable: {err_msg[:120] or type(e).__name__}).*"
                        _vid_meta_comment = _build_kb_video_metadata_comment(kb_video_bundle)
                        if _vid_meta_comment and "<!-- kb_video_meta:" not in fallback_md:
                            fallback_md += _vid_meta_comment
                        assistant_images = [a["data_uri"] for a in kb_matched_assets if a.get("data_uri")]
                        response_placeholder.markdown(fallback_md, unsafe_allow_html=True)
                        if kb_video_bundle:
                            _new_msg_key = f"{st.session_state['active_conv_id']}:{len(st.session_state.messages)}"
                            st.session_state.setdefault("msg_video_bundles", {})[_new_msg_key] = kb_video_bundle
                            if kb_video_bundle.get("videos"):
                                st.session_state["autoplay_video_key"] = _new_msg_key
                        save_chat_message(st.session_state["active_conv_id"], "assistant", fallback_md, assistant_images)
                        st.session_state.messages.append({"role": "assistant", "content": fallback_md, "images": assistant_images})
                        audit_service.record_event(
                            username=curr_uname,
                            user_role=user_role,
                            event_type="tips",
                            model_used="offline-kb",
                            conversation_id=st.session_state["active_conv_id"],
                            tokens_est=estimate_tokens(prompt_to_use) + estimate_tokens(fallback_md),
                            duration_ms=int((time.perf_counter() - t_action_start) * 1000),
                            details=f"Offline KB fallback ({len(kb_matches)} matches)",
                        )
                    else:
                        if not err_msg:
                            err_name = type(e).__name__
                            if "Timeout" in err_name:
                                err_msg = "Model inference timed out while loading or generating tokens. Please select a lighter model (e.g. gemma4:12b or llama3.2) or decrease Context Length in Settings."
                            else:
                                err_msg = f"{err_name}: Unexpected connection drop from local Ollama engine."

                        if any(term in err_msg for term in ["0xc0000409", "CUDA error", "shared object initialization", "buffer in this application"]):
                            err_text = (
                                f"⚠️ **GPU Memory Overrun / CUDA Crash**: Model `{turn_model}` is too large to fit entirely in available VRAM, causing a split GPU/CPU memory crash.\n\n"
                                f"**Recommended Solutions:**\n"
                                f"- **Select a lighter model**: Switch to `gemma4:12b` or `llama3.2` using the model switcher above or in the Settings tab.\n"
                                f"- **Reduce Context Length**: Set **Context Length** in the Settings tab to `2048` or `4096` tokens.\n"
                                f"- **Safe Flash Attention**: Ollama has been reconfigured with `OLLAMA_FLASH_ATTENTION=false` to prevent CUDA memory crashes."
                            )
                        else:
                            err_text = f"⚠️ Inference failed: {err_msg}\n\nEnsure Ollama is running on http://127.0.0.1:11434 with model `{turn_model}` installed."
                        response_placeholder.error(err_text)
                        save_chat_message(st.session_state["active_conv_id"], "assistant", err_text)
                        st.session_state.messages.append({"role": "assistant", "content": err_text})
                        audit_service.record_event(
                            username=curr_uname,
                            user_role=user_role,
                            event_type="search" if search_query_target else ("tips" if explicit_kb else "chat"),
                            model_used=turn_model,
                            conversation_id=st.session_state["active_conv_id"],
                            duration_ms=int((time.perf_counter() - t_action_start) * 1000),
                            status="error",
                            details=err_msg[:180],
                        )

        st.rerun()


elif selected_page == "🎬 Part Removal Videos":
    render_part_removal_video_explorer()

elif selected_page == "📚 Lenovo Tips & Issues":
    render_lenovo_kb_explorer()

elif selected_page == "📜 SOPs & Policies":
    render_sop_policies_explorer()

elif selected_page == "👥 Account Management":
    render_account_management_section()

elif selected_page == "📊 Audit & Analytics":
    render_admin_audit_dashboard(key_prefix="nav_audit", show_title=True)

# =========================================================
# TAB: SETTINGS & WORKSPACE CONFIGURATION
# =========================================================
elif selected_page in ["⚙️ Settings", "Settings", "⚙️ More", "More"]:
    render_settings_section()


# =========================================================
# TAB 2: AI TOOL MEMORY HUB (DIRECT VIEW FOR DEV MODE)
# =========================================================
elif selected_page == "🧠 AI Tool Memory Hub":
    if not is_admin:
        st.warning("⚠️ Access Restricted: Only Admin accounts can access System Settings.")
        st.stop()
    render_memory_hub_section()


# =========================================================
# TAB 4: AUTONOMOUS CODING AGENT
# =========================================================
elif selected_page == "💻 Autonomous Coding Agent":
    st.markdown("### 💻 Autonomous Coding Agent")
    st.caption("Inspect local workspace files, propose syntax-safe unified diffs, and execute automated tests.")

    user_ws_path = Path(current_user.get("workspace_path", str(settings.workspace_root)))
    col_files, col_editor, col_agent = st.columns([1, 2, 1.5])

    # Left: File Explorer
    with col_files:
        st.markdown(f"#### 📁 Workspace Files (`@{current_user.get('username')}`)")
        tree = coding_agent_service.list_workspace_files(custom_root=str(user_ws_path))
        workspace_files = [f.path for f in tree.files if not f.is_dir]
        
        selected_file_path = st.selectbox(
            "Select File",
            options=workspace_files if workspace_files else ["README.md"],
            index=0
        )

    # Center: Code Inspector
    with col_editor:
        st.markdown(f"#### 📄 File: `{selected_file_path}`")
        full_path = user_ws_path / selected_file_path
        if full_path.exists() and full_path.is_file():
            try:
                code_text = full_path.read_text(encoding="utf-8", errors="replace")
                ext = selected_file_path.split(".")[-1] if "." in selected_file_path else "text"
                st.code(code_text, language=ext, line_numbers=True)
            except Exception as e:
                st.error(f"Error reading file: {e}")
        else:
            st.info("File not found in workspace.")

    # Right: Coding Agent
    with col_agent:
        st.markdown("#### 🤖 Agent Command")
        agent_instruction = st.text_area(
            "Agent Prompt",
            placeholder="e.g. Add input validation and unit tests for the main function...",
            height=100
        )
        propose_btn = st.button("🚀 Propose Diff", type="primary", use_container_width=True)

        if propose_btn and agent_instruction:
            t_code_start = time.perf_counter()
            status_box = st.empty()
            status_box.markdown(
                render_thinking_badge("analysing", "Analysing codebase & workspace files..."),
                unsafe_allow_html=True
            )
            task = run_async(coding_agent_service.create_task(task_description=agent_instruction, workspace_path=str(user_ws_path)))
            coding_prompt = f"Analyze the codebase instruction and output a clean unified diff:\nInstruction: {agent_instruction}"
            _agent_route = _resolve_turn_model(f"/code {agent_instruction}", status_slot=status_box)
            _agent_model = _agent_route["model"]

            status_box.markdown(
                render_thinking_badge("processing", f"Generating unified diff with {_agent_model}..."),
                unsafe_allow_html=True
            )
            diff_parts = []
            async def stream_diff():
                async for chunk in ollama_service.chat_stream(
                    model=_agent_model,
                    messages=[{"role": "user", "content": coding_prompt}],
                    temperature=0.2
                ):
                    diff_parts.append(chunk)
            run_async(stream_diff())
            diff_content = "".join(diff_parts) if diff_parts else "No changes proposed."
            run_async(coding_agent_service.submit_plan_and_diff(task.id, "Plan generated", ["workspace"], diff_content))
            audit_service.record_event(
                username=curr_uname,
                user_role=user_role,
                event_type="code",
                model_used=_agent_model,
                tokens_est=estimate_tokens(agent_instruction) + estimate_tokens(diff_content),
                duration_ms=int((time.perf_counter() - t_code_start) * 1000),
                details=f"Agent diff: {agent_instruction[:60]}",
            )
            status_box.empty()
            if _agent_route["auto_selected"]:
                st.caption(f"🤖 Auto-selected: {_agent_route['reason']}")
            st.markdown(f"**Task ID:** `{task.id[:8]}`")
            st.markdown("**Proposed Changes:**")
            st.code(diff_content, language="diff")

        st.markdown("---")
        st.markdown("#### 🧪 Test Suite")
        if st.button("▶ Run Pytest Suite", use_container_width=True):
            with st.spinner("Executing tests..."):
                exec_res = run_async(tool_registry.execute_tool("run_tests", {"test_framework": "pytest"}, approved=True))
                test_res = exec_res.result if (exec_res and exec_res.success and isinstance(exec_res.result, dict)) else {"exit_code": 1, "stdout": "", "stderr": str(getattr(exec_res, "error", "Execution failed"))}
                if test_res.get("exit_code") == 0:
                    st.success("All tests passed!")
                else:
                    st.error(f"Test failures:\n{test_res.get('stderr') or test_res.get('stdout')}")
                st.code(test_res.get("stdout", "No output"), language="text")


# =========================================================
# TAB 5: VISION MULTIMODAL
# =========================================================
elif selected_page == "👁️ Vision Multimodal":
    st.markdown("### 👁️ Vision Multimodal Inspector")
    st.caption("Upload images or screenshots and query local multimodal models for scene description, OCR, UI audit, and debugging.")

    col_vimg, col_vprompt = st.columns([1, 1])

    with col_vimg:
        vision_file = st.file_uploader("Upload Image", type=["png", "jpg", "jpeg", "webp"], key="vision_page_uploader")
        if vision_file:
            st.image(vision_file, caption="Target Image", use_container_width=True)

    with col_vprompt:
        st.markdown("#### 🔍 Vision Query")
        
        # Preset buttons
        p_c1, p_c2 = st.columns(2)
        with p_c1:
            if st.button("Extract Text (OCR)", use_container_width=True):
                st.session_state.v_prompt = "Extract and transcribe all readable text, signs, labels, numbers, and code verbatim."
            if st.button("UI / UX Audit", use_container_width=True):
                st.session_state.v_prompt = "Analyze the visual hierarchy, typography, UI layout, and usability of this interface screenshot."
        with p_c2:
            if st.button("Describe Scene", use_container_width=True):
                st.session_state.v_prompt = "Describe this image in detail, listing key objects, colors, and composition."
            if st.button("Code & Error Debug", use_container_width=True):
                st.session_state.v_prompt = "Inspect any code, terminal output, or stack traces in this image, identify errors, and suggest fixes."

        v_query = st.text_area(
            "Query Prompt",
            value=st.session_state.get("v_prompt", "Describe this image and analyze its key components."),
            height=100
        )
        analyze_btn = st.button("👁️ Analyze Image", type="primary", use_container_width=True)

        if analyze_btn and vision_file:
            import base64
            t_vis_start = time.perf_counter()
            b64_img = base64.b64encode(vision_file.getvalue()).decode("utf-8")
            status_box = st.empty()
            _vis_route = _resolve_turn_model(v_query, has_images=True, status_slot=status_box)
            _vis_model = _vis_route["model"]
            status_box.markdown(
                render_thinking_badge("analysing", f"Analysing image features & context with {_vis_model}..."),
                unsafe_allow_html=True
            )
            try:
                res = run_async(ollama_service.generate(
                    model=_vis_model,
                    prompt=v_query,
                    images=[b64_img]
                ))
                status_box.empty()
                st.markdown("### 📋 Analysis Result")
                if _vis_route["auto_selected"]:
                    st.caption(f"🤖 Auto-selected: {_vis_route['reason']}")
                rep_text = getattr(res, "response", None) or (res.get("response") if isinstance(res, dict) else str(res))
                st.markdown(rep_text)
                audit_service.record_event(
                    username=curr_uname,
                    user_role=user_role,
                    event_type="vision",
                    model_used=_vis_model,
                    tokens_est=estimate_tokens(v_query) + estimate_tokens(rep_text),
                    duration_ms=int((time.perf_counter() - t_vis_start) * 1000),
                    details=f"Vision analysis ({vision_file.name})",
                )
            except Exception as e:
                status_box.empty()
                st.error(f"Vision analysis error: {e}")
                audit_service.record_event(
                    username=curr_uname,
                    user_role=user_role,
                    event_type="vision",
                    model_used=_vis_model,
                    duration_ms=int((time.perf_counter() - t_vis_start) * 1000),
                    status="error",
                    details=str(e)[:180],
                )





# =========================================================
# TAB 7: DIAGNOSTICS & MODELS (DIRECT VIEW FOR DEV MODE)
# =========================================================
elif selected_page == "⚙️ Diagnostics & Models":
    if not is_admin:
        st.warning("⚠️ Access Restricted: Only Admin accounts can access System Settings.")
        st.stop()
    render_diagnostics_section()
