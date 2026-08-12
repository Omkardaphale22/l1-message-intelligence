import unittest

from src.extractor import extract_item


class TestExtractor(unittest.TestCase):
    def test_task_with_deadline(self):
        item = extract_item(
            "MSG_1", "Can you review the privacy checklist before 2026-09-09?",
            "action_required", is_important_prefix=False, item_counter=1,
        )
        self.assertIsNotNone(item)
        self.assertEqual(item.type, "task")
        self.assertEqual(item.deadline, "2026-09-09")
        self.assertEqual(item.priority, "medium")

    def test_event_with_date_time_location(self):
        item = extract_item(
            "MSG_2",
            "Calendar update: family dinner, 2026-09-19 at 10:00, the library.",
            "meeting_or_event", is_important_prefix=False, item_counter=2,
        )
        self.assertIsNotNone(item)
        self.assertEqual(item.type, "event")
        self.assertEqual(item.deadline, "2026-09-19")
        self.assertEqual(item.time, "10:00")

    def test_important_prefix_forces_high_priority(self):
        item = extract_item(
            "MSG_3", "Important: Please submit the weekly report by 2026-09-09.",
            "action_required", is_important_prefix=True, item_counter=3,
        )
        self.assertEqual(item.priority, "high")

    def test_no_date_gives_null_deadline_and_low_priority(self):
        item = extract_item(
            "MSG_4", "Could you send it soon?",
            "action_required", is_important_prefix=False, item_counter=4,
        )
        self.assertIsNone(item.deadline)
        self.assertEqual(item.priority, "low")

    def test_named_person_is_extracted(self):
        item = extract_item(
            "MSG_5", "Please call Maya when you are free.",
            "action_required", is_important_prefix=False, item_counter=5,
        )
        self.assertEqual(item.person, "Maya")

    def test_non_actionable_category_returns_none(self):
        item = extract_item(
            "MSG_6", "The laptop battery is fully charged.",
            "general_information", is_important_prefix=False, item_counter=6,
        )
        self.assertIsNone(item)

    def test_never_fabricates_a_date(self):
        item = extract_item(
            "MSG_7", "Let us meet sometime next week.",
            "meeting_or_event", is_important_prefix=False, item_counter=7,
        )
        self.assertIsNotNone(item)
        self.assertIsNone(item.deadline)  # must stay null, not guessed


if __name__ == "__main__":
    unittest.main()
