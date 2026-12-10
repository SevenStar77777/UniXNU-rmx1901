// SPDX-License-Identifier: MIT
// Advertise an ApplePMGRNub to the unchanged AMFI.
//
// AMFI's ConfigurationSettings finds the power manager through
// IOService::serviceMatching("ApplePMGRNub") + waitForMatchingService, then ORs bit 2 into the
// always-on state it reads back. The target helpers behind that call load the provider from
// nub+0x88 and, when the field is NULL, return 0 / return without writing. Publishing a bare
// ApplePMGRNub therefore satisfies the latch without implementing Apple's PMGR and without
// patching AMFI: the target kernelcache stays unmodified.
//
// The call site is the sheng-platform-power.patch hook in bsd_init (CONFIG_XNU_SHENG_PMGR=1),
// which runs before AMFI's configuration settings are initialised.
//
// This file also carries the read-only UFS bring-up peek (rmx1901-ufs-peek=1). It reads the
// same GCC and UFS host windows that ShengUfs inspect() reads under native-ufs-probe=2, with
// the same power/clock gating, but it reports through IOLog and the boot-progress stage list
// instead of panic: a panic screen is disabled on this board, so a panicking probe resets the
// device and leaves the photographed boot with nothing but the one-second frame.
//
// And the read-only USB peek (usb-peek, runs with sheng-pmgr>=2): whether the chain that hands
// over from fastboot leaves the DWC3 core and its QUSB2 PHY alive. That single answer decides if
// this board still needs an RPM power vote before any USB driver work is worth writing.
#include <IOKit/IOLib.h>
#include <IOKit/IOPlatformExpert.h>
#include <IOKit/IOService.h>
#include <IOKit/IODeviceMemory.h>
#include <IOKit/IOMemoryDescriptor.h>
#include <libkern/c++/OSKext.h>
#include <libkern/c++/OSMetaClass.h>
#include <libkern/c++/OSSymbol.h>
#include <pexpert/pexpert.h>

extern "C" void sheng_pmgr_run(void);
extern "C" void boot_progress_stage(const char *text);

// Bring-up evidence for the boot-progress panel and the UFS log: 0 nothing tried, 1 class absent,
// 2 allocation failed, 3 published, 4 discovery check failed.
volatile uint32_t rmx1971_pmgr_step;
volatile uint32_t rmx1971_pmgr_class_size;
volatile uint64_t rmx1971_pmgr_nub;

// Read-only UFS peek evidence, index by meaning:
// 0 mapped, 1 gdsc, 2 memGdsc, 3 axi, 4 ahb, 5 unipro, 6 txsym, 7 rxsym, 8 aux,
// 9 host read, 10 cap, 11 ver, 12 is, 13 hcs, 14 hce, 15 utrlba.
volatile unsigned int rmx1901_ufs_peek[16];

// Read-only USB peek evidence, index by meaning:
// 0 gcc read, 1 USB30_PRIM_GDSCR, 2 master CBCR, 3 mock-UTMI CBCR, 4 sleep CBCR,
// 5 CFG_NOC CBCR, 6 AGGRE CBCR, 7 AHB2PHY CBCR, 8 DWC3 GSNPSID, 9 GCTL, 10 GSTS,
// 11 DCFG, 12 DSTS, 13 QUSB2 PLL_STATUS, 14 QUSB2 POWERDOWN, 15 core read.
volatile unsigned int rmx1901_usb_peek[16];

static uintptr_t rmxPeekMapSize(uint64_t phys, uint64_t size, IOMemoryMap **keep)
{
  IODeviceMemory *memory = IODeviceMemory::withRange(phys, size);
  if (memory == nullptr) {
    return 0;
  }
  IOMemoryMap *mapped = memory->map(kIOMapAnywhere | kIOMapInhibitCache);
  memory->release();
  if (mapped == nullptr) {
    return 0;
  }
  *keep = mapped;
  return static_cast<uintptr_t>(mapped->getVirtualAddress());
}

static uintptr_t rmxPeekMap(uint64_t phys, IOMemoryMap **keep)
{
  return rmxPeekMapSize(phys, 0x1000, keep);
}

static uint32_t rmxPeekRead32(uintptr_t base, uint32_t offset)
{
  return *reinterpret_cast<volatile uint32_t *>(base + offset);
}

