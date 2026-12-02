# Architecture

## Flow

```mermaid
flowchart TD
    subgraph Select
        POOL[("Ranked pool,<br/>Supabase Postgres")] --> WIN["select_window<br/>buyers first, Tier<br/>A/B/C"]
        WIN --> GUARD{should_refresh<br/>for every contact?}
        GUARD -- no --> FAIL[AssertionError:<br/>window shrank]
    end

    subgraph Detect["Detect (per contact)"]
        GUARD -- yes --> PROF["RapidAPI LinkedIn<br/>profile"] --> MOVES["job_moves.detect_job_moves"]
        GUARD -- yes --> POSTS["RapidAPI LinkedIn<br/>posts"] --> PS["posts_news.post_signals"]
    end

    subgraph Company["Detect (once per<br/>company per run)"]
        GUARD -- yes --> CACHE{in company cache?}
        CACHE -- no --> NEWS["Google News RSS via<br/>Apify"] --> NS["posts_news.news_signals"]
        CACHE -- no --> JOBS["RapidAPI company<br/>jobs"] --> HS["hiring.hiring_signals"]
        CACHE -- no --> SITE["Static fetch,<br/>Playwright if JS<br/>shell"] --> DIFF["site_changes.diff_snapshots"] --> CLS[Claude classifier] --> SS[site_signals]
    end

    MOVES & PS & NS & HS & SS --> MERGE["merge with stored<br/>signals<br/>by signal key"]
    MERGE --> PRUNE["job_moves.prune_stale_job_signals"]
    PRUNE --> DEDUP["dedup.dedupe<br/>shortlist + Claude<br/>judge + precedence"]
    DEDUP --> BURN[burn.drop_burned]
    BURN --> FIT[function_fit.fits]
    FIT --> HOOK[hook.best_hook]
    HOOK --> OUT["Hook + reason per<br/>contact"]
    OUT -. on send .-> LEDGER[(BurnLedger, SQLite)]
    LEDGER -.-> BURN
```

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
| `refresh.py` | The daily run: window, company cache, per-contact pipeline, report. |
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
| Post | last 30 days, originals only, max 2 |
| News | last 7 days |
| Job posting | last 45 days, same country, max 3 |
| Website text change | at least 25 changed words or 8% of the page; over 80% is a redesign |
| Website listing change | item set changed; over 70% turnover with 5+ items is a redesign |

## Production vs this repo

| Concern | Production | Here |
|---|---|---|
| Profiles, posts, jobs | RapidAPI Professional Network Data API, 20 threads, 300 req/min | `FixtureSources` (real: `adapters/rapidapi_linkedin.py`) |
| News | Google News RSS via an Apify actor (4 concurrent runs), LLM event classifier | Fixture articles plus `KeywordNewsClassifier` |
| Website | Static fetch, then headless Chromium (Playwright) for JS shells | Static snapshots only (real: `adapters/site_fetcher.py`) |
| Duplicate judge, site labels | Claude, only on shortlisted pairs / significant diffs | `RuleJudge`, `RuleSiteClassifier` (real: `adapters/claude.py`) |
| Storage | Supabase Postgres | In-memory objects and SQLite |
| Window | top 100 digestible contacts daily (buyers first, connectors top up), whole digestible pool weekly | top 10 in the demo |
