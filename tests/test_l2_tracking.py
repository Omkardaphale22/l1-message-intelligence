import unittest

from src.tracking import TrackingEngine
from src.priority import score_priority
from src.routing import route_message


def _seed_item():
    return [{
        "item_id": "ITEM_0001",
        "type": "task",
        "title": "Submit the weekly report",
        "description": "Submit the weekly report by 2026-09-09.",
        "deadline": "2026-09-09",
        "time": None,
        "person": None,
        "priority": "medium",
        "source_message_id": "MSG_0001",
    }]


class TestTracking(unittest.TestCase):
    def test_followup_links_to_existing_item_not_a_duplicate(self):
        engine = TrackingEngine(_seed_item())
        engine.process("MSG_1001", "Kabir", "Can you share an update on submit the weekly report?", "2026-09-10 09:00:00")
        self.assertEqual(len(engine.items), 1)  # no new item created
        group = list(engine.groups.values())[0]
        self.assertIn("MSG_1001", group.related_message_ids)

    def test_duplicate_new_task_announcement_does_not_create_second_item(self):
        engine = TrackingEngine([])
        engine.process("MSG_2001", "Rohan", "New task: compare two embedding models by 2026-10-01.", "2026-09-26 09:00:00")
        engine.process("MSG_2002", "Rohan", "Follow-up: new task: compare two embedding models by 2026-10-01.", "2026-09-27 09:00:00")
        self.assertEqual(len(engine.items), 1)
        group = list(engine.groups.values())[0]
        self.assertEqual(group.related_message_ids, ["MSG_2001", "MSG_2002"])

    def test_completion_message_sets_status_completed(self):
        engine = TrackingEngine(_seed_item())
        engine.process("MSG_1002", "Kabir", "Update: submit the weekly report has been completed successfully.", "2026-09-08 09:00:00")
        group = list(engine.groups.values())[0]
        self.assertEqual(group.status, "completed")

    def test_deadline_conflict_flagged(self):
        engine = TrackingEngine(_seed_item())
        engine.process(
            "MSG_1003", "Kabir",
            "Please note that submit the weekly report is due on 2026-09-12, although the earlier message listed another date.",
            "2026-09-08 09:00:00",
        )
        group = list(engine.groups.values())[0]
        self.assertTrue(group.had_conflict)
        self.assertEqual(group.latest_deadline, "2026-09-12")

    def test_sensitive_message_never_becomes_a_tracked_item(self):
        engine = TrackingEngine([])
        engine.process("MSG_3001", "Private Message", "Your fictional OTP is 864219. Do not share it.", "2026-09-26 09:00:00")
        self.assertEqual(len(engine.items), 0)
        self.assertEqual(len(engine.sensitive_findings), 1)
        self.assertNotIn("864219", str(engine.sensitive_findings))


class TestPriority(unittest.TestCase):
    def test_overdue_and_urgent_is_critical(self):
        d = score_priority("M1", "I1", "This is urgent.", "2026-09-10 09:00:00",
                            deadline="2026-09-08", status="pending")
        self.assertEqual(d.priority, "critical")
        self.assertIn("overdue", d.signals)
        self.assertIn("urgent_language", d.signals)

    def test_completed_is_always_low(self):
        d = score_priority("M1", "I1", "urgent urgent urgent", "2026-09-10 09:00:00",
                            deadline="2026-09-08", status="completed")
        self.assertEqual(d.priority, "low")

    def test_no_signals_is_low(self):
        d = score_priority("M1", "I1", "just checking in", "2026-09-01 09:00:00",
                            deadline=None, status="pending")
        self.assertEqual(d.priority, "low")


class TestRouting(unittest.TestCase):
    def test_high_risk_is_blocked(self):
        d = route_message("M1", "Use temporary password EdgeDemo#771 for the sample account.")
        self.assertEqual(d.route, "blocked")

    def test_medium_risk_needs_confirmation(self):
        d = route_message("M1", "Deliver the demo device to 22 Green Park Road, Chennai.")
        self.assertEqual(d.route, "confirm")

    def test_clean_message_is_local(self):
        d = route_message("M1", "The laptop battery is fully charged.")
        self.assertEqual(d.route, "local")


if __name__ == "__main__":
    unittest.main()
