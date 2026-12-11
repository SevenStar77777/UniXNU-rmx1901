# RMX1901 移植记录（BRINGUP）

本文件是给人和给模型看的状态摘要；每一条验收的原始观测在 [`porting.toml`](porting.toml)，逐次烧写的屏上原文在 [`docs/bring-up.md`](docs/bring-up.md)。

官方对照：<https://unixnu.com/zh/porting/steps>、平台与 OS 服务页 <https://unixnu.com/zh/porting/platform>

最后更新：2026-12-12（上一版停在 2026-11-26，内容已与 HEAD 脱节）

---

## 1. 结论摘要

| 阶段 | 状态 | 证据 |
|---|---|---|
| 启动链 ABL → U-Boot → UniXNU.efi → DarwinBoot → XNU | 通过 | `bootefi bootmgr` 走 vm-system FAT32 → `[rmx1901-m1] live XNU -- native 4K` |
| 内核常驻、中断、定时器、多核 | 通过 | `time=27s IRQ=2892`；`CPU 0 MPIDR=0x81000000`（亲和值 0）；`panic(cpu 2 …)` 证明次级核在跑内核代码 |
| UFS 块设备 | 设备实测通过 | 6 个 LUN、LUN0 的 12 个分区、HS-GEAR3 lane1、GPT 解析完成 |
| SHNGROOT 窗口发布 + IOMedia | 已实现并刷入 | `Rmx1901WindowPublisher`：解析 v1/v2 头部、验 SHA-256、按 SystemOS→OS 顺序发布 512B 只读窗口、递增 `native_ufs_blocks_published` |
| 根卷挂载 / Data 持久化 | 部分 | `data-persist=2` + seed ramdisk 提供 Data；**写入后重启一致未在设备上验过** |
| exec / launchd 进用户态 | **未通过** | `Process 1 exec of launchd.release failed, errno 8`（ENOEXEC） |
| 平台匹配 / CPU 与中断（文档第 1 步） | 基本满足 | `ArmDTPlatform`、`ArmCpu` 过 `-Werror` 与 ios17 对象审计；GIC-500、19.2 MHz、PSCI 与 DTS 自洽 |
| E/P 簇 | **未落地（属性已回滚）** | 需先有 `native-smp-type-clusters.patch` + `MAX_CPU_CLUSTERS=2`，再给 DTS 加 `unixnu,cluster-type`，最后才是 Edge 策略补丁 |
| 内存与 DMA（文档第 2 步） | 未收口 | 无 SMMU，DMA 走身份映射；DRAM 三个口径仍不一致 |
| 块设备与 OS 服务（文档第 3 步） | 六项有归档，两项缺席 | `AppleKeyStoreState`、`ShengPreflight` 不在 `[components] include` 里 |
| 显示（DSI/DPU） | 未实现 | `porting.toml` 的 `display` 仍是 `planned` |
| USB | 只有自写 DWC3 device 模式探测 | 见 `notes/usb-21h461.md`；Apple 类在该 profile 上永久不可子类化 |

**当前停在：内核能跑、UFS 能读、窗口能发，卡在 pid1 的 exec。**

---

## 2. 硬件输入

| 项 | 实测/声明值 |
|---|---|
| SoC | SDM710（Kryo 360：6×A55 + 2×A75，对应 `cpu@0…@500` / `cpu@600/@700`） |
| 中断控制器 | GIC-500（GICv3）：GICD `0x17a00000/0x10000`，GICR `0x17a60000/0x100000`，步长 `0x20000`，8 个 redistributor |
| 架构计数器 | 19.2 MHz（`cntfrq` 与 DTS `timebase-frequency` 实测相等） |
| PSCI | `arm,psci-1.0`，`method = "smc"` |
| 定时器中断 | 启动参数 `armcpu-timer-intid=19` |
| arm-io 窗口 | 基址 `0x17000000`（由 GIC 节点地址下对齐 16 MiB 得到） |
| UFS 控制器 | `1d84000.ufshc`，逻辑块 4096 |
| DRAM | 物理 6 GB；DTS 声明 `0x1_0000_0000 + 0x7e2c0000`；交给 EFI 的是 `0x20000000` |
| 面板 | Samsung AMS653TK01，1080×2340，CMD 模式，framebuffer `0x9c000000` |
| 触控 / 指纹 | Synaptics S3706 @ i2c `0x20` / Goodix 光学屏下 |
| 串口 | ttyMSM0 @ `0xa90000`（`printk.disable_uart=1`，屏上无串口） |

### 分区（4K 块）

