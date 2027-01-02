#!/usr/bin/env python3
"""Compare the counts the docs state to the numbers the tree produces.

Who runs it: scripts/check.sh --docs.

MATRIX.md said "4 of 13 functions written, 9 named open questions" while aosp.sh defined twenty
functions and answered nine, and docs/port-surface.md quoted that line as fact. Nothing read either
file, so a number a reader would rely on drifted for as long as nobody counted by hand. This counts.

Two rules, both learned the hard way in this repository:

- Count from the tree, not from a list. The patcher, overlay and smali counts come from `glob` and
  `git ls-files`; the function counts come from the definitions in aosp.sh and the names in its OPEN
  list. A table's classification is read from the table, because that is where the reading lives,
  and then checked against the tree: every name in it must exist.
- A claim that has gone missing is a failure, not a pass. A regex that no longer matches would
  otherwise report a green over a sentence somebody deleted, which is the bare ok this repository
  keeps paying for.

Every failure prints both numbers, the one the doc states and the one the tree gives.
"""
import glob
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, 'docs', 'port-surface.md')
PRUNE = os.path.join(ROOT, 'docs', 'guest-patcher-pruning.md')
MATRIX = os.path.join(ROOT, 'switcher', 'hosts', 'MATRIX.md')
AOSP = os.path.join(ROOT, 'switcher', 'hosts', 'aosp.sh')

WORDS = {
    'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7,
    'eight': 8, 'nine': 9, 'ten': 10, 'eleven': 11, 'twelve': 12, 'thirteen': 13,
    'fourteen': 14, 'fifteen': 15, 'sixteen': 16, 'seventeen': 17, 'eighteen': 18,
    'nineteen': 19, 'twenty': 20, 'twenty-two': 22, 'thirty-one': 31,
}

fails = []
checked = [0]


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def as_int(token):
    token = token.strip()
    if token.isdigit():
        return int(token)
    key = token.lower()
    if key in WORDS:
        return WORDS[key]
    raise SystemExit(f"check-doc-counts: {token!r} is neither a number nor a word this check knows")


def claim(path, pattern, tree, what):
    """The doc states numbers; the tree gives numbers; they must be the same ones in the same order."""
    checked[0] += 1
    text = read(path)
    m = re.search(pattern, text)
    name = os.path.basename(path)
    if not m:
        fails.append(f"{name}: no longer states {what}, so this check cannot verify it. Restore the "
                     f"sentence or drop the claim from this check on purpose")
        return
    doc_nums = [as_int(g) for g in m.groups() if g is not None]
    tree_nums = list(tree)
    if doc_nums != tree_nums:
        fails.append(f"{name}: says {doc_nums} for {what}; the tree gives {tree_nums}")


def aosp_contract():
    src = read(AOSP)
    defined = re.findall(r'(?m)^(host_[a-z0-9_]+)\(\)', src)
    # Not contract functions: the gate itself, the printer every open question goes through, and the
    # alias that exists so a set can call the watchdog reader by its old name.
    skip = {'host_profile_ready', 'host_open_question', 'host_watchdogs_record'}
    contract = [f for f in defined if f not in skip]
    open_names = re.search(r'OPEN="([^"]*)"', src).group(1).split()
    unknown = [n for n in open_names if n not in contract]
    if unknown:
        fails.append(f"aosp.sh: OPEN names {unknown}, which are not functions it defines")
    answered = [f for f in contract if f not in open_names]
    return contract, answered, open_names


def count_glob(rel, suffix='.py'):
    return len(glob.glob(os.path.join(ROOT, rel, '*' + suffix)))


def count_overlays():
    return len([d for d in glob.glob(os.path.join(ROOT, 'switcher', 'overlays', '*')) if os.path.isdir(d)])


def count_named_overlays():
    names = [os.path.basename(d) for d in glob.glob(os.path.join(ROOT, 'switcher', 'overlays', '*'))
             if os.path.isdir(d)]
    return len([n for n in names if re.search(r'oneui|samsung|sec', n, re.I)])


def samsung_patchers():
    """The patchers that name a Samsung, One UI or sec. surface. One list, used for the count and for
    the reverse check, so the two cannot disagree about the same tree (they did: the count came from
    glob and saw an untracked file that git grep did not)."""
    pattern = re.compile(r'com\.samsung|com\.sec\.|sec\.android|oneui')
    names = []
    for path in sorted(glob.glob(os.path.join(ROOT, 'switcher', 'patches', '*.py'))):
        if pattern.search(read(path)):
            names.append(os.path.basename(path).removesuffix('.py'))
    return names


def count_smali():
    out = subprocess.run(['git', '-C', ROOT, 'ls-files', 'switcher/patches/*.smali'],
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f"check-doc-counts: git ls-files failed: {out.stderr.strip()}")
    return len([l for l in out.stdout.splitlines() if l.strip()])


