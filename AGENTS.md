# Working in this repository

OneOS runs a second Android system next to the phone's own, on a rooted phone,
without flashing: a session script stops the stock framework, pivots into an
image staged under `/data/local/tmp/oneos`, starts that system's own
`system_server` on the same kernel, and puts the stock system back on the way
out. It was built for Samsung phones on One UI; the work in `switcher/hosts/`
generalises it to other brands and other Android versions.

## The seam is the contract

`switcher/hosts/README.md` is the authority for what a host profile is: the 13
`host_*` functions, what each one needs from the host, and what a profile may
not do. `switcher/hosts/ERAS.md` is the version axis (`hidl` / `aidl` /
`aidl-14`) and gives, per era, the interface each function must speak.

- A new brand is **a profile file**, never a fork of the session scripts.
- Adding an Android version is **a row in `ERAS.md`** and a value from
  `host_probe`, not a new profile.
- The session scripts keep their order. A profile replaces host facts, not the
  sequence.

## Do not change

- **Behaviour on Samsung.** The existing session scripts are the One UI profile
  in place. Extraction moves lines; it does not rewrite them.
- **`NOTICE` and `LICENSE`.** The `NOTICE` carries the OneLineage attribution.
  One sentence in it is stale (OneLineage is Apache-2.0 since 2026-11-14); that
  correction lives in `switcher/hosts/PROVENANCE.md` and correcting the
  `NOTICE` itself is the maintainer's call.
- **Attribution in the OneLineage-derived scripts** (`switcher/assets/`).

## Verifying a change without a device

There is no phone and no emulator here (no KVM, no Android SDK). Two checks run
anywhere:

```sh
sh -n switcher/assets/oneos_switch.sh        # and every other script you touched
python3 switcher/hosts/check-seam.py HEAD switcher/assets/oneos_switch.sh
```

`check-seam.py` fails if any line of the old version is gone. Zero removed lines
plus `sh -n` means the same lines still run, in the same order, at the same
point in the session.

**That is a structural proof, not a run on hardware.** Never describe it as
verified, tested, or working. The switch stops a live phone's framework; only a
phone can show that it still does it correctly.

If the Android toolchain is present, the unit tests must stay green:
`:core:model:test`, `:core:root:testDebugUnitTest`, `:core:safety:test`
(`docs/guest-runtime.md`). They do not cover the session scripts.

## Open questions

They are not TODOs to guess at. Each one is written where it is used:

- `switcher/hosts/aosp.sh` — the nine functions that refuse print the exact
  command that answers them. Keep that shape: refuse with the command, do not
  invent a default.
- `switcher/hosts/MATRIX.md` — one open question per cell, with its command.
- `switcher/hosts/ANDROID-12.md` — what an Android 12 host has instead of the
  Android 13 interfaces.

If a change needs an answer only a phone can give, leave the function refusing
and name the command. A wrong guess here costs someone's data.

## Where the rest is

| File | What it holds |
| --- | --- |
| `switcher/hosts/TESTER-RUNBOOK.md` | what a stranger with the right phone runs, and what to send back |
| `switcher/hosts/MATRIX.md` | brand × Android version, the guest that exists per version, the empty cells |
| `switcher/hosts/PROVENANCE.md` | licences, the OneLineage relationship, the pinned dependencies |
| `switcher/hosts/probe.sh` | standalone read-only host report |
| `docs/guest-runtime.md`, `docs/app/DESIGN.md` | how the guest runtime and the app are built |

## Rules that hold across the fleet

