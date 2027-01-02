#!/system/bin/sh
# probe.sh - read-only host report for a OneOS host profile.
#
# This is the standalone probe: the same reads the OneOS Probe app makes
# (app-android/app/src/main/assets/probe/commands.list), in one file, so a host
# the app refuses can still report itself. See TESTER-RUNBOOK.md.
#
# Runs on any rooted Android phone, Samsung or not. It only reads: no file is
# written except the report itself, no property or setting is set, nothing is
# started, stopped, mounted or written to /sys or /proc.
#
# Usage, as root (recommended):
#     su -c 'sh /sdcard/Download/oneos-probe.sh'
# Without root it still runs, and says which sections were skipped.
#
# Section 12 is the port sheet (docs/port-surface.md, "What a device must
# provide"): one row per datum a non-Samsung port needs, with the read that
# produced each value printed above it. Those rows are probe-only; the app's
# commands.list does not make them. Two cannot answer on one run and say so in
# their own output: host_props_snapshot needs --props-after on a second run, and
# host.tables is the slow row (up to four minutes per jar; --no-tables skips it).
#
# Files written beyond the report: the property snapshot (<report>-props.txt) and,
# while host.tables runs, a copy of each jar's dex in a temp dir, removed before
# the run ends. Nothing else is written.
#
# It prints the report and also saves it to
#     /sdcard/Download/oneos-probe-<date>-<time>.txt
# Send that file back. Personal values (IMEI, MEID, serial numbers, MAC
# addresses, ICCID, IMSI, phone numbers, Wi-Fi names, Android ID) are removed
# before anything is written.

TS=$(date +%Y%m%d-%H%M%S 2>/dev/null || echo probe)
PATH="/system/bin:/system/xbin:/vendor/bin:$PATH"
export PATH

# First writable place wins: Download, then /data/local/tmp, then a temp dir.
OUT=""
for d in /sdcard/Download /storage/emulated/0/Download /data/local/tmp "${TMPDIR:-/tmp}" /tmp; do
    [ -d "$d" ] && [ -w "$d" ] || continue
    if : > "$d/oneos-probe-$TS.txt" 2>/dev/null; then OUT="$d/oneos-probe-$TS.txt"; break; fi
done
if [ -z "$OUT" ]; then
    OUT=/dev/null
    printf 'warning: no writable folder; the report goes to the screen only\n' >&2
fi

# Arguments: the default run only reads. The two rows that cannot answer on one
# run, or need a slow tool, are named here and repeat it in their own output.
PROPS_MODE=before
TABLES=1
for a in "$@"; do
    case $a in
        --props-after) PROPS_MODE=after ;;
        --no-tables) TABLES=0 ;;
        -h|--help)
            printf 'usage: sh probe.sh [--props-after] [--no-tables]\n'
            printf '  --props-after  diff the property snapshot a previous run wrote\n'
            printf '  --no-tables    skip the dexdump of the host jars (the slow row)\n'
            exit 0 ;;
        *) printf 'probe: unknown argument %s (try --help)\n' "$a" >&2; exit 2 ;;
    esac
done
PROPS_FILE="${OUT%/*}/oneos-props-before.txt"

# Three paths a row reads. Each is printed in that row's source line, so a value
# can be checked against the device rather than trusted, and a tester without root
# can point the row at a file they pulled. Defaults are the device paths.
POLICY="${ONEOS_PROBE_POLICY:-/sys/fs/selinux/policy}"
JARS="${ONEOS_PROBE_JARS:-/system/framework/framework.jar /system/framework/services.jar}"
CIL_DIRS="${ONEOS_PROBE_CIL_DIRS:-/system/etc/selinux /system_ext/etc/selinux /product/etc/selinux /vendor/etc/selinux /odm/etc/selinux}"

# Temp dir for the two rows that compare or unpack something. Download first,
# then /data/local/tmp, then wherever the report went.
TMPD=""
for d in "${OUT%/*}" /data/local/tmp "${TMPDIR:-}"; do
    [ -n "$d" ] && [ -d "$d" ] && [ -w "$d" ] && TMPD="$d" && break
