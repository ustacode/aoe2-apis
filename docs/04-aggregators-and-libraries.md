# 04 · Aggregators & Libraries — the gentler upstreams and reusable code

> ⚠️ **Unofficial.** Everything catalogued here is built on top of undocumented, reverse-engineered community APIs (the World's Edge / "Relic Link" backend). Hosts, schemas, and even whole services can change or disappear without notice. `aoe2.net` is the cautionary tale — it's gone. Verify before you depend on it.

Before you point code at the raw [World's Edge backend](01-worldsedge-relic-link.md), ask whether one of these **friendlier layers** already gives you what you need. Every service on this page is ultimately a **mirror, cache, proxy, or aggregation of that one source of truth** — but they hand you clean bulk files, cached JSON, or reusable client code so you don't have to reverse-engineer anything yourself.

**When to reach for this page instead of the raw backend:**

| Your need | Reach for |
|---|---|
| Bulk historical analysis, millions of matches, offline | **aoestats.io** weekly Parquet dumps |
| A cached, ready-to-parse per-player JSON without hammering the backend | **aoe2companion** Nightbot API |
| A clean reference for the *shape* of the Relic surface (method names, params) | **ryantaylor/relic_link** (Ruby) |
| The etiquette/rules template every well-behaved client copies | **aoe4world** API rules (AoE4 only, but the norms are universal) |
| Civ / map / leaderboard ID lookups | **simonsan gist** + [IDs reference](06-ids-reference.md) |
| Understanding which host to call this month | **luskaner/ageLANServer** migration notes |
| A community effort to build a *stable* open API | **librematch** (not yet production-stable) |

---

## The one-source-of-truth picture

```mermaid
flowchart TD
    WE["🟢 World's Edge / Relic Link backend<br/>aoe-api.worldsedgelink.com<br/>(the ONE source of truth — see doc 01)"]

    WE -->|"polls + diffs, parses replays,<br/>weekly Parquet dump"| AOESTATS["aoestats.io<br/>weekly matches.parquet + players.parquet<br/>freshness: daily site / weekly dumps"]
    WE -->|"cached proxy, ~1–2h lag"| COMP["aoe2companion (denniske)<br/>data.aoe2companion.com/api/nightbot<br/>freshness: ~1–2 hours"]
    WE -->|"live poll (AoE4 only)"| A4W["aoe4world.com/api/v0<br/>⚠️ AoE4 ONLY — no AoE2<br/>(its etiquette = the template)"]
    WE -->|"collector → backend → db"| LM["librematch<br/>open-API effort + OpenAPI spec<br/>⚠️ NOT production-stable"]

    RL["ryantaylor/relic_link (Ruby)<br/>client library — CoH3 today,<br/>maps 1:1 to age2"] -.->|"models the request shape of"| WE
    LM -->|"ships"| SA["librematch-steam_auth<br/>Steam auth proxy for<br/>write/session endpoints"]

    AOESTATS -->|"mirrored to"| KAGGLE["Kaggle mirrors<br/>(jerkeeler / tonypolik)"]

    IDS["simonsan gist<br/>civs_aoe2.json / maps_aoe2.json"] -.->|"static ID maps for"| WE
    ALS["luskaner/ageLANServer<br/>documents host migration:<br/>reliclink → worldsedgelink → pb-live-releaseN"] -.->|"explains hosts of"| WE

    DEAD["❌ aoe2.net + old wrappers<br/>(fsoubelet, sixP-NaraKa)<br/>DEAD / historical only"] -.->|"used to mirror"| WE

    classDef truth fill:#1b5e20,stroke:#0d3311,color:#fff;
    classDef dead fill:#7f1d1d,stroke:#450a0a,color:#fff;
    classDef warn fill:#7c5a00,stroke:#3d2c00,color:#fff;
    class WE truth;
    class DEAD dead;
    class A4W,LM warn;
```

> **Read the arrows literally:** none of these hold any data the backend doesn't. They exist to make the backend *pleasant* — bulk files, caching, clean clients, ID maps. When one breaks, the fix is almost always "go one hop upstream to [doc 01](01-worldsedge-relic-link.md)."

---

## aoestats.io — weekly Parquet dumps (the bulk-analysis workhorse)

- **What:** A public analytical dataset of AoE2 DE ranked matches. It polls the World's Edge community endpoints, stores everything, and publishes **weekly bulk dumps** you download and query offline.
- **Site / docs:** <https://aoestats.io> · API info: <https://aoestats.io/api-info/> · FAQ: <https://aoestats.io/faq/>
- **Freshness:** Site aggregates refresh **daily**; the downloadable **dumps are generated weekly, every Sunday evening**, covering the prior week (~236k matches / ~825k player-rows per week).
- **When to use it:** Meta analysis, civ win-rates, map trends, ML datasets, anything where you want **millions of rows offline** instead of politely paginating the live backend. This is the *right* tool for bulk — do **not** scrape the backend for history you can download here.

### List the available dumps

```bash
curl -s "https://aoestats.io/api/db_dumps" | jq '.db_dumps[0]'
```

Returns one entry per week:

```json
{
  "start_date": "2025-06-01",
  "end_date": "2025-06-07",
  "num_matches": 236660,
  "num_players": 825110,
  "matches_url": "/media/db_dumps/date_range%3D2025-06-01_2025-06-07/matches.parquet",
  "players_url": "/media/db_dumps/date_range%3D2025-06-01_2025-06-07/players.parquet",
  "match_checksum": "f47ed2c235654a433d60d1fb46a6ad0e",
  "player_checksum": "2e21c1827b759422ba8fe3944bb288f7"
}
```

Two files per week, at:

```
https://aoestats.io/media/db_dumps/date_range%3D{START}_{END}/matches.parquet
https://aoestats.io/media/db_dumps/date_range%3D{START}_{END}/players.parquet
```

### Schema highlights

**`matches.parquet`** (one row per match):

| Column | Meaning |
|---|---|
| `game_id` | match id |
| `map` | map name |
| `started_timestamp` | UTC start |
| `duration` | match length |
| `avg_elo`, `team_0_elo`, `team_1_elo` | rating context |
| `num_players` | player count |
| `leaderboard`, `raw_match_type`, `game_type` | ladder / mode (e.g. `random_map`, `empire_wars`) |
| `game_speed`, `starting_age` | game settings |
| `mirror` (bool) | mirror matchup |
| `patch` | game patch |
| `replay_enhanced` (bool) | **were rec-derived fields folded in? (see below)** |

**`players.parquet`** (one row per player per match):

| Column | Meaning |
|---|---|
| `game_id` | join key back to `matches` |
| `profile_id` | Relic profile id ([doc 06](06-ids-reference.md)) |
| `team`, `civ` | side + civ id ([doc 06](06-ids-reference.md)) |
| `winner` (bool) | outcome |
| `old_rating`, `new_rating`, `match_rating_diff` | ELO movement |
| `feudal_age_uptime`, `castle_age_uptime`, `imperial_age_uptime` | **only when `replay_enhanced=true`** |
| `opening` | inferred strategy — **`replay_enhanced` only** |
| `replay_summary_raw` | JSON blob of detailed replay metrics — **`replay_enhanced` only** |

> 🔗 **The `replay_enhanced` bridge:** for a *subset* of matches, aoestats downloads and parses the actual `.aoe2record` and folds age-up timings / opening / a summary blob into the player rows. This is the one place a Layer-1 aggregator crosses into Layer-2 rec data (see [doc 03](03-replays-and-ingame-data.md)). Most rows do **not** have these fields — always null-check.
>
> ⚠️ **Data hygiene:** dirty rows exist (e.g. odd player counts). Clean before you trust aggregates.

### Kaggle mirrors

If you'd rather grab it from Kaggle:

- `jerkeeler/age-of-empires-ii-de-match-data`
- `tonypolik/aoestats-matches`

Example consumer pipeline: [`JonathanEnright/aoe_project`](https://github.com/JonathanEnright/aoe_project) (and its `_azure` fork).

---

## aoe2companion — the cached Relic proxy (~1–2h lag)

- **What:** The AoE II Companion app (by **denniske**) exposes a small **public, cached proxy over the World's Edge backend**. You get clean JSON without touching Relic yourself.
- **Repo:** <https://github.com/denniske/aoe2companion> · **Site:** <https://www.aoe2companion.com>
- **Public API base:** `https://data.aoe2companion.com/api/nightbot/` — with **`rank`** and **`match`** endpoints (built for Nightbot / Twitch bots, but usable by anything).
- **Freshness:** cached — data is typically **~1–2 hours old**. Great for "what's this streamer's rank / last game," not for second-accurate liveness.

```bash
# A player's ladder rank (leaderboard IDs — see doc 06)
curl -s "https://data.aoe2companion.com/api/nightbot/rank?leaderboard=3&search=Hera"

# A player's most recent match
curl -s "https://data.aoe2companion.com/api/nightbot/match?leaderboard=3&search=Hera"
```

`leaderboard` accepts the standard IDs (`0`=Unranked, `1`=1v1 DM, `2`=Team DM, `3`=1v1 RM, `4`=Team RM, `13`=1v1 Empire Wars, `14`=Team Empire Wars — full list in [doc 06](06-ids-reference.md)); it also takes `search` and `flag`.

- **When to use it:** You want a **cached, human-readable per-player answer** and don't want to run your own ingest/cache. It absorbs the caching burden for you — which is exactly the etiquette the community expects (see [doc 01](01-worldsedge-relic-link.md#7-rate-limits--etiquette)). If you need real-time or bulk, this isn't it: bulk → aoestats, live-ish → poll the backend yourself with caching.

---

## aoe4world — ⚠️ Age of Empires **IV** only (but the etiquette is the template)

- **What / crucial caveat:** `aoe4world.com` is a stats site **for Age of Empires IV, not AoE2.** Its API (`https://aoe4world.com/api/v0`, endpoints `/games`, `/players/:id`, `/players/:id/games`, `/leaderboards/:board`) has **no AoE2 support.** Do not point AoE2 tooling at it.
- **Why it's on this page anyway:** its **published API rules are the clearest written statement of community etiquette**, and every well-behaved AoE2 client copies them. Treat this as the norms doc for the whole ecosystem.
- **API rules:** <https://aoe4world.com/api>

The rules, paraphrased (apply these to the AoE2 backend too):

- **Make responsible use — no bulk crawling / no "extract all data."** (For bulk AoE2 data, that's what aoestats dumps are for.)
- **Cache locally** and fetch **incrementally** with `since=` / `updated_since=` rather than re-pulling everything.
  - e.g. `order=started_at&since=` (≤ ~2h back) or `order=updated_at&updated_since=` (last fetch minus ~1 min).
- **Send a descriptive, identifying custom `User-Agent`** (app name + contact). **Never spoof** a browser or the game client.
- **Don't bulk-scrape expensive derived data** (like match summaries); ask on Discord for special datasets.

> 🔗 These are the same rules distilled in [doc 01 → etiquette](01-worldsedge-relic-link.md#7-rate-limits--etiquette). If you internalize one thing from this page: **ingest once, serve from your own store, identify yourself, stay well under the rate ceiling.**

---

## ryantaylor/relic_link — the cleanest client-library reference (Ruby)

- **What:** A well-structured Ruby client (MIT, actively maintained) for the Relic Link surface. It's the **cleanest reference for the *shape* of the API** — method names, parameter names, response handling.
- **Repo:** <https://github.com/ryantaylor/relic_link>
- **Method shapes** map directly onto the backend endpoints in [doc 01](01-worldsedge-relic-link.md):
  - `available_leaderboards` → `getAvailableLeaderboards`
  - `leaderboard(leaderboard_id:)` → `getLeaderBoard2`
  - `recent_match_history(profile_ids:)` → `getRecentMatchHistory`
  - `recent_match_history_by_profile_id` → `getRecentMatchHistoryByProfileId`
  - `personal_stats(profile_ids:)` → `getPersonalStat`
- **⚠️ Caveat:** the published gem currently targets **Company of Heroes 3**, not AoE2 — *"does not support Age of Empires 2"* (PRs welcome). But the Relic surface is shared, so the method shapes **map 1:1 to the `title=age2` endpoints**. Use it as a **structural template** (what to call, what params, what comes back), then swap in `title=age2` — don't expect it to Just Work for AoE2 out of the box.
- **When to use it:** you're writing your own client in any language and want a battle-tested reference for how the calls and responses are organized.

---

## librematch — the community effort to build a *stable* open API

- **What:** The organized, community-driven attempt to build a **stable, open, documented API** for match/leaderboard/tournament data on top of the World's Edge backend — effectively the intended successor to aoe2.net's role.
- **Org / wiki:** <https://github.com/librematch> · <https://wiki.librematch.org> · <https://librematch.org>
- **Architecture:** **Collector** (polls + diffs + parses + converts backend data) → **Backend** (the public API) → **Database** (schema/migrations) → **[steam_auth](https://github.com/librematch/librematch-steam_auth)** (a Steam authentication proxy for the auth-gated session/write endpoints — reusable regardless of language).
- **Best reverse-engineering reference:** it **ships an OpenAPI spec** for the `/game` and `/community` endpoint groups, and its wiki documents the community-known endpoints and the **~50 req/s** rate ceiling. Even if you never consume its API, the wiki + OpenAPI spec are the best written map of the backend (see [doc 01](01-worldsedge-relic-link.md)).
- **⚠️ Status:** **not yet production-stable.** Development is partially stalled (activity mid-2024 → early-2025, some repos dormant), low adoption, self-described as early-stage. That's exactly why aoestats and aoe2companion each still roll their own polling. **Treat librematch as aspirational + the best reference, not a dependency you can build on today.**

---

## luskaner/ageLANServer — the host-migration reference

- **What:** A LAN-server project whose docs are the **canonical record of how the backend host has moved** over time. If a URL in another guide "stopped working," this tells you what it became.
- **Repo:** <https://github.com/luskaner/ageLANServer> · README: <https://github.com/luskaner/ageLANServer/blob/main/server/README.md>
- **The AoE2 host timeline it documents:**

| Era | Host |
|---|---|
| Legacy (pre–late 2023) | `aoe-api.reliclink.com` |
| Late 2023 → early 2025 | `aoe-api.worldsedgelink.com` |
| Post–~April 2025 (newest client builds) | `pb-live-release{N}-api.worldsedgelink.com` (N increments per release) |

> 🔗 The `reliclink.com` → `worldsedgelink.com` rename is the direct fingerprint of the **Relic → World's Edge** migration (the legacy host's TLS cert is now issued for `*.worldsedgelink.com`). Full detail and current recommendation — use `aoe-api.worldsedgelink.com`, keep `reliclink.com` as a fallback — is in [doc 01](01-worldsedge-relic-link.md).
- **When to use it:** debugging "why did my host stop responding," or picking which host to target this year.

---

## simonsan gist — static civ / map ID maps

- **What:** A gist of the **static ID → name lookups** (`civs_aoe2.json`, `maps_aoe2.json`) you need to make the numeric `civilization_id` / `mapname` fields in backend responses human-readable.
- **Gist:** <https://gist.github.com/simonsan/a3ee0d14531c09184e093ac4675bac38>
- **Note:** this is **data only**, not endpoint docs. It complements — but does not replace — enumerating IDs live via `getAvailableLeaderboards` (World's Edge adds civs/leaderboards over time, so live enumeration is authoritative).
- 🔗 See the [IDs reference](06-ids-reference.md) for the consolidated leaderboard / civ / map / matchtype tables and how they fit together.

---

## ❌ aoe2.net + its old wrappers — DEAD / historical only

**Do not build on any of these. They no longer work.** Listed so you recognize and avoid them in old tutorials and Stack Overflow answers.

| Thing | Status |
|---|---|
| **aoe2.net API** (`aoe2.net`) | ❌ **Sunset / dead.** The match-history, player-stat, and leaderboard endpoints no longer function. The site loads a shell with no working API. It was the canonical community API for years; when the upstream Relic API changed (~2022) it broke and was never revived. |
| **`sixP-NaraKa/aoe2net-api-wrapper`** (Python) | ❌ Historical. Its own README states *"the aoe2.net website has been sunset and therefore this wrapper does not work anymore."* |
| **`fsoubelet/AoE2NetAPIWrapper`** (Python) | ❌ Historical. Wraps the dead aoe2.net API. |

**aoe2.net is the ecosystem's cautionary tale:** a single point of failure over the raw internal backend is fragile. The lesson every current tool learned — cache/mirror everything, isolate the fetch layer, expect breakage on patches — is baked into [doc 01's etiquette](01-worldsedge-relic-link.md#7-rate-limits--etiquette). If a guide tells you to call `aoe2.net/api/...`, it's out of date; migrate to the World's Edge backend or one of the live aggregators above.

---

## Quick chooser

| I want… | Use | Freshness |
|---|---|---|
| Millions of matches, offline, for analysis | **aoestats.io** dumps (`/api/db_dumps`) | weekly |
| A cached per-player rank / last match, no infra | **aoe2companion** Nightbot API | ~1–2h |
| To model my own client after a clean example | **ryantaylor/relic_link** (Ruby) | n/a (code) |
| The rules for behaving well | **aoe4world** API page (AoE4 only) | n/a (docs) |
| Civ / map / leaderboard IDs | **simonsan gist** + [doc 06](06-ids-reference.md) | static |
| To know which host to call | **luskaner/ageLANServer** + [doc 01](01-worldsedge-relic-link.md) | n/a (docs) |
| A future stable open API (not yet) | **librematch** | n/a (WIP) |
| aoe2.net anything | ❌ nothing — it's dead | — |

---

**Next:** [← 03 · Replays & in-game data](03-replays-and-ingame-data.md) · [05 · Official & legal →](05-official-and-legal.md) · [The source of truth (doc 01) →](01-worldsedge-relic-link.md) · [IDs reference (doc 06) →](06-ids-reference.md)
