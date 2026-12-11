import json

# m21b noted it already: package/** never matched chain33's paths, so this helper is
# also the trigger for a build. m22 keeps the panel edits split in two patches -- the
# m21b one against the pristine file, then a small delta -- because retyping a whole
# 4 hunk patch is how m21b lost a build to `use of undeclared identifier`.
#
# m44 stops asking about files and mounts the volume that has them: m43's probe found
# libSystem, both shared cache homes and the executable all ENOENT in the OS window, so
# load_init_program unions the SystemOS cryptex over "/" before launchd is exec'd.
#
# m43 stops asking dyld and asks the filesystem: the payload named libSystem.B.dylib and
# launchd and nothing else, so the kernel now resolves libSystem and both homes of the
# shared cache at abort time and the panel shows errno/size for each.
#
# m42 keeps the m41 hook but reads the payload tail-first as a bar-separated digest, because
# m41 proved dyld's sentences live past the struct at the head of that payload.
#
# m41 stops guessing about sysctls: pid 1 dies with reason ns 6 (OS_REASON_DYLD) code 1,
# so kern_exit copies dyld's own abort string into the kit and row 29 prints it.
#
# m40 is a shim, not a probe: it refuses AppleImage4's ignition_blob knob (that handler
# never returns) and counts it, so the row that watched name2oid now shows I=/L=.
#
# m39 keeps the same trick and drops m38's bypass: the handler runs again, but this time its
# three blocking steps each stamp a breadcrumb, so the last stamp names the step that hangs.
#
# m36 appends its own line to patches/xnu/series here instead of editing the file:
# the kernel build resolves series after these pre-build steps run, and a 4 line
# append is a lot less fragile than retyping 107 lines of z-prefixed file names.
#
# m99 moves the USB peek above the sheng-pmgr gate and repeats it from a 8 s timeout: the
# pass inside bsd_init writes into a log buffer debug_log_init has not set up yet, which is
# why no usb-peek line has ever reached the panel pager even though the code is linked in.
#
# m100 stops trusting m99's assumption. sheng_pmgr_run() has no caller in the series at all,
# so the peek never executed and both builds after it were silent for that reason, not because
# of when it printed. The panel's own monitor thread calls rmx1901_usb_peek_entry() at 6 s and
# the peek's boot_progress_stage() puts its two lines in the history block every page shows.
#
# m101 keeps that call and stops relying on the history block: the answer now lives on rows 27
# and 28, which no other writer touches, so every page carries it. It also adds the two reads
# m100's first answer asked for: the AHB2PHY CBCR at GCC 0x6a004, and the candidate second PHY
# window at 0x88eb000, because 0x88e2000 answered with a repeating 0x64/0x23 filler pattern.
#
# m103 gives up m101's rows: the process block repainting rows 24-30 later in the same frame
# erased them anyway, and the m101 image died in bzero at 2 s before the 6 s probe. The reads
# stay and print as a third stage line, exactly the path m100 proved visible on this panel.
#
# m104 drops the globals m101 introduced. m103's image died at the same 2 s point, and m103's
# draw() was byte-for-byte m100's, so the only thing left that distinguishes the two kernels is
# m101's new file-scope data -- the extra __DATA may have shifted a page boundary under the
# early bzero. The ahb/alt reads need no globals now that they print on a stage line.
PRE = ("cd \"$DEVICE_DIR\" && "
       "{ grep -q 'm36-p1-sysctl-thread' patches/xnu/series || "
       "printf '%s\\n' 'zzzzzzzzzzzzzzzzzzzzzzz-rmx1901-m36-p1-sysctl-thread.patch' >> patches/xnu/series; } && "
       "{ grep -q 'm37-p1-sysctl-handler' patches/xnu/series || "
       "printf '%s\\n' 'zzzzzzzzzzzzzzzzzzzzzzz-rmx1901-m37-p1-sysctl-handler.patch' >> patches/xnu/series; } && "
       "{ grep -q 'm38-p1-sysctl-path' patches/xnu/series || "
       "printf '%s\\n' 'zzzzzzzzzzzzzzzzzzzzzzz-rmx1901-m38-p1-sysctl-path.patch' >> patches/xnu/series; } && "
       "{ grep -q 'm39-p1-sysctl-name2oid' patches/xnu/series || "
       "printf '%s\\n' 'zzzzzzzzzzzzzzzzzzzzzzz-rmx1901-m39-p1-sysctl-name2oid.patch' >> patches/xnu/series; } && "
       "{ grep -q 'm40-p1-sysctl-img4' patches/xnu/series || "
       "printf '%s\\n' 'zzzzzzzzzzzzzzzzzzzzzzz-rmx1901-m40-p1-sysctl-img4.patch' >> patches/xnu/series; } && "
       "{ grep -q 'm41-p1-abort-msg' patches/xnu/series || "
       "printf '%s\\n' 'zzzzzzzzzzzzzzzzzzzzzzz-rmx1901-m41-p1-abort-msg.patch' >> patches/xnu/series; } && "
       "{ grep -q 'm42-p1-abort-digest' patches/xnu/series || "
       "printf '%s\\n' 'zzzzzzzzzzzzzzzzzzzzzzz-rmx1901-m42-p1-abort-digest.patch' >> patches/xnu/series; } && "
       "{ grep -q 'm43-p1-paths' patches/xnu/series || "
       "printf '%s\\n' 'zzzzzzzzzzzzzzzzzzzzzzz-rmx1901-m43-p1-paths.patch' >> patches/xnu/series; } && "
       "{ grep -q 'm44-cryptex-union' patches/xnu/series || "
       "printf '%s\\n' 'zzzzzzzzzzzzzzzzzzzzzzz-rmx1901-m44-cryptex-union.patch' >> patches/xnu/series; } && "
       "grep -c 'm37-p1-sysctl-handler' patches/xnu/series && "
       "grep -c 'm38-p1-sysctl-path' patches/xnu/series && "
       "grep -c 'm39-p1-sysctl-name2oid' patches/xnu/series && "
       "grep -c 'm40-p1-sysctl-img4' patches/xnu/series && "
       "grep -c 'm41-p1-abort-msg' patches/xnu/series && "
       "grep -c 'm42-p1-abort-digest' patches/xnu/series && "
       "grep -c 'm43-p1-paths' patches/xnu/series && "
       "grep -c 'm44-cryptex-union' patches/xnu/series && "
       "git apply -v patches/package/rmx1901-p1-kernel-backtrace.patch && "
       "git apply -v patches/package/rmx1901-p1-kernel-backtrace-m22.patch && "
       "git apply -v patches/package/rmx1901-p1-kernel-backtrace-m23.patch && "
       "git apply -v patches/package/rmx1901-p1-kernel-backtrace-m24.patch && "
       "git apply -v patches/package/rmx1901-p1-kernel-backtrace-m25.patch && "
       "git apply -v patches/package/rmx1901-p1-kernel-backtrace-m26.patch && "
       "git apply -v patches/package/rmx1901-p1-sysctl-mib-m31.patch && "
       "git apply -v patches/package/rmx1901-p1-sysctl-mib-m32.patch && "
       "git apply -v patches/package/rmx1901-p1-sysctl-mib-m33.patch && "
       "git apply -v patches/package/rmx1901-p1-sysctl-mib-m34.patch && "
       "git apply -v patches/package/rmx1901-p1-sysctl-mib-m35.patch && "
       "git apply -v patches/package/rmx1901-p1-sysctl-mib-m36.patch && "
       "git apply -v patches/package/rmx1901-p1-sysctl-mib-m37.patch && "
       "git apply -v patches/package/rmx1901-p1-sysctl-mib-m38.patch && "
       "git apply -v patches/package/rmx1901-p1-sysctl-name2oid-m39.patch && "
       "git apply -v patches/package/rmx1901-p1-sysctl-img4-m40.patch && "
       "git apply -v patches/package/rmx1901-p1-abort-msg-m41.patch && "
       "git apply -v patches/package/rmx1901-p1-abort-digest-m42.patch && "
       "git apply -v patches/package/rmx1901-p1-paths-m43.patch && "
       "git apply -v patches/package/rmx1901-cryptex-m44.patch && "
       "git apply -v patches/package/rmx1901-windowkick-m22.patch && "
       "git apply -v patches/package/rmx1901-windowkick-m26.patch && "
       "git apply -v patches/package/rmx1901-usb-peek-m99.patch && "
       "git apply -v patches/package/rmx1901-usb-peek-m100.patch && "
       "git apply -v patches/package/rmx1901-usb-peek-m101.patch && "
       "git apply -v patches/package/rmx1901-usb-peek-m103.patch && "
       "git apply -v patches/package/rmx1901-usb-peek-m104.patch && "
       "grep -c 'm22: the kick now also calls' package/BootProgress.c && "
       "grep -c 'st=%u/%u w=%u/%u/%u' package/BootProgress.c && "
       "grep -c 'f=%llx b=%llx' package/BootProgress.c && "
       "grep -c 'pub=%u' package/BootProgress.c && "
       "grep -c 'mr=%u/%u' package/BootProgress.c && "
       "grep -c 'm26: these two counters live here' package/BootProgress.c && "
       "grep -c 'b=%u l=%u' package/BootProgress.c && "
       "grep -c 'native_p1_r_oname' package/BootProgress.c && "
       "grep -c 'native_p1_thr' package/BootProgress.c && "
       "grep -c 'k=%x h=%llx' package/BootProgress.c && "
       "grep -c 'native_p1_path' package/BootProgress.c && "
       "grep -c 'native_p1_abort_psz' package/BootProgress.c && "
       "grep -c 'P1M st=' package/BootProgress.c && "
       "grep -c 'P1M %.14s' package/BootProgress.c && "
       "grep -c 'native_p1_pf_err' package/BootProgress.c && "
       "grep -c 'rmx1901_cryptex_mount' package/BootWatchdogPolicy.c && "
       "grep -c 'native_p1_img4_hits' package/BootProgress.c && "
       "grep -c 'native_p1_n2_step' package/BootProgress.c && "
       "grep -c 'nothing left to set up here' package/Rmx1901WindowKick.cpp && "
       "grep -c 'rmx1901_window_kick_ufs_ret' package/Rmx1901WindowKick.cpp && "
       "grep -c 'rmx1901_usb_peek_late' package/Rmx1971Pmgr.cpp && "
       "grep -c 'rmx1901_usb_peek_entry' package/Rmx1971Pmgr.cpp && "
       "grep -c 'rmx1901_usb_peek_done' package/BootProgress.c && "
       "grep -c 'usb-peek3 ahb=%08x' package/Rmx1971Pmgr.cpp && "
       "test -z \"$(grep -n 'rmx1901_usb_vals' package/Rmx1971Pmgr.cpp package/BootProgress.c)\" && "
       "python3 tools/lint-rmx1901-kits.py")

print(json.dumps({"ref": "main", "inputs": {
    "device_repository": "SevenStar77777/UniXNU-rmx1901",
    "device_ref": "main",
    "unixnu_ref": "main",
    "defconfig": "rmx1901_defconfig",
    "steps": "kernel payload",
    "xcode": "26.6",
    "pre_build": PRE,
}}))
