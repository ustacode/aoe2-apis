# Live & Real-Time Data — Lobbies and "Now Playing"

> ⚠️ **Unofficial / undocumented / reverse-engineered.** Everything here describes community APIs that are *not* published or supported by World's Edge/Microsoft. Hosts, paths, and JSON shapes can change or break without notice. Be a polite guest: cache aggressively, poll gently, and never proxy user traffic straight to the backend.

This page is the honest answer to the single most-asked question about AoE2:DE data:

> "How do I get **live** / real-time match data — who's playing *right now*, current scores, live build orders?"

The short version: **you mostly can't, not the way you want.** Read on for exactly what *is* possible and how to build it.

---

## The hard truth: there is no push feed

There is **no** WebSocket, no SSE stream, no webhook, no "current match" endpoint anywhere in this ecosystem — official or community. The World's Edge community backend (the game's own online backend — see [docs/01-worldsedge-relic-link.md](01-worldsedge-relic-link.md)) is **poll-based and lagged**. You ask, it answers with a snapshot. Nothing pushes to you.

Two more facts make "live" genuinely hard:

1. **`getRecentMatchHistory` returns only *completed* matches.** A match record shows up only after it ends and results are reported — it carries a `completiontime` (Unix epoch seconds). An in-progress ranked 1v1 is simply **not in the API** until someone wins. There is no reliable, anonymous way to see a ranked game that is currently underway.
2. **The only genuinely real-time surface is the open-lobby feed** (`findAdvertisements`), which lists games that are *forming/open* — i.e. before they start — not games in progress.

So "live" in this ecosystem is assembled from two imperfect signals:

| Path | What it actually tells you | Real-time-ness |
|---|---|---|
| **(a) Lobby feed** — `findAdvertisements` | Games that are **open/forming** right now (custom & unstarted lobbies), with players and their ELO | Truly current, but *pre-game*, and skewed toward custom/open lobbies |
| **(b) Poll recent matches** — `getRecentMatchHistory` | A tracked player's games *after they finish*; poll often and diff to **infer** "they just started something" | Lagged; you learn a game exists only when it *ends*, then backfill |

For the two data layers (Layer 1 metadata vs. Layer 2 in-game detail) and where true live in-game stats come from, jump to [docs/03-replays-and-ingame-data.md](03-replays-and-ingame-data.md) — spoiler: real "live" resource/unit numbers are produced by replaying a growing `.aoe2record` **through the game engine** (CaptureAge), not by any API.

---

## Detecting a live game: the two paths

```mermaid
flowchart TD
    Q["Want to know: is a game happening now?"] --> C{"Which signal?"}

    C -->|"Open / forming lobbies"| L1["GET /community/advertisement/findAdvertisements?title=age2"]
    L1 --> L2["Parse lobby JSON:<br/>id, name, num_slots, game_type,<br/>map_type, server region, slots{}"]
    L2 --> L3["Enrich each slot.user_id<br/>with stored ELO / profile"]
    L3 --> L4["Show open games + who is in them"]
    L4 --> LNote["Truly current, but PRE-GAME.<br/>Custom/open lobbies mostly;<br/>started & ranked games are gone from this feed."]

    C -->|"Track specific players"| P1["Loop tracked profile_ids"]
    P1 --> P2["Every 30-60s per player:<br/>GET /community/leaderboard/getRecentMatchHistory?title=age2&profile_ids=[id]"]
    P2 --> P3{"New match id vs last seen?<br/>has completiontime?"}
    P3 -->|"No completiontime yet<br/>(rarely exposed)"| P4["Treat as maybe-in-progress"]
    P3 -->|"New id WITH completiontime"| P5["Game just FINISHED.<br/>Infer: they were playing<br/>~completiontime - matchduration ago"]
    P3 -->|"Same as last poll"| P6["No change. Back off, respect cache TTL."]
    P5 --> PNote["You learn the game existed only<br/>AFTER it ends. This is inference,<br/>not live spectate."]

    LNote --> Combine["Best 'now playing' UX = combine both<br/>+ optionally parse spectated recs<br/>(see docs/03)"]
    PNote --> Combine
```

Both paths hit the same undocumented backend described in [docs/01-worldsedge-relic-link.md](01-worldsedge-relic-link.md). Neither is a stream; both are **polling with caching**.

---

## Path (a): the open-lobby feed — `findAdvertisements`

This is the closest thing to a live feed. It lists **open/forming multiplayer lobbies** — the game's own "browse games" list.

**Endpoint (primary host):**

```
GET https://aoe-api.worldsedgelink.com/community/advertisement/findAdvertisements?title=age2
```

