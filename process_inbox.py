"""Offline review only. Run python process_inbox.py beside client-inbox.json."""

import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def input_path():
    private = ROOT / "client-inbox.json"
    return private if private.exists() else ROOT / "client-inbox.masked.json"


def timestamp(value):
    """Reject missing offsets, ambiguous local times and invalid calendar values."""
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:[0-5]\d)", value
    ):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def content(value):
    return value if isinstance(value, str) and value.strip() else ""


def review_ids(inbox):
    """Reserve all real IDs before assigning unique keys to ambiguous rows."""
    ids = [content(m.get("id")).strip() for m in inbox]
    counts = Counter(ids)
    used = set(ids)
    for position, key in enumerate(ids, 1):
        if key and counts[key] == 1:
            yield key, None
            continue
        replacement = f"{key or 'unidentified'}~{position}"
        while replacement in used:
            replacement += "~"
        used.add(replacement)
        yield replacement, "duplicate_email_id" if key else "missing_email_id"


# Match contact details within one line. Keep service references separate.
MASKS = {
    "email": r"[\w.+-]+[ \t]*@[ \t]*[\w-]+(?:(?:\.|[ \t]+\.[ \t]*)[\w-]+)+",
    "pan": r"(?i)\b[a-z]{5}[0-9]{4}[a-z]\b",
    "phone": (r"(?<!\d)(?:\(?\+?91\)?[ .-]*|0)?\(?[6-9]"
              r"(?:[ \t()./-]{0,4}\d){9}\)?(?!\d)"),
    "aadhaar": r"(?<!\d)\d{4}[ \t./-]*\d{4}[ \t./-]*\d{4}(?!\d)",
}
REFERENCE = re.compile(r"\b(SR|KH)[\s-]*(\d+)\b", re.I)
# Keep address masking out of intent detection so an adjacent warning survives.
ADDRESS = re.compile(
    r"(?i)\b(?:(?:address[ \t]*(?:is\b|:|=)|(?:deliver|ship|send)\s+to\b)[ \t]*"
    r"(?=(?:flat|unit|house|plot|apt|apartment|block|door)\b|#?\d)"
    r"|(?:flat|unit|house|plot|apt|apartment|block)\s+(?=[\w/-]*\d)"
    r"|(?=\d+[\w/-]*\s+(?:[\w'-]+[ \t]+){1,5}(?:road|rd|street|st|lane|avenue|marg|nagar|colony)\b))"
    r"(?:(?!\b(?:SR|KH)[ -]?\d|,\s*(?:the|my|our|i|we|but|please)\b)[^.!?;\r\n]){1,160}"
)

# Look for fuel and signs of a release in either order within one short clause.
FUEL = r"(?:gas|lpg|propane|butane|methane|गैस)"
RELEASE = r"(?:smell(?:s|ing|ed)?|smelt|odou?rs?|reek\w*|leak\w*|escap\w*|hiss\w*|badb(?:u|oo)+|बदबू)"
NEAR = r"\b[^.!?;\n]{0,48}?\b"
APPLIANCE = (r"(?:appliance|device|machine|washer|fridge|refrigerator|oven|microwave|"
             r"geyser|heater|kettle|iron|mixer|toaster|dryer|dishwasher|ac|unit|"
             r"plug|socket|wire|tap|handle|switch|cable|metal|touch\w*|electric\w*)")

