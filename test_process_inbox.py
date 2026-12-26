"""Run python -B -m unittest -v in the assessment directory."""

import json
import unittest
from copy import deepcopy

from process_inbox import ROOT, input_path, process, render_page


def scenario(body, subject="Status", **ticket_fields):
    return {
        "inbox": [{"id": "example", "subject": subject, "body": body,
                   "received": "2027-03-04T11:00:00+05:30"}],
        "open_tickets_export": {
            "exported_at": "2027-03-04T08:00:00+05:30",
            "tickets": [{"ticket": "SR-82345", "status": "scheduled",
                         "visit_date": "2027-03-05", "slot": "12:00-15:00", **ticket_fields}],
        },
    }


def classify(*args, **kwargs):
    return process(scenario(*args, **kwargs))["items"][0]


class RoutingTests(unittest.TestCase):
    def test_unknown_or_mixed_content_never_drafts_even_with_a_valid_ticket(self):
        for subject, body in [
            ("Service enquiry", "SR-82345"),
            ("Status", "SR-82345. Please help."),
            ("Update SR-82345", "Hello"),
            ("Fwd: payment dispute", "Any update on SR-82345?"),
            ("Status", "SR-82345. Can someone call my landlord too?"),
            ("Service request", "SR-82345. When will?"),
            ("Status", "I can no longer be there tomorrow. SR-82345"),
            ("Status", "SR-82345. Is there a fee for this?"),
            ("Status", "SR-82345. Please call me on 81111 22222."),
            ("Status", "SR-82345. The machine makes a strange noise."),
            ("Status", "SR-82345. Please don't move the visit."),
            ("Status", "SR-82345. पुणे में कोई है?"),
        ]:
            with self.subTest(subject=subject, body=body):
                for ticket in ({}, dict(status="awaiting_part", visit_date=None, slot=None)):
                    row = classify(body, subject, **ticket)
                    self.assertEqual(row["match"], "matched")
                    self.assertEqual(row["queue"], "manual")
                    self.assertIsNone(row["draft_reply"])

    def test_hazard_variants_and_adjacent_redaction(self):
        for text in ("The cable is melting", "The adapter looks scorched",
                     "There is a tingling feeling", "Motor se dhuan aa raha hai",
                     "Nalka chhoone pe jhatka laga", "धुआँ आ रहा है",
                     "Contact me at user @ example.org. Smoke near the wiring",
                     "Address: 32 River Lane, the switch is sparking"):
            with self.subTest(text=text):
                row = classify("Any update on SR-82345? " + text)
                self.assertEqual((row["queue"], row["priority"]), ("safety", "urgent"))
                self.assertIsNone(row["draft_reply"])

    def test_new_contact_formats_are_masked_in_report_and_page(self):
        for label, value in [
            ("phone", "+91 (8777) 333-222"),
            ("phone", "798.123.4567"),
            ("aadhaar", "8364 / 2546 / 1729"),
            ("pan", "vwxyz7421k"),
            ("address", "32 River Lane, Mysuru 570001"),
            ("email", "person+house @ mail . example . org"),
        ]:
            with self.subTest(label=label):
                report = process(scenario(value, subject=value))
                item = report["items"][0]
                self.assertEqual(item["body"], f"[{label.upper()}]")
                self.assertEqual(item["subject"], item["body"])
                self.assertNotIn(value, json.dumps(report))
                self.assertNotIn(value, render_page(report))

    def test_new_routine_phrasings_still_receive_drafts(self):
        for question in ("Can I get an update on SR-82345?",
                         "When is my appointment scheduled? SR-82345",
                         "SR-82345 kab aayega?", "SR-82345, what time will the technician come?"):
            with self.subTest(question=question):
                row = classify(question, "Service enquiry")
                self.assertEqual(row["queue"], "draft")
                self.assertIn("routine_enquiry", row["flags"])

    def test_no_unwanted_drafts_or_exposed_examples_in_stress_set(self):
        from stress_test import routes, sample, privacy
        for expected, text in routes:
            with self.subTest(text=text):
                row = process(sample(text))["items"][0]
                if expected != "draft":
                    self.assertIsNone(row["draft_reply"])
                if expected == "safety":
                    self.assertEqual((row["queue"], row["priority"]), ("safety", "urgent"))
        for name, text, fragment, field in privacy:
            with self.subTest(name=name):
                data = sample("Contact details")
                data["inbox"][0][field] = text
                report = process(data)
                self.assertNotIn(fragment, json.dumps(report))
                self.assertNotIn(fragment, render_page(report))

    def test_review_scope_changes_even_if_redaction_hides_the_difference(self):
        first = scenario("Status SR-82345. Call 9888812345")
        second = scenario("Status SR-82345. Call 9777765432")
        original = process(first)
        self.assertEqual(original["items"], process(second)["items"])
        self.assertNotEqual(original["inbox_key"], process(second)["inbox_key"])
        self.assertEqual(original["inbox_key"], process(deepcopy(first))["inbox_key"])
        first["open_tickets_export"]["tickets"][0]["slot"] = "13:00-14:00"
        self.assertNotEqual(original["inbox_key"], process(first)["inbox_key"])

    def test_html_contains_only_redacted_inert_message_data(self):
        html = render_page(process(scenario("</script><img src=x> 9876543210")))
        self.assertNotIn("</script><img", html)
        self.assertNotIn("9876543210", html)
        self.assertIn(r"\u003c/script>", html)
        self.assertIn("[PHONE]", html)

    def test_safety_over_complaint_change_and_documents(self):
        row = classify("Cancel SR-82345. Rude technician. Aadhaar 6456 8754 3212 attached.",
                       subject="Burning smell. Call +91 98765 43210")
        self.assertEqual((row["queue"], row["priority"]), ("safety", "urgent"))
        self.assertIsNone(row["draft_reply"])
        self.assertEqual(row["redactions"], ["aadhaar", "phone"])
        self.assertTrue({"safety", "misconduct", "change_request", "documents"} <= set(row["flags"]))
        self.assertNotIn("98765", json.dumps(row))
        self.assertNotIn("6456", json.dumps(row))

    def test_contact_details_do_not_change_decision(self):
        for text, queue in [("Consumer forum complaint", "complaints"),
                            ("Status please", "draft"), ("Smoke", "safety")]:
            with self.subTest(text=text):
                plain = classify("SR-82345 " + text)
                masked = classify("SR-82345 " + text + " Call 9876543210 or me@example.org")
                self.assertEqual(masked["redactions"], ["email", "phone"])
                self.assertEqual(masked["queue"], queue)
                for field in ("priority", "queue", "draft_reply"):
                    self.assertEqual(plain[field], masked[field])

    def test_exact_match_alone_never_authorizes_draft(self):
        for request in ("Cancel", "Reschedule", "Refund status", "Warranty documents",
                        "Rude technician", "Is this safe to use?", "Please help"):
            with self.subTest(request=request):
                row = classify("SR-82345 " + request, subject="Help")
                self.assertIsNone(row["draft_reply"])

    def test_ambiguous_or_invalid_references(self):
        for ref, expected in [("SR-8234", "malformed"), ("SR-823456", "malformed"),
                              ("SR-00000", "not_found"), ("SR-82345 SR-82346", "multiple"),
                              ("", "missing")]:
            with self.subTest(ref=ref):
                row = classify(ref)
                self.assertEqual(row["match"], expected)
                self.assertIsNone(row["ticket"])
                self.assertIsNone(row["draft_reply"])

    def test_duplicate_ticket_rows(self):
        data = scenario("SR-82345")
        data["open_tickets_export"]["tickets"] *= 2
        row = process(data)["items"][0]
        self.assertEqual(row["match"], "duplicate")
        self.assertIsNone(row["draft_reply"])

    def test_repeated_reference_in_one_message(self):
        row = classify("sr 82345 kab hoga", subject="SR-82345")
        self.assertEqual(row["service_refs"], ["SR-82345"])
        self.assertIn("05 Mar 2027", row["draft_reply"])
        self.assertIn("12:00 aur 15:00", row["draft_reply"])

    def test_snapshot_age_and_future_snapshot(self):
        for stamp in ("2027-03-03T08:00:00+05:30", "2027-03-04T13:00:00+05:30"):
            data = scenario("SR-82345")
            data["open_tickets_export"]["exported_at"] = stamp
            self.assertIsNone(process(data)["items"][0]["draft_reply"])

    def test_schedule_must_be_future_and_complete(self):
        for fields in ({"visit_date": "2027-03-04"}, {"visit_date": "2027-03-01"},
                       {"slot": None}, {"visit_date": None}, {"slot": "14:00-11:00"},
                       {"slot": "24:00-25:00"}, {"status": "closed"}, {"status": "unknown"}):
            with self.subTest(fields=fields):
                self.assertIsNone(classify("SR-82345", **fields)["draft_reply"])

    def test_dispatch_boundaries_use_export_timezone(self):
        for clock, priority, phase in [
            ("06:29:59", "normal", "before"), ("06:30:00", "normal", "during"),
            ("09:29:59", "normal", "during"), ("09:30:00", "high", "ended"),
        ]:
            with self.subTest(clock=clock):
                data = scenario("Nobody called. SR-82345", visit_date="2027-03-04")
                data["inbox"][0]["received"] = f"2027-03-04T{clock}+00:00"
                row = process(data)["items"][0]
                self.assertEqual((row["queue"], row["priority"]), ("dispatch", priority))
                self.assertIn(phase, row["reason"])
                self.assertIsNone(row["draft_reply"])

    def test_complaints_and_hazards_override_early_contact(self):
        for text, priority in [("Very disappointed", "high"), ("Burning smell", "urgent")]:
            row = classify("Nobody called. SR-82345 " + text, visit_date="2027-03-04")
            self.assertEqual(row["priority"], priority)

    def test_drafts_include_snapshot_and_ticket(self):
        for text in ["Status please", "Asking again", "Kab hoga"]:
            draft = classify("SR-82345 " + text)["draft_reply"]
            for fact in ["04 Mar 2027", "08:00", "SR-82345", "05 Mar 2027", "12:00", "15:00"]:
                self.assertIn(fact, draft)

    def test_related_messages_remain_independent(self):
        data = scenario("SR-82345")
        data["inbox"].append(dict(data["inbox"][0], id="another", body="SR-82345 sparks"))
        first, second = process(data)["items"]
        self.assertEqual(first["related_email_ids"], ["another"])
        self.assertEqual(second["related_email_ids"], ["example"])
        self.assertEqual(first["queue"], "draft")
        self.assertEqual(second["queue"], "safety")

    def test_reference_in_subject_and_order_only(self):
        row = classify("When?", subject="Refund KH-12345")
        self.assertEqual(row["order_refs"], ["KH-12345"])
        self.assertEqual(row["queue"], "refunds")
        self.assertIsNone(row["draft_reply"])


