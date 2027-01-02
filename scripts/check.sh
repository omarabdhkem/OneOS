#!/usr/bin/env bash
#
# The gate, in the order CI runs it, and the only definition of each step.
#
# Four workflows used to carry the steps themselves: commit-identity.yml had the
# identity call plus the case that strips an all-zero base, shell-definitions.yml
# and image-mirror.yml each had one python call, and app-tests.yml had the gradle
# invocation. That is four places a step can be edited, and a local run that
# agrees with none of them. They call this file now.
#
# Usage:
#   scripts/check.sh              identity, then the shell checks: the last
#                                 definition of a function, every embedded sh -c
#                                 body, a # line inside a double-quoted string, the
#                                 smali references the patches make, the check
#                                 scripts' own callers, the device table, the
#                                 three session-file lists, and the committed
#                                 smali trees. All of them run anywhere, with no
#                                 network; the smali one needs a JDK and an
#                                 android.jar, and says so on its own line when
#                                 they are missing instead of passing quietly.
#   scripts/check.sh --identity   one step, for the workflow that shows it alone
#   scripts/check.sh --shell
#   scripts/check.sh --docs       the counts the docs state, against the numbers the tree
#                                 produces: MATRIX.md's function counts, the map's patchers,
#                                 overlays, smali files and images, the guest/host split, and
#                                 the pruning doc's three lists. No network, no toolchain.
#   scripts/check.sh --session-files
#                                 the three session-file lists, alone: what
#                                 session-files.yml runs, so the workflow and the
#                                 local gate are one definition rather than two
#   scripts/check.sh --images     the mirror check: a network check, weekly and
#                                 on demand, not on a pull request
#   scripts/check.sh --app-tests  the Kotlin suite, then the dt2s smali against
#                                 its source. Needs JDK 21 and the Android SDK,
#                                 and refuses without CHECK_HAVE_ANDROID=1
#
# A green here is a claim, and the duration is the evidence. The app-tests step
# now says whether the suite ran or was restored from the Gradle build cache,
# because both print the same green tick: run 53181617718 executed the suite in
# 8m51s, and run 53183460645 restored it in 25s. Same workflow, same conclusion,
# different meaning - if a run is fast, read the line before believing it.
#
# What this does not do: build the APK, sign anything, or reach the network
# outside --images. Those belong to the workflows that have the credentials and
# the toolchains, and they stay there.
set -euo pipefail

mode=full
case "${1:-}" in
    "") ;;
    --identity) mode=identity ;;
    --shell) mode=shell ;;
    --docs) mode=docs ;;
    --session-files) mode=session-files ;;
    --images) mode=images ;;
    --app-tests) mode=app-tests ;;
    *)
        echo "usage: $0 [--identity|--shell|--docs|--session-files|--images|--app-tests]" >&2
        exit 2
        ;;
esac

cd "$(dirname "$0")/.."

step() {
    printf '\n== %s\n' "$1"
}

# A push reports an all-zero base, and a base of all zeros is not a commit: the
# check would try to resolve it and refuse for the wrong reason. The workflow
# used to strip it in a case of its own; it lives here now.
case "${COMMIT_IDENTITY_BASE:-}" in
    ''|0000000000000000000000000000000000000000) unset COMMIT_IDENTITY_BASE || true ;;
esac

identity() {
    step "commit identity: every commit in the range being pushed is authored by the owner"
    python3 scripts/check-commit-identity.py
    step "commit identity: the check itself refuses a stranger and reports an empty range"
    # The check passes on an empty range, and an empty range is what a caller
    # gets by accident when the base resolves to HEAD. So it is tested rather
    # than trusted: three throwaway repositories, a stranger's commit, the
    # owner's, and an empty range.
    python3 scripts/test-check-commit-identity.py
}

shell_definitions() {
    step "shell definitions: the last definition of a sourced function is the intended one"
    python3 scripts/check-shell-definitions.py
    step "shell syntax: every sh -c and su -c body in the session scripts parses, at every depth"
    python3 scripts/check-shell.py
    step "shell syntax: the check sees a probe run body, and a broken one fails"
    python3 scripts/check-shell.py --self-test
    step "quoted comments: a # line inside a double-quoted string is not a comment"
    python3 scripts/check-quoted-comments.py
    step "smali references: a call into a class the patches define reaches a method it has"
    python3 scripts/check-smali-refs.py switcher/patches
    step "tool callers: every check script says who runs it, and that caller mentions it"
    python3 scripts/check-tool-callers.py
    step "generated data: the device table and its tarball agree with the profiles"
    python3 scripts/check-generated-data.py
}

# The three hand-edited lists that name the session scripts. Their own workflow ran this by calling
# the script directly, which meant `./scripts/check.sh` never ran it: a check in CI and not in the
# gate is two definitions of one step, and only one of them was being kept.
session_files() {
    step "session files: the three lists agree, and every host_* call resolves"
    python3 scripts/check-session-file-lists.py
}

# A number in a doc is a claim about the tree, and nothing counted them: MATRIX.md said "4 of 13
# functions written, 9 named open questions" while aosp.sh defined twenty and answered nine, and
# port-surface.md quoted it as fact. Counted here, from the tree, failing with both numbers.
doc_counts() {
    step "doc counts: every number the docs state is the number the tree produces"
    python3 scripts/check-doc-counts.py
}

