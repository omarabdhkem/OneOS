# Host profiles

The switch runs on a phone that already has an Android system on it. Everything
it needs **from that system** is a host fact: which init services to stop, which
watchdog to keep fed, which vendor HALs exist, which properties hold the
version, which binder transaction codes the host's daemons answer on.

Those facts live in a host profile. This directory is the seam: a profile is a
set of shell functions, and the session scripts call them instead of hardcoding
one OEM's names. A host that is not One UI is a second profile, not a fork of
`oneos_switch.sh`.

**What exists today.** Four of the functions below are extracted and called:
`host_watchdogs_record()` (`oneos_switch.sh:45`, called `:1742`),
`host_ui_keep_stopped()` (`:81`, called `:1772`), `host_ui_stop()` (`:1677`,
called `:1771`) and `host_ui_restore()` (`return_to_oneui.sh:1257`, called
`:1669`). They are the One UI code **moved verbatim**, and they do not yet meet
the shape in "The contract" below: they take no arguments, read the session's
globals, and report a failure by calling `refuse` or `failsafe`, which exit. The
conformance table lists what each still needs.

They stay in the files they came from because a new file has to be staged by the
app's lists before a session can read it (see "Staging" below).

`aosp.sh` is the second profile, written for **Android 12 and newer** (see
`ANDROID-12.md`: the floor is the guest image, not the host). Four of its
functions are written without a device (`host_probe`, `host_ui_stop`,
`host_ui_keep_stopped`, `host_watchdogs`); the first two of those read the host
and the other two act on it, and only a phone can show any of them working. The
rest print the
exact command that answers them and refuse. `probe.sh` is the standalone read-only probe, and
`TESTER-RUNBOOK.md` is what a tester with the right phone runs and sends back.

Nothing in this phase switches a phone: the report is the deliverable, and the
profile is written from it.

## The contract

The shape a profile is written to. This is the target; the extracted One UI
bodies are not there yet (see the conformance table).

- **The brand selects the file.** **The era is a variable, not an argument:**
  `host_probe` sets `HOST_SDK` and `HOST_HAL_ERA`, and every other function may
  read them. `ERAS.md` gives, for each era, the interface each function must
  speak. Adding an Android version is a row there, not a rewrite.
- **A function returns 0 when it did the work**, and non-zero with one line on
  stdout saying why when it cannot, so the caller can refuse the session. It
  does not exit the shell itself, and it changes nothing on the phone until it
  knows it can finish.
- **Functions read the session's globals** (`$STAGE`, `$BB`, `$BASE`). They are
  shell functions in the session's own shell, not separate programs, so a
  profile is a file of functions and nothing else.

### Conformance of the four extracted functions

| Function | Where | Args | Returns status | Says why | What it still needs |
| --- | --- | --- | --- | --- | --- |
| `host_watchdogs_record` | `oneos_switch.sh:45`, called `:1742` | none | no, the last command's | no | return 1 when `$STAGE` cannot be written; keep a discovery miss non-fatal |
| `host_ui_keep_stopped` | `oneos_switch.sh:81`, called `:1772` | none | no | no | report whether the keeper actually started |
| `host_ui_stop` | `oneos_switch.sh:1677`, called `:1771` | none | no: nothing in it is checked, a failed `setprop` or `kill` is silent | no | check `init.svc.zygote` reads `stopped` and return 1 when it does not |
| `host_ui_restore` | `return_to_oneui.sh:1257`, called `:1669` | none | no: 22 failure paths call `failsafe` | via `failsafe` | separate "cannot continue" (exit) from "did not fully restore" (return non-zero) |

Not part of the contract: `host_state()` (`oneos_switch.sh:601`,
`return_to_oneui.sh:683`) already carries the `host_` prefix and is unrelated.

| Function | What the switch needs | Samsung (One UI) today |
| --- | --- | --- |
| `host_probe` | Fill the host facts the rest of the profile branches on | reads `ro.build.version.oneui`, `ro.soc.*`, `ro.product.*` |
| `host_ui_stop` | Stop the host's UI so its system_server and zygote stop answering | `host_ui_stop()` (`oneos_switch.sh:1677`): `ctl.stop zygote`, `zygote_secondary`, `surfaceflinger` |
| `host_ui_keep_stopped` | Keep them stopped if the host restarts them | `host_ui_keep_stopped()` (`oneos_switch.sh:81`), the keeper loop |
| `host_ui_restore` | Put the host back exactly as it was | `return_to_oneui.sh` |
| `host_watchdogs` | Find and keep fed whatever watchdog the host's system_server held | `host_watchdogs_record()` (`oneos_switch.sh:45`) + the feeder (`guest_prepare.sh:181`) |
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
