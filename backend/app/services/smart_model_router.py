"""
Local-LLM Query Understanding & Dynamic Auto-Model Router.
Uses a fast local Ollama model (with deterministic structural fallback when offline/busy)
to inspect query intent, complexity, coding/vision/reasoning requirements, and dynamically
select the optimal installed local model for the task and current hardware headroom.
"""

import json
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from app.core.logging import logger
from app.core.resource_balancer import get_current_load_profile
from app.schemas.models import ModelCapabilities, ModelDetails
from app.services.context_router import extract_user_instruction_scope
from app.services.ollama_service import ollama_service

AUTO_MODEL_OPTION = "✨ Auto (Smart)"

_VALID_TASK_CATEGORIES = {
    "quick_chat",
    "coding",
    "reasoning",
    "email_communication",
    "technical_analysis",
    "executive_report",
    "vision",
    "lenovo_support",
}
_VALID_COMPLEXITIES = {"low", "medium", "high"}

_CODE_SIGNAL_RE = re.compile(
    r"(?:^\s*(?:/code|!code)\b|```|\b(?:"
    r"python|javascript|typescript|java|c\+\+|rust|golang|sql|powershell|bash|regex|"
    r"function|class|def\s+\w+|async\s+def|import\s+\w+|select\s+.+\s+from|"
    r"traceback|stack\s*trace|syntaxerror|typeerror|refactor|unit\s+test|pytest|git\s+diff|"
    r"dockerfile|kubernetes|fastapi|streamlit|react|html/css|debug\s+(?:this|my)\s+code"
    r")\b)",
    re.I,
)
_DEEP_REASONING_RE = re.compile(
    r"\b(?:"
    r"architect(?:ure)?|trade-?offs?|root\s+cause|multi-?step|step-?by-?step\s+analysis|"
    r"formal\s+rebuttal|consumer\s+court|escalat(?:e|ion)|compare\s+and\s+contrast|"
    r"evaluate\s+(?:every|all)|point-?by-?point|diagnos(?:e|tic)\s+analysis|"
    r"mathematical\s+proof|theorem|algorithm\s+complexity|system\s+design|security\s+audit"
    r")\b",
    re.I,
)
_REPORT_RE = re.compile(r"^\s*(?:/report|!report)\b|\bexecutive\s+report\b", re.I)
_PRV_HARDWARE_ACTION_HINT_RE = re.compile(
    r"\b(?:/prv|!prv|part\s+removal|remov(?:e|al|ing)|replac(?:e|ement|ing)|disassembl(?:e|y|ing)|"
    r"teardown|take\s+apart|open\s+(?:up\s+)?(?:back|base|bottom|cover|chassis)|swap\s+(?:out\s+)?|fru|cru)\b",
    re.I,
)
_DISPLAY_VIDEO_NOISE_RE = re.compile(
    r"\b(?:hdmi|displayport|dp|vga|playback|stutter\w*|flicker\w*|youtube|conference|webcam|"
    r"video\s+(?:output|port|ports|driver|card|call|playback|lag|freeze|stutter\w*|resolution|signal))\b",
    re.I,
)
_QUICK_CHAT_RE = re.compile(
    r"^(?:hi|hello|hey|good\s+(?:morning|afternoon|evening)|thanks|thank\s+you|ok|okay|yo|how\s+are\s+you)[\s!?.]*$",
    re.I,
)

