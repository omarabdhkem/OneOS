# The twenty-two, named

`port-surface.md` splits the thirty-one patchers that name a Samsung surface into 22 that exist
because the **guest** is One UI, 7 because the **host** is One UI, and 2 that are about the Android
version and the container. A count is not a decision. This is the same twenty-two read one at a
time, answering one question each: if the guest were a GSI, what is there in place of the One UI
surface this patcher reaches?

**Nineteen of the twenty-two drop, and none is re-derived.** The port is smaller than the tree
suggests, and the reason is the whole finding: most of what the tree carries exists to patch One UI's
own code, and a GSI does not have that code.

Read from each patcher's own docstring and the file it patches. No device is needed for any of it.

**Three verdicts, and what each one means for pruning.**

- **Drops.** The code it patches is One UI's own. A GSI has no such code, so there is nothing to
  patch and nothing to replace. Delete it with the One UI guest.
- **Re-derived.** The failure it fixes is not One UI's, so a GSI guest can meet it too, in different
  code. The patch does not survive; the work does. (None of the twenty-two turned out to be this;
  the three undecided below are where it could.)
- **Undecided.** The tree cannot say which of the two it is. The deciding fact is named, and it is
  the device decision, not a reading.

## The nineteen that drop

| Patcher | The surface it touches | What a GSI guest has in its place |
| --- | --- | --- |
| `a16_call_listener_stub` | the guest's `services.jar`: a do-nothing `android.net.ConnectivityCallListenerService`, because the image's `framework-res.apk` declares one its own module lacks | a GSI's `framework-res` and its connectivity module come from one build, so every `InCallService` its manifest declares exists |
| `a16_camera` | the set's `framework_patched.jar` camera interface classes, restored to the image's numbering and renumbered to One UI 8's cameraserver | a GSI's `camera2` talks to the host's cameraserver; that ABI question is the host-side `pixel_camera_abi` and `pixel_camera_native`, already counted with the seven |
| `a16_camera_batch_off` | the image's `framework.jar`, `CameraDeviceImpl.configureStreamsChecked`, kept off Android 17's batch `configureStreams` | the same: a GSI's camera2 speaks its own host's camera interface |
| `guest_oemnetd_abi` | the guest's `services.jar`, `IOemNetd$Stub$Proxy`, renumbered to One UI's netd | a GSI has no `IOemNetd` at all, because that interface is Samsung's extension of netd; its netd calls are AOSP's and match the AOSP netd it reaches |
| `guest_sec_ims_signature` | the guest's `services.jar`, the `verifySignatures` carve-out that lets Samsung's `com.sec.imsservice` keep `android.uid.system` from the staged path | a GSI's telephony has its own IMS stack and there is no `com.sec.imsservice` to stage, so no carve-out to make |
| `guest_secims_members` | the guest's `framework.jar`: 36 stand-in members Samsung's IMS calls on standard Android classes | the same: the app that needs them is not in a GSI guest |
| `guest_secims_path_upgrade` | the second staged path of the same carve-out | the same |
| `guest_secims_ready` | the guest's `framework.jar`: the telephony-to-IMS attach that tells Samsung's app a call's callbacks may be delivered | the same |
| `oneui95_fold8_pdi_framework` | the Fold8 donor's `framework.jar`, Moneta's app-private storage fallback | a GSI has no Smart Suggestions and no Moneta process |
| `oneui_engmode_undeclared` | `framework.jar`, `EngineeringModeNative`, which waits forever on `ISehEngmode` | a GSI has no engineering-mode client and asks for no Samsung HAL |
| `oneui_mmac_empty_signer` | `services.jar`, `SELinuxMMAC.readSignerOrThrow`, where One UI's `ignore_mac_permissions_package` empties a signer stanza | AOSP's MMAC has no such flag, so no stanza is emptied and nothing throws |
| `oneui_moneta_fallback` | `framework.jar`, `SemPassStorageManager.getInstance` | no Samsung Keep storage and no Moneta in a GSI guest |
| `oneui_no_privacy_display` | `framework.jar`, `CoreRune`'s static initialiser and the Privacy Display flags | a GSI has no Privacy Display code paths at all |
| `oneui_privacy_display_controller_always` | `services.jar`, WindowManagerService's constructor | the same |
| `oneui_privacy_display_null_safe` | `services.jar`, WindowManagerService's binder calls | the same. These three are one feature's scaffolding begetting scaffolding: r2 turns the flags off, r3 null-checks what read them, r5 makes the object anyway |
| `oneui_sdhms_guest` | the image's SamsungDeviceHealthManagerService (Device Care's battery usage) | a GSI's battery stats are AOSP's; there is no SDHMS to keep alive |
| `oneui_sehbt_nowait` | `service-bluetooth`, `BluetoothManagerService.getSecBTAIDLServiceMockable`, which waits without a limit on `ISehBluetooth` | a GSI's BluetoothManagerService has no Samsung HAL call to wait on |
| `oneui_vaultkeeper_unreachable` | `services.jar`, `VaultKeeperService`, whose native library waits on `ISehVaultKeeper` | a GSI has no VaultKeeper and no DmcService |
| `samsung_no_knoxguard30` | `services.jar`, SystemServer starting `KnoxGuard30Service` | a GSI has no KnoxGuard, and no TA for it to fail to reach |

