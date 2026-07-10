# 07 · Build Your Own API & App

> ⚠️ **Unofficial.** Everything here is built on **undocumented, reverse-engineered community APIs** — the Age of Empires II: DE game client's own online backend (World's Edge / "Relic Link"). There is no official public API, no support channel, and no stability contract. Hosts, params, and payload shapes **change and break without notice** (they've already changed 3+ times in ~2 years). Build defensively.

This is the page the whole repo exists for. You've read what the backend exposes ([01 · World's Edge / Relic Link](01-worldsedge-relic-link.md)), the live lobby feed ([02 · Live lobbies](02-live-lobbies.md)), and the legal/etiquette reality ([05 · Official & legal](05-official-and-legal.md)). Now let's turn that into **your own API and app** — the right way.

---

## The golden rule 🥇

**Ingest once. Serve from your own store. Never proxy user traffic straight to the backend.**

Every durable project in this ecosystem (aoestats.io, aoe2companion, aoe2insights) follows this. The failure mode — pointing your app's client requests directly at `aoe-api.worldsedgelink.com` — is bad for three reasons:

1. **It's abusive.** Every user page-load becomes a hit on an internal game backend you don't own. That's exactly the behavior that gets an already-tolerated-not-sanctioned API locked down. aoe2.net's 2022 death is the community's cautionary tale.
2. **It's fragile.** When the host migrates or the schema shifts (it will, on a patch), *every* user request breaks at once instead of one background job.
3. **It's slow and rate-limited.** LibreMatch documents a ~50 req/s ceiling. You cannot build a responsive app on a shared, laggy, uncached upstream.

The fix is a hard architectural boundary:

```mermaid
flowchart LR
  subgraph upstream["Upstream (not yours)"]
    WE["World's Edge backend<br/>aoe-api.worldsedgelink.com"]
  end
  subgraph yours["Your infrastructure"]
    ING["Ingestion worker<br/>(scheduled, polite)"]
    DB[("Your DB + cache")]
    API["Your API"]
  end
  CLIENT["Your users / app"]

  ING -->|"poll on a schedule"| WE
  ING -->|"upsert"| DB
  API -->|"read only"| DB
  CLIENT -->|"all user traffic"| API

  CLIENT -.->|"❌ NEVER"| WE
```

