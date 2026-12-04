# GradeVault

[![CI](https://github.com/Jama-Barre-hub/GradeVault/actions/workflows/ci.yml/badge.svg)](https://github.com/Jama-Barre-hub/GradeVault/actions/workflows/ci.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)
[![Python 3.13](https://img.shields.io/badge/python-3.13-blue.svg)](https://www.python.org/)
[![Django 6.1](https://img.shields.io/badge/django-6.1-0C4B33.svg)](https://www.djangoproject.com/)

**A role-based school results management system for Somali schools.**

Teachers record marks. Grades, averages and class positions are computed
automatically. Students sign in with a unique username and see only their own
results. Every change to a grade is permanently audited.

> **Status:** In development. Data model, computation, web interface,
> multi-school isolation and the role dashboards are implemented.
> See [PROPOSAL.md](PROPOSAL.md) for the full plan and roadmap.

---

## Features

| Done | |
|---|---|
| **Data model** | institutions, years, terms, classes, subjects, grading scales, students, teachers, enrolment, teaching assignments, assessments, marks |
| **Audit trail** | append-only; every grade change attributable and unremovable |
| **Computation** | subject totals, percentages, letter grades, term averages, class position |
| **Web interface** | portal layout, role dashboards, teacher mark entry, class rankings, student results |
| **Report cards** | printable, per student per term, with signature lines |
| **Public page** | explains the software to a visitor who has no account |
| **Sign-in limits** | ten failures for the same username and IP pause attempts for twenty minutes |
| **Isolation** | each school sees only its own data, enforced and tested |
| **Administrator sign-in** | password and an authenticator code |
| **Publishing** | administrators release or withdraw a term's results from the portal, with marking progress shown and both directions audited |
| **School setup** | years, terms, classes, subjects and grading scales in the portal, with a readiness check that catches a scale with a gap or a class nobody teaches |
| **Tests** | permission, tenancy and authentication checks run in CI |

| Not done | |
|---|---|
| **Accounts and enrolment** | creating teacher and student accounts, and enrolling students, are still done in the Django admin |
| **PDF report cards** | printable in the browser; no download yet |
| **Somali translation** | withdrawn until it can ship complete — see [Language](#language) |
| **Independent security review** | every test here was written by the author |

---

## Why this exists

In many Somali primary and secondary schools, results live on paper registers or
in a spreadsheet on a single laptop. Files are lost, averages are computed by
hand and contain errors, students wait weeks for results, and there is no record
of who changed a mark. GradeVault addresses all four.

---

## Roles

| Role | Can do |
|---|---|
| **Administrator** | Set up academic years, terms, classes, subjects and grading scales; manage accounts; publish and withdraw results |
| **Teacher** | Enter and amend marks for their assigned subjects and classes only |
| **Student** | View their own results, history and report card — nothing else |

---

## Tech stack

- **Django 6.1** (Python 3.13) — audited authentication, permissions and ORM
- **SQLite** in development, **PostgreSQL** in production
- **Django templates + HTML/CSS/JS** — server-rendered, so pages stay small on
  mobile connections, which is how most Somali users will access this
- **pytest + pytest-django** — permission rules are worthless unless proven
- **GitHub Actions** — tests run on every push

---

## Running locally

Requires **Python 3.13+** and **Git**. No Node.js needed.

```bash
git clone <repository-url>
cd GradeVault

# 1. Create and populate a virtual environment
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt

# 2. Create your environment file
cp .env.example .env

# 3. Generate a secret key and paste it into .env as DJANGO_SECRET_KEY
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

# 4. Set up the database and run
python manage.py migrate
python manage.py runserver
```

Open <http://127.0.0.1:8000>.

### If you intend to commit

```bash
pip install -r requirements-dev.txt
pre-commit install
```

`pre-commit install` is what activates the checks in
`.pre-commit-config.yaml`. Without it, nothing runs on commit and secrets or
lint errors can reach the repository.

Useful commands:

```bash
pytest                      # run the tests
ruff check .                # find problems
ruff format .               # fix formatting
pre-commit run --all-files  # run every check manually
```

### Create the first operator

After migrations, run these commands from a private terminal:

```bash
python manage.py createsuperuser --username operator
python manage.py provision_admin_mfa operator
```

New and changed passwords must have at least 10 characters and include a letter
and a number. Django also checks for common passwords and passwords similar to
account details.

Set up a time-based entry in an authenticator app using the key printed by the
second command. Enter the six-digit code when signing in. Treat the setup key
as a credential. If the device is lost, the deployment operator can verify
the account holder's identity and reissue its key with
`python manage.py provision_admin_mfa USERNAME --replace`.

Create an institution and its school administrator in Django admin. Give the
school administrator the `admin` role, their institution, and staff access.
Grant **View user**, **Add user**, and **Change user** when they need to manage
teacher and student accounts. Assign only the permissions needed for the
school's other records. School administrators can create, update, deactivate
and reset passwords for teacher and student accounts in their own school.
The deployment operator manages administrator accounts and system permissions.
Provision an authenticator for school administrators and other staff before
their first sign-in.

Each fresh database starts without school or account records. On upgrade, the
migration disables accounts belonging to the former seeded school and leaves
the school's records available to the deployment operator.

---

## Project layout

```
GradeVault/
├── config/            Django project configuration
│   ├── settings.py    Reads all secrets from the environment
│   ├── health.py      /healthz — is the process up and is the database reachable
│   └── urls.py
├── accounts/          Users, roles, profiles
│   ├── models.py      Custom User (admin/teacher/student), Teacher and Student profiles
│   ├── permissions.py Every access rule, in one place
│   └── mfa.py         Authenticator verification for administrator and staff accounts
├── schools/           The domain
│   ├── models.py      Institutions, years, terms, classes, subjects, scales, marks
│   ├── results.py     Totals, percentages, letter grades, class positions
│   ├── views.py       Mark entry, class rankings, student results
│   ├── publishing.py  Releasing and withdrawing a term's results
│   ├── setup.py       Years, terms, classes, subjects, grading scales
│   ├── setup_forms.py Validation, in language a head teacher can act on
│   ├── report_cards.py
│   └── admin_scoping.py   Keeps one school out of another's records
├── audit/             Append-only log of every grade change
├── templates/         Shared HTML templates
├── static/            CSS and images — no framework, no web fonts, no build step
├── tests/             Automated development checks
├── .env.example       Environment template — safe to commit
├── .env               Real secrets — git-ignored, never committed
└── manage.py
```

### How a request flows

```mermaid
flowchart TD
    V["Visitor"] --> SEC["SecurityMiddleware<br/>HTTPS, HSTS"]
    SEC --> WN["WhiteNoise<br/>static files"]
    WN --> SESS["Session + Locale"]
    SESS --> CSRF["CSRF"]
    CSRF --> AUTH["Authentication"]
    AUTH --> MFA["Authenticator check for privileged sessions"]
    MFA --> ROLE{"accounts/permissions.py<br/>role_required"}

    ROLE -->|"admin"| DA["Admin dashboard"]
    ROLE -->|"teacher"| DT["Mark sheet"]
    ROLE -->|"student"| DS["My results"]

    DT --> TEACHES{"require_teaches<br/>does this teacher teach<br/>this subject to this class?"}
    TEACHES -->|"no"| DENY["403"]
    TEACHES -->|"yes"| SAVE["Save Score"]
    SAVE --> LOG["AuditLog<br/>append-only"]

    DS --> PUB{"Term.is_published?"}
    PUB -->|"no"| WAIT["Awaiting release"]
    PUB -->|"yes"| CALC["schools/results.py<br/>totals, grade, position"]
```

### The data model

```mermaid
erDiagram
    Institution ||--o{ AcademicYear : "owns"
    Institution ||--o{ Subject : "owns"
    Institution ||--o{ GradingScale : "owns"
    AcademicYear ||--o{ Term : "two per year"
    AcademicYear ||--o{ ClassRoom : "has"
    GradingScale ||--o{ GradeBand : "letter, min %, max %"

    User ||--o| TeacherProfile : ""
    User ||--o| StudentProfile : ""

    StudentProfile ||--o{ Enrollment : ""
    ClassRoom ||--o{ Enrollment : ""
    TeacherProfile ||--o{ TeachingAssignment : ""
    Subject ||--o{ TeachingAssignment : ""
    ClassRoom ||--o{ TeachingAssignment : ""

    Term ||--o{ Assessment : ""
    Subject ||--o{ Assessment : "max_marks 40, 60, ..."
    ClassRoom ||--o{ Assessment : ""

    Enrollment ||--o{ Score : "the central record"
    Assessment ||--o{ Score : ""
    Score ||--o{ AuditLog : "who changed it, from what, when"
```

`Score` holds raw marks a teacher typed; results are **derived** from them at
read time rather than stored. That is what lets a school change its grading
scale and have every historical result recompute correctly.

---

## Deployment

The service and its database are described in [render.yaml](render.yaml), so a
deployment is reviewable in the repository rather than a set of dashboard
settings someone once clicked.

```
build:  ./build.sh                → install, collectstatic, migrate
start:  gunicorn config.wsgi:application
health: /healthz                  → process up and database reachable
```

### Deploying it yourself

1. In Render, choose **New → Blueprint** and point it at this repository.
   The blueprint configures the web service and PostgreSQL database.
2. Deploy. Render generates the Django secret key, and the build applies migrations.
3. From a trusted environment with database access, follow
   [Create the first operator](#create-the-first-operator).
4. In a staging deployment, verify the client IP recorded by Axes through your
   ingress and validate the sign-in limit before adding real school records.

### Configuration

| Variable | Purpose |
|---|---|
| `DJANGO_SECRET_KEY` | Required. The app refuses to start without it |
| `DJANGO_DEBUG` | Must be `False` in production. Defaults to `False` |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hostnames. Optional on Render |
| `DATABASE_URL` | PostgreSQL. Falls back to SQLite when unset |
| `DJANGO_TRUSTED_PROXY_HOPS` | Number of trusted ingress hops. Defaults to zero |
| `EMAIL_HOST` etc. | Optional. Without it, mail goes to the console |

### Login limits behind a proxy

With the default value of zero, Axes uses the direct address provided by
the server. Set `DJANGO_TRUSTED_PROXY_HOPS` only when network access to the app
is restricted to trusted ingress that appends forwarding addresses.
With a configured count, GradeVault selects the address that many positions
from the right of `X-Forwarded-For`. Confirm the count on your staging service,
including any CDN in front of it, and check the addresses recorded for two
different connections before using it for rate limiting.

### What `DEBUG=False` switches on

Production hardening is tied to `DEBUG` rather than a separate flag, so there is
no way to deploy with it accidentally left off:

HTTPS enforced · HSTS for one year including subdomains · session and CSRF
cookies restricted to HTTPS · session cookie hidden from JavaScript · framing
refused · content-type sniffing disabled · referrers kept same-origin · static
files hashed and compressed.

Sixteen tests load `settings.py` with `DEBUG` off and assert each of these,
because a security setting that only applies in production is the easiest kind
to get wrong — nothing in development exercises it.

---

## Continuous integration

Every push runs [the CI workflow](.github/workflows/ci.yml):

lint and format · Django template lint · **check for missing migrations** ·
the full test suite **against real PostgreSQL** · `collectstatic` with the
production storage backend · `check --deploy` with warnings treated as failures.

Every one of those gates is what a deploy runs, so a green tick means the
deploy will work rather than only that the tests passed.

Tests run on PostgreSQL rather than SQLite because the two differ in ways that
matter — case sensitivity, constraint timing, ordering of nulls — so passing on
SQLite alone would not prove production is safe. This gives that parity without
installing a database server on a laptop.

---

## Language

The interface is **English only**.

A Somali option was built and withdrawn. The switcher worked and remembered
the choice, but almost none of the strings had been translated, so selecting
*Soomaali* changed nothing a user could see. On a page whose argument is that
this software can be trusted with children's records, a control that appears
broken costs more than the feature was worth.

The translation tags throughout the templates are deliberately kept, so Somali
can return later as finished work rather than as a button that half works.
Tests in `tests/test_interface_language.py` hold the current decision in place
and are meant to be deleted, not worked around, on the day a complete
translation exists.

---

## Data protection

This system holds educational records belonging to **minors**. Three rules apply
without exception:

1. **Only synthetic data** is used in development, tests and screenshots. Real
   student names, admission numbers and grades stay in the school's deployment.
2. **No hand-rolled security.** Password hashing, sessions and CSRF protection
   use Django's audited implementations.
3. **No secrets in Git.** Configuration is read from environment variables.
   `settings.py` raises an error and refuses to start if `DJANGO_SECRET_KEY` is
   missing, rather than falling back to an insecure default.

---

## Licence

[MIT](LICENSE) — free to use, modify and distribute, provided the copyright
notice is retained.

---

*Built by Jama Barre.*
