# Buying Signal Detection: a current, believable reason to reach out to every dormant contact

> Part of Relationship Digest, a system I built and run in production for B2B creative agencies. See the [hub repo](https://github.com/leonardcwh2731/relationship-digest).

## The problem

An agency founder has hundreds of past clients and contacts who have gone quiet. Writing to them "just to catch up" gets ignored; writing about something that actually happened to them this week gets answered. But most raw signals are stale, the same story arrives from three sources, and a lot of company news has nothing to do with the person's job (a CFO does not care that the company hired a designer). And once a signal has been used in an email, using it again makes the next email read like a copy of the last one.

## What this does

- **Refreshes** a ranked window of contacts and turns profile, post, news and job-opening data into typed, dated signals. (The demo also reads company websites; production retired that step, see below.)
- **Prunes** job-change signals that are provably older than about six months, and dates every move by the real role start date, never by when we noticed it.
- **Removes duplicates** across sources: one product launch covered by two outlets, or a "we're hiring" post plus the job posting for the same role, shows up once.
- **Rejects company news that does not fit the person's role**, then picks one best hook per contact with a plain-English reason.
- **Burns** every signal used in a sent email so it is never offered for that contact again.

## How it works

```mermaid
%%{init: {"htmlLabels": false, "flowchart": {"htmlLabels": false}}}%%
flowchart LR
    R[("Ranked<br/>contacts")] --> W["Pick the<br/>contacts,<br/>buyers first"]
    W --> P["Check job<br/>changes<br/>(RapidAPI)"]
    W --> L["Read their<br/>posts<br/>(RapidAPI)"]
    W --> C{"Company seen<br/>this run?"}
    C -->|"no"| N["Find news<br/>(Google<br/>News, Apify)"]
    C -->|"no"| J["Find job<br/>openings<br/>(RapidAPI)"]
    P & L & N & J --> M["Merge, drop<br/>stale job<br/>moves"]
    M --> D["Remove<br/>duplicates<br/>(Claude)"]
    D --> B["Drop used or<br/>off-role<br/>signals"]
    B --> H["Pick the<br/>best hook"]
    H -->|"email sent"| BL[("Used-signal<br/>list")]
    BL --> B
```

1. **Pick the contacts.** A weekly run refreshes every contact in the pool worth suggesting. A daily run over the top 100 (buyers first, people who can introduce others fill the rest) also exists, but it is switched off by default and turned on per client. Every picked contact is refreshed; only do-not-contact people (Tier E) are left out. The run stops if any picked contact would be skipped.
2. **Find signals.** Job changes come from the person's LinkedIn job history and start dates; posts must be their own and recent (both from RapidAPI, 20 workers sharing one limit of 300 requests a minute). News comes from a Google News search run through Apify (at most 4 at once). Job openings come from the same RapidAPI account. News and job openings belong to the company, so each is fetched once per company per run.
3. **Merge, drop stale job moves, remove duplicates.** Saved job-move signals older than the freshness window are dropped. Likely duplicates are flagged cheaply (same link, a job title quoted in a post, overlapping words) and confirmed by Claude; the copy closest to the source wins. In production the stale-move pruning runs during the refresh; duplicate removal and the steps below run when a digest is built.
4. **Drop used or off-role signals, pick the best hook.** Signals already used in an email, and company news that does not fit the person's role, are removed first, so they cannot win. In production the follow-up digest then takes the freshest remaining signal, and the daily digest hands the remaining signals to the drafting model, which chooses. The demo scores them by type and age instead. No usable signal is a fine result: the email then leans on shared history.

### Where the demo differs from production

- **Website changes:** the demo diffs company web pages and labels the changes. Production ran this step until 2026-09-28 and then retired it (most agency sites needed a headless browser, which cost memory and time). Its code here is kept as a worked example.
- **Role fit:** production applies the role-fit test to company news only. The demo also tests job openings and website changes, and lets executives take any company-level signal.
- **Hook choice:** see step 4.

More detail in [docs/architecture.md](docs/architecture.md).

## Results in production

- Signals tracked across **25,000 contacts**, refreshed by the weekly run across each client's pool of contacts worth suggesting.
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
- **Playwright** (headless Chromium) for JavaScript-shell websites after a static fetch (`adapters/site_fetcher.py`); used by the website-change step, which production retired.
- **Anthropic Claude** (Haiku) for the duplicate judge, plus the website-change labels in the demo (`adapters/claude.py`).
- pytest, ruff, GitHub Actions, gitleaks.
