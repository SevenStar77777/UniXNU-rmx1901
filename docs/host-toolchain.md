# 主机准备与工具记录

依据 `docs/building.md` 第 1、2 节与第 "Linux 主机" 段。本文件记录**实际跑过的主机命令、版本与结果**，
供 `porting.toml` 的 `configuration` 区域作为主机证据引用。

## 1. 主机

| 项 | 值 |
| --- | --- |
| 内核 | Linux 6.6.95.bck.4-rc6-amd64 x86_64 |
| CPU / 内存 | 2 vCPU / 3 GiB |
| 可用磁盘 | 9.7 GiB |
| python3 | 3.12.11 |
| git | 2.34.1 |

## 2. 仓库准备

按官方命令克隆，**带 submodule**（`--recurse-submodules`）。不带 submodule 时 `unixnu status --json`
会因 `kits/XnuPrelink/patches/xnu-10063.141.1-security-init.patch` 缺失而失败，这是第一次尝试的实际结果。

| 仓库 | 版本 |
| --- | --- |
| UniXNU（核心） | `7b1237932be1c66c85b39ddb702e1473deb1cc3b` |
| 核心 submodule | `git submodule update --init --depth 1`，20 个路径就位 |
| UniXNU-rmx1901（设备） | `54464f851e5cb32c1b0d5b556af5ff3d73d44ca0` |
| uefi-rmx1901 | **不存在**（官方第 5 步要求 `--uefi ../uefi-<device>`） |

## 3. 实际运行的命令与结果

```sh
./unixnu defconfig rmx1901_defconfig -D ../device
```
退出码 0。输出 `configuration rmx1901_defconfig -> out/rmx1901/ipados-17.7.11-21H461/rmx1901/.config`，
并按 `feeds.toml` 拉取 SoC 层 `57UU/UniXNU-sdm710-common` 至 `9b997c978e954c7c1d2fa7ab07c10981676dd0da`。

```sh
./unixnu fetch
```
退出码 0。在设备仓库写入 `unixnu.lock`，固定 10 个源：AvailabilityVersions、IOStorageFamily、ShengUfs、
corecrypto-2023、edk2、libdispatch、libplatform、libpthread、sdm710、xnu。

```sh
./unixnu status --json
```
退出码 0，输出 37 117 字节。解析结果要点：

- 输出目录 `out/rmx1901/ipados-17.7.11-21H461/rmx1901/`；profile 由 arch/arm64 + feeds 的 sdm710 + os/ipados-17.7.11-21H461 + 设备仓库组成。
- 九个组件全部解析到钉住的 revision，依赖补全后 `ShengUfs` 带上 `VirtioMmioBlock`、`VerifiedRoot`。
- 补丁顺序 `arch:patches/xnu/series → soc:patches/xnu/series → os:patches/xnu/series → device:patches/xnu/series`。
- 预链接输入：kernelcache sha256 `f18b4df865405f2a287b84977d7aca745e056d656d9fc9df1662970ce2969de7`，
  slide `-0x1000000`，`early_security_init` 落在 `com.apple.driver.AppleMobileFileIntegrity=0xfffffff005ab4ae0`，31 个 prelink roots。
- SoC 描述：`GIC-500 (GICv3)`、Adreno 616、2×Cortex-A75 + 6×Cortex-A55（来源 arch/arm64/boot/dts/qcom/sdm670.dtsi）。
- 组件目录里 `ShengUfs` 自己的字段写着 hardware `SM8550 UFS controller`、board_dependencies `SM8550 clocks and SMMU`、
  verified_devices `sheng` —— 即上游目录本身就声明它是 SM8550 驱动。

## 4. 未完成的主机项（如实记录）

- **`./unixnu ipsw fetch` / `./unixnu tree` 未运行**：IPSW 与本机磁盘（9.7 GiB）不匹配。
- **Linux 内核工具链未安装**：官方要求 `scripts/linux/setup-toolchain.py`
  （`git patch flex bison bzip2 cpio rsync curl wget ca-certificates tcsh unifdef cmake clang lld mtools
  build-essential pkg-config ninja-build python3 python3-dev xz-utils libssl-dev zlib1g-dev libbsd-dev
  uuid-dev llvm-dev libclang-dev device-tree-compiler`），本机 2 vCPU / 3 GiB 也不足以构建 XNU。
  内核与 Data 步骤继续在 GitHub `macos-26` runner 上跑（Xcode 26.6），与官方"托管构建"路径一致。
- 因此本记录的设备证据缺少可钉住的本地构建 revision；`storage` 等区域维持 `implemented`。
