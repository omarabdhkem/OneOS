#!/usr/bin/env python3
"""Turn a pulled framework.jar or services.jar into a host table, with the jar's identity in it.

Usage: scripts/host-table.py <jar> <interface> [<interface> ...]
   scripts/host-table.py framework.jar android.os.IInstalld android.hardware.ICameraService

Every table under switcher/patches/ carries a first line naming the phone, the build and the date it
was read, typed by hand. That line is the only thing tying the table to the jar it came from, and
hand-typed provenance drifts. probe.sh records a sha256 for every jar it lists, so a table can carry
the same sha256, and then the two can be checked against each other instead of believed.

The rows come from scripts/aidl-table.py, which stays the one implementation of the parsing. What
this adds is the identity line and a refusal: an interface that produced no rows is a failure here,
not a comment in the middle of a table. aidl-table.py prints "# <name>: no Stub in <jar>" and exits
0, which a caller writing to a file reads as success - the table looks complete and is missing a
whole interface.

Fail-closed: on any missing interface nothing goes to stdout, the reasons go to stderr, exit 1.
"""
import hashlib
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
AIDL = os.path.join(HERE, 'aidl-table.py')


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    jar, interfaces = argv[1], argv[2:]
    if not os.path.isfile(jar):
        sys.exit(f"host-table: {jar} is not a file")
    if not jar.endswith('.jar'):
        sys.exit(f"host-table: {jar} is not a jar; a dexdump text file needs scripts/aidl-table.py, "
                 f"which is the tool for that")
    out = subprocess.run([sys.executable, AIDL, jar] + interfaces, capture_output=True, text=True)
    if out.returncode != 0:
        sys.stderr.write(out.stderr)
        sys.exit(f"host-table: aidl-table.py failed on {jar}")
    lines = out.stdout.splitlines()
    missing = [l for l in lines if l.startswith('# ') and 'no Stub in' in l]
    rows = [l for l in lines if l and not l.startswith('#')]
    if missing:
        sys.stderr.write('\n'.join(missing) + '\n')
        sys.exit(f"host-table: {len(missing)} of {len(interfaces)} interfaces are not in "
                 f"{os.path.basename(jar)}; no table written")
    found = sorted({l.split()[0] for l in rows})
    absent = [i for i in interfaces if i not in found]
    if absent:
        sys.stderr.write('\n'.join(absent) + '\n')
        sys.exit(f"host-table: no rows for {absent}; no table written")
    print(f"# {os.path.basename(jar)} sha256={sha256(jar)} bytes={os.path.getsize(jar)}")
    print(f"# interfaces: {' '.join(interfaces)}; scripts/host-table.py over scripts/aidl-table.py")
    for line in rows:
        print(line)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
