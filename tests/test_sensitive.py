import unittest

from src.sensitive import detect_sensitive


class TestSensitive(unittest.TestCase):
    def test_password_detected_and_masked(self):
        f = detect_sensitive("X", "Use password BlueRiver#29-12 to sign in to the test account.")
        self.assertIsNotNone(f)
        self.assertEqual(f.sensitivity_type, "password")
        self.assertEqual(f.risk, "high")
        self.assertNotIn("BlueRiver", f.masked_text)

    def test_otp_detected_and_masked(self):
        f = detect_sensitive("X", "Your OTP is 482193-20. It expires in 10 minutes.")
        self.assertEqual(f.sensitivity_type, "one_time_password")
        self.assertNotIn("482193", f.masked_text)

    def test_card_number_masked(self):
        f = detect_sensitive("X", "My card number is 4111 1111 1111 1111-92.")
        self.assertEqual(f.sensitivity_type, "card_number")
        self.assertNotIn("4111", f.masked_text)

    def test_home_address_masked(self):
        f = detect_sensitive("X", "My home address is 42 Lake View Road, Chennai-45.")
        self.assertEqual(f.sensitivity_type, "home_address")
        self.assertNotIn("Lake View", f.masked_text)

    def test_no_false_positive_on_clean_message(self):
        f = detect_sensitive("X", "The laptop battery is fully charged.")
        self.assertIsNone(f)

    def test_public_dict_never_leaks_raw_value(self):
        f = detect_sensitive("X", "Your OTP is 482193-20. It expires in 10 minutes.")
        d = f.to_public_dict()
        self.assertNotIn("matched_span", d)
        self.assertNotIn("482193", json_dump_safe(d))


def json_dump_safe(d):
    import json
    return json.dumps(d)


if __name__ == "__main__":
    unittest.main()
