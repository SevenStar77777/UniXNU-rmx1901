#!/usr/bin/env python3
"""m141: full-ring log page, glyph size selectable at boot.

m140 worked (run #308 painted the ring across the frame) but at 5x12 on a 1080px width the
letters are ~5px wide, and the right-hand strip kept stale panel rows because the wipe only
covered 119 columns.

  1  ring at 5x12, 6px advance:  119 cols x 186 rows, all 184 lines, smallest glyphs
  3  ring at 10x12, 11px advance: 98 cols x 186 rows, all 184 lines, twice as wide (default)
  2  ring at 10x24, 11px advance: 98 cols x  93 rows, last 93 lines, largest glyphs

Choose with the boot arg rmx1901-logpage, so the size costs a reboot and not a build. Every
repaint rewrites the whole frame from the ring, so no stale status row can survive, and a
toggling dot in the top-right corner shows the painter itself is still running.
"""

import io
import sys

PATH = "package/BootProgress.c"
DRAW = "static void draw(unsigned now) {"
VISIBLE = "const struct bp_core *visible=started ? &render_snapshot : &state;"
OVERLAY = "static void ext_overlay_locked(void) {"
TICKCALL = "  bp_rawlog_tick();"

FUNC = r'''// m141: the ring already holds the whole console; the panel showed 7 lines of it and turned the
// page every 6 s, which is 27 photographs for 184 lines. This paints the ring itself. Three cell
// sizes, chosen with rmx1901-logpage: 1 = 5x12, 119 cols x 186 rows; 3 = 10x12, 98 cols x 186 rows
// (default, all 184 lines, twice as wide); 2 = 10x24, 98 cols x 93 rows (last 93 lines only).
// The frame is 1080x2340, so 184 lines fit at 12px pitch; only a 24px pitch has to drop lines.
static unsigned rmx_logp_lines, rmx_logp_at, rmx_logp_mode;
static unsigned rmx_logp_mode_get(void) {
  if (!rmx_logp_mode) {
    unsigned v = 3;
    PE_parse_boot_argn("rmx1901-logpage", &v, sizeof(v));
    if (!v || v > 3) v = 3;
    rmx_logp_mode = v;
  }
  return rmx_logp_mode;
}
static void bp_rawlog_paint(const struct bp_core *v, unsigned now) {
  struct bp_display *d = &display;
  if (!d->bound || !d->frame) return;
  if (__atomic_load_n(&d->yield_requested, __ATOMIC_ACQUIRE)) return;
  if (v->log_lines == rmx_logp_lines && now >= rmx_logp_at && now - rmx_logp_at < 1) return;
  rmx_logp_lines = v->log_lines;
  rmx_logp_at = now;
  unsigned mode = rmx_logp_mode_get();
  unsigned adv = mode == 1 ? 6 : 11, pit = mode == 2 ? 24 : 12;
  unsigned sx = mode == 1 ? 1 : 2, sy = mode == 2 ? 2 : 1;
  unsigned inset = d->height / 24;   // the panel's own top inset
  unsigned cols = d->width / adv;
  if (cols > BP_COLS - 1) cols = BP_COLS - 1;
  unsigned rows = d->height > inset ? (d->height - inset) / pit : 0;
  unsigned have = v->log_lines < BP_LOGS ? v->log_lines : (unsigned)BP_LOGS;
  if (!rows || !cols || !have) return;
  if (rows > have) rows = have;
  // The ring wraps at BP_LOGS and log_row is the newest line, so the window ends there; what does
  // not fit (mode 2 only) is the oldest end of the console.
  unsigned first = (v->log_row + BP_LOGS - (rows - 1)) % BP_LOGS;
  for (unsigned r = 0; r < rows; ++r) {
    if (__atomic_load_n(&d->yield_requested, __ATOMIC_ACQUIRE)) return;
    const char *text = v->logs[(first + r) % BP_LOGS];
    for (unsigned x = 0; x < cols; ++x) {
      unsigned c = (unsigned char)text[x];
      if (c < 32 || c > 126) c = ' ';
      uint64_t glyph = font[c - 32];
      for (unsigned gy = 0; gy < 12; ++gy) {
        // Font.h stores the first six rows in the high word.
        unsigned bits = gy < 6 ? (unsigned)(glyph >> (32 + gy * 5)) :
                        (unsigned)(glyph >> ((gy - 6) * 5));
        for (unsigned dy = 0; dy < sy; ++dy) {
          uintptr_t at = d->frame + (uintptr_t)(inset + r * pit + gy * sy + dy) * d->stride +
                         (uintptr_t)x * adv * 4;
          for (unsigned dx = 0; dx < 5; ++dx)
            for (unsigned sxx = 0; sxx < sx; ++sxx)
              *(volatile uint32_t *)(at + (uintptr_t)(dx * sx + sxx) * 4) =
                ((bits >> dx) & 1) ? 0xffffffffu : 0u;
          if (adv > 10)
            *(volatile uint32_t *)(at + 10 * 4) = 0u;   // the one-pixel gutter, kept black
        }
      }
    }
  }
  // Heartbeat: a 6px dot in the top-right corner that changes every repaint, so a still screen
  // with a still dot means the kernel is silent rather than the painter being wedged.
  unsigned bright = now & 1;
  for (unsigned y = 0; y < 6; ++y)
    for (unsigned x = 0; x < 6; ++x)
      *(volatile uint32_t *)(d->frame + (uintptr_t)(inset + 2 + y) * d->stride +
                             (uintptr_t)(d->width - 12 + x) * 4) =
        bright ? 0xffffffffu : 0xff202020u;
}
static void bp_rawlog_tick(void) {
  if (!rmx_logp_lines) return;
  unsigned t = seconds();
  if (t < 12) return;
  bp_rawlog_paint(&state, t);
}
'''

