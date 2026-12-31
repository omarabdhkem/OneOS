#!/system/bin/sh
# AOSP host profile: a phone whose stock system is AOSP or close to it (Pixel,
# Motorola, Nokia/HMD, Sony, Nothing), with root and an unlocked bootloader.
#
# Target assumptions, settled 2026-12-31:
#   - Android 12 (API 31) or newer. The floor is set by the guest image, not by
#     the host: a host and its guest must be the same Android version
#     (Gates.kt:524), and Android 12 guests exist as GSIs (LineageOS 19.1,
#     Google's aosp_arm64 build), so an Android 12 host with an Android 12 guest
#     is a valid pair. What changes between generations is the HAL era, and
#     host_probe records it: Android 12 hosts have HIDL composer 2.4 and audio
#     7.x, Android 13+ hosts have the AIDL composer3 and audio.core.IModule.
#   - 6 GB of RAM or more. One framework runs at a time (the host's is stopped),
#     so the cost is the guest's system_server + zygote + surfaceflinger on top
#     of the host's daemons and vendor HALs, which stay up.
#   - 15 GB free on /data: the image is 1-3 GB and the guest's own /data grows.
#
# STATUS: the four functions marked READY are written without a device: two read
# the host (host_probe, host_watchdogs) and two act on it (host_ui_stop,
# host_ui_keep_stopped). None of them has run on a phone. Every other function
# is an OPEN QUESTION: it prints the
# exact command that answers it and returns non-zero, so a session stops in the
# preflight instead of half-switching a phone on a guess.
#
# It is staged as `aosp.sh` and sourced by oneos_switch.sh when
# `ro.build.version.oneui` is empty (the branch that does nothing on a Samsung
# host), and again by return_to_oneui.sh for the return body. `host_profile_ready`
# is what makes that safe to do today: it returns non-zero while any function is
# still an open question, so a session refuses in the preflight instead of
# switching a phone this profile cannot give back. README.md has the contract and
# the staging rule.

host_profile_name() { echo "aosp"; }

# host_open_question <what> <command that answers it>
host_open_question() {
    echo "host profile aosp: OPEN QUESTION: $1"
    echo "host profile aosp: answer it with: $2"
    return 1
}

# READY. Reads the host facts the rest of the profile branches on. Fails when
# the host is below the Android 12 floor (SDK 31), which is a refusal, not a
# warning.
host_probe() {
    HOST_SDK=$(getprop ro.build.version.sdk)
    HOST_BRAND=$(getprop ro.product.brand)
    HOST_MODEL=$(getprop ro.product.model)
    HOST_DEVICE=$(getprop ro.product.device)
    HOST_SOC=$(getprop ro.soc.model)
    HOST_ABI64=$(getprop ro.product.cpu.abilist64)
    HOST_BUILD=$(getprop ro.build.fingerprint)
    case "$HOST_SDK" in
        ''|*[!0-9]*)
            echo "host profile aosp: ro.build.version.sdk is '$HOST_SDK'; cannot tell the Android version"
            return 1 ;;
    esac
    if [ "$HOST_SDK" -lt 31 ]; then
        echo "host profile aosp: Android SDK $HOST_SDK is below the floor (31 = Android 12):"
        echo "  no Android ${HOST_SDK} guest image exists, and the host and its guest must be the same version."
        return 1
    fi
    case "$HOST_ABI64" in
        *arm64-v8a*) ;;
        *) echo "host profile aosp: no arm64-v8a in ro.product.cpu.abilist64 ('$HOST_ABI64')"; return 1 ;;
    esac
    # HAL era: the guest has to be built for this, so it is a host fact.
    if service list 2>/dev/null | grep -q 'composer3'; then
        HOST_HAL_ERA=aidl
    elif service list 2>/dev/null | grep -q 'graphics.composer@2'; then
        HOST_HAL_ERA=hidl
    else
        HOST_HAL_ERA=unknown
    fi
    echo "host profile aosp: $HOST_BRAND $HOST_MODEL ($HOST_DEVICE), SDK $HOST_SDK, $HOST_SOC, HAL era $HOST_HAL_ERA"
    return 0
}

