#!/usr/bin/env python3
"""Test scripts/host-table.py against a jar built here, with the real dexdump and d8.

Usage: scripts/test-host-table.py
Needs javac (JDK 17+), d8 and dexdump from the Android SDK build-tools. Exit 2 with the reason when
they are missing, the way the other toolchain-bound tests do: a skip has to say so.

What it proves, in the order the failures matter:

1. the table is produced from a jar that is not a phone's - so the off-device path works at all;
2. the identity line carries the jar's own sha256, which is the only thing tying a table to the jar
   probe.sh recorded;
3. the rows are the interface's methods with their transaction codes, in the shape the patchers read;
4. an interface that is not in the jar fails closed: nothing on stdout, the name on stderr, exit 1.
   aidl-table.py alone prints a comment and exits 0 for that, and a caller redirecting to a file
   would keep a table that is missing a whole interface.
"""
import glob
import hashlib
import os
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOST_TABLE = os.path.join(HERE, 'host-table.py')

JAVA = """package android.hardware;

public interface ITestService {
    void ping();
    String echo(String in);

    class Stub {
        public static final int TRANSACTION_ping = 1;
        public static final int TRANSACTION_echo = 2;

        public static class Proxy {
            public void ping() { }
            public String echo(String in) { return in; }
        }
    }
}
"""


def find_javac():
    home = os.environ.get('JAVA_HOME')
    if home and os.path.isfile(os.path.join(home, 'bin', 'javac')):
        return os.path.join(home, 'bin', 'javac')
    for d in os.environ.get('PATH', '').split(os.pathsep):
        p = os.path.join(d, 'javac')
        if os.path.isfile(p):
            return p
    return None


def find_build_tool(name):
    home = os.environ.get('ANDROID_HOME') or os.environ.get('ANDROID_SDK_ROOT') or '/opt/android-sdk'
    found = sorted(glob.glob(os.path.join(home, 'build-tools', '*', name)))
    return found[-1] if found else None


def main():
    javac, d8, dexdump = find_javac(), find_build_tool('d8'), find_build_tool('dexdump')
    missing = [n for n, p in (('javac', javac), ('d8', d8), ('dexdump', dexdump)) if not p]
    if missing:
        print(f"host-table test: skipped, no {', '.join(missing)} (set JAVA_HOME and ANDROID_HOME)")
        return 2

    fails = []
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, 'src', 'android', 'hardware')
        os.makedirs(src)
        with open(os.path.join(src, 'ITestService.java'), 'w') as f:
            f.write(JAVA)
        classes = os.path.join(tmp, 'classes')
        os.makedirs(classes)
        r = subprocess.run([javac, '-d', classes, os.path.join(src, 'ITestService.java')],
                           capture_output=True, text=True)
        if r.returncode:
            print(r.stderr)
            return 1
        dex = os.path.join(tmp, 'dex')
        os.makedirs(dex)
        r = subprocess.run([d8, '--min-api', '31', '--output', dex] +
                           glob.glob(os.path.join(classes, 'android', 'hardware', '*.class')),
                           capture_output=True, text=True)
        if r.returncode:
            print(r.stderr)
            return 1
        jar = os.path.join(tmp, 'test.jar')
        with zipfile.ZipFile(jar, 'w') as z:
            z.write(os.path.join(dex, 'classes.dex'), 'classes.dex')
        digest = hashlib.sha256(open(jar, 'rb').read()).hexdigest()

        env = dict(os.environ, DEXDUMP=dexdump)
        r = subprocess.run([sys.executable, HOST_TABLE, jar, 'android.hardware.ITestService'],
                           capture_output=True, text=True, env=env)
        if r.returncode != 0:
            fails.append(f"a jar built here did not produce a table: {r.stderr.strip()[:300]}")
        else:
            out = r.stdout
            if f"sha256={digest}" not in out:
                fails.append("the identity line does not carry the jar's sha256, so a table cannot be "
                             "tied to the jar probe.sh recorded")
            if "android.hardware.ITestService ping 1 ()V" not in out:
                fails.append("the ping row is missing or wrong")
            if "android.hardware.ITestService echo 2 (Ljava/lang/String;)Ljava/lang/String;" not in out:
                fails.append("the echo row is missing or wrong")

        r = subprocess.run([sys.executable, HOST_TABLE, jar, 'android.hardware.INotThere'],
                           capture_output=True, text=True, env=env)
        if r.returncode == 0:
            fails.append("an interface that is not in the jar produced a table and exit 0")
        elif r.stdout.strip():
            fails.append("an interface that is not in the jar still wrote to stdout, so a caller "
                         "redirecting to a file keeps a table missing that interface")
        elif 'INotThere' not in r.stderr:
            fails.append("the failure does not name the interface that was missing")

    if fails:
        print('\n'.join(fails))
        return 1
    print("host-table: a jar built here becomes a table with its sha256, and a missing interface "
          "fails closed")
    return 0


if __name__ == '__main__':
    sys.exit(main())