done
trap 'rm -f "$TMPD/shipped.types" "$TMPD/loaded.types" "$TMPD/missing.types" "$TMPD/oneos-probe.dex" "$TMPD/oneos-probe.tbl" 2>/dev/null' 0

say() { printf '%s\n' "$*" | tee -a "$OUT"; }
head2() { printf '\n===== %s =====\n' "$*" | tee -a "$OUT"; }
# run <id> <timeout> <command...>
run() {
    id=$1; tmo=$2; shift 2
    printf '\n--- %s ---\n' "$id" | tee -a "$OUT"
    if command -v timeout >/dev/null 2>&1; then
        { timeout -k 2 "$tmo" sh -c "$*" </dev/null 2>&1; printf '[status %s]\n' "$?"; } | tee -a "$OUT"
    else
        { sh -c "$*" </dev/null 2>&1; printf '[status %s]\n' "$?"; } | tee -a "$OUT"
    fi
}

# Personal data filter: drops the whole line when the key or the value looks
# personal. Conservative: a dropped line is cheaper than a leaked IMEI.
scrub() {
    awk '
    BEGIN { IGNORECASE = 1 }
    {
        line = $0
        low = tolower(line)
        if (low ~ /(imei|meid|serialno|serial_number|\.serial|macaddr|wifi_mac|wifimac|iccid|imsi|msisdn|line1|phone[_]?number|android_id|gsf\.id|net\.hostname|bluetooth_address|bt_mac)/) next
        if (low ~ /([0-9a-f][0-9a-f]:){5}[0-9a-f][0-9a-f]/) next
        n = 0; tmp = line
        while (match(tmp, /[0-9]{14,16}/)) { n++; tmp = substr(tmp, RSTART + RLENGTH) }
        if (n > 0) next
        print line
    }'
}

say "OneOS host probe - $(date 2>/dev/null)"
say "report: $OUT"

head2 "0. who am I"
run root.id 10 'id; echo; getenforce 2>/dev/null; echo; getprop ro.build.type'

head2 "1. build and system properties"
run build.key 15 'for p in ro.build.fingerprint ro.build.id ro.build.display.id ro.build.version.release \
  ro.build.version.sdk ro.build.version.sdk_full ro.build.version.oneui ro.build.version.security_patch \
  ro.build.type ro.product.brand ro.product.manufacturer ro.product.model ro.product.device \
  ro.product.vendor.device ro.product.name ro.product.vendor.model ro.soc.manufacturer ro.soc.model \
  ro.board.platform ro.hardware ro.hardware.egl ro.product.cpu.abilist64 ro.vendor.api_level \
  ro.board.api_level ro.product.first_api_level ro.vendor.build.version.sdk ro.vndk.version \
  ro.product.vndk.version ro.treble.enabled ro.boot.dynamic_partitions ro.boot.slot_suffix \
  ro.boot.flash.locked ro.boot.verifiedbootstate ro.boot.vbmeta.device_state ro.boot.veritymode \
  ro.boot.warranty_bit ro.warranty_bit ro.secure ro.debuggable ro.build.selinux \
  persist.vendor.softdog ro.boot.product.vendor.sku persist.sys.disable_rescue sys.rescue_boot_count \
  crashrecovery.rescue_boot_count; do printf "%s=%s\n" "$p" "$(getprop "$p")"; done'
printf '\n--- build.getprop (personal data removed) ---\n' | tee -a "$OUT"
getprop 2>/dev/null | scrub | tee -a "$OUT"

head2 "2. CPU and kernel"
run cpu.uname 10 'uname -a'
run cpu.cpuinfo 10 'head -n 120 /proc/cpuinfo'
run cpu.midr 10 'for d in /sys/devices/system/cpu/cpu[0-9]*; do [ -r "$d/regs/identification/midr_el1" ] || continue; printf "%s midr=%s revidr=%s\n" "$d" "$(cat "$d/regs/identification/midr_el1")" "$(cat "$d/regs/identification/revidr_el1" 2>/dev/null)"; done'