HOOK = r'''  // m141: 12 s is late enough that the ring has the console in it. From here the panel is not a
  // status page any more, it is the console, and draw() returns without the panel's own repaint.
  if (now >= 12 && visible->log_lines >= 24) {
    bp_rawlog_paint(visible, now);
    __asm__ volatile("dsb sy" ::: "memory");
    last_draw = now;
    return;
  }
'''


def main():
    src = io.open(PATH, encoding="utf-8").read()
    if "bp_rawlog_paint" in src:
        print("m141: already applied")
        return 0
    i = src.find(DRAW)
    if i < 0:
        print("m141: FAIL, the draw() anchor is not in the file")
        return 1
    j = src.find(VISIBLE, i)
    if j < 0:
        print("m141: FAIL, the visible anchor is not in the file")
        return 1
    j_end = j + len(VISIBLE)
    out = src[:i] + FUNC + src[i:j_end] + "\n" + HOOK + src[j_end:]

    # The overlay tick is optional: if the chain has moved that function the log page still works,
    # it just stops repainting while the kernel is quiet.
    k = out.find(OVERLAY)
    tick = False
    if k >= 0:
        k_end = k + len(OVERLAY)
        out = out[:k_end] + "\n" + TICKCALL + out[k_end:]
        tick = True

    io.open(PATH, "w", encoding="utf-8", newline="\n").write(out)
    print("m141: function before draw()@%d, hook after visible@%d, tick=%s" % (i, j, tick))
    check = io.open(PATH, encoding="utf-8").read()
    if check.count("bp_rawlog_paint") != 3:
        print("m141: FAIL, bp_rawlog_paint appears %d times" % check.count("bp_rawlog_paint"))
        return 1
    if "if (now >= 12 && visible->log_lines >= 24)" not in check:
        print("m141: FAIL, the hook is missing")
        return 1
    print("m141: verified, file is now %d bytes" % len(check))
    return 0


sys.exit(main())
