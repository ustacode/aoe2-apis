# 05 · Official Sources & the Legal / ToS Reality

> ⚠️ **Unofficial & undocumented.** Everything catalogued in this repo — including the "community API" this page discusses — is a set of **reverse-engineered, undocumented endpoints** that are the game client's own internal backend. They are **not** an official product, carry **no** stability or support guarantee, and **can change or break without notice**. This page is the honest, non-alarmist read on what's official, what isn't, and how to build without getting yourself (or the community's access) into trouble.

This is the "read before you ship" page. It covers the small amount that is genuinely official, the plain fact that there is **no** official public API, the ToS/EULA gray zone, why scraping a *fan site* is a different risk than hitting the raw backend, the cautionary tale of aoe2.net, and a concrete etiquette checklist.

---

## 1. What's actually official

There are exactly two official artifacts, and neither is a supported API.

### 1a. The human leaderboard UI

- **https://www.ageofempires.com/stats/ageiide/** — the official World's Edge ranked leaderboard page.

It's a client-side app: Rank, player, current Elo, highest Elo, win rate, wins, losses, current streak, total games, filterable by game mode (Random Map 1v1, Team RM, Empire Wars, Team EW, Death Match, Team DM, Return of Rome), by region (Global, Europe, Middle East, Asia, North America, South America, Oceania, Africa), and by input (All Inputs vs. Controller Only).

This is a **web page for humans**, not a documented data feed. The rows it renders come from the same World's Edge backend documented in **[01-worldsedge-relic-link.md](01-worldsedge-relic-link.md)** — the official site is effectively a thin client over that same internal API.

### 1b. The one cited official-host endpoint

There is a `stats.ageofempires.com` host that fronts aggregate stats. The single concrete, repeatedly-cited path is:

```
https://stats.ageofempires.com/api/AgeII/GetGlobalStats
```

**Honest caveats:**

- This returns **global aggregates** (civ-level / global stats), **not** the per-player leaderboard rows. The leaderboard rows themselves come from the same World's Edge backend as everything else.
- It is **undocumented**. It's cited in community forum discussion, not in any published API reference, and has been reported to be intermittently non-functional.
- A full, authoritative list of every XHR the `ageofempires.com/stats` page fires would require a live browser/devtools capture. Treat `GetGlobalStats` as *the one confirmed official-host endpoint* and treat the World's Edge `/community/leaderboard/...` endpoints as the real leaderboard/match source.

---

## 2. There is no official public API (2026)

State it plainly: **as of 2026 there is no official, documented, supported public API or developer program for Age of Empires II (or the other AoE titles) match/leaderboard data.**

The evidence:

