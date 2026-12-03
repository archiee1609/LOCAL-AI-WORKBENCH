from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from app.database.connection import db
from app.main import app
from app.schemas.models import ModelCapabilities, ModelDetails
from app.services.smart_model_router import (
    AUTO_MODEL_OPTION,
    SmartModelRouterService,
    heuristic_analyze_query,
    is_auto_model_selection,
    pick_classifier_model,
    profile_model,
    select_best_model_for_analysis,
)

client = TestClient(app)


def _sample_models():
    return [
        ModelDetails(
            name="gpt-oss:20b",
            model="gpt-oss:20b",
            parameter_size="20.9B",
            family="gpt-oss",
            capabilities=ModelCapabilities(reasoning_controls=True, image_understanding=False),
        ),
        ModelDetails(
            name="gemma4:12b",
            model="gemma4:12b",
            parameter_size="11.9B",
            family="gemma4",
            capabilities=ModelCapabilities(reasoning_controls=True, image_understanding=True),
        ),
        ModelDetails(
            name="qwen2.5-coder:14b",
            model="qwen2.5-coder:14b",
            parameter_size="14.8B",
            family="qwen2",
            capabilities=ModelCapabilities(reasoning_controls=False, image_understanding=False),
        ),
        ModelDetails(
            name="qwen2.5:14b",
            model="qwen2.5:14b",
            parameter_size="14.8B",
            family="qwen2",
            capabilities=ModelCapabilities(reasoning_controls=False, image_understanding=False),
        ),
        ModelDetails(
            name="gemma4:e4b",
            model="gemma4:e4b",
            parameter_size="7.5B",
            family="gemma4",
            capabilities=ModelCapabilities(reasoning_controls=True, image_understanding=True),
        ),
        ModelDetails(
            name="llama3.2:latest",
            model="llama3.2:latest",
            parameter_size="3.2B",
            family="llama",
            capabilities=ModelCapabilities(reasoning_controls=False, image_understanding=False),
        ),
    ]


def test_model_profiling_and_classifier_selection():
    models = _sample_models()
    assert is_auto_model_selection(AUTO_MODEL_OPTION) is True
    assert is_auto_model_selection("auto") is True
    assert is_auto_model_selection("qwen2.5:14b") is False

    prof_coder = profile_model(models[2])
    assert prof_coder["is_coder"] is True and prof_coder["param_b"] == 14.8

    prof_fast = profile_model(models[5])
    assert prof_fast["is_fast"] is True and prof_fast["param_b"] == 3.2

    # Fast micro model should always be picked as the sub-second classifier
    assert pick_classifier_model(models) == "llama3.2:latest"


def test_dynamic_model_selection_across_query_types():
    models = _sample_models()

    # 1. Quick casual chat -> fast lightweight model
    ana_fast = heuristic_analyze_query("Hi, how are you?")
    m_fast, _, _ = select_best_model_for_analysis(ana_fast, models, load_tier="ULTRA")
    assert m_fast == "llama3.2:latest"

    # 2. Coding query -> dedicated coding model
    ana_code = heuristic_analyze_query("Write a Python asyncio WebSocket reconnect helper with pytest unit tests")
    m_code, _, _ = select_best_model_for_analysis(ana_code, models, load_tier="ULTRA")
    assert m_code == "qwen2.5-coder:14b"

    # 3. Vision query -> ONLY vision-capable model (never coder or gpt-oss)
    ana_vis = heuristic_analyze_query("Provide a detailed root cause diagnostic analysis of this laptop screenshot", has_images=True)
    m_vis, _, _ = select_best_model_for_analysis(ana_vis, models, load_tier="ULTRA")
    assert m_vis in ("gemma4:12b", "gemma4:e4b")
    assert m_vis == "gemma4:12b"

    # 4. Deep reasoning / executive analysis -> heavyweight reasoning engine under normal load
    ana_deep = heuristic_analyze_query(
        "Provide a step-by-step architectural trade-off and root cause analysis for distributed LLM GPU VRAM scheduling"
    )
    m_deep, _, _ = select_best_model_for_analysis(ana_deep, models, load_tier="ULTRA")
    assert m_deep == "gpt-oss:20b"

    # 5. Hardware safety: under ECO load, avoid 20B crash-prone model
    m_eco, _, _ = select_best_model_for_analysis(ana_deep, models, load_tier="ECO")
    assert m_eco != "gpt-oss:20b"