- **Every change to `main` goes branch, pull request, green checks, merge through the pull request.** No direct pushes, even in the repositories where the platform would allow one. The rule is the same in Barzek, barzek-blood, Maabar and OneOS, so that no agent has to remember which repository enforces it.
- **A file that exists in more than one repository is only exercised by the history of the repository it sits in.** A deletion that is invisible in one copy can be fatal in another: the `agent@instinct.com` allowlist in `scripts/check-commit-identity.py` is invisible in barzek-blood, which has none of those commits, and load-bearing in Maabar, which has 261 of its last 300. Change a shared file in every copy in the same shape, and read the parity back per repository with a hash list rather than asserting it.
- **A command whose output is piped reports the pipe's status, not its own.** `cargo build 2>&1 | tail -2` exits 0 when the build fails, and a commit written as `build | tail && git commit` lands on a red build - it happened here on 2 January with a help string that did not compile. A build or a test whose output is piped must be checked by its own exit code (`set -o pipefail`, or `cmd > log 2>&1; echo $?`), and the same holds for every check whose output anyone wanted shortened.
- **A parent that reads a child's output keeps the whole paragraph, unless the field is one line by construction.** `text.lines().next()` on a child that prints a header and then one line per item keeps the count and throws the items away: on 2 January it kept `the loader refuses 142 fixups in this set:` and dropped the hundred and forty-two lines naming the soname and the symbol, so the run that printed it could not be diagnosed without the artifact. Write in the comment which of the two it is - one line by construction, or the whole paragraph - because the next reader cannot tell from the code. The same shape cost three rounds in one day: a soname printed on line two, a report that kept the last twelve lines, and this one upstream of both.
- **A refusal fixture uses an unallocated encoding, never an unimplemented one.** A fixture whose word the decoder merely does not handle yet stops being a refusal fixture the day that gap closes, and the test above it goes on reading as if it still held: Maabar's `refused_word` guest has been rewritten four times for exactly this - `ADR`, a SIMD load, `UDF` and `RET X1` - and each version's comment argued that the new refusal was a design decision rather than a gap. `0xd65f0010` is the word that ends the sequence: bits 4..0 of a `RET Xn` must be zero, so it is unallocated, and no decode can make it legal without redefining the instruction set. Write in the comment why the encoding cannot become legal, not why this engine refuses it today.
- **A loop over pages must stop at a wall.** A sign-in or a sudo confirmation is not an answer. A loop that reported twenty "Confirm access" pages as "no permission found" was wrong twenty times in the same way. Recognise the wall, stop, and say the question is unanswered.

- **A check that asks a different question from the one that matters passes for the wrong reason, which is worse than failing.** The corpus check asked whether any object in the directory *declared* a soname; the loader asks whether a file is *named* it. It reported 33 sonames answerable, one of them unopenable, above a run where 604 of 604 units failed to load. Ask the question the thing being checked will ask, not the question that is convenient to answer from what is already in hand.
- **A check must not pass by finding nothing.** An invariant over a table has to assert the population is non-empty and that every branch it guards is exercised: one written on 2 January masked its family so narrowly that the case it was written for fell outside it, and the assertion that at least one row expects a refusal was the only thing that caught it. The same shape sits at every level - a job that passes because it never ran the step, a gate that is green because it never loaded a library, a corpus that agrees because it was never asked.
- **A vector is a claim about an encoding, so derive the word from its fields and say in the comment which bits you set.** Writing `0xd65f0010` from the register that was wanted rather than from the bits produced a row claiming `ret x2` that encoded an unallocated word, and it cost a gate run to find. `ret x2` is `0xd65f0040`: the register is bits 9..5, and bits 4..0 must be zero. A vector checked against the comment above it is checked against nothing.

- **A test suite's count is not evidence that every test still runs.** A duplicated or dropped `#[test]` retires a test while the run stays green and the count stays the same: the one that was lost here had stopped running when a second attribute landed above a neighbouring function, and nothing in the output said so. **The detector is not the rule.** A lint is only available where a lint exists, so the general form is that every suite needs something that notices an attribute which stopped applying, and where the toolchain has no such lint the equivalent is a test count asserted somewhere it cannot silently change - crude, and it catches exactly this case, because a retired test is the one thing that moves no other number. Here there is no lint and no asserted count: the closest thing is the per-module test-file counts written into `.github/workflows/app-tests.yml` beside the modules that actually run (54, 1 and 20), with `:app` excluded by name because its tests cannot run until the oneui-design dependency question is answered. A reader can check those numbers; nothing asserts them yet, and adding that assertion is the follow-up this rule asks for.

- **A red check on a branch that is behind `main` is a question about the branch before it is a question about the code.** The two are told apart by rebasing, not by reading the failure: a branch cut fifteen commits back carries the workflow file, the shared files and the build environment from that tree, so a check that fails there may be answering a question nobody asked. Three cases on 2 January: #469 would have reverted the RET work and looked green on its own branch; the corpus branch never carried unique binding, so two dispatched runs measured a tree without it; and #482 went red twice on nine lines of comparison, with qemu segfaulting on a caller, until it was rebased onto main and every check passed. Rebase first, then read the failure.

A shared file has an expected hash. A change to one cannot land on the same hash in every repository that carries it, because the copies differ elsewhere - a repository's version carries its own route, its own headings, its own examples - so what the rule requires is that the rule text be identical in every repository that carries it, and that every commit to a shared file names both hashes and says where the two files part company. A description of what a file should contain is not checkable; the hash is, and it is what told us that six copies had drifted apart while each one looked right on its own. Read the hash after every change to a shared file, not after every campaign to fix one: a campaign has a shape - "we did the identity work today" - and the shape is what makes a repository that missed the second half feel finished. Six hashes take a minute to read and are the only thing that has caught it.