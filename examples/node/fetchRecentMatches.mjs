#!/usr/bin/env node
/**
 * fetchRecentMatches.mjs — recent completed AoE2:DE matches from the
 * World's Edge community API, using Node 18+ global fetch (no dependencies).
 *
 * This talks to the game client's own online backend (the "Relic Link" /
 * World's Edge community API). It is UNOFFICIAL, undocumented, and
 * reverse-engineered: endpoints and fields can change or vanish without
 * notice. Read endpoints need NO authentication.
 *
 * Be a good citizen: cache what you fetch, keep to single-digit requests/sec,
 * back off on 429/5xx, and send an identifying User-Agent (this script does).
 *
 * Deep dive on this API:  ../../docs/01-worldsedge-relic-link.md
 *
 * Usage:
 *   node fetchRecentMatches.mjs <profile_id>
 *   node fetchRecentMatches.mjs steam:76561198029454731
 *   node fetchRecentMatches.mjs name:Hera
 *
 * Examples:
 *   node fetchRecentMatches.mjs 6174996
 *   node fetchRecentMatches.mjs steam:76561197960287930
 *   node fetchRecentMatches.mjs "name:VIT | Hera"
 */

// --- Config -----------------------------------------------------------------

// Current host. If it ever stops responding, the legacy host still works and
// its TLS cert is now issued for *.worldsedgelink.com (proof of the migration):
//   const HOST = "https://aoe-api.reliclink.com";
const HOST = "https://aoe-api.worldsedgelink.com";
const BASE = `${HOST}/community/leaderboard`;

// title selects the game: age2 (this repo), age1, ror, age3, age4.
const TITLE = "age2";

// Identify yourself. Do NOT spoof the game client or a browser.
const USER_AGENT =
  "aoe2-apis-examples/1.0 (+https://github.com/; fetchRecentMatches.mjs)";

const TIMEOUT_MS = 30_000;

// --- HTTP -------------------------------------------------------------------

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/**
 * GET /community/leaderboard/<endpoint> and return parsed JSON.
 * Retries 429/5xx with exponential backoff; throws a clear Error otherwise.
 */
async function apiGet(endpoint, params) {
  // title is required on essentially every call.
  const qs = new URLSearchParams({ title: TITLE, ...params });
  const url = `${BASE}/${endpoint}?${qs.toString()}`;

  let backoff = 2000;
  let lastErr;
  for (let attempt = 0; attempt < 4; attempt++) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
    try {
      const res = await fetch(url, {
        headers: { "User-Agent": USER_AGENT, Accept: "application/json" },
        signal: ctrl.signal,
      });

      if (res.status === 429) {
        const retryAfter = Number(res.headers.get("retry-after"));
        const wait = Number.isFinite(retryAfter) && retryAfter > 0 ? retryAfter * 1000 : backoff;
        process.stderr.write(
          `[warn] 429 Too Many Requests — backing off ${Math.round(wait / 1000)}s ` +
            `(attempt ${attempt + 1}/4). Slow down and cache!\n`,
        );
        await sleep(wait);
        backoff *= 2;
        lastErr = new Error("429 Too Many Requests");
        continue;
      }
      if (res.status >= 500) {
        process.stderr.write(`[warn] HTTP ${res.status} — retry in ${Math.round(backoff / 1000)}s\n`);
        await sleep(backoff);
        backoff *= 2;
        lastErr = new Error(`HTTP ${res.status}`);
        continue;
      }
      if (!res.ok) {
        throw new Error(`HTTP ${res.status} from ${endpoint}: ${res.statusText}`);
      }

      const payload = await res.json();
      // Every response carries result.code; 0 == SUCCESS.
      if (payload?.result?.code !== 0) {
        throw new Error(
          `${endpoint} API error: code=${payload?.result?.code} ` +
            `message=${JSON.stringify(payload?.result?.message)}`,
        );
      }
      return payload;
    } catch (err) {
      // Abort/network errors are retryable; API-code errors are not.
      if (err.name === "AbortError" || err.code === "ENOTFOUND" || err.cause) {
        process.stderr.write(`[warn] network error (${err.message}) — retry in ${Math.round(backoff / 1000)}s\n`);
        await sleep(backoff);
        backoff *= 2;
        lastErr = err;
        continue;
      }
      throw err;
    } finally {
      clearTimeout(timer);
    }
  }
  throw new Error(`${endpoint} failed after retries: ${lastErr?.message ?? "unknown"}`);
}