if [ "$mode" = identity ]; then
    identity
    exit 0
fi

if [ "$mode" = shell ]; then
    shell_definitions
    exit 0
fi

if [ "$mode" = docs ]; then
    doc_counts
    exit 0
fi

if [ "$mode" = session-files ]; then
    session_files
    exit 0
fi

if [ "$mode" = images ]; then
    step "image mirror: every image link answers"
    python3 scripts/check-image-mirror.py
    exit 0
fi

if [ "$mode" = app-tests ]; then
    step "app tests: the three modules that have tests"
    # A skip here would be the failure this repository spent the morning finding:
    # a green run that tested nothing. So the toolchain is a precondition, named,
    # and its absence is a failure with the reason rather than a quiet pass.
    if [ "${CHECK_HAVE_ANDROID:-0}" != "1" ]; then
        echo "the app tests need JDK 21 and the Android SDK (platforms;android-37.0)." >&2
        echo "Set CHECK_HAVE_ANDROID=1 on a machine that has both; the app-tests workflow sets it." >&2
        exit 1
    fi
    command -v java >/dev/null 2>&1 || { echo "CHECK_HAVE_ANDROID=1 but there is no java on PATH" >&2; exit 1; }
    if [ -z "${ANDROID_HOME:-}" ] && [ -z "${ANDROID_SDK_ROOT:-}" ]; then
        echo "CHECK_HAVE_ANDROID=1 but neither ANDROID_HOME nor ANDROID_SDK_ROOT is set" >&2
        exit 1
    fi
    log=$(mktemp)
    rc=0
    ( cd app-android && ./gradlew --no-daemon --stacktrace --console=plain \
        :core:model:test :core:safety:test :core:root:test ) 2>&1 | tee "$log" || rc=$?
    # app-android/gradle.properties sets org.gradle.caching=true and setup-java keeps
    # ~/.gradle/caches/build-cache-1 between runs, so a green here can mean "the suite ran" or
    # "the inputs matched a run that ran". Say which, every time: a restored result that reads as
    # a run is the misleading green this repository spent the day on. Neither line printing is a
    # failure, because going quiet is exactly how the misleading green comes back.
    # The test tasks themselves: `test`, `testDebugUnitTest`, `testReleaseUnitTest`. Not
    # `testClasses` or `compileTestKotlin`, which also carry "test" in their name and would
    # inflate the count into a report nobody can read.
    testline='^> Task :core:(model|safety|root):(test|test[A-Z][A-Za-z]*UnitTest)( |$)'
    total=$(grep -cE "$testline" "$log" || true)
    restored=$(grep -E "$testline" "$log" | grep -cE '(FROM-CACHE|UP-TO-DATE)' || true)
    if [ "$total" -eq 0 ]; then
        echo "app tests: no test task line in the gradle output, so this run cannot say whether the" >&2
        echo "tests ran. Gradle changed its output format, or the task names moved; fix this before" >&2
        echo "trusting a green run." >&2
        rm -f "$log"
        exit 1
    elif [ "$restored" -eq 0 ]; then
        echo "app tests: executed in this run ($total test task(s))"
    elif [ "$restored" -eq "$total" ]; then
        echo "app tests: test results restored from the build cache - the inputs are unchanged since"
        echo "the run that executed them. This green does not mean the suite ran now."
    else
        echo "app tests: $((total - restored)) of $total test tasks executed in this run, the rest"
        echo "restored from the build cache"
    fi
    if [ "$rc" -ne 0 ]; then
        rm -f "$log"
        exit "$rc"
    fi
    step "host tables: a jar built here becomes a table with its sha256, and a missing interface fails closed"
    rc=0
    python3 scripts/test-host-table.py || rc=$?
    case "$rc" in
        0) ;;
        2) printf '  skipped, and the line above says why\n' ;;
        *) exit "$rc" ;;
    esac
    step "generated smali: every committed smali tree is still what its source compiles to"
    # A skip (exit 2) is named and does not fail the run: the toolchain this needs is the same one
    # the tests above just used, so a skip here means something the output already said out loud.
    rc=0
    python3 scripts/check-generated-smali.py || rc=$?
    case "$rc" in
        0) ;;
        2) printf '  skipped, and the line above says why\n' ;;
        *) exit "$rc" ;;
    esac
    exit 0
fi

identity
shell_definitions
doc_counts
session_files

# The committed smali trees. This one compiles the Java sources it compares against, so it is the only
# check in this mode that needs a JDK and an android.jar - and it used to live only in --app-tests,
# which meant `./scripts/check.sh` passed on a tree whose committed smali no longer matched its
# source. A check that runs in one mode and not the mode people type is the same fault as one that
# runs in CI and not in the gate.
#
# When the toolchain is absent it skips with its reason on its own line, and this prints the second
# line: a green has to name what it did not cover, in the same words the app-tests step uses for a
# restored suite.
step "generated smali: every committed smali tree is still what its source compiles to"
rc=0
python3 scripts/check-generated-smali.py || rc=$?
case "$rc" in
    0) ;;
    2) printf '  this green did not cover the smali trees: the line above says what was missing\n' ;;
    *) exit "$rc" ;;
esac

printf '\nnote: the app tests are a separate mode (--app-tests) because they need JDK 21 and the\n'
printf 'Android SDK. They are not run here, and this line is the record that they were not.\n'
