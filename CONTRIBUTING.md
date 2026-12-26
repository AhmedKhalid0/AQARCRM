# Contributing to AQAR CRM

Thank you for your interest in contributing to **AQAR CRM**! Whether you are fixing a bug, hardening security, improving Arabic/English localization, adding tests, or building new real estate CRM modules, your contributions are warmly welcome.

---

## Code of Conduct

By participating in this project, you agree to abide by our [Code of Conduct](CODE_OF_CONDUCT.md). Please keep all discussions constructive, respectful, and inclusive.

---

## Getting Started (Local Development Setup)

### Prerequisites

- **Python 3.12+**
- **Git**
- **Redis 7+** (optional locally for WebSockets & Celery; required for async task testing)
- System libraries for WeasyPrint PDF generation (Linux/macOS): `libcairo2`, `libpango-1.0-0`, `libpangocairo-1.0-0`, `libgdk-pixbuf2.0-0`, `gettext`.

### 1. Fork & Clone

```bash
git clone https://github.com/<your-username>/AQARCRM.git
cd AQARCRM
git remote add upstream https://github.com/AhmedKhalid0/AQARCRM.git
```

### 2. Create a Virtual Environment & Install Dependencies

```bash
python -m venv venv

# Windows (PowerShell)
.\venv\Scripts\Activate.ps1

# Linux / macOS
source venv/bin/activate

pip install --upgrade pip
pip install -r requirements/base.txt
pip install -r requirements/testing.txt
```

### 3. Configure Environment & Database

```bash
cp .env.example .env
python manage.py migrate
python manage.py seed_data
python manage.py seed_default_plans
python manage.py runserver
```

---

## Branching & Workflow

1. Sync your local `main` branch with `upstream/main`:
   ```bash
   git fetch upstream
   git checkout main
   git merge upstream/main
   ```
2. Create a descriptive feature or fix branch:
   ```bash
   git checkout -b feat/your-feature-name
   # or
   git checkout -b fix/short-bug-description
   ```
3. Use clear, conventional commit messages:
   - `feat(payments): add PDF payment receipt export`
   - `fix(client_portal): enforce OTP lockout after failed attempts`
   - `docs(readme): clarify Docker deployment environment variables`
   - `test(brokers): cover split commission calculation edge cases`

---

## Code Quality & Verification Standards

Before opening a Pull Request, **every check below must pass locally** (matching our GitHub Actions CI pipeline in `.github/workflows/ci.yml`):

```bash
# 1. Django system checks
python manage.py check

# 2. Ensure no missing/uncommitted model migrations exist
python manage.py makemigrations --check --dry-run

# 3. Run the full automated test suite
pytest apps/ --nomigrations --cov=apps
```

### Engineering Guidelines

- **Multi-Tenant Safety**: Never assume a single shared database or leak records across tenant boundaries, broker companies, or client portal sessions.
- **Security by Default**:
  - Never commit secrets, `.env` files, database dumps, backups, or API keys.
  - Validate user permissions explicitly on every Django view, HTMX endpoint, and DRF ViewSet.
  - Protect external webhooks with cryptographic signature verification and avoid raw unparameterized SQL.
- **Tests Are Mandatory**:
  - Bug fixes must include a regression test reproducing the issue.
  - New features and API endpoints must include unit/integration tests covering both authorized and unauthorized roles.
- **Bilingual & RTL Awareness**: Keep UI templates clean in RTL Arabic (Bootstrap 5 RTL / Cairo typography) and ensure new API fields are documented cleanly for `drf-spectacular`.
- **Keep PRs Focused**: One cohesive feature or bug fix per Pull Request makes code review faster and safer.

---

## Pull Request Checklist

Before submitting your PR, please verify:

- [ ] `python manage.py check` passes with zero errors.
- [ ] `python manage.py makemigrations --check --dry-run` reports no pending migrations.
- [ ] `pytest apps/ tests/ --nomigrations` passes 100% (including new tests for your changes).
- [ ] No sensitive files, local backups, debug scripts, or personal domains/credentials are included.
- [ ] Documentation (`README.md`, `README.ar.md`, `docs/`) is updated if behavior, env vars, or APIs changed.
- [ ] You understand that contributions are licensed under the **Apache License 2.0 (`Apache-2.0`)** with mandatory attribution notices (see [LICENSE](LICENSE) and [NOTICE](NOTICE)).

---

## Reporting Bugs & Requesting Features

- **Found a bug?** Open a [Bug Report](https://github.com/AhmedKhalid0/AQARCRM/issues/new?template=bug_report.yml).
- **Have an idea?** Open a [Feature Request](https://github.com/AhmedKhalid0/AQARCRM/issues/new?template=feature_request.yml).
- **Found a security vulnerability?** Do **not** open a public issue — follow [SECURITY.md](SECURITY.md).