_CLASSIFIER_SYSTEM_PROMPT = (
    "You are an ultra-fast query routing analyzer for a local AI workstation. "
    "Analyze ONLY what the user's request requires and reply strictly as valid JSON with keys:\n"
    '- "task_category": one of ["quick_chat","coding","reasoning","email_communication","technical_analysis","executive_report","vision","lenovo_support"]\n'
    '- "complexity": one of ["low","medium","high"]\n'
    '- "requires_vision": boolean\n'
    '- "requires_coding": boolean\n'
    '- "requires_deep_reasoning": boolean\n'
    '- "needs_sop": boolean (true ONLY if the user explicitly asks about company SOP rules, warranty/ADP/dead-pixel policy, escalation workflow, or call logging process; false if user only pastes or reviews a customer email)\n'
    '- "needs_kb_tips": boolean (true ONLY if the user asks for Lenovo Known Issues, Known Tips, LEAP/Tech Tips, or device advisories; false for email reviews/drafts)\n'
    '- "needs_prv_video": boolean (true ONLY if the user explicitly asks for a Lenovo hardware part-removal/disassembly/replacement video guide; NEVER true for HDMI/display video issues or customer bug videos)\n'
    '- "reason": short 4-8 word label describing the task.\n'
    "Judge based on the user's top-level instruction, ignoring claims inside quoted customer emails."
)


def is_auto_model_selection(model_name: Optional[str]) -> bool:
    """Returns True when the active selection asks for dynamic smart model routing."""
    norm = (model_name or "").strip().lower()
    return norm in {
        "",
        "auto",
        "auto-select",
        "smart",
        AUTO_MODEL_OPTION.lower(),
        "✨ auto (smart select)",
    }


def parse_parameter_size_b(param_str: Optional[str], model_name: str = "") -> float:
    """Parses model parameter count in billions (e.g. '20.9B' -> 20.9, 'gemma4:e4b' -> 7.5)."""
    raw = (param_str or "").strip().upper()
    m = re.search(r"(\d+(?:\.\d+)?)\s*([BMK])", raw)
    if m:
        val = float(m.group(1))
        unit = m.group(2)
        if unit == "M":
            return round(val / 1000.0, 3)
        if unit == "K":
            return round(val / 1_000_000.0, 4)
        return val

    low = (model_name or "").lower()
    m_tag = re.search(r"[:\-](\d+(?:\.\d+)?)b\b", low)
    if m_tag:
        return float(m_tag.group(1))
    if "e4b" in low:
        return 7.5
    if "e2b" in low:
        return 4.5
    if "llama3.2" in low and "11b" not in low and "90b" not in low:
        return 3.2
    return 8.0


def profile_model(model: Union[ModelDetails, Dict[str, Any], str]) -> Dict[str, Any]:
    """Builds a normalized capability & resource profile for any local Ollama model."""
    if isinstance(model, ModelDetails):
        name = model.name
        param_str = model.parameter_size
        family = (model.family or "").lower()
        caps = model.capabilities
        has_vision = bool(caps and caps.image_understanding)
        has_thinking = bool(caps and caps.reasoning_controls)
    elif isinstance(model, dict):
        name = str(model.get("name") or model.get("model") or "")
        param_str = model.get("parameter_size") or (model.get("details") or {}).get("parameter_size")
        family = str(model.get("family") or (model.get("details") or {}).get("family") or "").lower()
        caps_obj = model.get("capabilities")
        if isinstance(caps_obj, ModelCapabilities):
            has_vision = bool(caps_obj.image_understanding)
            has_thinking = bool(caps_obj.reasoning_controls)
        else:
            has_vision = bool(isinstance(caps_obj, list) and "vision" in caps_obj)
            has_thinking = bool(isinstance(caps_obj, list) and "thinking" in caps_obj)
    else:
        name = str(model or "").strip()
        param_str = None
        family = ""
        has_vision = False
        has_thinking = False

    low = name.lower()
    param_b = parse_parameter_size_b(param_str, name)

    is_vision = has_vision or any(k in low or k in family for k in ("vision", "-vl", "llava", "gemma4", "minicpm-v", "pixtral", "moondream"))
    is_coder = any(k in low for k in ("coder", "codestral", "codegemma", "starcoder", "codellama", "codeqwen"))
    is_reasoning = (
        has_thinking
        or any(k in low for k in ("gpt-oss", "deepseek-r1", ":r1", "qwq", "reasoning", "think"))
        or (param_b >= 18.0 and not is_coder)
    )
    # Distinguish dedicated heavy reasoning engines from general multimodal thinking models
    is_dedicated_reasoning = any(k in low for k in ("gpt-oss", "deepseek-r1", ":r1", "qwq")) or (param_b >= 18.0 and is_reasoning)
    is_fast = (0.0 < param_b <= 5.5) or any(k in low for k in (":1b", ":1.5b", ":2b", ":3b", ":4b", "mini", "tiny", "flash"))
    is_heavy = param_b >= 18.0

    return {
        "name": name,
        "family": family,
        "param_b": param_b,
        "is_vision": is_vision,
        "is_coder": is_coder,
        "is_reasoning": is_reasoning,
        "is_dedicated_reasoning": is_dedicated_reasoning,
        "is_fast": is_fast,
        "is_heavy": is_heavy,
    }


