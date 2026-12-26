# CINORA — release checklist

This checklist separates a successful CI build from a production-ready Android TV release.

## Before publishing

- [ ] Build is green for the exact commit being released.
- [ ] `testDebugUnitTest` and `assembleDebug` both pass.
- [ ] APK artifact exists, is non-empty, and its SHA-256 is recorded.
- [ ] `versionName` and `versionCode` are updated; `versionCode` is greater than the previous published build.
- [ ] No API tokens, passwords, keystores, or local configuration files are committed.
- [ ] README and CHANGELOG describe only features verified in the build.
- [ ] No GitHub Release is created for routine commits; publish periodically with a consolidated change list.

## Android TV device verification

- [ ] Install and launch on a physical Android TV device.
- [ ] Navigate every section using only the D-pad and Back button.
- [ ] Verify focus is visible and never gets trapped in dialogs or menus.
- [ ] Verify catalog loading, search, details, seasons, and episodes.
- [ ] Import a local video and verify playback, pause, seeking, and resume.
- [ ] Test a user-owned HTTPS stream and verify a useful error for unsupported formats.
- [ ] Verify audio/subtitle selection, quality options, and playback progress.
- [ ] Verify settings persist after app restart.
- [ ] Check empty, loading, offline, and API-error states.
- [ ] Confirm memory use and stability during extended playback.

## Signing and distribution

The ordinary Android CI artifact remains a **debug APK** for internal testing. The separate `CINORA Signed Production Build` workflow requires a dedicated release keystore in GitHub Secrets and creates an R8-minified, resource-shrunk signed APK. It does not publish a GitHub Release automatically.

- [ ] Create and securely back up the Android upload/release keystore.
- [ ] Store keystore material and passwords only in GitHub Actions Secrets.
- [ ] Add GitHub Actions Secrets: `CINORA_RELEASE_KEYSTORE_BASE64`, `CINORA_RELEASE_STORE_PASSWORD`, `CINORA_RELEASE_KEY_ALIAS`, `CINORA_RELEASE_KEY_PASSWORD` (never paste them into chat or commit them).\n- [ ] Run `.github/workflows/signed-release.yml` to produce the signed, R8-obfuscated release APK.\n- [ ] Confirm R8 does not break Room/Gson reflection or Firebase sign-in in device testing.
- [ ] Build and verify a signed release APK (or Android App Bundle if distribution requires it).
- [ ] Verify package ID `ru.cinora.tv`, version metadata, signing certificate, and install/upgrade behavior.
- [ ] Publish a periodic GitHub Release with date, version, consolidated notes, and the matching signed artifact.

## Current limitations

A green CI run confirms compilation and the configured unit tests only. It does not confirm playback compatibility on every TV, availability of third-party streams, or production signing. TMDB supplies catalog metadata, not film or episode video streams. External services remain subject to their own playback, account, and embedding rules.
\n## Security hardening\n\n- [ ] Confirm `android:allowBackup` is disabled in the packaged manifest.\n- [ ] Confirm no privileged credentials are embedded in the APK; Android client configuration is not a secret.\n- [ ] Review Firebase restrictions, backend authorization, rate limits, and Cloudflare secrets.\n- [ ] Review repository collaborators, branch protection, Actions permissions, and dependency alerts.\n- [ ] Keep at least two encrypted offline backups of the release keystore. Losing it may prevent updates under the same signing identity.\n- [ ] Remember: obfuscation is a deterrent, not DRM; APKs can still be copied and analyzed.\n