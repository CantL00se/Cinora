# CINORA Backend Security Audit

Audit date: 2026-12-26
Scope: repository-visible Cloudflare Worker, D1 schema, optional FastAPI service, and deployment workflow. This is a source review, not a penetration test or a verification of live Cloudflare settings.

## Executive summary

The repository already keeps TMDB credentials and the JWT signing secret in the Worker environment, uses parameterized D1 queries, hashes account passwords, verifies signed bearer tokens, and restricts proxied TMDB paths to an allowlist. These are useful foundations.

The backend is not yet ready to be described as fully hardened. The highest-priority gaps are authentication abuse controls, account recovery/verification, and operational secret/configuration checks.

## Findings

### High — Authentication endpoints have no visible rate limit

POST /api/v1/auth/register and POST /api/v1/auth/login can be called repeatedly. Password hashing raises the cost of guessing, but it does not prevent credential stuffing, automated account creation, or resource exhaustion.

Recommended fix:
- Add Cloudflare WAF rate-limiting rules for both routes, with stricter thresholds for login and registration.
- Add an additional per-account/email throttle for login attempts without revealing whether an account exists.
- Return HTTP 429 with a short retry interval.
- Monitor and alert on bursts and repeated failures.

### High — No email verification or password recovery flow

The Worker registration flow creates an account immediately. The repository setup notes also identify email confirmation and password recovery as unimplemented.

Recommended fix:
- Add verified-email state and expiring, single-use verification tokens.
- Add a password reset flow using single-use, short-lived tokens.
- Never store raw verification or reset tokens; store hashes.
- Avoid account-enumeration responses.

### Medium — Seven-day bearer tokens have no visible revocation mechanism

Tokens expire after seven days, but there is no refresh-token rotation, session table, logout/revocation endpoint, or per-user session management in the reviewed Worker code.

Recommended fix:
- Introduce server-side sessions or a token-version field.
- Support logout/revocation and rotate refresh tokens.
- Keep access-token lifetime short enough for the app's UX and threat model.
- Revoke sessions after password changes.

### Medium — Password hashing uses PBKDF2-SHA256 with 100,000 iterations

The Worker stores salted PBKDF2 hashes and compares derived values without early exit. This is better than storing plaintext, but the configured work factor should be reviewed against current guidance and the Cloudflare Workers CPU budget. Changing it requires backward-compatible verification and a migration-on-login plan.

Recommended fix:
- Benchmark a stronger supported password KDF within the deployed Workers CPU limits.
- If migrating, verify legacy hashes and rehash after successful login.
- Do not silently change the format in a way that locks out existing users.

### Medium — JWT secret strength is not checked by the Worker at runtime

The Worker checks that JWT_SECRET exists, but the reviewed code does not enforce a minimum entropy/length requirement. A weak secret would undermine every bearer token.

Recommended fix:
- Set a randomly generated secret with at least 32 bytes of cryptographic randomness in Cloudflare Worker Secrets.
- Rotate it through a planned session invalidation process.
- Never put it in the repository, APK, issue, or chat.

### Medium — Authentication request body and content type are not explicitly bounded

The registration/login handlers parse JSON but do not visibly enforce an application-level body-size limit or require JSON content type before parsing.

Recommended fix:
- Reject non-JSON requests.
- Enforce a small maximum body size before parsing.
- Keep field length validation and generic error responses.

### Low — Account email addresses are stored as plaintext

This is common for login systems, but it means a database exposure reveals account identifiers.

Recommended fix:
- Restrict D1 access and backups to the minimum required operators.
- Document retention and deletion procedures.
- Collect only the account data required by the service.

### Informational — Public catalog and source routes are intentionally unauthenticated

Catalog metadata and source discovery are public endpoints. The TMDB proxy has an explicit route allowlist and uses server-side credentials. Public access still needs rate limiting and sensible caching to prevent quota exhaustion.

## Positive controls observed

- TMDB credentials and JWT secret are read from Worker environment bindings, not hardcoded in the reviewed Worker source.
- D1 queries use parameter binding.
- Passwords are stored as salted PBKDF2 hashes, not plaintext.
- Bearer tokens are HMAC-verified and have an expiry.
- TMDB proxy paths are checked against explicit route patterns.
- The release workflow validates release secrets and checks the signed APK.
- SECURITY.md warns that secrets embedded in an APK must be considered extractable.

## Deployment checklist

1. Confirm JWT_SECRET is a strong random secret in Cloudflare Worker Secrets (do not share its value).
2. Confirm TMDB_ACCESS_TOKEN or TMDB_API_KEY exists only as a Worker Secret.
3. Configure Cloudflare WAF rate limits for login, registration, and public catalog/search routes.
4. Verify D1 access is restricted and backups/retention are understood.
5. Add email verification, password reset, and session revocation before treating accounts as production-ready.
6. Confirm the Android client does not contain privileged backend credentials.
7. Test login, registration, expired-token, invalid-token, and rate-limit behavior against a staging deployment.
8. Review privacy policy and account deletion before opening registration to the public.

## Scope limitations

This review did not access Cloudflare account settings, inspect live Worker Secrets, run a penetration test, verify deployed database permissions, or prove that the production deployment matches the current repository. No secret values were requested or inspected.