def pick_classifier_model(
    models: Sequence[Union[ModelDetails, Dict[str, Any], str]],
    running_models: Optional[Sequence[str]] = None,
) -> Optional[str]:
    """Selects the fastest lightweight local model to classify query requirements with low latency."""
    profiles = [profile_model(m) for m in models if (m.name if isinstance(m, ModelDetails) else str(m))]
    if not profiles:
        return None

    warm_set = {str(x).lower() for x in (running_models or [])}

    def _score_clf(p: Dict[str, Any]) -> float:
        s = 0.0
        if p["param_b"] <= 5.5:
            s += 130.0
        elif p["param_b"] <= 9.0:
            s += 85.0
        elif p["param_b"] <= 15.5:
            s += 45.0
        else:
            s -= 35.0
        # Avoid thinking-heavy or code-only specialists for sub-second JSON classification
        if p["is_dedicated_reasoning"]:
            s -= 65.0
        if p["is_coder"]:
            s -= 25.0
        if p["name"].lower() in warm_set:
            s += 28.0
        # Smaller parameter size breaks ties in favor of lowest latency
        s -= p["param_b"] * 1.2
        return s

    best = max(profiles, key=_score_clf)
    return best["name"]


def heuristic_analyze_query(
    prompt: str,
    has_images: bool = False,
    has_documents: bool = False,
    grounded_hints: Optional[Dict[str, bool]] = None,
) -> Dict[str, Any]:
    """Deterministic fallback query analyzer used when Ollama is unavailable or times out."""
    raw = (prompt or "").strip()
    scope = extract_user_instruction_scope(raw)
    instr = scope["instruction_text"] or raw
    hints = grounded_hints or {}

    needs_sop = bool(hints.get("show_sop"))
    needs_kb_tips = bool(hints.get("show_tips"))
    needs_prv_video = bool(hints.get("show_video"))

    requires_vision = bool(has_images)
    requires_coding = bool(_CODE_SIGNAL_RE.search(instr) or _CODE_SIGNAL_RE.search(raw[:1200]))
    is_report = bool(_REPORT_RE.search(instr))
    word_count = len(raw.split())
    deep_match = bool(_DEEP_REASONING_RE.search(raw))

    if requires_vision:
        task_category = "vision"
        complexity = "high" if (word_count > 35 or deep_match) else "medium"
        requires_deep_reasoning = bool(deep_match)
        reason = "Visual / image understanding query"
    elif is_report:
        task_category = "executive_report"
        complexity = "high"
        requires_deep_reasoning = True
        reason = "Executive report generation"
    elif requires_coding:
        task_category = "coding"
        complexity = "high" if (word_count > 60 or len(raw) > 500 or deep_match) else "medium"
        requires_deep_reasoning = bool(deep_match or word_count > 80)
        reason = "Code generation & technical debugging"
    elif scope["is_email_or_review_task"]:
        task_category = "email_communication"
        if scope["has_pasted_body"] or word_count > 90 or deep_match:
            complexity = "high"
            requires_deep_reasoning = True
            reason = "Complex email analysis & response"
        elif word_count <= 22:
            complexity = "low"
            requires_deep_reasoning = False
            reason = "Quick email draft"
        else:
            complexity = "medium"
            requires_deep_reasoning = False
            reason = "Structured email composition"
    elif needs_sop or needs_kb_tips or needs_prv_video or hints.get("has_psref"):
        task_category = "lenovo_support"
        complexity = "high" if (deep_match or word_count > 55) else "medium"
        requires_deep_reasoning = bool(deep_match or (needs_sop and word_count > 25))
        reason = "Lenovo policy / product support lookup"
    elif deep_match or word_count > 120 or has_documents:
        task_category = "reasoning"
        complexity = "high"
        requires_deep_reasoning = True
        reason = "Multi-step reasoning & document analysis"
    elif _QUICK_CHAT_RE.match(raw) or (word_count <= 14 and not deep_match and not requires_coding):
        task_category = "quick_chat"
        complexity = "low"
        requires_deep_reasoning = False
        reason = "Fast conversational / quick Q&A"
    else:
        task_category = "technical_analysis"
        complexity = "medium"
        requires_deep_reasoning = False
        reason = "Balanced technical & general query"

    return {
        "task_category": task_category,
        "complexity": complexity,
        "requires_vision": requires_vision,
        "requires_coding": requires_coding,
        "requires_deep_reasoning": requires_deep_reasoning,
        "needs_sop": needs_sop,
        "needs_kb_tips": needs_kb_tips,
        "needs_prv_video": needs_prv_video,
        "reason": reason,
    }


