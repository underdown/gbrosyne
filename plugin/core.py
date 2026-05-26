"""GBrain Inject — Level 2 relevance-gated injection plugin.

On the first turn of a session, searches GBrain for pages relevant to the
user's query and injects a compact context block into the message.
"""

import subprocess, os, re, hashlib, json
from typing import Optional, Dict


# Cache per session to avoid re-searching on follow-up turns
_session_cache: Dict[str, str] = {}


def _search_gbrain(query: str, top_k: int = 3) -> str:
    """Search GBrain and return compact page summaries.
    
    Uses Popen + process kill because gbrain search hangs on PGLite exit
    even after producing correct output.
    """
    import signal
    
    try:
        env = {**os.environ, "LITELLM_BASE_URL": "http://100.105.114.43:11435/v1"}
        proc = subprocess.Popen(
            ["gbrain", "search", query, "-n", str(top_k)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            cwd="/root/gbrain", env=env,
            text=True,
        )
        try:
            output, _ = proc.communicate(timeout=6)
        except subprocess.TimeoutExpired:
            proc.kill()
            output, _ = proc.communicate()
        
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
            # Parse score and slug
            m = re.match(r"\[([\d.]+)\]\s+(.+?)\s+--\s+(.+)", first_line)
            if m:
                score = float(m.group(1))
                slug = m.group(2)
                title = m.group(3)
                snippet = lines[1] if len(lines) > 1 else ""
                hits.append(f"[{slug}] {title}: {snippet[:200]}")

        if not hits:
            return ""

        return "GBrain context (auto-injected):\n" + "\n".join(f"- {h}" for h in hits)

    except Exception:
        return ""


def _make_key(session_id: str, message: str) -> str:
    """Create a cache key from session + first-message hash."""
    return f"{session_id}:{hashlib.md5(message.encode()).hexdigest()[:8]}"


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

    # Check cache
    key = _make_key(session_id, user_message)
    if key in _session_cache:
        return {"context": _session_cache[key]}

    # Search GBrain
    context = _search_gbrain(user_message, top_k=3)
    if context:
        _session_cache[key] = context

    return {"context": context} if context else None
