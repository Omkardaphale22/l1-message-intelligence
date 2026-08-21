# L1 Message Intelligence

A local, privacy-first pipeline that takes a chronological CSV of messages and produces:

1. **Message classification** into 6 categories, with confidence + reason.
2. **Task & event extraction** (title, description, deadline, time, person, priority).
3. **Sensitive information detection & masking** (passwords, OTPs, card numbers, bank
   accounts, tokens, IDs, addresses, phone numbers, medical info).

Plus a **Streamlit dashboard** to explore the results, and a **Docker** setup to run it
anywhere.

Everything runs **100% locally** with plain Python + regex. No message content is ever
sent to an external API, and the supplied dataset is never committed to this repository.

---

## Project structure

```
.
<<<<<<< HEAD
├── app.py                  # Streamlit dashboard (L1 + L2 tabs)
├── run_pipeline.py         # L1 CLI entry point
├── run_l2_pipeline.py      # L2 CLI entry point
├── src/
│   ├── prefixes.py         # decorative-prefix stripping (L1 + L2 wrapper prefixes)
│   ├── classifier.py       # Part 1 - category classification (L1 + L2 patterns)
│   ├── extractor.py        # Part 2 - task/event extraction (L1 + L2 new-item patterns)
│   ├── sensitive.py        # Part 3 - sensitive info detection + masking (L1 + L2 patterns)
│   ├── io_utils.py         # CSV loading, chronological sort
│   ├── pipeline.py         # L1 orchestration
│   ├── linking.py          # L2 - key-phrase entity linking
│   ├── dateutils.py        # L2 - deterministic relative-date/time resolution
│   ├── tracking.py         # L2 - item creation/dedup, grouping, status/deadline tracking
│   ├── priority.py         # L2 Part 1 - priority scoring engine
│   ├── routing.py          # L2 - privacy-aware routing (local/confirm/blocked)
│   ├── search.py           # L2 Part 3 - assistant + naive/optimized search benchmark
│   └── l2_pipeline.py      # L2 orchestration
├── tests/                  # unit tests for every module (31 total)
├── sample_data/            # small invented, non-sensitive CSV for public demo
├── data/                   # put the real datasets here (gitignored)
=======
├── app.py                  # Streamlit dashboard
├── run_pipeline.py         # CLI entry point (generates the JSON output files)
├── src/
│   ├── prefixes.py         # strips decorative "FYI:", "Important:", etc. prefixes
│   ├── classifier.py       # Part 1 - category classification
│   ├── extractor.py        # Part 2 - task/event extraction
│   ├── sensitive.py        # Part 3 - sensitive info detection + masking
│   ├── io_utils.py         # CSV loading, chronological sort
│   └── pipeline.py         # orchestrates all three parts
├── tests/                  # unit tests for every module
├── sample_data/            # small invented, non-sensitive CSV for public demo
├── data/                   # put the real messages.csv here (gitignored)
>>>>>>> 1c4b740e2920f31899e2f3683b50905a62c8a0fa
├── output/                 # generated JSON files land here (gitignored)
├── Dockerfile / docker-compose.yml
└── requirements.txt
```

---

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

<<<<<<< HEAD
# put the assignment's datasets in data/ (NOT committed to git):
#   data/messages.csv, data/l2_messages.csv,
#   data/l2_demo_messages.csv, data/l2_demo_queries.csv

python run_pipeline.py --input data/messages.csv --output output/     # L1
python run_l2_pipeline.py                                              # L2 (uses output/ + data/ above)
streamlit run app.py
```

Then, in the app's sidebar, upload `messages.csv` (unlocks the first 4 tabs)
and optionally `l2_messages.csv` + `l2_demo_messages.csv` (unlocks the 4 L2 tabs).

=======
# put the assignment's messages.csv at data/messages.csv (NOT committed to git)

python run_pipeline.py --input data/messages.csv --output output/
streamlit run app.py
```