def _parse_classifier_json(raw_text: str) -> Optional[Dict[str, Any]]:
    """Extracts and validates JSON classifier output from a local LLM response."""
    txt = (raw_text or "").strip()
    if not txt:
        return None
    # Strip optional markdown fences if a model ignores strict formatting
    fence = re.search(r"\{.*\}", txt, re.DOTALL)
    if not fence:
        return None
    try:
        parsed = json.loads(fence.group(0))
    except Exception:
        return None
    if not isinstance(parsed, dict):
        return None

    cat = str(parsed.get("task_category") or "").strip().lower()
    comp = str(parsed.get("complexity") or "").strip().lower()
    if cat not in _VALID_TASK_CATEGORIES:
        cat = "technical_analysis"
    if comp not in _VALID_COMPLEXITIES:
        comp = "medium"

    return {
        "task_category": cat,
        "complexity": comp,
        "requires_vision": bool(parsed.get("requires_vision")),
        "requires_coding": bool(parsed.get("requires_coding")),
        "requires_deep_reasoning": bool(parsed.get("requires_deep_reasoning")),
        "needs_sop": bool(parsed.get("needs_sop")),
        "needs_kb_tips": bool(parsed.get("needs_kb_tips")),
        "needs_prv_video": bool(parsed.get("needs_prv_video")),
        "reason": re.sub(r"\s+", " ", str(parsed.get("reason") or "")).strip()[:90] or "Local LLM routed query",
    }


