#!/usr/bin/env python3
"""Every image link in docs/download-images.md answers, or the guide says why it does not.

The guide is generated (app-android/core/model, ImageGuide) from the app's own image table,
so the links in it are the links a user gets from the app. This reads that file and issues a
ranged GET for each link - 16 bytes, redirects followed - so nothing large is downloaded.

It fails in the two ways the guide can lie:

  * DEAD LINK: an image the guide offers answers with something other than 200/206, or
    answers with something that is not a gzip member.
  * STALE MARKER: an image the guide marks "not on the mirror yet" answers 200/206, which
    means the upload happened and the marker in Images.kt has to come off.

Weekly, never on a pull request (.github/workflows/image-mirror.yml): a network check on
every push is a flake generator, and a mirror changes when someone uploads to it.

Who runs it: scripts/check.sh --images, and .github/workflows/image-mirror.yml, weekly.
"""

import re
import sys
import urllib.error
import urllib.request

DOC = "docs/download-images.md"
RANGE = "bytes=0-15"
TIMEOUT_SECONDS = 60
GZIP_MAGIC = b"\x1f\x8b"


def entries(path):
    """(label, file name, url, marked missing) for every section of the guide."""
    label = ""
    name = None
    url = None
    missing = False
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith("## "):
                if name and url:
                    out.append((label, name, url, missing))
                label, name, url, missing = line[3:].strip(), None, None, False
            elif line.startswith("- File: `"):
                m = re.match(r"- File: `([^`]+)`", line)
                name = m.group(1) if m else None
            elif line.startswith("- Download: "):
                url = line[len("- Download: "):].strip()
            elif line.startswith("- Mirror: not on the mirror yet"):
                missing = True
    if name and url:
        out.append((label, name, url, missing))
    return out


def probe(url):
    """(status, what answered, first bytes). status 0 = the request itself failed."""
    request = urllib.request.Request(
        url, headers={"Range": RANGE, "User-Agent": "OneOS image mirror check"}
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status, response.headers.get("Content-Type", ""), response.read(16)
    except urllib.error.HTTPError as error:
        return error.code, (error.headers.get("Content-Type", "") if error.headers else ""), b""
    except Exception as error:  # a timeout, a DNS failure, a reset: all "did not answer"
        return 0, type(error).__name__, b""


def main():
    items = entries(DOC)
    if not items:
        print(f"{DOC}: no image entries found; the guide's format changed", file=sys.stderr)
        return 2
    failures = []
    for label, name, url, missing in items:
        status, kind, head = probe(url)
        answers = status in (200, 206) and head[:2] == GZIP_MAGIC
        if missing and answers:
            failures.append(f"STALE MARKER  {name}: marked not on the mirror, answers {status}")
        elif not missing and not answers:
            failures.append(f"DEAD LINK     {name}: answers {status or 'nothing'} {kind}")
        print(f"{'ok' if answers else 'no':>2}  {name:<45} {status:>3}  {label}")
    print()
    if failures:
        print("\n".join(failures))
        print(
            f"\n{len(failures)} of {len(items)} do not match the guide. "
            "A dead link is a missing upload; a stale marker is an upload that happened."
        )
        return 1
    print(f"all {len(items)} image links match the guide")
    return 0


if __name__ == "__main__":
    sys.exit(main())