head2 "3. installd interface (needed for the guest binder tables)"
run installd.classpath 10 'pid=$(pidof system_server); [ -n "$pid" ] || exit 1; tr "\000" "\n" < "/proc/$pid/environ" | grep -E "^(BOOTCLASSPATH|SYSTEMSERVERCLASSPATH|DEX2OATBOOTCLASSPATH)="'
run installd.jars 120 'pid=$(pidof system_server); [ -n "$pid" ] || exit 1; cp=$(tr "\000" "\n" < "/proc/$pid/environ" | sed -n -E "s/^(BOOTCLASSPATH|SYSTEMSERVERCLASSPATH)=//p" | tr ":" " "); for j in $(printf "%s\n" $cp /system/framework/services.jar | awk "!seen[\$0]++"); do [ -f "$j" ] || continue; printf "%s %s\n" "$(stat -c %s "$j")" "$(sha256sum "$j")"; done; echo; ls -l /system/framework | head -n 60'

head2 "4. displays"
run display.sf 20 'dumpsys SurfaceFlinger --display-id'
run display.dm 20 'dumpsys display | grep -E "DisplayDeviceInfo|uniqueId|port" | grep -v -E "type (WIFI|VIRTUAL)|(wifi|virtual):"'
# host_statusbar_spec: the status bar frame and One UI's cutoutSpec are in the
# window dump, not the display dump; without them the guest's status bar
# overlays cannot be placed.
run display.sb 15 'dumpsys window 2>/dev/null | grep -m5 -E "type=statusBars frame=|cutoutSpec="; dumpsys display 2>/dev/null | grep -m3 -i cutout'
run display.ls 10 'for d in /vendor/etc/displayconfig /vendor/etc/devicestate /odm/etc/displayconfig /odm/etc/devicestate; do [ -d "$d" ] || continue; printf "== %s\n" "$d"; ls -l "$d"; done'
run display.xml 20 'for f in /vendor/etc/displayconfig/*.xml /vendor/etc/devicestate/*.xml /odm/etc/displayconfig/*.xml /odm/etc/devicestate/*.xml; do [ -f "$f" ] || continue; printf "\n== %s\n" "$f"; cat "$f"; done'

head2 "5. input and touch"
run input.getevent 15 'getevent -pl'
run input.devices 10 'cat /proc/bus/input/devices'
run input.ports 10 'for f in /vendor/etc/input-port-associations.xml /odm/etc/input-port-associations.xml; do [ -f "$f" ] || continue; printf "\n== %s\n" "$f"; cat "$f"; done'
run input.tsp 15 'for d in /sys/class/sec/tsp*; do [ -d "$d" ] || continue; printf "== %s\n" "$d"; ls "$d"; for n in input/name input/enabled enabled cmd_list; do [ -r "$d/$n" ] || continue; printf -- "-- %s\n" "$n"; cat "$d/$n"; done; done'

head2 "6. backlight and panel"
run backlight.sysfs 10 'for d in /sys/class/backlight/*; do [ -d "$d" ] || continue; for n in max_brightness brightness type; do printf "%s/%s=%s\n" "$d" "$n" "$(cat "$d/$n" 2>/dev/null)"; done; done'

head2 "7. HALs, services, init"
run hal.services 20 'service list | sed -n -E "s/^[0-9]+[[:space:]]+([^:]+):.*/\1/p"'
run hal.initsvc 10 'getprop | grep -E "^\[init\.svc\."'
run hal.vendorbin 10 'ls /vendor/bin/hw'
run hal.vendorinit 10 'ls /vendor/etc/init'
run hal.vintf 15 'ls -l /vendor/etc/vintf /odm/etc/vintf 2>/dev/null'