def select_best_model_for_analysis(
    analysis: Dict[str, Any],
    models: Sequence[Union[ModelDetails, Dict[str, Any], str]],
    running_models: Optional[Sequence[str]] = None,
    load_tier: Optional[str] = None,
) -> Tuple[str, str, List[Dict[str, Any]]]:
    """
    Scores all available local Ollama models against query requirements and hardware load.
    Returns (selected_model_name, concise_reason, ranked_candidates).
    """
    profiles = [profile_model(m) for m in models if (m.name if isinstance(m, ModelDetails) else str(m))]
    if not profiles:
        return "gemma4:12b", "Default model fallback", []

    if load_tier is None:
        try:
            load_tier = str(get_current_load_profile().get("tier") or "BALANCED").upper()
        except Exception:
            load_tier = "BALANCED"

    warm_set = {str(x).lower() for x in (running_models or [])}
    task = str(analysis.get("task_category") or "technical_analysis").lower()
    comp = str(analysis.get("complexity") or "medium").lower()
    req_vision = bool(analysis.get("requires_vision")) or task == "vision"
    req_coding = bool(analysis.get("requires_coding")) or task == "coding"
    req_deep = bool(analysis.get("requires_deep_reasoning")) or task in ("reasoning", "executive_report")

    scored: List[Dict[str, Any]] = []
    for p in profiles:
        score = 0.0

        # 1. Vision queries MUST prefer vision-capable models
        if req_vision:
            if p["is_vision"]:
                score += 150.0
                if comp == "high":
                    score += min(30.0, p["param_b"] * 2.2)
                else:
                    # Low/medium vision query: slight preference for faster or balanced vision model
                    score += 22.0 if p["param_b"] <= 13.0 else 10.0
            else:
                score -= 220.0

        # 2. Coding / debugging / scripts -> prioritize dedicated coder models
        elif req_coding:
            if p["is_coder"]:
                score += 140.0 + min(20.0, p["param_b"])
            elif p["is_dedicated_reasoning"]:
                score += 80.0
            elif p["param_b"] >= 10.0:
                score += 65.0
            else:
                score += 25.0

        # 3. Deep reasoning / executive reports / heavy escalation or multi-doc analysis
        elif req_deep or (comp == "high" and task in ("reasoning", "executive_report", "email_communication", "technical_analysis")):
            if p["is_dedicated_reasoning"]:
                score += 125.0
            elif p["is_reasoning"]:
                score += 98.0 + min(15.0, p["param_b"])
            elif p["param_b"] >= 12.0 and not p["is_coder"]:
                score += 92.0
            elif p["is_coder"]:
                score += 45.0
            else:
                score += 25.0

        # 4. Balanced medium complexity (technical QA, Lenovo support, structured email)
        elif comp == "medium" or task in ("lenovo_support", "technical_analysis", "email_communication"):
            if 9.0 <= p["param_b"] <= 16.0 and not p["is_coder"] and not p["is_dedicated_reasoning"]:
                score += 115.0
                # Prefer strong non-thinking generalist (e.g. qwen2.5:14b) or balanced gemma4:12b slightly over slower 20B
                if not p["is_reasoning"]:
                    score += 6.0
            elif 5.5 < p["param_b"] < 9.0:
                score += 92.0
            elif p["is_dedicated_reasoning"]:
                score += 78.0
            elif p["is_fast"]:
                score += 68.0
            else:
                score += 40.0

        # 5. Low complexity / quick chat / simple drafts -> prioritize fastest lightweight models
        else:
            if p["is_fast"]:
                score += 130.0
            elif p["param_b"] <= 8.5:
                score += 95.0
            elif p["param_b"] <= 15.0 and not p["is_coder"]:
                score += 45.0
            else:
                score += 15.0

        # Hardware headroom safety guard
        if load_tier == "ECO" and p["is_heavy"]:
            score -= 80.0
        elif load_tier == "BALANCED" and p["is_heavy"] and not (req_deep and comp == "high"):
            score -= 18.0

        # Warm memory bonus breaks close ties without overriding specialization
        if p["name"].lower() in warm_set:
            score += 6.0

        scored.append({"model": p["name"], "score": round(score, 2), "param_b": p["param_b"]})

    scored.sort(key=lambda item: (-item["score"], item["param_b"]))
    best_model = scored[0]["model"]
    reason = str(analysis.get("reason") or "Query matched")
    return best_model, f"{reason} -> `{best_model}`", scored


