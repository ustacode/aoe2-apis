# aoe2-apis

**Every public / community Age of Empires II: Definitive Edition data API, in one place — because figuring this out from scratch is genuinely painful.**

If you have ever tried to answer "who did this player just play, with what civ, on what map, and what happened to their rating?" you have probably discovered that there is no official API, the one everyone used ([aoe2.net](https://aoe2.net)) is dead, and the thing that actually works is an undocumented backend that the game client talks to — with hosts that keep moving. This repo is the map: every backend, aggregator, replay parser, and library that the AoE2:DE community uses, with copy-pasteable requests and honest notes on what each one can and cannot do.

> ⚠️ **UNOFFICIAL & UNDOCUMENTED.** Almost everything cataloged here is a reverse-engineered, community-maintained interface — most importantly the game client's *own* online backend. None of it is an official, supported, or documented API. Hosts, paths, parameters, and payload shapes can change or break **without notice** (they already have). Build defensively, cache aggressively, and be a good citizen.

---

## ⚡ TL;DR — the 30-second version

There is one backend that matters. It's the AoE2:DE game client's online service. It needs **no key, no token, no auth** — just a plain HTTPS `GET`.

- **Host:** `https://aoe-api.worldsedgelink.com` (legacy fallback: `https://aoe-api.reliclink.com`)
- **Path:** always `/community/leaderboard/<endpoint>` (or `/community/advertisement/...` for lobbies)
- **Required param:** `title=age2` (this backend is shared across Relic/World's Edge games; `age2` selects AoE2)

Try it right now — no setup, no account:

```bash
# The 61 civs and ~16 leaderboards this backend knows about. Verified live 2026-07-10.
curl 'https://aoe-api.worldsedgelink.com/community/leaderboard/getAvailableLeaderboards?title=age2'
```

You get back JSON with `result.code = 0` (`"SUCCESS"`). That's the whole trick. Everything else is knowing which endpoint, which params, and which layer of data you actually need — which is what the rest of this repo is for.

---

## 🧠 The two data layers (read this first)

The single most useful mental model for this entire ecosystem: there are **two completely different layers** of AoE2 data, they come from different places, and *neither* is a real-time push feed.

| | **Layer 1 — Metadata** | **Layer 2 — In-game detail** |
|---|---|---|
| **What** | Who / civ / map / rating / win-loss / leaderboards / open lobbies | Build orders, unit production, APM, chat, age-up timings |
| **Source** | The World's Edge HTTP API (the game backend) | Recorded-game files: `.aoe2record` (new) / `.mgz` (old) |
| **How** | Poll an HTTP endpoint, parse JSON | Parse the replay file after the game |
| **Timing** | Lagged, poll-based, **completed matches only** | Post-hoc (a rec stores the *initial state + command stream*, not tick-by-tick state) |
| **Push stream?** | ❌ Never | ❌ Never |

If you want standings, match history, and lobbies → **Layer 1** ([the backend](docs/01-worldsedge-relic-link.md)). If you want what actually happened *inside* a game → **Layer 2** ([replays & parsers](docs/03-replays-and-ingame-data.md)). "Live" stats (the CaptureAge tournament overlays) are produced by replaying a *growing* rec file back through the game engine — there is no official live feed anywhere.

```mermaid
flowchart TD
  WE["🏰 World's Edge / Relic Link backend<br/>aoe-api.worldsedgelink.com<br/><b>THE source of truth (Layer 1)</b>"]
  RECS["🎬 Recorded games<br/>.aoe2record / .mgz<br/><b>Layer 2 (files, not an API)</b>"]

  subgraph L1["Layer 1 consumers — metadata"]
    NET["aoe2.net<br/>❌ DEAD / sunset"]
    COMP["aoe2companion<br/>cached Relic proxy (~1–2h lag)"]
    INS["aoe2insights<br/>direct backend + replay parse"]
    STATS["aoestats.io<br/>weekly Parquet dumps"]
    YOU1["🫵 your app"]
  end

  subgraph L2["Layer 2 consumers — in-game detail"]
    MGZ["aoc-mgz / aoe2rec / mgz-fast<br/>replay parsers"]
    CA["CaptureAge<br/>engine-replay 'live' stats"]
    YOU2["🫵 your app"]
  end

  WE --> NET
  WE --> COMP
  WE --> INS
  WE --> STATS
  WE --> YOU1
  STATS -. "some rows carry<br/>replay-enhanced data" .-> RECS
  RECS --> MGZ
  RECS --> CA
  RECS --> YOU2
  INS -. "also parses recs" .-> RECS
```

---

## 📊 The catalog at a glance

Every API / data source in this repo, at a glance. Deep dives are linked in the [Table of Contents](#-table-of-contents).

| Name | Layer | Base URL | Auth | Status | Freshness | Best for |
|---|---|---|---|---|---|---|
| **World's Edge / Relic Link backend** | 1 | `aoe-api.worldsedgelink.com/community/` | None | ✅ Live | Near-real-time (poll) | The source of truth: leaderboards, personal stats, match history |
| **findAdvertisements (lobbies)** | 1 | `…/community/advertisement/findAdvertisements` | None | ✅ Live | Live-ish (open lobbies) | The closest thing to "who's about to play" |
| **aoestats.io** | 1 | `aoestats.io/api/db_dumps` | None | ✅ Live | Weekly (Sundays) | Bulk analytics — ~236k matches/wk as Parquet |
| **aoe2companion** | 1 | `data.aoe2companion.com/api/nightbot/` | None | ✅ Live | ~1–2h lag (cached) | Quick rank/match lookups, Nightbot/Discord bots |
| **aoe2insights** | 1 | *(no public API)* | — | ✅ Live (site) | On-demand refresh | Human browsing; **build on the upstream backend, not this** |
| **aoe2.net** | 1 | *(was `aoe2.net/api`)* | — | ❌ Dead | — | Historical only — API sunset; wrappers are archaeology |
| **Official leaderboard / GetGlobalStats** | 1 | `stats.ageofempires.com/api/AgeII/` | None | ✅ Live | Aggregate | Global aggregate numbers only (no per-match API) |
| **aoc-mgz** (Python) | 2 | github.com/happyleavesaoc/aoc-mgz | n/a | ✅ Live | Post-hoc | Canonical replay parser (`.mgz`/`.aoe2record`) |
| **aoe2rec** (Rust/Py) | 2 | github.com/aoe2ct/aoe2rec | n/a | ✅ Live | Post-hoc | Modern, fast, DE-only replay parsing |
| **CaptureAge** | 2 | captureage.com | n/a | ✅ Live | "Live" (engine replay) | True live tournament stats (World's Edge endorsed) |

> `age2` is the `title` param for AoE2. The same backend also serves `age1`, `ror`, `age3`, and `age4` — swapping `title` is how CoH/DoW community docs map 1:1 onto AoE2.

---

## 🤔 Which one should I use?

- **"I want standings, a player's rating, or their recent matches."** → The [World's Edge backend](docs/01-worldsedge-relic-link.md). `getLeaderBoard2`, `getPersonalStat`, `getRecentMatchHistory`. No auth.
- **"I want to know what games are starting *right now*."** → [`findAdvertisements`](docs/02-live-lobbies.md) (the open-lobby feed) + polling recent-match-history. There is no live-spectate endpoint.
- **"I'm doing bulk stats / civ win-rate analytics over millions of games."** → [aoestats.io](docs/04-aggregators-and-libraries.md) weekly Parquet dumps. Don't hammer the backend for this.
- **"I just need a quick rank/match lookup for a Discord or stream bot."** → [aoe2companion's Nightbot API](docs/04-aggregators-and-libraries.md) (cached, ~1–2h lag, gentle on the backend).
- **"I want build orders, APM, age-up times, or chat from a game."** → Parse the [replay file](docs/03-replays-and-ingame-data.md) with `aoc-mgz` or `aoe2rec`. That's Layer 2.
- **"I want live in-game resource/unit stats like the tournament casts."** → [CaptureAge](docs/03-replays-and-ingame-data.md) (replays a growing rec through the engine). No API produces this.
- **"I need to map civ / map / leaderboard IDs to names."** → The [IDs reference](docs/06-ids-reference.md) (and always re-verify against `getAvailableLeaderboards`).

---

## 📚 Table of contents

**Docs (deep dives):** [docs index →](docs/README.md)

1. [The World's Edge / Relic Link backend](docs/01-worldsedge-relic-link.md) — the core API: hosts, endpoints, params, auth, response schemas.
2. [Live lobbies](docs/02-live-lobbies.md) — `findAdvertisements` and the reality of "live" data.
3. [Replays & in-game data](docs/03-replays-and-ingame-data.md) — `.aoe2record`/`.mgz` files, parsers, and CaptureAge.
4. [Aggregators & libraries](docs/04-aggregators-and-libraries.md) — aoestats, aoe2companion, aoe4world, LibreMatch, relic_link, ageLANServer.
5. [Official & legal](docs/05-official-and-legal.md) — the official leaderboard, `GetGlobalStats`, and the (lack of an) official API.
6. [IDs reference](docs/06-ids-reference.md) — leaderboard / matchtype / civ / map ID mappings.
7. [Build your own](docs/07-build-your-own.md) — architecture for a well-behaved stats service.

**Examples (runnable):** [examples index →](examples/README.md)

- [`examples/curl/recent-matches.sh`](examples/curl/recent-matches.sh) — one-liner with `curl` + `jq`.
- [`examples/python/fetch_recent_matches.py`](examples/python/fetch_recent_matches.py) — Python (standard library only, no deps).
- [`examples/node/fetchRecentMatches.mjs`](examples/node/fetchRecentMatches.mjs) — Node (native `fetch`).

**Machine-readable catalog:** [`apis.yaml`](apis.yaml) — · **Contributing:** [`CONTRIBUTING.md`](CONTRIBUTING.md)

---

## 🚀 Quick start

No account, no key, no SDK. Just HTTP.

**1. Enumerate the ladders and civs (a great smoke test):**

```bash
curl 'https://aoe-api.worldsedgelink.com/community/leaderboard/getAvailableLeaderboards?title=age2'
```

**2. Pull a player's recent completed matches.** You need their Relic `profile_id`. If you only have a Steam ID or an in-game name, resolve it first with `getPersonalStat` (use **one** identifier type per request):

```bash
# By exact, case-sensitive in-game alias — reads profile_id out of the profiles[] array:
curl 'https://aoe-api.worldsedgelink.com/community/leaderboard/getPersonalStat?title=age2&aliases=%5B%22Hera%22%5D'

# Then fetch recent matches by that profile_id (brackets URL-encoded as %5B %5D):
curl 'https://aoe-api.worldsedgelink.com/community/leaderboard/getRecentMatchHistory?title=age2&profile_ids=%5B6174996%5D'
```

**Expected shape** (`getRecentMatchHistory`):

```jsonc
{
  "result": { "code": 0, "message": "SUCCESS" },
  "matchHistoryStats": [
    {
      "id": 123456789,
      "mapname": "Kawasan.rms",
      "matchtype_id": 6,
      "description": "AUTOMATCH",
      "startgametime": 1752100000,
      "completiontime": 1752101500,      // present => match finished (Unix epoch seconds)
      "matchhistoryreportresults": [
        {
          "profile_id": 6174996,
          "resulttype": 1,               // 1 = win, 0 = loss
          "teamid": 0,
          "civilization_id": 12          // civ id — NOT `race_id`. 0 is a valid civ!
        }
      ],
      // NOTE: a SIBLING array, not nested above. Join it on profile_id.
      "matchhistorymember": [
        { "profile_id": 6174996, "oldrating": 1723, "newrating": 1735, "streak": 3 }
      ]
    }
  ],
  "profiles": [
    { "profile_id": 6174996, "alias": "Hera", "name": "/steam/76561198…", "country": "ca" }
  ]
}
```

Recover a player's SteamID64 from `profiles[].name` (it's `/steam/<id64>`). Note: only **completed** matches appear here — there is no "currently in-game" endpoint.

Here's the request flow for that lookup:

```mermaid
sequenceDiagram
  autonumber
  participant You as Your app
  participant BE as World's Edge backend

  Note over You,BE: no auth — plain HTTPS GET
  You->>BE: GET /community/leaderboard/getPersonalStat?title=age2&aliases=["Hera"]
  BE-->>You: JSON { result.code:0, profiles:[{ profile_id }] }
  You->>BE: GET /community/leaderboard/getRecentMatchHistory?title=age2&profile_ids=[6174996]
  BE-->>You: JSON { matchHistoryStats:[…completed matches…], profiles:[…] }
  Note over You: cache it — never proxy user traffic straight to the backend
```

Full endpoint, parameter, and schema detail lives in [docs/01-worldsedge-relic-link.md](docs/01-worldsedge-relic-link.md).

---

## 🛠️ Build your own

Building a stats site, bot, or analytics pipeline? The golden rule is **ingest once, serve from your own store** — never proxy user traffic straight to the backend. Cache everything, stay in the single-digit requests/second range, back off exponentially on `429`/`5xx`, and send an honest identifying `User-Agent` (never spoof the game or a browser). The [build your own guide](docs/07-build-your-own.md) walks through the whole architecture: identity resolution, a polling/backfill loop, storage, and how to layer replay parsing on top.

---

## 🙏 Credits & sources

This repo stands entirely on the shoulders of the people who reverse-engineered and documented this ecosystem:

- **[LibreMatch](https://github.com/librematch)** ([wiki](https://wiki.librematch.org)) — the community effort to build a stable, open API over this backend; ships an OpenAPI spec and is the best single reverse-engineering reference.
- **[aoestats.io](https://aoestats.io)** ([API info](https://aoestats.io/api-info/)) — the weekly Parquet match dumps that make bulk analytics possible.
- **[aoe2companion](https://github.com/denniske/aoe2companion)** (denniske) — the cached Relic proxy and Nightbot API.
- **[ryantaylor/relic_link](https://github.com/ryantaylor/relic_link)** — the cleanest reference for the Relic API surface (CoH3-focused, maps 1:1 to AoE2).
- **[luskaner/ageLANServer](https://github.com/luskaner/ageLANServer)** — documents the `reliclink → worldsedgelink → pb-live-releaseN` host migration.
- **[happyleavesaoc/aoc-mgz](https://github.com/happyleavesaoc/aoc-mgz)** & **[aoe2ct/aoe2rec](https://github.com/aoe2ct/aoe2rec)** — the canonical replay parsers (Layer 2).
- **[Siege Engineers](https://siegeengineers.org)** — the community hub behind the Spectator Dashboard and much of this tooling.
- **[simonsan's civ/map ID gist](https://gist.github.com/simonsan/a3ee0d14531c09184e093ac4675bac38)** — `civs_aoe2.json` / `maps_aoe2.json` ID mappings.

Corrections and additions welcome — see [`CONTRIBUTING.md`](CONTRIBUTING.md).

---

## 📄 License

[MIT](LICENSE). The catalog, docs, and examples are free to use. The upstream APIs they describe belong to their respective owners; this repo neither endorses nor is endorsed by World's Edge / Microsoft, and documents public behavior only.