class RobustnessTests(unittest.TestCase):
    def test_fuel_release_in_either_order(self):
        for text in ("I can smell gas in my kitchen", "There’s a strong odour of propane",
                     "The gas pipe has been hissing", "LPG ki badbu aa rahi hai",
                     "I smelt cooking gas even with all burners off"):
            with self.subTest(text=text):
                row = classify(f"Please cancel SR-82345. {text}")
                self.assertEqual((row["queue"], row["priority"]), ("safety", "urgent"))
                self.assertIsNone(row["draft_reply"])

    def test_airborne_hazards_and_electrical_contact(self):
        for text in ("Oven giving off toxic fumes", "Noxious vapour in the kitchen",
                     "Carbon monoxide alarm", "My iron shocked me", "The dryer keeps shocking us",
                     "I was shocked when I touched the door", "Got shocked by the water purifier"):
            with self.subTest(text=text):
                row = classify("When is SR-82345 scheduled?", subject=text)
                self.assertEqual((row["queue"], row["priority"]), ("safety", "urgent"))
                self.assertIsNone(row["draft_reply"])

    def test_no_hazard_from_fuel_or_surprise_alone(self):
        for text in ("Can you install a gas hob?", "I am shocked at this bill",
                     "Do you supply LPG regulators?", "Shocking customer service"):
            with self.subTest(text=text):
                self.assertNotIn("safety", classify(text)["flags"])

    def test_duplicate_ids_never_merge_or_steal_a_real_id(self):
        data = scenario("SR-82345 status?")
        first = data["inbox"][0]
        data["inbox"].extend([dict(first), dict(first, id="example~1")])
        original = deepcopy(data)
        rows = process(data)["items"]
        self.assertEqual(data, original)
        self.assertEqual(rows, process(data)["items"])
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[2]["email_id"], "example~1")
        self.assertEqual(rows[2]["queue"], "draft")
        keys = {x["email_id"] for x in rows}
        self.assertEqual(len(keys), 3)
        for row in rows:
            self.assertEqual(set(row["related_email_ids"]), keys - {row["email_id"]})
        for row in rows[:2]:
            self.assertIn("duplicate_email_id", row["flags"])
            self.assertEqual((row["queue"], row["draft_reply"]), ("manual", None))

    def test_missing_or_unusable_body_and_id(self):
        for field, flag in [("body", "missing_body"), ("id", "missing_email_id")]:
            for value in (None, "", " \n", 123, [], {}):
                with self.subTest(field=field, value=value):
                    data = scenario("Status SR-82345", "SR-82345 status")
                    data["inbox"][0][field] = value
                    row = process(data)["items"][0]
                    self.assertIn(flag, row["flags"])
                    self.assertEqual((row["queue"], row["draft_reply"]), ("manual", None))
                    self.assertTrue(row["email_id"])

    def test_bad_receipt_time_does_not_block_other_mail(self):
        for value in (None, "", "tomorrow", "2027-02-29T12:00:00Z", "2027-03-04",
                      "2027-03-04T08:30:00", "2027-03-04T09:30:00+05:75", 0):
            with self.subTest(value=value):
                data = scenario("SR-82345 status")
                data["inbox"].append(dict(data["inbox"][0], id="bad", received=value))
                good, bad = process(data)["items"]
                self.assertEqual(good["queue"], "draft")
                self.assertEqual((bad["queue"], bad["received"], bad["draft_reply"]),
                                 ("manual", None, None))
                self.assertIn("invalid_received", bad["flags"])

    def test_bad_snapshot_blocks_drafts_and_preserves_safety(self):
        for value in ("missing", None, "bad", "2027-03-04T08:00:00"):
            with self.subTest(value=value):
                data = scenario("Status SR-82345")
                data["inbox"].append(dict(data["inbox"][0], id="alarm", body="I smell gas"))
                export = data["open_tickets_export"]
                if value == "missing":
                    del export["exported_at"]
                else:
                    export["exported_at"] = value
                report = process(data)
                self.assertIsNone(report["exported_at"])
                self.assertEqual(report["summary"]["drafts"], 0)
                self.assertEqual([x["queue"] for x in report["items"]], ["manual", "safety"])
                self.assertTrue(all("invalid_export" in x["flags"] for x in report["items"]))
                self.assertIn("invalid_export", render_page(report))

    def test_subject_only_hazard_wins_with_multiple_errors(self):
        data = scenario("SR-82345 status")
        data["inbox"].extend([{"id": "example", "subject": "Fumes coming from the cooker"},
                              {"subject": "SR-82345 status"}])
        _, alarm, other = process(data)["items"]
        self.assertEqual((alarm["queue"], alarm["priority"]), ("safety", "urgent"))
        self.assertTrue({"duplicate_email_id", "invalid_received", "missing_body"} <= set(alarm["flags"]))
        self.assertEqual(other["queue"], "manual")
        self.assertIn("missing_email_id", other["flags"])
        self.assertIsNone(other["draft_reply"])


class SampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(input_path().read_text(encoding="utf-8-sig"))

    def test_public_sample_masking_and_outcomes(self):
        masked = json.loads((ROOT / "client-inbox.masked.json").read_text(encoding="utf-8"))
        self.assertNotIn("client_brief", masked)
        self.assertIn("[PHONE]", json.dumps(masked))
        self.assertIn("[AADHAAR]", json.dumps(masked))
        self.assertNotRegex(json.dumps(masked), r"\d{5} \d{5}|\d{4} \d{4} \d{4}")
        public = process(masked)
        self.assertEqual(public["summary"]["queues"], {
            "dispatch": 3, "refunds": 2, "complaints": 3, "draft": 8, "accounts": 1,
            "documents": 1, "safety": 1, "service_changes": 1, "lookup": 2,
            "sales": 1, "booking": 1,
        })
        self.assertEqual(public["summary"]["priorities"], {"normal": 17, "high": 4, "low": 2, "urgent": 1})
        if (ROOT / "client-inbox.json").exists():
            for old, new in zip(process(self.data)["items"], public["items"], strict=True):
                for key in ("email_id", "queue", "priority", "draft_reply", "related_email_ids"):
                    self.assertEqual(old[key], new[key])

    def test_sample_coverage_and_privacy(self):
        result = process(self.data)
        items = result["items"]
        self.assertEqual([r["email_id"] for r in items], [m["id"] for m in self.data["inbox"]])
        self.assertEqual(len(items), 24)
        self.assertEqual(sum(r["match"] == "matched" for r in items), 16)
        self.assertEqual(result["summary"]["drafts"], 8)
        for row in items:
            self.assertTrue(row["reason"])
            self.assertEqual(row["queue"] == "draft", bool(row["draft_reply"]))
            if row["draft_reply"]:
                self.assertIn(row["ticket"]["ticket"], row["draft_reply"])
            if "closed_ticket_complaint" in row["flags"]:
                self.assertEqual(row["queue"], "complaints")
        self.assertNotRegex(json.dumps(result), r"\d{5} \d{5}|\d{4} \d{4} \d{4}")

    def test_renaming_ids_and_reversing_input_preserves_decisions(self):
        changed = deepcopy(self.data)
        for number, mail in enumerate(changed["inbox"]):
            mail["id"] = f"alternate-{number}"
        changed["inbox"].reverse()
        rows = process(changed)["items"]
        for old, new in zip(process(self.data)["items"], reversed(rows), strict=True):
            for field in ("queue", "priority", "flags", "reason", "draft_reply"):
                self.assertEqual(old[field], new[field])
            self.assertEqual(len(old["related_email_ids"]), len(new["related_email_ids"]))


if __name__ == "__main__":
    unittest.main()
