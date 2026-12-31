# Host profiles

The switch runs on a phone that already has an Android system on it. Everything
it needs **from that system** is a host fact: which init services to stop, which
watchdog to keep fed, which vendor HALs exist, which properties hold the
version, which binder transaction codes the host's daemons answer on.

Those facts live in a host profile. This directory is the seam: a profile is a
set of shell functions, and the session scripts call them instead of hardcoding
one OEM's names. A host that is not One UI is a second profile, not a fork of
`oneos_switch.sh`.

**Nothing here is wired yet.** The functions documented below are the contract.
Two of them are extracted and live in `switcher/assets/oneos_switch.sh`:
`host_watchdogs_record()` and `host_ui_keep_stopped()`. They stay in that file
because a new file has to be staged by the app's lists before a session can
read it (see "Staging" below).

`aosp.sh` is the second profile, written for **Android 12 and newer** (see
`ANDROID-12.md`: the floor is the guest image, not the host). Four of its
functions are written and read the host without needing a device (`host_probe`,
`host_ui_stop`, `host_ui_keep_stopped`, `host_watchdogs`); the rest print the
exact command that answers them and refuse. `probe.sh` is the standalone read-only probe, and
`TESTER-RUNBOOK.md` is what a tester with the right phone runs and sends back.

Nothing in this phase switches a phone: the report is the deliverable, and the
profile is written from it.

## The contract

A profile defines these functions. Each returns 0 when it did the work and
non-zero when the host cannot do it, and says why on stdout; the caller decides
whether that is fatal (the preflight's `refuse`) or a warning.

A profile has **two** parameters, and the functions take both: the brand (which
file) and the era (which interface generation the host speaks). `host_probe`
sets `HOST_SDK` and `HOST_HAL_ERA`; `ERAS.md` gives, for each era, the concrete
interface every function must speak. Adding an Android version is a row in
`ERAS.md`, not a rewrite.

| Function | What the switch needs | Samsung (One UI) today |
| --- | --- | --- |
| `host_probe` | Fill the host facts the rest of the profile branches on | reads `ro.build.version.oneui`, `ro.soc.*`, `ro.product.*` |
| `host_ui_stop` | Stop the host's UI so its system_server and zygote stop answering | `setprop ctl.stop zygote`, `zygote_secondary`, `surfaceflinger` (`oneos_switch.sh:1628`) |
| `host_ui_keep_stopped` | Keep them stopped if the host restarts them | the keeper loop (`oneos_switch.sh:1738`) |
| `host_ui_restore` | Put the host back exactly as it was | `return_to_oneui.sh` |
| `host_watchdogs` | Find and keep fed whatever watchdog the host's system_server held | `host_watchdogs_record` (`oneos_switch.sh`, seam) + the feeder (`guest_prepare.sh:181`) |
| `host_vendor_overlay` | Which vendor paths the guest is given, and with what overlay | `/odm` bind and its overlays (`guest_prepare.sh:554`) |
| `host_daemon_tables` | The binder transaction tables of the host's installd, camera and oemnetd | `switcher/patches/host_installd*.txt`, `host_camera*.txt`, `host_oemnetd*.txt` |
| `host_props_snapshot` | Save the host properties a session changes | `guest_props.sh` |
| `host_props_restore` | Put them back, memory-only ones included | `guest_props.sh recover` |
| `host_selinux_labels` | Which policy types exist, and what may be relabelled | `setenforce 0`, the `chcon` calls |
| `host_display_config` | The display and input-port configuration the guest is given | `guest_start.sh:217-613` |
| `host_hal_shims` | The stubs a guest needs for the host's non-AOSP HALs | `switcher/patches/samsung_*`, the `vendor.samsung.*` handling |
| `host_return_preconditions` | What must be true before the return may start | `return_to_oneui.sh` checks |

## What a profile may not do

- Change the order of the session's steps. A profile replaces host facts, not
  the sequence; the guest does not care which OEM it is running on.
- Change behaviour on One UI. The Samsung profile is the code that already
  exists, moved, and the proof is `check-seam.py` below.

## Proving an extraction without a phone

The switch cannot be run here: it needs a rooted phone and it stops the phone's
own UI. So an extraction is proved **structurally**, and that is all this proof
claims. `check-seam.py` compares a file at a git revision with the working copy
and fails if any line disappeared:

```sh
python3 switcher/hosts/check-seam.py HEAD switcher/assets/oneos_switch.sh
```

Zero removed lines plus `sh -n` passing means the same lines still run, in the
same order, at the same point in the session. It does **not** mean the change
was verified on hardware; that is a separate step and it needs a device.

## Staging

The session scripts are shipped inside the app and written into the stage by
`oneos_root.sh` (`receive`). A new file in `switcher/assets/` reaches a phone
only if all three of these learn about it in the same change:

1. `app-android/app/src/full/assets/root/oneos_root.sh:167` — the `SCRIPTS`
   list. A name that is not in it is never received, so the session cannot
   source it.
2. `PackageSets.kt` — the per-image file set, which decides which staged files
   each image gets.
3. `switcher/patches/*.guards.txt` — the SHA-256 of every file
   `guest_prepare.sh` checks before it binds anything.

Until that lands, an extracted function stays in the file it came from, which
is why `host_watchdogs_record()` is still in `oneos_switch.sh`.
