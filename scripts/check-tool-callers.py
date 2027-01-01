#!/usr/bin/env python3
"""Every check script says who runs it, and the caller it names really does.

A check that nothing calls is not a check, and a check whose caller was renamed stops running
without saying so. Both are invisible: the file is there, the workflow is green, and the thing the
check would have caught goes on being caught by nobody. Today that is exactly how six scripts in
`scripts/` were found doing nothing, and how `check-shell.py` had gone unrun since 0.4.38.

So each `scripts/check-*.py` carries one paragraph in its docstring, beginning with the words
"Who runs it", naming the files that call it. This reads those paragraphs and checks them: every path the paragraph names has to exist, and the
file it names has to mention the check by name. A check that nothing runs says so in the same place
("Who runs it: nothing yet, because ...") and is accepted - documented as unused is a decision;
undocumented is an accident.

Who runs it: scripts/check.sh --shell, and shell-definitions.yml.

Exit 1 and list the check scripts that fail, or that carry no such paragraph.
"""
import glob
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
CLAIM = re.compile(r"Who runs it:(.*?)(?:\n\s*\n|\"\"\"|$)", re.S)
PATH = re.compile(r"[\w./*-]+\.(?:py|sh|kts|yml|yaml)")
UNUSED = re.compile(r"\b(nothing|nobody|no caller|not wired)\b", re.I)


def claim_of(text):
    """The caller list: the claim up to its first full stop. The rest of the paragraph is prose,
    and prose mentions paths for other reasons - "not a step in check.sh, which runs anywhere" is
    not a claim that check.sh runs it."""
    m = CLAIM.search(text)
    if not m:
        return None
    claim = m.group(1).strip()
    return claim.split(". ")[0].strip()


def resolve(token):
    """The file a token names: a path from the repository root, or a bare name under scripts/."""
    candidates = [os.path.join(ROOT, token)] if "/" in token else [os.path.join(ROOT, "scripts", token)]
    found = []
    for c in candidates:
        found.extend(sorted(glob.glob(c)))
    return found


def main():
    problems = []
    checks = sorted(glob.glob(os.path.join(ROOT, "scripts", "check-*.py")))
    if not checks:
        print("no check scripts found")
        return 1
    documented = 0
    for path in checks:
        name = os.path.basename(path)
        text = open(path, encoding="utf-8", errors="replace").read()
        claim = claim_of(text)
        if claim is None:
            problems.append(f"{name}: no 'Who runs it:' paragraph, so nothing says who runs it")
            continue
        if UNUSED.search(claim):
            documented += 1
            continue
        tokens = [t for t in PATH.findall(claim) if t != name]
        if not tokens:
            problems.append(f"{name}: 'Who runs it:' names no caller and does not say it has none")
            continue
        resolved = 0
        for token in tokens:
            for target in resolve(token):
                resolved += 1
                body = open(target, encoding="utf-8", errors="replace").read()
                if name in body:
                    continue
                # A workflow that runs scripts/check.sh runs this too, one step removed: that is the
                # repository's own rule - one definition of each step - so it counts as a caller.
                check_sh = open(os.path.join(ROOT, "scripts", "check.sh"), encoding="utf-8",
                                errors="replace").read()
                # Only a workflow gets that credit: a workflow's job is to call scripts/check.sh,
                # so the step it runs is the check's caller. A build script that merely mentions
                # check.sh in a comment is not running anything.
                rel = os.path.relpath(target, ROOT).replace(os.sep, "/")
                if rel.startswith(".github/workflows/") and "check.sh" in body and name in check_sh:
                    continue
                problems.append(f"{name}: claims {os.path.relpath(target, ROOT)} runs it, and that "
                                f"file does not mention it, directly or through scripts/check.sh")
            if not resolve(token):
                problems.append(f"{name}: claims {token}, which does not exist")
        if resolved == 0 and not problems:
            problems.append(f"{name}: none of the callers it names could be read")
        documented += 1
    if problems:
        print(f"{len(problems)} problem(s) across {len(checks)} check scripts:")
        for p in problems:
            print("  " + p)
        return 1
    print(f"{len(checks)} check scripts: every one says who runs it, and every caller it names "
          f"mentions it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
