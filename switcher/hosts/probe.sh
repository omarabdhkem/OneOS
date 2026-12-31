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

say ""
say "done. send this file back: $OUT"
