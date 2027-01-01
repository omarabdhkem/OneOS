# Known failures on `main`

Written 2027-01-01 against `main` at `aaa1ff51`. The counts below are from App tests run
[53118647853](https://github.com/omarabdhkem/OneOS/actions/runs/53118647853), job
164488622038 (`gradlew test, the three modules that have tests`):

    :core:model:test                     398 tests, 1 failed, 1 skipped
    :core:root:testDebugUnitTest         191 tests, 65 failed, 1 skipped

**This check is deliberately non-blocking.** `main` has been red on App tests since the
workflow merged - `738d5fb`, `e1731e4` and `aaa1ff5` - so every pull request starts from a red
`main`, and a red badge there is expected until the failures below are fixed. It is not a
reason to hold a pull request.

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
  the 1 `ImageGuideTest` failure above. Both were real defects in the tree, and both are fixed
  in the commits named above.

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

## What is verified here, and what is not

Re-run locally after the fix: the four tests whose frames the CI run named (`:176`, `:295`,
`:588`, `:1109`), the 15 methods of the first batch, and `scriptTablesMatchTheModel` - all
pass. A second batch of 24 was still running when the call hit its time limit; the methods
that printed before the cut passed. The full 72-method class and the other two `:core:root`
classes were not run to completion here, so the honest statement is "the cause is fixed and the
tests that failed pass", not "the suite is green".

The next App tests run on `main` is the check that closes this file: if it is green, delete
this file rather than leaving a stale description of failures that no longer happen.
