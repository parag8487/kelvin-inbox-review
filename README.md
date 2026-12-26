# Kelvin inbox review

**[Open the live demo](https://kelvin-inbox-review-six.vercel.app/)**

Kelvin sorts support emails and drafts routine replies for human review. **It cannot send mail, update tickets or alert a supervisor.** Read the client note in [Markdown](client-note.md) or [PDF](client-note.pdf).

**[View all 24 decisions and eight drafts](sample-output.json)**. This sample output was generated from the [masked inbox](client-inbox.masked.json) alone. Each row includes the queue, priority, reason, ticket match, related messages and draft text where eligible. The 16 manual handoffs have `draft_reply: null`.

## Try the demo

Open [public/index.html](public/index.html) in a browser after cloning or downloading this repository. The demo is self-contained and uses only the masked sample. Start with the urgent microwave report, then open **Drafts** to review an appointment reply. In the related messages for SR-40099, marking one email reviewed leaves the other untouched.

For static hosting, serve only the `public` directory. On Vercel select **Other**, set the output directory to `public` and leave the build command empty. No environment variables are needed.

## One-command setup

Run from this folder with Python 3.11. No dependencies, server or API key are required.

```powershell
python -B process_inbox.py
```

Open the generated **`review.html`** in your browser. Each run replaces that page and `review.json`. The script uses `client-inbox.masked.json` unless a private `client-inbox.json` is present. Keep `review.template.html` beside the script.

The public sample retains fictional service references for matching, masks phone, Aadhaar, invoice and supplier details, replaces order references and omits the brief. Contact details in the redaction tests are synthetic. The root `.gitignore` allows only the submission files. Keep raw exports, local review reports and reviewer corrections private.

To refresh the public demo after editing the template, render the checked-in masked output directly. Keep local review reports out of `public`.

```powershell
python -B -c "import json, pathlib, process_inbox as app; data = json.loads(pathlib.Path('sample-output.json').read_text(encoding='utf-8')); pathlib.Path('public/index.html').write_text(app.render_page(data), encoding='utf-8')"
```

## Review workflow

The four overview counts overlap. Choose **Urgent & high** to start. Click a row or use the arrow keys and Enter. **Back** or Escape returns to your filters and scroll position. On smaller screens, open the menu for specialist queues, progress and exports.

Verify ownership and ticket status in your own systems. **Correct routing** changes the queue or priority independently of **Mark reviewed**. **Export corrections** saves the original recommendation, latest correction, message ID and time. Marks and corrections stay in one browser, keyed to the input contents. Draft edits disappear on reload.

## Engineering decisions and limits

- Local rules and templates keep text on the device and explain each decision. Safety takes precedence. Pattern masks can miss names and unusual formats. Treat both reports as sensitive.
- Normalise formatting, then match ticket numbers exactly. A shared reference links messages without assuming a common sender. The sample lacks sender identity, attachments and refund records.
- Draft only when the full enquiry is clearly routine. Unknown details require human review. For historical replay, assume a same-day export at or before receipt. A scheduled window cannot establish a live ETA. Arrival questions become high priority at the end of the window.
- Duplicate IDs get separate review keys. Missing bodies, missing IDs and invalid or timezone-free timestamps block drafts. A bad export time blocks all drafts. Safety signals in available text still take priority. The page preserves the recorded time zone and labels missing times “Time unavailable” or “Snapshot time unavailable”.

## Tests

```powershell
python -B -m unittest -v
python -B stress_test.py
```

All **31 unit tests** passed. The new checks caught 12 additional hazards with no safety alerts on four controls. The separate stress script prints disagreements for inspection. [Full comparison](test-results.md)

| Same challenge cases | Before | After |
|---|---:|---:|
| Unwanted drafts across 14 emails | 5 | 0 |
| Missed hazards among 4 safety cases | 3 | 0 |
| Routing disagreements out of 14 | 9 | 2 |
| Visible identifiers in 10 privacy cases | 7 | 0 |

Both disagreements now get manual review. One mentions cancellation in the negative, the other includes an address. All 24 original routes, priorities and eight drafts stayed unchanged. These results cannot establish production accuracy.

## Operating at 1,800 emails a week

Processing 75 copies of the sample with distinct IDs and ticket numbers took **0.33 seconds** locally (median of five runs). This includes report generation in memory and excludes disk, browser, mailbox and human work.

Over five days, three agents each handle 120 emails daily. At 30 inbox hours per agent per week, the team has **3 minutes per email** including verification and follow-up.

| Average handling time | Team hours/week | Weekly labour at ₹400/hour |
|---|---:|---:|
| 2 minutes | 60 | ₹24,000 |
| 3 minutes | 90 | ₹36,000 |
| 4 minutes | 120 | ₹48,000 |

The hourly rate is illustrative. At four minutes, the team needs 30 more hours each week. The pilot uses an existing PC with no model or hosting fees. Estimates exclude integration and maintenance.

## What I’d change next

1. Compare handling time, edits and missed risks on fresh, independently reviewed mail.
2. Connect live sender and ticket records. Add shared assignments, duplicate prevention and immediate safety alerts before expanding to three agents.
3. Agree on retention, approved replies and stop criteria. Restrict any automatic pilot to verified routine requests, log every send and provide an immediate off switch.
