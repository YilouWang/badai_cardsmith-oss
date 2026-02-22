"""LangGraph graph definition for the badai pipeline."""

from __future__ import annotations

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, StateGraph

from badai_flow.nodes.analyze import outline_node
from badai_flow.nodes.clarify import (
    clarify_1_node,
    clarify_2_node,
    clarify_3_node,
    clarify_4_node,
)
from badai_flow.nodes.compose import compose_node
from badai_flow.nodes.contract import contract_node
from badai_flow.nodes.fill import fill_node
from badai_flow.nodes.image_adapt import image_adapt_node
from badai_flow.nodes.image_gen import image_gen_node
from badai_flow.nodes.image_spec import image_spec_node
from badai_flow.nodes.learn_log import learn_log_node
from badai_flow.nodes.llm_score import llm_score_node
from badai_flow.nodes.notion_read import notion_read_node
from badai_flow.nodes.render import render_node
from badai_flow.nodes.review import hitl_config, hitl_images, hitl_outline, hitl_score
from badai_flow.nodes.score import score_node
from badai_flow.state import BadaiState


def _has_feedback(state: BadaiState) -> str:
    """Route based on whether user provided feedback (redo) or approved (continue).

    Checks both human_feedback (text) and slide_feedback (per-slide dict).
    Either being non-empty triggers a redo.
    """
    fb = state.get("human_feedback")
    sf = state.get("slide_feedback")
    if (fb and fb.strip()) or (sf and isinstance(sf, dict) and sf):
        return "redo"
    return "continue"


def _hitl4_route(state: BadaiState) -> str:
    """Route hitl_4: approve → learn_log, any feedback → clarify_4."""
    fb = state.get("human_feedback")
    sf = state.get("slide_feedback")
    if (fb and fb.strip()) or (sf and isinstance(sf, dict) and sf):
        return "redo"
    return "approve"


def _contract_route(state: BadaiState) -> str:
    """Route after contract: errors → compose (retry), clean → hitl_2."""
    issues = state.get("contract_issues", [])
    if issues:
        return "fail"
    return "pass"


def _clarify4_route(state: BadaiState) -> str:
    """Route after clarify_4: check redo_target to decide outline vs compose."""
    target = state.get("redo_target", "compose")
    if target == "outline":
        return "outline"
    return "compose"


def build_graph(checkpointer: BaseCheckpointSaver | None = None) -> StateGraph:
    """Build and compile the badai LangGraph pipeline.

    Flow:
        notion_read → outline → fill → hitl_1 →(feedback→ clarify_1 → outline → fill |
                                                  approve→ compose)
        → compose → contract →(fail→ compose | pass→ hitl_2)
        → hitl_2 →(feedback→ clarify_2 → compose | approve→ image_spec)
        → image_spec → image_gen → hitl_3 →(feedback→ clarify_3 → image_spec |
                                              approve→ image_adapt)
        → image_adapt → render → score → llm_score → hitl_4
        →(approve→ learn_log → END | redo→ clarify_4 →(outline → fill | compose))
    """
    graph = StateGraph(BadaiState)

    # ── Nodes ──
    graph.add_node("notion_read", notion_read_node)
    graph.add_node("outline", outline_node)
    graph.add_node("fill", fill_node)
    graph.add_node("hitl_1", hitl_outline)
    graph.add_node("clarify_1", clarify_1_node)
    graph.add_node("compose", compose_node)
    graph.add_node("hitl_2", hitl_config)
    graph.add_node("clarify_2", clarify_2_node)
    graph.add_node("image_spec", image_spec_node)
    graph.add_node("image_gen", image_gen_node)
    graph.add_node("hitl_3", hitl_images)
    graph.add_node("clarify_3", clarify_3_node)
    graph.add_node("image_adapt", image_adapt_node)
    graph.add_node("contract", contract_node)
    graph.add_node("render", render_node)
    graph.add_node("score", score_node)
    graph.add_node("llm_score", llm_score_node)
    graph.add_node("hitl_4", hitl_score)
    graph.add_node("clarify_4", clarify_4_node)
    graph.add_node("learn_log", learn_log_node)

    # ── Edges ──
    graph.set_entry_point("notion_read")
    graph.add_edge("notion_read", "outline")
    graph.add_edge("outline", "fill")
    graph.add_edge("fill", "hitl_1")

    # hitl_1: approve → compose, feedback → clarify_1 → outline (re-outline + re-fill)
    graph.add_conditional_edges("hitl_1", _has_feedback, {
        "redo": "clarify_1",
        "continue": "compose",
    })
    graph.add_edge("clarify_1", "outline")

    # compose → contract: validate schema BEFORE showing to user
    graph.add_edge("compose", "contract")

    # contract: pass → hitl_2 (user review), fail → compose (auto-retry)
    graph.add_conditional_edges("contract", _contract_route, {
        "pass": "hitl_2",
        "fail": "compose",
    })

    # hitl_2: approve → image_spec, feedback → clarify_2 → compose
    graph.add_conditional_edges("hitl_2", _has_feedback, {
        "redo": "clarify_2",
        "continue": "image_spec",
    })
    graph.add_edge("clarify_2", "compose")

    # image pipeline: spec → gen → hitl_3 → adapt
    graph.add_edge("image_spec", "image_gen")
    graph.add_edge("image_gen", "hitl_3")

    # hitl_3: approve → image_adapt, redo → clarify_3 → image_spec (re-spec + re-gen)
    graph.add_conditional_edges("hitl_3", _has_feedback, {
        "redo": "clarify_3",
        "continue": "image_adapt",
    })
    graph.add_edge("clarify_3", "image_spec")

    # image_adapt → render
    graph.add_edge("image_adapt", "render")

    # render → score → llm_score → hitl_4
    graph.add_edge("render", "score")
    graph.add_edge("score", "llm_score")
    graph.add_edge("llm_score", "hitl_4")

    # hitl_4: approve → learn_log, redo → clarify_4 → (outline | compose)
    graph.add_conditional_edges("hitl_4", _hitl4_route, {
        "approve": "learn_log",
        "redo": "clarify_4",
    })
    graph.add_conditional_edges("clarify_4", _clarify4_route, {
        "outline": "outline",
        "compose": "compose",
    })

    graph.add_edge("learn_log", END)

    return graph.compile(checkpointer=checkpointer or MemorySaver())
