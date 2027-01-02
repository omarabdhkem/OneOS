# Matrix: brand × Android version

Two axes, one contract. The brand picks the profile file; the Android version
picks the era (`ERAS.md`) and the guest image. Both are data; the 13 functions
are the same 13 everywhere.

## Axis 1: brand (host profile)

| Brand / stock system | Profile | Status | What it still has to answer |
| --- | --- | --- | --- |
| Samsung, One UI 8 / 9 | the existing code | works on the phones in `docs/devices.md` | nothing for the profile; the seam is what moves it |
| AOSP-close: Pixel, Motorola, Nokia/HMD, Sony, Nothing | `aosp.sh` | 9 of 20 functions answered, 11 named open questions | vendor HAL set, display config, props, daemon tables |
| Xiaomi, HyperOS | — | empty | everything: HAL names, props, display, watchdog |
| Oppo/OnePlus, ColorOS/OxygenOS | — | empty | everything |
| vivo, OriginOS | — | empty | everything |

The brands in the last three rows already appear in this repo **as guests**
(`switcher/patches/hyperos_*`, `coloros_*`, `vivo_*`, `originos_*`): a foreign
brand's system running inside a Samsung host. That is the opposite direction
from a host profile, and it is why the patch families exist while the profiles
do not.

## Axis 2: Android version (era) and the guest that exists

| SDK | Android | Guest image that exists | Size | Light? | Format |
| --- | --- | --- | --- | --- | --- |
| 31 | 12 | Google AOSP GSI `aosp_arm64-exp-SQ3A.220705.003.A1-8672226-6554a6c4` | ~892 MiB (ci.android.com build, not measured here) | yes | `.zip` of a `.img` |
| 32 | 12L | LineageOS 19.1 arm64 `bvN-vndklite` | 933.8 MB | yes | `.gz` |
| 33 | 13 | LineageOS 20.0 arm64 `vN` (light) | **854.8 MB** | yes, lightest of all | `.xz` |
| 34 | 14 | LineageOS 21.0 arm64 `vN` (light, pre-QPR2) | 1.4 GB | yes | `.gz` |
| 35 | 15 | LineageOS 22.2 arm64 `vN` (light) | 1.1 GB | yes | `.gz` |
| 36 | 16 | **empty**: no LineageOS 23 GSI from Andy Yan, the builder this table tracks (his newest light folder is 22); this repo's sdk-36 images are OEM skins (Pixel 11 Fold 3.29 GB, HyperOS 4.67 GB, ColorOS 7.1 GB) | — | no | — |
| 37 | 17 | Google's cinnamonbun GSI (flash.android.com, no direct file) and this repo's sdk-37 OEM skins (3.3-10.1 GB) | — | no | — |

Sizes are as listed by the sources on 2026-12-31: Andy Yan's SourceForge folders
(`lineage-19.x`, `lineage-20-light`, `lineage-21-pre-qpr2-light`,
`lineage-22-light`) and Google's GSI releases page (Android 12, build
SQ3A.220705.003.A1).

**The 31/32 trap:** LineageOS 19.1 is Android **12L** (SDK 32), not 12. Under
the same-version rule an SDK-31 host cannot take it. The SDK-31 cell is filled
only by the Google AOSP 12 build.

**Pins:** each row is pinned by what its source publishes. Google's build has a
published SHA-256; the LineageOS folders publish names, dates and sizes but no
checksum, so a LineageOS row is pinned by recording `sha256sum` at first
download and keeping it beside the name. See `PROVENANCE.md`.

**Format:** the app takes a `.img.gz` and verifies a SHA-256 it knows
(`Images.kt`). The 33 cell is `.xz` and the 31 cell is a `.zip` of a `.img`, so
both need unpacking and `gzip` before the app will accept them. That is a step
in the runbook today, and a candidate for the app to accept directly tomorrow.

## What fills the empty cells

| Empty cell | What would fill it | What it needs |
| --- | --- | --- |
| SDK 36 light guest | A LineageOS 23 GSI when one is published, or a debloated AOSP 16 build | someone to build or publish it; nothing in this repo blocks it |
| SDK 37 light guest | same, for Android 17 | as above |
| HyperOS / ColorOS / OriginOS / vivo hosts | a host profile per brand | one tester report each, then the profile |
| Any brand on SDK 31-35 with an OEM skin guest | an OEM image built for that version | `MysticGSI`-style build from that OEM's firmware of the same version |

## The same-version consequence, stated once

A host on Android 12 can only be given an Android 12 guest. On old phones the
value is therefore **a lighter second system, not another brand's interface**:
the Android 12 guests are GSIs, and a GSI carries no brand skin. Another
company's interface as a guest is only possible where a build of that brand's
system exists for the host's version, which in this repo means the OEM-skin
images at SDK 36/37, i.e. recent phones. Any tester on an old phone has to hear
this before they start, not after.

## Open questions, per cell

| Cell | Open question | The command that answers it |
| --- | --- | --- |
| 31 | Does the AOSP 12 GSI start next to an AOSP 12 host (SELinux permissive, apex, installd)? | run `probe.sh`, then a session; send `session.log` |
| 31 | Does the host have `/system_ext` (Android 11+) and the apex set the guest expects? | `ls -d /system_ext /apex; grep -c '<apex-info' /apex/apex-info-list.xml` |
| 32 | Does the 12L `vndklite` variant match this host's vendor API level? | `getprop ro.vendor.api_level` |
| 33 | Does the `.xz` → `.gz` repack keep a SHA the app can pin? | `xz -dc image.xz \| gzip -c > image.img.gz; sha256sum image.img.gz` |
| 34 | Does the host have `artd`, and does the guest talk to it? | `service list \| grep artd; getprop init.svc.artd` |
| 35 | Same as 34, plus: does `zygote_next` exist on this host? | `getprop init.svc.zygote_next` |
| 36, 37 | No light guest is listed here yet: nothing to test until one is built | — |
| every brand | Which `vendor.*` namespaces does the host register? | `service list \| sed -n -E 's/^[0-9]+[[:space:]]+([^:]+):.*/\\1/p' \| grep -v '^android\\.'` |
