# Host profiles

The switch runs on a phone that already has an Android system on it. Everything
it needs **from that system** is a host fact: which init services to stop, which
watchdog to keep fed, which vendor HALs exist, which properties hold the
version, which binder transaction codes the host's daemons answer on.

Those facts live in a host profile. This directory is the seam: a profile is a
set of shell functions, and the session scripts call them instead of hardcoding
one OEM's names. A host that is not One UI is a second profile, not a fork of
`oneos_switch.sh`.

**What exists today.** Ten of the functions below are extracted and called:
`host_watchdogs_record()`, `host_ui_keep_stopped()`, `host_ui_stop()`,
`host_rescue_guard()`, `host_panel_size()`, `host_statusbar_spec()` and
`host_cutout_holes()`, all defined once in `oneos_switch.sh` and called from the
step they belong to (`[1/6]`, the display preflight, `[4b/6]`), plus
`host_ui_restore()`, which lives in `return_to_oneui.sh` and is called at its
`[4/4]` step, `host_selinux_permissive()`, called in the preflight before the
guest is prepared, and `host_return_preconditions()`, called by the return before
it decides between in place and a reboot.

No line numbers here on purpose. A function name is grep-able, and a line number
in a table about a file that is still being edited is only true of the commit
that wrote it: the six that were in this file went stale within one series of
four commits. Where a row still cites one, it is a range of code with no
function to grep for, and it is marked as of 2026-12-31.
They are the One UI code **moved verbatim**, and they do not yet meet
the shape in "The contract" below: they take no arguments, read the session's
globals, and report a failure by calling `refuse` or `failsafe`, which exit. The
conformance table lists what each still needs. **None of the ten conforms yet:**
the count that matters is 0 of 10, and the table's last column is the distance.

**What a stranger can do today.** With a rooted, unlocked phone that is not a
Samsung and runs Android 12 or newer, a stranger can run `probe.sh` (or OneOS
Probe) and send back a report. He cannot complete a session, and that is the
design, not a break: `aosp.sh` loads in the switch's preflight, prints the host
facts it reads, and `host_profile_ready` then refuses the session with the list
of functions still open. Nothing on the phone is changed. That refusal is what
success looks like today; the first person who tries should expect it and not
read it as a broken fork.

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
| `host_watchdogs_record` | `oneos_switch.sh`, defined at the seam, called from inside `host_ui_stop` | none | no, the last command's | no | return 1 when `$STAGE` cannot be written; keep a discovery miss non-fatal |
| `host_ui_keep_stopped` | `oneos_switch.sh`, called with `host_ui_stop` at the `[4b/6]` stop | none | no | no | report whether the keeper actually started |
| `host_ui_stop` | `oneos_switch.sh`, called at the `[4b/6]` stop | none | no: nothing in it is checked, a failed `setprop` or `kill` is silent | no | check `init.svc.zygote` reads `stopped` and return 1 when it does not |
| `host_rescue_guard` | `oneos_switch.sh`, called at the `[1/6]` RescueParty step | none | no, the last command's | no: the check only echoes | write through a function that returns the failure, and return 1 when the flag did not take |
| `host_panel_size` | `oneos_switch.sh`, called in the display preflight | none: reads `$MPW` and `$MLINE` from the session | no: it writes the file or writes nothing | no | take the width it needs as an argument, and return 1 when nothing was written |
| `host_statusbar_spec` | `oneos_switch.sh`, called in the display preflight after the panel size | none: reads `$HLINE`, `$HDW`, `$HPW`, `$HOLES`, `$HOST_TAB_S9_FE` | no | no | return 1 when it wrote neither file, and take the panel width as an argument |
| `host_cutout_holes` | `oneos_switch.sh`, called in the display preflight before the status bar spec | none: reads `$HLINE` and `$ONEOS_GUEST_HOLE_Y` | no | no | return 1 when it wrote no file, and take the display dump as an argument instead of reading `$HLINE` |
| `host_ui_restore` | `return_to_oneui.sh`, called at its `[4/4]` step | none | no: 22 failure paths call `failsafe` | via `failsafe` | separate "cannot continue" (exit) from "did not fully restore" (return non-zero) |
| `host_selinux_permissive` | `oneos_switch.sh`, called in the preflight before the guest is prepared | none | no: it echoes the mode and `|| true` swallows the failure | no | return 1 when the mode is still Enforcing, which the AOSP body already does |
| `host_return_preconditions` | `return_to_oneui.sh`, called before it decides between in place and a reboot | none: reads `$BB`, `$BASE`, `$STAGE_ROOT` | no: it sets `MODE` instead | no | return the decision instead of writing `MODE`, and take the baseline as an argument |

Not part of the contract: `host_state()` (`oneos_switch.sh:601`,
`return_to_oneui.sh:683`) already carries the `host_` prefix and is unrelated.

| Function | What the switch needs | Samsung (One UI) today |
| --- | --- | --- |

*No line numbers in this table: a function name is grep-able, and a number in a row about a file still being edited is only true of the commit that wrote it. The three ranges that remain are code with no function to grep for, and they are marked as of 2026-12-31.*

