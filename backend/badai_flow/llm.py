"""Gemini LLM client wrapper."""

from __future__ import annotations

import json
import os
import re

from langchain_google_genai import ChatGoogleGenerativeAI


def get_llm(model: str = "gemini-2.5-flash") -> ChatGoogleGenerativeAI:
    """Return a ChatGoogleGenerativeAI instance.

    Reads GEMINI_API_KEY from env (or GOOGLE_API_KEY as fallback).
    """
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY", "")
    if not api_key:
        raise RuntimeError(
            "Set GEMINI_API_KEY or GOOGLE_API_KEY environment variable"
        )
    return ChatGoogleGenerativeAI(
        model=model,
        google_api_key=api_key,
        temperature=0.4,
    )


def llm_json_call(llm: ChatGoogleGenerativeAI, messages: list[dict], tag: str = "llm", label: str = "") -> dict:
    """Call LLM and parse the response as JSON.

    Strips markdown fences if present. Dumps raw response to log.
    """
    from badai_flow.log import dump_llm_response

    resp = llm.invoke(messages)
    content = resp.content
    # Gemini may return list of content parts instead of a string
    if isinstance(content, list):
        content = "".join(
            p.get("text", "") if isinstance(p, dict) else str(p) for p in content
        )
    text = content.strip()

    # Dump raw LLM response
    dump_llm_response(tag, text, label)
    # Strip ```json ... ``` or ``` ... ``` fences
    m = re.match(r"^```\w*\s*\n(.*?)```\s*$", text, re.DOTALL)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"LLM returned invalid JSON: {text[:300]}... (error: {e})")