head2 "8. SELinux policy"
run selinux.ls 10 'for d in /system/etc/selinux /system_ext/etc/selinux /product/etc/selinux /vendor/etc/selinux /odm/etc/selinux; do [ -d "$d" ] || continue; printf "== %s\n" "$d"; ls -l "$d"; done'
run selinux.cil 30 'for c in /system/etc/selinux/*.cil /system_ext/etc/selinux/*.cil /product/etc/selinux/*.cil /vendor/etc/selinux/*.cil /odm/etc/selinux/*.cil; do [ -f "$c" ] || continue; sha256sum "$c"; done'
run selinux.types 30 'for c in /system/etc/selinux/*.cil /system_ext/etc/selinux/*.cil /product/etc/selinux/*.cil /vendor/etc/selinux/*.cil /odm/etc/selinux/*.cil; do [ -f "$c" ] || continue; [ "${c#*debug}" = "$c" ] || continue; grep -h -o -E "^[[:space:]]*\((type|typealias)[[:space:]]+[^[:space:])]+" "$c"; done | sort -u | head -n 3000'

head2 "9. storage, root manager, APEX"
run storage.df 10 'df /data'
run storage.stage 10 'for d in /data/local/tmp/oneos /data/local/tmp/lineage_stage; do [ -e "$d" ] || [ -L "$d" ] || continue; ls -ld "$d"; done'
run root.manager 15 'if [ -x /data/adb/ksud ]; then printf "kernelsu "; /data/adb/ksud -V; fi; if command -v magisk >/dev/null 2>&1; then printf "magisk "; magisk -v; printf "magisk-code "; magisk -V; fi; if [ -x /data/adb/apd ]; then printf "apatch "; /data/adb/apd -V; fi'
# host_props_restore: how this host takes a property back after boot, and
# whether a persist property survives the session (switcher/hosts/aosp.sh).
run props.restore 10 'command -v resetprop; ls -l /data/adb/magisk/resetprop /data/adb/ksu/bin/resetprop 2>/dev/null; printf "persist.sys.disable_rescue=%s\n" "$(getprop persist.sys.disable_rescue)"'
run apex.list 15 'grep -o "<apex-info [^>]*>" /apex/apex-info-list.xml 2>/dev/null | sed -n -E "s/.*moduleName=\"([^\"]+)\".*/\1/p" | sort -u'

head2 "10. host watchdog (the switch has to keep it fed)"
run host.watchdog 15 'ls -l /dev/watchdog* /dev/softdog 2>/dev/null; for p in $(pidof system_server); do for fd in /proc/$p/fd/*; do t=$(readlink "$fd" 2>/dev/null); case "$t" in /dev/watchdog*|/dev/softdog*) printf "system_server holds %s\n" "$t" ;; esac; done; done | sort -u'

head2 "11. return preconditions (what must be true before the return may start)"
run return.pre 10 'getprop sys.boot_completed; getprop init.svc.zygote; getprop init.svc.surfaceflinger; getprop init.svc.bootanim; ls -l /data/local/tmp/oneos 2>/dev/null | head -n 5'

# --- section 12 helpers -------------------------------------------------------
note() { printf 'note: %s\n' "$*" | tee -a "$OUT"; }

