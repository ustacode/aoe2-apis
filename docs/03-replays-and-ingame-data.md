# 03 — Replays & In-Game Data (Layer 2)

> ⚠️ **Unofficial & undocumented.** Everything here is community-reverse-engineered. The recorded-game file format, the Microsoft/World's Edge replay hosting, and the parsers below are **not** documented or supported by World's Edge/Microsoft and can change or break without notice. The file format in particular shifts between game patches.

This is the **second of the two data layers** in the AoE2:DE ecosystem. If you haven't read it yet, start with the ecosystem overview in [`../README.md`](../README.md) and the docs index at [`README.md`](README.md).

- **Layer 1 — matchmaking metadata** (who played whom, what civ, what map, rating, win/loss, open lobbies). That comes from the World's Edge HTTP API and is covered in [`01-worldsedge-relic-link.md`](01-worldsedge-relic-link.md) and [`02-live-lobbies.md`](02-live-lobbies.md).
- **Layer 2 — in-game detail** (build orders, unit production, age-up timings, APM, chat, map control). **That is this page.** It comes from **parsing recorded-game files**, not from any HTTP endpoint.

There is **no HTTP API and no push feed** for Layer 2. You get a file, you parse it, and — for the richest stats — you reconstruct or replay it.

---

## What a recorded game is

When you play (or spectate) a game of AoE2:DE, the client writes a **recorded-game file** to disk:

- **`.aoe2record`** — the modern Definitive Edition format.
- **`.mgz`** — the older UserPatch 1.4/1.5 format (Voobly/HD era).
- **`.mgx` / `.mgl`** — even older Conquerors / AoK formats.

On DE, recorded games live under your Steam userdata, e.g.:

```
…/Steam/userdata/<steamUserId>/813780/local/replay/
…/Documents/My Games/Age of Empires 2 DE/<profileId>/SaveGame/   (varies by build)
```

### The crucial thing about the file format

A recorded game is **not** a video and **not** a tick-by-tick state log. It stores exactly two things:

1. The **initial game state** — the header: map, players, civs, teams, settings, RNG seed.
2. The **command stream** — the ordered list of every player input/command ("train villager", "build TC", "move units", "research loom", "queue up to Feudal", chat message, sync tick).

That's it. The game is deterministic: replay those commands from that seed and you get the same match. This is why replays are tiny compared to a video, and it's the single most important limitation to understand:

> **A rec file does NOT contain resource counts, unit counts, kills, or eco curves at any point in time.** From the canonical parser's own FAQ: *"How can I tell the number of resources/kills/etc at a certain point? You can't, without replaying the match in-game."*

So there are two tiers of what you can get out of a rec:

| Tier | Examples | How |
|---|---|---|
| **Directly in the file** | map, players, civs, teams, diplomacy, platform, **chat**, the full **command/action stream**, sync ticks, match metadata | Parse the header + body |
| **Derived / reconstructed** | build orders, **APM/EAPM**, age-up timings, eco efficiency, TC idle time, floating resources, army value, map control, resource & unit curves over time | Simulate the command stream, or replay through the game engine |

APM and age-up timings and build orders are all **derivable** because they're implicit in the timestamps of the command stream (a "queue up to Feudal" command has a game-time; an idle time can be inferred from gaps). But true **resource/unit-count curves** require running game logic — either your own simulation of the command stream, or the real engine (see [CaptureAge](#live-via-engine-replay-captureage--spectator-dashboard)).

---

## Where the files come from

Three sources, in rough order of how tools get them:

1. **Your own disk.** The game writes every game you play/spectate to the replay folder. This is the primary source for personal analysis and for tools that ask you to upload.
2. **Microsoft/World's Edge match hosting.** For many multiplayer matches, the service hosts the `.aoe2record` for a while, and sites download it on demand. Two big caveats, straight from aoe2insights: *"The recorded games are offered directly by Microsoft, not every replay is publicly available and older recorded games seem to get frequently removed."* → **Availability is best-effort and old recs get purged.** Don't assume a rec for an arbitrary historical match id will still exist.
3. **User uploads.** Analysis sites let you upload a `.aoe2record` directly — the only way to analyze single-player, private, or purged games.

> There is no stable, documented "give me the replay for match id N" endpoint. Treat hosted-replay availability as a bonus, not a guarantee.

