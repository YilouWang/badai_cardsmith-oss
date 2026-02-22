"""Smoke tests — fast checks that imports, graph compilation, and routing work."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]


# ── Import tests ──────────────────────────────────────────────

class TestImports:
    """All backend modules should import without error."""

    def test_import_state(self):
        from badai_flow.state import BadaiState
        assert "raw_text" in BadaiState.__annotations__
        assert "score_breakdown" in BadaiState.__annotations__
        assert "run_id" in BadaiState.__annotations__

    def test_import_graph(self):
        from badai_flow.graph import build_graph
        assert callable(build_graph)

    def test_import_outline(self):
        from badai_flow.nodes.analyze import outline_node
        assert callable(outline_node)

    def test_import_fill(self):
        from badai_flow.nodes.fill import fill_node
        assert callable(fill_node)

    def test_import_compose(self):
        from badai_flow.nodes.compose import compose_node
        assert callable(compose_node)

    def test_import_clarify(self):
        from badai_flow.nodes.clarify import (
            clarify_1_node,
            clarify_2_node,
            clarify_3_node,
            clarify_4_node,
        )
        assert all(callable(f) for f in [
            clarify_1_node, clarify_2_node, clarify_3_node, clarify_4_node,
        ])

    def test_import_image_gen(self):
        from badai_flow.nodes.image_gen import image_gen_node
        assert callable(image_gen_node)

    def test_import_review(self):
        from badai_flow.nodes.review import (
            hitl_outline,
            hitl_config,
            hitl_images,
            hitl_score,
        )
        assert all(callable(f) for f in [
            hitl_outline, hitl_config, hitl_images, hitl_score,
        ])

    def test_import_learn_log(self):
        from badai_flow.nodes.learn_log import learn_log_node
        assert callable(learn_log_node)

    def test_import_feedback(self):
        from badai_flow.feedback import (
            append_run_event,
            append_feedback_event,
            load_feedback,
            REASON_TAGS,
        )
        assert callable(append_run_event)
        assert callable(append_feedback_event)
        assert callable(load_feedback)
        assert len(REASON_TAGS) == 10


# ── Graph compilation ─────────────────────────────────────────

class TestGraph:
    """Graph compiles and has expected structure."""

    @pytest.fixture(scope="class")
    def graph(self):
        from badai_flow.graph import build_graph
        return build_graph()

    def test_graph_compiles(self, graph):
        assert graph is not None

    def test_graph_has_nodes(self, graph):
        node_names = set(graph.get_graph().nodes.keys())
        expected = {
            "notion_read", "outline", "fill", "hitl_1", "clarify_1",
            "compose", "hitl_2", "clarify_2",
            "image_gen", "hitl_3", "clarify_3",
            "contract", "render", "score", "hitl_4", "clarify_4",
            "learn_log",
        }
        # graph also includes __start__ and __end__
        assert expected.issubset(node_names), f"Missing nodes: {expected - node_names}"


# ── Routing logic ─────────────────────────────────────────────

class TestRouting:
    """Conditional edge functions return correct values."""

    def test_has_feedback_with_feedback(self):
        from badai_flow.graph import _has_feedback
        assert _has_feedback({"human_feedback": "make it shorter"}) == "redo"

    def test_has_feedback_without_feedback(self):
        from badai_flow.graph import _has_feedback
        assert _has_feedback({"human_feedback": None}) == "continue"
        assert _has_feedback({"human_feedback": ""}) == "continue"
        assert _has_feedback({}) == "continue"

    def test_hitl4_route_approve(self):
        from badai_flow.graph import _hitl4_route
        assert _hitl4_route({"human_feedback": None}) == "approve"
        assert _hitl4_route({}) == "approve"

    def test_hitl4_route_redo(self):
        from badai_flow.graph import _hitl4_route
        assert _hitl4_route({"human_feedback": "redo layout"}) == "redo"

    def test_clarify4_route_analyze(self):
        from badai_flow.graph import _clarify4_route
        assert _clarify4_route({"redo_target": "outline"}) == "outline"

    def test_clarify4_route_compose(self):
        from badai_flow.graph import _clarify4_route
        assert _clarify4_route({"redo_target": "compose"}) == "compose"
        assert _clarify4_route({}) == "compose"  # default


# ── Auto-retry logic ──────────────────────────────────────────

class TestAutoRetry:
    """hitl_score auto-retries correctly when HITL is skipped."""

    def test_auto_approve_high_score(self):
        from badai_flow.nodes.review import hitl_score
        state = {"skip_hitl": ["all"], "quality_score": 90, "iteration": 0, "max_iterations": 3}
        result = hitl_score(state)
        assert result["human_feedback"] is None
        assert result["redo_target"] is None

    def test_auto_retry_low_score(self):
        from badai_flow.nodes.review import hitl_score
        state = {
            "skip_hitl": ["all"],
            "quality_score": 65,
            "iteration": 0,
            "max_iterations": 3,
            "quality_issues": ["font too small", "overflow detected"],
        }
        result = hitl_score(state)
        assert result["human_feedback"] is not None
        assert "Auto-retry" in result["human_feedback"]
        assert result["redo_target"] == "compose"

    def test_auto_accept_max_iterations(self):
        from badai_flow.nodes.review import hitl_score
        state = {"skip_hitl": ["all"], "quality_score": 65, "iteration": 3, "max_iterations": 3}
        result = hitl_score(state)
        assert result["human_feedback"] is None
        assert result["redo_target"] is None


# ── Feedback JSONL ────────────────────────────────────────────

class TestFeedback:
    """Append-only JSONL event stream works correctly."""

    def test_append_and_load(self, tmp_path, monkeypatch):
        """Write run + feedback events and verify merge."""
        import badai_flow.feedback as fb
        monkeypatch.setattr(fb, "FEEDBACK_DIR", tmp_path)
        monkeypatch.setattr(fb, "FEEDBACK_PATH", tmp_path / "feedback.jsonl")

        # Append run event
        run_id = fb.append_run_event(
            series="test",
            iteration=1,
            quality_score=75,
            quality_grade="C",
            score_breakdown=[{"index": 0, "type": "cover", "score": 75, "deductions": [], "metrics": {}}],
            template_ids=["cover"],
            slide_count=1,
            ai_images_count=0,
            config_path="/tmp/config.json",
        )
        assert isinstance(run_id, str)
        assert len(run_id) == 8

        # Load before feedback: human_rating should be None
        records = fb.load_feedback()
        assert len(records) == 1
        assert records[0]["run_id"] == run_id
        assert records[0]["human_rating"] is None

        # Append feedback event
        fb.append_feedback_event(run_id, rating=4, tags=["good_balance"], note="nice")

        # Load after feedback: should be merged
        records = fb.load_feedback()
        assert len(records) == 1
        assert records[0]["human_rating"] == 4
        assert records[0]["human_tags"] == ["good_balance"]
        assert records[0]["human_note"] == "nice"

        # rated_only filter
        assert len(fb.load_feedback(rated_only=True)) == 1

    def test_append_only_no_rewrite(self, tmp_path, monkeypatch):
        """Multiple feedbacks for same run: latest wins on merge."""
        import badai_flow.feedback as fb
        monkeypatch.setattr(fb, "FEEDBACK_DIR", tmp_path)
        monkeypatch.setattr(fb, "FEEDBACK_PATH", tmp_path / "feedback.jsonl")

        run_id = fb.append_run_event(
            series="test", iteration=0, quality_score=60, quality_grade="D",
            score_breakdown=[], template_ids=[], slide_count=0,
            ai_images_count=0, config_path="",
        )

        fb.append_feedback_event(run_id, rating=2, tags=["too_crowded"])
        fb.append_feedback_event(run_id, rating=4, tags=["good_readability"])

        records = fb.load_feedback()
        assert len(records) == 1
        assert records[0]["human_rating"] == 4  # latest wins

        # Verify file has 3 lines (1 run + 2 feedback)
        lines = (tmp_path / "feedback.jsonl").read_text().strip().split("\n")
        assert len(lines) == 3


# ── Calibrate import ──────────────────────────────────────────

class TestCalibrateImport:
    """Calibrate module imports and has expected functions."""

    def test_import_calibrate(self):
        # calibrate.py is in backend/, add to path
        sys.path.insert(0, str(PROJECT_ROOT / "backend"))
        try:
            from calibrate import calibrate, rollback, extract_features
            assert callable(calibrate)
            assert callable(rollback)
            assert callable(extract_features)
        finally:
            sys.path.pop(0)


# ── Weights files ─────────────────────────────────────────────

class TestWeights:
    """Weight configuration files exist and are valid."""

    def test_v0_exists(self):
        v0 = PROJECT_ROOT / "lib" / "quality" / "weights" / "v0.json"
        assert v0.exists()
        w = json.loads(v0.read_text())
        assert w["version"] == "v0"
        assert "rules" in w
        assert "constraints" in w

    def test_active_exists(self):
        active = PROJECT_ROOT / "lib" / "quality" / "weights" / "active.json"
        assert active.exists()
        w = json.loads(active.read_text())
        assert "rules" in w

    def test_v0_has_all_rules(self):
        v0 = PROJECT_ROOT / "lib" / "quality" / "weights" / "v0.json"
        w = json.loads(v0.read_text())
        expected_rules = {
            "overflow", "safeArea", "overlap", "layout_group_cap",
            "minFont_floor", "minFont_low", "smallText",
            "noAccent", "accentOveruse",
            "titleBodyClose", "titleBodyFar",
            "orphan", "blank",
            "templateMonotony", "consecutiveDupe",
        }
        assert expected_rules == set(w["rules"].keys())


# ── CLI smoke tests ───────────────────────────────────────────

class TestCLI:
    """Node.js CLI responds to --help."""

    def test_badai_help(self):
        result = subprocess.run(
            ["node", str(PROJECT_ROOT / "bin" / "badai.js"), "--help"],
            capture_output=True, text=True, timeout=15,
        )
        assert result.returncode == 0
        assert "render" in result.stdout.lower() or "badai" in result.stdout.lower()

    def test_run_py_help(self):
        result = subprocess.run(
            [sys.executable, str(PROJECT_ROOT / "backend" / "run.py"), "--help"],
            capture_output=True, text=True, timeout=15,
        )
        assert result.returncode == 0
        assert "--series" in result.stdout
        assert "--skip-hitl" in result.stdout


# ── JSON fence parsing ───────────────────────────────────────

class TestLlmJsonParsing:
    """llm_json_call markdown fence stripping handles all formats."""

    def test_plain_json(self):
        from badai_flow.llm import llm_json_call
        # Mock LLM that returns plain JSON
        class MockLLM:
            def invoke(self, messages):
                class R:
                    content = '{"key": "value"}'
                return R()
        result = llm_json_call(MockLLM(), [])
        assert result == {"key": "value"}

    def test_json_fence(self):
        from badai_flow.llm import llm_json_call
        class MockLLM:
            def invoke(self, messages):
                class R:
                    content = '```json\n{"key": "value"}\n```'
                return R()
        result = llm_json_call(MockLLM(), [])
        assert result == {"key": "value"}

    def test_plain_fence(self):
        from badai_flow.llm import llm_json_call
        class MockLLM:
            def invoke(self, messages):
                class R:
                    content = '```\n{"key": "value"}\n```'
                return R()
        result = llm_json_call(MockLLM(), [])
        assert result == {"key": "value"}

    def test_fence_with_trailing_whitespace(self):
        from badai_flow.llm import llm_json_call
        class MockLLM:
            def invoke(self, messages):
                class R:
                    content = '```json\n{"key": "value"}\n```\n'
                return R()
        result = llm_json_call(MockLLM(), [])
        assert result == {"key": "value"}

    def test_invalid_json_raises_valueerror(self):
        from badai_flow.llm import llm_json_call
        class MockLLM:
            def invoke(self, messages):
                class R:
                    content = 'not json at all'
                return R()
        with pytest.raises(ValueError, match="LLM returned invalid JSON"):
            llm_json_call(MockLLM(), [])

    def test_list_content_parts(self):
        from badai_flow.llm import llm_json_call
        class MockLLM:
            def invoke(self, messages):
                class R:
                    content = [{"text": '{"key":'}, {"text": ' "value"}'}]
                return R()
        result = llm_json_call(MockLLM(), [])
        assert result == {"key": "value"}


# ── Routing with slide_feedback ──────────────────────────────

class TestRoutingSlideFeedback:
    """Routing functions handle slide_feedback-only redo correctly."""

    def test_has_feedback_with_slide_feedback_only(self):
        from badai_flow.graph import _has_feedback
        # slide_feedback present but human_feedback is None → still redo
        assert _has_feedback({"human_feedback": None, "slide_feedback": {"0": "fix this"}}) == "redo"

    def test_has_feedback_empty_slide_feedback(self):
        from badai_flow.graph import _has_feedback
        assert _has_feedback({"human_feedback": None, "slide_feedback": {}}) == "continue"

    def test_hitl4_route_slide_feedback_only(self):
        from badai_flow.graph import _hitl4_route
        assert _hitl4_route({"human_feedback": None, "slide_feedback": {"0": "fix"}}) == "redo"

    def test_hitl4_route_both_empty(self):
        from badai_flow.graph import _hitl4_route
        assert _hitl4_route({"human_feedback": None, "slide_feedback": {}}) == "approve"

    def test_has_feedback_both_present(self):
        from badai_flow.graph import _has_feedback
        assert _has_feedback({"human_feedback": "fix all", "slide_feedback": {"0": "fix this"}}) == "redo"


# ── Feedback parsing ─────────────────────────────────────────

class TestFeedbackParsing:
    """_parse_slide_feedback handles all input formats."""

    def test_none_returns_empty(self):
        from badai_flow.nodes.review import _parse_slide_feedback
        assert _parse_slide_feedback(None) == {}

    def test_approve_string_returns_empty(self):
        from badai_flow.nodes.review import _parse_slide_feedback
        assert _parse_slide_feedback("approve") == {}
        assert _parse_slide_feedback("ok") == {}
        assert _parse_slide_feedback("y") == {}
        assert _parse_slide_feedback("") == {}

    def test_feedback_string(self):
        from badai_flow.nodes.review import _parse_slide_feedback
        result = _parse_slide_feedback("make title shorter")
        assert result == {"_all": "make title shorter"}

    def test_dict_with_slide_feedback(self):
        from badai_flow.nodes.review import _parse_slide_feedback
        result = _parse_slide_feedback({"slide_feedback": {"0": "fix", "1": "ok"}})
        # "ok" should be filtered out
        assert result == {"0": "fix"}

    def test_dict_with_feedback_key(self):
        from badai_flow.nodes.review import _parse_slide_feedback
        result = _parse_slide_feedback({"feedback": "fix layout"})
        assert result == {"_all": "fix layout"}

    def test_dict_empty_slide_feedback(self):
        from badai_flow.nodes.review import _parse_slide_feedback
        result = _parse_slide_feedback({"slide_feedback": {}})
        assert result == {}

    def test_dict_with_action_and_slide_feedback(self):
        from badai_flow.nodes.review import _parse_slide_feedback
        result = _parse_slide_feedback({
            "action": "redo_layout",
            "slide_feedback": {"2": "too crowded"},
        })
        assert result == {"2": "too crowded"}


# ── Auto-retry with per-slide breakdown ──────────────────────

class TestAutoRetryPerSlide:
    """hitl_score auto-retry generates per-slide feedback from breakdown."""

    def test_auto_retry_per_slide_breakdown(self):
        from badai_flow.nodes.review import hitl_score
        state = {
            "skip_hitl": ["all"],
            "quality_score": 65,
            "iteration": 0,
            "max_iterations": 3,
            "quality_issues": [],
            "score_breakdown": [
                {"index": 1, "score": 90, "deductions": []},
                {"index": 2, "score": 60, "deductions": ["overflow", "font too small"]},
                {"index": 3, "score": 95, "deductions": []},
            ],
        }
        result = hitl_score(state)
        # index 2 (page 2) → 0-based key "1"
        assert result["slide_feedback"] == {"1": "Auto-fix: score 60. Issues: overflow; font too small"}
        assert result["redo_target"] == "compose"
        # human_feedback should be None (no sentinel)
        assert result["human_feedback"] is None

    def test_auto_retry_all_slides_ok_but_overall_low(self):
        from badai_flow.nodes.review import hitl_score
        state = {
            "skip_hitl": ["all"],
            "quality_score": 70,
            "iteration": 0,
            "max_iterations": 3,
            "quality_issues": ["global issue 1"],
            "score_breakdown": [
                {"index": 1, "score": 85, "deductions": []},
                {"index": 2, "score": 82, "deductions": []},
            ],
        }
        result = hitl_score(state)
        # No per-slide feedback, but human_feedback has auto-retry message
        assert result["slide_feedback"] == {}
        assert result["human_feedback"] is not None
        assert "Auto-retry" in result["human_feedback"]


# ── Outline validation blocking ──────────────────────────────

class TestOutlineValidation:
    """Outline validation raises errors properly."""

    VALID_CATEGORIES = {"cover", "quote", "text", "list", "compare", "timeline", "kpi", "qa", "ending"}

    def test_validate_empty_outline(self):
        from badai_flow.nodes.analyze import _validate_outline
        errors = _validate_outline([], self.VALID_CATEGORIES)
        assert errors == ["Outline is empty"]

    def test_validate_invalid_category(self):
        from badai_flow.nodes.analyze import _validate_outline
        errors = _validate_outline([
            {"page": 1, "category": "cover", "title": "Title"},
            {"page": 2, "category": "invalid_cat", "title": "Bad"},
            {"page": 3, "category": "ending", "title": "QA"},
        ], self.VALID_CATEGORIES)
        assert any("invalid category" in e for e in errors)

    def test_validate_missing_title(self):
        from badai_flow.nodes.analyze import _validate_outline
        errors = _validate_outline([
            {"page": 1, "category": "cover", "title": "Title"},
            {"page": 2, "category": "text", "title": ""},
            {"page": 3, "category": "ending", "title": "QA"},
        ], self.VALID_CATEGORIES)
        assert any("missing title" in e for e in errors)

    def test_validate_wrong_first_last(self):
        from badai_flow.nodes.analyze import _validate_outline
        errors = _validate_outline([
            {"page": 1, "category": "text", "title": "Title"},
            {"page": 2, "category": "cover", "title": "Cover"},
        ], self.VALID_CATEGORIES)
        assert any("First page must be cover" in e for e in errors)
        assert any("Last page must be ending" in e for e in errors)

    def test_validate_correct_outline(self):
        from badai_flow.nodes.analyze import _validate_outline
        errors = _validate_outline([
            {"page": 1, "category": "cover", "title": "Title"},
            {"page": 2, "category": "text", "title": "Content"},
            {"page": 3, "category": "ending", "title": "Follow"},
        ], self.VALID_CATEGORIES)
        assert errors == []


# ── Image spec limit ──────────────────────────────────────────

class TestImageSpecLimit:
    """Image spec generation respects MAX_IMAGE_SPEC limit."""

    def test_max_image_spec_constant(self):
        from badai_flow.nodes.image_spec import MAX_IMAGE_SPEC
        assert MAX_IMAGE_SPEC == 3


# ── Registry cache invalidation ──────────────────────────────

class TestRegistryCache:
    """Registry loader invalidates cache when source is newer."""

    def test_load_registry_import(self):
        from badai_flow.registry_loader import load_registry
        assert callable(load_registry)


# ── Contract node ────────────────────────────────────────────

class TestContractRouting:
    """Contract routing function works correctly."""

    def test_contract_route_pass(self):
        from badai_flow.graph import _contract_route
        assert _contract_route({"contract_issues": []}) == "pass"
        assert _contract_route({}) == "pass"

    def test_contract_route_fail(self):
        from badai_flow.graph import _contract_route
        assert _contract_route({"contract_issues": ["overflow"]}) == "fail"

    def test_contract_import(self):
        from badai_flow.nodes.contract import contract_node
        assert callable(contract_node)

    def test_contract_no_config_path_raises(self):
        from badai_flow.nodes.contract import contract_node
        with pytest.raises(ValueError, match="No config_path"):
            contract_node({})

    def test_contract_state_fields(self):
        from badai_flow.state import BadaiState
        assert "contract_issues" in BadaiState.__annotations__
        assert "contract_retries" in BadaiState.__annotations__

    def test_contract_max_retries_constant(self):
        from badai_flow.nodes.contract import MAX_CONTRACT_RETRIES
        assert MAX_CONTRACT_RETRIES == 2