| 分区 | 起始 LBA | 大小 | 块设备 |
|---|---|---|---|
| `boot` | `0xc506` | 64 MiB | `sde10` |
| `vm-system`（ESP） | `0x2d08` | 128 MiB | `sda8` |
| `logfs` | `0x9f391` | 8 MiB | `sde31` |
| `userdata` | `0x163908` | `0xc8a6f3` | `sda13` |

---

## 3. 与官方架构的差异

| 层 | 官方实现 | 本仓库现状 |
|---|---|---|
| 1 启动镜像 | `./unixnu bootimg` | 自建 `boot-efi-rmx1901.img` + `scripts/repack-uboot.py` |
| 2 固件 | `uefi-<device>`（Mu-Silicium） | **用 U-Boot 2025.07 替代**（无 rmx1901 的 Mu-Silicium 固件）——本项目最大技术债 |
| 3 启动管理器 | `UniXNU.efi` | 已在 payload 内 |
| 4 XNU 加载器 | `DarwinBoot.efi` | 已在 payload 内 |
| 5 内核 | `kernel.macho` + ADT | 已产出并运行（`kernel` + `payload` 两步） |
| 6 用户态 | 目标 IPSW 的 `OS`/`SystemOS` | 窗口已发布，exec 未成功 |

因为固件层是 U-Boot，官方要求的“硬件 DTS 与 UEFI 内存映射一致”只能对齐到 U-Boot 的 EFI 内存图（低半区 `0x8000_0000 + 0x7e2c_0000`），高半区根本不在图里。

---

## 4. 关键参数（踩过的坑）

1. **arm64 Image 头 `text_offset` 必须为 0**，非 0 时 ABL 直接回落 fastboot。
2. **`os_version` 必须是 `0x1400014a`**（ColorOS C.14 / Android 10），与 stock boot 对齐。
3. **vendor DTB 表必须是 rmx1901 自己的 15 个 DTB**（含 SDM710 / `0x172`），沿用 rmx1971 的会被 ABL 拒。
4. **DTS 必须带 `/dts-v1/;`**，`dtc` 只认 `/include/ "x.dtsi"`，不处理 C 预处理器的 `#include`。
5. **内存窗口从 512 MiB 起步**（`owned_memory_size = 0x20000000`）；给 1.97 GiB 会 `EFI_OUT_OF_RESOURCES`。
6. **连续失败会触发 ABL 保护**（`misc` 的 BCB）：现象是无论刷什么都进 fastboot，`fastboot erase misc` 清掉。
7. **U-Boot fastboot gadget 写大镜像要分块**：`fastboot -S 4194304 flash <part> <img>`，不分块会 `AdbWriteEndpointSync failed (121)`。
8. **DTS 里故意不放 `gcc@100000`**：`arm-io` 基址取所有 `unixnu,adt-name` 节点地址下对齐 16 MiB，加一个 0x100000 的节点会把基址从 `0x17000000` 拉到 `0x100000`，内核里每个寄存器偏移全部平移。时钟控制器按基址偏移访问。
9. **UFS 缺 `clocks`/`clock-names` 会让 `ufs_qcom_init()` 返回 `-2`**，必须在 DTS 恢复这两项。
10. **`unixnu,cluster-type` 不能单独上线**：`MAX_CPU_CLUSTERS` 还是 1 时，拓扑解析器会按 `phys_cluster_id = (cluster_type == P)` 写 `cluster_phys_to_logical[1]`，越界栈写，release 构建不 assert，内核在控制台起来前就死。必须先落 `native-smp-type-clusters.patch` 并把 `MAX_CPU_CLUSTERS` 改成 2。

---

## 5. 构建与刷写

触发入口是 `launch.json`：它的任何一次 push 都会跑 `launch kernel build`，带 `rmx1901_defconfig` / `unixnu_ref=main` / `steps=kernel payload` 去 dispatch `unixnu-kernel.yml`，成功后发 `kernel-<run_id>` release。

```sh
# 单跑内核
workflow: Build kernel
  device_repository = SevenStar77777/UniXNU-rmx1901
  defconfig         = rmx1901_defconfig
  steps             = kernel            # 加 payload 才出 EFI/UniXNU 目录
  xcode             = 26.6
# 产出 kernel.macho（≈52 MB）与 kernel.json

# 载荷卷
workflow: UniXNU payload volume
  kernel_run_id = <上一步的 run id>
# 产出 rmx1971-payload.img（128 MiB FAT）

# 本地重打包成 rmx1901 可启动镜像
python scripts/repack-uboot.py out/boot-efi.img   # → boot-efi-rmx1901.img

# 刷写
fastboot -S 4194304 flash vm-system rmx1971-payload.img
fastboot -S 4194304 flash boot boot-efi-rmx1901.img
fastboot reboot
```

