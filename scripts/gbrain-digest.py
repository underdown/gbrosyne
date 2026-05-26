#!/usr/bin/env python3
"""Level 1: GBrain → Mnemosyne digest sync.

Extracts the "shape" of GBrain — people, projects, key concepts —
and writes a compact summary directly to Mnemosyne's memory.md file.
Runs as a no_agent cron job — deterministic, no LLM involved.
"""
import subprocess, os, sys, re
from datetime import datetime, timezone
from pathlib import Path

# Resolve embedding endpoint from env, fall back to hardcoded
EMBED_URL = os.environ.get(
    "LITELLM_BASE_URL",
    "http://100.105.114.43:11435/v1",
)
GBRAIN = "/root/gbrain"
MEMORY_FILE = Path(os.path.expanduser("~/.hermes/memories/memory.md"))


def run_gbrain(cmd_args):
    result = subprocess.run(
        ["gbrain"] + cmd_args,
        capture_output=True, text=True,
        cwd=GBRAIN, timeout=30,
        env={**os.environ, "LITELLM_BASE_URL": EMBED_URL},
    )
    return result.stdout.strip()


def main():
    # Quick health check — skip if gbrain is unreachable
    try:
        stats_out = run_gbrain(["stats"])
        if not stats_out:
            print("SKIP: gbrain unreachable or returned empty stats")
            return
    except Exception as e:
        print(f"SKIP: gbrain health check failed: {e}")
        return

    stats = {}
    for line in stats_out.split("\n"):
        if ":" in line:
            k, v = line.split(":", 1)
            stats[k.strip()] = v.strip()

    pages_out = run_gbrain(["list", "-n", "100"])
    pages = []
    for line in pages_out.split("\n"):
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) >= 4:
            pages.append({
                "slug": parts[0],
                "type": parts[1],
                "date": parts[2],
                "title": parts[3],
            })

    interesting = [
        p for p in pages
        if not p["slug"].startswith("fact-")
        and p["slug"] != "test-slug"
        and "test/" not in p["slug"]
        and p["slug"] != "changelog"
    ]

    people = [p["title"] for p in interesting if p["type"] == "person"]
    projects = [p["title"] for p in interesting if p["type"] == "project"]
    concepts = [p["title"] for p in interesting if p["type"] == "concept"]

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    digest = (
        f"GBrain digest ({now}): "
        f"{stats.get('Pages', '?')} pages, {stats.get('Embedded', '?')} embedded, "
        f"{stats.get('Tags', '?')} tags. "
        f"People: {', '.join(people) if people else 'none'}. "
        f"Projects: {', '.join(projects) if projects else 'none'}. "
        f"Key concepts: {', '.join(concepts)}."
    )

    # Write directly to memory.md — replace existing GBrain digest line
    if MEMORY_FILE.exists():
        content = MEMORY_FILE.read_text()
        # Replace any existing GBrain digest line
        content = re.sub(
            r"^GBrain digest \(.*$",
            digest,
            content,
            flags=re.MULTILINE,
        )
        if "GBrain digest" not in content:
            # No existing digest line — append
            content = content.rstrip() + "\n" + digest + "\n"
        MEMORY_FILE.write_text(content)
    else:
        MEMORY_FILE.write_text(digest + "\n")

    print(digest)


if __name__ == "__main__":
    main()
