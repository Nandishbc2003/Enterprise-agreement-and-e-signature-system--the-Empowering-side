# Security

Argon2 password hashing (PBKDF2 fallback only if argon2 unavailable), password policy, account lockout, hashed session/refresh/reset/verification/signing tokens, JWT expiry + refresh rotation, server-side authorization and organization isolation, parameterized SQL, upload type/size validation with executable rejection, XSS-safe document rendering, rate limiting, security headers, audit hash chain, and secrets only from environment. Known limits: no built-in MFA, no certificate-backed signatures/Aadhaar eSign without a provider, SMTP/object storage require real credentials.
