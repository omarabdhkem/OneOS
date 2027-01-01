#!/usr/bin/env python3
"""Every committed smali tree that a generator writes must still be what its source compiles to.

Two of them so far, both from `dt2s/build.sh`, which compiles Java with javac and d8 and turns the dex
back into smali with apktool: `fold8-pixel/dt2s/smali` from `dt2s/src`, and `pixel-launcher/smali-add`
from `pixel-launcher/src`.
Nothing regenerates it on a build, so it can drift from the source silently, and it is installed
into SystemUI on a shipped channel (`fold8-pixel/build-systemui.py`, `pixel-bar`, `pixel-launcher`).
A helper that is stale or hand-edited there is a crash on a phone, not in a test.

What this compares, per class: the class descriptor, the superclass, and the exact set of method
and field signatures on both sides. What it does not compare: the instructions inside a method
body. Doing that needs the dex disassembled again, which needs apktool - and apktool is not fetched
by anything here either: the generators expect it at `mysticgsi/tools/apktool/apktool.jar` (a sibling
checkout that is not part of this repository) or at `$APKTOOL`. So on a machine without it neither
the generator nor this check can turn a dex back into smali, and a hand edit inside an existing
method is unchecked. That is a trade rather than an impossibility: with `APKTOOL` set, the bodies
could be compared, and until someone develops that against a real jar this check says only what it
can see.

Missing toolchain is a named skip, printed, not a silent pass: with no JDK or no android.jar the
check cannot say anything, and the output has to show that it said nothing.

Usage: scripts/check-generated-smali.py [--root DIR]
Exit 0 when the two agree, 1 when they do not, 2 on a skip with the reason named.

Who runs it: scripts/check.sh --app-tests, after the Kotlin suite.
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile

# (sources, committed smali, the generator, and which compiled classes are the shipped ones)
# `keep` matters where the source set is larger than the artifact: ohaptics compiles against stub
# classes that are never shipped, so the stub classes are not expected in the smali directory.
PAIRS = [
    (["switcher/patches/fold8-pixel/dt2s/src"], "switcher/patches/fold8-pixel/dt2s/smali",
     "dt2s/build.sh", r"^Loneos/sysui/"),
    (["switcher/patches/pixel-launcher/src"], "switcher/patches/pixel-launcher/smali-add",
     "dt2s/build.sh", r"^Loneos/launcher/"),
    (["switcher/patches/ohaptics/stubs", "switcher/patches/OneOSLinearHaptics.java"],
     "switcher/patches/ohaptics", "scripts/build-ohaptics-smali.sh", r"OneOSLinearHaptics"),
    (["switcher/patches/OneOSVivoLinearHaptics.java"], "switcher/patches/vivohaptics",
     "scripts/build-vivo-ohaptics-smali.sh", r"OneOSVivoLinearHaptics"),
]


def sdk_roots():
    for var in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        v = os.environ.get(var)
        if v:
            yield v
    yield "/opt/android-sdk"


def android_jar():
    for root in sdk_roots():
        jars = sorted(glob.glob(os.path.join(root, "platforms", "android-*", "android.jar")))
        if jars:
            return jars[-1]
    return None


def javac():
    home = os.environ.get("JAVA_HOME")
    if home and os.path.exists(os.path.join(home, "bin", "javac")):
        return os.path.join(home, "bin", "javac")
    return shutil.which("javac")


def javap():
    home = os.environ.get("JAVA_HOME")
    if home and os.path.exists(os.path.join(home, "bin", "javap")):
        return os.path.join(home, "bin", "javap")
    return shutil.which("javap")


# --- the source side: what javac made of dt2s/src -------------------------------------------------

def source_signatures(classes_dir):
    """{descriptor: (super, {methods}, {fields})} from javap -p -s over the compiled classes."""
    out = {}
    for cls in sorted(glob.glob(os.path.join(classes_dir, "**", "*.class"), recursive=True)):
        text = subprocess.run([javap(), "-p", "-s", cls], capture_output=True, text=True)
        if text.returncode != 0:
            raise SystemExit(f"javap failed on {cls}: {text.stderr.strip()[:200]}")
        lines = text.stdout.splitlines()
        head = next((l for l in lines
                     if re.match(r"(?:public |final |abstract |static )*(?:class|interface) ", l)), None)
        if head is None:
            continue
        m = re.match(r"(?:public |final |abstract |static )*(?:class|interface) ([\w.$]+)"
                     r"(?: extends ([\w.$]+))?", head)
        if not m:
            continue
        desc = "L" + m.group(1).replace(".", "/") + ";"
        # Every class has a super in smali; an interface or an anonymous class with no `extends`
        # compiles to java/lang/Object.
        sup = "L" + m.group(2).replace(".", "/") + ";" if m.group(2) else "Ljava/lang/Object;"
        methods, fields = set(), set()
        for i, line in enumerate(lines):
            if not line.startswith("    descriptor: "):
                continue
            sig = line.strip().split(": ", 1)[1]
            decl = lines[i - 1].strip() if i else ""
            if sig.startswith("("):
                before = decl.split("(")[0]
                if decl.startswith("static {}"):
                    name = "<clinit>"
                elif before.split()[-1] == m.group(1):
                    # a constructor is declared as the class name, not as a method name
                    name = "<init>"
                else:
                    name = before.split()[-1]
                methods.add(name + sig)
            elif decl.endswith(";"):
                name = decl.rstrip(";").split()[-1]
                fields.add(name + ":" + sig)
        out[desc] = (sup, methods, fields)
    return out


# --- the committed side --------------------------------------------------------------------------

def smali_signatures(root):
    out = {}
    for path in sorted(glob.glob(os.path.join(root, "**", "*.smali"), recursive=True)):
        text = open(path, encoding="utf-8", errors="replace").read()
        cls = re.search(r"^\.class[^\n]* (L[^;\s]+;)", text, re.M)
        if not cls:
            continue
        sup = re.search(r"^\.super (L[^;\s]+;)", text, re.M)
        methods = set()
        for m in re.finditer(r"^\.method[^\n]*?([^\s(]+\([^)]*\)\S+)\s*$", text, re.M):
            # d8 adds $-prefixed nest accessors for private members reached from an inner class.
            # They exist only in the dex, so they have no counterpart in the compiled .class files.
            if m.group(1).startswith("-$$Nest$"):
                continue
            methods.add(m.group(1))
        fields = set()
        for m in re.finditer(r"^\.field[^\n]*?([^\s:]+:\S+?)(?:\s*=\s*.*)?$", text, re.M):
            fields.add(m.group(1))
        out[cls.group(1)] = (sup.group(1) if sup else None, methods, fields)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    args = ap.parse_args()
    root = os.path.abspath(args.root)

    if not javac() or not javap():
        print("generated smali: skipped, no JDK (javac/javap not on PATH and JAVA_HOME unset)")
        return 2
    jar = android_jar()
    if not jar:
        print("generated smali: skipped, no android.jar under ANDROID_HOME/ANDROID_SDK_ROOT platforms")
        return 2

    rc = 0
    for srcs, smali_rel, generator, keep in PAIRS:
        rc = max(rc, check_pair(root, jar, srcs, smali_rel, generator, keep))
    return rc


def check_pair(root, jar, srcs, smali_rel, generator, keep):
    label = smali_rel.split("switcher/patches/")[-1].rstrip("/")
    for suffix in ("/smali-add", "/smali"):
        if label.endswith(suffix):
            label = label[: -len(suffix)]
    committed = smali_signatures(os.path.join(root, smali_rel))
    if not committed:
        print(f"{label} smali: no .smali files under {smali_rel}")
        return 1

    files = []
    for src in srcs:
        path = os.path.join(root, src)
        if os.path.isdir(path):
            files.extend(sorted(glob.glob(os.path.join(path, "**", "*.java"), recursive=True)))
        elif os.path.isfile(path):
            files.append(path)
    with tempfile.TemporaryDirectory() as tmp:
        if not files:
            print(f"{label} smali: no .java files under {', '.join(srcs)}")
            return 1
        r = subprocess.run([javac(), "--release", "17", "-cp", jar, "-d", tmp] + files,
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(f"{label} smali: the source does not compile:\n" + r.stderr.strip()[:2000])
            return 1
        fresh = {d: v for d, v in source_signatures(tmp).items() if re.search(keep, d)}
    for desc in committed:
        if not re.search(keep, desc):
            problems = [f"{desc}: in the committed smali and outside this pair's shipped classes "
                        f"({keep}); the pair's filter is wrong"]
            print(f"{label} smali: {problems[0]}")
            return 1

    problems = []
    for desc in sorted(set(fresh) | set(committed)):
        if desc not in committed:
            problems.append(f"{desc}: compiled from dt2s/src, missing from the committed smali")
            continue
        if desc not in fresh:
            problems.append(f"{desc}: in the committed smali, not produced by dt2s/src")
            continue
        f_sup, f_methods, f_fields = fresh[desc]
        c_sup, c_methods, c_fields = committed[desc]
        if f_sup != c_sup:
            problems.append(f"{desc}: super is {c_sup} in the smali, {f_sup} from the source")
        for name in sorted(f_methods - c_methods):
            problems.append(f"{desc}: method {name} is in the source and not in the smali")
        for name in sorted(c_methods - f_methods):
            problems.append(f"{desc}: method {name} is in the smali and not in the source")
        for name in sorted(f_fields - c_fields):
            problems.append(f"{desc}: field {name} is in the source and not in the smali")
        for name in sorted(c_fields - f_fields):
            problems.append(f"{desc}: field {name} is in the smali and not in the source")

    if problems:
        print(f"{label} smali: {len(problems)} difference(s) from the source - regenerate with "
              f"{generator} (javac, then d8, then apktool):")
        for p in problems:
            print("  " + p)
        return 1
    classes = len(fresh)
    print(f"{label} smali: {classes} class(es), {sum(len(m) for _, m, _ in fresh.values())} method "
          f"signature(s) agree with {', '.join(srcs)} (signatures only: method bodies are not compared)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
