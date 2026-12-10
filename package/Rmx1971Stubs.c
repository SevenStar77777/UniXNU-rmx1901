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

void rmx1971_usb_poll(void)
{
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
