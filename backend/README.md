# AlgoVerse Backend

FastAPI backend service powering the AlgoVerse learning platform, educator studio, code execution, and admin operations.

## Running Tests Locally

Automated tests require a local PostgreSQL test database. The test guard automatically intercepts all test executions and aborts if `TEST_DATABASE_URL` is missing or if it points to a remote Supabase instance (unless `ALLOW_TEST_ON_REMOTE=1` is explicitly configured).

### 1. Start Local PostgreSQL Test Database (Docker)
```powershell
docker run -d --name algoverse-testdb -e POSTGRES_PASSWORD=postgres -p 5433:5432 postgres:16
```

### 2. Set TEST_DATABASE_URL in PowerShell
```powershell
$env:TEST_DATABASE_URL="postgresql+psycopg://postgres:postgres@localhost:5433/postgres"
```

### 3. Run the Test Suite
Run the full backend test suite:
```powershell
cd backend
python -m unittest discover tests
```

Run a specific test module:
```powershell
cd backend
python -m unittest tests/test_test_db_guard.py
```

## Future Work / Roadmap

### TODO: University Administrator Role
A scoped administrative role (`UNIVERSITY_ADMIN`) is planned for institution-level delegation:
- **Permissions**:
  - Review and approve faculty applications specifically for their associated institution/college.
  - Manage departments, majors, and academic structures within their institution.
  - Access institution-level engagement and student learning analytics.
- **Boundaries**:
  - Scoped strictly to the administrator's designated institution.
  - Cannot access platform-wide system settings, global trust & safety reports, or audit logs of other institutions.


