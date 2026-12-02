	{
		extern void boot_progress_putc(char);
		#define RMX_KA_PUT(s) do { const char *_p = (s); while (*_p) { boot_progress_putc(*_p++); } } while (0)
		#define RMX_KA_HEX(v, n) do { int _s; for (_s = (n) * 4 - 4; _s >= 0; _s -= 4) { int _x = (int)(((unsigned long long)(v) >> _s) & 0xFULL); boot_progress_putc((char)(_x < 10 ? '0' + _x : 'a' + (_x - 10))); } } while (0)
		#define RMX_KA_DEC(v) do { char _d[24]; int _j = 0; unsigned long long _t = (unsigned long long)(v); do { _d[_j++] = (char)('0' + (int)(_t % 10ULL)); _t /= 10ULL; } while (_t != 0ULL); while (_j > 0) { boot_progress_putc(_d[--_j]); } } while (0)
		static unsigned long long rmx_ka_n;
		rmx_ka_n++;
		if (rmx_ka_n <= 4ULL || (rmx_ka_n & 0x7fULL) == 0ULL) {
			RMX_KA_PUT("KA n=");
			RMX_KA_DEC(rmx_ka_n);
			RMX_KA_PUT(" pc=");
			RMX_KA_HEX(get_saved_state_pc(state), 16);
			RMX_KA_PUT(" far=");
			RMX_KA_HEX(fault_addr, 16);
			RMX_KA_PUT(" esr=");
			RMX_KA_HEX(esr, 8);
			RMX_KA_PUT(" fc=");
			RMX_KA_HEX(fault_code, 4);
			RMX_KA_PUT("\n");
		}
	}
