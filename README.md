# Buying Signal Detection: a current, believable reason to reach out to every dormant contact, every day

> Part of Relationship Digest, a system I built and run in production for B2B creative agencies. See the [hub repo](https://github.com/leonardcwh2731/relationship-digest).

## The problem

An agency founder has hundreds of past clients and contacts who have gone quiet. Writing to them "just to catch up" gets ignored; writing about something that actually happened to them this week gets answered. But most raw signals are stale, the same story arrives from three sources, and a lot of company news has nothing to do with the person's job (a CFO does not care that the company hired a designer). And once a signal has been used in an email, using it again makes the next email read like a copy of the last one.

## What this does

- **Refreshes** a ranked window of contacts every day and turns profile, post, news, job and website data into typed, dated signals.
- **Prunes** job-change signals that are provably older than about six months, and dates every move by the real role start date, never by when we noticed it.
- **Removes duplicates** across sources: one product launch covered by two outlets, or a "we're hiring" post plus the job posting for the same role, shows up once.
- **Rejects signals that do not fit the person's role**, then picks one best hook per contact with a plain-English reason.
- **Burns** every signal used in a sent email so it is never offered for that contact again.

## How it works

```mermaid
flowchart LR
    R[(Ranked contact pool<br/>Supabase Postgres)] --> W["Select window<br/>buyers first,<br/>connectors top up"]
    W --> P["RapidAPI LinkedIn<br/>profile:<br/>job change /<br/>promotion / new role"]
    W --> L["RapidAPI LinkedIn<br/>posts"]
    W --> C{Company already<br/>fetched this run?}
    C -- no --> N["Google News RSS via<br/>Apify:<br/>classify, dedupe<br/>titles"]
    C -- no --> J["RapidAPI company<br/>jobs:<br/>recency, country,<br/>dept"]
    C -- no --> S["Website: static<br/>fetch, Playwright<br/>for JS shells;<br/>snapshot diff"]
    P & L & N & J & S --> M["Merge with stored<br/>signals"]
    M --> X[Prune stale moves]
    X --> D["Cross-source dedup<br/>shortlist + Claude<br/>judge"]
    D --> B[Drop burned signals]
    B --> F[Function fit<br/>vs job title]
    F --> H[Best hook + reason]
    H -- email sent --> BL[(Burn ledger)]
    BL --> B
```

1. **Window.** Production refreshes the top 100 digestible contacts every day (buyers first, connectors top up the window) and the whole digestible pool once a week. Every selected contact is refreshed; Tier E (do not contact) is the only exclusion. A runtime assertion fails the run if any selected contact would be skipped.
2. **Detect.** Job moves come from the LinkedIn position list and its start dates; posts must be original and recent (RapidAPI Professional Network Data API, 20 worker threads sharing one 300 requests/minute limiter). News comes from a Google News RSS search run through an Apify actor (capped at 4 concurrent runs). Job postings come from the same RapidAPI account. Websites are fetched statically first and rendered in headless Chromium (Playwright) only when the page is a JavaScript shell. News, jobs and website diffs are company-level, so each is fetched once per company per run.
3. **Clean.** Stored move signals older than the freshness window are pruned. Duplicates are shortlisted cheaply (same link, a job title quoted in a post, word overlap) and confirmed by Claude; the most first-party copy survives. Website diffs that pass the deterministic gate are labelled by Claude.
4. **Choose.** Burned and unfit signals are removed before scoring, so they cannot win. The rest are scored by type and age, and the top one becomes the hook. No usable signal is a valid result: the email then leans on shared history.

More detail in [docs/architecture.md](docs/architecture.md).

## Results in production

- Signals tracked across **25,000 contacts**, refreshed daily for each client's top 100 and weekly for the whole digestible pool.
- Before the burn ledger, the same signal type opened one contact's email **12 times**. The burn ledger now withholds a used signal, so nothing downstream can pick it again.
- An age-based "checked recently" gate once shrank the daily window from **100 to as few as 19** contacts without any error. The gate was removed and the runtime assertion added; it is pinned by a test here.

## Run it in 2 minutes

```bash
pip install -e . && python examples/run_demo.py
```

No keys needed: every source is a fixture-backed mock by default. The real adapters live in `src/buying_signals/adapters/` and switch on only when you wire them in with keys from `.env`. The demo runs on synthetic fixtures (`python scripts/make_sample_data.py` regenerates them). Trimmed output:

```text
Buying-signal refresh demo  |  today = 2026-03-16  |  13 contacts
Window: top 10 reachable contacts by rank (buyers first, connectors top up; 3 left out: Tier D/E or past the window). All 10 refreshed; no age-based skips.

Website diffs (static snapshots)
--------------------------------
  lumengoods.example.com/work                    1 signal(s)        1 added, 0 removed, 0 role changes
  tallgrassoutdoor.example.com/about             no signal          noise: 2 words changed (4%)
  orchardlanestudio.example.com/team             2 signal(s)        1 added, 0 removed, 1 role changes
  orchardlanestudio.example.com/services         redesign, ignored  redesign: 100% of items replaced

Rules that fired
----------------
  [duplicate] Kristin Davis: dropped company_news 'First look: the Arc trail stove...'
              same story as company_news 'Lumen Goods launches the Arc trail...'
  [unfit]     Kristin Davis: Financial Result news is not a hook for a marketing role
  [unfit]     Kristin Davis: an engineering job opening is not a hook for a marketing role
  [unfit]     Janet Cooper: a marketing job opening is not a hook for a finance role
  [stale]     Sarah Boone: dropped stored job_change (2024-01-06): Joined Tallgrass Outdoor as Art Director
  [duplicate] Katrina Doyle: dropped linkedin_post 'We're hiring a Senior Brand...'
              same story as hiring 'Hiring: Senior Brand Designer...'
  [stale]     Mary Stewart: dropped stored promotion (undated): Promoted to Sales Director (undated)

  Company lookups: news 8x, jobs 8x, site 8x for 10 contacts (once per company, not per contact)

Best hook per contact, day 1
----------------------------
  0.79  Sarah Boone (Art Director, Tallgrass Outdoor)
        -> Job change, 20d ago: Joined Harbor & Pine as Creative Director (was at Tallgrass Outdoor)
  0.61  Cassandra Mendez (CEO, Orchard Lane Studio)
        -> Their post, 2d ago: Ten years of Orchard Lane Studio this month. Thank you to every...
  0.60  Kristin Davis (Director of Marketing, Lumen Goods)
        -> Promotion, 40d ago: Promoted from Director of Marketing to VP Marketing at Lumen Goods
  0.40  Janet Cooper (Chief Financial Officer, Lumen Goods)
        -> Company news (Financial Result), 3d ago: Lumen Goods reports Q4 revenue up 18%
  0.00  Mary Stewart (Sales Director, Quarry Point Logistics)
        -> no fresh signal; lean on shared history

Day 2: hooks for the contacts we just emailed
---------------------------------------------
  Kristin Davis (Director of Marketing, Lumen Goods)
        -> Website change (new_work), 1d ago: Added case study: Arc stove launch film
  Sarah Boone (Art Director, Tallgrass Outdoor)
        -> no fresh signal (1 already used in a sent email); lean on shared history
```

All names, companies and domains above are synthetic.

## Design decisions

- **The window is the throttle, not a per-contact cadence.** Simpler to reason about and it cannot silently starve the next step; the cost is more API calls per day. [Details](docs/decisions.md#1-the-window-is-the-throttle)
- **Deterministic shortlist, then a judge, for duplicates.** Word overlap cannot tell "same launch, two outlets" from "two different quarterly reports", so a model decides, but only on shortlisted pairs and only able to drop what it was asked about. [Details](docs/decisions.md#3-dedup-is-a-shortlist-plus-a-judge)
- **Burn by withholding, on send only.** A prompt rule like "don't reuse angles" did not hold; removing the signal before anything can see it does. Previews never burn. [Details](docs/decisions.md#5-burn-by-withholding-on-send)

## What I'd do next

- Measure which signal types actually earn replies per role, and learn the type weights from that instead of setting them by hand.
- Store website snapshots with content hashes so a diff can be replayed and audited later.
- Add a weekly report of contacts that have had no usable hook for a month, so they can be moved to a different play.

## Stack

- **Python 3.9+**, standard library only at runtime; SQLite for the burn ledger here, **Supabase Postgres** in production.
- **RapidAPI Professional Network Data API**: LinkedIn profiles, posts and company jobs (`adapters/rapidapi_linkedin.py`, shared 300/min token bucket).
- **Apify** running a Google News RSS actor: company news (`adapters/apify_google_news.py`, 4 concurrent runs).
- **Playwright** (headless Chromium) for JavaScript-shell websites after a static fetch (`adapters/site_fetcher.py`).
- **Anthropic Claude** (Haiku) for the duplicate judge and website-change labels (`adapters/claude.py`).
- pytest, ruff, GitHub Actions, gitleaks.
