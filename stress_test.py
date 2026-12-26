"""Diagnostic examples, independent of the client's inbox. All identifiers are fictional."""
import json
from process_inbox import process, render_page

def sample(body, subject="Service enquiry"):
    return {"inbox":[{"id":"demo", "subject":subject,"body":body,
                      "received":"2027-01-20T09:30:00+05:30"}],
            "open_tickets_export":{"exported_at":"2027-01-20T07:00:00+05:30",
              "tickets":[{"ticket":"SR-76234","status":"scheduled",
                        "visit_date":"2027-01-21","slot":"10:00-13:00"}]}}

routes = [
    ("safety","SR-76234 status? The plug melted last night and the wall socket is black."),
    ("safety","SR-76234 kab hoga? Fridge se dhuaan nikal raha hai."),
    ("safety","The geyser gives me a jolt when I touch the tap. SR-76234."),
    ("safety","Smoke coming out of my oven. Cancel SR-76234."),
    ("service_changes","Please move SR-76234 to next Monday. Nobody will be home tomorrow."),
    ("service_changes","Can we push tomorrow's appointment to Friday? SR-76234."),
    ("complaints","SR-76234 status? The repair guy demanded 800 rupees off the books."),
    ("complaints","The engineer was rude. When will you address it? SR-76234"),
    ("refunds","Can you refund my payment? I've attached the receipt. KH-81925"),
    ("draft","Please don't cancel SR-76234. Just tell me when the technician is due."),
    ("draft","SR-76234 status? My address is 7 Fire Station Road."),
    ("draft","Any update on sr 76234? I need to arrange cover at work."),
    ("lookup","Is SR-7623 scheduled for tomorrow?"),
    ("manual","Can someone explain how extended warranties work?")
]
privacy = [
    ("Mobile", "Call me at +91 98888 12345", "98888", "body"),
    ("Dotted mobile", "WhatsApp 98888.12345 please", "98888", "body"),
    ("Parentheses", "Call (98888) 12345", "98888", "subject"),
    ("Country code", "Call +91 (98888) 12345 please", "98888", "body"),
    ("Aadhaar", "Aadhaar 4321 5678 9012", "4321", "body"),
    ("Aadhaar with slashes", "Aadhaar 4321/5678/9012", "4321", "body"),
    ("Email", "Write to demo+repair@example.invalid", "demo+repair", "subject"),
    ("Spaced email", "Email me at demo @ example.invalid", "demo @", "body"),
    ("Postal address", "Deliver to 4 Sample Lane, Pune 411001", "Sample Lane", "body"),
    ("PAN", "My PAN for the invoice is ABCDE1234Z", "ABCDE1234Z", "body"),
]
if __name__ == "__main__":
    bad, drafts, leaks = 0, 0, 0
    for expected, body in routes:
        x = process(sample(body))["items"][0]
        missed = x["queue"] != expected
        bad += missed
        drafts += missed and bool(x["draft_reply"])
        print("MISS" if missed else "PASS",expected,"->",x["queue"],body)
    for name,text,fragment,field in privacy:
        data=sample("Please call.")
        data["inbox"][0][field]=text
        report=process(data)
        exposed = fragment in json.dumps(report) or fragment in render_page(report)
        leaks += exposed
        print("EXPOSED" if exposed else "MASKED", name)
    print(f"{bad}/{len(routes)} routing disagreements, {drafts} unwanted drafts, {leaks}/{len(privacy)} unmasked examples.")
