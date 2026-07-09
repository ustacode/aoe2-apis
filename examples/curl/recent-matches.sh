#!/usr/bin/env bash
#
# recent-matches.sh — fetch recent COMPLETED matches for an AoE2:DE player
# from the World's Edge ("Relic Link") community backend.
#
# UNOFFICIAL / undocumented / reverse-engineered community API. It is the game
# client's own online backend. It can change or break without notice. There is
# no auth for read endpoints, but PLEASE be a good citizen: cache results, keep
# to single-digit requests/sec, and send an identifying User-Agent (below).
#
# Deep dive: ../../docs/01-worldsedge-relic-link.md
#
# Requirements: bash, curl, jq (https://jqlang.github.io/jq/)
# Make it executable:  chmod +x recent-matches.sh
# Run:                 ./recent-matches.sh [PROFILE_ID]
#   e.g.               ./recent-matches.sh 6174996
#
set -euo pipefail

# --- Config -----------------------------------------------------------------

# Current host. If it ever stops responding, the legacy host still works and
# its TLS cert is now issued for *.worldsedgelink.com (proof of the migration):
#   HOST="https://aoe-api.reliclink.com"
HOST="https://aoe-api.worldsedgelink.com"
BASE="${HOST}/community/leaderboard"

# title selects the game: age2 (this repo), age1, ror, age3, age4.
TITLE="age2"

# Identify yourself. Do NOT spoof the game client or a browser.
UA="aoe2-apis-examples/1.0 (+https://github.com/; curl recent-matches.sh)"

# Default profile_id is a well-known player; override via $1.
PROFILE_ID="${1:-6174996}"

# curl with sane defaults (fail on HTTP errors, retry transient 5xx, timeout).
_get() {
  curl -sS --fail-with-body \
    --retry 3 --retry-delay 2 --retry-connrefused \
    --max-time 30 \
    -A "$UA" \
    "$@"
}

# --- 1) getRecentMatchHistory ----------------------------------------------
# Only COMPLETED matches come back here — there is NO live/in-progress feed.
# Identifier options (use exactly ONE type per request):
#   profile_ids=[6174996]                         Relic integer id (used here)
#   profile_names=["/steam/76561198029454731"]    SteamID64 wrapped as /steam/
#   aliases=["Hera"]                              exact, case-sensitive name
#
# Rating changes live in matchhistorymember[] (join on profile_id); the civ is
# civilization_id. We join the two arrays below to print a readable scoreboard.

recent_matches() {
  local pid="$1"
  echo "==> getRecentMatchHistory  profile_id=${pid}  title=${TITLE}"
  echo

  # Brackets/quotes URL-encoded (%5B %5D %22) so strict clients are happy.
  _get -G "${BASE}/getRecentMatchHistory" \
      --data-urlencode "title=${TITLE}" \
      --data-urlencode "profile_ids=[${pid}]" \
  | jq -r --argjson limit 5 '
      # Fail loudly if the backend did not return SUCCESS (code 0).
      if .result.code != 0 then
        error("API error: \(.result.code) \(.result.message // "")")
      else . end
      | (.matchHistoryStats | sort_by(-.completiontime))[:$limit][]
      | . as $m
      # Build a profile_id -> alias lookup from the profiles[] array.
      | ($m | .matchhistorymember) as $members
      | "────────────────────────────────────────────────────────"
      , "match \($m.id)   map: \($m.mapname)   type: \($m.matchtype_id)   \($m.description)"
      , "started: \($m.startgametime | todate)   finished: \($m.completiontime | todate)"
      , ( $m.matchhistoryreportresults
          | sort_by(.teamid, .profile_id)[]
          | . as $r
          # find this players rating row in matchhistorymember[]
          | ($members[] | select(.profile_id == $r.profile_id)) as $mm
          | "  team \($r.teamid)  \(if $r.resulttype==1 then "WIN " else "LOSS" end)"
            + "  civ:\($r.civilization_id)"
            + "  rating \($mm.oldrating) -> \($mm.newrating)"
            + " (\($mm.newrating - $mm.oldrating | if . >= 0 then "+\(.)" else "\(.)" end))"
            + "  profile:\($r.profile_id)"
        )
    '
}

# The scoreboard above prints profile ids. To also show display names, we run a
# tiny second view that pulls aliases out of profiles[] and prints a legend.
alias_legend() {
  local pid="$1"
  _get -G "${BASE}/getRecentMatchHistory" \
      --data-urlencode "title=${TITLE}" \
      --data-urlencode "profile_ids=[${pid}]" \
  | jq -r '
      "Players seen (profile_id = alias, SteamID64):"
      , ( .profiles | sort_by(.alias | ascii_downcase)[]
          | "  \(.profile_id) = \(.alias)   \(.name)" )
    '
}

# --- 2) getAvailableLeaderboards (reference) --------------------------------
# Enumerate ladders + the matchtype/statgroup/civ/map id mappings. Run this to
# discover current leaderboard_id values (World's Edge adds ids over time).
#
#   available_leaderboards
available_leaderboards() {
  echo "==> getAvailableLeaderboards  title=${TITLE}"
  _get -G "${BASE}/getAvailableLeaderboards" \
      --data-urlencode "title=${TITLE}" \
  | jq -r '
      if .result.code != 0 then error("API error \(.result.code)") else . end
      | "leaderboards:"
      , ( .leaderboards | sort_by(.id)[]
          | "  id=\(.id)\t\(.name // .id)" )
    '
}

# --- 3) getLeaderBoard2 (reference) -----------------------------------------
# Ranked rows for one ladder.
#   leaderboard_id   which ladder (3 = 1v1 Random Map). Verify with #2 above.
#   sortBy           1 = by ELO, 0 = by wins
#   start / count    pagination window (count <= ~200)
#
#   top_ladder 3 10      # top 10 of the 1v1 Random Map ladder
top_ladder() {
  local lb_id="${1:-3}" n="${2:-10}"
  echo "==> getLeaderBoard2  leaderboard_id=${lb_id}  title=${TITLE}"
  _get -G "${BASE}/getLeaderBoard2" \
      --data-urlencode "title=${TITLE}" \
      --data-urlencode "leaderboard_id=${lb_id}" \
      --data-urlencode "sortBy=1" \
      --data-urlencode "start=1" \
      --data-urlencode "count=${n}" \
  | jq -r '
      if .result.code != 0 then error("API error \(.result.code)") else . end
      # Join statgroup members (names) onto the ranked stat rows.
      | (.statGroups | map({key: (.id|tostring), value: .members[0]}) | from_entries) as $sg
      | .leaderboardStats
      | sort_by(.rank)[]
      | "  #\(.rank)\trating \(.rating)\t\(.wins)W-\(.losses)L\t"
        + ($sg[.statgroup_id|tostring].alias // "?")
    '
}

# --- main -------------------------------------------------------------------

recent_matches "$PROFILE_ID"
echo
alias_legend "$PROFILE_ID"

# Uncomment to also run the reference examples:
# echo; available_leaderboards
# echo; top_ladder 3 10
