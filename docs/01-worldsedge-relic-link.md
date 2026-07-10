# The World's Edge / Relic Link Community API

> ⚠️ **UNOFFICIAL & UNDOCUMENTED.** This is the Age of Empires II: DE game client's own online backend, reverse-engineered by the community. It is **not** an official, supported, or documented API. Hosts, paths, params, and payloads can change or break **without notice** (they already have — see the [migration history](#3-host-list--migration-history)). Build defensively.

This is **the single most important API in the AoE2:DE ecosystem.** Almost every stats site (aoe2insights, aoe2companion, the dead aoe2.net, the official leaderboard page itself) is, underneath, a thin client over this same backend. If you are building anything that needs "who played whom, with what civ, on what map, and what happened to their rating," this is the source.

**On this page:** [what it is](#1-what-it-is) · [the two data layers](#2-what-it-can-and-cannot-tell-you-the-two-layers) · [hosts & migration](#3-host-list--migration-history) · [endpoints](#4-endpoint-reference) · [query params](#5-query-parameters) · [auth](#6-authentication-none) · [rate limits & etiquette](#7-rate-limits--etiquette) · [resolving identity](#8-resolving-a-player-steamid64--alias--profile_id) · [`getRecentMatchHistory` schema](#9-getrecentmatchhistory-response-schema) · [copy-paste examples](#10-copy-pasteable-example-requests) · [verified vs inferred](#verified-vs-inferred)

Related docs: [live lobbies](02-live-lobbies.md) · [replays & in-game data](03-replays-and-ingame-data.md) · [aggregators & libraries](04-aggregators-and-libraries.md) · [official & legal](05-official-and-legal.md) · [IDs reference](06-ids-reference.md) · [build your own](07-build-your-own.md).

---

## 1. What it is

This backend is the online-services API that the AoE2:DE game client itself talks to for leaderboards, personal stats, match history, and the multiplayer lobby list. It is a **Relic** service (Relic Entertainment built the multiplayer backend shared across their catalog — Company of Heroes, Dawn of War, and the Age of Empires: Definitive Edition titles). Ownership moved to **World's Edge** (Microsoft's internal AoE studio), which is why the hosts migrated from `reliclink.com` to `worldsedgelink.com` — with a smoking gun in the TLS certificate (see below).