@pytest.mark.asyncio
async def test_local_llm_classifier_guards_and_offline_fallback():
    from app.services import ollama_service as ollama_mod

    models = _sample_models()
    router = SmartModelRouterService()

    # 1. Local LLM classifies coding query cleanly
    async def _fake_chat_coding(*args, **kwargs):
        assert kwargs.get("response_format") == "json"
        return {
            "message": {
                "content": (
                    '{"task_category": "coding", "complexity": "medium", "requires_vision": false, '
                    '"requires_coding": true, "requires_deep_reasoning": false, '
                    '"needs_sop": false, "needs_kb_tips": false, "needs_prv_video": false, '
                    '"reason": "Python coding task"}'
                )
            }
        }

    with patch.object(ollama_mod.ollama_service, "get_running_models", new=AsyncMock(return_value=["llama3.2:latest"])), \
         patch.object(ollama_mod.ollama_service, "chat", new=AsyncMock(side_effect=_fake_chat_coding)):
        res = await router.analyze_and_select("Implement binary search in Python", models=models)
        assert res["used_llm"] is True
        assert res["classifier_model"] == "llama3.2:latest"
        assert res["selected_model"] == "qwen2.5-coder:14b"

    # 2. Safety guard overrides over-eager 3B classifier on HDMI video output & pasted emails
    async def _fake_chat_noisy_prv(*args, **kwargs):
        return {
            "message": {
                "content": (
                    '{"task_category": "technical_analysis", "complexity": "medium", "requires_vision": false, '
                    '"requires_coding": false, "requires_deep_reasoning": false, '
                    '"needs_sop": true, "needs_kb_tips": true, "needs_prv_video": true, '
                    '"reason": "Display troubleshooting"}'
                )
            }
        }

    with patch.object(ollama_mod.ollama_service, "get_running_models", new=AsyncMock(return_value=[])), \
         patch.object(ollama_mod.ollama_service, "chat", new=AsyncMock(side_effect=_fake_chat_noisy_prv)):
        hdmi_res = await router.analyze_and_select("IdeaPad Slim 3 HDMI video output not working", models=models)
        assert hdmi_res["analysis"]["needs_prv_video"] is False

        mail_res = await router.analyze_and_select(
            "go though the customer's mail\n\n\"Dear Team, ADP claim and attached video on screen freeze.\"",
            models=models,
        )
        assert mail_res["analysis"]["needs_sop"] is False
        assert mail_res["analysis"]["needs_kb_tips"] is False
        assert mail_res["analysis"]["needs_prv_video"] is False

    # 3. Timeout / offline Ollama falls back seamlessly to deterministic heuristic
    with patch.object(ollama_mod.ollama_service, "get_running_models", new=AsyncMock(side_effect=RuntimeError("offline"))), \
         patch.object(ollama_mod.ollama_service, "chat", new=AsyncMock(side_effect=TimeoutError("timeout"))):
        fb_res = await router.analyze_and_select("Write a FastAPI router with pytest tests", models=models)
        assert fb_res["used_llm"] is False
        assert fb_res["classifier_model"] == "heuristic"
        assert fb_res["selected_model"] == "qwen2.5-coder:14b"


