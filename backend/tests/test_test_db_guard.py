import os
import unittest
from urllib.parse import urlparse
from app.db.session import engine


class TestDbGuardTest(unittest.TestCase):
    def test_engine_uses_test_database_url(self):
        """Assert that the SQLAlchemy engine used during tests is strictly TEST_DATABASE_URL."""
        expected_url = os.getenv("TEST_DATABASE_URL")
        self.assertTrue(
            expected_url and expected_url.strip(),
            "TEST_DATABASE_URL must be set when running tests",
        )

        expected_clean = expected_url.strip()
        actual_url = engine.url.render_as_string(hide_password=False)

        # Both the raw string and parsed host/port/database must match
        self.assertEqual(actual_url, expected_clean)

        parsed = urlparse(actual_url)
        host = (parsed.hostname or "").lower()
        self.assertNotIn("supabase.com", host)
        self.assertNotIn("supabase.co", host)


if __name__ == "__main__":
    unittest.main()

