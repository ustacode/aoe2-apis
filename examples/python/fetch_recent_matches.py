#!/usr/bin/env python3
"""Fetch recent completed AoE2:DE matches from the World's Edge community API.

This talks to the game client's own online backend (the "Relic Link" /
World's Edge community API). It is UNOFFICIAL, undocumented, and
reverse-engineered: endpoints and fields can change or disappear without
notice. Read endpoints need NO authentication.

Please be a good citizen: cache what you fetch, keep to single-digit
requests/sec, back off on 429/5xx, and send an identifying User-Agent (this
script does). Never proxy live user traffic straight to the backend — ingest
once and serve from your own store.

Deep dive on this API:  ../../docs/01-worldsedge-relic-link.md

Pure standard library — no third-party dependencies (urllib + json).

Usage:
    python fetch_recent_matches.py <profile_id>
    python fetch_recent_matches.py steam:76561198029454731
    python fetch_recent_matches.py name:Hera

Examples:
    python fetch_recent_matches.py 6174996
    python fetch_recent_matches.py steam:76561197960287930
    python fetch_recent_matches.py "name:VIT | Hera"
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

# --- Config -----------------------------------------------------------------

# Current host. If it ever stops responding, the legacy host still works and
# its TLS cert is now issued for *.worldsedgelink.com (proof of the migration):
#   HOST = "https://aoe-api.reliclink.com"
HOST = "https://aoe-api.worldsedgelink.com"
BASE = f"{HOST}/community/leaderboard"

# title selects the game: age2 (this repo), age1, ror, age3, age4.
TITLE = "age2"

# Identify yourself. Do NOT spoof the game client or a browser.
USER_AGENT = "aoe2-apis-examples/1.0 (+https://github.com/; fetch_recent_matches.py)"

TIMEOUT = 30  # seconds


# --- HTTP -------------------------------------------------------------------


def _get(endpoint: str, params: dict) -> dict:
    """GET a /community/leaderboard/<endpoint> and return parsed JSON.

    Raises RuntimeError with a clear message on rate limiting / HTTP / API
    errors. Retries transient failures with exponential backoff.
    """
    # title is required on essentially every call.
    query = {"title": TITLE, **params}
    url = f"{BASE}/{endpoint}?{urlencode(query)}"

    backoff = 2.0
    last_err: Exception | None = None
    for attempt in range(4):
        req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        try:
            with urlopen(req, timeout=TIMEOUT) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            break
        except HTTPError as exc:
            if exc.code == 429:
                # Respect Retry-After when present.
                retry_after = exc.headers.get("Retry-After")
                wait = float(retry_after) if retry_after and retry_after.isdigit() else backoff
                sys.stderr.write(
                    f"[warn] 429 Too Many Requests — backing off {wait:.0f}s "
                    f"(attempt {attempt + 1}/4). Slow down and cache!\n"
                )
                time.sleep(wait)
                backoff *= 2
                last_err = exc
                continue
            if 500 <= exc.code < 600:
                sys.stderr.write(f"[warn] HTTP {exc.code} — retry in {backoff:.0f}s\n")
                time.sleep(backoff)
                backoff *= 2
                last_err = exc
                continue
            raise RuntimeError(f"HTTP {exc.code} from {endpoint}: {exc.reason}") from exc
        except URLError as exc:
            sys.stderr.write(f"[warn] network error ({exc.reason}) — retry in {backoff:.0f}s\n")
            time.sleep(backoff)
            backoff *= 2
            last_err = exc
            continue
    else:
        raise RuntimeError(f"{endpoint} failed after retries: {last_err}")

    # Every response carries result.code; 0 == SUCCESS.
    result = payload.get("result", {})
    if result.get("code") != 0:
        raise RuntimeError(
            f"{endpoint} API error: code={result.get('code')} "
            f"message={result.get('message')!r}"
        )
    return payload


# --- Identity resolution ----------------------------------------------------
# There is no dedicated lookup endpoint. Call getPersonalStat with either a
# steam name or an alias, then read the profile_id out of the response. Use
# only ONE identifier type per request.


def resolve_by_steam(steam_id64: str) -> int:
    """Resolve a SteamID64 to a Relic profile_id via getPersonalStat."""
    name = f"/steam/{steam_id64}"
    data = _get("getPersonalStat", {"profile_names": json.dumps([name])})
    return _first_profile_id(data, needle=name)


def resolve_by_alias(alias: str) -> int:
    """Resolve an EXACT (case-sensitive) in-game name to a profile_id."""
    data = _get("getPersonalStat", {"aliases": json.dumps([alias])})
    return _first_profile_id(data, needle=alias)


def _first_profile_id(data: dict, needle: str) -> int:
    """Pull a profile_id out of a getPersonalStat response.

    getPersonalStat returns statGroups[].members[] (each member has
    profile_id, name="/steam/<id64>", alias). We take the first member.
    """
    for group in data.get("statGroups", []):
        for member in group.get("members", []):
            return int(member["profile_id"])
    raise RuntimeError(f"No player found for {needle!r} (unknown or renamed?)")


# --- Recent matches ---------------------------------------------------------


def fetch_recent(profile_id: int) -> dict:
    """Fetch getRecentMatchHistory for a single profile_id.

    Only COMPLETED matches are returned — there is NO live/in-progress feed.
    """
    return _get("getRecentMatchHistory", {"profile_ids": json.dumps([profile_id])})


# --- Pretty printing --------------------------------------------------------


def _fmt_ts(epoch: int | None) -> str:
    if not epoch:
        return "—"
    return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def print_recent(data: dict, limit: int = 5) -> None:
    """Print the most recent matches with a per-player scoreboard.

    Rating changes live in matchhistorymember[] (join on profile_id); the civ
    is civilization_id; player display names are in profiles[].
    """
    # profile_id -> (alias, steam name)
    names = {
        p["profile_id"]: (p.get("alias", "?"), p.get("name", ""))
        for p in data.get("profiles", [])
    }

    matches = sorted(
        data.get("matchHistoryStats", []),
        key=lambda m: m.get("completiontime") or 0,
        reverse=True,
    )
    if not matches:
        print("No recent matches found.")
        return

    for m in matches[:limit]:
        # profile_id -> matchhistorymember row (has old/new rating)
        members = {mm["profile_id"]: mm for mm in m.get("matchhistorymember", [])}

        print("─" * 60)
        print(
            f"match {m['id']}   map: {m.get('mapname')}   "
            f"type: {m.get('matchtype_id')}   {m.get('description')}"
        )
        print(
            f"started: {_fmt_ts(m.get('startgametime'))}   "
            f"finished: {_fmt_ts(m.get('completiontime'))}"
        )

        results = sorted(
            m.get("matchhistoryreportresults", []),
            key=lambda r: (r.get("teamid", 0), r.get("profile_id", 0)),
        )
        for r in results:
            pid = r["profile_id"]
            alias, _steam = names.get(pid, ("?", ""))
            mm = members.get(pid, {})
            old, new = mm.get("oldrating"), mm.get("newrating")
            if old is not None and new is not None:
                delta = new - old
                rating = f"rating {old} -> {new} ({delta:+d})"
            else:
                rating = "rating —"
            outcome = "WIN " if r.get("resulttype") == 1 else "LOSS"
            print(
                f"  team {r.get('teamid')}  {outcome}  "
                f"civ:{r.get('civilization_id')}  {rating}  "
                f"{alias} (profile {pid})"
            )
    print("─" * 60)


# --- CLI --------------------------------------------------------------------


def resolve_arg(arg: str) -> int:
    """Turn a CLI argument into a profile_id.

    Accepts: <profile_id> | steam:<SteamID64> | name:<alias>
    """
    if arg.startswith("steam:"):
        return resolve_by_steam(arg[len("steam:"):])
    if arg.startswith("name:"):
        return resolve_by_alias(arg[len("name:"):])
    if arg.isdigit():
        return int(arg)
    raise SystemExit(
        f"Cannot parse {arg!r}. Use a numeric profile_id, "
        f"steam:<SteamID64>, or name:<Alias>."
    )


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        sys.stderr.write(__doc__ or "")
        sys.stderr.write("\nError: exactly one argument required.\n")
        return 2

    try:
        profile_id = resolve_arg(argv[1])
        if not argv[1].isdigit():
            print(f"Resolved {argv[1]} -> profile_id {profile_id}\n")
        data = fetch_recent(profile_id)
        print_recent(data)
    except RuntimeError as exc:
        sys.stderr.write(f"Error: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
