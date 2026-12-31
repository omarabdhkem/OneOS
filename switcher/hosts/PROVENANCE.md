# Provenance, licences, and what is pinned

Checked 2026-12-31. Two corrections to older notes are recorded here rather than
edited into files this work does not own.

## Licences

| Repository | Licence | How it was checked |
| --- | --- | --- |
| `fahadalijaved/OneOS` | Apache-2.0 | `LICENSE` in the tree, and GitHub's repository API |
| `WeWaffles/OneLineage` | **Apache-2.0**, added 14 November 2026 | GitHub's repository API on 2026-12-31 reports `spdx_id: Apache-2.0`; the date is from the landscape work |
| `MysticGSI/mysticgsi` | Apache-2.0 | GitHub's repository API |

**Correction 1 — the NOTICE is stale, and it is not ours to edit.** `NOTICE`
line 9 says "OneLineage has no license; WeWaffles gave written permission to
publish OneOS on top of it". That describes the state on 24 October 2026.
OneLineage has been Apache-2.0 since 14 November 2026, so the OneLineage-derived
parts of `switcher/assets/` are reusable under Apache-2.0 with attribution. The
`NOTICE` is upstream's statement of terms: correcting it is the maintainer's
call, and this work leaves it untouched. Anyone relying on it should read this
paragraph instead.

**Correction 2 — "started from", not "a fork of".** OneOS's own README and
`CREDITS.md` already say "started from", and that is what the code shows:

- 24.8% of OneLineage's text lines (9,626 non-blank, whole repository) survive
  verbatim in OneOS (2,392 lines).
- Over OneLineage's shell assets alone the share is higher — 39.4% of its lines
  of 12 characters or more, 49.5% of all its non-blank lines — which is where
  the session scripts came from.
- The app, the patch set, the image handling and the device profiles have no
  counterpart in OneLineage.

Method: each line stripped of surrounding whitespace and compared for exact
equality against the whole of the other repository, binary files skipped. It
measures shared text, not authorship; it is enough to say "started from" and not
enough to say "is a fork of".

## Pinned dependencies

| Dependency | Pin | Why |
| --- | --- | --- |
| MysticGSI (guest image builder) | commit `e9d0fd3dfcf016b42462be5bffc2b7acd956f305` (2026-12-08, Apache-2.0) | It publishes no tags and no releases, so a commit is the only pin. Every image in `app-android/core/model/src/test/resources/packages/*.sha256` records the build invocation (`--type=pixel`, `--no-debloat`, `--type=coloros`) and the date, not the builder version: a rebuild from a newer MysticGSI is a different image with different checksums, which is why the builder has to be pinned beside them. |
| Google AOSP 12 GSI | build `SQ3A.220705.003.A1` (6 July 2022), `aosp_arm64-exp-SQ3A.220705.003.A1-8672226-6554a6c4.zip`, SHA-256 `6554a6c462618c770648ff210500f50e48e735bdcbec57f809d95a40559f5580` | The only Android 12 (SDK 31) guest that exists; the checksum is published on Google's GSI releases page |
| LineageOS GSIs (Andy Yan) | exact file name and build date per row in `MATRIX.md` | The SourceForge listing gives names, dates and sizes but **no checksum**, so the checksum is recorded at first download: `sha256sum <file> > <file>.sha256` and pinned there. A LineageOS build is replaced in place under the same folder, so a name alone is not a pin. |

## What this means for the work

- Nothing in this repository needs OneLineage to build or run: the session
  scripts are already inside it (`switcher/assets/`).
- MysticGSI is the only outside tool the guest images depend on, and it is
  pinned by commit above.
- A guest image is pinned by its own checksum, not by the tool that built it.
