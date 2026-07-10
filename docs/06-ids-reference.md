# 06 · IDs & Enums Reference

> ⚠️ **Unofficial / undocumented.** These are the community‑reverse‑engineered IDs used by the Age of Empires II: DE online backend (the "Relic Link" / World's Edge community API). Nothing here is documented or guaranteed by World's Edge/Microsoft. IDs can be **added, renumbered, or removed without notice** — always treat [`getAvailableLeaderboards`](#the-one-source-of-truth-getavailableleaderboards) as the ground truth.

This is the lookup page people keep coming back to: what does `leaderboard_id=3` mean, how is that different from `matchtype_id`, what is `civilization_id`, what is `resulttype`, and how do you turn `"Kawasan.rms"` into "Hideout"? See also:

- [01 · The World's Edge / Relic Link backend](01-worldsedge-relic-link.md) — hosts, endpoints, params, auth (the API these IDs belong to).
- [03 · Replays & in‑game data](03-replays-and-ingame-data.md) — the *other* place civ/map IDs show up (recorded‑game parsing).
- [04 · Aggregators & libraries](04-aggregators-and-libraries.md) — libraries that already ship these mappings.

---

## The one source of truth: `getAvailableLeaderboards`

Before hardcoding anything below, remember there is a single call that returns the **current, authoritative** ID tables for every ladder, match type, stat group, civ, and map, straight from the live backend:

```
GET https://aoe-api.worldsedgelink.com/community/leaderboard/getAvailableLeaderboards?title=age2
```

Fallback host (still responds; its TLS cert is now issued for `*.worldsedgelink.com`, direct proof of the Relic → World's Edge migration):

```
GET https://aoe-api.reliclink.com/community/leaderboard/getAvailableLeaderboards?title=age2
```

No auth, no key, plain GET. **Verified live 2026‑07‑10:** returns `result.code=0` / `"SUCCESS"`, ~16 leaderboards and 61 civilizations.

The response is where you get the *real* numbers. The tables below are the community‑stable values you'll see in practice, provided for convenience — but if a table here and `getAvailableLeaderboards` disagree, **the API wins.**

> Tip: cache the `getAvailableLeaderboards` response and refresh it on your own schedule (daily is plenty). It changes only when World's Edge ships new content.

---

## `leaderboard_id` — the rating ladders

`leaderboard_id` selects a **rating ladder** on [`getLeaderBoard2`](01-worldsedge-relic-link.md) and identifies which ladder a rating in [`getPersonalStat`](01-worldsedge-relic-link.md) belongs to. Community‑stable values:

| `leaderboard_id` | Ladder |
|---:|---|
| `0`  | Unranked |
| `1`  | 1v1 Deathmatch |
| `2`  | Team Deathmatch |
| `3`  | 1v1 Random Map |
| `4`  | Team Random Map |
| `13` | 1v1 Empire Wars |
| `14` | Team Empire Wars |
| `15` | 1v1 Random Map (Controller / console) |

Quick Play, event, and seasonal ladders get their **own** IDs, and World's Edge has added IDs over time — this is exactly why you verify against `getAvailableLeaderboards?title=age2`. Example (top 100 of 1v1 Random Map, sorted by ELO):

```
GET https://aoe-api.worldsedgelink.com/community/leaderboard/getLeaderBoard2?title=age2&leaderboard_id=3&sortBy=1&start=1&count=100
```

---

## `leaderboard_id` vs. `matchtype_id` — two different namespaces

This trips everyone up, so it gets its own section: **`leaderboard_id` and `matchtype_id` are distinct numbering schemes. Do not assume they line up.**

- **`leaderboard_id`** = *which rating ladder*. It's a **request parameter** you send to `getLeaderBoard2`, and it labels the ratings inside `getPersonalStat`. "Where does this player rank on the 1v1 RM ladder?" → `leaderboard_id=3`.
- **`matchtype_id`** = *what game mode a specific match was*. It's a **field on a match record** (in `matchHistoryStats[]`) and an optional filter on `getRecentMatchHistory`. "This one game was a ranked 1v1 RM automatch." → its `matchtype_id`.

They are related in spirit (both describe game modes) but they are **separate ID spaces** maintained independently by the backend. A `matchtype_id` value is *not* interchangeable with a `leaderboard_id` value even when both describe, say, "1v1 Random Map." Read each from where it lives, and if you need the exact `matchtype_id` list for age2, pull it out of `getAvailableLeaderboards` (it enumerates the matchtype ↔ statgroup ↔ leaderboard mappings) rather than guessing.

```mermaid
flowchart LR
    A["leaderboard_id<br/>(a rating ladder)"] -->|"request param"| B["getLeaderBoard2<br/>getPersonalStat"]
    C["matchtype_id<br/>(one match's mode)"] -->|"field on a match record<br/>+ optional filter"| D["getRecentMatchHistory<br/>matchHistoryStats[]"]
    E["getAvailableLeaderboards?title=age2"] -.->|"authoritative<br/>mapping of both"| A
    E -.-> C
```

---

## `resulttype` — win / loss

Inside each match's per‑player result rows (`matchHistoryStats[].matchhistoryreportresults[]`):

| `resulttype` | Meaning |
|---:|---|
| `1` | **Win** |
| `0` | **Loss** |

Rating movement lives in the **sibling array** `matchHistoryStats[].matchhistorymember[]` — *not* nested on the result row. Join it on `profile_id` to get `oldrating`, `newrating` (rating change = `newrating − oldrating`), plus `wins`, `losses`, `streak`, and `outcome`. Verified live 2026‑07‑10: `resulttype === 1` ⟺ `newrating > oldrating`, and `streak` may legitimately be negative. See [01 · backend — response shapes](01-worldsedge-relic-link.md) for the full match object.

---

## `civilization_id` — civilization IDs

> ⚠️ The field is **`civilization_id`**. It is **not** called `race_id` on `age2` (that name comes from Relic's other titles). And **`0` is a valid civilization** — decode it with nullish coalescing (`??`), never truthiness (`||`), or you will silently drop it.

Civilizations appear as an **integer `civilization_id`** in two places, both direct children of the match:

- `matchHistoryStats[].matchhistoryreportresults[].civilization_id` (the civ a player used in that match), and
- `matchHistoryStats[].matchhistorymember[].civilization_id` (echoed on the sibling rating array).

The backend does **not** hand you the civ *name* in the match payload — you map the integer yourself. Two ways to get the mapping:

1. **Authoritative / current:** the civ list is embedded in [`getAvailableLeaderboards?title=age2`](#the-one-source-of-truth-getavailableleaderboards) (~61 civs as of 2026‑07‑10, and it grows with each DLC). This is the mapping that always matches the live backend.
2. **Convenient / offline:** the community‑maintained JSON mapping in simonsan's gist — **[`civs_aoe2.json`](https://gist.github.com/simonsan/a3ee0d14531c09184e093ac4675bac38)** — is a ready‑to‑ship civ‑id → name table (it predates the rename, so it may label the key `race_id`). Handy to vendor, but it can lag new civ releases; reconcile against `getAvailableLeaderboards` periodically.

> Because civ IDs change (new civs get new IDs on release), prefer (1) as your source of truth and use (2) only as a cached convenience.

---

## `mapname` — map identifiers (strings, not ints)

Maps are the odd one out: a match record identifies its map with a **string**, not a numeric ID.

- Field: `matchHistoryStats[].mapname`.
- Value: an internal map/script filename such as `"Kawasan.rms"`, `"Hideout.rms"`, `"Arabia.rms"`, `"Hill Fort"` — the `.rms` (random map script) name or an internal label, **not** the pretty display name.

To turn `"Kawasan.rms"` into a human name, map the string:

1. **Authoritative / current:** `getAvailableLeaderboards?title=age2` also enumerates the maps the backend knows about for age2.
2. **Convenient / offline:** simonsan's **[`maps_aoe2.json`](https://gist.github.com/simonsan/a3ee0d14531c09184e093ac4675bac38)** (same gist as the civs file) gives you a lookup keyed by the internal map string.

> Watch for `.rms` suffixes, casing, and internal vs. display names — normalize the string (strip `.rms`, lowercase) before looking it up, and keep a small alias table for maps whose internal name differs from the ladder/display name.

> **Note:** the live‑lobby feed (`findAdvertisements`, see [02 · Live lobbies](02-live-lobbies.md)) uses a *different* representation — a numeric `map_type` — than the string `mapname` you get on completed match records. They are separate enums; don't mix them.

---

## `server` / region strings (live lobbies)

The open‑lobby feed (`/community/advertisement/findAdvertisements`, surfaced by aoe2insights at `/lobbies/api`) tags each lobby with a **`server`** string naming the Azure/World's Edge datacenter it's hosted in. Values seen in the wild:

| `server` | Region (Azure datacenter) |
|---|---|
| `westeurope`          | West Europe (Netherlands) |
| `eastus`              | East US |
| `westus3`             | West US 3 |
| `koreacentral`        | Korea Central |
| `southeastasia`       | Southeast Asia (Singapore) |
| `brazilsouth`         | Brazil South |
| `australiasoutheast`  | Australia Southeast |
| `centralindia`        | Central India |
| `ukwest`              | UK West |

These are plain Azure region slugs, so this list is not exhaustive — new regions can appear. More on the lobby feed and its per‑slot fields (`elo_1v1`, `elo_team`, `map_type`, `game_type`, …) in [02 · Live lobbies](02-live-lobbies.md).

---

## Quick recap: mapping a raw match record to human meaning

Where each ID on a `getRecentMatchHistory` match lives, and how you decode it:

```mermaid
flowchart TD
    M["match record<br/>(matchHistoryStats[])"] --> MT["matchtype_id"]
    M --> MP["mapname (string, e.g. 'Kawasan.rms')"]
    M --> RR["matchhistoryreportresults[]<br/>(one row per player)"]
    RR --> RT["resulttype (1=win / 0=loss)"]
    RR --> RC["civilization_id (civilization)"]
    RR --> MM["matchhistorymember<br/>oldrating / newrating / streak"]

    MT -.->|"decode via"| GAL["getAvailableLeaderboards?title=age2"]
    MP -.->|"decode via"| GAL
    MP -.->|"or offline"| GIST["simonsan gist: maps_aoe2.json"]
    RC -.->|"decode via"| GAL
    RC -.->|"or offline"| GIST2["simonsan gist: civs_aoe2.json"]
```

- `matchtype_id` → game mode (decode via `getAvailableLeaderboards`; distinct from `leaderboard_id`).
- `mapname` → map (string; decode via `getAvailableLeaderboards` or `maps_aoe2.json`).
- `resulttype` → `1` win / `0` loss.
- `civilization_id` → civilization (decode via `getAvailableLeaderboards` or `civs_aoe2.json`). Civ id `0` is valid.
- `matchhistorymember.newrating − oldrating` → rating change for that match.

---

## How to get the authoritative, current IDs

One step. Call:

```
GET https://aoe-api.worldsedgelink.com/community/leaderboard/getAvailableLeaderboards?title=age2
```

(or the `aoe-api.reliclink.com` fallback). It returns — in one unauthenticated response — the live leaderboards, their matchtype/statgroup mappings, the civ list, and the maps for age2. Everything on this page is a convenience snapshot of that call. When in doubt, trust the call, not the table.

For the endpoint mechanics (params, hosts, pagination, response shapes) see [01 · The World's Edge / Relic Link backend](01-worldsedge-relic-link.md).
