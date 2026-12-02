# Design decisions

## 1. The window is the throttle

**Decision.** Select the top N contacts by rank and refresh all of them, every run. No per-contact "checked recently, skip it" gate. Tier E is the only exclusion, and an assertion fails the run if any selected contact would be skipped.

**Why.** An earlier version kept a per-tier age cadence on top of the window. Nothing errored; the window just quietly shrank (in production, from 100 down to as few as 19), and the step that picks contacts was left with a thin, stale pool. A silent shrink is the worst failure mode because the output still looks normal.

**Production cadence.** The whole digestible pool weekly. A daily run over the top 100 digestible contacts (buyers first, connectors topping up the window) exists but is switched off by default and turned on per client.

**Trade-off.** More API calls per day than a cadence would make. The window size is the single knob for cost, which is easier to reason about than per-tier timers.

## 2. Date moves by role start, and prune what is provably old

**Decision.** Job change, promotion and new role come only from the position list, carry the role start date, and are pruned once that date is older than about six months. An undated stored signal falls back to the newest current role's start; if neither can be dated it is kept.

**Why.** A different email domain usually means a stale address, not a new job. Detection date is worse: it makes a years-old role look like news. Framing an old role as a fresh promotion is an obvious mistake to the reader.

**Trade-off.** We keep undatable signals rather than drop them, accepting a few false "fresh" claims over silently losing real moves.

## 3. Dedup is a shortlist plus a judge

**Decision.** A deterministic step proposes candidate pairs (same link, a job title quoted inside a post, or word overlap above a low floor). A judge decides each pair. A fixed precedence decides which copy survives: job posting > the contact's own post > news > website change.

**Why.** No single overlap threshold works. Two articles about one launch can share fewer words than two articles about different quarterly reports. Reading the sentences is a judgement call, so production asks a small LLM. The shortlist keeps that cost near zero: most contacts have no candidate pairs and make no call.

**Guards.** The judge can only drop pairs it was asked about, whatever it returns. Any judge failure returns the input unchanged. A duplicate line is a cosmetic flaw; losing a contact's signals is not.

**Trade-off.** The rule-based judge in this repo is a stand-in and will be wrong on some pairs. Swapping in the LLM judge is one constructor argument.

## 4. Function fit fails open on unknowns, closed on proven mismatches

**Decision.** Map the job title to a function lane and allow only the news events, hiring departments and website-change labels that lane can credibly talk about. An unknown title or an untyped signal passes. Signals about the person (moves, their own posts) always pass. Executives take any company-level signal.

**Why.** The mapping will never be complete. If unknowns were rejected, the pool would empty for every unusual title. What we can reject with confidence is a known mismatch, like an engineering req offered to a marketing VP.

**Trade-off.** Some weak hooks get through for odd titles. That is cheaper than an empty hook pool.

**Production note.** Production applies this test to company news only; job openings are matched to the contact when they are selected, and there is no executive exception.

## 5. Burn by withholding, on send

**Decision.** When an email built on a signal is sent, record (contact, signal key) in a ledger. Before ranking, drop every burned signal. No expiry. Previews never burn. If the ledger cannot be read, treat nothing as burned.

**Why.** Telling a model "don't reuse previous angles" did not hold: in production one contact's email opened on the same signal type 12 times. A model that can still see a signal will sometimes pick it. Removing it before anything sees it cannot be argued with.

**Trade-off.** A strong signal is spent after one use, so some contacts end up with no hook. That is fine: the email then leans on shared history, which is still a real reason to write.

## 6. Website diffs are deterministic; only real changes reach a classifier

**Status.** Production retired the website-change step on 2026-09-28: most agency sites needed a headless browser to read, which cost too much memory and time. The design below is kept as a worked example.

**Decision.** Listing and team pages are compared as item sets; prose pages by word-level diff with a significance floor. Near-total turnover is a redesign and never becomes a signal. Only significant, non-redesign diffs are labelled, and only high or medium confidence labels are kept.

**Why.** Copyright years and rotating quotes change every week. Without the gate every one of them would reach the classifier and the client. With it, the expensive step runs only on changes worth reading.

**Trade-off.** A meaningful but small prose edit can fall under the floor. Listing pages, where most real news lives (new case studies, new hires), are handled exactly.
