#!/usr/bin/env python3
"""
MiniMax Web Search MCP Server

Expose MiniMax's Anthropic-compatible `web_search` Server Tool as an MCP tool
so that Kimi Code can use it regardless of which LLM provider is selected as
the backend.

The server reads the MiniMax API key from (in order):
1. The `MINIMAX_API_KEY` environment variable.
2. A `minimax_key` file located next to this script.
3. A `minimax_key` file in the current working directory.

Usage:
    python minimax_web_search.py

The server runs in stdio mode by default, which is what Kimi Code expects when
registered in ~/.kimi-code/mcp.json.
"""

import os
from pathlib import Path
from urllib.parse import urlparse

import requests
from fastmcp import FastMCP

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

BASE_URL = "https://api.minimaxi.com/anthropic"
DEFAULT_MODEL = "MiniMax-M3"
ANTHROPIC_VERSION = "2023-06-01"

SCRIPT_DIR = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------
# MCP Server
# ---------------------------------------------------------------------------

mcp = FastMCP("minimax-web-search")


def _load_api_key() -> str:
    """Load MiniMax API key from env or a local `minimax_key` file."""
    if env_key := os.environ.get("MINIMAX_API_KEY", "").strip():
        return env_key

    candidates = [
        SCRIPT_DIR / "minimax_key",
        Path.cwd() / "minimax_key",
    ]
    for path in candidates:
        try:
            with open(path, "r", encoding="utf-8") as f:
                key = f.read().strip()
            if key:
                return key
        except FileNotFoundError:
            continue

    raise RuntimeError(
        "MiniMax API key not found. "
        "Set MINIMAX_API_KEY, or create a minimax_key file next to this script "
        "or in the current working directory."
    )


def _is_safe_url(url: str) -> bool:
    """Return True only for http/https URLs with a network location."""
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _extract_query(content_blocks: list[dict]) -> str | None:
    """Return the generated search query from server_tool_use blocks, if any."""
    for block in content_blocks:
        if block.get("type") == "server_tool_use":
            return block.get("input", {}).get("query")
    return None


def _extract_sources(content_blocks: list[dict]) -> list[dict]:
    """Extract web search result sources from web_search_tool_result blocks."""
    sources = []
    for block in content_blocks:
        if block.get("type") != "web_search_tool_result":
            continue

        for result in block.get("content", []):
            if result.get("type") != "web_search_result":
                continue

            url = result.get("url", "")
            if not _is_safe_url(url):
                continue

            sources.append(
                {
                    "title": result.get("title") or urlparse(url).netloc,
                    "url": url,
                    "page_age": result.get("page_age"),
                    "snippet": result.get("content", ""),
                }
            )
    return sources


def _call_minimax_web_search(query: str) -> dict:
    """Call MiniMax Anthropic Messages API with the web_search Server Tool."""
    api_key = _load_api_key()
    model = os.environ.get("MINIMAX_MODEL", DEFAULT_MODEL)

    url = f"{BASE_URL}/v1/messages"
    headers = {
        "x-api-key": api_key,
        "anthropic-version": ANTHROPIC_VERSION,
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "max_tokens": 2048,
        "messages": [{"role": "user", "content": query}],
        "tools": [
            {
                "type": "web_search_20250305",
                "name": "web_search",
            }
        ],
    }

    response = requests.post(url, headers=headers, json=payload, timeout=120)
    if not response.ok:
        raise RuntimeError(
            f"MiniMax request failed ({response.status_code}): {response.text}"
        )

    return response.json()


@mcp.tool()
def web_search(query: str) -> str:
    """
    Search the web using MiniMax's native web_search Server Tool.

    Args:
        query: The search query or question.

    Returns:
        A Markdown string containing the model's answer and the search sources.
    """
    data = _call_minimax_web_search(query)
    content_blocks = data.get("content", [])

    generated_query = _extract_query(content_blocks)

    text_parts = [
        block.get("text", "")
        for block in content_blocks
        if block.get("type") == "text"
    ]
    answer = "\n".join(text_parts).strip()

    sources = _extract_sources(content_blocks)

    lines = []
    if generated_query:
        lines.append(f"*Generated search query: {generated_query}*\n")

    if answer:
        lines.append(answer)
    else:
        lines.append("(No text answer returned by MiniMax.)")

    if sources:
        lines.append(f"\n---\n**Sources ({len(sources)})**\n")
        for idx, source in enumerate(sources, start=1):
            lines.append(f"{idx}. [{source['title']}]({source['url']})")
            if source["page_age"]:
                lines.append(f"   - Age: {source['page_age']}")
            if source["snippet"]:
                snippet = source["snippet"].replace("\n", " ")
                lines.append(
                    f"   - {snippet[:250]}{'...' if len(snippet) > 250 else ''}"
                )
            lines.append("")

    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run(transport="stdio")
