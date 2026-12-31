# Android 12 hosts

Settled 2026-12-31: the floor is **Android 12 (API 31)**, not 13. This note is
what changes, what does not, and what is still a question for a device.

## The gate was right; the image list was the gap

- `Gates.kt:524` — `if (f.sdk in sdks)` passes with "SDK x, the same as the
  image". The rule is **equality**, not a minimum, so an Android 12 host with an
  Android 12 guest is a valid pair today.
- `Gates.kt:542` blocks only when the phone is *older* than every system offered
  for its profile ("update One UI first"), which is a different case.
- `Profiles.kt:1909` already names SDK 31 as "12".

So no gate changes. What is missing is an `Images.kt` entry with `sdk = 31` and
a profile that offers it. The image list was the gap, not the rule.

## What an Android 12 host has instead of the Android 13 interfaces

| The guest asks for (Android 13+) | On an Android 12 host |
| --- | --- |
| `android.hardware.graphics.composer3.IComposer` (AIDL) | HIDL `android.hardware.graphics.composer@2.4`; the display config files are the same |
| `android.hardware.audio.core.IModule` (AIDL) | HIDL `android.hardware.audio@7.x` (IDevicesFactory, IStreamOut…) |
| `artd` (ART Service) | no `artd` before Android 14; dexopt runs in installd and otapreopt |
| `zygote_next` | no such service before Android 14 |
| `android.os.IInstalld` (AIDL) | present since Android 10; the same `dexdump` method yields its codes |
| APEX (`/apex/apex-info-list.xml`) | present since Android 10, no change |
| `vendor.*` AIDL HALs | mostly HIDL on 12; the shim set is smaller, not bigger |

## The 13 host functions on an Android 12 host

None of them disappears. Three change what is inside them; the rest are the same
work as on 13+.

| Function | Android 12 |
| --- | --- |
| `host_probe` | Same reads; the floor becomes SDK 31, and it also records the HAL era (HIDL composer@2.x vs AIDL composer3) |
| `host_ui_stop` | Same init service names (AOSP's `zygote`, `zygote_secondary`, `surfaceflinger`, `bootanim`) |
| `host_ui_keep_stopped` | Same keeper loop |
| `host_ui_restore` | Same |
| `host_watchdogs` | Same discovery; an AOSP 12 host usually has `/dev/watchdog` held by init's `watchdogd`, and a vendor software watchdog if the OEM added one |
| `host_vendor_overlay` | `/odm` exists (Treble); the overlay list is shorter because fewer AIDL HALs need one |
| `host_daemon_tables` | Same generator on the host's own `framework.jar`. `IInstalld` and `ICameraService` are reported to be AIDL already on 12, so the method should hold and only the numbers differ; the probe's `installd` entry confirms it on a given host, and nothing here has checked a real Android 12 device |
| `host_props_snapshot` / `host_props_restore` | Same |
| `host_selinux_labels` | Same |
| `host_display_config` | Same files (`display_layout_configuration.xml`, `input-port-associations.xml`); the composer behind them is HIDL 2.4 |
| `host_hal_shims` | Smaller set: HIDL interfaces are stable ABI, so fewer stubs |
| `host_return_preconditions` | Same |

What has no Android 12 equivalent is not a host function: it is the guest's own
interface. A guest built for Android 13+ cannot run on an Android 12 host, and a
guest built for Android 12 uses composer 2.4 and audio 7.x, which an Android 12
host is required to have under Treble (VNDK), and the probe's `hal.services`
entry shows what a given host actually registers.

## Guest images that already exist for Android 12

| Image | Android | File | Size | Note |
| --- | --- | --- | --- | --- |
| LineageOS 19.1, arm64 `bvN-vndklite` | 12L | `lineage-19.1-20250606-UNOFFICIAL-arm64_bvN-vndklite.img.gz` | **933.8 MB** | lightest arm64 option; vndklite is the variant for older vendor images |
| LineageOS 19.1, arm64 `bvS` | 12L | `lineage-19.1-20250606-UNOFFICIAL-arm64_bvS.img.gz` | 942.8 MB | with su built in |
| LineageOS 19.1, `a64` `bvN-vndklite` | 12L | `lineage-19.1-20250606-UNOFFICIAL-a64_bvN-vndklite.img.gz` | 713.1 MB | 32-bit binder: only for 32-bit-only phones, not a target |
| Google AOSP GSI, ARM64 | 12 | `aosp_arm64-exp-SQ3A.220705.003.A1-8672226-6554a6c4.zip` | ~892 MiB (ci.android.com build; not measured here) | official; SHA-256 `6554a6c462618c770648ff210500f50e48e735bdcbec57f809d95a40559f5580` |

Sources: the Andy Yan `lineage-19.x` folder on SourceForge (sizes as listed,
build 2025-06-06) and Google's GSI releases page for Android 12
(`developer.android.com/topic/generic-system-image/releases`, build
SQ3A.220705.003.A1, 6 July 2022).

**Lightest realistic pair for a 6 GB Android 12 phone:** the LineageOS 19.1
arm64 `vndklite` image at 933.8 MB. It is a GSI, so it carries no OEM skin: the
switch's value on such a host is a second, lighter system, not a different
brand's skin.

## What putting one in the app takes

1. `Images.kt`: an entry with `sdk = 31`, its id, label and family.
2. `PackageSets.kt`: the guest's patched files for **that image** (its
   `services.jar`, vold, and the shims its HAL era needs). This is the real
   work: the patches in `switcher/patches/` are written per guest image.
3. A profile in `Profiles.kt` that offers it, keyed to the host's model prefix,
   codename and SoC. For an AOSP host that key comes from the tester's report.
4. `docs/download-images.md` is generated from `Images.kt` by `ImageGuideTest`,
   so it is never edited by hand.
