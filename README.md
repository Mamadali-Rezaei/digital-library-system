# digital-library-system
This is a university group project.

## Application

The Django REST API and admin live in `backend/`. The [Persian React SPA](frontend/README.md) includes authentication, a catalog at `/catalog` and a restricted upload form at `/resources/new`.

## Book API

- `GET /api/resources/?page=1` returns `count`, `next`, `previous`, `results` (8 books per page, newest ID first). Only published, non-deleted books appear. Guests see PUBLIC; signed-in readers also see REGISTERED. LIBRARIAN and SYSTEM_ADMIN see all published policies. Without an entitlement service, SUBSCRIPTION and CONFIDENTIAL are hidden from ordinary readers. No file downloads are exposed. Metadata includes author, category, keyword and publisher name arrays, current file format and the latest published edition's optional fields. `GET /api/resources/<id>/cover/` enforces the same visibility.
- `POST /api/resources/` requires a bearer token with LIBRARIAN or SYSTEM_ADMIN. Send multipart `title`, `author` (name), `category` (root name), `language` (e.g. fa or en), `access_policy`, `publication_status` (DRAFT, PUBLISHED or ARCHIVED) and `file` (PDF or EPUB). For SUBSCRIPTION supply `required_plan_level` 1 or 2. Optionally add `publisher`, `isbn`, `keywords` (comma-separated), `description`, `edition_number`, `printing_number`, `cover_image` (JPEG, PNG or WebP) and `publication_year` paired with `calendar_type` (JALALI for شمسی or GREGORIAN). Omit unknown values. Returns 201 with id and title, 400 for invalid input, 401 for missing credentials, 403 for wrong role and 409 for duplicate SHA-256, including renamed copies.
- Use a private, persistent `MEDIA_ROOT` (default `backend/media`); do not serve it directly. File checks inspect signatures and EPUB structure, not full document safety. No project-specific byte limit is configured; set request limits at the production gateway. Search is intentionally disabled.

## Local development

1. Use a fresh PostgreSQL database (tested with PostgreSQL 17). In `backend/`, create and activate a Python 3.14 virtual environment and run `python -m pip install -r requirements.txt`.
2. Set `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` and a long random `SECRET_KEY` in the process environment or an untracked `backend/.env` using `backend/env.example` as a template. Never overwrite an existing configuration. Use a separate database role with test database creation privileges when running Django tests.
3. On the new database, run `python manage.py migrate`, then `python manage.py seed_roles`. Registration requires `NORMAL_USER`. The seed command also updates existing role definitions, so review before running against populated databases.
4. Run `python manage.py runserver 127.0.0.1:8000`. In another terminal, use Node 22.12+ and pnpm 12.15.0 in `frontend/`: `pnpm install --frozen-lockfile`, then `pnpm dev`. Open http://127.0.0.1:5173. Vite forwards `/api/` to Django. No Redis or task worker is required.

## Verification

- Backend: `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python manage.py test`.
- Frontend: `pnpm test`, `pnpm lint`, `pnpm typecheck`, `pnpm build`.
- With both services running on a disposable database, register a fresh user, log in with email, reload to check the displayed name, log out, then sign in by username. Check the browser network panel for registration 201, login 200 and logout 200. Do not copy tokens into logs.

Development settings use debug mode and process-local caching for login protection and access-token revocation. They are not production settings. Production needs a shared cache, secure Django settings and a same-origin reverse proxy for `/api/` alongside the SPA history fallback.
