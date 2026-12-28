import unittest
import uuid
from unittest.mock import MagicMock, patch
import requests

from fastapi.testclient import TestClient

from app.main import app
from app.api.deps import get_current_student, get_db
from app.core.config import settings
from app.models.user import User
from app.models.problem import Problem
from app.models.test_case import TestCase
from app.models.submission import Submission
from app.services.ai_tutor_service import (
    AITutorService,
    FALLBACK_MESSAGE,
    SOCRATIC_HINT_SYSTEM_PROMPT,
    ERROR_EXPLAINER_SYSTEM_PROMPT,
)


class TestAITutorService(unittest.TestCase):
    def setUp(self):
        AITutorService._rate_limit_history.clear()
        AITutorService._hints_used_per_lesson.clear()

        # Dummy student user
        self.student_id = uuid.uuid4()
        self.student = User(
            id=self.student_id,
            email="student@algoverse.test",
            username="student_tester",
            is_active=True,
        )

        self.lesson_id = uuid.uuid4()
        self.problem_id = uuid.uuid4()

        # Set up mock DB session
        self.db_mock = MagicMock()

        # Mock Problem
        self.problem = Problem(
            id=self.problem_id,
            lesson_id=self.lesson_id,
            title="Two Sum Problem",
            description="Find two indices that sum up to target.",
            solution_code_python="def twoSum(nums, target): return [0, 1]",
        )

        # Mock visible test case
        self.visible_test = TestCase(
            id=uuid.uuid4(),
            problem_id=self.problem_id,
            stdin_input="2 7 11 15\n9",
            expected_stdout="0 1",
            is_hidden=False,
            explanation="2 + 7 = 9",
            order_index=0,
        )

        # Mock hidden test case
        self.hidden_test = TestCase(
            id=uuid.uuid4(),
            problem_id=self.problem_id,
            stdin_input="SECRET_HIDDEN_INPUT_99999",
            expected_stdout="SECRET_HIDDEN_OUTPUT_99999",
            is_hidden=True,
            order_index=1,
        )

        # Wire DB queries
        def query_side_effect(model):
            q = MagicMock()
            if model == Problem:
                q.filter.return_value.first.return_value = self.problem
            elif model == TestCase:
                # filter by problem_id and is_hidden
                filter_mock = MagicMock()
                filter_mock.order_by.return_value.all.return_value = [self.visible_test, self.hidden_test]
                filter_mock.order_by.return_value.first.return_value = self.visible_test
                q.filter.return_value = filter_mock
            elif model == Submission:
                q.filter.return_value.order_by.return_value.first.return_value = None
            else:
                q.filter.return_value.first.return_value = None
            return q

        self.db_mock.query.side_effect = query_side_effect

        # Overrides for FastAPI test client
        app.dependency_overrides[get_current_student] = lambda: self.student
        app.dependency_overrides[get_db] = lambda: self.db_mock
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_gemini_success_returns_ai_source(self):
        """When Gemini succeeds with 200, response returns AI generated hint and source='ai'."""
        with patch.object(settings, "AI_PROVIDER", "gemini"), \
             patch.object(settings, "GEMINI_API_KEY", "test-key-12345"), \
             patch("requests.post") as mock_post:
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": "Consider using a hash map for fast complement lookups."}]
                        }
                    }
                ]
            }
            mock_post.return_value = mock_resp

            res = self.client.post(
                "/api/v1/ai/hint",
                json={
                    "lesson_id": str(self.lesson_id),
                    "hint_level": 1,
                },
            )

            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["source"], "ai")
            self.assertEqual(data["hint_text"], "Consider using a hash map for fast complement lookups.")
            self.assertEqual(data["hint_level"], 1)

    def test_gemini_404_model_not_found_returns_200_fallback(self):
        """When Gemini returns HTTP 404 (e.g. invalid/retired model name), endpoint returns HTTP 200 with fallback hint."""
        with patch.object(settings, "AI_PROVIDER", "gemini"), \
             patch.object(settings, "GEMINI_API_KEY", "test-key-12345"), \
             patch("requests.post") as mock_post:
            mock_resp = MagicMock()
            mock_resp.status_code = 404
            mock_resp.text = '{"error": {"code": 404, "message": "models/gemini-3.5-flash is not found"}}'
            mock_post.return_value = mock_resp

            res = self.client.post(
                "/api/v1/ai/hint",
                json={
                    "lesson_id": str(self.lesson_id),
                    "hint_level": 1,
                },
            )

            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["source"], "fallback")
            self.assertIn("Two Sum Problem", data["hint_text"])
            self.assertIn("2 7 11 15", data["hint_text"])
            # Never expose hidden test case
            self.assertNotIn("SECRET_HIDDEN_INPUT_99999", data["hint_text"])

    def test_gemini_429_rate_limit_retries_and_falls_back_200(self):
        """When Gemini returns HTTP 429 rate limit, it retries once, then returns HTTP 200 with fallback."""
        with patch.object(settings, "AI_PROVIDER", "gemini"), \
             patch.object(settings, "GEMINI_API_KEY", "test-key-12345"), \
             patch("requests.post") as mock_post, \
             patch("time.sleep"):
            mock_resp = MagicMock()
            mock_resp.status_code = 429
            mock_resp.text = "Quota exceeded"
            mock_post.return_value = mock_resp

            res = self.client.post(
                "/api/v1/ai/hint",
                json={
                    "lesson_id": str(self.lesson_id),
                    "hint_level": 2,
                },
            )

            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["source"], "fallback")
            self.assertIn("expected output is `0 1`", data["hint_text"])
            self.assertEqual(mock_post.call_count, 2)  # Initial + 1 retry

    def test_gemini_timeout_returns_200_fallback(self):
        """When Gemini times out after 20s, endpoint returns HTTP 200 with fallback."""
        with patch.object(settings, "AI_PROVIDER", "gemini"), \
             patch.object(settings, "GEMINI_API_KEY", "test-key-12345"), \
             patch("requests.post", side_effect=requests.exceptions.Timeout("Connection timed out after 20s")), \
             patch("time.sleep"):

            res = self.client.post(
                "/api/v1/ai/hint",
                json={
                    "lesson_id": str(self.lesson_id),
                    "hint_level": 3,
                },
            )

            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["source"], "fallback")
            self.assertIn("algorithmic strategy", data["hint_text"].lower())

    def test_missing_key_returns_200_fallback(self):
        """When API key is empty/missing, endpoint returns HTTP 200 with fallback hint (never 500)."""
        with patch.object(settings, "GEMINI_API_KEY", ""), \
             patch.object(settings, "AI_API_KEY", ""):

            res = self.client.post(
                "/api/v1/ai/hint",
                json={
                    "lesson_id": str(self.lesson_id),
                    "hint_level": 1,
                },
            )

            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["source"], "fallback")
            self.assertIn("Two Sum Problem", data["hint_text"])

    def test_verdict_tle_fallback_contains_loop_question(self):
        """TLE verdict generates hint asking if loop can run forever."""
        with patch.object(settings, "GEMINI_API_KEY", ""):
            res = self.client.post(
                "/api/v1/ai/hint",
                json={
                    "lesson_id": str(self.lesson_id),
                    "hint_level": 1,
                    "error_info": "Verdict: TLE (Time Limit Exceeded)",
                },
            )

            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertIn("can it run forever", data["hint_text"])

    def test_verdict_ce_fallback_shows_compiler_error_line(self):
        """CE verdict shows first compiler error line in plain words."""
        with patch.object(settings, "GEMINI_API_KEY", ""):
            res = self.client.post(
                "/api/v1/ai/hint",
                json={
                    "lesson_id": str(self.lesson_id),
                    "hint_level": 1,
                    "error_info": "SyntaxError: invalid syntax on line 4 (missing colon)",
                },
            )

            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertIn("SyntaxError: invalid syntax", data["hint_text"])

    def test_hints_never_contain_full_solution_code(self):
        """Rule: Hints must never contain full solution code."""
        with patch.object(settings, "GEMINI_API_KEY", ""):
            for level in (1, 2, 3):
                res = self.client.post(
                    "/api/v1/ai/hint",
                    json={
                        "lesson_id": str(self.lesson_id),
                        "hint_level": level,
                    },
                )
                self.assertEqual(res.status_code, 200)
                data = res.json()
                self.assertNotIn("def twoSum", data["hint_text"])
                self.assertNotIn("return [0, 1]", data["hint_text"])

    def test_rate_limiting_per_minute(self):
        """Enforce rate limit of AI_RATE_LIMIT_PER_MINUTE per student."""
        student_id = uuid.uuid4()
        with patch.object(settings, "AI_RATE_LIMIT_PER_MINUTE", 2):
            self.assertTrue(AITutorService._check_rate_limit(student_id))
            self.assertTrue(AITutorService._check_rate_limit(student_id))
            # 3rd request in same minute should be rejected
            self.assertFalse(AITutorService._check_rate_limit(student_id))

    def test_hints_remaining_tracking(self):
        """Ensure hint count decrements properly."""
        student_id = uuid.uuid4()
        lesson_id = uuid.uuid4()

        with patch.object(settings, "GEMINI_API_KEY", "test-key"), \
             patch.object(AITutorService, "_call_llm", return_value="Here is a level 1 guiding question."):
            hint_text, remaining, source = AITutorService.get_hint(
                db=self.db_mock,
                student_id=student_id,
                lesson_id=lesson_id,
                hint_level=1,
            )
            self.assertEqual(hint_text, "Here is a level 1 guiding question.")
            self.assertEqual(remaining, settings.AI_MAX_HINTS_PER_LESSON - 1)
            self.assertEqual(source, "ai")


if __name__ == "__main__":
    unittest.main()