Users only ever talk to **your** API. Your API only ever reads **your** DB. Only the background ingester touches the backend — on a schedule, at single-digit req/s, with an honest [User-Agent](#etiquette-hard-rules) and backoff.

---

## Architecture at a glance

```mermaid
flowchart TD
  WE["World's Edge backend<br/>/community/leaderboard/*<br/>/community/advertisement/*"]

  subgraph ingest["Ingestion layer (scheduled)"]
    RES["Resolver<br/>steam/alias → profile_id"]
    RMH["Poll getRecentMatchHistory<br/>(per tracked profile)"]
    LB["Poll getLeaderBoard2<br/>(per ladder, paged)"]
    ADV["Poll findAdvertisements<br/>(live lobbies)"]
    REC["Optional: fetch + parse<br/>.aoe2record (Layer 2)"]
  end

  subgraph store["Your store"]
    DB[("Relational DB<br/>players · matches<br/>match_players · ratings_history · lobbies")]
    KV[("Cache / KV<br/>hot reads, watermarks")]
  end

  subgraph serve["Your API"]
    APIV["REST / JSON<br/>players · matches · leaderboards · lobbies · live"]
    DETECT["Change-detection<br/>+ push dispatcher"]
  end

  IOS["iOS app"]
  APNS["APNs"]

  WE --> RES --> RMH
  WE --> LB
  WE --> ADV
  RMH --> DB
  LB --> DB
  LB --> KV
  ADV --> DB
  REC --> DB
  RMH --> DETECT
  DB --> APIV
  KV --> APIV
  APIV --> IOS
  DETECT --> APNS --> IOS
```

Two data layers feed this (see [03 · Replays & in-game data](03-replays-and-ingame-data.md)):

- **Layer 1 — metadata** (who/civ/map/rating/win-loss, leaderboards, lobbies): the World's Edge HTTP API. **Poll-based and lagged. Never a push stream.**
- **Layer 2 — in-game detail** (build orders, unit production, APM, chat, age-up timings): parse recorded-game files (`.aoe2record`). **Post-hoc.** A rec stores the *initial state + command stream*, not tick-by-tick state — curves must be reconstructed.

There is **no** official real-time push feed anywhere. "Live" is always poll-and-infer or parse-a-growing-rec.

---

## The ingestion worker

One background process (or a set of scheduled jobs) that owns *all* backend contact. Design it around a **tracked set** of profiles plus the ladders you care about, and drive every poll with a **watermark** so you only pull the new slice.

### 1. Resolve identity → `profile_id`

There is no dedicated lookup endpoint. Resolve once, then cache the mapping forever (it's stable). Call `getPersonalStat` with the identifier the user gave you and read `profile_id` out of the `profiles[]` array:

```bash
# By SteamID64:
GET https://aoe-api.worldsedgelink.com/community/leaderboard/getPersonalStat?title=age2&profile_names=%5B%22/steam/76561198029454731%22%5D

# By exact in-game name (case-sensitive):
GET https://aoe-api.worldsedgelink.com/community/leaderboard/getPersonalStat?title=age2&aliases=%5B%22Hera%22%5D
```

> **One identifier type per request.** Use `profile_ids` **or** `profile_names` **or** `aliases` — never mix them (undefined behavior on the backend). Cap ~10 ids per call. See [01 · World's Edge / Relic Link](01-worldsedge-relic-link.md) for the full param table and the `reliclink.com` fallback host.

### 2. Poll recent matches incrementally (per tracked profile)

```
GET https://aoe-api.worldsedgelink.com/community/leaderboard/getRecentMatchHistory?title=age2&profile_ids=%5B6174996%5D
```

The response has `matchHistoryStats[]` (one per completed match) and `profiles[]` (identities). **Only completed matches appear** — each carries a `completiontime` (Unix epoch seconds). There is no "current match" endpoint.

**Watermark logic:** store the max `completiontime` (or match `id`) you've already ingested per profile. On each poll, walk `matchHistoryStats[]` and **stop at the first match you've seen**. New matches → upsert. If nothing is new, you're done — cheap.

Key fields to extract per match (see [01](01-worldsedge-relic-link.md) for the full schema):

| From | Field | Meaning |
|---|---|---|
| `matchHistoryStats[]` | `id`, `mapname`, `matchtype_id`, `maxplayers`, `description` | match identity + type (`mapname` e.g. `"Kawasan.rms"`) |
| `matchHistoryStats[]` | `startgametime`, `completiontime` | epoch seconds; both set ⇒ finished |
| `matchHistoryStats[].matchhistoryreportresults[]` | `profile_id`, `resulttype` (1=win, 0=loss), `teamid`, `civilization_id` (civ) | per-player result |
| `matchHistoryStats[].matchhistorymember[]` | `profile_id`, `oldrating`, `newrating`, `wins`, `losses`, `streak` | **sibling array** — join on `profile_id`; rating change = `newrating − oldrating` |
| `profiles[]` | `profile_id`, `name` (`/steam/<id64>`), `alias`, `country`, `level` | recover SteamID64 from `name` |

> ⚠️ Two gotchas that will silently give you `null`s: the civ key is **`civilization_id`**, not `race_id`; and **`matchhistorymember[]` is a sibling array on the match**, not an object nested inside a report result. Also, **civ id `0` is a valid civilization** — join with nullish (`??`), never truthiness (`||`).

Map `civilization_id` → civ name and `mapname` → readable map via the id tables in [06 · IDs reference](06-ids-reference.md).

### 3. Poll leaderboards (per ladder, paged)

```
GET https://aoe-api.worldsedgelink.com/community/leaderboard/getLeaderBoard2?title=age2&leaderboard_id=3&sortBy=1&start=1&count=200
```

`count` is server-capped around 200; page with `start`. `sortBy=1` sorts by elo, `0` by wins. Ladders change slowly — poll top-N every few minutes to hours, cache aggressively. Always confirm ids against `getAvailableLeaderboards?title=age2` since World's Edge adds them (`leaderboard_id` 3 = 1v1 RM, 4 = Team RM, 13/14 = Empire Wars, etc. — full list in [06](06-ids-reference.md)).

Every rating you observe (from matches *or* leaderboard rows) is a point in time → append to `ratings_history` so you can draw rating curves your users can't get anywhere else.

### 4. Poll live lobbies (optional live layer)

```
GET https://aoe-api.worldsedgelink.com/community/advertisement/findAdvertisements?title=age2
```

Open/forming multiplayer games — the closest thing to "live." Enrich each slot's `profile_id` with the elo you already stored, and you've reproduced the aoe2insights lobby browser. Full treatment in [02 · Live lobbies](02-live-lobbies.md).

### 5. Optional: pull the replay (Layer 2 depth)

When a match completes and the `.aoe2record` is available, download and parse it for age-up timings, opening, build order, and APM. Use `aoc-mgz` (Python) or `aoe2rec` (Rust) — see [03 · Replays & in-game data](03-replays-and-ingame-data.md). This is post-hoc and heavier; make it a separate, lower-priority job.

### Ingestion loop, in pseudocode

```python
UA = "MyAoE2App/1.0 (+https://myapp.example/contact)"  # honest, identifying

def tick():
    for pid in tracked_profiles():          # your curated set
        wm = get_watermark(pid)             # last completiontime seen
        resp = get_json(
            "https://aoe-api.worldsedgelink.com/community/leaderboard/"
            "getRecentMatchHistory",
            params={"title": "age2", "profile_ids": f"[{pid}]"},
            headers={"User-Agent": UA},
        )
        new = []
        for m in sorted(resp["matchHistoryStats"],
                        key=lambda x: x["completiontime"], reverse=True):
            if m["completiontime"] <= wm:
                break                        # caught up — stop early
            new.append(m)

        for m in reversed(new):              # oldest → newest
            upsert_match(m, resp["profiles"])
            append_ratings_history(m)
            enqueue_change_detection(pid, m) # fan out to push (see below)

        if new:
            set_watermark(pid, max(m["completiontime"] for m in new))

    # Backoff on 429 / 5xx; jittered sleep; stay single-digit req/s overall.
```

> Keep the fetch layer in **one module** so a host/schema change is a one-file fix. Fall back to cached data on upstream failure — never surface a 5xx from the backend to your users.

---

## Suggested DB schema

Normalized core. Portable across SQLite/D1 and Postgres/Neon.

```sql
-- Players (identity is stable; resolve once)
CREATE TABLE players (
  profile_id      INTEGER PRIMARY KEY,       -- Relic integer id
  steam_id64      TEXT,                       -- recovered from profiles[].name
  alias           TEXT,                       -- display name (can change)
  country         TEXT,
  level           INTEGER,
  tracked         BOOLEAN DEFAULT FALSE,      -- in your poll set?
  last_polled_at  INTEGER,                    -- watermark helper (epoch s)
  updated_at      INTEGER
);

-- Matches (one row per completed game)
CREATE TABLE matches (
  match_id        INTEGER PRIMARY KEY,        -- matchHistoryStats[].id
  mapname         TEXT,                       -- "Kawasan.rms"
  matchtype_id    INTEGER,                    -- game type (distinct from leaderboard_id)
  leaderboard_id  INTEGER,                    -- rating ladder, if derivable
  max_players     INTEGER,
  description     TEXT,                       -- "AUTOMATCH" etc.
  start_time      INTEGER,                    -- startgametime (epoch s)
  completion_time INTEGER,                    -- completiontime (epoch s); NOT NULL ⇒ finished
  ingested_at     INTEGER
);

-- Per-player result within a match
CREATE TABLE match_players (
  match_id        INTEGER REFERENCES matches(match_id),
  profile_id      INTEGER REFERENCES players(profile_id),
  team_id         INTEGER,
  civilization_id INTEGER,                    -- civ id (0 is valid!) → 06-ids-reference
  result          INTEGER,                    -- 1 win, 0 loss (resulttype)
  old_rating      INTEGER,
  new_rating      INTEGER,
  rating_change   INTEGER,                    -- new_rating - old_rating
  streak          INTEGER,
  PRIMARY KEY (match_id, profile_id)
);

-- Rating over time (append-only; drives rating curves)
CREATE TABLE ratings_history (
  profile_id      INTEGER REFERENCES players(profile_id),
  leaderboard_id  INTEGER,
  rating          INTEGER,
  wins            INTEGER,
  losses          INTEGER,
  observed_at     INTEGER,                    -- epoch s
  source          TEXT,                       -- 'match' | 'leaderboard'
  PRIMARY KEY (profile_id, leaderboard_id, observed_at)
);

-- Live lobbies snapshot (from findAdvertisements)
CREATE TABLE lobbies (
  lobby_id        INTEGER PRIMARY KEY,
  name            TEXT,
  map_type        INTEGER,
  num_slots       INTEGER,
  has_password    BOOLEAN,
  server          TEXT,                       -- azure region, e.g. "westeurope"
  slots_json      TEXT,                       -- raw per-slot payload (enriched w/ your elo)
  first_seen_at   INTEGER,
  last_seen_at    INTEGER,                    -- prune stale rows
  open            BOOLEAN
);
```

Indexes worth adding: `matches(completion_time)`, `match_players(profile_id)`, `ratings_history(profile_id, leaderboard_id, observed_at)`, `lobbies(open, last_seen_at)`.

Store `civilization_id`/`matchtype_id`/`map_type` as raw ids and resolve names at read time — the id→name maps evolve, and you don't want to re-ingest to fix a label.

---

## The endpoints YOU expose

Your API is a clean, cached, read-optimized view over your store. Nothing here touches the backend live.

| Method & path | Returns |
|---|---|
| `GET /v1/players/:id` | player profile + current ratings across ladders |
| `GET /v1/players/:id/matches?limit=&before=` | that player's match history (paged, from your DB) |
| `GET /v1/players/:id/ratings?leaderboard=` | rating-over-time series for charts |
| `GET /v1/matches/:id` | one match with all `match_players` |
| `GET /v1/leaderboards/:leaderboard_id?start=&count=` | your cached top-N ranked rows |
| `GET /v1/lobbies` | current open lobbies (enriched with stored elo) |
| `GET /v1/live/:id` | best-effort "is this tracked player in a game right now?" — inferred, not authoritative |
| `POST /v1/track` | add a profile to your tracked set (kicks off resolve + first poll) |
| `POST /v1/devices` | register an APNs device token for push |

Design notes:

- **`/live/:id` is inferred.** Since there's no current-match endpoint, "now playing" = a very recent `startgametime` with no `completiontime` yet seen, and/or the player appearing in a lobby. Label it clearly as best-effort. See [02](02-live-lobbies.md).
- Version your API (`/v1/…`) so you can absorb upstream schema changes behind a stable contract.
- Cache hot reads (leaderboards, popular profiles) in KV with short TTLs. Your DB is the source of truth; KV is the shock absorber.
- Set your own sane rate limits and a descriptive `User-Agent` requirement for *your* consumers, mirroring the etiquette you follow upstream.

---

## Stack options

Both work. Pick by what you already run.

### Option A — Cloudflare, all-serverless

Great fit because the workload is "scheduled poll → cheap reads."

- **Cron Triggers** — fire the ingester on a schedule (e.g. every minute for tracked-player recent matches, every 15 min for leaderboards).
- **Queues** — fan out per-profile poll jobs and per-match replay-parse jobs; smooths bursts and gives retries/backoff for free.
- **D1** (SQLite) — the relational store; the schema above runs as-is.
- **KV** — watermarks, hot leaderboard/profile cache, device-token lookups.
- **Workers** — both the ingester (`scheduled` handler) and your public API (`fetch` handler).
- **R2** (optional) — stash downloaded `.aoe2record` files for Layer 2 parsing.

Wire APNs with a JWT (ES256, signed with your `.p8` key) straight from a Worker — no extra infra.

### Option B — small worker + Postgres

- A tiny long-running worker (Node/Python/Go) or a scheduled container/cron.
- **Postgres / Neon** for the store (Neon's branching is handy for schema changes; serverless scale-to-zero fits bursty polling).
- Any web framework for the API (FastAPI, Hono, Express…).
- A job runner (Celery/BullMQ/river) for the fan-out and replay parsing.

Either way the shape is identical: **scheduled ingester → DB (+cache) → your API**. Start with whichever you can ship fastest.

---

## iOS app

The app is a thin, delightful client over **your** API. **It never talks to the World's Edge backend** — not once. That keeps API keys/logic/etiquette server-side and means an upstream break is a server fix, not an App Store release.

### Why push has to be server-side

iOS can't hold a background socket open to poll for "did my tracked player just start a game?" The OS suspends your app. The only reliable way to alert a user when they're not in the app is **APNs remote push, triggered by your server** — which already knows the moment a new match lands (that's what the ingester's change-detection does).

So the division of labor is:

- **Server** owns: polling, change-detection, deciding *when* to notify, sending to APNs.
- **App** owns: registering its device token, rendering pushes, and reading `/v1/…` when opened.

### Change-detection → push

Your ingester already walks new matches per tracked profile. Hook change-detection into that same loop:

- **"Just finished a game"** — a new match with a fresh `completiontime` for a tracked profile → push the result (win/loss, civ, map, rating change). This is reliable and exact.
- **"Just started a game"** — best-effort: the player showed up in a lobby (`findAdvertisements`) or you infer a start from polling cadence. Label it as tentative; you can't confirm a ranked game is live until it completes. See [02 · Live lobbies](02-live-lobbies.md).

### Push-notification flow

```mermaid
sequenceDiagram
    autonumber
    participant WE as World's Edge backend
    participant W as Ingestion worker
    participant DB as Your DB
    participant API as Your API + push dispatcher
    participant APNs as APNs
    participant iOS as iOS device

    Note over W: scheduled tick (Cron / Queue)
    W->>WE: getRecentMatchHistory?title=age2&profile_ids=[...]
    WE-->>W: matchHistoryStats[] + profiles[]
    W->>W: compare vs watermark → find NEW completed match
    W->>DB: upsert match + match_players + ratings_history
    W->>API: change event (tracked player X finished match Y)
    API->>DB: look up device tokens for followers of X
    API->>API: build payload (win/loss, civ, map, Δrating)
    API->>APNs: POST /3/device/{token} (JWT ES256)
    APNs-->>iOS: deliver push
    iOS->>API: (on tap) GET /v1/matches/Y
    API->>DB: read match
    API-->>iOS: match detail JSON
```

Note the push carries a **compact payload** (enough for the banner) and the app fetches full detail from your API on tap — never from the backend.

---

## Phased build plan

Ship something at every phase; don't build the whole thing before it does anything.

1. **Spike** — one `curl` to `getRecentMatchHistory` for a known `profile_id`, confirm JSON + `result.code=0`. Prove identity resolution via `getPersonalStat`. (Copy-paste examples: [`examples/`](../examples/README.md).)
2. **Ingester + DB** — the scheduled worker, watermark logic, and the schema above. Track a handful of profiles + the main ladders. Verify upserts and that re-runs are cheap (stop-at-first-seen works).
3. **API v1** — expose `players`, `matches`, `leaderboards`, `ratings`. All reads from your DB. Add caching. Your app now has a backend.
4. **Live layer** — add `findAdvertisements` polling + `lobbies` table + `/v1/lobbies` and best-effort `/v1/live/:id`.
5. **iOS MVP** — SwiftUI client over your API: search a player, view profile, match history, rating chart, live lobbies. Read-only, no push yet.
6. **Push** — device registration (`POST /v1/devices`), change-detection in the ingester, APNs dispatch. "Your tracked player just finished a game" is the killer feature.
7. **Replay depth (Layer 2)** — fetch `.aoe2record`, parse with `aoc-mgz`/`aoe2rec`, fold age-up timings / opening / build order into match detail. The hardest, richest, and most differentiating layer — see [03](03-replays-and-ingame-data.md).

---

## Etiquette (hard rules)

Non-negotiable if you want the pipeline to keep working. Full context in [05 · Official & legal](05-official-and-legal.md).

- **Ingest once, serve from your own store.** (The golden rule.) Never proxy user traffic to the backend.
- **Poll incrementally with a watermark.** Never re-pull full history.
- **Stay far under the ~50 req/s ceiling** — realistically single-digit req/s for a background ingester. Exponential backoff on 429/5xx.
- **Send an identifying custom `User-Agent`** (app name + contact URL). **Never spoof** the game or a browser.
- **Cache aggressively.** Leaderboards: minutes-to-hours. Match history: minutes.
- **Isolate the fetch layer** in one module so host/schema changes are a one-file fix, and you can fail gracefully to cached data.
- **Prefer the current host** `aoe-api.worldsedgelink.com`; keep the `aoe-api.reliclink.com` fallback and the newer `pb-live-releaseN-api.worldsedgelink.com` hosts configurable — they migrate over time.

---

**Next:** [03 · Replays & in-game data](03-replays-and-ingame-data.md) for Layer 2 depth · [06 · IDs reference](06-ids-reference.md) for civ/map/leaderboard ids · back to the [docs index](README.md).
