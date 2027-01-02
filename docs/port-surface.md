# The port surface: what a non-Samsung host has to change

Written 2027-01-01 against `main` at `bde5a6c660728735d62d66576cdf907e21b6aac8`. Every claim
below is either a quoted line from that tree or a count from a command whose output is
named. Nothing here is a summary of another document; where a document already holds the
same fact, it is cited so the two can be read together.

This is not a plan and it is not an estimate. It is the list of Samsung-specific surfaces
the two layers actually depend on, so that an estimate has something to count.

## The four classes

- **Device check** — code that reads a host fact (a property, a model number, a service
  name, a file on the phone) and decides, refuses or branches on it. A port replaces the
  fact, not the code path.
- **Framework API** — a call into, or a parse of, something that only the One UI system
  provides: its binder interfaces, its system apps, its dex, its policy. A port needs an
  equivalent for that host, or the feature is lost.
- **Theme / attribute dependency** — the UI reads SESL resources, attributes, style
  parents and view APIs. These are a *library* (Maven artifacts), not the device; a port
  keeps them, and they work on any host because they are compiled into the APK.
- **Build-time dependency** — the build cannot resolve, compile or package without a
  Samsung-published artifact. Nothing on the phone changes this.

## Counts, so the size is visible

| Measure | Value | Command |
| --- | --- | --- |
| `switcher/assets/oneos_switch.sh` | 8122 lines, 168 lines mentioning Samsung, 70 mentioning OneUI | `wc -l`, `grep -ci` |
| `switcher/assets/guest_prepare.sh` | 14036 lines, 452 / 223 | same |
| `switcher/assets/guest_start.sh` | 4858 lines, 61 / 21 | same |
| `switcher/assets/guest_props.sh` | 3170 lines, 56 / 26 | same |
| `switcher/assets/return_to_oneui.sh` | 1693 lines, 19 / 5 | same |
| Distinct `vendor.samsung.*` names across `switcher/assets/*.sh` | 14 | `grep -oh 'vendor\.samsung\.[a-zA-Z0-9._-]*'` |
| `chcon` call sites in `oneos_switch.sh` | 16 | `grep -c chcon` |
| Checked-in host binder tables | 9 files (`patches/host_{installd,installd_95,installd_a16,camera,camera_oneui8,camera_oneui85,camera_oneui95,oemnetd,oemnetd_95}.txt`) | `ls patches/host_*` |
| Samsung-specific guest patchers | 3 (`patches/samsung_highspeed_surfaces.py`, `samsung_backlight_curve.py`, `samsung_no_knoxguard30.py`) | `ls patches/samsung_*.py` |
| App files that reference SESL / One UI | 91 `.kt` and 81 `.xml` files | `rg -l -i 'sesl\|oneuiproject\|oneui'` |
| Distinct `sesl*` view APIs the app calls | 17 | `rg -o 'sesl[A-Z][A-Za-z]*'` |
| Samsung model profiles | 84 `PhoneProfile` declarations, every one keyed `modelPrefix = "SM-…"` (or `SC-…`) | `grep -c 'PhoneProfile('` |
| Guest systems the app ships | 21 `ImageRef` entries, one of them One UI 9.5; three One UI package sets (`ONEUI95`, `ONEUI95_F8`, `ONEUI95_A16`) | `grep -c 'name = "' Images.kt` |

## Layer A: the host system

The switch runs on the phone's own system and takes it over. Every fact it needs from that
system is a host fact; `switcher/hosts/README.md` is the contract (13 `host_*` functions).
Today that contract is One UI's code moved, not written: `switcher/hosts/README.md` says
"**None of the ten conforms yet:** the count that matters is 0 of 10", and the switch says
so itself at `oneos_switch.sh:1815`: "Everything above is the One UI host: Samsung's service
names, Samsung's watchdog, Samsung's return."