>>>>>>> 1c4b740e2920f31899e2f3683b50905a62c8a0fa
### Docker

```bash
docker compose up --build
# open http://localhost:8501
```

The dataset is **not** baked into the image (see `.dockerignore`). Upload it through the
app's sidebar file uploader at runtime, or use the bundled invented sample data to click
around without any real data.

---

## Part 1 — How message classification works

**Approach: transparent, rule-based classification — not a black-box ML model.**

Before writing any code, I de-duplicated all 900 messages by stripping numbers/dates and
found the dataset is generated from a small, fixed set of ~125 core sentence templates,
each wrapped in one of a handful of filler prefixes (`FYI:`, `Important:`, `Just
checking—`, `Can you help?`, `Hi,`, `One more thing:`, `Please note:`, `Quick update:`,
`For today:`). There are no ground-truth labels supplied, so training a statistical
classifier would mean inventing pseudo-labels — i.e. trusting a rule-based labeller and
then hiding that fact behind a model. Instead I kept the rules explicit and auditable:

1. **Strip known prefixes** (`src/prefixes.py`) to get the "core" sentence.
2. **Check for sensitive content first** (`src/sensitive.py`). If a message matches a
   sensitive-value pattern (password, OTP, card number, etc.), it is classified as
   **Sensitive Information** regardless of anything else in the message — a task
   reminder that also contains a password still needs to be flagged as sensitive above
   all else.
