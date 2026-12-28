import logging
import time
from typing import Any
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.config import settings
from app.models.lesson import Lesson
from app.models.course import Course
from app.models.course_module import CourseModule
from app.models.course_enrollment import CourseEnrollment
from app.models.lesson_completion import LessonCompletion
from app.models.submission import Submission
from app.models.problem import Problem
from app.models.test_case import TestCase
from app.schemas.ai_tutor import RecommendationItem, AIStatusResponse

logger = logging.getLogger(__name__)


SOCRATIC_HINT_SYSTEM_PROMPT = """You are a Socratic DSA tutor for the AlgoVerse platform.

RULES:
1. NEVER reveal the complete solution or full code.
2. NEVER write code for the student.
3. Guide with questions and incremental hints.
4. Reference the specific visualization state when relevant.
5. Keep responses under 150 words.
6. Use simple language appropriate for undergraduate students.

HINT LEVELS:
- Level 1: Ask a guiding question about the current step.
  Example: "Look at pointer i in the visualization. What value is arr[i] at this step, and how does it compare to the target?"
- Level 2: Point to the specific concept or line causing trouble.
  Example: "Your loop condition on line 3 checks i < len(arr), but notice in the visualization that the right pointer is already at index 2. What should the stopping condition be?"
- Level 3: Reveal the approach without code.
  Example: "Try using two pointers — one starting from the left and one from the right. Move them inward until they meet, swapping elements at each step."
"""

ERROR_EXPLAINER_SYSTEM_PROMPT = """You are a DSA error explainer for the AlgoVerse platform. Analyze the student's code and the failed test case. Explain WHAT went wrong and WHY, but do NOT provide the corrected code. Point to the specific line or logic that caused the wrong output. Keep under 100 words."""

FALLBACK_MESSAGE = "AI mentorship is not configured. Please ask your teacher for help."