# Keep all signals, including lower-priority ones, for the reviewer.
SIGNALS = {
    "safety": (
        r"burn(?:ing|t|ed|s)?|fire(?!\s+station\b)|flames?|smok(?:e|ing|y)|spark(?:s|ing|ed)?|"
        r"shocks?|jolts?|tingl(?:e|es|ing)|electrocut\w*|unsafe|safe to use|"
        rf"{FUEL}{NEAR}{RELEASE}|{RELEASE}{NEAR}{FUEL}|"
        r"fumes?|carbon monoxide|(?:toxic|poisonous|noxious|chemical)\s+(?:vapou?rs?|gas(?:es)?|odou?rs?)|"
        rf"shock(?:ed|ing){NEAR}{APPLIANCE}|{APPLIANCE}{NEAR}shock(?:ed|ing)|"
        r"(?:getting|got)\s+shocked|(?:shocked|shocking|zapped)\s+(?:me|us|my|him|her|them)|"
        r"short[ -]?circuit\w*|overheat\w*|melt(?:s|ed|ing)?|charred|scorch\w*|"
        r"dhu+w?a+n?|chinga+ri|jhatk[ae]|karant|"
        r"धुआँ|धुआं|झटका|चिंगारी"
    ),
    "legal_threat": r"consumer (?:forum|court)|legal (?:notice|action)|sue|lawyer",
    "repeat_repair": r"(?:leak\w*|broken|failed|stopped working) again|third visit|replaced .* twice|still (?:broken|leaking)",
    "misconduct": (r"rude|misconduct|bribe\w*|extra (?:in )?cash|abuse[d]?|harass\w*|"
                   r"(?:demand\w*|insist\w*|ask\w* for)\b[^\n.!?]{0,40}(?:cash|rupees|money|rs|inr|₹\s*\d+)|"
                   r"off (?:the )?books|under the table"),
    "complaint": r"complain\w*|disappointed|unacceptable|frustrated|angry|terrible|poor service",
    "change_request": (r"cancel\w*|re[ -]?schedul\w*|postpone|"
                       r"(?:move|push|shift|change|bring forward|delay|swap)\b[^\n.!?]{0,50}"
                       r"(?:appointment|date|slot|address|visit|booking|time|service|sr[ -]?\d+)"),
    "negated_change": r"(?:don['’]?t|do not|never|no need to)\s+(?:cancel|move|change|reschedule|postpone)",
    "documents": r"documents?|aadhaa?r|attached|attaching|attachments?",
    "refund": r"refund\w*|money back",
    "payment": r"payment reminder|arrange payment|invoice .*overdue",
    "sales": r"partnership|sales pitch|demo of our|our platform",
    "installation": r"installation|install|book a (?:visit|service)",
    "follow_up": r"following up|follow[- ]up|earlier mail|third mail|(?:asking|checking|SR[ -]?\d+) again",
    "dispatch_issue": r"nobody|no one|hasn.t arrived|not arrived|didn.t (?:come|show)|no.show|running late",
    "status_query": r"status|updates?|when|where is|scheduled|confirmed|confirm the date|service date|tomorrow|kab|what (?:date|time)",
    "hinglish": r"kab|batao|aayega|hoga",
}
COMPLAINTS = {"legal_threat", "repeat_repair", "misconduct", "complaint"}


def redact(text, found):
    # Preserve labels on an already masked demo export.
    found.update(k for k in MASKS if f"[{k.upper()}]" in text)
    for label, pattern in MASKS.items():
        text, count = re.subn(pattern, f"[{label.upper()}]", text)
        if count:
            found.add(label)
    visible, count = ADDRESS.subn("[ADDRESS]", text)
    if count:
        found.add("address")
    return visible, text


# Drafts are opt-in. Match complete requests, not a bag of scheduling words.
SERVICE = r"(?:(?:my|the|our) )?(?:service(?: request)?|ticket|request|appointment|booking|(?:technician )?visit|technician|repair|slot)"
ROUTINE_REQUESTS = (
    rf"(?:{SERVICE} )?(?:status(?: update)?|(?:any |an )updates?|update on)(?: (?:of|on|for))?(?: {SERVICE})?",
    rf"(?:confirm|share|check|tell me) (?:the |my )?(?:date|time|slot|visit date|appointment date)(?: for {SERVICE})?",
    rf"when is {SERVICE}(?: scheduled| due)?",
    rf"when will (?:{SERVICE} |it )?(?:be scheduled|happen|come|arrive)",
    rf"when (?:{SERVICE} )?is (?:scheduled|due)",
    rf"what (?:time|date) (?:is|will) {SERVICE}(?: scheduled| due| arrive| come)?",
    rf"(?:{SERVICE} )?is (?:it |{SERVICE} )?(?:(?:confirmed|scheduled|booked)(?: for tomorrow)?|tomorrow(?: or not)?)",
    rf"(?:{SERVICE} )?kab (?:hoga|hogi|aayega|ayega|aayegi|hai)(?: please)?(?: batao| bataye| bataiye)?",
)
CONTEXT = re.compile(
    r"\bi (?:need|have|want) to (?:take|plan|arrange|request|book) "
    r"(?:a day off|time off|leave|cover)(?: (?:from|at|for) work)?$"
)


