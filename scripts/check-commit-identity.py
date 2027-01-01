#!/usr/bin/env python3
"""Fail when a commit in the range being pushed is not authored by the owner.

Every commit that is meant to count toward the owner's GitHub contributions
has to carry one address, and that address has to be on the account. Two
things break that, and both have already happened here:

- a placeholder address (`agent@instinct.com` and friends), which is on no
  account at all, so the commit counts for nobody; and
- a side branch, where a correctly authored commit counts for nothing until it
  is merged into the default branch.

So this checks two things about the range being pushed: every commit is
authored by one of the addresses below, and, if the target is not the default
branch, it says so, because those commits are not counted yet.

The addresses are an allowlist and not a pattern. A regex over the numeric
noreply shape would accept `999999999+someone@users.noreply.github.com`, which
is the right shape and on no account; only an exact list answers "is this
address the owner's".

What it accepts:

- the numeric noreply form of the account the work belongs to, which is the
  address GitHub maps to an account id;
- the account's verified addresses, for a machine whose git identity is a real
  mail address;
- a bot's own `[bot]@users.noreply.github.com` address, because a bot cannot
  author as the owner and its own address is the correct attribution for it.

Everything else fails, including the plain `username@users.noreply.github.com`
form: it names the account rather than its id, so it survives a rename and
lands on whoever holds the name next.

The range, in order of preference:

1. `$COMMIT_IDENTITY_BASE`, when set - a commit or a ref to diff from.
2. `origin/$GITHUB_BASE_REF` on a pull request, which is what CI sets.
3. `origin/main`, then `main`, then `origin/HEAD`.

A shallow clone is refused too: a truncated history cannot say what is being
pushed, and the range would look empty and pass by not looking.

Usage: scripts/check-commit-identity.py [--base REF] [--ref REF] [--repo .]
Exit status is 1 when a commit carries a wrong address, or when the range
cannot be determined.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys

# The owner's addresses, exactly. One line to change if an account changes.
OWNER = (
    "146740407+omarabdhkem@users.noreply.github.com",
    "omarabdhkem@gmail.com",
    "474404207@giza2.moe.edu.eg",
)

# A second account of the owner's. Commits authored as it are correctly
# attributed but do NOT count toward the account above, so they are reported
# rather than passed in silence.
SECOND_ACCOUNT = ("322923030+m7xdev@users.noreply.github.com",)

BOT = re.compile(r"\[bot\]@users\.noreply\.github\.com$", re.IGNORECASE)


def git(repo: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", repo, *args], capture_output=True, text=True, check=False
    )


def resolves(repo: str, ref: str) -> bool:
    return git(repo, "rev-parse", "--verify", "--quiet", ref).returncode == 0


def is_shallow(repo: str) -> bool:
    out = git(repo, "rev-parse", "--is-shallow-repository")
    return out.stdout.strip() == "true"


def default_branch(repo: str) -> str | None:
    for candidate in ("refs/remotes/origin/HEAD", "refs/heads/main", "refs/heads/master"):
        out = git(repo, "symbolic-ref", "--quiet", candidate)
        if out.returncode == 0:
            return out.stdout.strip().split("/")[-1]
    return None


def pick_base(repo: str) -> str | None:
    explicit = os.environ.get("COMMIT_IDENTITY_BASE")
    if explicit:
        return explicit if resolves(repo, explicit) else None
    base_ref = os.environ.get("GITHUB_BASE_REF")
    if base_ref and resolves(repo, f"origin/{base_ref}"):
        return f"origin/{base_ref}"
    for candidate in ("origin/main", "main", "origin/HEAD"):
        if resolves(repo, candidate):
            return candidate
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", help="commit or ref to diff from")
    parser.add_argument("--ref", help="the ref being pushed, for the branch warning")
    parser.add_argument("--repo", default=".")
    args = parser.parse_args()

    repo = args.repo

    if is_shallow(repo):
        print(
            "commit identity: refused on a shallow clone - a truncated history "
            "cannot say what is being pushed. Fetch with full history.",
            file=sys.stderr,
        )
        return 1

    base = args.base or pick_base(repo)
    if base is None:
        print(
            "commit identity: no base branch to compare against (tried "
            "COMMIT_IDENTITY_BASE, origin/$GITHUB_BASE_REF, origin/main, main, "
            "origin/HEAD). Pass --base REF. A check that cannot see the range "
            "has not checked anything.",
            file=sys.stderr,
        )
        return 1

    head = args.ref or os.environ.get("GITHUB_REF_NAME") or "HEAD"
    log = git(repo, "log", "--format=%H%x1f%ae%x1f%an", f"{base}..{head}")
    if log.returncode != 0:
        print(f"commit identity: cannot read {base}..{head}: {log.stderr.strip()}", file=sys.stderr)
        return 1

    commits = [line.split("\x1f") for line in log.stdout.splitlines() if line]
    bad: list[tuple[str, str, str]] = []
    second: list[tuple[str, str, str]] = []
    for sha, email, name in commits:
        if email in OWNER:
            continue
        if BOT.search(email):
            continue
        if email in SECOND_ACCOUNT:
            second.append((sha, email, name))
            continue
        bad.append((sha, email, name))

    for sha, email, name in second:
        print(
            f"commit identity: warning: {sha[:12]} is authored as {email} ({name}), "
            "which is the owner's second account. It is attributed correctly and "
            "counts there, not on the primary account.",
            file=sys.stderr,
        )

    if bad:
        print(
            f"commit identity: {len(bad)} commit(s) between {base} and {head} are "
            "not authored by an accepted address:",
            file=sys.stderr,
        )
        for sha, email, name in bad:
            print(f"  {sha[:12]}  {email or '<no author email>'}  ({name})", file=sys.stderr)
        print(
            "  Set `git config user.email "
            f"{OWNER[0]}` before committing. An address that is on no account "
            "counts for nobody, and the shape of an address does not tell you "
            "whether it is on one.",
            file=sys.stderr,
        )
        return 1

    target = os.environ.get("GITHUB_REF_NAME") or args.ref
    default = default_branch(repo)
    if target and default and target != default:
        print(
            f"commit identity: warning: {len(commits)} commit(s) pass the address "
            f"check but are on `{target}`, not the default branch `{default}`. "
            "They count for nothing until they are merged.",
            file=sys.stderr,
        )

    print(
        f"commit identity: {len(commits)} commit(s) between {base} and {head}, "
        "all authored by an accepted address"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
