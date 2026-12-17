# AlgoVerse

An interactive Data Structures and Algorithms learning platform built around deterministic visualisation engines and sandboxed code execution in multiple languages.

AlgoVerse is not only a visualiser. It is a full teaching platform with distinct student, educator, professor and administrator roles, institution and university scoping, course and quiz delivery, mentorship, team formation and an AI assisted tutor.

## Architecture

| Layer | Technology |
|:---|:---|
| Backend | Python, FastAPI, SQLAlchemy, Alembic |
| Frontend | Flutter |
| Code execution | Judge0, run under Docker Compose |
| Authentication | JWT, with Authlib and bcrypt |
| Containerisation | Docker |

The backend is organised under `backend/app` with a versioned API surface in `app/api/v1`, persistence in `app/models` and `app/repositories`, request and response contracts in `app/schemas`, and domain logic in `app/services`.

### API modules

The versioned router composes the following modules.

| Domain | Modules |
|:---|:---|
| Identity and access | `auth`, `users`, `students`, `teachers`, `professors` |
| Institutional | `institutions`, `universities`, `educator_applications` |
| Learning content | `courses`, lessons, `problems`, `quizzes` |
| Engagement | `badges`, `mentorship`, `teams`, `notifications`, `explore` |
| Operations | `dashboard`, `admin`, `reports`, `health`, `ai` |

## Code execution engine

AlgoVerse uses Judge0 as its execution engine for Python, Java and C++. Submitted code never runs in the application process.

Start Judge0 locally:

```bash
cd backend
docker-compose -f docker-compose.judge0.yml up -d
```

Verify that it is serving:

```bash
curl http://localhost:2358/languages
```

If Docker is not running on the host, AlgoVerse falls back to an internal Python executor guarded by an abstract syntax tree allowlist. The fallback exists so that local development continues to work; Judge0 remains the intended path for untrusted submissions.

## Running the backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env

alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Interactive API documentation is served at `http://localhost:8000/docs`.

## Running the frontend

```bash
cd frontend/app
flutter pub get
flutter run
```

## Tests

```bash
cd backend
pytest -v
```

The suite spans 24 modules. Representative coverage includes:

| Area | Modules |
|:---|:---|
| Execution | `test_code_execution.py`, `test_judge0_java.py`, `test_multi_language_visualization.py` |
| Educator lifecycle | `test_educator_application_system.py`, `test_educator_verification_upgrade.py`, `test_faculty_verification_gate.py`, `test_educator_studio_e2e.py` |
| Administration | `test_admin_dashboard.py`, `test_admin_trust_and_safety.py`, `test_content_visibility.py` |
| Learning flow | `test_course_enrollment_progress.py`, `test_quiz_time_scoring.py`, `test_custom_problems.py`, `test_test_case_explanations.py` |
| Community | `test_mentorship_system.py`, `test_teams_system.py`, `test_university_network.py`, `test_profile_and_badges.py` |

A database guard (`test_test_db_guard.py`) prevents the suite from running against a non test database.

## Repository layout

```
backend/     FastAPI service, Alembic migrations, Judge0 configuration, tests
frontend/    Flutter client
database/    Schema assets
docs/        Project documentation
```

## Status

AlgoVerse was shortlisted in the Seva First Innovation Challenge. It is an active academic project and is not a production service.

## Team

Built by a team of four. Uday Mahajan designed the backend architecture and built most of the core platform, including authentication, code execution, the visualisation engine, courses, quizzes, analytics and AI hints.