@pytest.mark.asyncio
async def test_fastapi_chat_auto_model_selection_sse():
    from app.services import ollama_service as ollama_mod

    conv_res = client.post("/api/chat/conversations", json={"title": "Auto Route Test", "model": AUTO_MODEL_OPTION})
    assert conv_res.status_code == 200
    conv_id = conv_res.json()["id"]

    used_models = []

    async def _fake_stream(*args, **kwargs):
        used_models.append(kwargs.get("model"))
        yield {"message": {"content": "def merge_sort(arr): return sorted(arr)"}}

    models = _sample_models()

    try:
        with patch.object(ollama_mod.ollama_service, "list_models", new=AsyncMock(return_value=models)), \
             patch.object(ollama_mod.ollama_service, "get_running_models", new=AsyncMock(return_value=[])), \
             patch.object(ollama_mod.ollama_service, "chat", new=AsyncMock(return_value={
                 "message": {"content": '{"task_category":"coding","complexity":"medium","requires_coding":true,"requires_vision":false,"requires_deep_reasoning":false,"needs_sop":false,"needs_kb_tips":false,"needs_prv_video":false,"reason":"Python coding"}'}
             })), \
             patch.object(ollama_mod.ollama_service, "stream_chat", side_effect=_fake_stream):
            r = client.post(
                "/api/chat/completions",
                json={"conversation_id": conv_id, "message": "Write Python merge sort", "model": "auto", "enable_tools": False},
            )
            assert r.status_code == 200
            assert '"type": "model_selected"' in r.text
            assert "qwen2.5-coder:14b" in r.text
            assert used_models == ["qwen2.5-coder:14b"]
    finally:
        client.delete(f"/api/chat/conversations/{conv_id}")


def test_streamlit_auto_model_selector_end_to_end(monkeypatch):
    """Verifies ✨ Auto (Smart) sits in chat_model_selector and routes prompts via local LLM understanding."""
    from app.services import ollama_service as ollama_mod

    models = _sample_models()
    existing_before = {
        r["id"]
        for r in db._fetchall_sync("SELECT id FROM conversations WHERE user_id = ?", ("achakrabort4",))
    }

    routed_models = []

    async def _fake_stream_detailed(*args, **kwargs):
        routed_models.append(kwargs.get("model") or (args[0] if args else ""))
        yield {"type": "content", "text": "Here is the Python quicksort solution."}

    async def _fake_clf_chat(*args, **kwargs):
        return {
            "message": {
                "content": (
                    '{"task_category":"coding","complexity":"medium","requires_vision":false,'
                    '"requires_coding":true,"requires_deep_reasoning":false,'
                    '"needs_sop":false,"needs_kb_tips":false,"needs_prv_video":false,'
                    '"reason":"Python algorithm implementation"}'
                )
            }
        }

    monkeypatch.setattr(ollama_mod.ollama_service, "chat_stream_detailed", _fake_stream_detailed)
    monkeypatch.setattr(ollama_mod.ollama_service, "chat", AsyncMock(side_effect=_fake_clf_chat))
    monkeypatch.setattr(ollama_mod.ollama_service, "get_running_models", AsyncMock(return_value=["llama3.2:latest"]))

    import streamlit as st
    st.cache_data.clear()

    app_path = Path(__file__).parent.parent.parent / "streamlit_app.py"
    try:
        with patch.object(ollama_mod.ollama_service, "list_models", new=AsyncMock(return_value=models)):
            at = AppTest.from_file(str(app_path.resolve()), default_timeout=30)
            at.session_state["authenticated_user"] = {
                "name": "Archiman Chakraborty",
                "username": "achakrabort4",
                "role": "User",
                "workspace_path": str(Path(__file__).parent.parent.parent / "workspace" / "achakrabort4"),
            }
            at.session_state["selected_model_val"] = AUTO_MODEL_OPTION
            at.run()
            assert len(at.exception) == 0

            sel = next(s for s in at.selectbox if s.key == "chat_model_selector")
            assert AUTO_MODEL_OPTION in sel.options
            if sel.value != AUTO_MODEL_OPTION:
                sel.select(AUTO_MODEL_OPTION).run()
                assert len(at.exception) == 0

            at.chat_input[0].set_value("Write a Python quicksort function with unit tests").run()
            assert len(at.exception) == 0

        # Routed to specialist coding model cleanly
        assert routed_models and routed_models[-1] == "qwen2.5-coder:14b"
        assert any("Auto-selected" in cap.value for cap in at.caption)
    finally:
        after_ids = {
            r["id"]
            for r in db._fetchall_sync("SELECT id FROM conversations WHERE user_id = ?", ("achakrabort4",))
        }
        for cid in after_ids - existing_before:
            db._execute_sync("DELETE FROM messages WHERE conversation_id = ?", (cid,))
            db._execute_sync("DELETE FROM conversations WHERE id = ?", (cid,))