def enquiry_part(value):
    """Classify a subject or body as a request, neutral context, or unknown."""
    text = REFERENCE.sub(" ", value.casefold())
    # Remove only simple contact signatures and recognised planning context.
    text = re.sub(r"\b(?:call|email|contact|phone|mobile)\s*:?\s*"
                  r"\[(?:phone|email)\](?:\s+or\s+\[(?:phone|email)\])?[ .!]*$", "", text)
    text = re.sub(r"[\s,.!?:#–—-]+", " ", text).strip()
    text = re.sub(r"^(?:re )+", "", text)
    text = re.sub(r"^(?:hello|hi|hey|namaste|dear)(?: team| support)?\b", "", text).strip()
    text = re.sub(r"\b(?:thanks|thank you|regards)$", "", text).strip()
    text = CONTEXT.sub("", text).strip()
    text = re.sub(r"^(?:ticket |service request )?(?:asking )?again\b", "", text).strip()
    text = re.sub(r"^(?:ticket|my service|my request) (?=is |please |when |any |kab )", "", text)
    if not text or re.fullmatch(rf"{SERVICE}|(?:service )?(?:enquiry|inquiry)", text):
        return "neutral"
    text = re.sub(r"^(?:(?:could|can|would) you |(?:could|can|may) i (?:get|have) )?(?:please |kindly )?"
                  r"(?:(?:share|tell me|send me|give me) )?(?:the )?", "", text).strip()
    text = re.sub(r" (?:please|thanks)$", "", text)
    if any(re.fullmatch(pattern, text) for pattern in ROUTINE_REQUESTS):
        return "request"
    return "unknown"


def routine_enquiry(subject, body):
    parts = {enquiry_part(subject), enquiry_part(body)}
    return "request" in parts and "unknown" not in parts


def lookup(refs, index):
    if not refs:
        return "missing", None
    if len(refs) != 1:
        return "multiple", None
    ref = refs[0]
    if not re.fullmatch(r"SR-\d{5}", ref):
        return "malformed", None
    rows = index.get(ref, [])
    if len(rows) != 1:
        return ("duplicate" if rows else "not_found"), None
    row = rows[0]
    return "matched", {key: row.get(key) for key in ("ticket", "status", "visit_date", "slot")}


def appointment(ticket):
    """Return a validated local date and time window, or no usable schedule."""
    try:
        day = date.fromisoformat(ticket["visit_date"])
        start, end = ticket["slot"].split("-")
        if not re.fullmatch(r"\d\d:\d\d-\d\d:\d\d", ticket["slot"]):
            return None
        if time.fromisoformat(start) < time.fromisoformat(end):
            return day, start, end
    except (AttributeError, TypeError, ValueError):
        pass
    return None


def dispatch_decision(visit, received):
    """A reported lack of contact is not proof of a missed appointment."""
    if not visit:
        return "dispatch", "normal", "Verify the appointment and technician contact with dispatch.", None
    day, start, end = visit
    local = received.replace(tzinfo=None)
    if local < datetime.combine(day, time.fromisoformat(start)):
        return "dispatch", "normal", f"Received before the {start}–{end} window. Check technician contact if needed.", None
    if local < datetime.combine(day, time.fromisoformat(end)):
        return "dispatch", "normal", f"Received during the {start}–{end} window. Check progress with dispatch.", None
    return "dispatch", "high", f"The {start}–{end} window had ended. Check whether the visit took place.", None


DATA_ISSUES = {
    "duplicate_email_id": "Duplicate email ID. Check the separate source records.",
    "missing_email_id": "Missing email ID. Verify the source record.",
    "missing_body": "Message body unavailable. Retrieve the complete email.",
    "invalid_received": "Missing or invalid receipt time. Check the original email.",
    "invalid_export": "Missing or invalid export time. Refresh the ticket data.",
}