| Surface | Where, quoted | Class | What a non-Samsung host needs |
| --- | --- | --- | --- |
| The branch marker: a phone without `ro.build.version.oneui` is not One UI | `oneos_switch.sh:1837`: `if [ -z "$(getprop ro.build.version.oneui 2>/dev/null)" ]; then` | device check | Already handled: it stages `aosp.sh` and refuses unless `host_profile_ready` passes. The property is the whole branch. |
| Init services to stop: `zygote`, `zygote_secondary`, `surfaceflinger`, plus `bootanim`, `audioserver`, `dumpstate`/`bugreport`, `perfsdkserver` | `host_ui_stop` (`oneos_switch.sh:1721`), `host_ui_keep_stopped` (`:81`) — the keeper's loop runs `setprop ctl.stop zygote` … `surfaceflinger` … `perfsdkserver` | framework API (init service names) | The names exist on AOSP too, but the *set* is One UI's: `zygote_secondary` and `perfsdkserver` are Samsung services. `aosp.sh:82` writes `host_ui_stop` for the AOSP names and `aosp.sh:104` leaves the keeper open. |
| Watchdog nodes the host's `system_server` holds | `host_watchdogs_record` (`:45`): reads `/proc/<pid>/fd/*` for `/dev/watchdog*`/`/dev/softdog*`, then adds "a watchdog node of group system (1000)", because "Samsung's ueventd gives its software watchdog to the system group" | framework API + device check | AOSP hosts usually hand `/dev/watchdog` to `watchdogd`; the group-1000 rule is Samsung's ueventd. `aosp.sh:237` writes `host_watchdogs`; the group rule stays as a fallback. |
| RescueParty's property area | `host_rescue_guard` (`:1483`): `set_prop persist.sys.disable_rescue true`, `sys.rescue_boot_count 0`, `crashrecovery.rescue_boot_count 0`, with the comment "The property area is One UI's" | framework API (property store) | The property names are AOSP's; the comment is about where they are written (`set_prop` writes through One UI's property area). `aosp.sh:118`. |
| SELinux: permissive for the session, 16 `chcon` relabels | `host_selinux_permissive` (`:1327`): `setenforce 0`; the 16 sites relabel to `vendor_configs_file`, `vendor_file`, `system_data_file`, `app_data_file`, `input_device` | framework API (policy) | The labels are AOSP's, so the sites are portable; the *policy* is the host's, and a guest userspace is unlabelled for it either way. `hosts/README.md` already records this as "a `host_relabel <path> <purpose>` the 16 sites call, which is a refactor of call sites, not a move". |
| IMS: the guest has no `ImsService`, so One UI's `imsd` owns the modem's registration | `oneos_switch.sh:1334` onward: "The guest has no ImsService of its own … make sure `imsd` is up"; `setprop ctl.start imsd` | framework API (Samsung IMS) | No `imsd` on an AOSP host: calls and SMS in the guest lose the registration path this block exists for. `aosp.sh` has no function for it. |
| Vendor HALs: `vendor.samsung.hardware.{hyper,power,bluetooth.audio,security.vaultkeeper,radio.channel,snap-V3}` | 14 distinct names in `switcher/assets/*.sh`; e.g. `oneos_switch.sh:1796` `init.svc.vendor.samsung.hardware.hyper-default`, `guest_prepare.sh:11603` `service check vendor.samsung.hardware.security.vaultkeeper.ISehVaultKeeper/default` | framework API (vendor HAL) | The guest is given these as shims (`host_hal_shims`); on another host the set is whatever that vendor registers. `aosp.sh:312` refuses with the command that lists them. |
| Samsung system apps and libs the guest is lent | `guest_prepare.sh:1070` `SAMCAM_JNI="libDLInterface_aidl.camera.samsung.so libsnap_aidl.snap.samsung.so vendor.samsung.hardware.snap-V3-ndk.so …"`; `/system/priv-app/SamsungCamera`, `SamsungDeviceHealthManagerService`, `SamsungSmartSuggestions`, `libsamsungSoundbooster_plus*` | framework API (system app) | Absent on a non-Samsung host: the Samsung camera path and the sound-booster effects simply have no source. Not required for a session to run. |
| Samsung private paths: `/system/lib64/sec_*`, `sec_efs`, `sec_ims_*`, `sec_touchscreen*` | `sec_efs` 17 hits, `sec_ims_bind` 9, `sec_touchscreen`/`2` 7 each across `switcher/assets/*.sh` | device check | `sec_touchscreen` is read from `input-port-associations.xml` (`guest_start.sh:500-507`), not assumed: "the ports come from the host's touch-to-display associations (`sec_touchscreen` = inner, `sec_touchscreen2` = cover), 147/148 when the file does not say". Other hosts name their touch devices differently; the fallback is Fold-specific. |
| The host's display, cutout and status bar read out of One UI's dumps | `host_panel_size`, `host_statusbar_spec`, `host_cutout_holes` (display preflight, `oneos_switch.sh`) | framework API (dumpsys text) | The parse is of One UI's `dumpsys SurfaceFlinger`/`window` text. `aosp.sh:197/207/218` write all three; a different skin's dump text is the risk, not the concept. |
| The host's installd, camera and oemnetd binder transaction tables | `switcher/patches/host_installd*.txt`, `host_camera*.txt`, `host_oemnetd*.txt` — 9 files, one per One UI release | framework API (binder codes) | Generated from the host's own `framework.jar` (`host_daemon_tables`, `ERAS.md`: "they are generated from the host's own `framework.jar` … so a bump is a regeneration, not a rewrite"). A non-Samsung host needs its own regeneration; the 9 checked-in tables are all One UI's. |
| `/odm` unpacking and vendor overlays | `host_vendor_overlay`; `guest_prepare.sh:506-560` per `hosts/README.md` | framework API | `/odm` exists on any Treble device; what is unpacked and overlaid is One UI's content. |
| Property snapshot and restore of everything the session changes | `guest_props.sh` `store-on` / `restore-persist` (3170 lines, 56 Samsung mentions) | framework API (property store) | The mechanism is generic; the property *list* is One UI's. |
| CSC, carrier and Knox policy | `OneOSCsc.dex`, `OneOSEdmStub.dex` (Knox `edmnativehelper` stand-in), `com.sec.knox.provider2` (`guest/KnoxProviderStub.kt:10-12`), `samsung_no_knoxguard30.py` | framework API | All three exist to satisfy One UI services asking Samsung's own services. On a non-Samsung host they are inert; the guest side still needs them while the *guest* is One UI. |

## Layer B: the session scripts and the seam

`switcher/hosts/` is the generalisation that already exists: `README.md` (the 13-function
contract), `ERAS.md` (the Android-version axis), `MATRIX.md` (brand × version), `aosp.sh`
(the second profile), `probe.sh`, `TESTER-RUNBOOK.md`.

Status, from `MATRIX.md`'s own table: "AOSP-close: Pixel, Motorola, Nokia/HMD, Sony, Nothing
— `aosp.sh` — 9 of 20 functions answered, 11 named open questions", and "Xiaomi, HyperOS — empty
— everything: HAL names, props, display, watchdog"; the same "everything" row for
Oppo/OnePlus and vivo.