// native-ufs-probe=2 answers one question and then panics; this answers the same question and
// keeps the machine alive, so the numbers stay on a photographable screen.
static void rmx1901_ufs_peek_run(void)
{
  unsigned enabled = 0;
  if (!PE_parse_boot_argn("rmx1901-ufs-peek", &enabled, sizeof enabled) || (enabled == 0)) {
    return;
  }

  IOMemoryMap *gccMap = nullptr;
  IOMemoryMap *memMap = nullptr;
  IOMemoryMap *hostMap = nullptr;
  // GCC_BASE 0x100000; UFS_PHY_GDSCR 0x77004, UFS_MEM_PHY_GDSCR 0x9e000, host 0x1d84000.
  uintptr_t gcc = rmxPeekMap(0x100000ULL + 0x77000ULL, &gccMap);
  uintptr_t mem = rmxPeekMap(0x100000ULL + 0x9e000ULL, &memMap);
  uintptr_t host = 0;

  if (gcc == 0) {
    boot_progress_stage("ufs-peek: GCC window map failed");
    IOLog("rmx1901-ufs-peek: GCC window map failed gcc=%p mem=%p\n",
          reinterpret_cast<void *>(gcc), reinterpret_cast<void *>(mem));
    if (memMap != nullptr) {
      memMap->release();
    }
    return;
  }

  uint32_t gdsc = rmxPeekRead32(gcc, 0x04);
  uint32_t axi = rmxPeekRead32(gcc, 0x18);
  uint32_t ahb = rmxPeekRead32(gcc, 0x24);
  uint32_t unipro = rmxPeekRead32(gcc, 0x68);
  uint32_t txsym = rmxPeekRead32(gcc, 0x28);
  uint32_t rxsym = rmxPeekRead32(gcc, 0x2c);
  uint32_t aux = rmxPeekRead32(gcc, 0xb0);
  uint32_t memGdsc = (mem != 0) ? rmxPeekRead32(mem, 0x00) : 0xffffffffu;

  // GDSCR bit31 PWR_ON; CBCR bit31 CLK_OFF, bit0 hardware gating.
  bool powered = (gdsc & 0x80000000u) != 0;
  bool busClocks = !(axi & 0x80000000u) && ((ahb & 0x1u) != 0) && ((axi & 0x1u) != 0);
  unsigned hostRead = 0;
  uint32_t cap = 0, ver = 0, is = 0, hcs = 0, hce = 0, utrlba = 0;

  if (powered && busClocks) {
    host = rmxPeekMap(0x1d84000ULL, &hostMap);
    if (host != 0) {
      cap = rmxPeekRead32(host, 0x00);
      ver = rmxPeekRead32(host, 0x08);
      is = rmxPeekRead32(host, 0x20);
      hcs = rmxPeekRead32(host, 0x30);
      hce = rmxPeekRead32(host, 0x34);
      utrlba = rmxPeekRead32(host, 0x50);
      hostRead = 1;
    }
  }

  rmx1901_ufs_peek[0] = 1;
  rmx1901_ufs_peek[1] = gdsc;
  rmx1901_ufs_peek[2] = memGdsc;
  rmx1901_ufs_peek[3] = axi;
  rmx1901_ufs_peek[4] = ahb;
  rmx1901_ufs_peek[5] = unipro;
  rmx1901_ufs_peek[6] = txsym;
  rmx1901_ufs_peek[7] = rxsym;
  rmx1901_ufs_peek[8] = aux;
  rmx1901_ufs_peek[9] = hostRead;
  rmx1901_ufs_peek[10] = cap;
  rmx1901_ufs_peek[11] = ver;
  rmx1901_ufs_peek[12] = is;
  rmx1901_ufs_peek[13] = hcs;
  rmx1901_ufs_peek[14] = hce;
  rmx1901_ufs_peek[15] = utrlba;

  char first[128];
  char second[128];
  snprintf(first, sizeof first, "ufs-peek g=%08x m=%08x a=%08x h=%08x u=%08x",
           gdsc, memGdsc, axi, ahb, unipro);
  snprintf(second, sizeof second, "ufs-peek2 hc=%u cap=%08x ver=%08x hcs=%08x hce=%08x b=%08x",
           hostRead, cap, ver, hcs, hce, utrlba);
  IOLog("rmx1901-ufs-peek: %s t=%08x r=%08x x=%08x\n", first, txsym, rxsym, aux);
  IOLog("rmx1901-ufs-peek: %s is=%08x\n", second, is);
  boot_progress_stage(first);
  boot_progress_stage(second);

  if (gccMap != nullptr) {
    gccMap->release();
  }
  if (memMap != nullptr) {
    memMap->release();
  }
  if (hostMap != nullptr) {
    hostMap->release();
  }
}