def decide(flags, match, ticket, received, exported):
    """Apply precedence after collecting signals. Only explicit draft rules emit text."""
    def hold(queue, reason, priority="normal"):
        return queue, priority, reason, None

    if "safety" in flags:
        return hold("safety", "Possible hazard. Escalate immediately for safety review.", "urgent")
    if flags & COMPLAINTS:
        if "misconduct" in flags:
            reason = "Investigate reported technician conduct or charges."
        elif "legal_threat" in flags:
            reason = "Escalate the threatened legal or consumer complaint to a supervisor."
        elif "repeat_repair" in flags:
            reason = "Review recurring fault and repair history with a supervisor."
        else:
            reason = "Customer expresses dissatisfaction. Review the service history."
        return hold("complaints", reason, "high")
    if "negated_change" in flags:
        return hold("manual", "The message mentions a change it may be asking us to avoid. Check intent.")
    if "change_request" in flags:
        return hold("service_changes", "Verify ownership and process the requested change manually.", "high")
    problems = [reason for key, reason in DATA_ISSUES.items() if key in flags]
    if problems:
        return hold("manual", " ".join(problems))
    if "refund" in flags:
        return hold("refunds", "Check the order system. Refund data is unavailable.")
    if "documents" in flags:
        return hold("documents", "Check documents in the approved channel. Attachments are unavailable here.")
    if "payment" in flags:
        return hold("accounts", "Forward supplier payment enquiry to accounts.", "low")
    if "sales" in flags:
        return hold("sales", "Review commercial outreach outside customer support.", "low")
    if "installation" in flags:
        return hold("booking", "Check installation eligibility and booking instructions.")
    if not flags & {"status_query", "dispatch_issue"}:
        return hold("manual", "No supported status request detected.")
    if match != "matched":
        return hold("lookup", {
            "missing": "Request the service reference.",
            "multiple": "Clarify which service request to use.",
            "malformed": "Request the complete SR number. Do not infer missing digits.",
            "duplicate": "Resolve duplicate records in the export.",
            "not_found": "Check the live system for the reference absent from the export.",
        }[match])
    if "order_reference" in flags:
        return hold("manual", "Check the order and service references together.")
    # Assumption for historical replay, not a client freshness policy.
    if exported > received or exported.date() != received.date():
        return hold("manual", "No same-day snapshot at or before receipt. Refresh status.")

    ref = ticket["ticket"]
    stamp = exported.strftime("%d %b %Y at %H:%M")
    if ticket["status"] == "unassigned":
        return hold("dispatch", "No technician assigned. Ask dispatch for availability.")
    visit = appointment(ticket) if ticket["status"] == "scheduled" else None
    if "dispatch_issue" in flags:
        return dispatch_decision(visit, received)
    if "routine_enquiry" not in flags:
        return hold("manual", "The full message is not clearly a routine status or scheduling question.")
    if ticket["status"] == "awaiting_part" and not (ticket["visit_date"] or ticket["slot"]):
        draft = (f"Hi! Thanks for checking in about {ref}. As of our update on {stamp}, "
                 "we were still waiting for a part and didn’t have a visit date to share.")
        return "draft", "normal", "Part pending. No estimate supplied.", draft
    if ticket["status"] != "scheduled":
        return hold("manual", "Review ticket status before replying.")
    if not visit:
        return hold("manual", "Check missing or invalid visit details.")
    day, start, end = visit
    if day <= received.date():
        return dispatch_decision(visit, received)

    when = day.strftime("%d %b %Y")
    if "hinglish" in flags:
        draft = (f"Namaste! {exported:%d %b %Y} ke {exported:%H:%M} wale update ke hisaab se, "
                 f"aapki technician visit ({ref}) {when} ko {start} aur {end} ke beech scheduled thi.")
    else:
        greeting = "Thanks for following up" if "follow_up" in flags else "Thanks for checking in"
        draft = (f"Hi! {greeting} about {ref}. According to our {exported:%H:%M} update "
                 f"on {exported:%d %b %Y}, your technician was scheduled to visit "
                 f"on {when} between {start} and {end}.")
    return "draft", "normal", "Future visit in snapshot. Verify current schedule.", draft