注意：`kernel` 步骤单独产出的是 `EFI/UniXNU/{unixnu.toml,Payloads/kernel.macho,.adt}`，**不能单独启动**；可启动卷必须过 `unixnu-efi`（或 `scripts/make-uboot-payload.py`）把 `BOOTAA64.EFI` 和 `DarwinBoot.efi` 带进去。

---

## 6. 当前观测（2026-12-12）

- 最新成功的内核构建：run `48729117777`，`kernel.macho` 52,797,440 B，`sha=17d430db…`，已发 `kernel-48729117777`。
- 存储：`UFS step=10`、`requests=384`，`verify/read/verified` 计时仍为 0（面板计时器未接，不代表没读）。
- 用户态：`pid1 init` 干净退出两次，始终停在 exec；`launchd.release` 的 `errno 8` 已经定量复现。
- 面板与日志：`m136-vfsops-pointer`、`m140-logpage` 用于把日志翻页与 vfsops 指针带上屏。
- 簇：暂无。`de66b8d` 加属性的尝试已由 `ec6af31` 撤销，原因见坑 10。

---

## 7. 下一步

主线（另一条会话在推）：exec / launchd 的 `errno 8`；USB 只作为日志通道的备选，见 `notes/usb-21h461.md`。

按平台页四步收尾，本仓库这边该做的，按依赖排序：

| 优先级 | 工作 | 完成标准 |
|---|---|---|
| P0 | **簇拓扑补丁**（`native-smp-type-clusters.patch` 等价物 + `MAX_CPU_CLUSTERS=2`） | 拓扑解析器能安全接受 2 个簇，且不越界 |
| P1 | **DTS `unixnu,cluster-type`** | ADT 里每个 cpu 节点带 `cluster-type`，属性为 E/P |
| P2 | **Edge 策略补丁**（amp） | UI 与固定优先级线程留在 P 簇，UI 负载落在 P 频域 |
| P1 | **内存口径收口** | DTS `reg`、`dram_size`、`owned_memory_size`、U-Boot EFI 图四者一致，结论写进 `porting.toml` |
| P1 | **SMMU 决策落地** | 明确记录“不实现 `ArmSmmu4K`”及依据（QCOM SMMU-500、`ufshc` 无 `iommus`、DMA 身份映射已实测可用） |
| P2 | **`AppleKeyStoreState` / `ShengPreflight`** | 要么接进 `[components] include` 并补初始化调用方，要么写明不适用及理由 |
| P3 | **显示**：DSI + DPU，复用 `cont_splash_region` | 屏上是内核帧缓冲内容，而不是 U-Boot 残留 |
| P4 | **输入**：Synaptics S3706 | 触摸事件可读 |

---

## 8. 已知偏差与风险

1. **`VerifiedRoot` 是空锚点**：`board.toml` 自己写明它会 fail-closed 在 `VR_KEY`，靠 `rmx1901-allow-unverified=1` 放行——安全姿态上的已知缺口，不能算“策略验证通过”。
2. **内存三个口径不一致**：物理 6 GB、DTS 1.97 GiB、`owned_memory_size` 512 MiB、U-Boot 报 `DRAM: 2 GiB`。
3. **无 SMMU**：所有主设备直接发物理地址，依赖固件没给它们建表。
4. **固件层是 U-Boot**：官方要求的 UEFI 图形/输入/块设备协议不完整，显示与输入只能自己从 MMIO 起。
5. **USB 的 Apple 路径永久关闭**：21H461 的 kernelcache 无 chained fixups，且 17.7.11 是 iPad7,1 的最后一版。
6. **DTS 属性与内核补丁必须成对上线**：`cluster-type`、`iommus` 这类属性会被 ADT 原样带进内核，但内核侧的数组与拓扑容量是编死的；任何一项单独改都会变成栈/数组越界而不是编译错。本仓已在本轮撞过一次。

---

## 9. 复现与回滚

- 回官方系统：`fastboot flash boot boot_stock.img`、`fastboot erase misc`、`fastboot reboot`
- 回到 U-Boot：刷 `boot-efi-rmx1901.img`
- 已验证可用的 U-Boot 变体：`boot.img` / `boot-probe.img` / `boot-diag.img` / `boot-usb.img` / `boot-efi.img`

---

## 10. 参考

- <https://unixnu.com/zh/porting/>
- <https://unixnu.com/zh/porting/steps>
- <https://unixnu.com/zh/porting/platform>
- <https://unixnu.com/zh/porting/device-tree>
- <https://unixnu.com/zh/porting/drivers>
- <https://unixnu.com/zh/concepts/boot-chain>