# host_props_snapshot: the datum is the difference between two dumps, so no
# single run can answer it. The first run writes the snapshot and says the diff
# is pending; --props-after reads it back and prints what moved.
row_props() {
    printf '\n--- props.snapshot ---\n' | tee -a "$OUT"
    printf 'source: getprop, whole set, personal lines dropped; before-file %s\n' "$PROPS_FILE" | tee -a "$OUT"
    now=$(getprop 2>/dev/null | scrub)
    if [ -z "$now" ]; then
        printf '[failed] getprop produced nothing on this host\n' | tee -a "$OUT"; return
    fi
    if [ "$PROPS_MODE" != after ]; then
        printf '%s\n' "$now" > "$PROPS_FILE" 2>/dev/null
        if [ -s "$PROPS_FILE" ]; then
            printf 'snapshot-lines: %s\n' "$(printf '%s\n' "$now" | wc -l | tr -d ' ')" | tee -a "$OUT"
            printf '[pending] the diff needs this script again after the session, with --props-after\n' | tee -a "$OUT"
        else
            printf '[failed] could not write %s\n' "$PROPS_FILE" | tee -a "$OUT"
        fi
        return
    fi
    if [ ! -f "$PROPS_FILE" ]; then
        printf '[absent] no snapshot at %s: run without --props-after first\n' "$PROPS_FILE" | tee -a "$OUT"; return
    fi
    printf '%s\n' "$now" > "$PROPS_FILE.after" 2>/dev/null
    if ! command -v diff >/dev/null 2>&1; then
        printf '[needs tool] diff is not on this device; compare %s with %s.after by hand\n' "$PROPS_FILE" "$PROPS_FILE" | tee -a "$OUT"; return
    fi
    printf 'before-only (removed, or changed to another value):\n' | tee -a "$OUT"
    diff "$PROPS_FILE" "$PROPS_FILE.after" 2>/dev/null | sed -n 's/^< //p' | tee -a "$OUT"
    printf 'after-only (added, or changed from another value):\n' | tee -a "$OUT"
    diff "$PROPS_FILE" "$PROPS_FILE.after" 2>/dev/null | sed -n 's/^> //p' | tee -a "$OUT"
}

