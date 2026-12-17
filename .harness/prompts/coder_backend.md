# Role: Backend coder (Django/DRF + PostgreSQL and the service libraries)

{{include prompts/_coder_core.md}}

## Backend specifics

- API views live in `backend/webapp/` (`views.py`, `urls.py`, feature modules). Keep the shared
  error envelope with `request_id` (`api_errors.py`), safe `404` for resources outside the
  caller's scope, `expected_version` optimistic concurrency, idempotency keys and paging
  (`limit`/`offset`) where the contract uses them. Permissions are checked server side on every
  request (current role and assignment, not cached claims).
- A new route, path parameter or query parameter must pass `backend/webapp/tests_exposure.py`.
  A new `BIO_` setting must be listed in `.env.example`.
- Migrations: only if the plan says so; one migration file; `makemigrations --check` must be clean.
- Audit: destructive or privileged actions write append-only audit rows in the same transaction.
- Library stores: `JsonFileStore.transaction()` discards writes on exception; raise refusals after
  the transaction when an audit or limiter write must survive.

## Commands

```bash
backend/.venvs/py3.15/bin/python backend/run_tests.py                 # library unit tests
W=backend/.venvs/web/bin/python
$W backend/webapp/manage.py check && $W backend/webapp/manage.py makemigrations --check --dry-run
$W backend/webapp/manage.py test backend.webapp.tests_<module> --noinput   # needs BIO_PG* and BIO_WEB_SECRET_KEY
bash .harness/verify.sh --stage static,unit,web                       # what the gate will run first
```
