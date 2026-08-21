import unittest

from src.classifier import classify_message


class TestClassifier(unittest.TestCase):
    def test_action_required(self):
        c = classify_message("X", "Kabir", "Please submit the weekly report by 2026-09-09.")
        self.assertEqual(c.category, "action_required")

    def test_meeting_or_event(self):
        c = classify_message("X", "Meera", "Calendar update: team stand-up, 2026-09-14 at 9:00, the library.")
        self.assertEqual(c.category, "meeting_or_event")

    def test_personal_information(self):
        c = classify_message("X", "Aarav", "For my profile, my favourite language is Python.")
        self.assertEqual(c.category, "personal_information")

    def test_promotional_by_sender(self):
        c = classify_message("X", "Promotions", "Get 25% off selected headphones this weekend. Use code SAVE20.")
        self.assertEqual(c.category, "promotional")

    def test_general_information_fallback(self):
        c = classify_message("X", "Rohan", "The laptop battery is fully charged.")
        self.assertEqual(c.category, "general_information")

    def test_sensitive_overrides_everything(self):
        c = classify_message("X", "Meera", "One more thing: My card number is 4111 1111 1111 1111-92.")
        self.assertEqual(c.category, "sensitive_information")

    def test_prefix_is_stripped_before_matching(self):
        with_prefix = classify_message("X", "Ishaan", "FYI: Can you review the privacy checklist before 2026-09-09?")
        without_prefix = classify_message("Y", "Ishaan", "Can you review the privacy checklist before 2026-09-09?")
        self.assertEqual(with_prefix.category, without_prefix.category)


if __name__ == "__main__":
    unittest.main()
