# Security Policy

## Supported builds

Only signed, versioned builds produced by the official CINORA repository should be treated as production releases. Debug APKs and ordinary CI artifacts are for testing only.

## Reporting a vulnerability

Do not publish passwords, access tokens, signing keys, private user data, or detailed exploit steps in public issues. Use GitHub's private vulnerability reporting feature if enabled. Otherwise, open a minimal issue asking the maintainer for a private reporting route without including sensitive details.

## Secret handling

- Never commit release keystores, passwords, OAuth client secrets, service-account keys, backend tokens, or local.properties.
- Store release signing values only in GitHub Actions Secrets.
- Keep privileged API credentials on the backend. Anything embedded in an Android APK must be considered extractable.
- Restrict Firebase API keys by API and Android package/SHA-1 where supported.
- Rotate any credential that has ever been committed publicly. Removing it in a later commit does not erase it from Git history.

## Limits

APK signing, R8 obfuscation, and resource shrinking increase the cost of tampering and casual reverse engineering. They cannot prevent copying, decompilation, screenshots, repackaging, or redistribution. Do not store irreplaceable intellectual property or privileged secrets in the Android client.
