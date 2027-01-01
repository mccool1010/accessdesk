# AccessDesk

Open-source, self-hosted access visibility and governance tool for small teams, built in Django.

> **Status:** early development, not ready for production use yet. The GitHub connector works against real GitHub organizations. The Google Workspace connector is built and tested with sample data; a live test is still pending.

## Why

Employees connect apps and AI tools to their work Google or GitHub accounts every day. Each one gets some level of access, such as reading email, files, or code, and in most small teams nobody keeps track of who connected what or what it can see. When someone leaves, their access and the apps they connected often stay behind.

AccessDesk gives a small team one place to see every connected app, what it can access, and who owns it, and to remove access quickly when it's no longer needed.

## Features

Working now:
- **GitHub scanner:** lists every app installed on a GitHub organization and what it can access
- **Google Workspace scanner:** lists every person and the apps each one has allowed into their account (sample data for now)
- **Risk labels:** high, medium or low, e.g. an app that can read all company email is high
- **Owners:** Google apps are linked to the person who allowed them; GitHub apps without a known owner are flagged for review
- **Offboarding check:** suspended people whose apps still have access are flagged
- **Revoke:** GitHub apps link to their GitHub settings page; the next scan confirms the removal
- **Audit log:** a hash-chained record of scans, removals and admin actions

Planned:
- One-click revoke for Google apps
- One-click offboarding for departing employees
- Access reviews: approve, modify, or revoke access on a schedule

## Security approach

AccessDesk handles sensitive access data, so security is built in from the start, guided by OWASP ASVS Level 2.

Already in place:
- Secrets are loaded from environment variables and never committed (`.env` is git-ignored)
- A [gitleaks](https://github.com/gitleaks/gitleaks) pre-commit hook blocks commits that contain secrets
- `DEBUG` is off unless explicitly turned on
- All pages and API endpoints require login by default
- CSRF protection on all forms
- The Docker container runs as a non-root user, and secrets are passed in at runtime, not built into the image
- Each company only sees its own data, with tests that try to break this
- Only superusers can add organizations
- The audit log is hash-chained, so edited or deleted entries are detected
- Security headers: Content Security Policy, no framing, and HTTPS with HSTS and secure cookies in production
- CI runs the tests, Bandit and pip-audit on every push

Planned:
- Encrypted storage of connection tokens
- Multi-factor authentication and login rate limiting
- An external penetration test before the first release

## Known limitations

- The Google Workspace connector has only been tested with sample data.
- GitHub apps can't be removed from AccessDesk directly; it links to GitHub's settings page and the next scan confirms the removal.
- One GitHub organization per installation (set in `.env`).
- Adding people after setup is done in the Django admin site.
- No multi-factor authentication yet.
- SQLite is fine for one small team; use PostgreSQL for bigger installs.
- Times are shown in UTC.

## Running locally

You need [Docker](https://docs.docker.com/get-docker/) installed.

1. Clone the repository:
   ```
   git clone https://github.com/mccool1010/accessdesk.git
   cd accessdesk
   ```
2. Create your settings file from the template:
   ```
   cp .env.example .env
   ```
   Then edit `.env`: set `SECRET_KEY` to a long random value and, for local development, `DEBUG=True`. You can generate a key with:
   ```
   python -c "import secrets; print(secrets.token_urlsafe(50))"
   ```
3. Build and start the app:
   ```
   docker compose up --build
   ```
4. In a second terminal, create the database tables, then run the one-time setup. It creates your company and the first admin account, and asks for a password:
   ```
   docker compose exec web python manage.py migrate
   docker compose exec web python manage.py setup_accessdesk "Your Company" yourname you@yourcompany.com
   ```
   Setup only runs once. Add more people later from the admin site.
5. Open http://localhost:8000/hello/ in your browser. The admin site is at http://localhost:8000/admin/.

## Running in production

The production setup uses gunicorn, a read-only container, and keeps the database in a Docker volume.

1. In `.env`, set at least:
   ```
   SECRET_KEY=<long random value>
   DEBUG=False
   ALLOWED_HOSTS=accessdesk.yourcompany.com
   CSRF_TRUSTED_ORIGINS=https://accessdesk.yourcompany.com
   HTTPS=True
   ```
   `HTTPS=True` expects a reverse proxy (for example Caddy or nginx) in front of AccessDesk that handles the certificate and sets `X-Forwarded-Proto`.
2. Start it and create the database tables:
   ```
   docker compose -f docker-compose.prod.yml up -d --build
   docker compose -f docker-compose.prod.yml exec web python manage.py migrate
   docker compose -f docker-compose.prod.yml exec web python manage.py setup_accessdesk "Your Company" yourname you@yourcompany.com
   ```

## Scanning

```
python manage.py scan_github <organization> <your username>
python manage.py scan_google <organization> <your username> --fake-data demo/google_fake.json
```

`scan_github` needs `GITHUB_TOKEN` and `GITHUB_ORG` in `.env`. Use a fine-grained token with read-only organization access.

## Running tests

```
docker compose exec web python manage.py test
```

## Tech stack

Python 3.13, Django 6.1, Django REST Framework, SQLite, gunicorn, WhiteNoise, Docker, GitHub Actions.

## License

Not chosen yet.
