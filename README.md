# gbrosyne

Wire GBrain's knowledge graph into [Mnemosyne](https://github.com/AxDSan/Mnemosyne) (AxDSan's community memory plugin for Hermes Agent) at two levels -- ambient awareness and relevance-gated injection. Zero added MCP calls, cache-safe by design.

## What It Does

**Level 1 -- Digest Sync:** A cron-driven script that extracts GBrain's "shape" (people, projects, key concepts) and writes a compact summary to Mnemosyne memory. The agent always knows what GBrain contains without querying it. ~113 chars, refreshed on your schedule.

**Level 2 -- Relevance-Gated Injection:** A `pre_llm_call` hook that searches GBrain for pages relevant to the user's query on the first turn of each session and injects summaries. Fires once per session, returns no-op on all subsequent turns.

## Why

GBrain and Mnemosyne are both memory systems but operate at different temperatures. Mnemosyne (by AxDSan) is a hot cache -- always injected, zero latency, SQLite-backed. GBrain is cold storage -- rich knowledge graph with hybrid search, but requires an explicit MCP tool call to query. The agent doesn't know what GBrain contains unless it asks.

gbrosyne bridges them. Level 1 gives the agent a table of contents. Level 2 puts relevant pages in front of the agent at session start. Neither adds per-turn latency or breaks prompt caching.

## Quick Start

### Prerequisites

- [Hermes Agent](https://github.com/NousResearch/hermes-agent) installed
- [GBrain](https://github.com/garrytan/gbrain) installed and initialized with content
- GBrain's embedding provider reachable (hybrid search must work)

### Level 1: Digest Sync

1. Copy the script:
   ```bash
   cp scripts/gbrain-digest.py ~/.hermes/scripts/
   ```

2. Set `LITELLM_BASE_URL` if GBrain uses a non-default embedding endpoint:
   ```bash
   echo 'LITELLM_BASE_URL=http://your-embedding-host:port/v1' >> ~/.hermes/.env
   ```

3. Create the cron job (in Hermes):
   ```
   /cron create gbrain-digest hourly "Run ~/.hermes/scripts/gbrain-digest.py. Take its output and save it to memory using the memory tool (action='replace', target='memory', old_text='GBrain digest', content=<script output>). Only update the digest entry."
   ```

### Level 2: Injection Plugin

1. Copy the plugin:
   ```bash
   cp -r plugin/ ~/.hermes/plugins/gbrain-inject/
   ```

2. Enable it:
   ```bash
   hermes plugins enable gbrain-inject
   ```

3. Restart Hermes. The plugin fires on the first turn of each new session.

## Architecture

```
GBrain (cold storage)                    Mnemosyne (hot cache)
┌─────────────────────┐                  ┌──────────────────────┐
│ 30 pages            │   Level 1 cron   │ GBrain digest:       │
│ Hybrid search       │ ──every 6h─────► │ "30p, Ryan U.,       │
│ Knowledge graph     │                  │  Hermes Skills..."    │
│                     │                  │                      │
│                     │   Level 2 hook   │ Injected on turn 1:  │
│ gbrain search(q)    │ ──first turn───► │ "[hermes-skills]     │
│ → top-3 pages       │                  │  Skills are md files │
└─────────────────────┘                  │  loaded at runtime"  │
                                         └──────────────────────┘
```

## Cache Safety

- **Level 1:** Digest updates on a schedule (e.g. every 6h). Provider prompt caches cycle every 5-10 minutes -- 36-72x faster than the update frequency. Within a session, memory is loaded once from disk so running conversations are never invalidated.
- **Level 2:** Only fires on `is_first_turn=True` -- a new session with a new message (nothing to cache). Returns `None` on all subsequent turns (byte-identical user message).

Neither level introduces per-turn variability. The system prompt stays stable within sessions and across sessions at a frequency well below cache TTLs.

## Files

- `scripts/gbrain-digest.py` -- Level 1 digest generator (Python, zero deps). Runs as `no_agent=True` cron — writes directly to Mnemosyne's memory.md file. Reads `LITELLM_BASE_URL` from env (falls back to hardcoded).
- `plugin/plugin.yaml` -- Hermes plugin manifest
- `plugin/__init__.py` -- Plugin entry point (registers `pre_llm_call` hook)
- `plugin/core.py` -- Search and injection logic. Health-checks LM Studio before searching (skips injection if unreachable, 0ms overhead). Uses `@lru_cache(maxsize=128)` for query dedup. Reads `LITELLM_BASE_URL` from env.

## License

MIT

## Credits

- [GBrain](https://github.com/garrytan/gbrain) by Garry Tan
- [Mnemosyne](https://github.com/AxDSan/Mnemosyne) by AxDSan
- [Hermes Agent](https://github.com/NousResearch/hermes-agent) by Nous Research