def count_images():
    src = read(os.path.join(ROOT, 'app-android', 'core', 'model', 'src', 'main', 'kotlin',
                            'com', 'fahadali', 'oneos', 'core', 'model', 'Images.kt'))
    return len(re.findall(r'(?m)^    const val ID_[A-Z0-9_]+ =', src))


def split_table(path):
    """The guest/host/neither classification, read from the table where the reading was made."""
    text = read(path)
    rows = re.findall(r'(?m)^\| `([a-z0-9_]+)` \| (One UI guest|One UI host|neither) \|', text)
    tally = {'One UI guest': [], 'One UI host': [], 'neither': []}
    for name, side in rows:
        tally[side].append(name)
    return tally


def table_names(path, heading):
    """Names in the first column of the table under a given heading, and nothing else in the file."""
    text = read(path)
    start = text.find(heading)
    if start < 0:
        fails.append(f"{os.path.basename(path)}: no section {heading!r}, so its table cannot be checked")
        return []
    end = text.find('\n## ', start + len(heading))
    section = text[start:end if end > 0 else len(text)]
    return re.findall(r'(?m)^\| `([a-z0-9_]+)` \|', section)


def reverse(where, what, tree_names, doc_names):
    """The other direction: the doc claims to name every one of these, so a name the tree has and the
    doc does not is a failure. Only used where the doc claims exhaustiveness - a list or a total -
    because a doc that never promised to name every file should not be held to naming them."""
    checked[0] += 1
    missing = sorted(set(tree_names) - set(doc_names))
    if missing:
        fails.append(f"{where}: the tree has {len(tree_names)} {what} and the doc names "
                     f"{len(set(tree_names) & set(doc_names))}; not named: {missing}")