---

## The parsers

All open-source, all parse the file on disk. None requires the game to be running (that's only needed for engine-replay live stats, below).

### `happyleavesaoc/aoc-mgz` — the canonical parser (Python)

- Repo: <https://github.com/happyleavesaoc/aoc-mgz> · Python 3 · MIT.
- **Formats:** `.mgl` (AoK), `.mgx` (Conquerors), `.mgz` (UserPatch 1.4–1.5), and `.aoe2record` (HD + Definitive Edition) — i.e. it spans the whole history of the format.
- **Two parsers:** `fast` (skips rarely-needed data, quick, ~80–90% coverage) and `full` (parses as much as possible, slower).
- **Two abstractions:** `summary` (maximum usable data, closer to the raw file) and `model` (narrower, but auto-resolves lookups like civ/map ids to names).
- **Extracts:** map, players/teams, diplomacy, platform (Steam/MS), **chat**, the **in-game actions/operations** stream (the basis for APM and build-order analysis), match perspective and file metadata. Postgame achievement stats are available only on UserPatch recordings.

This is the de-facto community reference parser — most Python tooling either uses it or was ported from it.

### `aoe2ct/aoe2rec` — the modern Rust parser

- Repo: <https://github.com/aoe2ct/aoe2rec> · Rust (with **Python bindings**) · MIT · very actively released.
- **DE-only:** parses (and can **read *and* write**) `.aoe2record`. Explicitly *"largely an adaptation of aoc-mgz,"* also drawing on `genie-rs`.
- **Why pick it:** speed and embeddability. If you're building a pipeline that parses lots of DE recs, this is the performance-oriented choice, and the read+write support is useful for tooling (e.g. editing/anonymizing recs).

### `AoEInsights/mgz-fast` — the stripped fast fork

- Repo: <https://github.com/AoEInsights/mgz-fast> · a fork of `aoc-mgz`.
- Per its own README, *"a stripped-down version of aoc-mgz, tailored specifically for the needs of AoE2Insights … only the bare essentials required for **fast header and body parsing** — everything else has been removed."* Supports UserPatch 1.5, HD 5.8, and DE recordings, and iterates over **in-game operations (player actions), chat messages, and sync ticks**.
- Body-parsing (not just the header) is what powers aoe2insights's minute-by-minute analysis. It's purpose-built for one site, but it's a clean reference for a lean DE-only parser. (aoe2insights itself is covered in [`02-live-lobbies.md`](02-live-lobbies.md#the-easy-on-ramp-aoe2insights-lobbiesapi-proxy) — it exposes no public API, so build on the upstream backend and on these parsers directly, not on the site.)

### Which parser?

| Need | Reach for |
|---|---|
| Python, widest format support, most examples | `aoc-mgz` |
| Speed / embedding in a pipeline / read-write / DE-only | `aoe2rec` (Rust, has Python bindings) |
| Minimal fast DE header+body pass | `mgz-fast` |

---

## From file to derived stats

The whole Layer-2 pipeline in one picture:

```mermaid
flowchart LR
    file[".aoe2record / .mgz<br/>(header + command stream)"] --> parser["Parser<br/>aoc-mgz · aoe2rec · mgz-fast"]
    parser --> meta["Metadata<br/>map · players · civs · teams · chat"]
    parser --> ops["Raw ops / commands<br/>(timestamped action stream)"]
    ops --> recon{"Reconstruct<br/>simulate commands<br/>or replay in engine"}
    recon --> derived["Derived stats<br/>build order · APM/EAPM · age-up times<br/>eco curves · army value · map control"]
    meta --> derived

    engine["Game engine (CaptureAge)<br/>replays the growing rec live"] -.true resource/unit state.-> derived
```

The dashed path is the key nuance: **`Raw ops → derived` can give you timing-based stats (build order, APM, age-ups) by simulation, but true resource/unit counts over time need the engine.** That's exactly what CaptureAge provides.

---

## Live via engine-replay: CaptureAge & Spectator Dashboard

There is **no real-time push feed** anywhere in this ecosystem (see [`02-live-lobbies.md`](02-live-lobbies.md)). The closest thing to *live in-game stats* is to **replay a growing rec file through the actual game engine as it's being written.** Two projects do this:

### CaptureAge — <https://captureage.com>

- Windows-only external client, **endorsed/featured by World's Edge**. This is how rich live tournament stats (resources, unit counts, army value) actually get produced.
- **How it works:** CaptureAge runs **alongside a live instance of AoE2:DE** (the game must be running in the background) and replays the `.aoe2record` — as it grows — **through the real game engine**. Because it drives actual game logic, it can show the *true* live state (resources, unit counts, army value, multiple stat screens) — precisely the numbers a raw rec parser cannot produce without replay.
- It is "real-time" only in the sense of replaying the command stream through the engine as the file is written — it is **not** consuming a network telemetry stream. There is no such stream to consume.

### Spectator Dashboard — <https://aoe2recs.com> (Siege Engineers)

- A **near-real-time top-games monitor**: shows current top-player matches with unit composition, current age, known-player annotations, spectator chat, and tournament tagging.
- Architecture (inferred from community descriptions — it's a JS app with no published technical doc): it **polls the World's Edge API** to detect that top players have entered a game (Layer 1 — see [`01-worldsedge-relic-link.md`](01-worldsedge-relic-link.md)) and **parses the spectated recs** for in-game composition (Layer 2). It's a **poll-and-stitch** design, explicitly caveated as sometimes down/inaccurate — consistent with there being no clean push feed underneath.

Both are part of the **Siege Engineers** collective (<https://siegeengineers.org/>), the main technical community hub (active Discord), which also maintains reference data like `aoc-reference-data` (civ/unit/tech ids) used across the ecosystem.

---

## The `replay_enhanced` bridge (aoestats)

Layers 1 and 2 meet in one place worth knowing about: **aoestats.io** primarily serves Layer-1 metadata (weekly Parquet dumps of match/player data — see [`04-aggregators-and-libraries.md`](04-aggregators-and-libraries.md)), but for a subset of matches it downloads and parses the actual replay and folds the derived fields in. Rows with `replay_enhanced = true` in its `players.parquet` gain `feudal_age_uptime`, `castle_age_uptime`, `imperial_age_uptime`, `opening` (inferred strategy), and a `replay_summary_raw` JSON blob.

So if you want **age-up timings and openings in bulk without running a parser yourself**, aoestats's `replay_enhanced` rows are the shortcut — at the cost of only covering the subset they chose to enhance.

---

## Practical notes & etiquette

- **Parse locally; don't hammer replay hosting.** If you fetch hosted recs from the Microsoft/World's Edge service, cache them and stay polite (the same etiquette as the HTTP API — see [`07-build-your-own.md`](07-build-your-own.md)). Assume old recs are gone.
- **Pin your parser to the game patch.** The `.aoe2record` format shifts between patches; a rec from a new build may fail on an older parser version. Track the parser's releases.
- **Simulation ≠ engine truth.** If you reconstruct eco/unit curves by simulating the command stream yourself, expect drift versus what the engine would compute. For ground-truth live numbers, CaptureAge (engine replay) is the reference.
- **Respect players.** Recs contain chat and full input histories. Treat them as personal data; don't republish private/uploaded games without consent.

---

## See also

- [`01-worldsedge-relic-link.md`](01-worldsedge-relic-link.md) — Layer 1: the World's Edge HTTP API (players, matches, ratings).
- [`02-live-lobbies.md`](02-live-lobbies.md) — open lobbies (`findAdvertisements`) and why there's no live-spectate endpoint.
- [`04-aggregators-and-libraries.md`](04-aggregators-and-libraries.md) — aoestats, aoe2companion, wrapper libraries.
- [`06-ids-reference.md`](06-ids-reference.md) — civ/map/leaderboard id mappings used to decode parsed recs.
- [`07-build-your-own.md`](07-build-your-own.md) — building a pipeline on top of all this.

### Source links

- aoc-mgz: <https://github.com/happyleavesaoc/aoc-mgz>
- aoe2rec: <https://github.com/aoe2ct/aoe2rec>
- mgz-fast: <https://github.com/AoEInsights/mgz-fast>
- CaptureAge: <https://captureage.com>
- Spectator Dashboard: <https://aoe2recs.com> · Siege Engineers: <https://siegeengineers.org/>
- aoestats API info: <https://aoestats.io/api-info/>
