#!/usr/bin/env python3
"""Fail when a shell file defines the same function twice, or redefines a
profile's function unguarded.

Shell has no declarations, only assignments, and a function definition is one
of them: in a sourced file the last definition of a name wins and the earlier
one is dead code that still reads as if it runs. Two ways that bites here:

- one file defines a function twice, and the reader believes the first body;
- a caller sources a host profile and then defines the same function again,
  unconditionally, so the profile's body can never run.

Both have happened. `switcher/hosts/aosp.sh` defined
`host_return_preconditions` twice, the second an open-question stub, so the
working body was unreachable; `switcher/assets/return_to_oneui.sh` defined it
again after sourcing the profile, so on a host that is not One UI the One UI
body ran.

Usage: scripts/check-shell-definitions.py [--root .]
Exit status is 1 when a definition is duplicated or a profile function is
redefined without a `type` guard.

Who runs it: scripts/check.sh --shell, and .github/workflows/shell-definitions.yml.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# `name() {` or `function name {`. Two patterns on purpose: a definition at
# column zero is in the file's own scope, and one that is indented is inside a
# block, which is legitimate (an if/else pair defining the same name for two
# cases) or inside a quoted script handed to `sh -c`, where it is not this
# file's function at all. Duplicates are therefore judged only at column zero.
TOP_LEVEL = re.compile(r"^(?:function\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*\(\)\s*\{", re.MULTILINE)
ANY_DEFINITION = re.compile(r"^\s*(?:function\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*\(\)\s*\{", re.MULTILINE)
# Any `. "$S/x.sh"` or `. "$STAGE/x.sh"`: the directory variable differs by
# caller, so the basename is what matters.
SOURCES = re.compile(
    r"(?:^|[\s;&|])(?:\.|source)\s+\"?\$\{?[A-Z_]+\}?/([A-Za-z0-9_.-]+\.sh)\"?", re.MULTILINE
)


def definitions(path: Path, pattern: re.Pattern[str] = TOP_LEVEL) -> list[tuple[str, int]]:
    text = path.read_text(errors="replace")
    return [(m.group(1), text.count("\n", 0, m.start()) + 1) for m in pattern.finditer(text)]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    root = Path(args.root)

    failures: list[str] = []
    shells = sorted(p for p in root.rglob("*.sh") if ".git" not in p.parts)

    # Only a sourced file is judged for duplicates. In a script that runs, a
    # later definition can be a deliberate change of behaviour partway through;
    # in a sourced file every definition happens before any of the code runs, so
    # a second one simply kills the first.
    sourced_names = set()
    for path in shells:
        for match in SOURCES.finditer(path.read_text(errors="replace")):
            sourced_names.add(match.group(1))

    for path in shells:
        if path.name not in sourced_names:
            continue
        seen: dict[str, int] = {}
        for name, line in definitions(path):
            if name in seen:
                failures.append(
                    f"{path}: `{name}` is defined at line {seen[name]} and again at "
                    f"line {line}; the second wins and the first never runs"
                )
            seen[name] = line

    # A caller that sources a profile and then defines the same function must
    # guard the definition, or the profile's body is unreachable.
    for path in shells:
        text = path.read_text(errors="replace")
        sourced: dict[str, tuple[Path, int]] = {}
        for match in SOURCES.finditer(text):
            candidate = root / "switcher" / "hosts" / match.group(1)
            if candidate.is_file():
                at = text.count("\n", 0, match.start()) + 1
                for name, _ in definitions(candidate):
                    sourced[name] = (candidate, at)
        if not sourced:
            continue
        lines = text.splitlines()
        for name, line in definitions(path, ANY_DEFINITION):
            if name not in sourced:
                continue
            profile, sourced_at = sourced[name]
            # A definition before the source is the default body the profile
            # replaces, which is the contract working as intended. Only a
            # definition after it can shadow the profile.
            if line < sourced_at:
                continue
            window = "\n".join(lines[max(0, line - 6) : line])
            if re.search(rf"type\s+{re.escape(name)}\b", window):
                continue
            failures.append(
                f"{path}: `{name}` is defined at line {line}, after "
                f"{profile.name} was sourced at line {sourced_at}, with no "
                f"`type {name}` guard; the profile's body can never run"
            )

    if failures:
        for failure in failures:
            print(f"shell definitions: {failure}", file=sys.stderr)
        return 1

    print(f"shell definitions: {len(shells)} file(s), no duplicate definition and no unguarded redefinition")
    return 0


if __name__ == "__main__":
    sys.exit(main())