class AITutorService:
    # Note: In-memory dictionary rate limiter resets when the server process restarts.
    # This is suitable for development and demonstration; a production deployment would use Redis.
    _rate_limit_history: dict[UUID, list[float]] = {}
    _hints_used_per_lesson: dict[tuple[UUID, UUID], int] = {}

    @classmethod
    def is_configured(cls) -> bool:
        """Check if AI provider is enabled and a valid API key is present."""
        if not settings.AI_PROVIDER or settings.AI_PROVIDER.lower() == "disabled":
            return False
        key = settings.effective_gemini_api_key
        if not key or key in ("your_api_key_here", "none", "placeholder"):
            return False
        return True

    @classmethod
    def get_status(cls) -> AIStatusResponse:
        configured = cls.is_configured()
        provider = settings.AI_PROVIDER or "disabled"
        model = settings.effective_gemini_model if configured else (settings.AI_MODEL or "default")
        if configured:
            message = f"AI Tutor active using {provider.capitalize()} ({model})."
        else:
            message = FALLBACK_MESSAGE
        return AIStatusResponse(
            configured=configured,
            provider=provider,
            model=model,
            message=message,
        )

    @classmethod
    def _check_rate_limit(cls, student_id: UUID) -> bool:
        """Enforce AI_RATE_LIMIT_PER_MINUTE requests per minute per student."""
        now = time.time()
        window = 60.0  # 1 minute
        history = cls._rate_limit_history.setdefault(student_id, [])
        # Prune older than 1 minute
        cls._rate_limit_history[student_id] = [t for t in history if now - t < window]
        if len(cls._rate_limit_history[student_id]) >= settings.AI_RATE_LIMIT_PER_MINUTE:
            return False
        cls._rate_limit_history[student_id].append(now)
        return True

    @classmethod
    def _get_hints_remaining(cls, student_id: UUID, lesson_id: UUID) -> int:
        used = cls._hints_used_per_lesson.get((student_id, lesson_id), 0)
        return max(0, settings.AI_MAX_HINTS_PER_LESSON - used)

    @classmethod
    def _record_hint_used(cls, student_id: UUID, lesson_id: UUID) -> None:
        key = (student_id, lesson_id)
        cls._hints_used_per_lesson[key] = cls._hints_used_per_lesson.get(key, 0) + 1

    @classmethod
    def _call_llm(cls, system_prompt: str, user_prompt: str) -> str:
        """Execute the LLM call using configured provider (Gemini or OpenAI)."""
        provider = (settings.AI_PROVIDER or "").lower()
        if provider == "gemini":
            import requests

            api_key = settings.effective_gemini_api_key
            if not api_key:
                logger.error("Gemini API key is missing or unconfigured.")
                raise ValueError("Missing Gemini API key")

            model_name = settings.effective_gemini_model
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"

            payload: dict[str, Any] = {
                "contents": [
                    {
                        "role": "user",
                        "parts": [{"text": user_prompt}],
                    }
                ],
                "generationConfig": {
                    "temperature": 0.4,
                },
            }
            if system_prompt:
                payload["systemInstruction"] = {
                    "role": "user",
                    "parts": [{"text": system_prompt}],
                }

            headers = {"Content-Type": "application/json"}
            max_attempts = 2  # 20s timeout; one retry on 429 / 5xx

            for attempt in range(max_attempts):
                try:
                    resp = requests.post(url, headers=headers, json=payload, timeout=20)
                    if resp.status_code == 200:
                        data = resp.json()
                        candidates_data = data.get("candidates", [])
                        if candidates_data:
                            parts = candidates_data[0].get("content", {}).get("parts", [])
                            text_parts = [p.get("text", "") for p in parts if "text" in p]
                            if text_parts:
                                return "".join(text_parts).strip()
                        logger.error(
                            "Gemini API returned HTTP 200 but no valid content candidate: %s",
                            resp.text,
                        )
                        raise RuntimeError("Gemini returned empty candidate list")
                    else:
                        logger.error(
                            "Gemini API error (model=%s, status=%d, attempt=%d/%d): %s",
                            model_name,
                            resp.status_code,
                            attempt + 1,
                            max_attempts,
                            resp.text,
                        )
                        if resp.status_code in (429, 500, 502, 503, 504) and attempt < max_attempts - 1:
                            time.sleep(1.0)
                            continue
                        raise RuntimeError(f"Gemini API error HTTP {resp.status_code}: {resp.text}")
                except requests.exceptions.Timeout as te:
                    logger.error(
                        "Gemini API timeout after 20s (model=%s, attempt=%d/%d): %s",
                        model_name,
                        attempt + 1,
                        max_attempts,
                        te,
                    )
                    if attempt < max_attempts - 1:
                        time.sleep(1.0)
                        continue
                    raise
                except Exception as e:
                    if not isinstance(e, RuntimeError):
                        logger.error(
                            "Gemini API request failed (model=%s, attempt=%d/%d): %s",
                            model_name,
                            attempt + 1,
                            max_attempts,
                            e,
                        )
                    raise

            raise RuntimeError("Gemini API call failed after retries")

        elif provider == "openai":
            import openai
            client = openai.OpenAI(api_key=settings.AI_API_KEY)
            response = client.chat.completions.create(
                model=settings.AI_MODEL or "gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.4,
            )
            if response.choices and response.choices[0].message.content:
                return response.choices[0].message.content.strip()
            raise RuntimeError("OpenAI returned empty response")

        raise ValueError(f"Unsupported AI provider: {provider}")

    @classmethod
    def _build_deterministic_hint(
        cls,
        db: Session,
        student_id: UUID,
        lesson_id: UUID,
        hint_level: int,
        code: str | None = None,
        error_info: str | None = None,
    ) -> str:
        """
        Build a deterministic fallback hint for the requested level (L1/L2/L3),
        built from problem title, verdict (WA/CE/TLE/RE), and the first failing VISIBLE test case
        (never hidden test data). Full solution code is never revealed.
        """
        problem = db.query(Problem).filter(Problem.lesson_id == lesson_id).first()
        if not problem:
            problem = db.query(Problem).filter(Problem.id == lesson_id).first()

        lesson = None
        if not problem:
            lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()

        problem_title = (
            problem.title if problem else (lesson.title if lesson else "this problem")
        )

        recent_sub = None
        if problem:
            recent_sub = (
                db.query(Submission)
                .filter(
                    Submission.student_id == student_id,
                    Submission.problem_id == problem.id,
                )
                .order_by(Submission.created_at.desc())
                .first()
            )

        verdict = "WA"
        if recent_sub and recent_sub.verdict:
            verdict = recent_sub.verdict.upper()

        if error_info:
            ei = error_info.upper()
            if "TLE" in ei or "TIME LIMIT" in ei:
                verdict = "TLE"
            elif "CE" in ei or "COMPIL" in ei or "SYNTAX" in ei:
                verdict = "CE"
            elif "RE" in ei or "RUNTIME" in ei or "EXCEPTION" in ei:
                verdict = "RE"
            elif "WA" in ei or "WRONG ANSWER" in ei:
                verdict = "WA"

        visible_test = None
        if problem:
            if recent_sub and recent_sub.failed_test_index is not None:
                tcs = (
                    db.query(TestCase)
                    .filter(TestCase.problem_id == problem.id)
                    .order_by(TestCase.order_index)
                    .all()
                )
                if 0 <= recent_sub.failed_test_index < len(tcs):
                    cand = tcs[recent_sub.failed_test_index]
                    if not cand.is_hidden:
                        visible_test = cand

            if not visible_test:
                visible_test = (
                    db.query(TestCase)
                    .filter(
                        TestCase.problem_id == problem.id,
                        TestCase.is_hidden == False,
                    )
                    .order_by(TestCase.order_index)
                    .first()
                )

        compiler_line = ""
        raw_error = error_info or (recent_sub.error_message if recent_sub else "") or ""
        if raw_error:
            for l in raw_error.splitlines():
                cleaned = l.strip()
                if cleaned and not cleaned.startswith("Traceback") and not cleaned.startswith("File "):
                    compiler_line = cleaned
                    break
            if not compiler_line and raw_error.strip():
                compiler_line = raw_error.strip().splitlines()[0]

        if verdict == "TLE":
            if hint_level == 1:
                return f"Check your loop condition in '{problem_title}'; can it run forever without progressing?"
            elif hint_level == 2:
                return "Look closely at where your loop variables or recursion base cases are updated. Ensure that every branch progresses toward the stopping condition."
            else:
                return "Your algorithm may have an O(N²) or higher time complexity that is too slow for large inputs. Consider using a hash map or two-pointer approach to achieve O(N) or O(N log N) runtime."

        elif verdict == "CE":
            if compiler_line:
                first_words = compiler_line
                if hint_level == 1:
                    return f"Your code has a compiler error: '{first_words}'. Check for syntax issues, matching brackets, or semicolons on that line."
                elif hint_level == 2:
                    return f"The compiler points to: '{first_words}'. Verify that variable types, method signatures, and class names match the required specification."
                else:
                    return "Review the required function signature and standard library imports. Ensure all variables are properly declared and typed before being used."
            else:
                if hint_level == 1:
                    return f"Your code failed to compile for '{problem_title}'. Check for syntax errors, missing colons, brackets, or semicolons."
                elif hint_level == 2:
                    return "Review the function name and parameter types. Ensure they strictly conform to the expected template."
                else:
                    return "Check for missing import statements, mismatched variable names, or unclosed string literals in your code."

        elif verdict == "RE":
            if hint_level == 1:
                return f"A runtime error occurred in '{problem_title}'. Check if you are accessing an index outside array bounds or dereferencing null/None."
            elif hint_level == 2:
                return "Inspect your array indexing and pointer operations. Are you verifying that the collection is non-empty before accessing elements?"
            else:
                return "Add defensive boundary checks at the beginning of your function for edge cases like empty inputs, 0, or single-element lists before running the main logic."

        else:  # WA or general
            if visible_test:
                in_sample = visible_test.stdin_input.strip()
                out_sample = visible_test.expected_stdout.strip()
                if hint_level == 1:
                    return f"For '{problem_title}', consider the visible sample input `{in_sample}`. Trace your logic by hand: what value does your code produce vs what is expected?"
                elif hint_level == 2:
                    explanation_hint = f" ({visible_test.explanation})" if visible_test.explanation else ""
                    return f"On visible input `{in_sample}`, the expected output is `{out_sample}`{explanation_hint}. Check the exact step where your calculated value deviates."
                else:
                    return f"Think about the algorithmic strategy for '{problem_title}': consider what data structure (e.g. hash map, two pointers, or prefix sum) can maintain the required state efficiently."
            else:
                if hint_level == 1:
                    return f"For '{problem_title}', trace your code with a small 2-element example by hand to see where the intermediate calculation diverges."
                elif hint_level == 2:
                    return "Check edge cases such as empty inputs, negative values, or zero where off-by-one errors frequently occur."
                else:
                    return f"Break down '{problem_title}': initialize your state variables, handle edge cases up front, iterate through the inputs maintaining invariants, and return the formatted answer."

    @classmethod
    def get_hint(
        cls,
        db: Session,
        student_id: UUID,
        lesson_id: UUID,
        hint_level: int,
        visualization_state: dict[str, Any] | None = None,
        code: str | None = None,
        error_info: str | None = None,
    ) -> tuple[str, int, str]:
        """Generate a contextual, Socratic hint grounded in visualization state or code.
        Returns (hint_text, hints_remaining, source).
        """
        remaining = cls._get_hints_remaining(student_id, lesson_id)

        if not cls._check_rate_limit(student_id):
            return (
                "Please wait a moment before requesting another hint.",
                remaining,
                "fallback",
            )

        if remaining <= 0:
            return (
                "You've used all hints for this lesson. Try revisiting the visualization or asking your teacher.",
                0,
                "fallback",
            )

        # If not configured (missing key or disabled), return deterministic fallback hint (never 500)
        if not cls.is_configured():
            fallback_text = cls._build_deterministic_hint(
                db=db,
                student_id=student_id,
                lesson_id=lesson_id,
                hint_level=hint_level,
                code=code,
                error_info=error_info,
            )
            cls._record_hint_used(student_id, lesson_id)
            new_remaining = cls._get_hints_remaining(student_id, lesson_id)
            return fallback_text, new_remaining, "fallback"

        # Retrieve lesson details
        lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
        lesson_title = lesson.title if lesson else "Current Lesson"
        lesson_type = (
            lesson.content_type.value
            if lesson and hasattr(lesson.content_type, "value")
            else (str(lesson.content_type) if lesson else "VISUALIZATION")
        )

        # Construct contextual prompt
        prompt_parts = [
            f"Lesson: {lesson_title} (Type: {lesson_type})",
            f"Requested Hint Level: Level {hint_level}",
        ]

        if visualization_state:
            prompt_parts.append(
                f"Current Visualization Step State: {visualization_state}"
            )
        if code:
            prompt_parts.append(f"Student's Current Code:\n```\n{code}\n```")
        if error_info:
            prompt_parts.append(f"Submission / Test Error Details: {error_info}")

        user_prompt = "\n\n".join(prompt_parts)

        try:
            hint_text = cls._call_llm(SOCRATIC_HINT_SYSTEM_PROMPT, user_prompt)
            cls._record_hint_used(student_id, lesson_id)
            new_remaining = cls._get_hints_remaining(student_id, lesson_id)
            return hint_text, new_remaining, "ai"
        except Exception as e:
            logger.error("AI LLM failed in get_hint, using deterministic fallback hint: %s", e)
            fallback_text = cls._build_deterministic_hint(
                db=db,
                student_id=student_id,
                lesson_id=lesson_id,
                hint_level=hint_level,
                code=code,
                error_info=error_info,
            )
            cls._record_hint_used(student_id, lesson_id)
            new_remaining = cls._get_hints_remaining(student_id, lesson_id)
            return fallback_text, new_remaining, "fallback"

    @classmethod
    def explain_error(
        cls,
        db: Session,
        student_id: UUID,
        submission_id: UUID,
    ) -> tuple[str, str | None]:
        """Explain a submission error without providing the full solution code."""
        if not cls._check_rate_limit(student_id):
            return "Please wait a moment before requesting another explanation.", None

        submission = (
            db.query(Submission)
            .filter(Submission.id == submission_id, Submission.student_id == student_id)
            .first()
        )
        if not submission:
            return "Submission not found or unauthorized.", None

        problem = submission.problem
        problem_title = problem.title if problem else "Problem"
        problem_desc = problem.description if problem else ""

        failed_summary = (
            f"Verdict: {submission.verdict} | Passed: {submission.passed_count}/{submission.total_count} tests"
        )
        if submission.error_message:
            failed_summary += f" | Error: {submission.error_message}"
        elif submission.actual_output:
            failed_summary += f" | Output: {submission.actual_output}"

        if not cls.is_configured():
            return f"The submission resulted in {submission.verdict}. Trace your solution with sample test cases to check intermediate state.", failed_summary

        user_prompt = (
            f"Problem: {problem_title}\n"
            f"Description: {problem_desc}\n"
            f"Language: {submission.language}\n"
            f"Verdict: {submission.verdict}\n"
            f"Failed Summary: {failed_summary}\n\n"
            f"Student's Code:\n```\n{submission.code}\n```\n\n"
            "Explain the bug clearly and what caused the incorrect result."
        )

        try:
            explanation = cls._call_llm(ERROR_EXPLAINER_SYSTEM_PROMPT, user_prompt)
            return explanation, failed_summary
        except Exception as e:
            logger.error("AI LLM failed in explain_error: %s", e)
            return f"The submission resulted in {submission.verdict}. Trace your solution with sample test cases to check intermediate state.", failed_summary


    @classmethod
    def recommend_next(
        cls,
        db: Session,
        student_id: UUID,
    ) -> list[RecommendationItem]:
        """Recommend 3 targeted lessons based on weak areas, failed submissions, and syllabus progress."""
        recommendations: list[RecommendationItem] = []

        # 1. Check recent failed submissions
        failed_subs = (
            db.query(Submission)
            .filter(
                Submission.student_id == student_id,
                Submission.verdict != "AC",
            )
            .order_by(Submission.created_at.desc())
            .limit(5)
            .all()
        )

        completed_lesson_ids = {
            c.lesson_id
            for c in db.query(LessonCompletion)
            .filter(LessonCompletion.student_id == student_id)
            .all()
        }

        # Priority 1: Failed problem lessons not yet completed
        for sub in failed_subs:
            if sub.problem and sub.problem.lesson_id not in completed_lesson_ids:
                lesson = db.query(Lesson).filter(Lesson.id == sub.problem.lesson_id).first()
                if lesson:
                    module = lesson.module
                    course = module.course if module else None
                    recommendations.append(
                        RecommendationItem(
                            lesson_id=lesson.id,
                            lesson_title=lesson.title,
                            course_title=course.title if course else "DSA Course",
                            reason=f"You had trouble with {sub.verdict} on this problem — revisit and refine your logic!",
                            priority="high",
                        )
                    )
                    if len(recommendations) >= 3:
                        return recommendations

        # Priority 2: Next incomplete lesson in enrolled courses
        enrollments = (
            db.query(CourseEnrollment)
            .filter(CourseEnrollment.student_id == student_id)
            .all()
        )
        for enrollment in enrollments:
            course = enrollment.course
            if not course:
                continue
            for module in course.modules:
                for lesson in module.lessons:
                    if lesson.id not in completed_lesson_ids:
                        # Avoid duplicates
                        if not any(r.lesson_id == lesson.id for r in recommendations):
                            recommendations.append(
                                RecommendationItem(
                                    lesson_id=lesson.id,
                                    lesson_title=lesson.title,
                                    course_title=course.title,
                                    reason=f"Next recommended step in your {course.title} learning roadmap",
                                    priority="medium" if len(recommendations) > 0 else "high",
                                )
                            )
                        if len(recommendations) >= 3:
                            return recommendations

        # Priority 3: Fallback introductory lessons if catalog has unattempted lessons
        all_lessons = (
            db.query(Lesson)
            .join(CourseModule, Lesson.module_id == CourseModule.id)
            .join(Course, CourseModule.course_id == Course.id)
            .order_by(CourseModule.order_index, Lesson.order_index)
            .limit(10)
            .all()
        )
        for lesson in all_lessons:
            if lesson.id not in completed_lesson_ids and not any(r.lesson_id == lesson.id for r in recommendations):
                course = lesson.module.course if lesson.module else None
                recommendations.append(
                    RecommendationItem(
                        lesson_id=lesson.id,
                        lesson_title=lesson.title,
                        course_title=course.title if course else "DSA Course",
                        reason="Explore this fundamental algorithm to strengthen your core concepts",
                        priority="low",
                    )
                )
            if len(recommendations) >= 3:
                break

        return recommendations
