// SPDX-License-Identifier: BSD-2-Clause-Patent
//
// m21: the m20 photograph reports win=probe/gated/start/bail = 0/0/0/0, and the
// personality text of Rmx1901WindowPublisher is present in the built kernel, so
// IOKit never instanciated the service and no SHNGROOT window was ever published
// (native_ufs_root_step stayed 0, vfs stayed unset). This translation unit reuses
// the publisher by including it and adds one C entry point for the monitor thread:
// build the service by hand, attach it to IOResources, run the same start().
//
// Included rather than linked a second time: the publisher keeps its single
// definition of both meta classes and the archive still carries one object with
// both the personality symbols and this entry point.

#include "Rmx1901WindowPublisher.cpp"

extern "C" {
volatile uint32_t rmx1901_window_kick_calls;
volatile uint32_t rmx1901_window_kick_step;
}

extern "C" int
rmx1901_window_kick(void)
{
	static volatile uint32_t done = 0;

	if (__atomic_exchange_n(&done, 1u, __ATOMIC_SEQ_CST)) {
		return -2;    /* already attempted */
	}
	__atomic_fetch_add(&rmx1901_window_kick_calls, 1, __ATOMIC_RELAXED);
	IOService *resources = IOService::getResourceService();
	if (!resources) {
		rmx1901_window_kick_step = 1;
		return -3;
	}
	Rmx1901WindowPublisher *owner = OSTypeAlloc(Rmx1901WindowPublisher);
	if (!owner) {
		rmx1901_window_kick_step = 2;
		return -4;
	}
	/* m21b: IOService::init takes a property dictionary, not a provider; the
	 * provider is handed over by attach(). m21 passed resources to init and the
	 * archive-09 compile stopped with "no matching member function for call
	 * to 'init'". */
	if (!owner->init()) {
		rmx1901_window_kick_step = 3;
		owner->release();
		return -5;
	}
	if (!owner->attach(resources)) {
		rmx1901_window_kick_step = 4;
		owner->release();
		return -6;
	}
	if (!owner->start(resources)) {
		rmx1901_window_kick_step = 5;   /* start_bail says which early return */
		owner->release();
		return -7;
	}
	rmx1901_window_kick_step = 6;   /* start() registered the service */
	return 0;
}