# READY. The init service names are AOSP's, so they are the same on every host
# that is not an OEM rewrite: zygote, zygote_secondary on 64/32 phones, and
# surfaceflinger. Stopping them is what makes one framework run at a time.
host_ui_stop() {
    setprop ctl.stop zygote
    [ -n "$(getprop init.svc.zygote_secondary)" ] && setprop ctl.stop zygote_secondary
    setprop ctl.stop surfaceflinger
    setprop ctl.stop bootanim
    # A stop that did not happen is a refusal, not a warning: the guest would
    # start next to a live framework, which is the one state the switch must
    # never enter. init reports the state a moment after the call.
    i=0
    while [ $i -lt 50 ]; do
        st=$(getprop init.svc.zygote)
        [ "$st" = stopped ] && return 0
        sleep 0.2
        i=$((i + 1))
    done
    echo "host profile aosp: zygote is '$(getprop init.svc.zygote)' after ctl.stop; refusing"
    return 1
}

# READY. init restarts what it is told to stop, and a vendor composer's .rc can
# carry "onrestart restart surfaceflinger"; this keeps them down. The loop ends
# when return_to_oneui.sh matches its command line, exactly as on One UI.
host_ui_keep_stopped() {
    nohup sh -c "while true; do for s in zygote zygote_secondary surfaceflinger bootanim; do
        [ \"\$(getprop init.svc.\$s)\" = running ] && setprop ctl.stop \$s; done; sleep 0.5; done" \
        </dev/null >/dev/null 2>&1 &
    return 0
}

# READY. RescueParty is AOSP's own recovery: after repeated boot loops it can
# factory-reset the phone, so the session holds it off. Its flag is
# persist.sys.disable_rescue and its counter is sys.rescue_boot_count, both AOSP
# properties, so plain setprop is the write; One UI's property area, which the
# Samsung body writes through, does not exist here. Android 16+ counts the same
# boots in crashrecovery.* and that property is only written where the host
# already has it.
host_rescue_guard() {
    setprop persist.sys.disable_rescue true
    setprop sys.rescue_boot_count 0
    [ -n "$(getprop crashrecovery.rescue_boot_count)" ] && setprop crashrecovery.rescue_boot_count 0
    [ "$(getprop persist.sys.disable_rescue)" = true ] || {
        echo "host profile aosp: persist.sys.disable_rescue did not take; RescueParty can factory-reset this phone after repeated boot loops"
        return 1
    }
    return 0
}

# READY. The guest's userspace is unlabelled for this host's policy, so the
# session runs permissive and the return restores enforcing. setenforce is
# AOSP's own tool, so the write is the same; what differs per host is whether it
# is allowed at all, and a session that proceeds under enforcing fails deep
# inside the guest's system_server with confusing EACCES/ENOENT instead of
# saying why. So this returns 1 when the mode did not change.
host_selinux_permissive() {
    setenforce 0 2>/dev/null || true
    _mode=$(getenforce 2>/dev/null || echo unknown)
    echo "host profile aosp: SELinux mode: $_mode"
    if [ "$_mode" != "Permissive" ]; then
        echo "host profile aosp: SELinux is '$_mode' after setenforce 0; the guest cannot run under enforcing"
        return 1
    fi
    return 0
}

# OPEN QUESTION. The guest's touch has to be wired to the host's touch devices:
# which device nodes exist, what the host calls them, and which display each is
# associated with. On One UI the names are sec_touchscreen and sec_touchscreen2
# and the associations come from the host's input-port-associations.xml, with
# ports 147/148 as the fallback. On AOSP the names are the image's own and the
# file is in a different place, and nobody has read it on a phone yet, so this
# refuses rather than wiring touch to a device that is not there.
#
# The code that does this today is in guest_start.sh (283-300), not in the
# switch: moving it is a guest change, not a host extraction, which is why this
# function exists in the contract before it exists as an extraction.
host_input_ports() {
    host_open_question "this host's touch device names and the display each is associated with" \
        "cat /vendor/etc/input-port-associations.xml /odm/etc/input-port-associations.xml 2>/dev/null; getevent -pl | grep -E 'add device|name:'; cat /proc/bus/input/devices"
}

# READY. What has to be true before the in-place return may start. The checks are
# the same on this host as on One UI because the tools are: busybox from the root
# manager, a resetprop to put persist.* back, the baseline the switch took on
# this very boot, and the host's own vold among the recorded service pids. What
# is host-specific is where the root manager keeps resetprop: the list below is
# the Magisk, KernelSU and APatch paths, and a host whose manager puts it
# somewhere else adds that path here and nowhere else.
#
# It sets MODE (the decision) rather than returning it, which is why it is not
# conforming yet; the caller reads MODE after it.
host_return_preconditions() {
    RP=""
    for c in /data/adb/ksu/bin/resetprop /data/adb/ap/bin/resetprop /data/adb/magisk/resetprop /debug_ramdisk/resetprop /sbin/resetprop; do
        [ -x "$c" ] && { RP=$c; break; }
    done
    why=""
    case "$(getprop oneos.guest.powerctl)" in shutdown*) why="the guest asked to shut down" ;; esac
    [ -n "$BB" ] || why="no busybox"
    [ -n "$RP" ] || why="no resetprop"
    [ -s "$BASE/apex" ] && [ -s "$BASE/props" ] && [ -s "$BASE/svcpid" ] || why="no baseline from the switch"
    [ "$(cat "$BASE/boot_id" 2>/dev/null)" = "$(cat /proc/sys/kernel/random/boot_id 2>/dev/null)" ] || why="the baseline is from another boot"
    grep -q '^vold [0-9]' "$BASE/svcpid" 2>/dev/null || why="this host's vold was not found at the switch"
    grep -q " $STAGE_ROOT/" /proc/mounts && why="stage mounts left"
    if [ -n "$why" ]; then
        echo "host profile aosp: in place not possible ($why): rebooting instead"
        MODE=reboot
    fi
    return 0
}

