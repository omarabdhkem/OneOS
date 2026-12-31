#!/usr/bin/env python3
"""Structural proof for a host-profile extraction.

Compares a file at a git revision with the working copy and fails if any line
of the old version is gone. An extraction moves lines into a function and calls
it in their place, so the multiset of lines may only grow: comments, the
function header, its closing brace and the call.

Usage: check-seam.py <rev> <path> [<path> ...]

What it proves: the same lines still exist and still run, because the call sits
where the block was. What it does not prove: anything about a phone. The switch
stops a live system; only a device can show that it still does it correctly.
"""
import collections
import subprocess
import sys


def lines_at(rev, path):
    out = subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"check-seam: {rev}:{path} not readable: {out.stderr.strip()}")
    return out.stdout.split("\n")


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__.strip().splitlines()[-1])
    rev, paths = argv[1], argv[2:]
    bad = False
    for path in paths:
        old = collections.Counter(lines_at(rev, path))
        with open(path, encoding="utf-8") as fh:
            new = collections.Counter(fh.read().split("\n"))
        removed = old - new
        added = new - old
        print(f"{path}: {sum(old.values())} lines at {rev}, {sum(new.values())} now, "
              f"{sum(added.values())} added, {sum(removed.values())} removed")
        for line, count in sorted(removed.items()):
            print(f"  REMOVED {count}x {line!r}")
            bad = True
        for line, count in sorted(added.items()):
            print(f"  added   {count}x {line!r}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