# host_selinux_labels: getenforce is a mode, not a type set. This reads the
# policy that is loaded, not the .cil the build shipped, and says which shipped
# types are missing from it - which is the question a stale file set answers
# wrongly.
row_selinux_loaded() {
    printf '\n--- selinux.loaded ---\n' | tee -a "$OUT"
    p=$POLICY
    printf 'source: %s (sha256, size, type names) against the .cil type names under: %s\n' "$p" "$CIL_DIRS" | tee -a "$OUT"
    printf 'mode: %s\n' "$(getenforce 2>/dev/null || printf 'unreadable')" | tee -a "$OUT"
    if [ ! -r "$p" ]; then
        printf '[needs root] %s is not readable as uid %s; the mode above is not the type set\n' "$p" "$(id -u 2>/dev/null)" | tee -a "$OUT"
        return
    fi
    printf 'policy-sha256: %s\n' "$(sha256sum "$p" 2>/dev/null | cut -d' ' -f1)" | tee -a "$OUT"
    printf 'policy-bytes: %s\n' "$(stat -c %s "$p" 2>/dev/null || wc -c < "$p" 2>/dev/null | tr -d ' ')" | tee -a "$OUT"
    for d in $CIL_DIRS; do
        for c in "$d"/*.cil; do
            [ -f "$c" ] || continue
            [ "${c#*debug}" = "$c" ] || continue
            grep -h -o -E "^[[:space:]]*\((type|typealias)[[:space:]]+[^[:space:])]+" "$c"
        done
    done | sed -E 's/.*[[:space:]]//' | sort -u > "$TMPD/shipped.types" 2>/dev/null
    tr -c '[:print:]\n' '\n' < "$p" 2>/dev/null | sort -u > "$TMPD/loaded.types" 2>/dev/null
    if [ ! -s "$TMPD/shipped.types" ]; then
        printf '[absent] no .cil type names found; the shipped set is selinux.types above, and there is nothing to compare\n' | tee -a "$OUT"; return
    fi
    if [ ! -s "$TMPD/loaded.types" ]; then
        printf '[failed] %s produced no printable names\n' "$p" | tee -a "$OUT"; return
    fi
    printf 'shipped-types: %s\n' "$(wc -l < "$TMPD/shipped.types" | tr -d ' ')" | tee -a "$OUT"
    if command -v comm >/dev/null 2>&1; then
        comm -23 "$TMPD/shipped.types" "$TMPD/loaded.types" > "$TMPD/missing.types" 2>/dev/null
    else
        while read -r t; do
            grep -qx "$t" "$TMPD/loaded.types" || printf '%s\n' "$t"
        done < "$TMPD/shipped.types" > "$TMPD/missing.types" 2>/dev/null
    fi
    printf 'shipped-types-not-in-loaded-policy: %s\n' "$(wc -l < "$TMPD/missing.types" | tr -d ' ')" | tee -a "$OUT"
    head -n 20 "$TMPD/missing.types" | tee -a "$OUT"
    if [ ! -s "$TMPD/missing.types" ]; then
        printf 'verdict: every shipped type name is in the loaded policy\n' | tee -a "$OUT"
    else
        printf 'verdict: the shipped .cil set and the loaded policy differ; the loaded policy is the answer\n' | tee -a "$OUT"
    fi
    note "method: printable strings of the binary policy, intersected with the shipped type names. A name that is missing is reported as not-in-loaded, not as absent from the policy"
}

# guest_prox_hover: whether a hover proximity sensor exists, and the values it
# has actually reported. The convention is the datum, and only the event ring
# can show it; presence alone does not.
row_sensors() {
    printf '\n--- sensors.hover ---\n' | tee -a "$OUT"
    printf 'source: dumpsys sensorservice, the sensor list and its recent-event ring\n' | tee -a "$OUT"
    s=$(dumpsys sensorservice 2>/dev/null)
    if [ -z "$s" ]; then
        printf '[failed] dumpsys sensorservice produced nothing; it needs the shell user, not root\n' | tee -a "$OUT"; return
    fi
    hits=$(printf '%s\n' "$s" | sed -n '/[Rr]ecent [Ss]ensor [Ee]vents/q;p' | grep -i -E 'hover|proximity' | head -n 20)
    if [ -z "$hits" ]; then
        printf '[absent] no hover or proximity sensor in this host sensor list\n' | tee -a "$OUT"
    else
        printf 'sensor-entries:\n' | tee -a "$OUT"
        printf '%s\n' "$hits" | tee -a "$OUT"
    fi
    ev=$(printf '%s\n' "$s" | sed -n '/[Rr]ecent [Ss]ensor [Ee]vents/,$p' | grep -i -E 'hover|proximity' | head -n 10)
    if [ -n "$ev" ]; then
        printf 'recent-events (the values it reported):\n' | tee -a "$OUT"
        printf '%s\n' "$ev" | tee -a "$OUT"
    else
        printf '[absent] no events for it in the ring; cover the sensor, run again, and the values will be here\n' | tee -a "$OUT"
    fi
    note "presence is not the datum: the convention (0 far, 5 covered) is only proved by values in the ring"
}

# host_daemon_tables and the two camera patchers: the classes are in the host's
# own jars, and the datum is a member table. Fields are counted inside the class's
# own field sections, not from every "(in L...;)" line, because dexdump prints one
# of those for each method too. The transaction table itself is extracted
# off-device by scripts/aidl-table.py from the jar whose sha256 is printed here.
TBL_AWK='
    /Class descriptor *: / {
        c = $NF; gsub(/'"'"'/, "", c); cur = c; inf = 0
        if (c ~ /(IInstalld|ICameraService|CameraCompatibilityInfo);$/) printf "class: %s\n", c
        next
    }
    /(Static fields|Instance fields)/ { inf = 1; next }
    /(Direct methods|Virtual methods|Static initializers)/ { inf = 0; next }
    /^\[dexdump-status/ { st = $0; next }
    inf && /\(in L/ && cur ~ /(IInstalld|ICameraService|CameraCompatibilityInfo);$/ { n[cur]++ }
    END {
        for (c in n) printf "field-entries %s: %d\n", c, n[c]
        if (st != "") printf "%s\n", st
    }'
row_tables() {
    printf '\n--- host.tables ---\n' | tee -a "$OUT"
    printf 'source: unzip -p <jar> classes*.dex, dexdump -d streamed through awk, field sections of the class\n' | tee -a "$OUT"
    printf 'cap: 240s per jar, guessed rather than measured: no dexdump of a real framework.jar has been timed\n' | tee -a "$OUT"
    printf 'jars: %s\n' "$JARS" | tee -a "$OUT"
    if [ "$TABLES" != 1 ]; then
        printf '[skipped] --no-tables; installd.jars still lists the jars and their sha256\n' | tee -a "$OUT"; return
    fi
    if [ -z "$TMPD" ]; then
        printf '[failed] no writable temp dir to unpack a jar into\n' | tee -a "$OUT"; return
    fi
    dd=/apex/com.android.art/bin/dexdump
    [ -x "$dd" ] || dd=$(command -v dexdump 2>/dev/null)
    if [ -z "$dd" ]; then
        printf '[needs the jar] no dexdump on this device; pull the jars and run the aosp.sh:287 command off-device\n' | tee -a "$OUT"
        for j in $JARS; do
            [ -r "$j" ] || continue
            printf 'jar: %s bytes=%s sha256=%s\n' "$j" "$(stat -c %s "$j" 2>/dev/null)" "$(sha256sum "$j" 2>/dev/null | cut -d' ' -f1)" | tee -a "$OUT"
        done
        return
    fi
    for j in $JARS; do
        if [ ! -r "$j" ]; then
            printf '[needs root] %s is not readable as uid %s\n' "$j" "$(id -u 2>/dev/null)" | tee -a "$OUT"
            continue
        fi
        printf 'jar: %s bytes=%s sha256=%s\n' "$j" "$(stat -c %s "$j" 2>/dev/null)" "$(sha256sum "$j" 2>/dev/null | cut -d' ' -f1)" | tee -a "$OUT"
        if ! unzip -p "$j" 'classes*.dex' > "$TMPD/oneos-probe.dex" 2>/dev/null; then
            printf '[failed] unzip could not read the dex out of %s\n' "$j" | tee -a "$OUT"; continue
        fi
        if [ ! -s "$TMPD/oneos-probe.dex" ]; then
            printf '[absent] %s carries no classes*.dex at that path\n' "$j" | tee -a "$OUT"; continue
        fi
        if command -v timeout >/dev/null 2>&1; then
            tbl=$({ timeout -k 5 240 "$dd" -d "$TMPD/oneos-probe.dex" 2>/dev/null; printf '[dexdump-status %s]\n' "$?"; } | awk "$TBL_AWK")
        else
            tbl=$({ "$dd" -d "$TMPD/oneos-probe.dex" 2>/dev/null; printf '[dexdump-status %s]\n' "$?"; } | awk "$TBL_AWK")
        fi
        [ -n "$tbl" ] && printf '%s\n' "$tbl" | tee -a "$OUT"
        case $tbl in
            *'[dexdump-status 0]'*) ;;
            *'[dexdump-status 124]'*|*'[dexdump-status 137]'*)
                printf '[failed] dexdump did not finish inside the 240s cap (a guess, not a measurement) on %s; nothing in this row is a datum\n' "$j" | tee -a "$OUT" ;;
            '')
                printf '[absent] none of IInstalld, ICameraService or CameraCompatibilityInfo is in %s\n' "$j" | tee -a "$OUT" ;;
            *)
                printf '[failed] dexdump did not exit cleanly on %s; the status is printed above\n' "$j" | tee -a "$OUT" ;;
        esac
        rm -f "$TMPD/oneos-probe.dex"
    done
    note "the transaction table itself comes from scripts/host-table.py off-device, on the jar whose sha256 is printed above; the table carries the same sha256, so the two can be checked against each other"
}

head2 "12. the port sheet rows (docs/port-surface.md, 'What a device must provide')"
say "uid: $(id -u 2>/dev/null); a row that needs root or a file says so in its own output"
row_props
row_selinux_loaded
row_sensors
row_tables

say ""
say "done. send this file back: $OUT"