3. Otherwise, run an **ordered list of regex rules per category**
   (`src/classifier.py`):
   - **Meeting or Event** — `Calendar update:`, `Reminder: ... happens on`,
     `Are you available for ... Location:`, `... is scheduled for ... at ... in ...`,
     `Please join the ... on ..., ... at ...`.
   - **Action Required** — `Can you review/send/update/finish ... before`,
     `Don't forget to ...; deadline is`, `I need you to ... by`,
     `Please complete/confirm/reply/submit/call ...`, `... is due on ...`.
   - **Personal Information** — `For my profile, ...`, `Personal note: ...`,
     `Remember that i/my ...`, `I might prefer ...`, `Just so you know, i/my ...`.
   - **Promotional** — sender is `Promotions`, or the text contains marketing language
     (`Use code SAVE##`, `% off`, `flash sale`, `free delivery`, `reward points`,
     `premium plan`, etc.).
   - **General Information** — the fallback bucket: plain status updates/FYIs with no
     action, no schedule, and no personal/sensitive disclosure (e.g. *"The laptop
     battery is fully charged."*).
4. Every result carries a **confidence score** (0.5–0.97, reflecting how specific/strong
   the matched pattern is) and a **human-readable reason** naming exactly which signal
   fired.

**Why this design over a trained model:** it is fully explainable (a hard requirement of
the assignment), deterministic, runs in milliseconds with zero dependencies, and every
decision can be traced back to one line of regex. The trade-off is that it will not
generalise to phrasing outside the templates seen in this dataset without adding more
rules — see *Limitations* below.

---

## Part 2 — How task/event extraction works

`src/extractor.py` only looks at messages already classified as `action_required` or
`meeting_or_event`. For each one it tries to extract:

| Field | How it's found |
|---|---|
| `title` | A small library of regex → title templates (e.g. `Can you review (.+) before` → `Review {that thing}`). If no rule matches confidently, **no item is created** rather than guessing a title. |
| `description` | The prefix-stripped message text, with the detected location appended if one was found. |
| `deadline` | First `YYYY-MM-DD` found in the text, else `null`. |
| `time` | First `HH:MM` found in the text, else `null`. |
| `person` | Only set if one of the known sender names is *explicitly written* in the message text (e.g. "Please call **Maya**"). Never inferred. |
| `priority` | See heuristic below. |
| `type` | `"task"` for Action Required, `"event"` for Meeting or Event. |
| `source_message_id` | The originating message ID. |

**Priority heuristic (simple and disclosed, not a guess at true urgency):**
- `high` — the original message carried the `Important:` prefix (i.e. the sender
  explicitly flagged it).
- `medium` — a concrete date was extracted but the message wasn't flagged important.
- `low` — no resolvable date/deadline was found at all.

**"Do not guess missing information" is enforced literally**: if a date, time, or person
isn't written in the message, the field is `null`. For example, *"Let us meet sometime
next week"* becomes an event with `deadline: null, time: null` — we do not try to resolve
"next week" to an actual date, because we have no reference "today" to resolve it
against and doing so would be a guess.

---

## Part 3 — How sensitive information is detected & masked

`src/sensitive.py` runs independent regex detectors for 10 sensitivity types:

`password`, `one_time_password`, `account_recovery_code`, `card_number`,
`bank_account_number`, `auth_token`, `government_id`, `home_address`, `phone_number`,
`medical_information`.

Each detector captures the *exact span* of the secret value (not the whole message), so
masking only removes what's actually sensitive and keeps the rest of the sentence
readable for triage. Every match is replaced with a **fixed placeholder (`******`)** —
deliberately not a partial reveal like "last 4 digits" — because the assignment requires
that sensitive values never appear anywhere, including screenshots and the video
demonstration; even a partial reveal is still a leak.

Each sensitivity type maps to a **risk level** and a **recommended action**, from the
vocabulary given in the brief:

| Type | Risk | Recommended action |
|---|---|---|
| password, OTP, card number, bank account, auth token, recovery code, government ID | high | `do_not_store` |
| home address | medium | `do_not_send_to_external_service` |
| phone number | medium | `ask_for_confirmation` |
| medical information | medium | `ask_for_confirmation` |

**Defense in depth:** the `SensitiveFinding` dataclass stores the raw matched value in a
field that is explicitly excluded from `to_public_dict()` — the only method used to
produce JSON output or anything rendered in the Streamlit app — so the raw secret cannot
accidentally leak into `sensitive_findings.json`, the dashboard, or a screen recording.
The Streamlit "Demo lookup" tab (Part 4/5 of the app) always renders `masked_text`
instead of the original message whenever a finding exists for that ID.

---

## Assumptions & limitations

- **Rule-based, not statistical.** The classifier and extractor are pattern-matching
  systems tuned to the sentence templates observed in this dataset. They will not
  generalise out-of-the-box to arbitrary free-text messages; extending coverage means
  adding more regex rules (documented, reviewable) rather than retraining a black box.
- **One sensitive value per message.** The detector reports the first (most specific)
  match per message. This matches the dataset's structure (each sensitive message
  carries exactly one secret) — a message with two different secrets would currently
  only be reported once. Flagged as a known limitation rather than silently handled.
