# Removing a secret from git history (NOT executed; needs the owner's explicit approval)

Rotating the key comes first. Removing it from history does not make an exposed key safe again.

1. Revoke and replace the key at the issuer, update the Actions secret.
2. Work on a fresh mirror clone: `git clone --mirror https://github.com/<owner>/<repo>.git && cd <repo>.git`
3. Install git-filter-repo (`pip install git-filter-repo`).
4. Remove a file everywhere: `git filter-repo --invert-paths --path eval/key.json`
   or replace text: put `LITERAL==>REMOVED` lines in `replacements.txt` and run `git filter-repo --replace-text replacements.txt`
5. Check with `gitleaks git --redact=100 .` and `git log --all -- <path>`.
6. Force push all refs: `git push --force --mirror` (this rewrites every commit id; open PRs and clones break).
7. Ask GitHub support to drop cached views of old commits if needed, and have every clone re-cloned.
