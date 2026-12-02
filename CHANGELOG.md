# Changelog

Lessons from running the production version, anonymised. This repo is a clean rewrite of that logic.

## 2026-09-02: One happening, one line
The same event kept appearing two or three times on a contact's card: a launch covered by two outlets, or a "we're hiring" post next to the job posting for the same role. A word-overlap threshold could not separate these from genuinely different stories, so dedup became a cheap shortlist plus a judge, with a fixed rule for which copy survives.

## 2026-09-28: Website-change step retired; daily refresh off by default
The website-change step was removed from the refresh: most agency sites needed a headless browser to read, and that step drove memory kills and late runs. The daily top-100 refresh was kept but switched off by default, so the weekly run over the whole pool is the standing cadence.

## 2026-08-14: The employer's name is not a title match
Job postings were matched to a contact by shared title words. Every posting at a company shares the company's name, so unrelated roles at large employers matched on the name alone. Employer tokens no longer count toward relevance.

## 2026-08-12: Burn ledger
A prompt instruction not to reuse previous angles was not followed reliably: one contact's email opened on the same signal type 12 times. Signals used in a sent email are now recorded and withheld before ranking, permanently. Previews do not burn.

## 2026-08-11: Function fit
The follow-up path picked the freshest signal with no relevance test, and a piece of company news that had nothing to do with one contact's job became their hook. Signals now have to fit the contact's function lane. Adversity is not the test; relevance to the role is.

## 2026-07-25: Website diffs gated before classification
Website changes were added as a signal with a deterministic gate in front of the classifier, so template churn (copyright years, rotating quotes, site rebuilds) never reaches it. A redesign guard turns near-total turnover into one ignored verdict instead of dozens of false "new" items.

## 2026-07-24: Hiring signals
Added job postings as a company-level signal with a hard recency floor, a country gate and a department label. Stored postings are replaced on every refresh, because a filled role must not keep saying "they're hiring".

## 2026-06-02: Removed the age-based refresh cadence
A leftover per-tier "checked recently" gate sat on top of the ranked window and silently shrank the daily window from 100 contacts to as few as 19. The gate was removed and a runtime assertion now fails the run if any selected contact would be skipped.

## 2026-06-02: Moves are dated by role start
A different email domain was being read as a recent job change, and one contact who had held the same role for years was congratulated on a "new" role. Moves now come from the position list with the real start date, and stored move signals older than about six months are pruned.
