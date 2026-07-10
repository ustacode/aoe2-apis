# 📚 Docs Index

> ⚠️ **UNOFFICIAL & UNDOCUMENTED.** Everything cataloged here is a set of community-reverse-engineered, undocumented APIs — most of them the AoE2:DE game client's own online backend. Nothing on these pages is official, supported, or guaranteed by World's Edge / Microsoft. Hosts, paths, params, and payloads can **change or break without notice**. Build defensively, cache aggressively, and re-verify before you rely on anything.

This is the deep-dive documentation for **aoe2-apis** — an open catalog of the public/community Age of Empires II: Definitive Edition data APIs, so nobody has to reverse-engineer them from scratch again.

If you just want the elevator pitch and the machine-readable list, start at the repo [`README.md`](../README.md) and [`apis.yaml`](../apis.yaml). This folder is where each surface is explained properly.

---

## 🧭 Start here

**New to the AoE2:DE data ecosystem?** Read these two first, in order:

1. [**01 · The World's Edge / Relic Link backend**](01-worldsedge-relic-link.md) — the one API everything else is built on. Leaderboards, personal stats, match history. If you read only one page, read this one.
2. [**06 · IDs & enums reference**](06-ids-reference.md) — the lookup tables (leaderboard IDs, civ IDs, map names, result types) you'll reach for constantly once you start making real calls.

**Here to build something?** Once the two above make sense, jump to:

- [**07 · Build your own**](07-build-your-own.md) — the ingest-once, serve-from-your-own-store architecture, etiquette, and caching patterns. Read this **before** you point any code at a live host.

**Looking for one specific thing?** Use the map below.

---

## 🗺️ The pages

| # | Page | What it covers |
|---|---|---|
| 01 | [The World's Edge / Relic Link backend](01-worldsedge-relic-link.md) | The core game-client backend: hosts (`aoe-api.worldsedgelink.com`), `/community/leaderboard/*` and `/community/advertisement/*` endpoints, query params, no-auth reads, and the `getRecentMatchHistory` response schema. **The foundation for everything else.** |
| 02 | [Live lobbies](02-live-lobbies.md) | `findAdvertisements` — the open/forming multiplayer lobby feed, the closest thing to a "live" view. What "live" does and doesn't mean, and why there's no current-match endpoint. |
| 03 | [Replays & in-game data](03-replays-and-ingame-data.md) | **Layer 2**: parsing recorded games (`.aoe2record` / `.mgz`) for build orders, APM, age-up timings, and chat. Parsers (aoc-mgz, aoe2rec, mgz-fast) and engine-replay "live" tools (CaptureAge). |
| 04 | [Aggregators & libraries](04-aggregators-and-libraries.md) | Everything that sits *on top of* the backend: aoestats.io dumps, aoe2companion's cached proxy, the dead aoe2.net, and reverse-engineering references (relic_link, LibreMatch, ageLANServer). |
| 05 | [Official & legal](05-official-and-legal.md) | What actually *is* official (the leaderboard UI, `stats.ageofempires.com`), the standing "please give us a public API" request, and how to stay a good citizen. |
| 06 | [IDs & enums reference](06-ids-reference.md) | Lookup tables: `leaderboard_id` vs `matchtype_id`, `civilization_id` (civ) IDs, internal map names (`Kawasan.rms` → Hideout), `resulttype`, and why `getAvailableLeaderboards` is the source of truth. |
| 07 | [Build your own](07-build-your-own.md) | Reference architecture: ingest-once/serve-from-your-own-store, identity resolution, rate limits and etiquette, caching, and backoff. The "how to actually build on this without getting blocked" page. |

---

## 🧩 The two-layer mental model

The single most useful thing to internalize before diving in: this ecosystem has **two data layers**, and no page here is a real-time push feed.

```mermaid
flowchart TD
  subgraph L1["LAYER 1 — Metadata (HTTP backend)"]
    direction TB
    A["World's Edge HTTP API<br/>who / civ / map / rating / win-loss / lobbies"]
    A --> A1["Poll-based & lagged"]
    A --> A2["Recent-match = COMPLETED games only"]
  end
  subgraph L2["LAYER 2 — In-game detail (recordings)"]
    direction TB
    B["Recorded-game files<br/>.aoe2record / .mgz"]
    B --> B1["Build orders, APM, age-up timings, chat"]
    B --> B2["Post-hoc: parse the command stream"]
  end
  L1 -. "does NOT contain in-game detail" .-> L2
  A -->|"docs 01, 02, 04, 06"| Read1["Metadata pages"]
  B -->|"doc 03"| Read2["Replay page"]
```

- **Layer 1** (docs [01](01-worldsedge-relic-link.md), [02](02-live-lobbies.md), [04](04-aggregators-and-libraries.md), [06](06-ids-reference.md)) — the HTTP backend and everything that mirrors it. Poll-based, lagged, never streaming.
- **Layer 2** (doc [03](03-replays-and-ingame-data.md)) — everything that happened *inside* a game, recovered by parsing the recording after the fact.

There is **no official real-time push feed anywhere** in this ecosystem. "Live" always means either the [lobby feed](02-live-lobbies.md) (games *forming*) or [replaying a growing recording through the engine](03-replays-and-ingame-data.md).

---

## ✅ A word on trust

Every page distinguishes **verified fact** (tested live, with a date) from **inference** (community lore, extrapolation from sibling Relic titles). When in doubt, the one canonical smoke test is always:

```
GET https://aoe-api.worldsedgelink.com/community/leaderboard/getAvailableLeaderboards?title=age2
```

Fallback host (still responds — its TLS cert is now issued for `*.worldsedgelink.com`, direct proof of the Relic → World's Edge migration):

```
GET https://aoe-api.reliclink.com/community/leaderboard/getAvailableLeaderboards?title=age2
```

No auth, no key — plain GET. **Verified live 2026-07-10:** `result.code=0` / `"SUCCESS"`, ~16 leaderboards, 61 civs.

---

Want to add or correct an entry? See [`CONTRIBUTING.md`](../CONTRIBUTING.md). Working examples live in [`examples/`](../examples/README.md).
