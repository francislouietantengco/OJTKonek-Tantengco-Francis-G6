# OJTKonek-Tantengco-Francis-G6

**OJT Konek** connects IT and CS students to On-the-Job Training (OJT) and internship opportunities.
Students find and apply for OJT postings, companies publish openings and review applicants, and school
coordinators verify companies and monitor their students.

Built with full-stack Django (templates) and PostgreSQL on Supabase.

## Core feature: OJT Postings & Applications

The main thing OJT Konek does is match students with OJT slots. This increment delivers that flow end to end:

1. **Company verification:** a coordinator reviews each new company and verifies or rejects it (with a reason).
   Only verified companies can publish postings.
2. **OJT postings:** a verified company creates, edits, publishes and closes postings
   (title, field, location, duration, slots, deadline).
3. **Search & apply:** a student searches open postings by keyword, field, location and duration,
   applies with a cover letter and resume link, edits the cover letter while Pending, or withdraws.
4. **Applicant tracking:** the company reviews applicants, marks them Under Review, then accepts or
   rejects them (remarks are required to reject). When all slots are filled, the posting closes automatically.
5. **Oversight:** a coordinator sees the applications of the students assigned to them.

| Role | What they can do |
|---|---|
| Student | Browse and search postings, apply, view/edit/withdraw own applications |
| Company | Create/edit/publish/close own postings, review/accept/reject applicants to own postings |
| School Coordinator | Verify or reject companies, view postings, monitor assigned students' applications |

Business rules from the SDD that are enforced include BR-09 to BR-26 (resume required, one application
per posting, max 5 active applications, valid status flow, slot limits, deadline and duration checks).
Records are never physically deleted (BR-06): postings are **closed** and applications are **withdrawn**.

## Setup

```bash
git clone https://github.com/francislouietantengco/OJTKonek-Tantengco-Francis-G6.git
cd OJTKonek-Tantengco-Francis-G6

python -m venv venv
venv\Scripts\activate            # Windows  (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt

copy .env.example .env           # macOS/Linux: cp .env.example .env
```

Edit `.env`:

- `SECRET_KEY`: generate one with
  `python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"`
  and wrap it in single quotes.
- `DATABASE_URL`: your Supabase **Session pooler** connection string (Connect → Direct → Session pooler).

Then:

```bash
python manage.py migrate
python manage.py seed_demo       # optional: demo accounts + sample postings
python manage.py createsuperuser # optional: admin account for /admin
python manage.py runserver 8001
```

Open http://127.0.0.1:8001/

### Demo accounts (`seed_demo`)

All use the password `OjtKonek2026`.

| Role | Email |
|---|---|
| School Coordinator | coordinator@ojtkonek.test |
| Student | student@ojtkonek.test |
| Company (verified) | company@ojtkonek.test |
| Company (pending) | pending.company@ojtkonek.test |

### Other commands

```bash
python manage.py create_coordinator --email ... --first-name ... --last-name ...
python manage.py close_expired_postings   # close postings past their deadline
```

Expired postings are also closed automatically by middleware on any page request (at most once every
5 minutes, `EXPIRE_CHECK_SECONDS` in `.env`). To close them even when nobody opens the site, schedule
`scripts\close_expired_postings.bat` daily with Windows Task Scheduler (the command is in the file),
or use cron on Linux/macOS.

## Running the tests

```bash
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
python manage.py test           # all 101 tests
python manage.py test tests     # only the PD3 core feature tests (tests/test_core_feature.py)
python manage.py test accounts postings applications   # app-level tests
```

Django creates a temporary `test_postgres` database on the same Supabase server and deletes it afterwards,
so your real data is never touched. `config/test_runner.py` force-drops that database even while Supabase's
connection pooler still holds a connection to it, so every run starts clean.
Tests use a fast password hasher; on Supabase the whole suite takes about 4 minutes because every query
crosses the network (about 2 seconds on a local database).

| Test file | What it covers |
|---|---|
| `tests/test_core_feature.py` | Core feature: valid input, invalid input, login required, blocked access to other users' records, business rules, delete confirmation, POST-only actions |
| `accounts/tests.py`, `accounts/test_validation.py` | Registration, login lockout, dashboards, profile, form validation |
| `accounts/test_error_pages.py` | Custom 404/500/CSRF pages, invalid IDs return 404 |
| `accounts/test_verification.py`, `accounts/test_coordinator_dropdown.py` | Company verification, coordinator list |
| `postings/tests.py`, `applications/tests.py` | Posting CRUD, search, auto-close, applications and applicant tracking |

## Security and hardening (PD3)

- Every core view requires login and checks the user's role **in the view** (`accounts/decorators.py`);
  records are always looked up together with their owner, so changing an ID in the URL returns 404.
- All POST forms use `{% csrf_token %}`; publish, close, withdraw, decide, verify, reject and logout accept POST only.
  Close posting and withdraw show a confirmation page first.
- Django ORM only, no raw SQL; templates auto-escape user input.
- `SECRET_KEY`, `DATABASE_URL` and `DEBUG` come from `.env` (`DEBUG` defaults to `False`).
  With `DEBUG=False` users see the custom pages in `templates/404.html`, `403.html`, `400.html` and `500.html`.
- Multi-step saves run in `transaction.atomic()` with row locks, and database CHECK/UNIQUE constraints back up the
  business rules.

## Project structure

```
accounts/       users, profiles, registration, login, dashboards, company verification
postings/       fields + OJT postings (company management, student search)
applications/   applications (apply, withdraw, applicant tracking, coordinator overview)
templates/      Django templates for every page
tests/          PD3 core feature tests
scripts/        scheduled task helpers
docs/           completion and hardening reports
```

## Branching strategy

- `main` – stable releases only, no direct commits
- `develop` – integration branch, created from `main`
- Work branches, created from `develop`:
  - `feature/<name>` – new features (PD1–PD2)
  - `fix/<issue>` – bug fixes, e.g. `fix/iss-01-auto-close-expired`
  - `hardening/<area>` – hardening work, e.g. `hardening/access-control`
  - `test/<area>` – tests, e.g. `test/core-feature-tests`
  - `docs/<name>` – reports and documentation

Workflow: branch → Pull Request into `develop` → when an increment is done, Pull Request from `develop` into `main`.
Merged branches are kept.
