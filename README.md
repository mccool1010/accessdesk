# AccessDesk

Open-source, self-hosted access visibility and governance tool for small teams, built in Django.

> **Status:** early development. The foundations are in place; the first connector (Google Workspace / GitHub) is next.

## Why

Employees connect apps and AI tools to their work Google or GitHub accounts every day. Each one gets some level of access, such as reading email, files, or code, and in most small teams nobody keeps track of who connected what or what it can see. When someone leaves, their access and the apps they connected often stay behind.

AccessDesk gives a small team one place to see every connected app, what it can access, and who owns it, and to remove access quickly when it's no longer needed.

## Planned features

- **Scanner:** connect Google Workspace or GitHub and list every connected app and AI tool, with its access explained in plain language
- **Owners:** every app is linked to the person who connected it
- **Risk scores:** flag dangerous access, e.g. "this app can read all company email"
- **One-click offboarding:** remove a departing employee's access
- **Access reviews:** approve, modify, or revoke access on a schedule
- **Audit log:** a tamper-evident record of who did what

## Security approach

AccessDesk handles sensitive access data, so security is built in from the start, guided by OWASP ASVS Level 2.

Already in place:
- Secrets are loaded from environment variables and never committed (`.env` is git-ignored)
- A [gitleaks](https://github.com/gitleaks/gitleaks) pre-commit hook blocks commits that contain secrets
- `DEBUG` is off unless explicitly turned on
- All pages and API endpoints require login by default
- CSRF protection on all forms
- The Docker container runs as a non-root user, and secrets are passed in at runtime, not built into the image

Planned:
- Read-only access to connected services by default
- Encrypted storage of OAuth tokens
- Role-based and object-level authorization
- Multi-factor authentication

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
4. In a second terminal, create the database tables and an admin account:
   ```
   docker compose exec web python manage.py migrate
   docker compose exec web python manage.py createsuperuser
   ```
5. Open http://localhost:8000/hello/ in your browser. The admin site is at http://localhost:8000/admin/.

## Running tests

```
docker compose exec web python manage.py test
```

## Tech stack

Python 3.13, Django 6.1, Django REST Framework, SQLite (development), Docker.

## License

Not chosen yet.