So the session layer's Samsung surface is not a surprise list; it is the 11 open functions,
each of which already prints the command that answers it (`aosp.sh` "refuse with the
command, do not invent a default", AGENTS.md). The load-bearing detail for a port estimate
is that the 9 are *host data*, not code: nothing in `oneos_switch.sh` needs rewriting to run
on a Pixel, and `aosp.sh` proves it by loading in the same sequence.

Two surfaces sit outside that seam and are worth naming because they are not functions:

- The **staged-script lists**: a new session script reaches a phone only through
  `app/build.gradle.kts` `sessionScripts`, `oneos_root.sh`'s `SCRIPTS` (line 167, a single
  line naming ~50 files) and a source point. `aosp.sh` is already in both.
- The **guest-side patchers**: 162 Python patchers in `switcher/patches/`, of which 3 are
  Samsung-specific, and the per-release host tables above.

Two orderings in the seam as it stands, read from the tree and not run:

- `switcher/hosts/aosp.sh` defines `host_return_preconditions` twice: a working body at
  `:172`, and an open-question stub at `:317` (`host_open_question "what must be true before
  the return may start on this host"`). In a sourced file the last definition wins, so the
  body at `:172` never runs.
- `switcher/assets/return_to_oneui.sh` sources the profile at `:36`, then on the in-place
  path defines the One UI `host_return_preconditions` body at `:769` and calls it at `:787`.
  That definition comes after the source, so on a non-One UI host the One UI body is the one
  that runs — the reverse of the comment above it ("a host that is not One UI replaces this
  body, not the sequence around it"). It fails safe: the body greps the baseline for One
  UI's vold and sets `MODE=reboot`, so nothing is half-restored. But the profile's body is
  not reached.

Both are line orderings in the return path, which is the one place a wrong answer costs
someone their phone. They are named here because the port estimate should count them.

## Layer C: the app

### C1. Build-time dependencies

| Surface | Where | Class | Effect on a port |
| --- | --- | --- | --- |
| SESL9 AndroidX fork, 17 artifacts | `app-android/gradle/libs.versions.toml:19-35` (`sesl.androidx.core:core 1.19.0+1.0.29-sesl9+rev0`, `sesl.com.google.android.material:material 1.14.0+1.0.47-sesl9+rev0`, …), wired as `libs.bundles.sesl9` at `app/build.gradle.kts:927` | build-time | None for the device: these are libraries. The build needs Maven Central. |
| One UI design library `io.github.tribalfs:oneui-design:0.9.13+oneui8` | `libs.versions.toml:6,14`; `app/build.gradle.kts:929`; repository `maven("https://maven.pkg.github.com/tribalfs/*")` in `settings.gradle.kts` | build-time | The gate already documented in `docs/app/BUILDING.md` §2: GitHub Packages needs a token for every read. This is the one build-time dependency that stops a stranger, and it is the open policy decision, not a port question. |
| One UI icons `io.github.oneuiproject:icons 1.1.0` | `libs.versions.toml:15`; `app/build.gradle.kts:934` | build-time | Library; Maven Central. |
| Stock AndroidX/Material excluded so SESL's same-package copies win | `app/build.gradle.kts:900-918` (18 `exclude(group = …)` lines, stock AndroidX and `com.google.android.material`) | build-time | Library-level; unchanged by the host. |
| `smali-dexlib2 3.0.10` | `libs.versions.toml:10` | build-time | Used to read One UI's dex at runtime (C4). |

### C2. Theme and attribute dependencies

| Surface | Where | Class |
| --- | --- | --- |
| The app theme's parent is `OneUITheme` | `app/src/full/res/values/themes.xml:7`: `<style name="Theme.OneOS" parent="OneUITheme">` | theme/attribute |
| 81 resource XMLs reference SESL/One UI attributes, styles, ids or drawables | `rg -l -i 'sesl\|oneui\|oneuiproject' -g '*.xml' app-android/app/src app-android/core app-android/guest/src` | theme/attribute |
| 17 SESL view APIs called from 10 Kotlin files | `seslSetFadingEdgeEnabled` (10), `seslSetFadingEdgeColor` (8), `seslSetFadingEdgeWindowBottomAlignment` (4), `seslSetAllowTopFadingEdgeWithoutEdgeToEdge` (3), `seslForceBottomFadingEdgeClamped` (3), `seslGetCollapsedHeight` (2), and 11 once each | theme/attribute |
| `SeslToolbarCompatibility` bridges the One UI 8 design wrapper to SESL9's floating toolbar | `app/src/main/kotlin/com/fahadali/oneos/ui/SeslToolbarCompatibility.kt:20` — uses `dev.oneuiproject.oneui.design.R.id.drawer_panel`, `com.google.android.material.oneui.floatingactioncontainer.FloatingToolbarLayout`, `seslSetDrawerMarginTop` | theme/attribute |
| `androidx.reflect.DeviceInfo.isOneUI()` for the haptic tick | `app/src/full/kotlin/com/fahadali/oneos/ui/SystemsActivity.kt:302` | theme/attribute (SESL reflection helper) |

None of this is a device check. The whole block compiles into the APK and renders on a Pixel
exactly as on a Galaxy; it is listed because it is the largest *volume* of One UI coupling
in the app and it is the cheapest to keep.

### C3. Device checks

These are the app's own gates, and they are where a non-Samsung host stops before anything
else happens.

| Surface | Where, quoted | Class |
| --- | --- | --- |
| "Not a Samsung phone" is a BLOCK | `CompatEvaluator.kt:76-80`: `if (!f.isSamsung) { out += Finding("not-samsung", Level.BLOCK, "Not a Samsung phone", "OneOS runs next to One UI, so it needs a Samsung phone …")` | device check |
| `isSamsung` is brand or manufacturer | `DeviceFacts.kt:65`: `brand.equals("samsung", ignoreCase = true) \|\| manufacturer.equals("samsung", ignoreCase = true)` | device check |
| One UI version comes from `ro.build.version.oneui` | `OneUiVersion.kt:4`; read at `FactProbe.kt:70`, `ReportSender.kt:85`; a phone without it is refused at `CompatEvaluator.kt:189` | device check |
| A Samsung phone without One UI (a port, or LineageOS) is refused outright | `CustomRom.kt:38-44` (`R_PORT`, `R_NOT_ONE_UI`, `R_NOT_SAMSUNG`), refusals at `:115`, `:126`, `:133` | device check |
| Model scope: Z Fold / Z Flip / S Ultra, or an explicit profile | `CompatEvaluator.kt:92` `if (f.isSamsung && !inScope(family, profile))`; `FormFactor.kt:31-34` regexes `^SM-F9\d{2}`, `^SM-F7\d{2}`, `^SM-S9\d8`, `^SM-S9\d{2}` | device check |
| 84 per-phone profiles, keyed model prefix + codename + SoC | `Profiles.kt` (`modelPrefix = "SM-S948"`, `codename = "m3q"`, `socModel = "SM8850"`), `PhoneProfile.matches` requires all three | device check |
| The same-Android-version rule | `Gates.kt:517-531`: the image's `sdk` must equal the host's, else a WARN (BLOCK at switch time) | device check |
| Screen lock, root manager, free space, VoLTE-only carrier | `ScreenLock.kt`, `Root.kt`, `Space.kt`, `Carrier.kt` through `CompatEvaluator` | device check |

The profile table is the part a port cannot reuse: every entry is a Samsung model, and
`inScope` is the owner's flagship rule, not a capability test. A non-Samsung host has no
`modelPrefix` to match, so it fails C3 at three places before the session scripts are
reached — regardless of whether `aosp.sh` can finish a session.

### C4. Framework APIs the app itself calls

| Surface | Where | Class |
| --- | --- | --- |
| One UI's installd interface, read out of its own dex | `core/safety/…/HostInstalldTable.kt`: `STUB = "Landroid/os/IInstalld$Stub;"`, codes from `static final int TRANSACTION_<name>`, signatures from the proxy; the port of `scripts/host-installd-table.sh` | framework API |
| The host's Samsung IMS app, copied into the guest for VoLTE | `SessionPrefs.kt:198` ("This phone's Samsung IMS app in the other system, for VoLTE and SMS over IMS"), `LaunchJob.kt:145` | framework API |
| Knox `edmnativehelper` answered while the guest runs | `SessionPrefs.kt:211-218` ("Answer Knox's edmnativehelper … so a camera open is not 5 s late") | framework API |
| CSC properties | `OneOSCsc.dex`, `core/model/Carrier.kt` (`CarrierRules`, VoLTE-only warning) | framework API + device check |
| Samsung camera compat | `switcher/assets/samcam_oneui_compat.txt`, `OneOSCamOneUiCompat-*.jar`, `OneOSTabS9FeCamCompat.jar`, `switcher/patches/samsung_highspeed_surfaces.py` | framework API |
| Root through `su` (KernelSU/Magisk/APatch) | `core/root/RootProbe`, `SuProbe`, `RootScript`, `oneos_root.sh` | not Samsung (root manager) |

## Layer D: the guest

The guest is where the port is easiest and the reason it is worth doing at all: the guest
does not have to be Samsung. `Images.kt` ships 21 systems, one of them One UI 9.5
(`Images.kt:650`, the Galaxy S26 Ultra build); the rest are ColorOS 17, Pixel 11, HyperOS, Nothing OS, OxygenOS, OriginOS, LineageOS, PixelOS,
Evolution X, Hello UI and plain Android 18.

Samsung-specific on the guest side:

- The One UI 9.5 sets (`PackageSets.kt`: `ONEUI95`, `ONEUI95_F8`, `ONEUI95_A16`), which
  carry `framework_patched_oneui95.jar`, `Fold8OneUI95Framework.apk`,
  `SamsungDeviceHealthManagerService_patched.apk`, `samsung.shell_payload.img`,
  `samsung.lifeguard_payload.img` and the rest — 18 `PackageSet` values in all.
- The three Samsung patchers above, which exist so a *One UI* guest runs on a *Samsung*
  host's kernel and composer.
- `KnoxProviderStub` and the EDM stub, which answer One UI services asking for Samsung's
  own providers (the stub's comment names the exact failure: "Failed to find provider
  com.sec.knox.provider2 … no SMS and no VoLTE", `KnoxProviderStub.kt:10-12`).

If the port's guest is a One UI image, these stay and the host is the only variable. If the
guest is a GSI, they go.

## What actually blocks a non-Samsung run today

In the order a person would hit them:

1. **The app refuses the phone** — `CompatEvaluator.kt:76-80` (BLOCK "Not a Samsung phone"),
   then the model scope at `:92`, then `CustomRom`. Nothing downstream is reachable.
2. **No profile, no image set** — `Profiles.kt` is keyed on Samsung model prefixes; a
   non-Samsung host has no `PhoneProfile` and therefore no `ImageChoice`/`PackageSet`.
3. **The host profile cannot finish a session** — `aosp.sh` defines twenty contract functions
   and answers nine; `host_profile_ready` (`aosp.sh:274`) refuses the other eleven in the
   preflight, naming each. This is the designed refusal,
   not a break.
4. **The host data the 11 open functions need** — vendor HAL set, display dump format,
   property names, daemon tables, input-port names, watchdog nodes, SELinux type set.
   Each function prints the command that answers it.
5. **The build-time gate** — `io.github.tribalfs:oneui-design` from GitHub Packages, which
   stops any stranger from building the app at all until it is vendored, replaced or
   republished. This one is a policy decision, not a port task, and it is open.

## What a device must provide

A session on a real phone is refused until `host_profile_ready` (`switcher/hosts/aosp.sh:274`)
can name nothing open. That list is **eleven** functions, not nine:

    OPEN="host_ui_restore host_statusbar_spec host_cutout_holes host_input_ports host_vendor_overlay host_daemon_tables host_props_snapshot host_props_restore host_selinux_labels host_display_config host_hal_shims"

`aosp.sh` defines twenty contract functions and answers nine of them (`host_profile_name`,
`host_probe`, `host_ui_stop`, `host_ui_keep_stopped`, `host_rescue_guard`, `host_selinux_permissive`,
`host_return_preconditions`, `host_panel_size`, `host_watchdogs`); the other eleven print an open
question through `host_open_question` (`aosp.sh:36`). Four of the eleven (`host_ui_restore`,
`host_statusbar_spec`, `host_cutout_holes`, `host_input_ports`) have a body that does part of the
work and still asks, so their printed command is the part that is missing, not the whole function.

Every row below is a read. None of them needs the device to be a Samsung, and none needs the device
to be chosen first: one collection session fills the sheet, and the profile is written from the
sheet. Every row has a section in `switcher/hosts/probe.sh`, named in the last column, and that cell
also says what the row costs: a flag, root, or a second run. A row that cannot answer prints
`[absent]`, `[failed status N]` or `[needs root]` under its own id rather than an empty value, and
every value it does print sits under a `source:` line naming the file, property or command it came
from, so a filled sheet can be checked against the device rather than trusted.

### The eleven open questions

| What the port needs | The read that makes it the device's answer | The wrong source that looks right, and how to tell | probe.sh, and what it costs |
|---|---|---|---|
| **`host_ui_restore`** — which services the switch stopped, and the order to give them back | The switch's own stop list is the authority, not the phone: `host_ui_stop` (`aosp.sh:82`) stops `zygote`, `zygote_secondary`, `surfaceflinger` and `bootanim`. On return, `getprop init.svc.zygote init.svc.surfaceflinger init.svc.bootanim` must read `running` | `service list` and `dumpsys -l` list what is registered *now*, not what the switch stopped; they look right and say nothing about a service the switch never touched. Tell them apart by taking the list before the session and comparing it after | `return.pre` |
| **`host_statusbar_spec`** — status bar height, cutout spec and corner radius, in whole-panel pixels | `dumpsys window` line `type=statusBars frame=`, and `cutoutSpec=` from the same dump; `dumpsys SurfaceFlinger --display-id` for the panel they are in | The `status_bar_height` framework resource is density-scaled dp, not the panel's pixels, and the overlay maths is in physical px; the resource looks plausible and is off by the density. Tell them apart by dividing the window frame height by the panel width from `host_panel_size` | `display.sb` |
| **`host_cutout_holes`** — the camera hole as a rect on the whole panel, and the lens inside it | `dumpsys display` cutout line (first three matches) plus the window dump's `cutoutSpec=`; `/vendor/etc/displayconfig/*.xml` for the declared cutout | An OEM property such as `ro.oplus.display.screenhole.positon` is absent on most phones and stale on others. The running display dump is the only answer that survives a display switch. Tell them apart: the property gives one position, the dump gives a rect with a display id | `display.sb`, `display.xml` |
| **`host_input_ports`** — which touch devices exist, what they are called, which display each is on | `getevent -pl` and `/proc/bus/input/devices` for what is present now; `/vendor/etc/input-port-associations.xml` for the port-to-display map | The XML alone: it declares ports for displays that may not be present, and `sec_touchscreen` is a Samsung naming convention a non-Samsung host will not carry. Tell them apart by matching every port in the XML against a device in `getevent -pl` | `input.ports`, `input.getevent`, `input.devices` |
| **`host_vendor_overlay`** — which vendor paths the guest is given, and with which overlay | `ls -l /vendor/etc/vintf/manifest.xml /odm/etc/vintf/manifest/` for what is declared; `service list` for what is registered | The manifest declares what the build intends; only `service list` says what a guest can bind. A HAL in the manifest and missing from `service list` is a lazy service that has not started, and shimming it is wasted work. Tell them apart by reading both and trusting `service list` | `hal.vintf` (listing only; the manifest body is not read) |
| **`host_daemon_tables`** — the binder transaction tables of this host's installd, camera and netd | The host's own `framework.jar`: `unzip -p /system/framework/framework.jar 'classes*.dex'`, `dexdump -d`, then `scripts/aidl-table.py` for `android.os.IInstalld` and `android.hardware.ICameraService` | The guest image's dex. The repository holds twenty-one images and the guest's tables are not the host's; a table read from the wrong dex produces a patch that applies and then misbehaves. Tell them apart by the sha256 `probe.sh` records per jar in `installd.jars` | `installd.jars` (the jars and their sha256) and `host.tables` (which classes are there, each one's field count, the jar it came from). The transaction table itself: `scripts/host-table.py` off-device, one command, with the jar's sha256 in its header. Slow row: a 240s cap per jar, and the cap is a guess rather than a measurement, so `--no-tables` skips it |
| **`host_props_snapshot`** — which properties a session changes and has to give back | `getprop` before the session and again after, diffed. `persist.*` survives a reboot; `ro.*` and plain properties do not | `/data/property/*` holds only `persist.*` and looks like the full set; a property the session sets in memory never appears there. Tell them apart by diffing two `getprop` dumps | `props.snapshot`: the first run writes the snapshot and says the diff is pending, `--props-after` prints it. Two runs |
| **`host_props_restore`** — how this host takes a property back: setprop, resetprop, or a reboot | `command -v resetprop`, the manager's own binary (`/data/adb/ksu/bin/resetprop`, `/data/adb/magisk/resetprop`), `resetprop --help`, and `getprop init.svc.<service>` | `setprop` on a `ro.*` property looks like it works and then reverts; that is why the One UI path needs resetprop. Tell them apart by setting a scratch `persist.` property and reading it back after a service stop and start | `props.restore`, `root.manager` |
| **`host_selinux_labels`** — which policy types exist, and what may be relabelled | `getenforce`, and the type set of the policy actually loaded (`/sys/fs/selinux/policy`, through `sesearch` or `sepolicy-analyze` where present), falling back to the shipped `.cil` only when the loaded policy cannot be read | The `.cil` files are what the build shipped, not necessarily what init loaded; an OTA or a `magiskpolicy` patch moves the loaded policy. Tell them apart by looking for a type you know is loaded in the file set — if it is missing, the files are stale | `root.id` (mode), `selinux.ls`, `selinux.cil`, `selinux.types`, and `selinux.loaded` (the loaded policy's sha256, and which shipped types are missing from it). Needs root to read the policy |
| **`host_display_config`** — the display and input-port configuration, and whether the guest can reuse it | `dumpsys SurfaceFlinger --display-id` for physical size and id; `/vendor/etc/displayconfig/*.xml` and `/vendor/etc/input-port-associations.xml` for the declared config | `wm size` reports the logical size including any `wm size WxH` override the user set; it looks like the panel and is wrong by the override. Tell them apart by comparing with the SurfaceFlinger display id | `display.sf`, `display.ls`, `display.xml`, `input.ports` |
| **`host_hal_shims`** — which vendor HAL namespaces this host registers, so the guest knows what to shim | `service list` filtered to non-`android.` names; `ls /vendor/bin/hw` and `ls /vendor/etc/init` for the ones that start late; `getprop` on `init.svc.*` for the ones that are running | `/vendor/bin/hw` is the binary set, not the registered set: a binary present and not registered is a HAL that failed to start, and shimming it hides the failure. Tell them apart by intersecting the two lists | `hal.services`, `hal.vendorbin`, `hal.vendorinit`, `hal.initsvc` |

### The seven host-side patchers

Seven patchers, five host facts: the three `cci_oneui95*` variants read the same class and differ
only in how the guest framework parcels it, and the two `pixel_camera_*` patchers read the same ABI.

| Patcher | What the port needs | The read | The wrong source, and how to tell | probe.sh |
|---|---|---|---|---|
| `cci_oneui95`, `cci_oneui95_app_parcel`, `cci_oneui95_read_fix` | The host cameraserver's `CameraCompatibilityInfo` field layout: how many fields, and in what order | `dexdump` of the host's `framework.jar`, the `CameraCompatibilityInfo` class | AOSP's `CameraCompatibilityInfo` has five fields and One UI 9.5's has six; counting AOSP's yields a parcel that reads one field short. Tell them apart by counting fields in the host's own dex | `installd.jars` and `host.tables` (the class and its field count, which is the number the three patchers need) |
| `pixel_camera_abi`, `pixel_camera_native` | The host's `ICameraService` and `CameraService` ABI: which methods exist, and their transaction ids | The host's `framework.jar` and `services.jar` through `scripts/aidl-table.py` | The guest's camera ABI, for which the repository already carries tables. Tell them apart by the jar the table came from, using the size and sha256 `probe.sh` records per jar | `installd.jars` and `host.tables` (the classes and their field counts); the table comes from `scripts/host-table.py` off-device |
| `guest_prox_hover` | Whether the host has `com.samsung.sensor.hover_proximity` ("Hover Proximity Sensor"), and its convention: 0 is nothing near, 5 is covered, with half-second drops to 0 at the ear | `dumpsys sensorservice`, the registered-sensor list with handles | AOSP's test takes any value under 1.0 as near, so the hover sensor's 5 reads as far and the screen flashes on every call. Tell them apart by the sensor's name in the dump and by covering it: if the reported value stays 0 while covered, the host has no usable proximity sensor at all | `sensors.hover` (the sensor entries, and the values in the event ring) |
| `skip_host_apex_services` | The host's active APEX list, and which of them declare an `apex-system-service` (`com.samsung.android.lifeguard` is the one that aborts a guest's system_server) | `/apex/apex-info-list.xml` (`moduleName`), `pm list packages --apex-only` | `/system/apex` is the pre-installed set, not the active one; an APEX staged and never activated appears there and not under `/apex`. Tell them apart by reading `/apex`, which only exists for what activated | `apex.list` |

### The two host-side overlays

| Overlay | What the port needs | The read | The wrong source, and how to tell | probe.sh |
|---|---|---|---|---|
| `samsung_brightness_range`, `samsung_brightness_range_34` | The host composer's brightness range: the minimum and maximum the float maps onto, and whether the mapping is linear | `dumpsys SurfaceFlinger` brightness line; `/sys/class/backlight/*/max_brightness` for the panel's own range | The overlays' own `config_screenBrightnessSettingMinimumFloat` and `MaximumFloat` are Samsung's composer range (`samsung_brightness_range`: 0.0026 and 0.196299; `samsung_brightness_range_34`: 0.003896 and 0.294118); on another composer those are numbers with no relation to the panel. Tell them apart by reading the host's backlight range: if the float maps to a range the panel does not have, the overlay is the wrong one | `backlight.sysfs` |

### What the script still cannot answer

- The four guest-side overlays need nothing from the device.
- The transaction table itself is still built off-device, but by one command: `scripts/host-table.py
  <jar> <interface>...` writes the table with the jar's sha256 and size in its first line, the same
  number `probe.sh` records for that jar, so the table and the phone's own report can be checked
  against each other. An interface the jar does not have fails closed instead of leaving a comment in
  the middle of the table.
- The property diff needs the script twice: once before the session, once with `--props-after`.
  A single run writes the snapshot and says the diff is pending rather than printing an empty diff.
- `selinux.loaded` reads the loaded policy's type names as printable strings, so a type it does not
  find is reported as not-in-loaded, not as absent from the policy. It needs root to read the policy.
- The hover sensor's value convention is proved by values in the event ring and by nothing else. A
  ring with no events for it leaves the convention unproved, and the row says that.

## Guest scope: the two ends, and what each one moves

The map above says the estimate needs one more number and does not supply it. This section is that
number, as a range with the assumption behind each end rather than a figure.

**Assumption A - the guest is a One UI image.** The repo ships 21 systems (`Images.kt`, 21 `ID_*`
constants) and exactly one of them is One UI 9.5: `ID_ONEUI95 = "oneui95-s948b"` (`Images.kt:150`,
the S26 Ultra build). Under A the guest side does not change at all: the One UI 9.5 `PackageSet`s
stay, the three `patches/samsung_*.py` patchers stay (they exist so a One UI guest runs on a Samsung
host's kernel and composer), `KnoxProviderStub` and the EDM stub stay (eight app files reference
one or the other, and the stub's own comment at `KnoxProviderStub.kt:10-13` names the failure without
them: "Failed to find provider com.sec.knox.provider2" and "no SMS and no VoLTE"), and
`samsung.shell_payload.img` stays. **The port is host-only work:** the eleven open host functions of
`aosp.sh`, a `PhoneProfile`, the `CompatEvaluator` block, and the build-time dependency.

**Assumption B - the guest is a GSI.** Eighteen of the twenty-one images are not One UI (ColorOS 17,
Pixel 11, HyperOS, Nothing OS, OxygenOS, OriginOS, LineageOS, PixelOS, Evolution X, Hello UI,
Android 18 GSI). Under B the guest-side Samsung surface goes: the One UI package sets, the three
patchers, the Knox and EDM stubs, the shell payload. What arrives in its place is the uncounted part:
the overlays, RROs and patchers in `switcher/` exist to shape **One UI's** framework, and a GSI guest
has a different one, so each has to be re-derived rather than kept. Nothing in this repo counts that
surface today.

**The upper bound, counted.** The term that was "unknown under B" is the overlay and patcher tree, and
it can be counted the same way as everything else here:

| Measure | Value | Command |
| --- | --- | --- |
| Patcher scripts under `switcher/patches/` | 162 | `ls switcher/patches/*.py \| wc -l` |
| Of those, naming a Samsung, One UI or `sec.` package | 31 | `git grep -l -E 'com\.samsung\|com\.sec\.\|sec\.android\|oneui' -- 'switcher/patches/*.py'` |
| Overlay directories under `switcher/overlays/` | 38 | `ls -d switcher/overlays/* \| wc -l` |
| Of those, named for One UI or Samsung | 6 (`f8u_oneui95_framework`, `fold8_oneui95_framework`, `fold_oneui95_systemui`, `samcam_oneui_compat`, `samsung_brightness_range`, `samsung_brightness_range_34`) | `ls -d switcher/overlays/* \| grep -icE 'oneui\|samsung\|sec'` |
| Smali patch files carried in the tree | 50 | `git ls-files 'switcher/patches/*.smali' \| wc -l` |

So under B, **31 of 162 patchers and 6 of 38 overlays name a surface that a GSI guest does not have**,
and the other 131 patchers and 32 overlays are the ones that could carry over unchanged. What the 31
are is read one at a time in the next table, and reading them changes what the upper bound means.

**What the 31 actually depend on, read one at a time.** "Names a Samsung package" is not the same as
"needs a Samsung surface". Read against their own docstrings, the 31 split by *which side* has to be
One UI for the patch to exist at all:

| Patcher | Depends on | Why, from its own docstring |
| --- | --- | --- |
| `a16_boot_phase_attribution` | One UI guest | "One UI 9.5 on One UI 8": a boot phase that trips Android 17's attribution check in One UI 8's Bluetooth module |
| `a16_bootphase_connectivity` | One UI guest | One UI 8's `NearbyService` in the phone's own connectivity module, which the set keeps |
| `a16_call_listener_stub` | One UI guest | an empty `ConnectivityCallListenerService` the image declares and One UI 8 binds |
| `a16_camera` | One UI guest | run on the `oneui95-a16` set's `framework_patched.jar` |
| `a16_camera_batch_off` | One UI guest | Android 17's batch `configureStreams` against One UI 8's `ICameraDeviceUser` |
| `a16_connectivity_compat` | One UI guest | the image's calls into a connectivity module One UI 8 does not have |
| `guest_oemnetd_abi` | One UI guest | `IOemNetd` is Samsung's extension of netd, and "netd is One UI's process" |
| `guest_sec_ims_signature` | One UI guest | `com.sec.imsservice` is Samsung's VoLTE app, signed with Samsung's platform key |
| `guest_secims_members` | One UI guest | Samsung IMS's framework additions as stand-ins in the guest's `framework.jar` |
| `guest_secims_path_upgrade` | One UI guest | the carve-out for `com.sec.imsservice` in `android.uid.system` |
| `guest_secims_ready` | One UI guest | Samsung's VoLTE app hears that telephony is ready |
| `oneui95_fold8_pdi_framework` | One UI guest | "Select Samsung's app-private PDI fallback on the Fold8 One UI 9.5 donor" |
| `oneui_engmode_undeclared` | One UI guest | One UI 9.5's engineering-mode client with no `ISehEngmode` HAL |
| `oneui_mmac_empty_signer` | One UI guest | One UI 9.5's `ignore_mac_permissions_package` leaves a `<signer>` stanza empty |
| `oneui_moneta_fallback` | One UI guest | `SemPassStorageManager` is null in Smart Suggestions' Moneta process |
| `oneui_no_privacy_display` | One UI guest | One UI 9.5 sets the S26 Ultra's Privacy Display flags |
| `oneui_privacy_display_controller_always` | One UI guest | WindowManagerService always makes its `PrivacyDisplayController` |
| `oneui_privacy_display_null_safe` | One UI guest | Privacy Display calls without a controller |
| `oneui_sdhms_guest` | One UI guest | Device Care's battery usage comes from Samsung's SDHMS |
| `oneui_sehbt_nowait` | One UI guest | `BluetoothManagerService` asks for Samsung's `ISehBluetooth` HAL |
| `oneui_vaultkeeper_unreachable` | One UI guest | `VaultKeeperService` with no `ISehVaultKeeper` HAL |
| `samsung_no_knoxguard30` | One UI guest | One UI 9.5's SystemServer starts `knoxguard30`, which cannot reach the phone's TA |
| `cci_oneui95` | One UI host | One UI 9.5's cameraserver reads a sixth `CameraCompatibilityInfo` field from AOSP guests |
| `cci_oneui95_app_parcel` | One UI host | the same class inside `CompatibilityInfo`, which the guest's system_server sends |
| `cci_oneui95_read_fix` | One UI host | the same sixth field against R8-built guest frameworks |
| `pixel_camera_abi` | One UI host | "the guest's camera clients talk to One UI's cameraserver, and Samsung's camera interfaces are not AOSP's" |
| `pixel_camera_native` | One UI host | the native twin of the above |
| `guest_prox_hover` | One UI host | a Galaxy's Hover Proximity Sensor, which the guest cannot otherwise see |
| `skip_host_apex_services` | One UI host | "the host apexd reports Samsung's own APEXes to the guest" |
| `a18_telecom_priv_app` | neither | Android 18 Telecom's resource lookup, found on a One UI 8 phone but about A18 |
| `guest_power_guards` | neither | the container's vold committing a boot checkpoint; found on a ColorOS host |

**The six overlays, the same way.** `f8u_oneui95_framework` and `fold8_oneui95_framework` are One UI 9.5
framework overlays for the two Fold donors, `fold_oneui95_systemui` is the same for SystemUI, and
`samcam_oneui_compat` carries `OneUiVersion.java.in` for Samsung's camera - four that exist because
the **guest** is One UI. `samsung_brightness_range` and `samsung_brightness_range_34` carry One UI's
brightness range "for the guest's slider" against Samsung's composer - two that exist because the
**host** is a Galaxy. None of the six survives a non-Samsung host with a GSI guest, and none of them
has to be re-derived: they are overlays for a framework that will not be there.

**The split is 22 / 7 / 2**, and it changes what End B means. The twenty-two are read one at a
time, with what a GSI guest has in place of each, in `docs/guest-patcher-pruning.md`. Twenty-two of the thirty-one exist
because **the guest** is One UI: they patch One UI's own framework, IMS, Knox, SDHMS, Privacy Display
and camera interfaces. Seven exist because **the host** is One UI: they fix a guest's calls into One
UI's cameraserver, netd, apexd and sensors. Two are about the Android version and the container and
would carry over to any host or guest.

So a non-Samsung host with a GSI guest does not have to *re-derive* 31 patchers. It does not need
twenty-two of them at all, and the seven host-side ones go with the One UI host they patch against.
**The patcher tree is mostly scaffolding for one or both ends being One UI, not port work.** What
remains unknown is what a GSI guest would need *instead* - a different question, and the overlays
above are where it starts.

**So the estimate is: host work, which is the same at both ends, plus a guest-side term that is zero
under A and, under B, a subtraction rather than an addition** - 22 patchers and 4 overlays that stop
existing, 7 patchers and 2 overlays that go with the One UI host they patch against, 2 patchers that
carry over. What a GSI guest needs *instead* is not counted here: it is a different question from
"how much of this do we port", and answering it needs the guest's own framework rather than this
repository. That is the honest edge of the map, not a number it can produce by counting harder.

**What does not move with guest scope, and is worth saying because it looks like it should:** the
SESL volume. 91 `.kt` and 81 `.xml` files reference SESL/One UI, and 17 `sesl*` view APIs are called
from 10 Kotlin files (C2). None of that changes under B, because it is the **app's** UI compiled into
the APK - it renders on a Pixel exactly as on a Galaxy, as C2 says. A GSI guest changes what the
guest's framework is; it does not change what the app draws with.

Counts here were taken against `main` at `0ed70c3` (2027-01-01). The counts above the section were
taken at `bde5a6c`, and two have moved since: `PackageSet` values are 19 now, not 18. The rest still
hold.

## What this map does not cover

- No session has run on a non-Samsung host, and none can be run here: there is no phone and
  no emulator. Everything above is read from the tree and the live Google index.
- The estimate needs one more number this map cannot supply: how much of the *guest* the
  port keeps. A One UI guest keeps D1-D3; a GSI guest drops them and changes what the
  overlays and patchers are for.
