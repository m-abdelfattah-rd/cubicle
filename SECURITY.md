# Security

## Secrets
- Keys live only in GitHub Actions secrets (`GEMINI_API_KEY`). Never in files, drafts, logs or issues.
- `.github/workflows/secret-scan.yml` runs gitleaks on every push and pull request (full history, values redacted).
- `ci/scan_secrets.py` (inside `scripts/check-all.sh`) fails on key-looking strings and on answer-key files such as `key.json`.
- `.gitignore` blocks `.env*`, `key.json` and `*-key.json`.
- Scan on 2026-11-30 with gitleaks 8.30.1: no leaks in the current files or in the full history of this repo.

## If a key is exposed
1. Revoke it at the issuer first (Gemini: Google AI Studio > API keys > delete the key).
2. Create a new key and update the GitHub secret (Settings > Secrets and variables > Actions).
3. Check the issuer's usage page for calls you did not make.
4. Only then consider removing it from git history: see `scripts/purge-secret.md`. That step rewrites history and needs the owner's explicit approval.

## Reporting a vulnerability
Open a private security advisory on this repository (Security tab > Report a vulnerability).
