# Lizzie's Tech Digital Academy

A Django-powered digital skills academy website with public course pages, course enquiries, student registration, authenticated dashboards, course materials, announcements, and Django administration.

## Requirements

- Windows, macOS, or Linux
- Python 3.12+
- Django 6.1+
- PostgreSQL is recommended for production

## Local setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000/`.

## Environment

Configure these variables in `.env`:

- `DJANGO_SECRET_KEY`: unique random secret
- `DJANGO_DEBUG`: `True` locally, `False` in production
- `DJANGO_ALLOWED_HOSTS`: comma-separated hostnames
- `DJANGO_SECURE_SSL_REDIRECT`, `DJANGO_SESSION_COOKIE_SECURE`, `DJANGO_CSRF_COOKIE_SECURE`
- `DJANGO_SECURE_HSTS_SECONDS`
- `DJANGO_EMAIL_BACKEND` and SMTP credentials for email delivery
- `DJANGO_DEFAULT_FROM_EMAIL`
- Password recovery is available at the sign-in page and requires working SMTP configuration.
- Login attempts are protected by database-backed django-axes lockouts; run migrations after adding or upgrading django-axes.

## Database

SQLite is used by default for local development. Production requires PostgreSQL through `DATABASE_URL`. The deployment configuration must point to a persistent database; do not use an expiring/free database for live student records.

## Tests

```powershell
python manage.py test
python manage.py check
python manage.py check --deploy
```

## Production checklist

- Set a strong secret and disable debug mode.
- Configure a PostgreSQL database and persistent media storage.
- Configure HTTPS, HSTS, secure cookies, and hostnames.
- Configure SMTP and the academy's verified contact address.
- Replace starter course content only with approved academy information.
- Collect static files during build. Run database migrations as a separate, controlled release operation after a verified backup and before application code that depends on the new schema is served. See [Production deployment](docs/production-deployment.md).
- Use a production WSGI/ASGI server and reverse proxy.

## Content rules

Do not publish invented founder qualifications, student testimonials, achievements, or guaranteed income claims. Use only supplied, verified business and media content.