| `host_probe` | Fill the host facts the rest of the profile branches on | reads `ro.build.version.oneui`, `ro.soc.*`, `ro.product.*` |
| `host_rescue_guard` | Which property holds RescueParty's disable flag, and how this host's property space is written at all | `host_rescue_guard()`: `set_prop persist.sys.disable_rescue`, `sys.rescue_boot_count`, `crashrecovery.rescue_boot_count`, through One UI's property area |
| `host_ui_stop` | Stop the host's UI so its system_server and zygote stop answering | `host_ui_stop()`: `ctl.stop zygote`, `zygote_secondary`, `surfaceflinger` |
| `host_ui_keep_stopped` | Keep them stopped if the host restarts them | `host_ui_keep_stopped()`, the keeper loop |
| `host_ui_restore` | Put the host back exactly as it was | `return_to_oneui.sh` |
| `host_watchdogs` | Find and keep fed whatever watchdog the host's system_server held | `host_watchdogs_record()` + the feeder in `guest_prepare.sh` (as of 2026-12-31: `:181`) |
| `host_vendor_overlay` | Which vendor paths the guest is given, and with what overlay | `/odm` unpacking and overlays in `guest_prepare.sh` (as of 2026-12-31: `:506-560`). **Guest code:** moving it is a guest change, not a host extraction |
| `host_daemon_tables` | The binder transaction tables of the host's installd, camera and oemnetd | The tables are host data in the repository: `switcher/patches/host_installd*.txt`, `host_camera*.txt`, `host_oemnetd*.txt`. Extracting it means the profile chooses which table is staged, not that code moves |
| `host_props_snapshot` | Save the host properties a session changes | `guest_props.sh store-on` / `snapshot-persist`. **Guest code:** moving it is a guest change |
| `host_props_restore` | Put them back, memory-only ones included | `guest_props.sh restore-persist` / `recover`. **Guest code:** moving it is a guest change |
| `host_selinux_permissive` | Whether this host lets root go permissive, which the guest needs because its userspace is unlabelled for the host's policy | `host_selinux_permissive()`: `setenforce 0` and the mode it reports |
| `host_selinux_labels` | Which policy types exist, and what may be relabelled | **Not one block.** One `setenforce 0`, now `host_selinux_permissive` above, and 16 `chcon` calls spread through `oneos_switch.sh`, each relabelling one staged file for one purpose (`vendor_configs_file`, `vendor_file`, `system_data_file`, `app_data_file`, `input_device`). Those labels are AOSP's, so the host fact is thin: a function would have to be a `host_relabel <path> <purpose>` the 16 sites call, which is a refactor of call sites, not a move |
| `host_panel_size` | The panel's physical size in pixels, the one number every other display fact is checked against | `host_panel_size()`: the physical width and height out of One UI's display dump |
| `host_statusbar_spec` | The status bar height, cutout spec and corner radius the guest's overlays are built from | `host_statusbar_spec()`: One UI's display dump and window dump, scaled to the whole panel |
| `host_cutout_holes` | The camera hole as a pixel rect on the whole panel, and the lens inside it | `host_cutout_holes()`: One UI's cutout line, scaled to the panel |
| `host_input_ports` | Which touch devices the host has, what it calls them, and which display each is associated with | **Not in the switch.** The code is in `guest_start.sh` at the port-association read (as of 2026-12-31: `:500-507`): it matches One UI's `sec_touchscreen` / `sec_touchscreen2` in the host's `input-port-associations.xml`, falling back to ports 147/148. Moving it is a **guest change, not a host extraction**, so it is named here and refuses in `aosp.sh` until someone takes that change on purpose |
| `host_display_config` | The display and input-port configuration the guest is given. Its three display moves are done (panel size, status bar spec, cutout holes, above); the input-port half is `host_input_ports`, above | `guest_start.sh`'s display section (as of 2026-12-31: `:217-613`) |
| `host_hal_shims` | The stubs a guest needs for the host's non-AOSP HALs | No single place: `vendor.samsung.*` appears 16 times in `guest_prepare.sh`, 15 in `oneos_switch.sh` and once in `guest_start.sh`. The guest-side patchers are `switcher/patches/samsung_highspeed_surfaces.py` (raises AOSP's two-output limit on Camera's slow-motion session to the three outputs One UI allows, which AOSP's `checkConstrainedHighSpeedSurfaces` refuses), `samsung_backlight_curve.py` (asks ColorOS's own table for the nits of a brightness level and sends the float One UI uses for those nits, instead of Samsung's composer mapping the float linearly onto its panel range) and `samsung_no_knoxguard30.py` (takes the factory-build branch so KnoxGuard 3.0 never starts, because in a guest it cannot reach the phone's KnoxGuard TA, reads that as a fault and locks the screen). **Guest code:** moving it is a guest change |
| `host_return_preconditions` | What must be true before the in-place return may start: the root tools, the baseline of this boot, the host's vold, no stage mounts | `host_return_preconditions()` in `return_to_oneui.sh`: busybox and resetprop, `$BASE/apex`, `$BASE/props`, `$BASE/svcpid`, the boot id, and `grep '^vold '` in the recorded pids |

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
python3 switcher/hosts/check-seam.py <the commit before the change> switcher/assets/oneos_switch.sh
```

Pass the revision **before** the change being proved, not `9c8fb94` and not `HEAD`:
the proof is per change. A deliberate one-line edit would otherwise show up as a
removal in every later run. One change so far removes lines on purpose: the
`[1/6]` stage label (2026-12-31), which said "Protecting OneUI Home Screen" above
a block that only holds RescueParty off. It removes those two label lines and
nothing else, which is why it is its own commit and not part of an extraction.

Report **two** numbers, because they say different things:

- against the parent of the change: 0 removed proves this commit moved code
  without changing it;
- cumulative against `9c8fb94`: 79 added, 2 removed, and the two removed lines
  are the two the stage-label commit replaced (it adds two as well). It must equal the sum of the deliberate removals named above, so a
  reader can tell drift from intent without asking. A number that can only go up
  measures nothing.

Zero removed lines plus `sh -n` passing means the same lines still run, in the
same order, at the same point in the session. It does **not** mean the change
was verified on hardware; that is a separate step and it needs a device.

## What a tester's probe answers, and what nobody has asked for yet

`probe.sh` (and OneOS Probe 0.5.79, which makes the same reads) prints eleven
sections. This is which contract function each one feeds, so a person holding a
phone knows what to send back instead of guessing:

| Function | Answered by | What the report gives it |
| --- | --- | --- |
| `host_probe` | 0, 1, 2 | build props, `ro.build.version.oneui` (which branch the switch is on), SDK, first API level, Treble, verified boot, kernel release, CPU |
| `host_rescue_guard` | 1 | `persist.sys.disable_rescue`, `sys.rescue_boot_count` and `crashrecovery.rescue_boot_count`, added to section 1 on 2026-12-31 |
| `host_ui_stop`, `host_ui_keep_stopped` | 7 | `service list` and every `init.svc.*`, which is what decides whether `ctl.stop zygote` names a service that exists |
| `host_ui_restore` | 7, plus the session's own record | the same service list, to check each service came back on the same pid |
| `host_watchdogs` | 10 | the watchdog nodes, and which one `system_server` holds open |
| `host_vendor_overlay` | 7, 9 | `/vendor/etc/vintf`, `/vendor/bin/hw`, vendor init files, the APEX list |
| `host_daemon_tables` | 3, partly | the `SYSTEMSERVERCLASSPATH` jars and their SHA-256; the transaction codes still need the `dexdump` command the function prints |
| `host_props_snapshot` | 1, partly | the full `getprop` with personal values removed is the before-state; there is no after-state read yet |
| `host_props_restore` | 9 | whether a `resetprop` exists and where, and whether a persist property survives: `props.restore`, added 2026-12-31 |
| `host_selinux_labels` | 8 | the policy directories, the `.cil` hashes, and the type list |
| `host_display_config` | 4, 5, 6 | `dumpsys SurfaceFlinger --display-id`, display config XML, input devices, port associations, backlight |
| `host_hal_shims` | 7 | the full `service list`, which is what says which vendor namespaces the guest must shim |
| `host_return_preconditions` | 11 | `sys.boot_completed`, the three init service states, and whether a stage is present: section 11, added 2026-12-31 |

All fourteen now have a read. Three of them were added to `probe.sh` on
2026-12-31 and are **not** in OneOS Probe 0.5.79, which was built before them: the
standalone `probe.sh` is the path that carries them today. Whether the app needs a
rebuild for them is an open item, not a decision taken here.

## Staging

The session scripts are shipped inside the app and written into the stage by
`oneos_root.sh` (`receive`). A new **session script** reaches a phone only if
these learn about it in the same change:

1. `app-android/app/build.gradle.kts`: `sessionScripts`, the map from the name
   in `$STAGE` to the file in the repository. The build hashes that map into
   `scripts.sha256`, so the staged copy is pinned, and a file in
   `switcher/assets/` that is in neither `sessionScripts` nor
   `switcherNotShipped` fails the build.
2. `app-android/app/src/full/assets/root/oneos_root.sh`: the `SCRIPTS` list. A
   name that is not in it is never received, so the session cannot source it.
3. The source point: `oneos_switch.sh` sources the profile after the One UI
   bodies and before the first call, and `return_to_oneui.sh` sources it before
   the return body. A profile that is staged but never sourced is a document,
   not a profile.

Two lists do **not** apply to a host profile, though an earlier version of this
section said they did: `PackageSets.kt` decides which files each **guest** image
gets, and `switcher/patches/*.guards.txt` pins the guest overlays
`guest_prepare.sh` binds over the guest's own files. A host script is neither; it
is received into `$STAGE` and sourced by the session.

`aosp.sh` is wired this way as of 2026-12-31: staged, sourced, and gated by
`host_profile_ready`. Until that landed it was a file nothing read, which is why
`host_watchdogs_record()` still lives in `oneos_switch.sh` as the One UI body the
profile overrides rather than a file of its own.
