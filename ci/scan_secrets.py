"""Scan the working tree for API-key-looking strings and for files that hold answer keys. Exit 1 if found. usage: python3 ci/scan_secrets.py"""
import os, re, sys
PAT = re.compile(r"AIza[0-9A-Za-z_-]{30,}|ghp_[0-9A-Za-z]{30,}|github_pat_[0-9A-Za-z_]{30,}|sk-[A-Za-z0-9]{32,}|AKIA[0-9A-Z]{16}")
BADNAMES = {"key.json", "blind-key.json"}
hits = []
for root, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__")]
    for f in files:
        p = os.path.join(root, f)
        if f in BADNAMES: hits.append(p + " (answer-key file must not be in the repo)")
        if os.path.getsize(p) > 2_000_000 or f.endswith((".png", ".gif", ".jpg")): continue
        try: t = open(p, encoding="utf-8", errors="ignore").read()
        except Exception: continue
        if PAT.search(t): hits.append(p + " (secret-like string)")
for h in hits: print("::error::" + h)
print("secret scan hits:", len(hits)); sys.exit(1 if hits else 0)
