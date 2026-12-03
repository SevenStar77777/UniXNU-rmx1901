# UniXNU @ realme X (RMX1901)

把 **realme X（RMX1901 / SDM710）** 经 [UniXNU](https://github.com/UniXNU/UniXNU) 链推进成一台能跑起 iOS 用户态的设备。
最终目标身份：**iPhone X / iOS 16.7.16**（当前 profile 仍是 `iPad7,1 / iPadOS 17.7.11 / 21H461`）。

本仓库是该机型的板级移植：`board.toml` / `porting.toml` + 内核补丁 + 板级驱动 + 开机诊断面板 + CI 流水线。
源自 [AppleCampus/UniXNU-rmx1971](https://github.com/AppleCampus/UniXNU-rmx1971)，按 RMX1901 适配（SDM710、UFS `first_lba=0x163908`、面板 AMS653TK01 1080×2340、6 GiB DRAM）。

---

## 1. 现在到哪一步（2026-12-04）

| 阶段 | 状态 | 判定依据 |
|---|---|---|
| U-Boot 2025.07 → EFI → `UniXNU.efi` → `DarwinBoot.efi` | 通过 | 屏幕出现 XNU 诊断页，`live XNU -- native 4K` |
| XNU 内核运行（设备树 / 中断 / 定时器 / SMP） | 通过 | `IRQ` 持续增长、8 CPU、`kernel_task` 起来 |
| 板级存储驱动 `sweet-ufs`（UFS 4K 块 + SHNGROOT 窗口 + IOMedia 发布） | 通过 | 面板 `pub=4 win=1/0/2`，可读 4096 字节块 |
| **根卷挂载（`vfs_mountroot`）** | **通过** | **`mr=1/1`**：只调用一次、走到 `bdevvp()`、返回 0（重试环没有第二轮） |
| pid 1 在 EL0 常驻（launchd） | **未通过** | exec 成功（`rmxZ e0 last dyld usz937056`），随后 `exit=0`；`u=0`（43s 内一次都没在用户态被 IRQ 采样到）、`procs=1`、系统转入 idle |
| 图形界面 | 未开始 | 显示驱动尚未接 |

**当前唯一的阻塞点：pid 1 exec 到 launchd 之后立刻以 0 退出，没有在用户态常驻。**
存储层这条线（从 chain31 起纠缠了十几轮）在 m27 已经结案。

---

## 2. 三条链路（改动前务必先读这段）

1. **XNU 补丁的投递**：构建只应用 `patches/xnu/series` 里列出的补丁；`patches/xnu/*.patch` 的 glob 顺序只用于 gate 判定“最后一个必须是 16b”。
   **新增 xnu 补丁必须同时登记进 `series`，否则会被静默跳过** —— m25/m26 因此白烧两轮，屏幕上的 `mr=0/0` 是假的。
   验证方式：先反汇编 `_vfs_mountroot`，确认新代码真的在二进制里，再刷机。
2. **package 侧改动**（`package/BootProgress.c`、`Rmx1901WindowPublisher.cpp`、`Rmx1901WindowKick.cpp`）：由 `tools/dispatch28.py` 的 PRE 步骤按 m21b → m22 → … 顺序 `git apply`，逐条 `grep` 守卫，最后跑 `tools/lint-rmx1901-kits.py`。
3. **CI**：push 到 `main` 且命中 `patches/**`、`tools/**`、根目录文件 → `chain33` gate（检查 `p16_is_last=1`）→ dispatch `unixnu-kernel.yml`（`macos-26-intel`，约 20 分钟，无缓存）。同分支多次 push 串行排队（`cancel-in-progress: false`）。

---

## 3. 构建与刷写

```sh
# 1) 内核：Actions → "chain33 gate build publish"（或手动 dispatch unixnu-kernel.yml）
#    参数：device_repository=SevenStar77777/UniXNU-rmx1901
#          defconfig=rmx1901_defconfig, steps=kernel
#    产出 kernel.macho（约 52 MiB），并发布 release kernel-<run_id>

# 2) 生成可刷镜像（把内核写进 128 MiB 的 vm-system 卷并写启动参数）
python3 grow.py   base.img kernel.macho out.img
python3 setargs.py out.img "<boot-args>" <build-tag>
xz -k -T0 -6 -f out.img

# 3) 刷写（设备在 fastboot 下）
fastboot -s <serial> flash vm-system out.img
# 注意：本机 fastboot reboot 被策略禁止，开机需手动长按电源 10 秒
```

启动参数（738 B，每轮只有 `sheng-build-tag=` 变化）：

```
-v debug=0x14e kt_fixed_zones=120 ml-timeout-lock-panic-scale=40 -no_slto_panic
boot-progress=2 sheng-smp=1 cpus=8 armcpu-self-ipi=1 armcpu-timer-intid=19
sheng-pmgr=2 amfi_get_out_of_my_way=1 ufsroot=userdata rmx1901-root-windows=1
rmx1901-allow-unverified=1 offline-apfs-load=1 launchdsuffix=release
rmx1901-skip-cs=1 sheng-build-tag=rmx1901-mNN
```

---

## 4. 开机诊断面板怎么读

屏幕上是 `BootProgress` 直接画到 framebuffer 的诊断页，不依赖串口（`printk.disable_uart=1`，UART 不可用，屏幕是唯一的带外通道）。

| 字段 | 含义 |
|---|---|
| `time / idle / IRQ / monitor / lost / procs / free` | 运行时长、空闲秒数、中断数、监控线程采样数、丢弃的 stage 行数、进程数、空闲页 |
| `mr=<a>/<b>` | **`vfs_mountroot` 调用次数 / `bdevvp()` 次数**。`1/1` = 挂载成功且无重试；`>1` = 卡在重试环里 |
| `step=` | `native_ufs_root_step`。**不可信**：它只由 `vfs_mountroot` 推进，但 `sweet_ufs_rootdev()` 每次被调用都会重写 1→3，屏上读到的常是被覆盖后的值 |
| `pub=` | 已发布的 SHNGROOT 窗口数 |
| `win=a/b/c/d` | 窗口 probe 进入次数 / 被 gate 挡下次数 / `start()` 调用次数 / `start()` 失败码 |
| `vfs=` | 实际接管挂载的文件系统名（m28 起在 `bsd_init` 拿到 root vnode 后写入）。`(unset)` 不再等于“没挂” |
| `apfs=d/r` | APFS kext 加载返回值 / 注册扫描结果。`0/0` 是成功，不是失败 |
| `P1 c/z/k/st/w/r/l/f/b` | 读块次数 / 全零块数 / kick 返回 / 窗口状态 / 上次 LBA 与长度 / 首末全零 LBA |

---

## 5. 仓库结构

```
board.toml / porting.toml   板级描述与移植记录（含判断口径、已否证假设）
configs/rmx1901_defconfig    内核配置
patches/xnu/                 XNU 侧补丁；series 是唯一的应用清单（顺序敏感）
patches/package/             面板与窗口驱动的增量补丁（由 dispatch28.py 串联）
package/                     BootProgress.c（诊断页）、Rmx1901WindowPublisher/Kick.cpp
scripts/                     build-xnu-4k-baseline.sh、build-rmx1901-windows.py 等
tools/                       dispatch28.py（PRE 步骤）、lint-rmx1901-kits.py、探针脚本
payload/ firmware/ board/ dts/ drivers/ docs/   启动卷、固件、板级代码与设备树
```

根目录 `*-report.txt`、`*-err.txt`、`log-*.txt` 是历次 CI 的原始输出，属取证材料，未整理归档。

---

## 6. 文档

- **[BRINGUP.md](BRINGUP.md)**：硬件实测参数（UFS `1d84000.ufshc`、面板 AMS653TK01、分区 LBA）、boot 镜像踩坑（`text_offset=0`、`os_version`、DTB 表、ABL 保护）。**其中 1–7 章“存储未实现 / 卡在 mountroot”的结论已过时**，以本 README 第 1 节为准。
- **[porting.toml](porting.toml)**：逐轮判断口径与已否证假设。

---

## 7. 已验证做不通的路（别重试）

- 用 `xnu-12377.x` 的 `sleh.c` 当基线（CI 恒 `patch failed`）。
- 加计数器只验证“构建成功”，不验证二进制里有没有那段代码（m25/m26）。
- 只在 panic 分支挂探针（中止被 `copyio` recovery 吞掉）。
- 用环形字符缓冲逐页打点（6 秒就被冲掉）。
- 手写 hunk 计数（必 `corrupt patch`，用程序重算行数）。
- 靠 `printk` / 串口取证（UART 关闭）；USB CDC 未链入。

---

## 8. 参考

- <https://unixnu.com/zh/porting/>
- <https://unixnu.com/zh/porting/steps>
- <https://unixnu.com/zh/concepts/boot-chain>
- <https://github.com/UniXNU/UniXNU>
- 同 SoC 参考：<https://github.com/57UU/UniXNU-sdm710-common>
