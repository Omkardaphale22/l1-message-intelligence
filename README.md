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
├── output/                 # generated JSON files land here (gitignored)
├── Dockerfile / docker-compose.yml
└── requirements.txt
```

---

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# put the assignment's messages.csv at data/messages.csv (NOT committed to git)

python run_pipeline.py --input data/messages.csv --output output/
streamlit run app.py
```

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

- **Cloud demo:** deploy `app.py` on [Streamlit Community Cloud](https://streamlit.io/cloud)
  pointing at this repo (the dataset is not in the repo — the reviewer/you upload it at
  runtime through the sidebar, or use the bundled sample data).
- **Docker:** `docker compose up --build`, then open `http://localhost:8501`.
- **Do not** commit `data/messages.csv` or any file containing the real dataset. `.gitignore`
  and `.dockerignore` are already set up to exclude it.

## Video demonstration checklist

- [ ] Walk through `src/classifier.py`, `src/extractor.py`, `src/sensitive.py` and explain the rules.
- [ ] Run `python run_pipeline.py` and show the generated JSON files.
- [ ] Open the Streamlit app and look up each of the 15 mandatory message IDs in the
      "Demo lookup" tab.
- [ ] Explicitly show the Sensitive Findings tab and confirm only masked text is visible
      on screen — **never pause on or zoom into an unmasked sensitive value**.
