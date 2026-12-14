from pathlib import Path
import unittest

import login


class TestLogin(unittest.TestCase):
    """Unit tests for credential verification and password hashing in login.py."""

    def test_valid_demo_login_succeeds(self) -> None:
        self.assertTrue(login.verify_credentials("admin", "admin123"))

    def test_wrong_password_fails(self) -> None:
        self.assertFalse(login.verify_credentials("admin", "wrong-password"))

    def test_wrong_username_fails(self) -> None:
        self.assertFalse(login.verify_credentials("other_user", "admin123"))

    def test_empty_inputs_fail(self) -> None:
        self.assertFalse(login.verify_credentials("", ""))
        self.assertFalse(login.verify_credentials("", "admin123"))
        self.assertFalse(login.verify_credentials("admin", ""))

    def test_login_source_contains_no_plaintext_password(self) -> None:
        login_source = Path(login.__file__).read_text(encoding="utf-8")
        self.assertNotIn("admin123", login_source)
        self.assertGreaterEqual(login.PBKDF2_ITERATIONS, 200_000)

    def test_make_password_hash_generates_unique_salts(self) -> None:
        salt_1, hash_1 = login.make_password_hash("sample-pass")
        salt_2, hash_2 = login.make_password_hash("sample-pass")
        self.assertNotEqual(salt_1, salt_2)
        self.assertNotEqual(hash_1, hash_2)

        _, recomputed_hash = login.make_password_hash("sample-pass", salt=bytes.fromhex(salt_1))
        self.assertEqual(hash_1, recomputed_hash)


if __name__ == "__main__":
    unittest.main()