class SmartModelRouterService:
    """Coordinates local-LLM query understanding and dynamic Ollama model selection."""

    async def analyze_and_select(
        self,
        prompt: str,
        models: Optional[Sequence[Union[ModelDetails, Dict[str, Any], str]]] = None,
        has_images: bool = False,
        has_documents: bool = False,
        grounded_hints: Optional[Dict[str, bool]] = None,
        use_llm_understanding: bool = True,
        llm_timeout: float = 8.0,
    ) -> Dict[str, Any]:
        """
        Understands the user prompt using a fast local Ollama LLM (falling back cleanly to
        deterministic analysis if offline/timed out) and selects the best local model.
        """
        avail_models: List[Union[ModelDetails, Dict[str, Any], str]] = list(models or [])
        if not avail_models:
            try:
                avail_models = await ollama_service.list_models()
            except Exception:
                avail_models = []

        running_models: List[str] = []
        if avail_models:
            try:
                running_models = await ollama_service.get_running_models(timeout=1.2)
            except Exception:
                running_models = []

        fallback_analysis = heuristic_analyze_query(
            prompt,
            has_images=has_images,
            has_documents=has_documents,
            grounded_hints=grounded_hints,
        )
        analysis = dict(fallback_analysis)
        used_llm = False
        classifier_model = "heuristic"

        raw = (prompt or "").strip()
        scope = extract_user_instruction_scope(raw)
        is_explicit_cmd = bool(re.match(r"^(?:/pull|/install|/prv|/psref|/sop|/policy|/tips|/kb|/code|/report)\b", raw, re.I))

        if use_llm_understanding and avail_models and raw and not is_explicit_cmd:
            clf_model = pick_classifier_model(avail_models, running_models=running_models)
            if clf_model:
                instr = scope["instruction_text"] or raw
                body_preview = raw[len(instr):].strip()[:650] if scope["has_pasted_body"] else ""
                clf_user_msg = f"USER_INSTRUCTION: {instr[:500]}"
                if body_preview:
                    clf_user_msg += f"\nPASTED_CONTENT_PREVIEW (truncated): {body_preview}"
                clf_user_msg += f"\nHAS_ATTACHED_IMAGES: {str(bool(has_images)).lower()}"
                clf_user_msg += f"\nHAS_ATTACHED_DOCUMENTS: {str(bool(has_documents)).lower()}"

                try:
                    resp = await ollama_service.chat(
                        model=clf_model,
                        messages=[
                            {"role": "system", "content": _CLASSIFIER_SYSTEM_PROMPT},
                            {"role": "user", "content": clf_user_msg},
                        ],
                        options={"temperature": 0.0, "num_ctx": 1024, "num_predict": 120},
                        timeout=llm_timeout,
                        response_format="json",
                        keep_alive="15m",
                    )
                    msg_content = str((resp.get("message") or {}).get("content") or "")
                    llm_parsed = _parse_classifier_json(msg_content)
                    if llm_parsed:
                        # Merge LLM semantic understanding with deterministic safety guards
                        analysis = {**fallback_analysis, **llm_parsed}
                        if has_images:
                            analysis["requires_vision"] = True
                            analysis["task_category"] = "vision"
                        if fallback_analysis["requires_coding"]:
                            analysis["requires_coding"] = True
                            if analysis["task_category"] not in ("executive_report", "vision"):
                                analysis["task_category"] = "coding"
                        if scope["is_email_or_review_task"]:
                            # Protect pasted email tasks against LLM misinterpreting quoted mail text
                            analysis["needs_sop"] = bool(fallback_analysis["needs_sop"])
                            analysis["needs_kb_tips"] = bool(fallback_analysis["needs_kb_tips"])
                            analysis["needs_prv_video"] = bool(fallback_analysis["needs_prv_video"])
                        else:
                            # Guard 3B classifier against confusing display/HDMI video queries with Part Removal Videos
                            eval_instr = scope["instruction_text"] or raw
                            if not fallback_analysis["needs_prv_video"]:
                                has_hw_rem = bool(_PRV_HARDWARE_ACTION_HINT_RE.search(eval_instr))
                                has_disp_vid = bool(_DISPLAY_VIDEO_NOISE_RE.search(eval_instr))
                                if has_disp_vid or not has_hw_rem:
                                    analysis["needs_prv_video"] = False
                        used_llm = True
                        classifier_model = clf_model
                except Exception as exc:
                    logger.debug(f"[SmartModelRouter] Fast local classifier fallback to heuristic: {exc}")

        selected_model, reason, ranked = select_best_model_for_analysis(
            analysis,
            avail_models,
            running_models=running_models,
        )
        return {
            "selected_model": selected_model,
            "reason": reason,
            "analysis": analysis,
            "used_llm": used_llm,
            "classifier_model": classifier_model,
            "ranked_candidates": ranked[:4],
        }


smart_model_router = SmartModelRouterService()
