#!/usr/bin/env python3
"""The device table and its tarball are generated, and they have to agree with the profiles.

`scripts/make-devpics.py` writes `switcher/assets/oneos_devices.tsv` and `oneos_devpics.tar` from
`Profiles.kt` plus an external SamDecryptor checkout. That checkout is not in this repository, so the
generator cannot be re-run here - which is exactly why the two outputs drifted apart from the
profiles unnoticed: the only thing that ever compared them was somebody remembering to run it.

What this compares, without the generator's input:

- every key in the tsv is a real profile model prefix (a key nothing ships is a row for a device that
  does not exist), in the same lower-case, no-"SM-", no-dashes form the guest uses;
- every picture the tsv names is a member of the tarball, and the tarball has no member the tsv does
  not name;
What it deliberately does not compare: the two package-pin directories. `app-android/packages/` is
what `app/build.gradle.kts` enforces; `app-android/core/model/src/test/resources/packages/` is a
frozen fixture the model tests assert against, and it is not a copy of the app side. Seven of the
thirty-three differ, and syncing them made `PackageSetsTest.fold8StableInheritsEverySharedPayloadAndGuard`
fail - the fixture describes a stable set on purpose, and its guards file and its hashes agree with
each other. Comparing the two directories would be a check built on a premise the tests deny.

What it does not compare: the bytes. The tarball is written with fixed mode, mtime and owner, so it
would be byte-stable, but the pictures it holds come from the external checkout and cannot be
re-derived here. A picture swapped in the tar for a different picture of the same name passes.

Who runs it: scripts/check.sh --shell.

Exit 1 and list what disagrees.
"""
import os
import re
import sys
import tarfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PROFILES = "app-android/core/model/src/main/kotlin/com/fahadali/oneos/core/model/Profiles.kt"
TSV = "switcher/assets/oneos_devices.tsv"
TAR = "switcher/assets/oneos_devpics.tar"


def key_of(prefix):
    """The guest's key: lower case, no "SM-", no dashes (make-devpics.py and guest_prepare)."""
    return re.sub(r"[^a-z0-9]", "", prefix.lower().replace("sm-", ""))


def main():
    profiles = open(os.path.join(ROOT, PROFILES), encoding="utf-8").read()
    keys = {key_of(p) for p in re.findall(r'modelPrefix = "([^"]+)"', profiles)}
    if not keys:
        print("no modelPrefix in Profiles.kt: this check is not looking at the file it thinks")
        return 1

    rows = [l.split("\t") for l in open(os.path.join(ROOT, TSV), encoding="utf-8").read().splitlines() if l]
    tsv_keys = {r[0] for r in rows if r}
    pictures = {r[2] for r in rows if len(r) > 2 and r[2]}

    problems = []
    for k in sorted(tsv_keys - keys):
        problems.append(f"{TSV}: key {k} is not a model prefix in Profiles.kt")
    if not tsv_keys:
        problems.append(f"{TSV}: no rows")

    with tarfile.open(os.path.join(ROOT, TAR)) as t:
        members = {n for n in t.getnames() if not n.endswith("/")}
    for n in sorted(pictures - members):
        problems.append(f"{TAR}: {n} is named in the tsv and not in the tarball")
    for n in sorted(members - pictures):
        problems.append(f"{TAR}: {n} is in the tarball and nothing names it")

    if problems:
        print(f"{len(problems)} problem(s):")
        for p in problems:
            print("  " + p)
        return 1
    missing = len(keys - tsv_keys)
    print(f"{len(rows)} device rows and {len(members)} pictures agree with {len(keys)} profiles. "
          f"{missing} profile(s) have no row, which is the generator's rule: make-devpics.py skips a "
          f"profile whose market name is in neither its catalog nor its MANUAL table. Keys and members "
          f"only: the picture bytes come from a checkout this cannot re-derive, so the tarball's "
          f"byte-stability (fixed mode, mtime and owner) is a property nobody has exercised")
    return 0


if __name__ == "__main__":
    sys.exit(main())
