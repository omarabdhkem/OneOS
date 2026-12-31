# Eras: the Android version axis

The version axis is data, not code. A host profile has two parameters: the
**brand** (which profile file) and the **era** (which interface generation the
host speaks). `host_probe` sets both, and every host function branches on the
era instead of assuming one.

```
HOST_BRAND      oneui | aosp | <brand>      which profile file
HOST_SDK        31..37                      ro.build.version.sdk
HOST_HAL_ERA    hidl | aidl | aidl-14       derived from HOST_SDK, checked on the host
```

`aidl-14` is a separate era because Android 14 adds two services the session
has to know about (`artd`, `zygote_next`); nothing before it has them.

| Era | SDK | Android | Composer | Audio | artd / zygote_next |
| --- | --- | --- | --- | --- | --- |
| `hidl` | 31, 32 | 12, 12L | HIDL `graphics.composer@2.4` | HIDL `audio@7.x` | no / no |
| `aidl` | 33 | 13 | AIDL `composer3` | AIDL `audio.core.IModule` | no / no |
| `aidl-14` | 34 | 14 | AIDL `composer3` | AIDL `audio.core.IModule` | yes / yes |
| `aidl-14` | 35 | 15 | AIDL `composer3` | AIDL `audio.core.IModule` | yes / yes |
| `aidl-14` | 36 | 16 | AIDL `composer3` | AIDL `audio.core.IModule` | yes / yes |
| `aidl-14` | 37 | 17 | AIDL `composer3` | AIDL `audio.core.IModule` | yes / yes |

The version bumps inside `aidl-14` are not free, but they change numbers, not
interfaces: the binder transaction tables of installd, camera and netd differ
per release, and they are generated from the host's own `framework.jar`
(`host_daemon_tables`), so a bump is a regeneration, not a rewrite.

## The 13 functions per era

| Function | `hidl` (12, 12L) | `aidl` (13) | `aidl-14` (14-17) |
| --- | --- | --- | --- |
| `host_probe` | reads sdk; era `hidl` | era `aidl` | era `aidl-14`; also records `artd` |
| `host_ui_stop` | same init names | same | same |
| `host_ui_keep_stopped` | same keeper | same | same |
| `host_ui_restore` | same | same | also restarts `artd` if the session stopped it |
| `host_watchdogs` | kernel `watchdogd` usually holds `/dev/watchdog`; a vendor software watchdog if the OEM added one | same | same |
| `host_vendor_overlay` | overlay list covers HIDL HALs; `/odm` exists (Treble) | AIDL HALs | AIDL HALs, more of them |
| `host_daemon_tables` | `IInstalld` and `ICameraService` are AIDL already; same generator | same | same, plus `artd`'s interface if the guest talks to it |
| `host_props_snapshot` | same | same | same |
| `host_props_restore` | same | same | same |
| `host_selinux_labels` | type set of the 12 policy | 13 policy | 14-17 policy |
| `host_display_config` | same files, composer 2.4 behind them | composer3 | composer3 |
| `host_hal_shims` | shims for HIDL interfaces | AIDL shims | AIDL shims, plus artd |
| `host_return_preconditions` | zygote and surfaceflinger back | same | also `artd` and `zygote_next` back |

Nothing in the list disappears at either end. What changes is the interface a
function speaks, and that is the whole point of the era parameter: adding
Android 15 or 18 is a row here and a value in `host_probe`, not a new profile.

## What the era decides for the guest

The host and the guest must be the same Android version (`Gates.kt:524`), so the
era also picks the guest image. See `MATRIX.md` for what exists per version.
