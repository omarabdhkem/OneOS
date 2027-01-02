#!/usr/bin/env python3
"""Syntax-check the session scripts and every sh -c or su -c script embedded in them, at every
nesting level, with dash and busybox sh. Usage: scripts/check-shell.py switcher/assets/*.sh
(run 44: a quote in a comment inside the UI activator string passed dash -n on the file
but broke the activator itself).

Who runs it: scripts/check.sh --shell.
"""
import re, subprocess, sys, os, tempfile
IDIOM = "\"'\"'"      # the four characters that close, quote and reopen a single-quoted body
def dq_unescape(s):
    out=[];i=0
    while i<len(s):
        c=s[i]
        if c=='\\' and i+1<len(s) and s[i+1] in '"$`\\\n':
            if s[i+1]!='\n': out.append(s[i+1])
            i+=2; continue
        out.append(c); i+=1
    return ''.join(out)
def extract(text):
    # find  sh -c "<body>"  and  sh -c '<body>', and su -c the same way: a
    # single-quoted su -c body is where an apostrophe in a comment closes the
    # quote and hands the rest of the script to the shell as nonsense
    # (scripts/pull-run-logs.sh, 2026-10-31). Reading the body as the shell
    # would catches it: what follows the stray quote no longer parses.
    res=[]
    for m in re.finditer(r'(?:sh|su) -c (["\'])', text):
        q=m.group(1); i=m.end(); j=i
        if q=="'":
            # The standard way to put a single quote inside a single-quoted body is to close the
            # quote, emit a quoted quote, and reopen: 'A'"'"'B'. Read literally that is three
            # segments, and stopping at the first close truncated a body mid-loop: the
            # `for m in ... do` inside guest_start.sh read as an unterminated loop that is not
            # there, which is the finding this check printed before the idiom was understood.
            parts=[]; start=i
            while True:
                j=text.find("'",start)
                if j<0: break
                parts.append(text[start:j])
                if text[j+1:j+5] == IDIOM:
                    parts.append("'"); start=j+5; continue
                break
            if j<0: continue
            # A stray apostrophe inside the body closes it early, and what the
            # shell then gets is the rest of the file as commands. The prefix
            # up to that quote usually still parses (a truncated script ending
            # in a comment does), so -n alone never sees it: check instead that
            # the body ends where an embedded script may end, which is at the
            # outer string's own quote or at the end of the command.
            nxt=text[j+1:j+2]
            if nxt not in ('"', '', '\n', ' ', '\t', ';', ')', '|', '&'):
                res.append(('!', "body closes early at an apostrophe (next character "
                                 f"{nxt!r}): a quote in a comment or word inside it ends the script",
                            m.start()))
                continue
            # A single-quoted body is usually nested in an outer double-quoted
            # string (adb shell "su -c '...'"), so it still carries that
            # context's backslash escapes; the shell sees them undone. On a
            # body that is not nested there is nothing to undo.
            res.append(("'",dq_unescape("".join(parts)),m.start())); continue
        while j<len(text):
            if text[j]=='\\': j+=2; continue
            if text[j]=='"': break
            j+=1
        res.append(('"',text[i:j],m.start()))
    return res
# The probe's rows are not sh -c: each body is the third argument of a line
# like `run <id> <timeout> '<body>'` (switcher/hosts/probe.sh). Until this ran
# over them, the script that runs on the tester's phone was the one file whose
# bodies no checker had parsed: a broken `run` body printed "all parse".
RUN = re.compile(r"(?m)^[ \t]*run[ \t]+[A-Za-z0-9_.-]+[ \t]+[0-9]+[ \t]+'")
def extract_run(text):
    res=[]
    for m in RUN.finditer(text):
        parts=[]; start=m.end(); j=start
        while True:
            j=text.find("'",start)
            if j<0: break
            parts.append(text[start:j])
            if text[j+1:j+5]==IDIOM:
                parts.append("'"); start=j+5; continue
            break
        if j<0:
            res.append(('!',"a run body opens and never closes",m.start())); continue
        nxt=text[j+1:j+2]
        if nxt not in ('"','','\n',' ','\t',';',')','|','&'):
            res.append(('!',"body closes early at an apostrophe (next character "
                             f"{nxt!r}): a quote in a comment or word inside it ends the script",
                        m.start())); continue
        # No dq_unescape here: a run body is a plain single-quoted argument in a
        # script file, not a body nested in an outer double-quoted string, so the
        # backslashes in it are the body's own. Undoing them turned the sed
        # expression in probe.sh's apex.list row into a body dash cannot parse.
        res.append(("'","".join(parts),m.start()))
    return res

