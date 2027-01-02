# Tester runbook: a non-Samsung phone

OneOS runs a second Android next to One UI on a Samsung phone. This phase is
the work to make it run next to **another brand's** stock system, and it starts
by collecting facts from real phones, because every profile so far has been
written from a phone somebody could hold.

**Nothing in this phase switches your phone.** Everything below only reads. The
host profile now loads: `aosp.sh` is staged with the app and sourced by the
switch. It stops itself before the first change: `host_profile_ready` returns
non-zero while eleven of its nineteen functions are open questions, so the switch
refuses the session in the preflight and prints the list. If you see
`Host profile: aosp, <brand> <model>, SDK 31` followed by `PREFLIGHT REFUSED`
and a list of `host_*` names, that is the expected result today: the profile
loaded, read your phone, and declined to switch a phone it cannot give back.
Your report is what closes those names.

## What your phone has to be

| | |
| --- | --- |
| Android | **12 or newer.** The host and the guest must be the same Android version, so an Android 12 phone gets an Android 12 guest: LineageOS 19.1 (933.8 MB) or Google's AOSP 12 GSI (~892 MiB). Android 11 and older has no guest image and is not a target. |
| RAM | **6 GB or more.** One framework runs at a time, so the cost is the guest's on top of the host's daemons. |
| Free space on `/data` | **15 GB.** The image is 1-3 GB and the guest's own data grows. |
| Root | **Required.** KernelSU is what the project is tested with; Magisk and APatch are detected but untested. |
| Bootloader | Unlocked, or root obtained without unlocking. A locked phone cannot be helped. |
| Brand | Anything that is not Samsung: Pixel, Motorola, Nokia/HMD, Sony, Nothing, OnePlus, Xiaomi, Oppo. The closer the stock system is to AOSP, the smaller the work. |
| The guest on your phone | A GSI of the **same Android version**: Android 12 -> Google's AOSP 12 build; 12L -> LineageOS 19.1; 13 -> LineageOS 20; 14 -> LineageOS 21; 15 -> LineageOS 22. All under 1.5 GB. `MATRIX.md` has the sizes and the empty cells. It carries no brand skin, so what you get is a second, lighter system, not another company's UI. |

Do not start if the phone is your only phone and you cannot afford to lose what
is on it. Nothing here touches your data, but a report is not worth a risk you
have not thought about.

## Step 1: the probe app (5 minutes)

1. Install **OneOS Probe 0.5.79** (38.6 MB), the read-only edition. It is not in
   the GitHub releases; it is in the project's mirror:
   `https://huggingface.co/datasets/fahadalijaved/OneOS-mirror/resolve/main/releases/v0.5.79/OneOS-Probe-0.5.79.apk`
2. Allow it in your root manager **before** opening it: KernelSU or Magisk ›
   superuser › add OneOS Probe.
3. Open it and tap **Check this phone**. It reads without root. A row saying
   the phone is not a Samsung is expected; nothing else should stop you.
4. Tap **Run tests**, accept the dialog, allow root if asked again. It takes one
   to five minutes; keep it in the foreground.
5. Tap **View and share findings**, then **Save to Downloads**. That zip is
   what you send.

The app removes IMEI, serial numbers, MAC addresses, SIM and phone numbers and
Wi-Fi names before it writes anything. Every file in the zip is readable by you
before you send it.

## Step 2: if the app refuses (2 minutes)

The probe edition may refuse on a phone it does not know, or the tests screen
may not appear. Then run the standalone probe, which makes the same reads:

1. Copy `probe.sh` (in this folder) to the phone, into `Download`.
2. In Termux, or over adb from a computer:

   ```
   su -c 'sh /sdcard/Download/probe.sh'
   ```

3. It prints the report and writes `oneos-probe-<date>-<time>.txt` into
   `Download`. Send that file.

   Section 12 of the report is the port sheet: what a non-Samsung host has to
   provide, one row per datum. Two rows need more than one run or a slow tool,
   and each says so in its own output. `--props-after` prints the property diff
   against the snapshot the previous run wrote (`oneos-props-before.txt`, same
   folder), and `--no-tables` skips the dexdump of the phone's own jars, the
   slow row (up to four minutes per jar). `sh probe.sh --help` lists both.

It reads only: no file is written except the report, the property snapshot
`oneos-props-before.txt`, and a temporary copy of a jar's dex that is removed
before it finishes. No property or setting is changed, nothing is started or
stopped. It removes the same personal values before writing.

## What to send back

- The findings zip from the app, **or** the `.txt` from `probe.sh`.
- One line about the phone: model, Android version, how much RAM.
- Whether you are willing to test a build later on this phone.

If you are testing a guest image, say which file you used; `MATRIX.md` lists
the one for your Android version, and two of them (the Google AOSP build and
LineageOS 20) need unpacking to `.img.gz` first, which the app checks by SHA.

Send it in the project's Telegram group (`https://t.me/TheOneOS`, **Phone
reports**), or to whoever gave you this runbook.

Never send: your IMEI, a photo of your SIM tray, your Google account, a
screenshot of your lock screen, or a password. Nothing here needs any of them.

## What happens with it

The report says which of these your phone has, and the profile is written from
the answers:

- which init services carry the UI, and whether stopping them leaves the vendor
  HALs running;
- which watchdog your `system_server` holds, and whether the kernel calls it a
  software one;
- the binder transaction tables of your `installd`, camera and netd, generated
  from your own `framework.jar`;
- which `vendor.*` HAL namespaces you register, which decides how much has to be
  shimmed;
- your display and input-port configuration;
- whether your SELinux policy has the types the session relabels.

You get one of two answers: a profile file for your phone, or "this phone is not
a target" with the reason. Nothing is promised before the report arrives.

## When it stops

| What you see | What it means | What to do |
| --- | --- | --- |
| `su: not found`, or no root prompt | No root, or the app was not allowed | Allow it in KernelSU/Magisk › superuser, then run again |
| "Not a Samsung phone" | Expected on your phone. It is a report row, not a stop | Carry on with Run tests |
| Run tests is missing, or the app closes | The probe edition refuses this phone | Use `probe.sh` (Step 2) |
| `Android SDK 3x is below the floor (31)` | Android 11 or older | Nothing to do yet: no guest image exists for it |
| `no arm64-v8a` | 32-bit-only phone | Not a target |
| A section of the report is empty | The phone does not have that thing, or root did not answer for it | Send it anyway; an empty section is an answer |
| The report is huge | Normal: the property dump is the biggest part | Send the zip; if the channel refuses it, send `props/key.txt`, `hal/services.txt`, `display/*.xml`, `input/*.xml` and `root/manager.txt` |

## Safety

- This phase reads. It does not switch, mount, flash or change a setting.
- If a later build does switch, it will refuse rather than guess: a refused
  switch leaves your stock system exactly as it was.
- The one failure that costs a phone is a guest reaching the stock system's
  data. That is why the switch asks you to remove your screen lock first: with a
  lock set, a phone that cannot come back needs a factory reset, not a repair.
