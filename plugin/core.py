"""GBrain Inject — Level 2 relevance-gated injection plugin.

On the first turn of a session, searches GBrain for pages relevant to the
user's query and injects a compact context block into the message.

Uses LRU cache per session, health-checks LM Studio before searching,
and reads LITELLM_BASE_URL from env with hardcoded fallback.
"""
import subprocess, os, re, hashlib
from functools import lru_cache
from typing import Optional, Dict

import httpx

# Resolve embedding endpoint from env, fall back to hardcoded
EMBED_URL = os.environ.get(
    "LITELLM_BASE_URL",
    "http://100.105.114.43:11435/v1",
)


def _lm_studio_healthy(timeout: float = 1.0) -> bool:
    """Quick health check — skip injection if LM Studio is unreachable."""
    try:
        r = httpx.get(f"{EMBED_URL}/models", timeout=timeout)
        return r.status_code == 200
    except Exception:
        return False


@lru_cache(maxsize=128)
def _search_gbrain_cached(query: str, top_k: int = 3) -> str:
    """Search GBrain and return compact page summaries. Results cached per query."""
    if not _lm_studio_healthy():
        return ""

    try:
        proc = subprocess.Popen(
            ["gbrain", "search", query, "-n", str(top_k)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            cwd="/root/gbrain",
            env={**os.environ, "LITELLM_BASE_URL": EMBED_URL},
            text=True,
        )
        try:
            output, _ = proc.communicate(timeout=6)
        except subprocess.TimeoutExpired:
            proc.kill()
            output, _ = proc.communicate()
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass  # PGLite WASM may not exit cleanly

        output = (output or "").strip()
        if not output:
            return ""

        hits = []
        for block in output.split("\n\n"):
            block = block.strip()
            if not block:
                continue
            lines = block.split("\n")
            first_line = lines[0]
            m = re.match(r"\[([\d.]+)\]\s+(.+?)\s+--\s+(.+)", first_line)
            if m:
                slug = m.group(2)
                title = m.group(3)
                snippet = lines[1] if len(lines) > 1 else ""
                hits.append(f"[{slug}] {title}: {snippet[:200]}")

        if not hits:
            return ""

        return "GBrain context (auto-injected):\n" + "\n".join(f"- {h}" for h in hits)

    except Exception:
        return ""


def on_pre_llm_call(
    session_id: str = "",
    user_message: str = "",
    is_first_turn: bool = False,
    **kwargs,
) -> Optional[Dict[str, str]]:
    """Inject relevant GBrain context on the first turn of a session."""
    if not is_first_turn:
        return None

    if not user_message or len(user_message) < 10:
        return None

    context = _search_gbrain_cached(user_message, top_k=3)
    return {"context": context} if context else None