**Fallback host** (still responds; its TLS cert is now issued for `*.worldsedgelink.com` — direct proof of the Relic → World's Edge migration):

```
GET https://aoe-api.reliclink.com/community/advertisement/findAdvertisements?title=age2
```

Newest client builds use `https://pb-live-release{N}-api.worldsedgelink.com/community/advertisement/findAdvertisements?title=age2` (where `N` increments per game release, ~April 2025+). See [docs/01-worldsedge-relic-link.md](01-worldsedge-relic-link.md#3-host-list--migration-history) for the full host story.

- **Auth:** none. Plain unauthenticated HTTPS `GET`. (Send an identifying custom `User-Agent`; never spoof the game or a browser.)
- **`title=age2`** is required, as on every call.
- Note the path is `/community/advertisement/…`, **not** `/community/leaderboard/…`.

### Lobby JSON fields

Each advertisement/lobby object carries roughly the following (the shape below matches the archived feed that aoe2insights re-serves at `/lobbies/api`):

```jsonc
{
  "id": 407715266,            // lobby id
  "name": "  NOOBS  ONLY",    // lobby display name (user-typed; expect noise/emoji)
  "num_slots": 4,             // total player slots
  "game_type": 0,             // mode enum (RM / DM / etc.) — resolve via /lobbies/api/constants
  "has_password": false,
  "map_type": 31,             // map enum — resolve via constants; see docs/06-ids-reference.md
  "rms": null,                // custom .rms script name, if any
  "cheats": false,
  "map_size": -1,
  "max_pop": 250,
  "resources": 0,
  "speed": 3,
  "server": "westeurope",     // Azure/World's Edge datacenter region
  "slots": {                  // keyed by slot number
    "1": {
      "slot": 1,
      "slot_type": 1,         // occupied / open / AI / closed
      "name": "k.gray",       // in-lobby display name
      "user_id": 1453472,     // Relic profile_id — join to your stored profiles
      "avatar": "...",
      "elo_1v1": null,        // enrichment: often null on the raw feed,
      "elo_team": null        // filled in by the aggregator from stored ratings
    }
    // "2": { ... }, ...
  }
}
```

**Server / region values** map to Azure datacenters used by the World's Edge backend, e.g. `westeurope`, `eastus`, `westus3`, `koreacentral`, `southeastasia`, `brazilsouth`, `australiasoutheast`, `centralindia`, `ukwest`.

**`user_id` is the Relic `profile_id`.** That's your join key: enrich each slot with a display alias, ELO, country, etc. from your own stored player table (which you populated from `getPersonalStat` / `getLeaderBoard2` — see [docs/01-worldsedge-relic-link.md](01-worldsedge-relic-link.md)). The raw feed frequently ships `elo_1v1`/`elo_team` as `null`; the ELO you see on stats sites is *added by the aggregator*, not the backend.

> `game_type` and `map_type` are enum ids, not the same namespace as leaderboard/matchtype ids. Resolve them against the feed's own `/lobbies/api/constants` (via aoe2insights) or the community id maps in [docs/06-ids-reference.md](06-ids-reference.md). Don't assume a lobby `game_type` equals a `leaderboard_id`.

### The easy on-ramp: aoe2insights `/lobbies/api` proxy

If you don't want to hit the backend yourself, [aoe2insights.com](https://www.aoe2insights.com/lobbies/) already proxies `findAdvertisements` and **enriches each slot with stored ELO/profile data**:

```
GET https://www.aoe2insights.com/lobbies/api
GET https://www.aoe2insights.com/lobbies/api/constants   # enums for game_type / map_type / etc.
```

Caveats before you build on it:

- It is an **undocumented internal endpoint**, not a sanctioned public API. No versioning, no rate-limit contract, no support.
- The whole site sits behind **Cloudflare bot protection**, so programmatic access will run into the JS challenge.
- aoe2insights itself exposes **no public API** by design.

**Recommendation:** treat `/lobbies/api` as a handy *reference for the shape and the constants*, but for anything you ship, poll the **upstream `findAdvertisements`** directly (ingest-once, serve-from-your-own-store) rather than depending on someone else's Cloudflare-guarded frontend. See [docs/04-aggregators-and-libraries.md](04-aggregators-and-libraries.md) for the aggregator landscape.

### What the lobby feed does *not* give you

- It shows games that are **open/forming**, weighted toward **custom/open lobbies**. Once a lobby launches, it disappears from the feed.
- **Automatched ranked games barely show here** — matchmaking doesn't broadcast a browsable lobby the way a custom game does. So `findAdvertisements` is a poor "is Hera in a ranked 1v1 right now?" signal.
- No in-game state at all — no scores, no resources, no build orders. For that, you're in [docs/03-replays-and-ingame-data.md](03-replays-and-ingame-data.md) territory (recorded-game parsing / CaptureAge).

---

## Path (b): inferring "now playing" by polling recent matches

Since there's no in-progress endpoint, the pragmatic "who's playing now" for a **known set of tracked players** is: **poll their recent matches often and diff.**

**Endpoint:**

```
GET https://aoe-api.worldsedgelink.com/community/leaderboard/getRecentMatchHistory?title=age2&profile_ids=[6174996]
```

or for a single id:

```
GET https://aoe-api.worldsedgelink.com/community/leaderboard/getRecentMatchHistoryByProfileId?title=age2&profile_id=6174996
```

(URL-encode the brackets/quotes for strict clients: `%5B` `%5D` `%22`. Use only **one** identifier type per request — `profile_ids` *or* `aliases` *or* `profile_names`, never mixed.)

### Why ranked games only appear *after* they finish

Each `matchHistoryStats[]` entry has both `startgametime` and `completiontime` as Unix epoch seconds. **The record is written when the match completes** — the presence of `completiontime` *is* the "this match is finished" signal. Until then, the game is generally not queryable at all.

So the inference loop is:

1. Poll each tracked player's recent matches on a cadence.
2. Diff against the last-seen match `id` for that player.
3. When a **new** match id appears (with a `completiontime`), the player was **playing until ~`completiontime`** — you now know a game happened, and its duration (`completiontime − startgametime`), civ, map, result, rating change, etc. See the full `getRecentMatchHistory` response shape (fields like `matchhistoryreportresults[]`, `resulttype`, `civilization_id`, and the sibling `matchhistorymember[]` with `oldrating`/`newrating`) in [docs/01-worldsedge-relic-link.md](01-worldsedge-relic-link.md#9-getrecentmatchhistory-response-schema).
4. If a player's newest match `id` has been stable and its `completiontime` is very recent, and typical game length hasn't elapsed since, you can *heuristically* flag "probably in a game now" — but understand this is a **guess**, not a fact from the API.

This is post-hoc detection: you find out a game existed **after it ends**, then backfill. It is genuinely useful for "recently active" / "just finished a game" UX and for near-live leaderboards, but it is **not** live spectating.

---

## Realistic polling cadence & caching

The community norm is to stay **single-digit requests per second** overall, cache everything, and back off on errors. LibreMatch documents a ~50 req/s ceiling on the backend — treat that as a wall to stay far away from, not a target.

**Per-player cadence for "now playing" tracking:**

- **30–60 seconds per tracked player** is plenty. A game lasts many minutes; polling faster just wastes requests and cache.
- Scale the *fleet*, not the *per-player rate*: with 200 tracked players at 60s each you're at ~3.3 req/s — already meaningful. Spread requests evenly across the interval (jitter), don't fire them in a thundering burst.
- Only poll players you have reason to think are active. Idle/long-tail profiles can drop to a much slower refresh (or refresh on-demand, the way aoe2insights' "Update this profile" button works).

**Lobby feed cadence:**

- `findAdvertisements` is a single call for the whole list — poll it on its own timer, e.g. every **15–30 seconds**, not per-player. One request refreshes every open lobby at once.

**Caching & etiquette (do all of these):**

- **Ingest once, serve from your own store.** Never proxy live user traffic straight through to the backend. Your users hit *your* cache/database; only your ingester talks to World's Edge.
- Cache lobby snapshots and recent-match results with a short TTL (seconds to a minute or two); serve reads from cache between polls.
- **Exponential backoff on `429` / `5xx`.** Respect the backoff; don't retry-storm.
- Send an **identifying custom `User-Agent`** so World's Edge can see who's calling. **Never** spoof the game client or a browser.
- No auth is needed for these read endpoints — do **not** try to smuggle tokens/headers; it won't help and it looks like abuse.

For the full param reference, host/fallback details, response schemas, and rate-limit etiquette, see [docs/01-worldsedge-relic-link.md](01-worldsedge-relic-link.md). For turning a *finished* match into actual in-game detail (build orders, APM, age-up timings) and for how true live tournament stats are produced, continue to [docs/03-replays-and-ingame-data.md](03-replays-and-ingame-data.md).

---

## TL;DR

- **No push feed exists.** Everything "live" is polling + caching + inference.
- **`findAdvertisements`** = the real-time surface, but it's **open/forming lobbies** (mostly custom), not games in progress.
- **`getRecentMatchHistory`** only returns **completed** matches (they carry a `completiontime`) — you detect "now playing" by polling and diffing, learning a game existed *after* it ends.
- **Poll ~30–60s per tracked player**, ~15–30s for the whole lobby feed, single-digit req/s total, backoff on errors, identify yourself, and **ingest-once-serve-from-your-own-store**.
- **True live in-game stats** (resources/units) come from replaying a growing `.aoe2record` through the engine (CaptureAge), covered in [docs/03-replays-and-ingame-data.md](03-replays-and-ingame-data.md) — not from any API.
