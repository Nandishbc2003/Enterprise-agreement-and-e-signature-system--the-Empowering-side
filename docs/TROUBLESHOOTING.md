# Troubleshooting

- Email not arriving: SMTP not configured means simulated email; set SMTP_HOST/USERNAME/PASSWORD/FROM and check Communication History status.
- Signing link expired: resend from agreement details; check expiry date and server time.
- Location blocked: browser permission denied; if policy is required, allow location or ask admin to change policy.
- PDF Unicode: install DejaVu/Noto fonts (Docker image includes fonts-dejavu-core).
- Database locked (SQLite): use PostgreSQL for multi-user production.
- Login locked: 5 failures lock the account for 15 minutes.
- API 401: expired JWT; refresh or log in again. API 429: rate limit; wait for Retry-After.
