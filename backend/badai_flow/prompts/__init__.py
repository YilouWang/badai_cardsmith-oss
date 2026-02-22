"""Prompt modules with version tracking.

Each prompt file exports a PROMPT_VERSION string (e.g. "compose-v1").
Bump the version whenever you change the prompt content so that
learn_log can correlate prompt changes with quality outcomes.
"""

from badai_flow.prompts.outline_system import PROMPT_VERSION as _outline_v
from badai_flow.prompts.fill_system import PROMPT_VERSION as _fill_v
from badai_flow.prompts.compose_system import PROMPT_VERSION as _compose_v
from badai_flow.prompts.clarify_system import PROMPT_VERSION as _clarify_v
from badai_flow.prompts.image_spec_system import PROMPT_VERSION as _image_spec_v
from badai_flow.prompts.llm_score_system import PROMPT_VERSION as _llm_score_v


def get_prompt_versions() -> dict[str, str]:
    """Return a dict of all active prompt versions."""
    return {
        "outline": _outline_v,
        "fill": _fill_v,
        "compose": _compose_v,
        "clarify": _clarify_v,
        "image_spec": _image_spec_v,
        "llm_score": _llm_score_v,
    }