- The official AoE forums carry a **standing community request thread** asking for an official data API — with **no** World's Edge commitment and no developer response.
- The long-running "AoE 2 DE — API?" thread reaches the same conclusion: no official public API exists; community tools reverse-engineer the game's own internal calls (the classic method being a proxy that watches what the game client requests).
- Every tool the community relies on — aoe2.net (historically), [aoe2insights](https://www.aoe2insights.com/), [aoestats.io](https://aoestats.io/), [aoe4world](https://aoe4world.com/), [LibreMatch](https://github.com/librematch) — is built on **undocumented, internal, reverse-engineered endpoints**, not on an official program.

Official data access begins and ends at the human-facing `ageofempires.com/stats/` site. There is no published ToS grant, no API-key issuance, and no docs portal. If you want to actually build, see **[07-build-your-own.md](07-build-your-own.md)**.

---

## 3. The ToS / EULA gray zone

We are not lawyers and this is not legal advice — but here is the honest lay of the land.

**Using an internal backend.** The World's Edge `/community/...` endpoints are the game's own online backend. Because they're undocumented and internal, their use by third parties is **not affirmatively permitted** anywhere. Automated access to an internal game service — and especially **redistributing** the data it returns — sits in a **gray-to-adverse** zone under the kind of "no unauthorized access / no automated data collection" clauses that are standard in game EULAs and service ToS. There is no AoE-specific ToS text that names this API and grants access; the risk is inferred from the *absence* of any grant plus ordinary game-service terms.

**Redistribution is a separate risk from access.** Fetching the data is one thing; re-publishing it (an API of your own, bulk dumps, a stats site) is a second, independent exposure. Read the two as distinct decisions.

**The read-only nature helps but doesn't immunize you.** The stats/leaderboard endpoints need **no** authentication — you aren't defeating a login or an access control (see [01-worldsedge-relic-link.md](01-worldsedge-relic-link.md)). That's meaningfully less adversarial than cracking auth, but it does **not** by itself make redistribution ToS-clean.

**Bottom line:** the whole ecosystem runs on an API that is best described as **tolerated, not sanctioned**. The prevailing community posture — and a sensible one — is *"don't give World's Edge a reason to lock it down."*

---

## 4. Scraping a *site* ≠ using the game data

An important and often-missed distinction:

> Building on **another site's** data (scraping [aoe2insights](https://www.aoe2insights.com/) or [aoe4world](https://aoe4world.com/)) can violate **that site's** terms even when the underlying game data is public.

- **[aoe4world](https://aoe4world.com/api) explicitly forbids bulk scraping/crawling** of its endpoints in its own published API rules (AoE4-only, but the etiquette is the community template — see §6).
- **[aoe2insights](https://www.aoe2insights.com/)** sits behind Cloudflare bot protection and exposes **no public API**. Its per-player data is fetched on demand via an "Update this profile" button; there is no supported bulk surface to consume.

The clean takeaway: **build on the *upstream* World's Edge backend, not on a fan site's front-end.** Consuming a fan site's private endpoints or scraping its pages layers *their* ToS on top of the game's — two problems instead of one — and is exactly the behavior those sites ask you not to do. If you need bulk historical data, the sanctioned-by-the-provider route is [aoestats.io](https://aoestats.io/api-info/)'s weekly Parquet dumps (see **[04-aggregators-and-libraries.md](04-aggregators-and-libraries.md)**).

---

## 5. The aoe2.net cautionary tale

For years, **aoe2.net** was *the* community API — nearly every third-party tool was built on it. Then, in **2022**, it went dark: "the developers changed something with the API," and it has since been permanently **sunset**. Its match-history and player-stats endpoints no longer work, and the old wrappers built against it are historical only.

Two things matter here, stated carefully:

- **What happened (verified):** the community consistently describes the 2022 outage as a consequence of the **internal Relic API changing out from under third parties**, followed by the maintainer sunsetting the service. It is a **fragility / access event**.
- **What did *not* happen (also worth stating honestly):** there is **no evidence of a formal cease-and-desist or lawsuit** against aoe2.net. Available primary sources point to (a) upstream API changes breaking it and (b) a maintainer wind-down — **not** a documented legal takedown. "Relic legally shut it down" should be treated as **unconfirmed rumor**, not fact.

The lesson the community actually took away wasn't "we'll get sued" — it was **"the pipeline is fragile, and relying on the raw internal API is a single point of failure."** That directly motivates the defensive architecture below.

---

## 6. Etiquette checklist (do this)

The community has a de-facto code of conduct, anchored by two hard reference points: **LibreMatch documents a ~50 req/s ceiling** on the community API, and **[aoe4world's published API rules](https://aoe4world.com/api)** are the clearest written statement of the norm. Follow all of it.

- ✅ **Cache / mirror everything. Ingest once, serve from your own store.** Never proxy a user's page-load straight through to the backend. Poll on a schedule, store the results, serve your users from your own DB/cache. This is the single most important rule — for resilience *and* to keep load off World's Edge.
- ✅ **Poll incrementally, never full-table.** Pull recent/updated slices and keep a watermark (aoe4world's model: `order=started_at&since=…` or `order=updated_at&updated_since=…`). Don't re-pull data you already have.
- ✅ **Stay far under the ~50 req/s ceiling.** That's a *don't-exceed*, not a target. A background ingester should run at **single-digit req/s or less**, with **exponential backoff on 429/5xx**.
- ✅ **Send an identifying, non-spoofed User-Agent.** Name your app and include contact info (a URL or email). **Never** spoof the game client or a browser — that's the fastest way to look adversarial and get blocked.
- ✅ **Isolate the fetch layer.** Hosts and payload shapes **have changed 3+ times in ~2 years** and will change again on patches (see [01-worldsedge-relic-link.md](01-worldsedge-relic-link.md) on the `reliclink → worldsedgelink → pb-live-releaseN` migration). Keep all backend access in one module so a host/schema change is a one-file fix.
- ✅ **Fail gracefully to cache.** When the backend is down, reshaped, or rate-limiting you, serve stale-but-valid cached data instead of erroring or hammering retries. Treat the whole pipeline as *tolerated, not guaranteed*.

---

## 7. Build defensively — the data flow

Never point user traffic at the backend. Ingest into your own store on a schedule, and serve every user request from **your** cache.

```mermaid
flowchart LR
    BE["World's Edge backend<br/>aoe-api.worldsedgelink.com<br/>(undocumented, internal)"]
    ING["Your ingester<br/>(scheduled poll · incremental<br/>· backoff · identifying UA)"]
    DB[("Your cache / DB<br/>(source of truth for users)")]
    APP["Your app / API"]
    USER(["Your users"])

    BE -->|"poll: single-digit req/s,<br/>well under ~50 req/s"| ING
    ING -->|"ingest once, store"| DB
    DB -->|"serve from cache<br/>(fail gracefully to stale data)"| APP
    APP --> USER

    USER -. "❌ never proxy user traffic<br/>straight to the backend" .-> BE

    linkStyle 4 stroke:#c0392b,stroke-width:2px,color:#c0392b
```

The dashed red path is the one to **never** build. Every user request should terminate at your own cache; only your scheduled ingester ever talks to World's Edge.

---

## Bottom line

- **No official public API or developer program exists for AoE2 in 2026.** The only official artifacts are the human UI at `ageofempires.com/stats/ageiide/` and the thin `stats.ageofempires.com/api/AgeII/GetGlobalStats` global-aggregates host.
- **The real data comes from an undocumented, internal World's Edge backend** — tolerated, not sanctioned. Using it and redistributing its data can conflict with the game EULA; scraping a *fan site* layers that site's terms on top.
- **aoe2.net's 2022 death is the proof of fragility** — an upstream-change/sunset event, with no evidence of a legal takedown.
- **So build defensively:** cache/mirror, poll incrementally under ~50 req/s, use an identifying non-spoofed User-Agent, isolate the fetch layer, and fail gracefully to cache.

---

### Sources

- [Age of Empires II: DE Leaderboards (official)](https://www.ageofempires.com/stats/ageiide/)
- [Age of Empires Stats hub (official)](https://www.ageofempires.com/stats/)
- [Forum: "Request: Please can we have an official data API"](https://forums.ageofempires.com/t/request-please-can-we-have-an-official-data-api/174939)
- [Forum: "AoE 2 DE - API?"](https://forums.ageofempires.com/t/aoe-2-de-api/53195)
- [LibreMatch wiki — community endpoints & rate limit](https://wiki.librematch.org/) · [GitHub org](https://github.com/librematch)
- [ageLANServer — Relic/World's Edge host migration timeline](https://github.com/luskaner/ageLANServer)
- [AoEZone: "aoe2.net gone" (2022 shutdown discussion)](https://aoezone.net/threads/ao2-net-gone.184380/)
- [AoE4 World API — community rate-limit / caching etiquette](https://aoe4world.com/api)
- [aoestats.io — API info (weekly Parquet dumps)](https://aoestats.io/api-info/)

---

**Next:** [06-ids-reference.md](06-ids-reference.md) · [07-build-your-own.md](07-build-your-own.md) · back to the [docs index](README.md)
