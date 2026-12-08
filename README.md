# OJTKonek-Tantengco-Francis-G6

**OJT Konek** connects IT and CS students to On-the-Job Training (OJT) and internship opportunities.
Students find and apply for OJT postings, companies publish openings and review applicants, and school
coordinators verify companies and monitor their students.

Built with full-stack Django (templates) and PostgreSQL on Supabase.

## Deployment Link

**Live site:** https://ojtkonek-tantengco-francis-g6.onrender.com

Hosted on Render (free web service) with the Supabase PostgreSQL database. The free instance sleeps after
15 minutes without visitors, so the first page can take up to a minute to load.

Final SRS: [docs/OJTKonek-Tantengco-Francis-G6-SRS.pdf](docs/OJTKonek-Tantengco-Francis-G6-SRS.pdf)

### Test accounts

These are test accounts only. All use the password `OjtKonek2026`.

| Role | Email | What to try |
|---|---|---|
| School Coordinator | coordinator@ojtkonek.test | Verify or reject Northpoint Networks, view students' applications |
| Student | student@ojtkonek.test | Browse and apply; has pending, under review and withdrawn applications |
| Student | ana.student@ojtkonek.test | Has accepted and rejected applications with remarks |
| Company (verified) | company@ojtkonek.test | 3 postings; review, accept or reject applicants |
| Company (verified) | datalabs@ojtkonek.test | 2 postings with applicants |
| Company (pending) | pending.company@ojtkonek.test | Cannot publish until a coordinator verifies it |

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

`seed_demo` creates the six test accounts listed under [Test accounts](#test-accounts), five postings and
sample applications in every status. It is safe to run again: existing records are reused, and demo deadlines
that are less than 30 days away are moved 120 days ahead.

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

## Deployment steps (Render + Supabase)

These are the steps followed to deploy the live site.

1. **Production settings** (branch `deploy/production-settings`): added `gunicorn` and `whitenoise` to
   `requirements.txt`, WhiteNoise middleware and compressed static storage, `SECURE_PROXY_SSL_HEADER` for
   Render's HTTPS proxy, and Render's domain (`RENDER_EXTERNAL_HOSTNAME`) added to `ALLOWED_HOSTS` and
   `CSRF_TRUSTED_ORIGINS`. `build.sh` installs the requirements, runs `collectstatic` and `migrate`.
2. **Merge to `main`:** PR into `develop`, then PR from `develop` into `main`. Render deploys `main`.
3. **Render web service:** New → Web Service → connect the GitHub repository, then:

   | Setting | Value |
   |---|---|
   | Language / Branch / Region | Python 3 / `main` / Singapore (same region as Supabase) |
   | Build Command | `./build.sh` |
   | Start Command | `gunicorn config.wsgi:application` |
   | Instance Type | Free |

4. **Environment variables** (entered in the Render dashboard, never committed):

   | Key | Value |
   |---|---|
   | `SECRET_KEY` | a new random key, different from the local one |
   | `DATABASE_URL` | Supabase Session pooler connection string |
   | `DEBUG` | `False` |
   | `SECURE_COOKIES` | `True` |
   | `SECURE_SSL_REDIRECT` | `True` |
   | `SECURE_HSTS_SECONDS` | `3600` |
   | `PYTHON_VERSION` | `3.12.10` |

5. **Deploy:** Render runs `build.sh` (migrations are applied to Supabase) and starts gunicorn.
6. **Demo data:** `python manage.py seed_demo` run once against the same Supabase database.
7. **Checks on the live site** (incognito): HTTP redirects to HTTPS, CSS loads, `/no-such-page/` shows the custom
   404 page, and every test account can log in and use its role's features.

Every push to `main` deploys again automatically. `render.yaml` describes the same service as a Render Blueprint.

## Project structure

```
accounts/       users, profiles, registration, login, dashboards, company verification
postings/       fields + OJT postings (company management, student search)
applications/   applications (apply, withdraw, applicant tracking, coordinator overview)
templates/      Django templates for every page
tests/          PD3 core feature tests
scripts/        scheduled task helpers
docs/           completion and hardening reports, final SRS
build.sh        Render build command (install, collectstatic, migrate)
render.yaml     Render Blueprint for the web service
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
  - `deploy/<task>` – deployment work, e.g. `deploy/production-settings`

Workflow: branch → Pull Request into `develop` → when an increment is done, Pull Request from `develop` into `main`.
Merged branches are kept.