// Read-only USB peek. Addresses, each with the place it comes from:
//   GCC_BASE 0x100000 and the USB30_PRIM block at 0xf000 -- Linux gcc-sdm845.c enable_reg offsets
//   recorded in the board notes (gdscr 0xf004, master 0xf00c, sleep 0xf010, mock-UTMI 0xf014,
//   CFG_NOC 0x502c, AGGRE 0x8201c, USB_PHY_CFG_AHB2PHY 0x6a004).
//   DWC3 core 0xa600000 -- sdm845-670-usb-common.dtsi dwc3@a600000 reg <0x0a600000 0xcd00>.
//   QUSB2 PHY v2 0x88e2000 -- qusb@88e2000 reg <0x088e2000 0x400>, PLL_STATUS 0x1a0,
//   POWERDOWN 0x210 (phy-qcom-qusb2.c, and the qusb-phy-reg-offset list in the same dtsi).
// Nothing is written and no reset is touched, so a wrong guess here cannot change the boot; the
// only untested address is the CFG_NOC/AGGRE pair, which sits inside the one GCC window.
static void rmx1901_usb_peek_run(void)
{
  IOMemoryMap *gccMap = nullptr;
  IOMemoryMap *coreMap = nullptr;
  IOMemoryMap *phyMap = nullptr;
  // 0x83000 covers 0x100000+0x6a004 (ahb2phy) and 0x100000+0x8201c (aggre) in one window.
  uintptr_t gcc = rmxPeekMapSize(0x100000ULL, 0x83000ULL, &gccMap);
  if (gcc == 0) {
    boot_progress_stage("usb-peek: GCC window map failed");
    return;
  }

  uint32_t gdscr = rmxPeekRead32(gcc, 0xf004);
  uint32_t master = rmxPeekRead32(gcc, 0xf00c);
  uint32_t sleep = rmxPeekRead32(gcc, 0xf010);
  uint32_t utmi = rmxPeekRead32(gcc, 0xf014);
  uint32_t noc = rmxPeekRead32(gcc, 0x502c);
  uint32_t aggre = rmxPeekRead32(gcc, 0x8201c);
  uint32_t ahb2 = rmxPeekRead32(gcc, 0x6a004);

  uintptr_t core = rmxPeekMapSize(0xa600000ULL, 0xcd00ULL, &coreMap);
  uint32_t id = 0xffffffffu, gctl = 0xffffffffu, gsts = 0xffffffffu;
  uint32_t dcfg = 0xffffffffu, dsts = 0xffffffffu;
  if (core != 0) {
    id = rmxPeekRead32(core, 0xc100);    // DWC3_GSNPSID
    gctl = rmxPeekRead32(core, 0xc110);  // DWC3_GCTL
    gsts = rmxPeekRead32(core, 0xc118);  // DWC3_GSTS
    dcfg = rmxPeekRead32(core, 0xc700);  // DWC3_DCFG
    dsts = rmxPeekRead32(core, 0xc70c);  // DWC3_DSTS
  }

  uintptr_t phy = rmxPeekMapSize(0x88e2000ULL, 0x400ULL, &phyMap);
  uint32_t pll = 0xffffffffu, pwd = 0xffffffffu;
  if (phy != 0) {
    pll = rmxPeekRead32(phy, 0x1a0);  // QUSB2PHY_PLL_COMMON_STATUS_ONE, bit0 PLL_LOCK
    pwd = rmxPeekRead32(phy, 0x210);  // QUSB2PHY_PWR_CTRL1
  }

  rmx1901_usb_peek[0] = 1;
  rmx1901_usb_peek[1] = gdscr;
  rmx1901_usb_peek[2] = master;
  rmx1901_usb_peek[3] = utmi;
  rmx1901_usb_peek[4] = sleep;
  rmx1901_usb_peek[5] = noc;
  rmx1901_usb_peek[6] = aggre;
  rmx1901_usb_peek[7] = ahb2;
  rmx1901_usb_peek[8] = id;
  rmx1901_usb_peek[9] = gctl;
  rmx1901_usb_peek[10] = gsts;
  rmx1901_usb_peek[11] = dcfg;
  rmx1901_usb_peek[12] = dsts;
  rmx1901_usb_peek[13] = pll;
  rmx1901_usb_peek[14] = pwd;
  rmx1901_usb_peek[15] = (core != 0) ? 1u : 0u;

  char first[128];
  char second[128];
  snprintf(first, sizeof first, "usb-peek g=%08x m=%08x u=%08x s=%08x",
           gdscr, master, utmi, sleep);
  snprintf(second, sizeof second, "usb-peek2 id=%08x gs=%08x dc=%08x p=%08x/%08x",
           id, gsts, dcfg, pll, pwd);
  IOLog("rmx1901-usb-peek: %s noc=%08x aggre=%08x ahb2=%08x\n", first, noc, aggre, ahb2);
  IOLog("rmx1901-usb-peek: %s gctl=%08x dsts=%08x core=%u\n", second, gctl, dsts,
        rmx1901_usb_peek[15]);
  boot_progress_stage(first);
  boot_progress_stage(second);

  if (gccMap != nullptr) {
    gccMap->release();
  }
  if (coreMap != nullptr) {
    coreMap->release();
  }
  if (phyMap != nullptr) {
    phyMap->release();
  }
}

