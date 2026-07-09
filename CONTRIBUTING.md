# Contributing to aoe2-apis

> ⚠️ **This catalog documents UNOFFICIAL, undocumented, reverse-engineered community APIs** — mostly the Age of Empires II: DE game client's own online backend. Hosts, paths, params, and payloads change and break without notice. That's exactly *why* this repo exists, and it's why the golden rule below matters so much.

First off: thank you. 🎉 This is a **living catalog**. The whole point is that nobody should have to reverse-engineer the AoE2:DE data surface from scratch again — and that only works if the people who *do* rediscover something write it down here. A one-line correction, a freshly re-verified endpoint, a new civ ID — all of it is welcome and valuable.

You don't need to be an expert. If you found something confusing, fixing the docs so the next person isn't confused is a perfect first contribution.

---

## 🥇 The golden rule

**Verify endpoints live before documenting them, and record the date you verified.**

This catalog is only worth reading if people can trust it, and the backend genuinely changes underneath us (the whole `reliclink.com` → `worldsedgelink.com` → `pb-live-releaseN` migration happened while this ecosystem was being documented). So:

- **Test it yourself.** Actually send the request and look at the real response before you write it down. Don't transcribe an endpoint from a forum post or an old wrapper without hitting it live.
- **Date it.** Every claim that came from a live test gets a `Verified YYYY-MM-DD` (today's format, e.g. `Verified 2026-07-10`). No date = treat it as unverified.
- **Separate fact from guess.** If you're extrapolating (e.g. "this param probably works because it does on the CoH3 backend"), say so explicitly. Never dress up an inference as a tested fact.

A stale-but-honestly-labeled entry is fine. A confident-but-wrong entry is the thing we're trying to prevent.

---

## 🔬 How to add or verify an API

Here's the flow for adding a new endpoint/surface, or refreshing an existing one.

```mermaid
flowchart TD
  A["Found / suspect an API"] --> B["Send a real request<br/>(curl / httpie / browser)"]
  B --> C{"Got a valid,<br/>expected response?"}
  C -->|No| D["Note what actually happened<br/>(status, error, empty) — still useful"]
  C -->|Yes| E["Record: host, path, params,<br/>auth, response shape"]
  E --> F["Stamp: Verified YYYY-MM-DD"]
  D --> F
  F --> G["Mark VERIFIED vs INFERRED<br/>per claim"]
  G --> H["Update all three in sync:<br/>apis.yaml + README table + docs/*"]
  H --> I["Open a PR describing<br/>what you tested & when"]
```

**Step by step:**

1. **Reproduce it live.** Use the current host in your primary example:

   ```
   GET https://aoe-api.worldsedgelink.com/community/leaderboard/getAvailableLeaderboards?title=age2
   ```

   and mention the still-responding fallback where relevant:

   ```
   GET https://aoe-api.reliclink.com/community/leaderboard/getAvailableLeaderboards?title=age2
   ```

2. **Capture the essentials:** host, full path, every query param (and which are required), whether auth is needed (for read endpoints on this backend: it isn't), and the **response shape** — enough that a reader can predict the JSON without calling it.
3. **Stamp the date.** Add `Verified YYYY-MM-DD` next to the claim.
4. **Label each claim `VERIFIED` or `INFERRED`.** Most pages end with a short "verified vs inferred" note — keep that honest and up to date.
5. **Be a good citizen while testing** (see etiquette below). A few careful requests are all you need to verify something.

### Verified vs inferred — the labels we use

| Label | Means | Example |
|---|---|---|
| **VERIFIED** (dated) | You sent the request and saw the response, on the given date. | `getAvailableLeaderboards?title=age2` → `result.code=0`, ~16 leaderboards. *Verified 2026-07-10.* |
| **INFERRED** | Extrapolated from a sibling Relic title, an old wrapper, or reasoning — not directly tested here. | "`count` probably caps near 200, matching other Relic ladders." |

When in doubt, label it **INFERRED**. Downgrading a claim is never wrong; upgrading a guess to a fact without testing is the one thing to avoid.

---

## 🔄 Keep the three surfaces in sync

The catalog exists in three places, and a change to one usually means a change to the others. A PR that updates only one will feel incomplete to reviewers.

| Surface | Path | Role |
|---|---|---|
| Machine-readable list | [`apis.yaml`](apis.yaml) | The structured index — one entry per API. Keep field names and structure consistent with existing entries. |
| Human overview | [`README.md`](README.md) | The top-level table + pitch. New API → new row. |
| Deep dive | [`docs/*`](docs/README.md) | The full explanation. New surface → new section or page, cross-linked. |

**Checklist before you open a PR:**

- [ ] Endpoint tested live, with a `Verified YYYY-MM-DD` date.
- [ ] Each claim labeled VERIFIED or INFERRED.
- [ ] `apis.yaml` updated (or confirmed still accurate).
- [ ] `README.md` table updated (or confirmed still accurate).
- [ ] Relevant `docs/*` page updated, with working cross-links.
- [ ] Concrete, copy-pasteable request URL included, using the current host.
- [ ] Any new diagram is valid Mermaid (see below).

If a change legitimately only touches one surface (say, a typo fix in one doc), that's fine — the checklist is a prompt, not a gate.

---

## 🎨 Style & conventions

We aim for **clean, friendly, practical, skimmable** docs. Match what's already there.

- **GitHub-flavored Markdown.** Tasteful emoji as section markers is welcome in `README.md`; keep the deep-dive docs (`docs/01`–`07`) mostly clean.
- **Every page gets the banner.** A one-line blockquote near the top noting these are unofficial, undocumented, reverse-engineered community APIs that can change or break without notice. Don't ship a page without it.
- **Concrete over abstract.** Prefer a real, copy-pasteable request URL over prose describing one. Use the current host `aoe-api.worldsedgelink.com` in primary examples and mention the `reliclink.com` fallback.
- **Cross-link generously** using relative paths (`02-live-lobbies.md`, `../README.md`, etc.), and link out to real source URLs (repos, wikis, upstream docs).
- **One identifier type per request** and the other hard-won rules belong *in the docs*, not just in reviewers' heads — if you learn a gotcha, write it down.
- **Don't invent.** No endpoints, params, or fields that you haven't seen in a real response or a credible upstream source. If it's a guess, label it INFERRED.

### Mermaid diagram conventions

Diagrams use **GitHub-native Mermaid** in fenced ` ```mermaid ` blocks (GitHub renders them inline — no images to check in). Keep them correct and simple:

- Prefer `flowchart TD` / `flowchart LR` and `sequenceDiagram`. They cover almost everything here.
- **Use safe node IDs** (alphanumeric, no spaces): `A`, `L1`, `Read1`. Put the human text in the **label**.
- **Quote labels that contain special characters** — parentheses, slashes, colons, brackets, `.rms`, etc. — e.g. `A["who / civ / map (lagged)"]`. Unquoted special characters are the #1 cause of a broken render.
- Use `<br/>` for line breaks inside labels.
- Mentally parse it before committing: valid IDs, balanced quotes/brackets, no stray characters. A diagram that doesn't render is worse than no diagram.

Here's a minimal, correct template to copy:

```mermaid
flowchart LR
  A["Your client"] -->|"GET (no auth)"| B["aoe-api.worldsedgelink.com<br/>/community/leaderboard/..."]
  B --> C["JSON: result.code=0"]
```

---

## 🤝 Etiquette (also how you verify without causing harm)

The same etiquette we ask consumers to follow is the etiquette you use while testing for a PR:

- **Stay single-digit requests/second.** LibreMatch documents a ~50 req/s ceiling; that's a limit, not a target. Verifying an endpoint takes a handful of requests, not a scrape.
- **Send an identifying custom `User-Agent`.** Never spoof the game client or a browser. Something like `aoe2-apis-contributor/1.0 (github.com/…)` is perfect.
- **Cache what you get.** Don't re-hit the backend to re-read something you already saw.
- **Ingest-once, serve-from-your-own-store.** Never build anything that proxies user traffic straight to the backend.
- **Back off** (exponential) on `429` / `5xx`. If the backend pushes back, listen.

This keeps the community's access healthy — which is the whole reason the read endpoints are still open and unauthenticated.

---

## 💬 Tone

Write like you're helping a friend who's about to spend a weekend reverse-engineering this stuff. Be warm, be concrete, be honest about what you're not sure of. Assume good faith in reviews, and remember every contributor is doing this for free because they care about the game. 🏰

Thanks again for helping keep this catalog accurate and alive.