Because the backend is **shared across every Relic game**, the endpoint shapes are identical across titles; only the host prefix and the `title` parameter change. This is genuinely useful: CoH2/CoH3/DoW community projects document the *same* endpoints, and their docs map 1:1 onto AoE2 by swapping in `title=age2`. The cleanest reference implementations are the Ruby wrapper [`ryantaylor/relic_link`](https://github.com/ryantaylor/relic_link) and the TypeScript [`cohstats/coh3-stats`](https://github.com/cohstats/coh3-stats) — both are CoH-focused but describe this exact surface. See [aggregators & libraries](04-aggregators-and-libraries.md).

**Verified live on 2026-07-10:** a plain unauthenticated `GET` to `getAvailableLeaderboards?title=age2` on the current host returned valid JSON with `result.code = 0` (`"SUCCESS"`), ~16 leaderboards and 61 civilizations. No key, no token, no header.

---

## 2. What it can (and cannot) tell you: the two layers

A central mental model for this whole ecosystem: there are **two data layers**, and this API is only the first one.

```mermaid
flowchart TD
  subgraph L1["LAYER 1 — Metadata (this API)"]
    direction TB
    A["World's Edge HTTP API<br/>who / civ / map / rating / win-loss / lobbies"]
    A --> A1["Poll-based & lagged"]
    A --> A2["Only COMPLETED matches"]
    A --> A3["No push stream, ever"]
  end
  subgraph L2["LAYER 2 — In-game detail (NOT this API)"]
    direction TB
    B["Recorded-game files<br/>.aoe2record / .mgz"]
    B --> B1["Build orders, APM, age-up timings, chat"]
    B --> B2["Post-hoc: parse the command stream"]
  end
  L1 -. "does NOT contain in-game detail" .-> L2
```

- **Layer 1 (this page):** metadata — players, civs, maps, ratings, win/loss, leaderboards, and the open-lobby list. It is **poll-based and lagged**, and it is **never** a push/streaming feed.
- **Layer 2:** everything that happens *inside* a game — build orders, unit production, APM, chat, age-up timings — lives only in the recorded-game files and must be parsed post-hoc. See [replays & in-game data](03-replays-and-ingame-data.md).

There is **no official real-time push feed anywhere** in this ecosystem. "Live" is always either the [lobby feed](02-live-lobbies.md) (games that are *forming*) or [replaying a growing recording through the engine](03-replays-and-ingame-data.md) (CaptureAge-style).

---

## 3. Host list & migration history

All hosts share the same path structure: `https://<host>/community/leaderboard/<endpoint>` (plus `/community/advertisement/...` for [lobbies](02-live-lobbies.md)).

| Host | Status | Notes |
|---|---|---|
| `https://aoe-api.reliclink.com` | **Legacy — still responds** | The host every old example uses. See the TLS note below. |
| `https://aoe-api.worldsedgelink.com` | **Current — use this** | Primary host in this repo's examples. Verified live 2026-07-10. |
| `https://pb-live-release{N}-api.worldsedgelink.com` | **Newest client builds** | `{N}` increments per game release (~April 2025+). What the shipping client actually calls. |

**The TLS-cert evidence (the migration smoking gun):** the legacy host `aoe-api.reliclink.com` still answers, but its TLS certificate is now issued for **`*.worldsedgelink.com` / `worldsedgelink.com`** — not for `reliclink.com`. A strict HTTPS client rejects it with:

```
Host: aoe-api.reliclink.com is not in the cert's altnames: DNS:*.worldsedgelink.com
```

That is direct, verifiable proof that `aoe-api.reliclink.com` is now just an alias fronting the World's Edge backend — the Relic → World's Edge migration made visible in the certificate chain.

```mermaid
flowchart LR
  A["aoe-api.reliclink.com<br/>(Relic era, legacy)"] -->|"late 2023"| B["aoe-api.worldsedgelink.com<br/>(World's Edge, current)"]
  B -->|"~April 2025+"| C["pb-live-release1-api...<br/>pb-live-release2-api...<br/>pb-live-release3-api...<br/>(per-release, client uses these)"]
  A -. "still responds; TLS cert now *.worldsedgelink.com" .-> B
```

The host migration is documented by [`luskaner/ageLANServer`](https://github.com/luskaner/ageLANServer) (a LAN-play proxy that has to track these hosts). **Practical rule:** use `aoe-api.worldsedgelink.com` today, keep `aoe-api.reliclink.com` as a fallback, and isolate the base URL behind a single config value so a future host bump is a one-line change.

**Title selector** (the game the request targets, required on almost every call):

| `title` | Game |
|---|---|
| `age2` | **Age of Empires II: DE** ← this repo |
| `age1` | Age of Empires: DE |
| `ror` | Return of Rome |
| `age3` | Age of Empires III: DE |
| `age4` | Age of Empires IV |

---

## 4. Endpoint reference

All paths below are under `.../community/leaderboard/`. Endpoint names are **case-insensitive** in practice — the shipping client uses lowercase (`getpersonalstat`, `getleaderboard2`), community examples often use camelCase; both resolve.

| Endpoint | What it returns |
|---|---|
| `getAvailableLeaderboards` | Enumerates every ladder for the title, plus the `matchtype` / `statgroup` / civ / map mappings. **Call this first** to discover valid `leaderboard_id` values (World's Edge adds ids over time). |
| `getLeaderBoard2` | Ranked player rows for one ladder (top-N, paginated). See [query params](#getleaderboard2-specific). |
| `getPersonalStat` | A player's stats across **every** ladder (ratings, rank, wins/losses, streak). The cleanest way to resolve identity → `profile_id`. |
| `getRecentMatchHistory` | Recent **completed** matches for one or more players, by `profile_ids` / `aliases` / `profile_names`. See [response schema](#9-getrecentmatchhistory-response-schema). |
| `getRecentMatchHistoryByProfileId` | Same as above, single `profile_id`. |
| `getMatchHistory` | Larger / paginated match-history window. |

**Adjacent surface** (same host, different path family): `/community/advertisement/findAdvertisements` returns open/forming multiplayer lobbies — the closest thing to "live." That endpoint has its own page: **[live lobbies](02-live-lobbies.md)**.

---

## 5. Query parameters

### Common to (nearly) every call

| Param | Example | Notes |
|---|---|---|
| `title` | `title=age2` | **Required.** Game selector (see [title table](#3-host-list--migration-history)). |
| `profile_ids` | `profile_ids=[6174996]` | JSON array of **Relic integer IDs**. Multiple: `[199325,196240]`. Cap ~10 ids per `getPersonalStat` call — chunk larger batches. |
| `profile_names` | `profile_names=["/steam/76561198029454731"]` | JSON array of **Steam-formatted identities** — a SteamID64 wrapped as `/steam/<id64>`. This is how you query by Steam id. |
| `aliases` | `aliases=["Hera"]` | JSON array of **exact, case-sensitive in-game display names**. |

> **⚠️ One-identifier-per-request rule.** Use **only ONE** of `profile_ids`, `profile_names`, or `aliases` in a single request. Mixing them is undefined behavior on Relic's backend. (Documented in the `relic_link` Ruby wrapper.)

> **URL-encoding:** the `[`, `]`, and `"` in the array params are fine in most clients, but strict ones need them percent-encoded: `[` → `%5B`, `]` → `%5D`, `"` → `%22`. So `profile_ids=[6174996]` becomes `profile_ids=%5B6174996%5D`.

### `getLeaderBoard2`-specific

| Param | Example | Notes |
|---|---|---|
| `leaderboard_id` | `leaderboard_id=3` | Which ladder. See [IDs reference](06-ids-reference.md); **always verify against `getAvailableLeaderboards`.** |
| `sortBy` | `sortBy=1` | `1` = sort by ELO/rating, `0` = sort by wins. |
| `start` | `start=1` | Pagination offset (1-based in examples). |
| `count` | `count=100` | Rows per request. Server hard-caps at **~200**; many wrappers chunk at 100 and page via `start`. |
| `leaderboardRegion_id` | `leaderboardRegion_id=0` | Optional region filter. |

### `getRecentMatchHistory`-specific

| Param | Example | Notes |
|---|---|---|
| `matchtype_id` | `matchtype_id=8` | Optional. Filters recent matches to one game type. **Distinct namespace from `leaderboard_id`** — a match's `matchtype_id` is not the same numbering as a rating ladder's `leaderboard_id`. See [IDs reference](06-ids-reference.md). |

---

## 6. Authentication: NONE

All read endpoints — `getAvailableLeaderboards`, `getLeaderBoard2`, `getPersonalStat`, `getRecentMatchHistory[ByProfileId]`, `getMatchHistory`, and `findAdvertisements` — are **plain, unauthenticated HTTPS `GET`s**. No API key, no bearer token, no special header, no cookie. This is exactly why every community site can hit the backend directly from a server.

The only things that need credentials are **session/write** endpoints (presence, matchmaking POSTs), which require tokens obtainable only by intercepting the live game client's TLS. Those are irrelevant to stats and out of scope here. See [official & legal](05-official-and-legal.md) for the ToS reality of using an internal backend.

---

## 7. Rate limits & etiquette

There is no published limit. [LibreMatch](https://github.com/librematch) documents a **~50 req/s ceiling** on this backend — treat that as "do not exceed," **not** a target. Expect HTTP **429** when you hammer it.

Community norms (adopt all of these):

1. **Ingest once, serve from your own store.** Never proxy user page-loads straight through to the backend. Poll on a schedule, persist, serve users from your DB/cache.
2. **Stay single-digit req/s** for a background ingester — far under the ceiling.
3. **Poll incrementally, not full-table.** Keep a watermark; pull only recent/updated slices.
4. **Cache everything.** Leaderboards change slowly (minutes-to-hours TTL is fine); per-player match history can be cached for minutes.
5. **Exponential backoff on 429 / 5xx.**
6. **Send an identifying custom `User-Agent`** (your app name + a contact URL). **Never spoof** the game client or a browser — that is the fastest way to look adversarial.
7. **Isolate the fetch layer** so a host/schema change (which *will* happen on a patch) is a one-file fix and you can fail gracefully to cached data.

More detail and the aoe4world-derived etiquette template live in [build your own](07-build-your-own.md).

---

## 8. Resolving a player: SteamID64 / alias → `profile_id`

There is **no dedicated lookup endpoint.** You resolve identity as a *side effect* of a stat call: query with a `profile_names` (SteamID64) or `aliases` (display name) identifier, then read the Relic `profile_id` out of the `profiles[]` array in the response. From then on, use `profile_ids=[...]` for everything.

`getPersonalStat` is the cleanest resolver (it also hands you the player's ratings across every ladder in the same call), but `getRecentMatchHistory` works identically — both return a `profiles[]` array.

```mermaid
sequenceDiagram
    autonumber
    participant App as Your app
    participant WE as World's Edge API<br/>(aoe-api.worldsedgelink.com)

    Note over App,WE: Step 1 — resolve identity from a SteamID64
    App->>WE: GET /community/leaderboard/getPersonalStat<br/>?title=age2&profile_names=["/steam/76561198029454731"]
    WE-->>App: result.code=0, profiles[], statGroups[]
    Note over App: read profiles[0].profile_id  (e.g. 6174996)<br/>cache SteamID64 → profile_id

    Note over App,WE: Step 2 — fetch that player's recent matches by id
    App->>WE: GET /community/leaderboard/getRecentMatchHistory<br/>?title=age2&profile_ids=[6174996]
    WE-->>App: result.code=0, matchHistoryStats[], profiles[]
    Note over App: each match = one completed game<br/>join report rows → profiles[] for names/civs
```

The same flow works starting from an exact display name — swap step 1's identifier for `aliases=["Hera"]`. (Aliases are case-sensitive and must match exactly.)

---

## 9. `getRecentMatchHistory` response schema

Top level — three keys:

```jsonc
{
  "result": { "code": 0, "message": "SUCCESS" },
  "matchHistoryStats": [ /* one object per completed match */ ],
  "profiles":          [ /* one object per player referenced */ ]
}
```

> **Only COMPLETED matches appear.** A record shows up **only after** the match ends and results are reported — signaled by a populated `completiontime`. There is **no** in-progress / current-match / spectate endpoint here. To approximate "now playing," combine the [lobby feed](02-live-lobbies.md) with frequent polling of recent-match-history and infer a just-started game. (This is a hard limit of the API, not a gap in this doc.)

### `matchHistoryStats[]` — one completed match

| Field | Meaning |
|---|---|
| `id` | Match id. |
| `creator_profile_id` | Relic id of the player who created/hosted the match. |
| `mapname` | Internal map string, e.g. `"Kawasan.rms"`. Map string → friendly name via community id maps (see [IDs reference](06-ids-reference.md)). |
| `maxplayers` | Slot count. |
| `matchtype_id` | Game-type id (1v1 RM, TG RM, …). **Distinct** from `leaderboard_id`. |
| `description` | e.g. `"AUTOMATCH"` for matchmade games. |
| `startgametime` | **Unix epoch seconds.** |
| `completiontime` | **Unix epoch seconds.** Its presence ⇒ the match is finished. |
| `options`, `slotinfo` | Encoded match settings / slot layout blobs. |
| `observertotal` | Number of observers. |
| `matchhistoryreportresults[]` | Per-player result rows (see below). |
| `matchhistorymember[]` | Per-player rating/streak rows — **a sibling array, not nested** (see below). |

> ⚠️ **Two parallel per-player arrays.** `matchhistoryreportresults[]` and `matchhistorymember[]` are **both direct children of the match**, each with one row per player. Join them on `profile_id`. `matchhistorymember` is *not* nested inside a report result — a common (and easy) mistake.

### `matchHistoryStats[].matchhistoryreportresults[]` — one row per player

| Field | Meaning |
|---|---|
| `profile_id` | The player this row belongs to (join to `profiles[]`). |
| `resulttype` | **`1` = win, `0` = loss.** Verified: `resulttype === 1` ⟺ `newrating > oldrating`. |
| `teamid` | Team grouping within the match. |
| `civilization_id` | **Civilization id** (map to name via civ id maps — see [IDs reference](06-ids-reference.md)). **`0` is a valid civ** — never treat it as falsy. |
| `xpgained` | XP earned this match. |
| `counters` | JSON blob of in-match counters/stats. |
| `matchhistory_id`, `matchstartdate` | Internal match id / start date. |

### `matchHistoryStats[].matchhistorymember[]` — rating & streak (sibling array)

Join to the row above on `profile_id`.

| Field | Meaning |
|---|---|
| `profile_id` | Join key. |
| `statgroup_id` | The stat group (individual or team) this rating belongs to. |
| `civilization_id` | Civilization id (echoed here). |
| `teamid` | Team grouping. |
| `wins`, `losses` | Cumulative on that ladder at match time. |
| `streak` | Current streak. **Negative values are legitimate** (a losing streak). |
| `outcome` | Match outcome for this member (mirrors `resulttype`). |
| `oldrating`, `newrating` | Rating before/after. **Rating change = `newrating − oldrating`.** |

### `profiles[]` — one per referenced player

| Field | Meaning |
|---|---|
| `profile_id` | Relic integer id (the key you join everything on). |
| `name` | The `/steam/<steamID64>` string — **recover the SteamID64 here.** |
| `alias` | Display name. |
| `personal_statgroup_id` | The player's individual stat group. |
| `xp`, `level` | Account XP and level. |
| `leaderboardregion_id` | Region. |
| `country` | Country code. |

> **Field-name confidence: VERIFIED against a live `age2` payload on 2026-07-10.**
> An earlier revision of this page mapped these keys from the structurally-similar Company of Heroes schema and got two of them **wrong**. Corrected:
>
> | Wrong (CoH-derived) | Correct (`age2`, verified) |
> |---|---|
> | `race_id` | **`civilization_id`** |
> | `matchhistorymember` nested inside a report result | **`matchhistorymember[]` is a sibling array on the match**, joined on `profile_id` |
>
> If you built against the old names, your civ and rating fields were silently `null`. Re-verify anything you depend on by hitting the [example URLs below](#10-copy-pasteable-example-requests) — the API is open and needs no key.

---

## 10. Copy-pasteable example requests

Primary host is `aoe-api.worldsedgelink.com`; every URL also works on the legacy `aoe-api.reliclink.com` fallback. All are plain unauthenticated `GET`s.

**Recent matches by Relic profile_id** (the canonical example):

```
https://aoe-api.worldsedgelink.com/community/leaderboard/getRecentMatchHistory?title=age2&profile_ids=[6174996]
```

**Recent matches by profile_id, single-id endpoint:**

```
https://aoe-api.worldsedgelink.com/community/leaderboard/getRecentMatchHistoryByProfileId?title=age2&profile_id=6174996
```

**Recent matches filtered to one game type:**

```
https://aoe-api.worldsedgelink.com/community/leaderboard/getRecentMatchHistory?title=age2&matchtype_id=8&profile_ids=[6174996]
```

**Start from a SteamID64** — resolve identity + get full stats in one call, then read `profile_id` out of `profiles[]`:

```
https://aoe-api.worldsedgelink.com/community/leaderboard/getPersonalStat?title=age2&profile_names=["/steam/76561198029454731"]
```

**Start from an exact in-game name:**

```
https://aoe-api.worldsedgelink.com/community/leaderboard/getRecentMatchHistory?title=age2&aliases=["Hera"]
```

**Top 100 of the 1v1 Random Map ladder** (`leaderboard_id=3`, sorted by ELO):

```
https://aoe-api.worldsedgelink.com/community/leaderboard/getLeaderBoard2?title=age2&leaderboard_id=3&sortBy=1&start=1&count=100
```

**Enumerate all ladders & mappings** (run this first to discover valid ids):

```
https://aoe-api.worldsedgelink.com/community/leaderboard/getAvailableLeaderboards?title=age2
```

**Strict-client variant** (percent-encoded brackets/quotes), same request as the first example:

```
https://aoe-api.worldsedgelink.com/community/leaderboard/getRecentMatchHistory?title=age2&profile_ids=%5B6174996%5D
```

Ready-made scripts for these live in [`examples/`](../examples/README.md): [curl](../examples/curl/recent-matches.sh) · [Python](../examples/python/fetch_recent_matches.py) · [Node](../examples/node/fetchRecentMatches.mjs).

---

## Verified vs inferred

**Verified (confirmed against live `age2` responses and/or primary community sources):**
- Current host `aoe-api.worldsedgelink.com`; legacy `aoe-api.reliclink.com` still responds; newest client uses `pb-live-release{N}-api.worldsedgelink.com`.
- The legacy host's TLS cert is issued for `*.worldsedgelink.com` — direct evidence of the Relic → World's Edge migration.
- Path is always `/community/leaderboard/<endpoint>` (+ `/community/advertisement/...`); `title=age2` required.
- `getAvailableLeaderboards?title=age2` returns `result.code=0 "SUCCESS"`, ~16 leaderboards, 61 civs, no auth (checked 2026-07-10).
- No authentication on read endpoints; plain unauthenticated GET.
- One-identifier-per-request rule; `profile_names` uses `/steam/<id64>`; `aliases` are exact/case-sensitive.
- `getRecentMatchHistory` returns `{ result, matchHistoryStats[], profiles[] }`; **only completed matches** appear; `startgametime`/`completiontime` are Unix epoch seconds; `mapname` is an internal string like `"Kawasan.rms"`; `description` values like `"AUTOMATCH"`.
- No live/current-match/spectate endpoint exists on this API. Re-confirmed 2026-07-10: across 5,783 match rows from the top 60 ladder players, **zero** had an open `completiontime`, every `resulttype` was a decided win/loss, and no sampled match had a non-positive duration — so records only exist *after* a game ends. Separately, **0 of the top 200** ladder players appeared in `findAdvertisements` (it carries custom lobbies only, `matchtype_id 0`).
- ~50 req/s ceiling documented by LibreMatch.
- **Per-player field names, verified on a live payload 2026-07-10:** the civ key is `civilization_id` (**not** `race_id`); `matchhistorymember[]` is a **sibling array** on the match, joined on `profile_id` (**not** nested in `matchhistoryreportresults`); `resulttype === 1` ⟺ `newrating > oldrating`; `civilization_id` of `0` is a real civ; `streak` may be negative.

**Inferred (structurally mapped from the identical Relic sibling-title schema; not field-for-field re-verified on a live `age2` payload):**
- `sortBy` semantics (`1`=ELO / `0`=wins) and the `count` ~200 hard cap.
- The exact 429 behavior under load.

To settle any inferred item with certainty, fire the relevant [example URL](#10-copy-pasteable-example-requests) — the backend is open and needs no key.

### Sources
- [`ryantaylor/relic_link`](https://github.com/ryantaylor/relic_link) — cleanest Relic-surface method shapes (identifier rules, endpoint paths).
- [`cohstats/coh3-stats`](https://github.com/cohstats/coh3-stats) + [coh3stats.com/other/relic-api](https://coh3stats.com/other/relic-api) — base-URL pattern and response field names (shared schema).
- [`luskaner/ageLANServer`](https://github.com/luskaner/ageLANServer) — the `reliclink → worldsedgelink → pb-live-release{N}` host migration.
- [LibreMatch](https://github.com/librematch) / [wiki.librematch.org](https://wiki.librematch.org) — best open reverse-engineering reference; ships an OpenAPI spec; documents the ~50 req/s ceiling.
- [AgeOfNotes forum thread](https://ageofnotes.com/forums/topic/api-to-get-the-current-match/) — live `age2` `getRecentMatchHistory` URL; completed-only / no live-match.
- [simonsan civ/map id gist](https://gist.github.com/simonsan/a3ee0d14531c09184e093ac4675bac38) — `civs_aoe2.json` / `maps_aoe2.json` mappings.