used=set(); missing=set()
def check(body,label,depth,fails,total):
    total[0]+=1
    with tempfile.NamedTemporaryFile('w',suffix='.sh',delete=False) as f: f.write(body); fn=f.name
    for sh in (['dash','-n',fn],['busybox','sh','-n',fn]):
        try:
            r=subprocess.run(sh,capture_output=True,text=True)
        except OSError:
            # A machine without busybox is not a machine where every body parses. Say which
            # shells ran, so the summary cannot be read as coverage it did not have.
            missing.add(sh[0]); continue
        used.add(sh[0])
        if r.returncode: fails.append(f"{label} depth{depth} [{sh[0]}]: {r.stderr.strip()[:200]}")
    os.unlink(fn)
    for q,b,pos in extract(body):
        if q=='!':
            fails.append(f"{label}@{pos}: {b}"); continue
        inner = dq_unescape(b) if q=='"' else b
        # outer variables appear as $NAME: harmless for -n
        check(inner,label+f"@{pos}",depth+1,fails,total)
fails=[];total=[0]
# No arguments: every session script (0.4.38: run without any, it checked nothing and said all parse,
# while a quote in a comment had cut the UI activator short, F8U test11).
_here = os.path.dirname(os.path.abspath(__file__))
paths = [a for a in sys.argv[1:] if not a.startswith('--')] or sorted(__import__('glob').glob(os.path.join(_here, '..', 'switcher', 'assets', '*.sh'))) + [
    os.path.join(_here, '..', 'app-android', 'app', 'src', 'full', 'assets', 'root', 'oneos_root.sh'),
    # the script a tester runs on the phone: its row bodies are the only part of
    # the host work that ships as shell nobody parses
    os.path.join(_here, '..', 'switcher', 'hosts', 'probe.sh')]
for p in paths:
    t=open(p).read()
    for q,b,pos in extract(t)+extract_run(t):
        line=t.count('\n',0,pos)+1
        if q=='!':
            fails.append(f"{os.path.basename(p)}:{line}: {b}"); continue
        inner = dq_unescape(b) if q=='"' else b
        check(inner,f"{os.path.basename(p)}:{line}",1,fails,total)
if '--self-test' in sys.argv:
    # Two bodies through the same extractor and the same shells: one that parses,
    # one with an unterminated if. The second is the case that printed "all parse"
    # before extract_run existed, so this fails if the extractor ever stops seeing
    # run bodies.
    cases = [("a run body that parses", "run x 10 'id; echo ok'\n", False),
             ("a run body with an unterminated if", 'run y 10 \'if [ -n "$v" ]; then echo y\'\n', True)]
    st_fails=[]; st_total=[0]
    for name, text, want_fail in cases:
        bodies = extract_run(text)
        if len(bodies) != 1:
            sys.exit(f"check-shell self-test: {name}: the extractor found {len(bodies)} bodies, expected 1")
        before = len(st_fails)
        check(bodies[0][1], name, 1, st_fails, st_total)
        got_fail = len(st_fails) > before
        if got_fail != want_fail:
            sys.exit(f"check-shell self-test: {name}: failure reported={got_fail}, expected {want_fail}")
    print("check-shell self-test: a run body is extracted and checked, and a broken one fails")
    sys.exit(0)

shells = ", ".join(sorted(used)) or "none"
if total[0] and not used:
    sys.exit(f"check-shell: neither dash nor busybox sh could be run (missing: {', '.join(sorted(missing))})")
print(f"embedded scripts checked: {total[0]}, in {shells}"
      + (f" (not available here: {', '.join(sorted(missing))})" if missing else ""))
print("\n".join(fails) if fails else "all parse")
sys.exit(1 if fails else 0)
