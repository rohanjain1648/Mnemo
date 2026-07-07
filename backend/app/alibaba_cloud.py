"""Alibaba Cloud integration — the single, explicit proof-of-use file.

Mnemo's reasoning is powered by **Qwen**, served by **Alibaba Cloud Model
Studio / DashScope**. This module is the one place the Alibaba Cloud client is
constructed, so it doubles as the "proof of Alibaba Cloud services and APIs"
artifact requested by the QwenCloud hackathon.

We talk to DashScope through its OpenAI-compatible endpoint:

    https://dashscope-intl.aliyuncs.com/compatible-mode/v1   (Singapore / intl)
    https://dashscope.aliyuncs.com/compatible-mode/v1        (Beijing / China)

Docs:
    - Get an API key:   https://www.alibabacloud.com/help/en/model-studio/get-api-key
    - Qwen via OpenAI:  https://www.alibabacloud.com/help/en/model-studio/developer-reference/compatibility-of-openai-with-dashscope

The rest of the app never imports the OpenAI SDK directly — it calls
`make_qwen_client()` here, so every LLM token in Mnemo provably flows through
Alibaba Cloud.
"""
from __future__ import annotations

import logging
from typing import Optional

from .config import settings

log = logging.getLogger("mnemo.alibaba")

# Region/endpoint constants (surfaced in /healthz and the UI status chips).
DASHSCOPE_INTL_BASE_URL = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
DASHSCOPE_CN_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"


def make_qwen_client():
    """Build an async client for Qwen on Alibaba Cloud Model Studio.

    Returns an `openai.AsyncOpenAI` instance pointed at DashScope, or `None`
    when no `DASHSCOPE_API_KEY` is configured (Mnemo then runs on its
    deterministic heuristic fallback so the demo still works offline).
    """
    if not settings.qwen_enabled:
        log.warning("DASHSCOPE_API_KEY not set — Qwen disabled, using heuristics")
        return None
    try:
        from openai import AsyncOpenAI  # OpenAI-compatible SDK, DashScope endpoint

        client = AsyncOpenAI(
            api_key=settings.dashscope_api_key,
            base_url=settings.dashscope_base_url,
        )
        log.info(
            "Qwen client ready — Alibaba Cloud Model Studio (region=%s, base_url=%s)",
            settings.dashscope_region,
            settings.dashscope_base_url,
        )
        return client
    except Exception as e:  # pragma: no cover
        log.warning("failed to build Alibaba Cloud Qwen client: %s", e)
        return None


def describe() -> dict:
    """Human-readable summary of the Alibaba Cloud integration for status/health."""
    return {
        "provider": "Alibaba Cloud Model Studio (DashScope)",
        "region": settings.dashscope_region,
        "base_url": settings.dashscope_base_url,
        "reasoning_model": settings.qwen_model,
        "fast_model": settings.qwen_fast_model,
        "configured": settings.qwen_enabled,
    }
