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

The current CI artifact is a **debug APK**. It is suitable for internal testing, not a signed production release.

- [ ] Create and securely back up the Android upload/release keystore.
- [ ] Store keystore material and passwords only in GitHub Actions Secrets.
- [ ] Add a release build type with signing configuration that reads secrets at build time.
- [ ] Build and verify a signed release APK (or Android App Bundle if distribution requires it).
- [ ] Verify package ID `ru.cinora.tv`, version metadata, signing certificate, and install/upgrade behavior.
- [ ] Publish a periodic GitHub Release with date, version, consolidated notes, and the matching signed artifact.

## Current limitations

A green CI run confirms compilation and the configured unit tests only. It does not confirm playback compatibility on every TV, availability of third-party streams, or production signing. TMDB supplies catalog metadata, not film or episode video streams. External services remain subject to their own playback, account, and embedding rules.
