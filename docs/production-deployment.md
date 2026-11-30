# Production deployment and release procedure

This application is not approved for production deployment until every gate in this document is satisfied.

## Deployment model

- Use a persistent managed PostgreSQL database with automated backups and a tested restore procedure. Do not store live student records in an expiring/free database.
- Use a private Cloudflare R2 bucket for uploaded media. Keep public bucket access disabled and use a bucket-scoped API token with only the object permissions the application needs.
- Configure all required environment variables in the hosting provider's secret manager. Never commit credentials or paste them into issue comments.
- Configure a verified academy contact address and SMTP credentials before enabling public contact submissions.
- Keep the current Render Free service limited to preview/testing. It is not the production data or availability tier.

## Release sequence

1. Review the exact commit and confirm the CI workflow is green.
2. Take a database backup and verify that it is restorable. Record the backup identifier.
3. Apply migrations as a separate, explicitly controlled release operation using the exact release commit and production database credentials. Do not run migrations from the build command.
4. Verify migration status with `python manage.py showmigrations` and run `python manage.py check --deploy` with the production environment configured.
5. Deploy the application code only after migrations complete successfully.
6. Verify the health endpoint, login, registration, contact persistence, admin access, course enrolment, course-material authorization, and private R2 download using non-sensitive test accounts.
7. Monitor application and database logs. If a release fails, follow the tested rollback/restore plan; do not assume reversing a schema migration is safe.

## Why migrations are not in build.sh

Builds should be repeatable and must not mutate a live database. A failed or superseded build must not apply schema changes. The current Render Free configuration does not provide a suitable pre-deploy migration gate; therefore, do not treat it as a production release target. Select a hosting plan/platform that supports a controlled pre-deploy command or an explicitly approved one-off migration job before production launch.

## Required production configuration

- `DJANGO_DEBUG=False`
- A unique `DJANGO_SECRET_KEY`
- Exact `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`
- Persistent PostgreSQL `DATABASE_URL`
- `R2_ACCOUNT_ID`, `R2_BUCKET_NAME`, `R2_ACCESS_KEY_ID`, and `R2_SECRET_ACCESS_KEY`
- SMTP settings and verified `ACADEMY_CONTACT_EMAIL`
- Correct `SITE_BASE_URL`

Do not enable HSTS preload or include-subdomains until every affected hostname is permanently HTTPS-capable. Keep R2 private; signed download URLs are bearer links and expire after five minutes.

## Explicitly outstanding

- Create and test a non-production R2 bucket.
- Confirm the chosen production database's backup retention and complete a restore drill.
- Establish a controlled migration runner and release rollback procedure.
- Verify email ownership before activating student accounts.
- Confirm database-backed rate limits for registration, contact, course enquiries, and password reset.
- Add operational monitoring and audit logging.
- Verify the academy's official domain, contact details, policies, course descriptions, and all public claims with the owner.
- Obtain an independent security review before removing Draft status or merging.


## Account security and recovery

- The sign-in endpoint uses django-axes with database-backed failed-attempt tracking. Five failed attempts for the same username AND IP combination trigger a 30-minute lockout; successful authentication resets the failure state.
- The Axes tables are created by the normal Django migration process. Include the Axes migrations in the same reviewed release migration step before deploying code that enables the middleware.
- Password recovery uses Django's built-in password-reset flow. Reset links are single-use and expire after one hour. Configure and verify SMTP (DJANGO_EMAIL_HOST, DJANGO_EMAIL_PORT, DJANGO_EMAIL_HOST_USER, DJANGO_EMAIL_HOST_PASSWORD, DJANGO_DEFAULT_FROM_EMAIL) before enabling account recovery for students.
- Keep the reset email generic: the public response does not disclose whether an email address has an account.
- Verify that the configured proxy forwards the real client IP correctly before relying on IP-based lockout behavior. Do not trust arbitrary client-supplied forwarding headers; configure trusted proxy handling at the hosting layer.
- Login throttling does not rate-limit registration or contact submissions. Add edge/WAF or shared-backend rate limiting and spam controls for those public forms before broad public launch.


## Email verification and public endpoint protection

- New registrations create inactive accounts. The user must open the signed verification link within 24 hours before the account becomes active; a used link cannot activate an account twice.
- Verification email delivery requires configured SMTP. If delivery fails, the account remains inactive and the user can request a new link. The resend endpoint returns a generic response to avoid account enumeration.
- Public registration, contact, course enquiry, password-reset, and verification-resend POST requests use IP-based django-ratelimit limits. Django uses the PostgreSQL-backed django_cache table so counters are shared across application workers.
- Create the cache table during release preparation with `python manage.py createcachetable django_cache` after the database is available and before deploying this code. CI creates it before running tests.
- Configure the hosting proxy to provide the real client IP safely. Do not trust arbitrary forwarded headers. For higher-volume production traffic, add Cloudflare WAF rate-limiting rules as a second layer.
- Rate-limit thresholds are initial conservative defaults and should be reviewed against legitimate signup and enquiry patterns before launch.
