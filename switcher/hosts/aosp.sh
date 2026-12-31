#!/system/bin/sh
# AOSP host profile: a phone that runs AOSP or a light skin on it, with root,
# and whose vendor HALs are the AOSP interfaces at the version its Android
# release shipped.
#
# STATUS: skeleton. Nothing sources this file yet, and every function below is
# a named open question rather than a guess. Each one is written to fail loudly
# so a session on a host it does not know stops in the preflight instead of
# half-switching the phone.
#
# What a session needs before any of this can be filled in (each is a question
# only a device answers):
#   1. which init services carry the UI on this host, and whether stopping them
#      leaves the vendor HALs running (One UI's do; AOSP's zygote is the same
#      name, but the vendor init .rc files are the OEM's).
#   2. which watchdog node the host's system_server holds, and whether it is
#      the kernel's hardware one (fed by init) or a vendor software one.
#   3. the binder transaction tables of the host's installd, camera and netd,
#      generated from its own framework.jar (the generator exists:
#      scripts/aidl-table.py).
#   4. which vendor HAL versions the host actually registers, because the guest
#      has to speak them: composer3 and audio.core.IModule are AIDL interfaces
#      that only exist from Android 13, so an older host cannot satisfy an
#      Android 16 guest.

host_profile_name() { echo "aosp"; }

# Returns non-zero: a host profile that has not been filled in must stop the
# session, never run it on defaults.
host_not_implemented() {
    echo "host profile aosp: $1 is not implemented for this host yet"
    return 1
}

host_probe() { host_not_implemented host_probe; }
host_ui_stop() { host_not_implemented host_ui_stop; }
host_ui_keep_stopped() { host_not_implemented host_ui_keep_stopped; }
host_ui_restore() { host_not_implemented host_ui_restore; }
host_watchdogs() { host_not_implemented host_watchdogs; }
host_vendor_overlay() { host_not_implemented host_vendor_overlay; }
host_daemon_tables() { host_not_implemented host_daemon_tables; }
host_props_snapshot() { host_not_implemented host_props_snapshot; }
host_props_restore() { host_not_implemented host_props_restore; }
host_selinux_labels() { host_not_implemented host_selinux_labels; }
host_display_config() { host_not_implemented host_display_config; }
host_hal_shims() { host_not_implemented host_hal_shims; }
host_return_preconditions() { host_not_implemented host_return_preconditions; }
