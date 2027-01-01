#!/usr/bin/env python3
"""The session-file lists agree, and every host function that is called exists.

A session script reaches a phone only when three lists name it, and each one is edited by hand:

  oneos_root.sh            SCRIPTS="..."                  what `receive` will accept
  RootScript.kt            val SCRIPTS = listOf(...)       what the app sends
  app/build.gradle.kts     "<name>" to File(repoRoot, ...) where the file comes from

On 2027-01-01 those three disagreed for one name, `aosp.sh`: the shell list and the build gained
it, the Kotlin list did not, and the result was a stage the root script refused at launch -
"aosp.sh was not received" - on every phone, for as long as the tests went unrun. That is the
class of defect this checks: a name in one list and not in another, or a source path that is not
there.

The second half is the host seam: every `host_*` function the session scripts call has to be
defined somewhere in the tree - in the scripts themselves (the One UI bodies) or in a profile
under switcher/hosts/ - because a call with no definition is a session that dies mid-switch.

Usage:
    python3 scripts/check-session-file-lists.py [--root DIR]

Exit 0 when the lists agree and every call resolves, 1 with the disagreements listed.

Who runs it: .github/workflows/session-files.yml.
"""

import argparse
import os
import re
import sys

ROOT_SCRIPT = "app-android/app/src/full/assets/root/oneos_root.sh"
ROOT_KT = "app-android/core/root/src/main/kotlin/com/fahadali/oneos/core/root/RootScript.kt"
APP_BUILD = "app-android/app/build.gradle.kts"
SESSION_SCRIPTS = [
    "switcher/assets/oneos_switch.sh",
    "switcher/assets/return_to_oneui.sh",
]
PROFILE_DIR = "switcher/hosts"
# Built from :guest at packaging time, so a clean checkout does not have it; the build tolerates
# its absence (app/build.gradle.kts, hasGuestManager). Everything else has to be in the tree.
GENERATED = {"guest_manager.apk"}


def read(root, path):
    with open(os.path.join(root, path), encoding="utf-8") as f:
        return f.read()


def shell_list(root):
    text = read(root, ROOT_SCRIPT)
    m = re.search(r'^SCRIPTS="([^"]*)"', text, re.MULTILINE)
    if not m:
        return None
    return [n for n in m.group(1).split() if n]


def kotlin_list(root):
    text = read(root, ROOT_KT)
    m = re.search(r"val SCRIPTS: List<String> = listOf\((.*?)\n\s*\)", text, re.DOTALL)
    if not m:
        return None
    return re.findall(r'"([^"]+)"', m.group(1))


def build_map(root):
    """name -> source path, from the sessionScripts map."""
    text = read(root, APP_BUILD)
    return dict(re.findall(r'"([^"]+)" to File\(repoRoot, "([^"]+)"\)', text))


def definitions(root, name):
    pattern = re.compile(r"^%s\(\)" % re.escape(name), re.MULTILINE)
    hits = [p for p in SESSION_SCRIPTS if pattern.search(read(root, p))]
    profile_dir = os.path.join(root, PROFILE_DIR)
    if os.path.isdir(profile_dir):
        for f in sorted(os.listdir(profile_dir)):
            if f.endswith(".sh") and pattern.search(read(root, os.path.join(PROFILE_DIR, f))):
                hits.append(os.path.join(PROFILE_DIR, f))
    return hits


def strip_comments(text):
    """Drop shell comments: a path like $STAGE/host_statusbar in a comment is not a call."""
    return "\n".join(re.sub(r"(^|\s)#.*$", "", line) for line in text.splitlines())


def calls(root):
    out = {}
    # A call, not a path or a variable: not preceded by $ / - . or a word character, and not
    # followed by a quote (which would make it a name in a string).
    call = re.compile(r"(?<![\w$/.-])(host_[a-z_]+)\s*\(")
    # A bare invocation at command position (`host_panel_size`, oneos_switch.sh:992) is a call too,
    # with no parentheses to give it away.
    bare = re.compile(r"^\s*(?:[A-Za-z_][\w]*=\S+\s+)*(host_[a-z_]+)(?=\s|$|;)")
    define = re.compile(r"^\s*(host_[a-z_]+)\s*\(\)", re.MULTILINE)
    for path in SESSION_SCRIPTS:
        text = strip_comments(read(root, path))
        defined_here = set(define.findall(text))
        found = set(call.findall(text))
        for line in text.splitlines():
            m = bare.match(line)
            if m:
                found.add(m.group(1))
        for name in found:
            if name not in defined_here:
                out.setdefault(name, set()).add(path)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    args = ap.parse_args()
    root = args.root
    problems = []

    sh = shell_list(root)
    kt = kotlin_list(root)
    build = build_map(root)
    if sh is None or kt is None:
        print("could not read the SCRIPTS list from one of the two files", file=sys.stderr)
        return 2

    for name in sorted(set(sh) - set(kt)):
        problems.append(f"{name}: in {ROOT_SCRIPT} SCRIPTS, missing from RootScript.SCRIPTS")
    for name in sorted(set(kt) - set(sh)):
        problems.append(f"{name}: in RootScript.SCRIPTS, missing from {ROOT_SCRIPT} SCRIPTS")

    for name in sorted(set(sh) | set(kt)):
        if name not in build:
            problems.append(f"{name}: no sessionScripts line in {APP_BUILD}")
            continue
        src = build[name]
        if name not in GENERATED and not os.path.exists(os.path.join(root, src)):
            problems.append(f"{name}: sessionScripts points at {src}, which does not exist")

    for name, where in sorted(calls(root).items()):
        if not definitions(root, name):
            problems.append(f"{name}: called from {', '.join(sorted(where))} and defined nowhere")

    if problems:
        print("\n".join(problems))
        print(f"\n{len(problems)} problem(s)")
        return 1
    print(f"the three lists agree on {len(sh)} session files, and every host_* call resolves")
    return 0


if __name__ == "__main__":
    sys.exit(main())