static const OSMetaClass *nubMetaClass(void)
{
  const OSSymbol *name = OSSymbol::withCString("ApplePMGRNub");
  if (name == nullptr) {
    return nullptr;
  }
  const OSMetaClass *meta = OSMetaClass::getMetaClassWithName(name);
  name->release();
  return meta;
}

extern "C" void sheng_pmgr_run(void)
{
  rmx1901_ufs_peek_run();

  unsigned mode = 0;
  if (!PE_parse_boot_argn("sheng-pmgr", &mode, sizeof(mode)) || (mode == 0)) {
    return;
  }
  // The USB peek rides on the same switch: sheng-pmgr=2 is already in the payload arguments, and
  // the read is 11 registers on three windows that the rest of the boot already touches.
  rmx1901_usb_peek_run();
  rmx1971_pmgr_step = 1;
  const OSMetaClass *meta = nubMetaClass();
  if (meta == nullptr) {
    // The prelinked kext may not have registered its classes yet at this point; load it explicitly
    // (a no-op when it is already loaded) and look the class up again.
    OSKext::loadKextWithIdentifier("com.apple.driver.ApplePMGR");
    meta = nubMetaClass();
  }
  if (meta == nullptr) {
    IOLog("rmx1971-pmgr: ApplePMGRNub class absent\n");
    return;
  }
  rmx1971_pmgr_class_size = meta->getClassSize();
  IOService *nub = static_cast<IOService *>(meta->alloc());
  if (nub == nullptr) {
    rmx1971_pmgr_step = 2;
    IOLog("rmx1971-pmgr: ApplePMGRNub allocation failed\n");
    return;
  }
  if (!nub->init()) {
    rmx1971_pmgr_step = 2;
    IOLog("rmx1971-pmgr: ApplePMGRNub init failed\n");
    nub->release();
    return;
  }
  IOService *platform = IOService::getPlatform();
  if ((platform != nullptr) && !nub->attach(platform)) {
    rmx1971_pmgr_step = 2;
    IOLog("rmx1971-pmgr: ApplePMGRNub attach failed\n");
    nub->release();
    return;
  }
  // No provider is set: the field AMFI dereferences stays NULL, which is the path that returns 0
  // instead of reaching into Apple's PMGR object.
  nub->registerService(kIOServiceSynchronous);
  rmx1971_pmgr_nub = reinterpret_cast<uint64_t>(nub);
  rmx1971_pmgr_step = 3;
  IOService *found = nullptr;
  OSDictionary *matching = IOService::serviceMatching("ApplePMGRNub");
  if (matching != nullptr) {
    // OSPtr is the raw pointer in this configuration; waitForMatchingService returns it retained.
    found = IOService::waitForMatchingService(matching, 1000000);
    matching->release();
  }
  rmx1971_pmgr_step = (found == nub) ? 4 : 3;
  IOLog("rmx1971-pmgr: ApplePMGRNub size=%u nub=%p found=%p\n", rmx1971_pmgr_class_size, nub, found);
  if (found != nullptr) {
    found->release();
  }
}
