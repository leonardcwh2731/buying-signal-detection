# Architecture

## Flow

```mermaid
flowchart TD
    subgraph Select
        POOL[(Ranked contact pool)] --> WIN[select_window<br/>top N, Tier A/B/C]
        WIN --> GUARD{should_refresh<br/>for every contact?}
        GUARD -- no --> FAIL[AssertionError:<br/>window shrank]
    end

    subgraph Detect["Detect (per contact)"]
        GUARD -- yes --> PROF[sources.positions] --> MOVES[job_moves.detect_job_moves]
        GUARD -- yes --> POSTS[sources.posts] --> PS[posts_news.post_signals]
    end

    subgraph Company["Detect (once per company per run)"]
        GUARD -- yes --> CACHE{in company cache?}
        CACHE -- no --> NEWS[sources.news] --> NS[posts_news.news_signals]
        CACHE -- no --> JOBS[sources.jobs] --> HS[hiring.hiring_signals]
        CACHE -- no --> SITE[sources.site_pages] --> DIFF[site_changes.diff_snapshots] --> CLS[classifier] --> SS[site_signals]
    end

    MOVES & PS & NS & HS & SS --> MERGE[merge with stored signals<br/>by signal key]
    MERGE --> PRUNE[job_moves.prune_stale_job_signals]
    PRUNE --> DEDUP[dedup.dedupe<br/>shortlist + judge + precedence]
    DEDUP --> BURN[burn.drop_burned]
    BURN --> FIT[function_fit.fits]
    FIT --> HOOK[hook.best_hook]
    HOOK --> OUT[Hook + reason per contact]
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
| `llm.py` | Optional Anthropic judge for duplicates (used only if `ANTHROPIC_API_KEY` is set). |

## Data flow and dates

Each signal carries two dates:

- `event_date`: when the thing happened (role start, post date, publish date, posting date).
- `detected_on`: when the refresh saw it.

Every recency rule reads `event_date`. Using the detection date is how an old role ends up described as "just started": the system noticed it today, so it looks new.

## Windows (example values)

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
| Profiles, posts, jobs | LinkedIn data API | `FixtureSources` |
| News | News search feed plus an LLM event classifier | Fixture articles plus `KeywordNewsClassifier` |
| Website | Static fetch, escalating to a headless browser for script-only pages | Static snapshots only |
| Duplicate judge | Small LLM call on shortlisted pairs | `RuleJudge` (or `AnthropicJudge` if a key is set) |
| Storage | Postgres | In-memory objects and SQLite |
| Window | top 100 daily, whole reachable roster weekly | top 10 in the demo |