# OPEN QUESTION. One UI reports its camera cutout as a rect in the size it runs
# the panel at, with a lens box inside it. AOSP prints a cutout in dumpsys
# display and in the display config XML, but nobody has confirmed on a phone
# which of the two carries the lens, and a hole in the wrong place puts the
# guest's camera overlays over the screen. The command below answers it.
host_cutout_holes() {
    host_open_question "where this host reports its camera cutout, and whether it reports a lens box inside it" \
        "dumpsys display | grep -m3 -i cutout; cat /vendor/etc/displayconfig/*.xml 2>/dev/null | head -n 80; getprop ro.oplus.display.screenhole.positon"
}

# OPEN QUESTION. One UI's status bar height, cutout spec and corner radius come
# out of its display dump and its window dump. AOSP prints a cutout in dumpsys
# display and the status bar frame in dumpsys window, but the shape has not been
# confirmed on a phone, and a spec that is wrong puts the guest's overlays in the
# wrong place, so this refuses instead of guessing.
host_statusbar_spec() {
    host_open_question "this host's status bar height, cutout spec and corner radius, in the form the overlays need" \
        "dumpsys display | grep -m1 -E 'DisplayDeviceInfo|cutout'; dumpsys window | grep -m1 'type=statusBars frame='; dumpsys SurfaceFlinger --display-id"
}

# READY. The panel's physical size in pixels, which guest_prepare.sh uses as the
# stable display size for an image built for another panel. AOSP's wm prints it
# as "Physical size: 1080x2340"; One UI's comes out of the display dump instead,
# which is why this is a host fact. MPW, the caller's physical width, is not
# read here: on this host the same command gives both numbers, so the body does
# not depend on the caller having parsed anything.
host_panel_size() {
    rm -f "$STAGE/host_panel_size"
    _wm=$(wm size 2>/dev/null | sed -n 's/^Physical size: \([0-9][0-9]*\)x\([0-9][0-9]*\)$/\1 \2/p' | head -n 1)
    set -- $_wm
    if [ $# -ne 2 ]; then
        echo "host profile aosp: wm size gave no physical size ('$(wm size 2>/dev/null | head -n 1)'); not writing one"
        return 1
    fi
    if [ "$1" -lt 320 ] || [ "$2" -lt 320 ]; then
        echo "host profile aosp: wm size says $1x$2, below the 320x320 floor; not writing one"
        return 1
    fi
    echo "$1 $2" > "$STAGE/host_panel_size"
    return 0
}

# READY. Which watchdog the host's own system_server held open, plus any node
# the kernel lists as a software watchdog. Same discovery as One UI's, because
# the Samsung version was already discovery-based, not a fixed path.
host_watchdogs() {
    [ -d "$STAGE" ] || { echo "host profile aosp: stage $STAGE does not exist"; return 1; }
    rm -f "$STAGE/host_softdog_nodes"
    for p in $(pidof system_server); do
        for fd in /proc/$p/fd/*; do
            t=$(readlink "$fd" 2>/dev/null)
            case "$t" in /dev/watchdog*|/dev/softdog*) echo "$t" ;; esac
        done
    done 2>/dev/null | sort -u > "$STAGE/host_softdog_nodes"
    for w in /sys/class/watchdog/watchdog*; do
        [ -d "$w" ] || continue
        case "$(cat "$w/identity" 2>/dev/null)" in
            *[Ss]oftware*) echo "/dev/${w##*/}" ;;
        esac
    done 2>/dev/null >> "$STAGE/host_softdog_nodes"
    sort -u -o "$STAGE/host_softdog_nodes" "$STAGE/host_softdog_nodes" 2>/dev/null
    [ -s "$STAGE/host_softdog_nodes" ] || rm -f "$STAGE/host_softdog_nodes"
    echo "host profile aosp: watchdog nodes: $(tr '\n' ' ' < "$STAGE/host_softdog_nodes" 2>/dev/null)"
    return 0
}

