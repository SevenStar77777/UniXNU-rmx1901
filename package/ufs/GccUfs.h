// SPDX-License-Identifier: BSD-2-Clause-Patent
// GCC registers used by UFS on realme X (RMX1901, SDM710).
//
// Transcribed from the vendor kernel's own clock driver for this SoC:
// android_kernel_realme_sdm710 @ ten, drivers/clk/qcom/gcc-sdm845.c, which carries
// the sdm670 descriptor ({ .compatible = "qcom,gcc-sdm670" }, line 4082) and is
// therefore the authoritative table for this board's GCC. The DT confirms the
// binding: clock_gcc in sdm670.dtsi is compatible "qcom,gcc-sdm670", syscon,
// reg 0x100000 length 0x1f0000.
//
// Every offset below differs from the SM8550 transcription this file used to carry
// except the UFS PHY GDSCR; the previous values point at SM8550 branch registers that
// on this board are other branches or unrelated GCC registers. Provenance for each
// value is the .halt_reg or .clkr.enable_reg field of the named clock.
#ifndef NATIVE_UFS_GCC_UFS_H
#define NATIVE_UFS_GCC_UFS_H

// Physical windows from the vendor DT (clock-controller@100000, ufshc@1d84000).
#define GCC_BASE                      0x00100000ULL
#define UFS_HC_BASE                   0x01d84000ULL
#define UFS_HC_SIZE                   0x3000ULL

// qcom,gdsc@0x177004 in msm-gdsc-sdm845.dtsi: 0x100000 + 0x77004. Same as SM8550.
#define GCC_UFS_PHY_GDSCR             0x77004
// gcc_ufs_phy_gdsc is the only UFS power domain on this board. The SM8550 UFS memory
// PHY GDSCR at 0x9e000 has no counterpart here; 0x9e000 is an unrelated GCC register
// on this SoC, so the inspection must not read it as a power state.
#define NATIVE_UFS_HAS_MEM_PHY_GDSC   0

// gcc_ufs_phy_axi_clk     .halt_reg 0x7700c   (BRANCH_HALT, hwcg_bit 1)
#define GCC_UFS_PHY_AXI_ENABLE        0x7700c
// gcc_ufs_phy_ahb_clk     .halt_reg 0x77010   (BRANCH_HALT, hwcg_bit 1)
#define GCC_UFS_PHY_AHB_ENABLE        0x77010
// gcc_ufs_phy_tx_symbol_0_clk .clkr.enable_reg 0x77014 (clk_gate2, BIT(0), udelay 500)
#define GCC_UFS_PHY_TX_SYMBOL0_ENABLE 0x77014
// gcc_ufs_phy_rx_symbol_0_clk .clkr.enable_reg 0x77018 (clk_gate2, BIT(0), udelay 500)
#define GCC_UFS_PHY_RX_SYMBOL0_ENABLE 0x77018
// gcc_ufs_phy_unipro_core_clk .halt_reg 0x77054 (BRANCH_HALT, hwcg_bit 1)
#define GCC_UFS_PHY_UNIPRO_CORE_ENABLE 0x77054
// gcc_ufs_phy_ice_core_clk .halt_reg 0x77058  (BRANCH_HALT, hwcg_bit 1)
#define GCC_UFS_PHY_ICE_CORE_ENABLE   0x77058
// gcc_ufs_phy_phy_aux_clk .halt_reg 0x7708c   (BRANCH_HALT, hwcg_bit 1)
#define GCC_UFS_PHY_PHY_AUX_ENABLE    0x7708c
// gcc_ufs_phy_rx_symbol_1_clk .clkr.enable_reg 0x770a8 (clk_gate2, BIT(0), udelay 500)
#define GCC_UFS_PHY_RX_SYMBOL1_ENABLE 0x770a8
// gcc_aggre_ufs_phy_axi_clk .halt_reg 0x82024 (BRANCH_HALT, hwcg_bit 1). This is
// bus_aggr_clk in the DT: it sits in the AGGRE_NOC part of the same GCC window, not
// next to the UFS PHY branches; the DT window (0x100000 length 0x1f0000) covers it.
#define GCC_AGGRE_UFS_PHY_AXI_ENABLE  0x82024

#define GCC_UFS_BRANCH_ENABLE_BIT     0x1U

// Every UFS branch above sets hwcg_bit=1 in gcc-sdm845.c, so CLK_OFF=1 on an idle
// branch is normal and the enable bit, not CLK_OFF, gates a read.
// The reset and RPMh/TCSR/QMP-PHY programming are not represented here: their
// semantics are not qualified and NativeUfs must not write them speculatively.
#endif
