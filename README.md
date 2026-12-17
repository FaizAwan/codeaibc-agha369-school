# CloudiSchool — Multi-tenant School Management SaaS (Django + PostgreSQL)

Runs a school: students, classes, attendance, fees, exams and results, plus library,
transport, hostel, payroll, expenses, certificates, events, notices, users/roles,
branches, settings, notifications, audit log, contact messages — and the SaaS layer
(tenants, plans at PKR 6,000/month, subscriptions, subscription payments).

## What is where

- `sms/` — Django project (settings, urls, wsgi)
- `school/models/` — all 33 modules split into core (SaaS/tenant), people, academics, finance, ops
- `school/api.py` — one registry that builds a JSON CRUD ViewSet per module:
  list with `?search=`, `?sort=`, any field filter and pagination, plus detail,
  create, update, delete; `POST /api/<module>/<id>/cancel/` and `/reverse/`
  (with required `reason`) for financial records; `POST /api/fee-challans/<id>/pay/`
- `school/views.py` — login, me, attendance % report, fee totals report, result cards
- `school/permissions.py` — role permission matrix per module
- `school/audit.py` — automatic audit log on every write; audit-logs endpoint is read-only
- `school/tests.py` — fee totals, attendance %, marks, tenant isolation, no-hard-delete
- `index.html` + `js/` + `css/` — static SPA front end. It calls the API with fetch
  when a backend is present; in the static preview it uses demo data in localStorage.

## Integrity rules (enforced + tested)

- `net = gross - discount` on challans is a database CHECK constraint.
- Payments cannot exceed the challan net; reversing a payment rolls back the challan.
- Marks cannot exceed the subject maximum (validated on save).
- One attendance row per student per date (unique constraint).
- Fee challans, fee payments, expenses, payroll, subscriptions, subscription payments
  and the audit log have **no hard delete** — cancel/reverse with who, when and why.

## Multi-tenancy

Every tenant-scoped model carries a `tenant` FK (indexed). Every queryset is filtered
by the logged-in user's tenant in `TenantScopedViewSet.get_queryset`, so a tenant can
never read or write another tenant's data. Super admin (platform) can see all tenants.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=postgres://user:pass@localhost:5432/sms
export SECRET_KEY=change-me
python manage.py makemigrations school   # generates the migrations
python manage.py migrate
python manage.py seed_demo              # demo tenant + users
python manage.py runserver
```

Logins: `admin`, `teacher`, `student`, `parent` — password `pass1234`.

Migrations are generated with `makemigrations` rather than committed by hand:
33 modules of hand-written migration files are error-prone, and the command above
produces them deterministically from the models.

## Tests

```bash
python manage.py test school
```

## Publish

The CodeAIBC preview serves the static `index.html` (demo mode with localStorage).
Press Publish for the Django app: it runs with its own PostgreSQL via `DATABASE_URL`
and `SECRET_KEY` from the environment. Run `makemigrations` + `migrate` + `seed_demo`
in the deployed environment (or wire them into a release script) before first use.