- **Ambiguous/vague meeting mentions** (e.g. *"Let us meet sometime next week"*, *"The
  review could be Friday afternoon"*) are classified as Meeting or Event with **low
  confidence** (0.5–0.55) rather than being forced into a confident bucket, and their
  date/time fields stay `null` per the "don't guess" rule.
- **Speculative statements** (*"The report may be needed tomorrow."*, *"Maya asked
  whether the demo was ready."*, *"I will send the login details separately."*) are
  treated as General Information, not Action Required, because they don't contain a
  direct, actionable request to the reader.
- **Priority is a disclosed heuristic**, not a model of real urgency — see Part 2 above.
- **Timestamps are trusted as-is.** No timezone handling; sorting is a straightforward
  chronological sort on the given `YYYY-MM-DD HH:MM:SS` values.
- **Chronological processing** is enforced in `io_utils.load_messages()`, which sorts by
  timestamp before anything else runs.

---

## AI-tool usage declaration

- Claude (Anthropic) was used as a pair-programming assistant to help design the
  regex rule tables, write the Streamlit dashboard, Docker setup, and this README, and
  to generate the unit tests.
- **No message content from the real dataset was ever sent to Claude or any other
  external AI/service.** All template analysis, classification, extraction, and
  sensitive-data masking logic runs locally via plain-Python regex in `src/`, with zero
  network calls at runtime.
- Every design decision (category rules, priority heuristic, masking strategy) is
  documented above so it can be explained and defended without relying on the tool that
  helped write it.

---

## Testing

```bash
python -m unittest discover -s tests -v
```

20 unit tests cover classification for every category, extraction (dates, times,
persons, priority, the "never guess" rule), and sensitive detection/masking (including a
regression test that the raw secret never appears in the exported JSON dict).

---

## Deployment notes

<<<<<<< HEAD
### Render (Docker web service — what this repo is configured for)

This repo ships a `Dockerfile` (respects Render's `$PORT` env var) and a
`render.yaml` for one-click setup:

1. Push this repo to GitHub (without the dataset — see below).
2. Go to [dashboard.render.com](https://dashboard.render.com) → **New +** → **Web Service**.
3. Connect your GitHub repo. Render detects `render.yaml` automatically
   (or manually pick **Runtime: Docker** — it'll use the `Dockerfile` as-is).
4. Plan: **Free** is enough for this app. Click **Create Web Service**.
5. First build takes a few minutes (installs `requirements.txt`). Once live,
   you'll get a `https://<your-service>.onrender.com` URL.
6. Open it and use the sidebar to upload `messages.csv` (and optionally
   `l2_messages.csv` / `l2_demo_messages.csv`) — the dataset is never baked
   into the image or repo, so you upload it at runtime, same as local/Docker use.

**Free-tier note:** Render's free web services spin down after ~15 minutes of
inactivity and take 30-60s to wake back up on the next request — expect a
cold-start delay if the demo URL hasn't been hit recently.

### Streamlit Community Cloud (alternative)

Deploy `app.py` on [Streamlit Community Cloud](https://streamlit.io/cloud)
pointing at this repo (the dataset is not in the repo — the reviewer/you
upload it at runtime through the sidebar, or use the bundled sample data).

### Docker (local)

```bash
docker compose up --build
# http://localhost:8501
```

Or plain Docker (useful to sanity-check the exact image Render will build):
```bash
docker build -t l2-message-intelligence .
docker run -p 8501:8501 -e PORT=8501 l2-message-intelligence
# http://localhost:8501
```

**Do not** commit `data/messages.csv` or any file containing the real dataset. `.gitignore`
and `.dockerignore` are already set up to exclude it.

---

# L2 Extension — Priority, Grouping, Semantic Search & Privacy Routing

L2 **extends** the L1 system above; it does not replace it. Every L2 module in
`src/` (`tracking.py`, `priority.py`, `linking.py`, `routing.py`, `search.py`,
`dateutils.py`, `l2_pipeline.py`) imports and reuses the L1 modules
(`classifier.py`, `extractor.py`, `sensitive.py`, `prefixes.py`) rather than
duplicating their logic. L1's classifier/extractor/sensitive-detector were
also *extended in place* (new regex patterns added, none removed) so the
exact same functions now handle L2's new sentence shapes too — see the
"L2 additions" comments in each file.

Run it (after generating L1 outputs first):
```bash
python run_pipeline.py                 # L1 - produces output/tasks_events.json etc.
python run_l2_pipeline.py \
    --l1-output output --l1-messages data/messages.csv \
    --l2-messages data/l2_messages.csv \
    --demo-messages data/l2_demo_messages.csv \
    --demo-queries data/l2_demo_queries.csv \
    --output output
```

This produces, in `output/`:
- `priority_log.json` — every priority decision, chronologically
- `related_groups.json` — every related-message group with 2+ messages
- `privacy_routing.json` — local/confirm/blocked decision for every message
- `benchmark_report.json` — naive vs. optimized search timings (real, measured)
- `l2_classifications.json`, `l2_sensitive_findings.json`, `l2_new_items.json`
- `demo_query_answers.json` — answers to all 8 `l2_demo_queries.csv` queries

## How L2 extends L1

L1 (900 messages) → L2 dev batch (`l2_messages.csv`, 180 messages, chronologically
after L1) → demo batch (`l2_demo_messages.csv`, 24 messages, chronologically after
L2) are all processed by **one continuous `TrackingEngine`**, in that order. The
demo batch isn't special-cased — it's simply the next chunk of chronological
input to the same running system, which is what lets it work as a genuinely
"unseen batch" test rather than something tuned to specific IDs.

For every message, the engine:
1. Classifies it (L1's `classify_message`, extended with new L2 patterns for
   status-check follow-ups, completions, cancellations, reschedules, deadline
   changes, and ambiguous/uncertain updates).
2. Checks it for sensitive content (L1's `detect_sensitive`, extended with new
   L2 phrasings of the *same* 10 sensitivity types — no new types invented).
3. Tries to **link** it to an existing tracked item (`src/linking.py`).
4. If linked → interprets it as an update to that item (Parts 1 & 2 below).
   If not linked → tries to extract a **brand new** item from it (L2's
   "New task: ..." / "A new ... session/meeting is scheduled ..." patterns,
   reusing L1's `extract_item`). If neither, the message is left unlinked.

## How priority is calculated and updated

`src/priority.py` scores every priority-relevant message with a small,
disclosed point system — never a single keyword, per the assignment's rule:

| Signal | Points | Meaning |
|---|---|---|
| `overdue` | +3 | deadline had already passed as of this message |
| `urgent_language` | +3 | message contains "urgent"/"critical"/"asap"/"immediately" |
| `deadline_today` | +2 | deadline is the same day as the message |
| `deadline_moved_earlier` | +2 | a message just moved the deadline earlier |
| `deadline_soon` | +1 | deadline within 3 days |
| `response_required` | +1 | message is a direct status-check question |
| `sensitive_related` | +1 | item is linked to a sensitive-information message |

Score ≥6 → **critical**, ≥3 → **high**, ≥1 → **medium**, else **low**.
Completed/cancelled items are always forced to **low** regardless of score —
that's a direct consequence of status, not a heuristic.

**"Now"** is a documented assumption: since the dataset has no real wall-clock
reference, every decision uses *the sending message's own timestamp* as "now."
This is not a guess — it's a fixed, known value already in the data — and it's
what lets "overdue"/"deadline soon" be computed deterministically.

**Updating over time:** a full history is kept in `priority_log.json`, not just
a single current value. This matters because a later, calmer follow-up message
can *lower* an item's most-recent priority without erasing the fact that it once
spiked — e.g. in the demo data, `confirm the interview slot` reaches `critical`
via DEMO_001 ("...is now tomorrow at 10 AM. This is urgent.") and later drops
to `medium` after an unrelated ambiguous follow-up (DEMO_016). The assistant's
"which task **became** critical" queries deliberately search this full history;
"which tasks **are** critical" queries use only the latest decision per item.

## How related messages are identified

`src/linking.py` builds, for every tracked item, one or two **key phrases**
straight from its own title: the full lowercased title, and — for multi-word
titles — the title with its leading verb dropped (L2 follow-ups often drop the
verb, e.g. task "Review the model results" gets referenced later as just "the
model results"). A new message links to whichever tracked item's key phrase is
the **longest** substring match inside it (longest-match-wins avoids short,
generic phrases causing false links). This was verified against the real L1
titles (~20 of them) and the real L2 phrasing — every intentional follow-up in
the dataset links correctly, e.g. MSG_1017 "New task: compare two embedding
models..." and its duplicate re-announcement MSG_1027 both resolve to the
*same* item instead of creating two.

No embeddings, no ML — pure deterministic substring matching, so every link
decision is explainable in one sentence: "matched key phrase X."

**Status vocabulary:** pending / in_progress / completed / cancelled /
rescheduled / unclear. `in_progress` is supported but essentially never fires
on this dataset — no message in L1, L2, or the demo batch ever *confirms*
work has started (only asks whether it has), so setting it would mean
guessing. Documented here rather than silently never used.

**Status/deadline updates are chronological and "last message wins"** — matching
the assignment's explicit rule ("update priority when a later message changes
the deadline/urgency/status"). This occasionally produces a nuanced final
state, e.g. `internship orientation` is rescheduled twice (DEMO_007, DEMO_009)
and then a *later* message (DEMO_017) reopens uncertainty about a further
possible move — the group's final status is honestly `unclear`, while
`was_ever_rescheduled` and `latest_deadline`/`latest_time` still record what
was last confirmed. This is intentional, not a bug — see DQ03 in the demo
query answers for exactly this case.

## How semantic retrieval works

`src/search.py`. Rather than a real embeddings model — which would mean either
an external API call (forbidden by the brief) or bundling a large local model
for a corpus of a few hundred short documents — the assistant uses two layers:

1. **Intent rules** for the question shapes the brief itself lists as examples
   ("what's pending today", "why was X critical", "what was completed", etc.).
   These read directly from `priority_log`, `related_groups`, and
   `privacy_routing` — they never re-derive facts, so every answer traces back
   to a concrete earlier decision.
2. **Lexical fallback**: local keyword/word-overlap search over each group's
   title + summary + all its linked messages. Implemented as both a **naive**
   linear scan (recomputes overlap against every document, every query) and an
   **optimized** version using a precomputed inverted index (word → set of
   group IDs) — see the benchmark below.

If neither layer finds strong evidence, the assistant says so explicitly. This
isn't a special case — it's what naturally happens for DQ08 ("Was the
compliance form approved by the finance director?"), since "compliance form"
never appears anywhere in the L1, L2, or demo data.

## What component was optimized, and how benchmarking was performed

The lexical search layer. `LexicalIndex.benchmark()` in `src/search.py` runs
the same 8 demo queries through both `search_naive()` (O(all documents) per
query — recomputes token sets and intersects with every document every time)
and `search_optimized()` (precomputed inverted index; only touches documents
sharing at least one token with the query), timed with `time.perf_counter()`.
**Numbers are measured live against the actual corpus, never fabricated** —
see `output/benchmark_report.json`. A representative run:

| Metric | Value |
|---|---|
| Documents indexed | ~415 (one per related-message group) |
| Naive: 8 queries | ~0.0059s total |
| Optimized: 8 queries | ~0.0012s total |
| One-time index build | ~0.002s |
| Top-1 result agreement | 8/8 |

Both modes return identical rankings (ties are broken deterministically by
`group_id` so naive/optimized never silently disagree) — the optimization is
purely a speed/scalability improvement, not a quality change, which is the
honest "no change in result quality" story asked for in the video. At this
corpus size the absolute savings are small; the inverted index is what would
matter as the message volume grows into the thousands, since naive search's
cost grows linearly with corpus size while the index only touches matching
documents.

## How privacy-aware routing works

`src/routing.py`. Deliberately a thin wrapper around Part 3's existing
sensitivity detector rather than a second risk model — "how sensitive is this"
(Part 3) and "what do we do about it" (routing) are kept as two separately
explainable steps:

- **`blocked`** — high-risk sensitive data (passwords, OTPs, card numbers,
  bank details, tokens, government IDs). Never stored, never sent externally.
- **`confirm`** — medium-risk data (phone numbers, home addresses, medical
  notes). Ask the user before processing.
- **`local`** — no sensitive content detected. Safe to process entirely
  on-device.

Every message ever seen (L1 + L2 + demo, ~1104 messages) gets a routing
decision; a representative run: 979 `local`, 38 `confirm`, 87 `blocked`.

## Assumptions and limitations (L2)

- **"Now" = each message's own timestamp**, not a real wall clock — documented
  above, applies to all priority/overdue calculations.
- **One sensitive value per message** is still assumed (inherited from L1) —
  a message with two different secrets would only be reported once.
- **Relative-date resolution is limited to "today"/"tomorrow"** (see
  `src/dateutils.py`), resolved deterministically against the message's own
  timestamp. Vaguer phrasing ("next week", "Friday afternoon") is deliberately
  left unresolved rather than guessed.
- **Key-phrase linking can occasionally under-link** if a follow-up message
  paraphrases a task title very differently from how it was originally worded
  (the dataset's actual phrasing was checked and links correctly, but this
  wouldn't generalize to arbitrary rewording without more rules — same
  trade-off as L1's rule-based classifier).
- **Lexical search is keyword-based, not truly semantic** — a real embeddings
  model would generalize better to paraphrased queries, at the cost of needing
  either an external API (not allowed here) or a bundled model. Documented as
  a deliberate, disclosed trade-off, not an oversight.
- **`in_progress` status is unused** in practice on this dataset (see above).
- **Chronological "last message wins"** for status can occasionally re-open
  uncertainty on an already-resolved item if a later message is genuinely
  ambiguous — this is treated as correct behavior (see the internship
  orientation example above), not a bug to suppress.

## AI-tool usage declaration (L2)

Same as L1: Claude (Anthropic) was used as a pair-programming assistant to
help design the L2 module structure, priority/linking/routing logic, the
lexical search + benchmark, tests, and this README section. **No content from
the real L1, L2, or demo datasets was ever sent to Claude or any other
external AI/service** — all analysis in this section was performed by running
the actual pipeline locally and reading its output files.

---

## Video demonstration checklist (L1)
=======
- **Cloud demo:** deploy `app.py` on [Streamlit Community Cloud](https://streamlit.io/cloud)
  pointing at this repo (the dataset is not in the repo — the reviewer/you upload it at
  runtime through the sidebar, or use the bundled sample data).
- **Docker:** `docker compose up --build`, then open `http://localhost:8501`.
- **Do not** commit `data/messages.csv` or any file containing the real dataset. `.gitignore`
  and `.dockerignore` are already set up to exclude it.

## Video demonstration checklist
>>>>>>> 1c4b740e2920f31899e2f3683b50905a62c8a0fa

- [ ] Walk through `src/classifier.py`, `src/extractor.py`, `src/sensitive.py` and explain the rules.
- [ ] Run `python run_pipeline.py` and show the generated JSON files.
- [ ] Open the Streamlit app and look up each of the 15 mandatory message IDs in the
      "Demo lookup" tab.
- [ ] Explicitly show the Sensitive Findings tab and confirm only masked text is visible
      on screen — **never pause on or zoom into an unmasked sensitive value**.
<<<<<<< HEAD

## Video demonstration checklist (L2, 5 min max)

- [ ] One line on how L2 extends L1 (same `src/` package, new modules on top).
- [ ] Two examples of correctly grouped related messages (Groups tab).
- [ ] Privacy-aware behaviour: one `local`, one `confirm`, one `blocked` example
      (Privacy Routing tab) — masked text only, never raw.
- [ ] Naive vs. optimized search: show `output/benchmark_report.json` (real,
      measured numbers — response time, index size, 8/8 result agreement).
- [ ] One interesting challenge: the `internship orientation` reschedule-then-
      uncertain case (DEMO_007/009/017) — a genuinely correct "unclear" result,
      not a bug, and how it could be improved (e.g. weighting confirmed
      reschedules over unconfirmed "may move" statements).
- [ ] Run all 8 `l2_demo_queries.csv` questions live through the Assistant tab.
=======
>>>>>>> 1c4b740e2920f31899e2f3683b50905a62c8a0fa
