# Architecture

## Flow

```mermaid
%%{init: {"htmlLabels": false, "flowchart": {"htmlLabels": false}}}%%
flowchart TD
    subgraph Select["Pick people"]
        POOL[("Ranked<br/>contacts")] --> WIN["Buyers first<br/>from tiers<br/>A to C"]
        WIN --> GUARD{"Any contact<br/>left out?"}
        GUARD -->|"yes"| FAIL["Stop the run"]
    end

    subgraph Detect["Each contact"]
        GUARD -->|"no"| PROF["Check job<br/>changes<br/>(RapidAPI)"]
        GUARD -->|"no"| POSTS["Read their<br/>posts<br/>(RapidAPI)"]
    end

    subgraph Company["Once per<br/>company"]
        GUARD -->|"no"| CACHE{"Company seen<br/>this run?"}
        CACHE -->|"no"| NEWS["Find news<br/>(Google<br/>News, Apify)"]
        CACHE -->|"no"| JOBS["Find job<br/>openings<br/>(RapidAPI)"]
    end

    PROF & POSTS & NEWS & JOBS --> MERGE["Add saved<br/>signals"]
    MERGE --> PRUNE["Drop stale<br/>job moves"]
    PRUNE --> DEDUP["Remove<br/>duplicates<br/>(Claude)"]
    DEDUP --> BURN["Drop signals<br/>already used"]
    BURN --> FIT["Keep news<br/>that fits<br/>the role"]
    FIT --> HOOK["Pick the<br/>best hook"]
    HOOK --> OUT["Hook and<br/>reason per<br/>contact"]
    OUT -.->|"on send"| LEDGER[("Used-signal<br/>list")]
    LEDGER -.-> BURN
```

The website-change step (`site_changes.py`) is not in this diagram: production retired it on
2026-09-28. The demo still runs it as a worked example. In production the duplicate, used-signal,
role-fit and hook steps run when a digest is built, not during the refresh.

## Modules

| Module | Responsibility |
|---|---|
| `models.py` | `Contact`, `Position`, `Signal`, `Hook`. `Signal.key()` is the stable identity used by merge and burn. |
| `sources.py` | `SignalSources` protocol and `FixtureSources` mock (reads `data/sample/`, counts calls). |
| `job_moves.py` | Job change / promotion / new role from the position list; stale pruning. |
| `posts_news.py` | Original recent posts; news with an event classifier and title dedup. |
| `hiring.py` | Job postings: recency floor, country gate, relevance ranking, department. |
| `site_changes.py` | Snapshot diff (set and text modes), redesign guard, classifier, promotion gate. |
| `dedup.py` | Cross-source duplicate shortlist, judge protocol, precedence of which copy survives. |
| `function_fit.py` | Title to function lane; which news, hiring and website signals fit which lane. |
| `burn.py` | SQLite burn ledger and `drop_burned`. |
| `hook.py` | Scoring by type and age; best hook with a readable reason. |
| `refresh.py` | The refresh run: window, company cache, per-contact pipeline, report. |
| `adapters/rapidapi_linkedin.py` | RapidAPI Professional Network Data API: profile positions, posts, company jobs; shared 300/min token bucket. |
| `adapters/apify_google_news.py` | Google News RSS through an Apify actor; at most 4 concurrent runs, one retry on 402. |
| `adapters/site_fetcher.py` | Static fetch, escalating to headless Chromium (Playwright) for JS shells. |
| `adapters/claude.py` | Claude duplicate judge and website-change classifier; used only if `ANTHROPIC_API_KEY` is set. |
| `adapters/live_sources.py` | `SignalSources` wired to the real adapters. Never used by the demo or tests. |

## Data flow and dates

Each signal carries two dates:

- `event_date`: when the thing happened (role start, post date, publish date, posting date).
- `detected_on`: when the refresh saw it.

Every recency rule reads `event_date`. Using the detection date is how an old role ends up described as "just started": the system noticed it today, so it looks new.

## Windows (production values)

| Rule | Window |
|---|---|
| New job move detected | role started in the last 90 days |
| Stored job move kept | role started in the last 183 days |
| Post | last 7 days, originals only, from the 5 most recent posts; at most 2 shown (the demo uses 30 days) |
| News | last 7 days |
| Job posting | last 45 days, same country, max 3 |
| Website text change (retired 2026-09-28) | at least 25 changed words or 8% of the page; over 80% is a redesign |
| Website listing change (retired 2026-09-28) | item set changed; over 70% turnover with 5+ items is a redesign |

## Production vs this repo

| Concern | Production | Here |
|---|---|---|
| Profiles, posts, jobs | RapidAPI Professional Network Data API, 20 threads, 300 req/min | `FixtureSources` (real: `adapters/rapidapi_linkedin.py`) |
| News | Google News RSS via an Apify actor (4 concurrent runs), LLM event classifier | Fixture articles plus `KeywordNewsClassifier` |
| Website | Retired 2026-09-28 (was a static fetch, then headless Chromium for JS shells) | Static snapshots only (real: `adapters/site_fetcher.py`) |
| Duplicate judge, site labels | Claude, only on shortlisted pairs (site labels retired with the website step) | `RuleJudge`, `RuleSiteClassifier` (real: `adapters/claude.py`) |
| Storage | Supabase Postgres | In-memory objects and SQLite |
| Window | whole digestible pool weekly; a daily top-100 run (buyers first, connectors top up) exists but is off by default | top 10 in the demo |
