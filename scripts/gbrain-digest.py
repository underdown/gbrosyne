#!/usr/bin/env python3
"""Level 1: GBrain → Mnemosyne digest sync.
Extracts the "shape" of GBrain — people, projects, key concepts —
and writes a compact summary to Hermes memory.
"""
import subprocess, os, sys, json
from datetime import datetime, timezone

os.environ["LITELLM_BASE_URL"] = "http://100.105.114.43:11435/v1"
GBRAIN = "/root/gbrain"


def run_gbrain(cmd_args):
    result = subprocess.run(
        ["gbrain"] + cmd_args,
        capture_output=True, text=True,
        cwd=GBRAIN, timeout=30,
        env={**os.environ, "LITELLM_BASE_URL": "http://100.105.114.43:11435/v1"},
    )
    return result.stdout.strip()


def main():
    # Get stats
    stats_out = run_gbrain(["stats"])
    stats = {}
    for line in stats_out.split("\n"):
        if ":" in line:
            k, v = line.split(":", 1)
            stats[k.strip()] = v.strip()

    # Get pages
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

    # Filter to interesting pages (exclude auto-facts and test pages)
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

    print(digest)
    return digest


if __name__ == "__main__":
    main()