// --- Identity resolution ----------------------------------------------------
// There is no dedicated lookup endpoint. Call getPersonalStat with either a
// steam name or an alias, then read profile_id out of statGroups[].members[].
// Use only ONE identifier type per request.

async function resolveBySteam(steamId64) {
  const name = `/steam/${steamId64}`;
  const data = await apiGet("getPersonalStat", { profile_names: JSON.stringify([name]) });
  return firstProfileId(data, name);
}

async function resolveByAlias(alias) {
  // EXACT, case-sensitive in-game name.
  const data = await apiGet("getPersonalStat", { aliases: JSON.stringify([alias]) });
  return firstProfileId(data, alias);
}

function firstProfileId(data, needle) {
  for (const group of data.statGroups ?? []) {
    for (const member of group.members ?? []) {
      return Number(member.profile_id);
    }
  }
  throw new Error(`No player found for ${JSON.stringify(needle)} (unknown or renamed?)`);
}

// --- Recent matches ---------------------------------------------------------

async function fetchRecent(profileId) {
  // Only COMPLETED matches are returned — there is NO live/in-progress feed.
  return apiGet("getRecentMatchHistory", { profile_ids: JSON.stringify([profileId]) });
}

// --- Pretty printing --------------------------------------------------------

function fmtTs(epoch) {
  if (!epoch) return "—";
  return new Date(epoch * 1000).toISOString().replace("T", " ").slice(0, 16) + " UTC";
}

function printRecent(data, limit = 5) {
  // profile_id -> alias (display name) from profiles[]
  const names = new Map((data.profiles ?? []).map((p) => [p.profile_id, p.alias ?? "?"]));

  const matches = [...(data.matchHistoryStats ?? [])].sort(
    (a, b) => (b.completiontime ?? 0) - (a.completiontime ?? 0),
  );
  if (matches.length === 0) {
    console.log("No recent matches found.");
    return;
  }

  const bar = "─".repeat(60);
  for (const m of matches.slice(0, limit)) {
    // profile_id -> matchhistorymember row (has old/new rating)
    const members = new Map((m.matchhistorymember ?? []).map((mm) => [mm.profile_id, mm]));

    console.log(bar);
    console.log(
      `match ${m.id}   map: ${m.mapname}   type: ${m.matchtype_id}   ${m.description}`,
    );
    console.log(`started: ${fmtTs(m.startgametime)}   finished: ${fmtTs(m.completiontime)}`);

    const results = [...(m.matchhistoryreportresults ?? [])].sort(
      (a, b) => (a.teamid - b.teamid) || (a.profile_id - b.profile_id),
    );
    for (const r of results) {
      const alias = names.get(r.profile_id) ?? "?";
      const mm = members.get(r.profile_id) ?? {};
      let rating = "rating —";
      if (mm.oldrating != null && mm.newrating != null) {
        const delta = mm.newrating - mm.oldrating;
        const sign = delta >= 0 ? `+${delta}` : `${delta}`;
        rating = `rating ${mm.oldrating} -> ${mm.newrating} (${sign})`;
      }
      const outcome = r.resulttype === 1 ? "WIN " : "LOSS";
      console.log(
        `  team ${r.teamid}  ${outcome}  civ:${r.civilization_id}  ${rating}  ` +
          `${alias} (profile ${r.profile_id})`,
      );
    }
  }
  console.log(bar);
}

// --- CLI --------------------------------------------------------------------

async function resolveArg(arg) {
  if (arg.startsWith("steam:")) return resolveBySteam(arg.slice("steam:".length));
  if (arg.startsWith("name:")) return resolveByAlias(arg.slice("name:".length));
  if (/^\d+$/.test(arg)) return Number(arg);
  throw new Error(
    `Cannot parse ${JSON.stringify(arg)}. Use a numeric profile_id, ` +
      `steam:<SteamID64>, or name:<Alias>.`,
  );
}

async function main() {
  const arg = process.argv[2];
  if (!arg) {
    process.stderr.write(
      "Usage: node fetchRecentMatches.mjs <profile_id | steam:ID64 | name:Alias>\n",
    );
    process.exit(2);
  }

  try {
    const profileId = await resolveArg(arg);
    if (!/^\d+$/.test(arg)) console.log(`Resolved ${arg} -> profile_id ${profileId}\n`);
    const data = await fetchRecent(profileId);
    printRecent(data);
  } catch (err) {
    process.stderr.write(`Error: ${err.message}\n`);
    process.exit(1);
  }
}

main();
