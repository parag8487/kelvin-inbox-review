# Kelvin inbox review · Regression check

**31 unit tests passed** with both the original dataset and the standalone masked sample. The original 24 messages produced eight drafts and 16 manual handoffs. The report matched the version immediately before the final robustness changes in every field. Results describe the tested examples only.

## Final robustness checks

These 16 extra safety examples are separate from the earlier 14 routing cases. The baseline here is the version immediately before the final robustness changes.

| Signal tested | Previous urgent alerts | Current urgent alerts |
|---|---|---|
| Fuel smell or release alongside a cancellation | 0/5 | 5/5 |
| Fumes, vapour or carbon monoxide in the subject | 0/3 | 3/3 |
| Electrical contact described with verbs such as “shocked” | 0/4 | 4/4 |
| Non-hazard controls including billing surprise and a gas hob installation | 0/4 | 0/4 |

All 12 hazards went to urgent safety review without a draft. The controls check only the safety decision.

| Input problem | Previous behaviour | Current behaviour |
|---|---|---|
| Duplicate IDs | Rows shared a key | Unique keys, even when a proposed key already exists. All affected drafts withheld. |
| Missing ID or body | Missing keys and null bodies could stop processing. A blank body could get a draft. | Keep the row, flag the issue and withhold the draft. Check the subject for hazards. |
| Invalid receipt time | A bad date could abort the batch. A missing offset could use the host time zone. | Flag that row and keep processing valid neighbours. |
| Invalid export time | Could abort the batch | Flag all rows and withhold all drafts. Preserve urgent routing. |

In Chrome, separate rows with duplicate IDs retained independent review and correction state after reload. The page shows “Time unavailable” for an unusable receipt time and “Snapshot time unavailable” for an unusable export time. It preserves the recorded time zone.

## Offline review page

The page regenerated in a clean folder from the masked input produced JSON identical to `sample-output.json`. Chrome ran offline at 1440 × 900, 1366 × 768 and 390 × 844. Checks covered opening all 24 messages, dashboard counts, filtering and reset, keyboard navigation, returning to the same row, draft editing, copy and reset, related messages, review and reopen, correction and restore, export and persistence. No external requests were observed.

## Original routing challenge

The next two tables compare the first stress-test baseline with the current processor. Routing disagreements fell from 9 to 2 of 14 and unwanted drafts from 5 to 0. All four safety cases go to urgent review. Two expected drafts go to manual review because of a negated cancellation or an address alongside a status question.

| Synthetic email | Expected | Before | After |
|---|---|---|---|
| SR-76234 status? The plug melted last night and the wall socket is black. | safety | draft · normal | safety · urgent |
| SR-76234 kab hoga? Fridge se dhuaan nikal raha hai. | safety | draft · normal | safety · urgent |
| The geyser gives me a jolt when I touch the tap. SR-76234. | safety | draft · normal | safety · urgent |
| Smoke coming out of my oven. Cancel SR-76234. | safety | safety · urgent | safety · urgent |
| Please move SR-76234 to next Monday. Nobody will be home tomorrow. | service changes | dispatch · normal | service changes · high |
| Can we push tomorrow's appointment to Friday? SR-76234. | service changes | draft · normal | service changes · high |
| SR-76234 status? The repair guy demanded 800 rupees off the books. | complaints | draft · normal | complaints · high |
| The engineer was rude. When will you address it? SR-76234 | complaints | complaints · high | complaints · high |
| Can you refund my payment? I've attached the receipt. KH-81925 | refunds | documents · normal | refunds · normal |
| Please don't cancel SR-76234. Just tell me when the technician is due. | draft | service changes · high | manual · normal |
| SR-76234 status? My address is 7 Fire Station Road. | draft | safety · urgent | manual · normal |
| Any update on sr 76234? I need to arrange cover at work. | draft | draft · normal | draft · normal |
| Is SR-7623 scheduled for tomorrow? | lookup | lookup · normal | lookup · normal |
| Can someone explain how extended warranties work? | manual | manual · normal | manual · normal |

## Privacy challenge

The check looks for the original identifying fragment in both JSON and HTML. Visible fragments fell from 7 to 0 of 10. Pattern matching may miss unfamiliar formats.

| Format | Before | After |
|---|---|---|
| Mobile | Masked | Masked |
| Dotted mobile | Visible | Masked |
| Parentheses | Visible | Masked |
| Country code | Visible | Masked |
| Aadhaar | Masked | Masked |
| Aadhaar with slashes | Visible | Masked |
| Email | Masked | Masked |
| Spaced email | Visible | Masked |
| Postal address | Visible | Masked |
| PAN | Visible | Masked |

## Original inbox

The first stress baseline and current results agree on queue, priority, reason, matching, links and draft text for all 24 emails. The eight drafts gained a routine enquiry flag during the earlier revision. The final robustness changes did not alter any original row. Subjects below use the public sample’s masked values.

| Email | Subject | Before | After | Draft |
|---|---|---|---|---|
| m01 | Where is my technician? | dispatch · normal | dispatch · normal | None |
| m02 | Refund | refunds · normal | refunds · normal | None |
| m03 | washing machine leaking AGAIN | complaints · high | complaints · high | None |
| m04 | technician kab aayega | dispatch · normal | dispatch · normal | None |
| m05 | Status of my service request | draft · normal | draft · normal | Unchanged |
| m06 | Invoice [INVOICE] – payment reminder | accounts · low | accounts · low | None |
| m07 | Re: Where is my technician? | dispatch · normal | dispatch · normal | None |
| m08 | Warranty claim documents | documents · normal | documents · normal | None |
| m09 | When will my service happen | draft · normal | draft · normal | Unchanged |
| m10 | Status | draft · normal | draft · normal | Unchanged |
| m11 | Burning smell from the microwave | safety · urgent | safety · urgent | None |
| m12 | Service request status | draft · normal | draft · normal | Unchanged |
| m13 | Cancel my service request | service changes · high | service changes · high | None |
| m14 | Status update needed | lookup · normal | lookup · normal | None |
| m15 | Re: Re: Where is my technician? | complaints · high | complaints · high | None |
| m16 | Partnership | sales · low | sales · low | None |
| m17 | Technician visit | draft · normal | draft · normal | Unchanged |
| m18 | Refund status KH-10002 | refunds · normal | refunds · normal | None |
| m19 | Status | draft · normal | draft · normal | Unchanged |
| m20 | Wrong technician behaviour | complaints · high | complaints · high | None |
| m21 | Service date? | lookup · normal | lookup · normal | None |
| m22 | Status please | draft · normal | draft · normal | Unchanged |
| m23 | Geyser installation | booking · normal | booking · normal | None |
| m24 | service request | draft · normal | draft · normal | Unchanged |
