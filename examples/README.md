# Examples

Small, dependency-light, copy-pasteable clients for the AoE2:DE community API.

> ⚠️ **Unofficial & undocumented.** These call the game client's own online
> backend — the World's Edge ("Relic Link") community API. It is
> reverse-engineered, has no auth on read endpoints, and can change or break
> without notice. See [`docs/01-worldsedge-relic-link.md`](../docs/01-worldsedge-relic-link.md)
> for the full field-by-field reference.

Every example here targets the **current host**
`https://aoe-api.worldsedgelink.com` with `title=age2`, and each one runs
as-is. The legacy host `https://aoe-api.reliclink.com` still responds and is
noted as a fallback in a comment in each file.

All three do the same thing: take a player, fetch their **recent completed
matches** via `getRecentMatchHistory`, and print a readable scoreboard (map,
match type, and each player's civ, win/loss, and rating change).

---

## The files

| File | Language | What it shows |
| --- | --- | --- |
| [`curl/recent-matches.sh`](curl/recent-matches.sh) | Bash + `curl` + `jq` | Recent matches for a `profile_id`, plus reference functions for `getAvailableLeaderboards` and `getLeaderBoard2`. |
| [`python/fetch_recent_matches.py`](python/fetch_recent_matches.py) | Python 3 (stdlib only) | `resolve_by_steam()` / `resolve_by_alias()` via `getPersonalStat`, then `fetch_recent()`. Accepts `profile_id`, `steam:<id64>`, or `name:<alias>`. |
| [`node/fetchRecentMatches.mjs`](node/fetchRecentMatches.mjs) | Node 18+ (global `fetch`, no deps) | Same behavior as the Python one: resolve by id / steam / alias, then print. |

### Prerequisites

- **curl example:** `bash`, `curl`, and [`jq`](https://jqlang.github.io/jq/)
  (`brew install jq` / `apt install jq`).
- **Python example:** `python3` (3.9+). No `pip install` needed — pure standard
  library (`urllib`, `json`).
- **Node example:** Node **18 or newer** (uses the built-in global `fetch`). No
  `npm install` needed.

---

## Running them

```bash
# Bash
chmod +x curl/recent-matches.sh
./curl/recent-matches.sh 6174996

# Python
python3 python/fetch_recent_matches.py 6174996
python3 python/fetch_recent_matches.py steam:76561198029454731
python3 python/fetch_recent_matches.py "name:VIT | Hera"

# Node (18+)
node node/fetchRecentMatches.mjs 6174996
node node/fetchRecentMatches.mjs steam:76561198029454731
node node/fetchRecentMatches.mjs "name:VIT | Hera"
```

Sample output:

```
────────────────────────────────────────────────────────────
match 490347389   map: Glade.rms   type: 6   AUTOMATCH
started: 2026-07-05 19:29 UTC   finished: 2026-07-05 20:11 UTC
  team 0  LOSS  civ:49  rating 1412 -> 1397 (-15)  pomber (profile 6174996)
  team 1  WIN   civ:10  rating 1440 -> 1455 (+15)  Shnarf (profile 609169)
────────────────────────────────────────────────────────────
```

> Only **completed** matches come back from `getRecentMatchHistory`. There is
> no live / in-progress / spectate endpoint. To find games happening *right
> now*, poll the lobby feed `findAdvertisements` — see
> [`docs/02-live-lobbies.md`](../docs/02-live-lobbies.md).

---

## How the resolution works (and why it's two steps)

There is **no dedicated player-lookup endpoint**. To go from a Steam account or
an in-game name to the integer `profile_id` these APIs actually key on:

1. Call `getPersonalStat` with **one** identifier type:
   - `profile_names=["/steam/<SteamID64>"]`, or
   - `aliases=["<exact, case-sensitive name>"]`.
2. Read `profile_id` out of `statGroups[].members[]` in the response.
3. Use `profile_ids=[<id>]` for every subsequent call.

The Python and Node examples do this for you (`steam:` / `name:` prefixes); the
curl example takes the `profile_id` directly.

### Finding your own `profile_id`

Any of these work:

- Look yourself up by exact in-game name:
  `python3 python/fetch_recent_matches.py "name:YourExactName"` — it prints the
  resolved `profile_id`.
- Or by SteamID64 (get yours from your Steam profile URL via
  [steamid.io](https://steamid.io/)):
  `python3 python/fetch_recent_matches.py steam:7656119...`.
- Or copy it from the URL of your profile on a fan site such as
  [aoe2insights.com](https://www.aoe2insights.com/) or
  [aoe2companion](https://www.aoe2companion.com/).

The default `profile_id` baked into the examples (`6174996`) is a real,
active-ranked account so the scripts show output out of the box.

> **One identifier type per request.** Mixing `profile_ids`, `profile_names`,
> and `aliases` in a single call is undefined behavior on the backend — pick
> one.

---

## Etiquette (please read)

These endpoints are unauthenticated, but they're the **live game backend**.
Don't hammer them.

- **Cache everything.** Ingest once, serve from your own store. Never proxy
  user traffic straight through to the backend.
- **Stay in the single digits of requests/sec.** LibreMatch documents a ceiling
  around ~50 req/s; the community norm is far below that.
- **Back off** exponentially on `429` and `5xx` (all three examples already
  do). Respect `Retry-After`.
- **Send an identifying `User-Agent`** (all three examples do) so operators can
  reach you. **Never** spoof the game client or a browser.

For the full etiquette write-up and how to build a durable ingest pipeline, see
[`docs/07-build-your-own.md`](../docs/07-build-your-own.md). For the API details
these examples rely on, see
[`docs/01-worldsedge-relic-link.md`](../docs/01-worldsedge-relic-link.md).
