# package/ufs — ShengUfs 的本板副本

上游：`UniXNU/ShengUfs`，revision `8f7ea0f20edef952a62233275c2e1ac659f281e2`（2026-12-04）。
本目录由 `scripts/vendor-board-ufs.py` 从该 revision 生成（`package/ufs-overlay` 里的 patch 与校验清单），不要手改；它是该 revision 的**整树副本**，只有 `GccUfs.h` 与 `NativeUfs.cpp::inspect()` 两处改动，其余 15 个文件逐字节一致（含 `tests/`、`Info.plist`、`LICENSE`、上游 `README.md`）。

## 为什么留副本

组件配方是 `build-arm-driver.py ShengUfs`，它直接编译源树，**没有补丁钩子**；`GccUfs.h` 又是引号 include，外部 `-I` 覆盖不掉。而本板必须改它，理由见下表。
因此按 `feeds.toml` 的 `local` 规则钉在 `package/ufs`（odin 与 nuwa 的同一种做法），`unixnu status` 会报 `origin local (feeds)`，`unixnu.lock` 不记录本地源。

## GccUfs.h：SM8550 → SDM710

上游表取自 `gcc-sm8550.c`。本板 `clock_gcc` 的 compatible 是 `qcom,gcc-sdm670`（`sdm670.dtsi`，reg `0x100000` len `0x1f0000`），而原厂 `drivers/clk/qcom/gcc-sdm845.c:4082` 的 `gcc_sdm670_desc` 正好匹配这个串 —— 也就是说**本板 GCC 就是 SDM845 时钟树的 sdm670 变体**，那张表才是本板权威值。

| 宏 | 上游（SM8550） | 本板（SDM710） | 依据（原厂 gcc-sdm845.c 字段） |
|---|---|---|---|
| `GCC_UFS_PHY_GDSCR` | 0x77004 | **0x77004** | `msm-gdsc-sdm845.dtsi` `qcom,gdsc@0x177004` |
| `GCC_UFS_MEM_PHY_GDSCR` | 0x9e000 | **无此域** | 本板只有 `ufs_phy_gdsc` 一个 UFS 电源域 |
| `GCC_UFS_PHY_AXI_ENABLE` | 0x77018 | **0x7700c** | `gcc_ufs_phy_axi_clk.halt_reg` |
| `GCC_UFS_PHY_AHB_ENABLE` | 0x77024 | **0x77010** | `gcc_ufs_phy_ahb_clk.halt_reg` |
| `GCC_UFS_PHY_TX_SYMBOL0_ENABLE` | 0x77028 | **0x77014** | `gcc_ufs_phy_tx_symbol_0_clk.clkr.enable_reg` |
| `GCC_UFS_PHY_RX_SYMBOL0_ENABLE` | 0x7702c | **0x77018** | `gcc_ufs_phy_rx_symbol_0_clk.clkr.enable_reg` |
| `GCC_UFS_PHY_UNIPRO_CORE_ENABLE` | 0x77068 | **0x77054** | `gcc_ufs_phy_unipro_core_clk.halt_reg` |
| `GCC_UFS_PHY_ICE_CORE_ENABLE` | 0x77074 | **0x77058** | `gcc_ufs_phy_ice_core_clk.halt_reg` |
| `GCC_UFS_PHY_PHY_AUX_ENABLE` | 0x770b0 | **0x7708c** | `gcc_ufs_phy_phy_aux_clk.halt_reg` |
| `GCC_UFS_PHY_RX_SYMBOL1_ENABLE` | 0x770cc | **0x770a8** | `gcc_ufs_phy_rx_symbol_1_clk.clkr.enable_reg` |
| `GCC_AGGRE_UFS_PHY_AXI_ENABLE` | 0x770e4 | **0x82024** | `gcc_aggre_ufs_phy_axi_clk.halt_reg`（AGGRE_NOC 段） |

除 GDSCR 外**十一项全部不同**。上游值在本板上分别落在别的分支上（例如上游的 `axi` 0x77018 在本板是 `rx_symbol_0` 的门控，上游的 `ahb` 0x77024 在本板不在 UFS 段，上游 `aggre` 0x770e4 在本板是别的 AGGRE 分支）。

## NativeUfs.cpp 改动

只改 `inspect()`（`native-ufs-probe=2` 的只读探针），共两处，用 `NATIVE_UFS_HAS_MEM_PHY_GDSC` 门控：

1. 没有该电源域时不再映射并读 `0x9e000`（本板上那是无关寄存器），`memPhyMap`/`memPhy` 一并收起；
2. `memGdsc` 报 `0xffffffff`，panic 文本注明 `ffffffff: no such domain on this board`。

判断逻辑（`powered && busClocks`）不变，只是现在读的是本板真实分支。

## 未改但已知的本板差异

- `UFS_HC_BASE 0x1d84000 / 0x3000` 两侧一致（本板 DT 同址同长）。
- `smmuBypassStream (0x60, ...)` 与 `SmmuTakeover.h` 的 S2CR 编码**未改**：本板原厂全树 UFS 节点没有 `iommus`，UFS 不在 `apps_smmu` 后面，这条路径在当前板上不该被走到。是否删除该调用属于存储方案变更，另议，不混进这次改动。
- 探针优先级：`native-ufs-probe` 非零时在 `start()` 里先于 `native-ufs-root` 执行，所以只读探针不会碰根卷路径。

## 验证

本文件随 `porting.toml` 的 storage 区域一起记录；探针输出（`gdsc/axi/ahb/unipro/txsym/rxsym/aux/hc_read/cap/ver/is/hcs/hce/utrlba`）填第二级"控制器访问"的完成条件。
