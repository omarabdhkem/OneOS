"""Every method/field reference to a class defined in this smali tree must resolve in it (or its supers/interfaces outside it).

Who runs it: nothing yet. It needs no toolchain and no build, only a smali tree on disk, so it
can run wherever that tree is.

What it can and cannot see, measured on switcher/patches: 50 classes, 1724 references into classes
the tree defines, 1723 of them resolved inside the tree, 1 resolved only through a superclass that
is outside it and therefore unverified, 0 unresolved. Every run prints those three counts, because
a green from a partial tree carries a blind spot and the size of it should travel with the result
rather than sit in this header.

An invoke-static of a method that does not exist on a class the tree defines is reported as
unresolved only when the member cannot be inherited from outside; when the class extends something
outside the tree it lands in the unverified count instead. invoke-direct and <init> are always
checked strictly.
Usage: check-smali-refs.py <smali-root>"""
import os, re, sys
root = sys.argv[1]
classes = {}
REF = re.compile(r"(L[^;\s]+;)->([^\s(:]+)(\([^)]*\)\S+|:\S+)")
for d, _, fs in os.walk(root):
    for f in fs:
        if not f.endswith(".smali"): continue
        t = open(os.path.join(d, f), errors="replace").read()
        m = re.match(r"\.class[^\n]* (L[^;]+;)", t)
        if not m: continue
        sup = re.search(r"^\.super (L[^;]+;)", t, re.M)
        ifs = re.findall(r"^\.implements (L[^;]+;)", t, re.M)
        meths = set(re.findall(r"^\.method[^\n]* (\S+\([^)]*\)\S+)$", t, re.M))
        flds = set(re.findall(r"^\.field[^\n]* ([^\s:]+:\S+?)(?: = .*)?$", t, re.M))
        classes[m.group(1)] = (sup.group(1) if sup else None, ifs, meths, flds, t)
blind = [0]                           # members resolved only through a class outside the tree
def has(cls, member, field, seen=None):
    seen = seen or set()
    if cls in seen: return True
    seen.add(cls)
    c = classes.get(cls)
    if c is None:
        # Leaves the tree (framework, boot class path). The member may or may not exist there, and
        # on a fragment tree most of what this sees lands here, so it is counted and reported
        # rather than passed silently: a green has to carry the size of what it could not look at.
        blind[0] += 1
        return True
    sup, ifs, meths, flds, _ = c
    if (member in flds) if field else (member in meths): return True
    if sup and has(sup, member, field, seen): return True
    return any(has(i, member, field, seen) for i in ifs) and not field or any(has(i, member, field, seen) for i in ifs)
bad = set()
unverified = []                       # the references the blind spot actually covers, not just a count
refs = 0
for cls, (_, _, _, _, t) in classes.items():
    for line in t.split("\n"):
        s = line.strip()
        if not (s.startswith("invoke-") or s[:4] in ("iget", "iput", "sget", "sput")): continue
        m = REF.search(s)
        if not m: continue
        tcls, name, rest = m.groups()
        if tcls not in classes: continue
        refs += 1
        field = rest.startswith(":")
        member = name + rest if not field else name + rest
        direct = name in ("<init>", "<clinit>") or s.startswith("invoke-direct")
        if direct and not field:
            if member not in classes[tcls][2]:
                bad.add(f"{cls} -> {tcls}->{member} (direct)")
            continue
        before = blind[0]
        ok = has(tcls, member, field)
        if ok and blind[0] > before:
            # Resolved only because the superclass is outside this tree. Print the reference, not
            # just the count: a reader can check one line, and "1 unverified" on its own reads as
            # noise right up until a real regression lands in exactly that shape.
            unverified.append(f"{cls} -> {tcls}->{member}")
        if not ok:
            bad.add(f"{cls} -> {tcls}->{member}")
for b in sorted(bad): print(b)
print(f"{len(classes)} classes read, {refs} references into this tree, {blind[0]} of them resolved "
      f"only through a class outside it and therefore unverified: those are the blind spot, and a "
      f"partial tree has more of them than a full decompile does", file=sys.stderr)
for u in unverified[:10]:
    print(f"unverified (superclass outside the tree): {u}", file=sys.stderr)
if len(unverified) > 10:
    print(f"... and {len(unverified) - 10} more unverified", file=sys.stderr)
print(f"{len(bad)} unresolved", file=sys.stderr)
# Exit non-zero on findings: without this the check printed them and returned 0, which a gate
# reads as a pass. A check whose exit code does not move is the same as no check.
sys.exit(1 if bad else 0)
