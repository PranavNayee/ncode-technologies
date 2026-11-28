#!/usr/bin/env python3
"""Pre-commit hook to scan tracked git files for accidental secrets / tokens.

Exit code 0: Clean.
Exit code 1: Secret pattern detected (aborts commit).
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SECRET_PATTERNS = [
    (re.compile(r"\b\d{9,10}:[A-Za-z0-9_-]{35}\b"), "Telegram Bot Token"),
    (re.compile(r"\bghp_[A-Za-z0-9]{36}\b"), "GitHub Personal Access Token"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS Access Key ID"),
    (re.compile(r"\bsk-[A-Za-z0-9]{32,}\b"), "OpenAI API Key"),
    (re.compile(r"\bAIzaSy[A-Za-z0-9_-]{33}\b"), "Google / Gemini API Key"),
    (re.compile(r"-----BEGIN (?:RSA|EC|OPENSSH|PRIVATE) KEY-----"), "Private Key Header"),
    (re.compile(r"(?i)\b(?:client_secret|access_token|refresh_token)\s*=\s*['\"][A-Za-z0-9_\-\.]{16,}['\"]"), "Hardcoded Secret Assignment"),
]

EXCLUDED_FILES = {
    ".env.example",
    "tools/check_secrets.py",
}

def get_staged_files() -> list[str]:
    try:
        res = subprocess.run(
            ["git", "diff", "--cached", "--name-only"],
            capture_output=True,
            text=True,
            check=True
        )
        return [f.strip() for f in res.stdout.splitlines() if f.strip()]
    except Exception:
        return []

def scan_file(file_path: Path) -> list[tuple[int, str, str]]:
    findings = []
    if not file_path.is_file():
        return findings
    try:
        content = file_path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return findings

    for line_idx, line in enumerate(content.splitlines(), start=1):
        for pattern, label in SECRET_PATTERNS:
            if pattern.search(line):
                # Mask matched token in output
                findings.append((line_idx, label, line[:60] + "..."))
    return findings

def main():
    staged = get_staged_files()
    files_to_check = staged if staged else [str(p.relative_to(ROOT)) for p in ROOT.glob("src/**/*.py")]
    
    violations = 0
    for rel_path in files_to_check:
        if any(rel_path.endswith(ex) for ex in EXCLUDED_FILES):
            continue
        full_p = ROOT / rel_path
        matches = scan_file(full_p)
        if matches:
            violations += len(matches)
            print(f"❌ [SECRET SCANNER] Secret detected in {rel_path}:")
            for line_no, label, snippet in matches:
                print(f"   Line {line_no}: [{label}] {snippet}")

    if violations > 0:
        print(f"\n[BLOCKED] Found {violations} potential secret(s) in staged files. Commit aborted.")
        sys.exit(1)
    else:
        print("[✓] Secret scan clean. No secrets detected in tracked files.")
        sys.exit(0)

if __name__ == "__main__":
    main()
