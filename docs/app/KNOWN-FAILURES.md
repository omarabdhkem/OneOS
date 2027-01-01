# App tests: the first green run, and what came before it

**Resolved 2027-01-01. The suite passes.** First green run:
[53140184241](https://github.com/omarabdhkem/OneOS/actions/runs/53140184241) on `main`
`09011ab5`, job 164555947042 - step 5 (`gradlew test, the three modules that have tests`)
success, the XML upload skipped because nothing failed, 7m35s. The two runs on the branch that
produced it, `53138816013` (pull request) and `53138801597` (push), are green too.

Before that: 47 runs of `app-tests.yml`, all created 2027-01-01, zero successes. The counts that
started this file are from run
[53118647853](https://github.com/omarabdhkem/OneOS/actions/runs/53118647853), job
164488622038:

    :core:model:test                     398 tests, 1 failed, 1 skipped
    :core:root:testDebugUnitTest         191 tests, 65 failed, 1 skipped

This file stays after the fix, because the history below is the thing that stops "red before
this change" coming back as shorthand: the check had never passed, and three red runs after the
first two fixes are part of the record. If it goes red again, add an entry here rather than
rewriting this one.

**Whether the check becomes required is not decided here.** It was non-blocking while it had
never passed, which is a different thing from it being non-blocking now that it passes; that is
the owner's call.

**The fix is the tests, not the workflow.** The cheapest way to a green tree from here is to
exclude the failing tests from the job. That is how a suite stops existing, and it is not what
this file is for: every failure below was a real defect in the tree, and the two that are
fixed were fixed at the source.

## History of this check, and what "non-blocking" means

`app-tests.yml` was added on 2027-01-01 and its first 44 runs were all on that day, 07:34 to
12:13 UTC. None of them passed. That is a different claim from "red before the change", and the
difference is the reason this section exists:

- **The workflow never failed to run.** In every one of the 44, the setup steps succeeded -
  checkout, JDK 21, Android SDK - and the gradle step failed. Nothing was missing, no path was
  wrong, no task was absent.
- **The first runs failed for the workflow's own reason.** From 07:34 (`bc8eed0`) the job ran
  the root `./gradlew test` task, which puts `:app` in the graph and dies on the
  `io.github.tribalfs:oneui-design` 401. That was the target, not the suite, and it was fixed by
  naming the three module tasks.
- **Every run after that failed on the tests themselves**: the 65 `StageScriptTest` failures and
  the 1 `ImageGuideTest` failure above. Both were real defects in the tree. Fixing them did not
  make the suite pass: the fix for the first one added a name to a list that a third test checks,
  and that test then failed (cause 4 below). The runs at `acd77053`, `e0eff40` and `e13dea2`
  failed on that, not on the two.

So "non-required and red before this change" is true of the check and misleading about the
suite: it does not mean a suite with a green past is currently red, because until the fix it had
no past at all - zero successes in 44 runs. A merge message that cites this check should say
which of the two states it is in, never passed or regressed, and quote the run id.

## What the failures were, and what they were not

None of these were flaky, and none were environmental: each reproduced on a clean clone with
JDK 21 and SDK platform 37.0, with the message printed. That reproduction is where the text
below comes from - GitHub answers 403 to an anonymous request for a job log and 401 for its
artifact, so the CI run's own text was not readable from here.

### 1. `StageScriptTest`: 65 tests, one cause - `aosp.sh was not received`

The message, from `ok()` in `StageScriptTest.kt:109-112`, through the wrapper at `:40`:

    [dash] expected success:
    exit 2
    @@STEP files
    @@REFUSED aosp.sh was not received

The stage is prepared by sending the app's list of session files, and the root script refuses
to go on when one it expects has not arrived. The list the app sends is `RootScript.SCRIPTS`
(`core/root/src/main/kotlin/.../RootScript.kt:195`); the list the script checks against is its
own `SCRIPTS` at `app/src/full/assets/root/oneos_root.sh:167`. Since `fca37ba` ("hosts: stage
the aosp profile and load it in the session") the script and `app/build.gradle.kts:187`
(`sessionScripts`) both carry `aosp.sh`; `RootScript.SCRIPTS` did not.

**This was not a test-only defect.** `RootScript.SCRIPTS` is what the app stages on a phone, so
a session prepared by that build would have refused at launch with the same line. The suite
caught it because the suite is the only thing that runs the script.

The fix is one name in that list, between `return_to_oneui.sh` and `libsec-ril-patch.sh`, which
is where the shell list has it. Every one of the 65 failed at its own call site, which is why
the CI summary showed 65 different frames; they were one missing string.

### 2. `StageAuditTest > scriptTablesMatchTheModel` at `:313` - the same cause

It passes with the fix above. It audits the shipped root script's own tables, so it failed for
the same missing file rather than for a reason of its own. Not a fourth cause.

### 3. `ImageGuideTest > checkedInGuideMatchesThePhoneList`: 1 test - a stale generated doc

    org.junit.ComparisonFailure: docs/download-images.md is out of date:
    copy core/model/build/download-images.md over it

The guide is generated from the app's image table, and the checked-in copy still named the
Hugging Face mirror while the generator emits SourceForge links. Regenerated, and the generator
now says which image the mirror does not have (`ImageRef.mirrorMissing`, Hello UI 17 today) so the
guide and the generator agree on something true. See the images change for the evidence.

### 4. `PackagesTest > switcherAssetsAreShippedOrExcludedOnPurpose`: created by the fix for 1

    java.lang.AssertionError: expected:<[OneOSAmbientTrigger.dex, ... 54 names ...]>
      but was:<[guest_runtime.sh, guest_root, ..., aosp.sh, ... 55 names ...]>

The test holds the session-script list to the files of `switcher/assets`: every name
`RootScript.SCRIPTS` carries is a file there, or is `oneos_tunnel.sh`/`7zz`/`guest_manager.apk`,
and `app/build.gradle.kts` names its source. Adding `aosp.sh` to that list broke it, because
`aosp.sh` lives in `switcher/hosts/` - the build already maps it there
(`"aosp.sh" to File(repoRoot, "switcher/hosts/aosp.sh")`), and the test did not know that a
session script could come from anywhere but `switcher/assets`.

The fix reads the exception from the build instead of hardcoding it: a shipped name whose line
in `app/build.gradle.kts` points at `switcher/hosts/<name>` is counted as coming from there, and
every name still has to be shipped by one of the two. The rule the test enforces is unchanged -
a name nothing ships still fails it.

This is the ordinary shape of a fix: the first two causes were real, and removing them exposed a
third that only the new state could reach. It is recorded here rather than quietly folded into
the previous entry, because "the fix broke a test" and "the test was already wrong" are different
facts and only the first is true.

## What is verified here, and what is not

Re-run locally, on `main`'s tree plus the PackagesTest fix, with the toolchain the workflow
uses (JDK 21, platform 37.0, build-tools 36, Gradle 9.8): the eight small `:core:root` classes
(59 tests), the seven others including `PackagesTest` and `StageAuditTest` (60 tests, the one
failure being `PackagesTest` before its fix), and 71 of `StageScriptTest`'s 72 methods, all
pass. The method not finished here is `oneUi95OnOneUi8OnlyInTheTesterScript`, which alone
exceeds the time one call gets in this sandbox; CI runs it and the green run above covers it.

The claim that the suite passes rests on the run ids at the top, not on that local work: the
local work is what found each cause and what showed the fix, and the run is what says the whole
suite agrees.