## The three the tree cannot settle

All three are the same question: **is the guest a different Android version from the host?** When it
is, One UI's code meets a framework or a module from another release, and the failures are real
regardless of which image carries the code. `guest_prepare.sh:600-606` turns `A17_ON_A16` on for
any session where the phone is SDK 36 and the guest's `build.prop` says SDK 37 - it does not ask
whether the guest is One UI. So a GSI guest of a later release on an older phone would enter the
same path, and these three would come back as new patches against the GSI's code.

| Patcher | The surface it touches | What would decide it |
| --- | --- | --- |
| `a16_boot_phase_attribution` | the guest's `services.jar`, `SystemServiceManager.startBootPhase` and its init-thread lambda: a failed boot phase no longer kills system_server | the GSI's SDK against the phone's. Same SDK, or a GSI that does not carry One UI's Bluetooth module, and it drops; a later GSI on an older phone and it is re-derived |
| `a16_bootphase_connectivity` | the guest's `services.jar`, `SystemServiceManager.lambda$startBootPhase$0`, narrowed to `ConnectivityServiceInitializer` | the same, plus whether the guest keeps the phone's tethering module: `A17_ON_A16` is what keeps it |
| `a16_connectivity_compat` | the image's `framework.jar`, `services.jar` and telephony code: every call into `framework-connectivity` and `framework-tethering` that the release branch does not have, each with a fallback | the same. The list itself is a scan of the image's jars against the release branch's API files, so it would have to be re-run for a GSI rather than carried over |

**The device and the guest release are one decision, not two.** These three are decided by the GSI's
SDK against the phone's, so "which phone" and "which guest image" cannot be answered separately: a
later GSI on an older phone brings three patchers back, and a GSI on the phone's own release does
not. The pruning table below is written for both answers, and the one he picks is the one that
applies.

## The six overlays

| Overlay | Targets | What it is for, and what replaces it |
| --- | --- | --- |
| `fold8_oneui95_framework` | `android` | One UI 9.5 framework resources for the Fold8 donor. A GSI's framework has no such resources, so there is nothing to overlay |
| `f8u_oneui95_framework` | `android` | the same for the Fold8 Ultra donor |
| `fold_oneui95_systemui` | `com.android.systemui` | One UI 9.5 SystemUI resources. A GSI's SystemUI is its own; there is nothing to overlay |
| `samcam_oneui_compat` | Samsung's camera app (`OneUiVersion.java.in`) | the app is not in a GSI guest |
| `samsung_brightness_range` | `android` | One UI's brightness range for the guest's slider against Samsung's composer. This one exists because the host's composer is Samsung's, so it goes with the Samsung host; it is one of the two host-side overlays, not one of the seven patchers |
| `samsung_brightness_range_34` | `android` | the same, for the later Android variant |

## What this makes the pruning decision

**With a GSI guest on a non-Samsung host:** all twenty-two go, and the seven host-side patchers go
with the One UI host they patch against. Of the thirty-one, **two carry over**: `a18_telecom_priv_app`
and `guest_power_guards`, which are about the Android version and the container. All six overlays go.
The three undecided are decided by the GSI's SDK against the phone's, which is the same decision as
the device.

**With a One UI guest on a non-Samsung host:** the seven host-side patchers and the two host
overlays go, and the twenty-two stay as they are. Five of them are the ones that matter there, and
they are already written for it: `oneui_engmode_undeclared`, `oneui_sehbt_nowait`,
`oneui_vaultkeeper_unreachable` and `samsung_no_knoxguard30` fix One UI waiting forever on a Samsung
HAL or service the phone does not have, and `oneui_sdhms_guest` fixes a Samsung app reading another
phone's thermal tables. A non-Samsung host is another phone without those HALs, so the same patches
apply unchanged - which is why they exist today for the A06, the A36 and the S23 family.

The difference between the two paragraphs is the whole of the guest-scope decision: under a GSI the
patcher tree is not port work at all, and under One UI it is already done.

**So the 16th is one question with three parts, not three questions.** Which phone, which guest
image, and whether non-Samsung is in scope at all: the guest image's release decides whether the
three undecided patchers come back, the phone decides what a GSI guest would have in place of the
host's HALs, and neither is answerable without the other. The table above is the answer under each
pairing, so the choice can be made in one sitting rather than in a sequence.