def process(data):
    export = data["open_tickets_export"]
    # Scope local review state to the input, even when two messages mask identically.
    identity = json.dumps([data.get("inbox_id"), data["inbox"], export],
                          sort_keys=True, separators=(",", ":"))
    exported = timestamp(export.get("exported_at"))
    index = defaultdict(list)
    for row in export["tickets"]:
        index[row["ticket"]].append(row)

    items, by_ref = [], defaultdict(list)
    inbox = data["inbox"]
    for mail, (email_id, id_issue) in zip(inbox, review_ids(inbox), strict=True):
        received = timestamp(mail.get("received"))
        if received and exported:
            try:
                received = received.astimezone(exported.tzinfo)
            except OverflowError:
                received = None
        masked = set()
        subject, subject_intent = redact(content(mail.get("subject")), masked)
        body, body_intent = redact(content(mail.get("body")), masked)
        text = subject_intent + "\n" + body_intent
        refs = list(dict.fromkeys(f"{p.upper()}-{n}" for p, n in REFERENCE.findall(text)))
        service = [r for r in refs if r.startswith("SR-")]
        orders = [r for r in refs if r.startswith("KH-")]
        match, ticket = lookup(service, index)
        flags = {k for k, pattern in SIGNALS.items() if re.search(rf"(?<!\w)(?:{pattern})(?!\w)", text, re.I)}
        if id_issue:
            flags.add(id_issue)
        if not body:
            flags.add("missing_body")
        if not received:
            flags.add("invalid_received")
        if not exported:
            flags.add("invalid_export")
        if "status_query" in flags and not flags.intersection(DATA_ISSUES) and routine_enquiry(subject_intent, body_intent):
            flags.add("routine_enquiry")
        if orders:
            flags.add("order_reference")
        if ticket and ticket["status"] == "closed" and flags & COMPLAINTS:
            flags.add("closed_ticket_complaint")
        queue, priority, reason, draft = decide(flags, match, ticket, received, exported)
        for ref in service:
            if re.fullmatch(r"SR-\d{5}", ref):
                by_ref[ref].append(email_id)
        items.append({
            "email_id": email_id, "received": mail["received"] if received else None,
            "subject": subject or "(No subject)", "body": body or "[Body unavailable]", "redactions": sorted(masked),
            "service_refs": service, "order_refs": orders, "match": match, "ticket": ticket,
            "flags": sorted(flags), "queue": queue, "priority": priority,
            "reason": reason, "draft_reply": draft,
        })

    # Links are symmetric, imply no common sender and never influence decisions.
    for item in items:
        item["related_email_ids"] = list(dict.fromkeys(
            other for ref in item["service_refs"] for other in by_ref.get(ref, [])
            if other != item["email_id"]
        ))
    return {
        "mode": "historical_review_only",
        "inbox_key": hashlib.sha256(identity.encode()).hexdigest(),
        "exported_at": export["exported_at"] if exported else None,
        "review_note": "Evaluated at receipt in export local time. Verify sender and refresh ticket before using any draft.",
        "snapshot_assumption": "Drafts require an export from the same calendar day as the email, at or before receipt, in the export’s time zone. This is a prototype assumption, not a client policy.",
        "summary": {
            "emails": len(items),
            "drafts": sum(i["draft_reply"] is not None for i in items),
            "queues": dict(Counter(i["queue"] for i in items)),
            "priorities": dict(Counter(i["priority"] for i in items)),
        },
        "items": items,
    }


def render_page(result):
    """Embed only the redacted report. No running server or network access needed."""
    template = (ROOT / "review.template.html").read_text(encoding="utf-8")
    # The existing page expects string dates. Never invent a replacement time.
    display = dict(result, exported_at=result["exported_at"] or "")
    display["items"] = [row if row["received"] else dict(row, received="") for row in result["items"]]
    payload = json.dumps(display, ensure_ascii=False).replace("<", r"\u003c")
    return template.replace("%%REPORT%%", payload)


if __name__ == "__main__":
    source = input_path()
    output = ROOT / "review.json"
    page = ROOT / "review.html"
    for dest in (output, page):
        if dest.exists() and dest.samefile(source):
            raise ValueError("Output must be separate from the input.")
    result = process(json.loads(source.read_text(encoding="utf-8-sig")))
    html = render_page(result)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    page.write_text(html, encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))
