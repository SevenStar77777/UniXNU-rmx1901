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
# m101 keeps the m100 call and adds the two reads it asked for: the AHB2PHY CBCR at GCC 0x6a004 and
# the candidate second PHY window at 0x88eb000, because 0x88e2000 answered with a repeating
# 0x64/0x23 filler pattern. m103 moves the answer off two fixed rows (the process block repaints
# rows 24-30 later in the same frame) onto a third stage line. m104 drops the globals m101 added.
#
# m105 was a control, not a probe: m100 source on today's toolchain booted, so the toolchain is
# fine and the freeze belongs to m101 onwards.
#
# m108 reads the two suspicious PHY registers bytewide, because a word that is one byte repeated
# four times is a byte lane, not a register, and the entire PLL question is one bit. Then, on the
# second entry only, it clears POWER_DOWN (bit 0 of 0x210) and reads both registers back: the
# vendor layout puts PLL_STATUS at 0x1a0 with PLL_LOCKED = BIT(5) and PORT_POWERDOWN at 0x210 with
# POWER_DOWN = BIT(0), so the panel's 0x64 means the PLL is already locked and 0x23 means the PHY is
# still disabled. That write waits for the second pass so a stall cannot hide the reads behind it.
#
# m107 stops treating 0x64646464/0x23232323 as a register value. The m106 build ran to 103 s and
# printed ahb=00000001 noc=00000001 ag=00000001, so the GCC side answers and the AHB2PHY clock bit
# is set; the QUSB2 window still answers with a byte filler pattern. m107 asks that map for its own
# virtual/physical address and length and reads the block's head words, so the next panel separates
# "wrong base" from "wrong offset table" without guessing at a third address.
#
# m106 removes the one hardware access that m101 added and m100 never had: the map of 0x88eb000.
# m100 already reads GCC 0x6a004 for ahb2 and ran to 160 s, so mapping an address outside the
# windows this board documents is the only remaining suspect for a freeze that starts the moment
# the 6 s probe runs -- what the panel shows is just the last frame it drew, at 2 s.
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
       "git apply -v patches/package/rmx1901-usb-peek-m106.patch && "
       "git apply -v patches/package/rmx1901-usb-peek-m107.patch && "
       "git apply -v patches/package/rmx1901-usb-peek-m108.patch && "
       "git apply -v patches/package/rmx1901-usb-peek-m109.patch && "
       "git apply -v patches/package/rmx1901-usb-peek-m110.patch && "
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
       "grep -c 'usb-peek3 ahb=%08x noc=%08x ag=%08x' package/Rmx1971Pmgr.cpp && "
       "test -z \"$(grep -n 'phy2Map\\|0x88eb000ULL' package/Rmx1971Pmgr.cpp)\" && "
       "grep -c 'p4 va=%llx pa=%llx' package/Rmx1971Pmgr.cpp && "
       "grep -c 'p7 a4=%08x b0=%08x b4=%08x' package/Rmx1971Pmgr.cpp && "
       "grep -c 'p8 bw=%08x/%08x n=%u' package/Rmx1971Pmgr.cpp && "
       "grep -c 'p9 w=%u b0=%08x a0=%08x' package/Rmx1971Pmgr.cpp && "
       "grep -c 'pA gctl=%08x c0=%08x' package/Rmx1971Pmgr.cpp && "
       "grep -c 'pB dc=%08x ds=%08x' package/Rmx1971Pmgr.cpp && "
       "grep -c 'rmxPeekWrite32' package/Rmx1971Pmgr.cpp && "
       "grep -c 'pC pa=%llx n=%u' package/Rmx1971Pmgr.cpp && "
       "grep -c 'pD dctl=%08x ec=%u' package/Rmx1971Pmgr.cpp && "
       "grep -c 'pE ev=%08x' package/Rmx1971Pmgr.cpp && "
       "grep -c 'IOBufferMemoryDescriptor' package/Rmx1971Pmgr.cpp && "
       "python3 tools/lint-rmx1901-kits.py")
# m109 waits a millisecond after clearing POWER_DOWN (the vendor driver allows 150 us for the PLL
# to re-lock, and m108 read the status too early), then sets the three static DWC3 registers that
# choose the role - GCTL PRTCAPDIR=device, GUSB2PHYCFG0 SUSPHY off, DCFG address 0 - and prints the
# readback. No event buffer and no run bit: a wrong physical address there would be a DMA into
# memory we do not own.

# m110 fixes the role m109 got wrong. DWC3_GCTL_PRTCAP_HOST is 1 and PRTCAP_DEVICE is 2, so the
# readback 00101000 with GSTS bit 0 set meant the core had agreed to be the host. Then it takes the
# only step that needs DMA: a 4096 byte event buffer from IOBufferMemoryDescriptor, its real
# physical address programmed into GEVNTADR, DEVTEN for connect/disconnect, and RUN_STOP to pull up.

print(json.dumps({"ref": "main", "inputs": {
    "device_repository": "SevenStar77777/UniXNU-rmx1901",
    "device_ref": "main",
    "unixnu_ref": "main",
    "defconfig": "rmx1901_defconfig",
    "steps": "kernel payload",
    "xcode": "26.6",
    "data_seed_url": "https://github.com/SevenStar77777/UniXNU-rmx1901/releases/download/data-seed-21H461/data.dbr",
    "pre_build": PRE,
}}))