def main():
    contract, answered, open_names = aosp_contract()
    patchers = count_glob('switcher/patches')
    samsung_names = samsung_patchers()
    samsung = len(samsung_names)
    overlays = count_overlays()
    named_overlays = count_named_overlays()
    smali = count_smali()
    images = count_images()
    tally = split_table(DOC)
    overlay_dirs = [os.path.basename(d) for d in glob.glob(os.path.join(ROOT, 'switcher', 'overlays', '*'))
                    if os.path.isdir(d) and re.search(r'oneui|samsung|sec', os.path.basename(d), re.I)]

    # aosp.sh against MATRIX.md, which is the line that drifted.
    claim(MATRIX, r'(\d+) of (\d+) functions answered', [len(answered), len(contract)],
          'the contract functions answered')
    claim(MATRIX, r'(\d+) named open questions', [len(open_names)], 'the open questions')

    # the same numbers as prose in port-surface.md, which quotes MATRIX.md and restates them.
    claim(DOC, r'That list is \*\*(\w+)\*\* functions', [len(open_names)], 'the open-question count')
    claim(DOC, r'defines (\w+) contract functions and answers (\w+) of them',
          [len(contract), len(answered)], 'the contract functions and the ones answered')
    claim(DOC, r'the other (\w+) print an open\s+question', [len(open_names)], 'the open questions')

    # the OPEN string in the doc has to be aosp.sh's own, character for character.
    checked[0] += 1
    doc_open = re.search(r'OPEN="([^"]+)"', read(DOC))
    if not doc_open:
        fails.append('port-surface.md: the OPEN list is no longer quoted; the doc no longer shows '
                     'what aosp.sh refuses on')
    elif doc_open.group(1) != ' '.join(open_names):
        fails.append('port-surface.md: the quoted OPEN list differs from aosp.sh: '
                     f'{len(doc_open.group(1).split())} names in the doc, {len(open_names)} in the script')

    # the counts in the map's own table.
    claim(DOC, r'Patcher scripts under `switcher/patches/` \| (\d+) \|', [patchers], 'the patcher scripts')
    claim(DOC, r'naming a Samsung, One UI or `sec\.` package \| (\d+) \|', [samsung],
          'the patchers naming a Samsung surface')
    claim(DOC, r'Overlay directories under `switcher/overlays/` \| (\d+) \|', [overlays], 'the overlays')
    claim(DOC, r'named for One UI or Samsung \| (\d+) \(', [named_overlays], 'the named overlays')
    claim(DOC, r'Smali patch files carried in the tree \| (\d+) \|', [smali], 'the smali patch files')
    claim(DOC, r'\*\*(\d+) of (\d+) patchers and (\d+) of (\d+) overlays name a surface',
          [samsung, patchers, named_overlays, overlays], 'the Samsung-naming share')
    claim(DOC, r'(\d+) systems \(`Images\.kt`, (\d+) `ID_\*`', [images, images],
          'the images in Images.kt')

    # the split, which is a reading: the table is the reading, the prose is the claim, and the tree
    # says every name in the table is real.
    guest, host, neither = tally['One UI guest'], tally['One UI host'], tally['neither']
    claim(DOC, r'The split is (\d+) / (\d+) / (\d+)', [len(guest), len(host), len(neither)],
          'the guest / host / neither split')
    claim(DOC, r'([\w-]+) of the thirty-one exist\s+because \*\*the guest\*\* is One UI',
          [len(guest)], 'the guest-side patchers')
    claim(DOC, r'([\w-]+) exist\s+because \*\*the host\*\* is One UI', [len(host)], 'the host-side patchers')
    for name in guest + host + neither:
        checked[0] += 1
        if not os.path.exists(os.path.join(ROOT, 'switcher', 'patches', name + '.py')):
            fails.append(f'port-surface.md: the split table names {name}, which is not a file in '
                         f'switcher/patches/')

    # and the pruning doc, which classifies the guest-side twenty-two one at a time.
    drops = table_names(PRUNE, '## The nineteen that drop')
    undecided = table_names(PRUNE, '## The three the tree cannot settle')
    claim(PRUNE, r'([\w-]+) of the ([\w-]+) drop', [len(drops), len(guest)], 'the patchers that drop')
    claim(PRUNE, r'## The (\w+) the tree cannot settle', [len(undecided)], 'the undecided patchers')
    claim(PRUNE, r'all ([\w-]+) go, and the ([\w-]+) host-side patchers go',
          [len(guest), len(host)], 'the patchers that go under a GSI guest on a non-Samsung host')
    claim(PRUNE, r'\*\*([\w-]+) carry over\*\*', [len(neither)], 'the patchers that carry over')
    # the reverse direction, for the three sets these docs claim to name in full.
    reverse('port-surface.md', 'patchers naming a Samsung surface', samsung_names, guest + host + neither)
    doc_text = read(DOC)
    # a word boundary, not a substring: host_watchdogs is a prefix of host_watchdogs_record, and a
    # mention of the alias is not a mention of the function the sheet has to name.
    reverse('port-surface.md', 'contract functions in aosp.sh', contract,
            [f for f in contract if re.search(r'\b' + re.escape(f) + r'\b', doc_text)])
    for name in drops + undecided:
        checked[0] += 1
        if not os.path.exists(os.path.join(ROOT, 'switcher', 'patches', name + '.py')):
            fails.append(f'guest-patcher-pruning.md: names {name}, which is not a file in '
                         f'switcher/patches/')
    checked[0] += 1
    missing = sorted(set(guest) - set(drops) - set(undecided))
    extra = sorted((set(drops) | set(undecided)) - set(guest))
    if missing or extra:
        fails.append('guest-patcher-pruning.md and port-surface.md disagree about which patchers are '
                     f'guest-side: {len(guest)} guest-side there, {len(drops) + len(undecided)} here'
                     + (f'; only in the split: {missing}' if missing else '')
                     + (f'; only in the pruning doc: {extra}' if extra else ''))

    # the overlays the docs name have to be directories. Read out of the prose and the table rather
    # than matched against a list of the six: a name this check already knows cannot catch a wrong
    # name, and a wrong name is exactly what this is for (fold_oneui95_framework was in a draft).
    named_in_doc = re.search(r'named for One UI or Samsung \| \d+ \(([^)]*)\)', read(DOC))
    if not named_in_doc:
        fails.append('port-surface.md: the cell listing the named overlays is gone, so their names '
                     'cannot be checked')
        doc_overlays = []
    else:
        doc_overlays = re.findall(r'`([A-Za-z0-9_.-]+)`', named_in_doc.group(1))
    table_overlays = table_names(PRUNE, '## The six overlays')
    for name in sorted(set(doc_overlays) | set(table_overlays)):
        checked[0] += 1
        if not os.path.isdir(os.path.join(ROOT, 'switcher', 'overlays', name)):
            fails.append(f'the docs name the overlay {name}, which is not a directory under '
                         f'switcher/overlays/')
    reverse('port-surface.md', 'overlays named for One UI or Samsung', overlay_dirs, doc_overlays)
    reverse('guest-patcher-pruning.md', 'overlays named for One UI or Samsung', overlay_dirs, table_overlays)
    checked[0] += 1
    if len(table_overlays) != len(doc_overlays):
        fails.append(f'the pruning doc lists {len(table_overlays)} overlays and port-surface.md names '
                     f'{len(doc_overlays)}')

    print(f"doc counts: {checked[0]} claims checked against the tree")
    if fails:
        print('\n'.join(fails))
        return 1
    print("every documented count is the one the tree produces")
    return 0


if __name__ == '__main__':
    sys.exit(main())