host_ui_restore() {
    host_open_question "what the host must be given back, in what order" \
        "run the probe (switcher/hosts/probe.sh) on this host and send the report; the restore order follows from which services the switch stopped"
}

# The name oneos_switch.sh calls today: host_watchdogs_record is the Samsung
# function the seam was cut from. The contract name is host_watchdogs, and the
# call site is renamed when the seam is finished; until then both resolve here.
host_watchdogs_record() { host_watchdogs; }

# The contract's one precondition check: a profile says whether it can finish a
# session before one starts. oneos_switch.sh refuses the session when this
# returns non-zero, so the phone is never switched by a profile that cannot give
# it back. It names every function still open rather than counting them, so the
# refusal tells the tester what is missing. Delete a name here when its function
# stops being an open question above.
host_profile_ready() {
    OPEN="host_ui_restore host_statusbar_spec host_cutout_holes host_input_ports host_vendor_overlay host_daemon_tables host_props_snapshot host_props_restore host_selinux_labels host_display_config host_hal_shims"
    [ -z "$OPEN" ] && return 0
    echo "host profile aosp: not ready on this phone: still an open question: $OPEN"
    echo "host profile aosp: each one prints the command that answers it; the answers come from probe.sh on the phone"
    return 1
}

host_vendor_overlay() {
    host_open_question "which vendor paths the guest is given, and with which overlay (on Android 12 expect fewer: the HALs are HIDL and stable)" \
        "ls -l /vendor/etc/vintf/manifest.xml /odm/etc/vintf/manifest/; service list | grep -E 'composer|audio|radio|sensors'"
}

host_daemon_tables() {
    host_open_question "the binder transaction tables of this host's installd, camera and netd" \
        "unzip -p /system/framework/framework.jar 'classes*.dex' > /tmp/f.dex; /apex/com.android.art/bin/dexdump -d /tmp/f.dex > /tmp/f.txt; scripts/aidl-table.py /tmp/f.txt android.os.IInstalld android.hardware.ICameraService"
}

host_props_snapshot() {
    host_open_question "which properties this host's session changes and must get back" \
        "getprop | grep -E '^\\[(persist|ro)\\.' > /data/local/tmp/host-props-before.txt  (run it before a session and again after)"
}

host_props_restore() {
    host_open_question "how this host takes a property back after boot (setprop, resetprop, or a reboot)" \
        "getprop init.svc.<service> and resetprop --help on this host; the One UI path uses resetprop for persist.* and ro.*"
}

host_selinux_labels() {
    host_open_question "which policy types exist on this host, and what may be relabelled" \
        "getenforce; grep -h -o -E '^\\(type [^ )]+' /system/etc/selinux/*.cil /vendor/etc/selinux/*.cil | sort -u"
}

host_display_config() {
    host_open_question "this host's display and input-port configuration, and whether the guest can reuse it" \
        "dumpsys SurfaceFlinger --display-id; cat /vendor/etc/displayconfig/*.xml /vendor/etc/input-port-associations.xml"
}

host_hal_shims() {
    host_open_question "which vendor HAL namespaces this host registers, so the guest knows what to shim (smaller on Android 12: HIDL is stable ABI)" \
        "service list | sed -n -E 's/^[0-9]+[[:space:]]+([^:]+):.*/\\1/p' | grep -v '^android\\.'"
}

host_return_preconditions() {
    host_open_question "what must be true before the return may start on this host" \
        "getprop init.svc.zygote; dumpsys SurfaceFlinger --display-id; cat /data/local/tmp/oneos/session.env (if a session ran)"
}
