/* Inert definitions of the board-probe symbols the diagnostic kit references.
 *
 * BootProgress.c reaches two hardware kits as weak imports: it mirrors every
 * console character to a CDC-ACM USB console (the shared layer's kit) and, at level 2,
 * prints the USB bring-up and SDCC1 eMMC counters. Neither applies here:
 * RMX1971 stores on UFS, so there is no SDCC1 driver to report from, and the
 * USB console is a bring-up device this port has not got to yet.
 *
 * They cannot simply be left out. A missing weak data symbol resolves to
 * address zero and the panel reads it, and boot_progress_putc() calls
 * rmx1971_usb_log_char() on the first character the kernel prints, so an
 * unresolved import is an immediate panic before anything is visible. Defining
 * them here keeps the diagnostic build intact and inert, which is what the
 * first boot on a new board wants: no poking at registers nobody has mapped.
 *
 * Replace each with the real thing when it exists -- a UFS log writer for this
 * board, or a USB console once DWC3 is up.
 */

typedef unsigned int u32;

typedef unsigned long long u64;

volatile u32 rmx1971_usb_step;
volatile u32 rmx1971_usb_gcc;
volatile u32 rmx1971_usb_smmu;
volatile u32 rmx1971_usb_dwc;
volatile u32 rmx1971_usb_dsts;
volatile u32 rmx1971_usb_clk;
volatile u32 rmx1971_usb_pll;

void rmx1971_usb_log_char(char c)
{
	(void)c;
}

/* USB block probe, read-only stage.
 *
 * The panel already owns a USB row -- "USB step= txev= rxev= chars= echo= poll="
 * fed by rmx1971_usb_step/gcc/clk/smmu/pll/dwc -- because the shared boot kit
 * expects a USB console kit, and official UniXNU ships none. The boot loader
 * just ran fastboot over this same port, so the question is whether its GCC
 * clocks and the QUSB2 PHY are still up: if they are, a gadget stack is a
 * software problem rather than a power-and-clock problem.
 *
 * Addresses from the vendor DTS (sdm845-670-usb-common.dtsi of
 * LawRun_realme_sdm710): DWC3 core ssusb@0x0a600000 len 0xcd00, QUSB2 PHY
 * @0x088e2000 (v2 layout, PLL_STATUS 0x1a0), ahb2phy @0x088ee000. GCC offsets
 * from gcc-sdm845.c, the binding this DTS uses: gdsc 0xf004, master branch
 * enable 0xf00c, mock-utmi 0xf014, sleep 0xf010, phy cfg ahb2phy 0x6a004.
 *
 * Read-only and gated twice: if the master clock branch or the PHY AHB gate
 * reads disabled, stop before touching that block. A register read on an
 * unclocked or collapsed Qualcomm block can stall the bus, and losing the panel
 * to a probe is a worse trade than not knowing.
 *
 * Slots, in the row's existing order:
 *   step  = 1 mapped / 2 clocks off / 3 master clock on / 4 controller + PHY read
 *   txev  = DWC3 GSNPSID           0x0a60c100
 *   rxev  = DWC3 GHWPARAMS0        0x0a60c110
 *   chars = GCC usb30_prim GDSCR   0xf004
 *   echo  = QUSB2 PLL_STATUS       0x088e21a0
 *   poll  = DWC3 DSTS              0x0a60010c
 */
extern u64 armcpu_map_physical(u64, u64) __attribute__((weak_import));

static u32 rmx_usb_rd(u64 base, unsigned off)
{
	return *(volatile u32 *)(unsigned long)(base + off);
}

void rmx1971_usb_poll(void)
{
	static u64 gcc, gcc_phy, dwc, phy;
	static unsigned stage;

	if (stage >= 4 || !&armcpu_map_physical) return;
	if (!gcc) {
		gcc = armcpu_map_physical(0x00100000ULL, 0x10000ULL);
		gcc_phy = armcpu_map_physical(0x0016a000ULL, 0x1000ULL);
		stage = gcc ? 2 : 1;
		rmx1971_usb_step = stage;
		if (!gcc) return;
	}
	if (rmx1971_usb_step == 2) {
		/* enables and halts both live in the same branch register: bit 0 is the
		 * software enable, bit 2 the "root off" halt. */
		if (!(rmx_usb_rd(gcc, 0xf00c) & 1)) return;
		rmx1971_usb_step = 3;
		rmx1971_usb_smmu = rmx_usb_rd(gcc, 0xf004);            /* chars = GDSCR */
		if (!gcc_phy || !(rmx_usb_rd(gcc_phy, 0x6a004) & 1)) return;
		if (!dwc) {
			dwc = armcpu_map_physical(0x0a600000ULL, 0x10000ULL);
			phy = armcpu_map_physical(0x088e2000ULL, 0x2000ULL);
			if (!dwc || !phy) return;
		}
		rmx1971_usb_gcc = rmx_usb_rd(dwc, 0xc100);             /* txev = GSNPSID */
		rmx1971_usb_clk = rmx_usb_rd(dwc, 0xc110);             /* rxev = GHWPARAMS0 */
		rmx1971_usb_dwc = rmx_usb_rd(dwc, 0x010c);             /* poll = DSTS */
		rmx1971_usb_pll = rmx_usb_rd(phy, 0x01a0);             /* echo = PLL_STATUS */
		rmx1971_usb_step = 4;
	}
}

volatile unsigned int rmx1971_emmc_step;
volatile unsigned int rmx1971_emmc_version;
volatile unsigned int rmx1971_emmc_caps;
volatile unsigned int rmx1971_emmc_state;
volatile unsigned int rmx1971_emmc_clock;
volatile unsigned int rmx1971_emmc_power;
volatile unsigned int rmx1971_emmc_halts;

/* The sweet-ufs writable-window diagnostics (m88-m93) left the tree together with
 * that driver: this board now builds the official ShengUfs chain, where the data
 * volume is the official data-persist path and no /dev/ufsdata0 exists at all.
 * The panel rows that read these still compile, so they must not stay unresolved.
 * -999 is the kit's own "not measured" sentinel: BootProgress.c suppresses the DEV
 * row when it sees it, and the UFS row prints LK=-999 rather than borrowing a vnode
 * result that never happened -- a zero would read as a real measurement.
 * Weak, so the real definitions win the day the window comes back.
 */
__attribute__((weak)) int rmx1901_ufs_data_ready;
__attribute__((weak)) int rmx1901_ufs_data_lk = -999;
__attribute__((weak)) int rmx1901_dev_bs_err = -999;
__attribute__((weak)) int rmx1901_dev_bc_err = -999;
__attribute__((weak)) int rmx1901_dev_read_err = -999;
__attribute__((weak)) u64 rmx1901_dev_bs;
__attribute__((weak)) u64 rmx1901_dev_bc;
__attribute__((weak)) u32 rmx1901_dev_magic;
__attribute__((weak)) u64 rmx1901_ufs_data_mib;
__attribute__((weak)) u32 rmx1901_ufs_data_magic;
__attribute__((weak)) u32 rmx1901_ufs_data_bs;
__attribute__((weak)) u64 rmx1901_ufs_data_bc;
__attribute__((weak)) int rmx1901_ufs_data_dev = -1;
__attribute__((weak)) int rmx1901_data_mount_stage;
__attribute__((weak)) int rmx1901_data_mount_code;
