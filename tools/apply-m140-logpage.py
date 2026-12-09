#!/usr/bin/env python3
"""m140: make the panel show the whole ring instead of 7 lines of it.

The patch form of this edit never reached the compiler: `git apply` answered

  error: while searching for:
  static void draw(unsigned now) {
    const struct bp_core *visible=started ? &render_snapshot : &state;
  error: patch failed: package/BootProgress.c:281
  error: package/BootProgress.c: patch does not apply

so the two entry lines of draw() are no longer adjacent once p1 backtrace,
windowkick and cryptex have run over the file, and the build died in pre_build.
This makes the same edit by finding each anchor on its own: no line numbers, no
context block, no assumption that one line follows another. A missing anchor
exits non-zero, so pre_build fails in seconds instead of a 12-minute round.
"""

import io
import sys

PATH = "package/BootProgress.c"
DRAW = "static void draw(unsigned now) {"
VISIBLE = "const struct bp_core *visible=started ? &render_snapshot : &state;"

FUNC = r'''// m140: the ring already holds the whole console; the panel showed 7 lines of it and
// turned the page every 6 s, which is 27 photographs for 184 lines. This draws the ring
// itself: a 5x12 glyph on a 6x12 pitch is 180 columns and 186 rows on a 1080x2340 frame,
// so all 184 lines fit in one frame. display.scale is deliberately ignored (the panel sets
// it to 2 here, which would halve the rows and drop half the console).
static unsigned rmx_logp_lines, rmx_logp_at, rmx_logp_rows, rmx_logp_cols;
static void bp_rawlog_page(const struct bp_core *v, unsigned now) {
  struct bp_display *d = &display;
  if (!d->bound || !d->frame) return;
  if (__atomic_load_n(&d->yield_requested, __ATOMIC_ACQUIRE)) return;
  if (v->log_lines == rmx_logp_lines && now >= rmx_logp_at && now - rmx_logp_at < 4) return;
  rmx_logp_lines = v->log_lines;
  rmx_logp_at = now;
  const unsigned inset = bp_top_inset(d), adv = 6, pit = 12;
  unsigned cols = d->width / adv;
  if (cols > BP_COLS - 1) cols = BP_COLS - 1;
  unsigned rows = d->height > inset ? (d->height - inset) / pit : 0;
  unsigned have = v->log_lines < BP_LOGS ? v->log_lines : (unsigned)BP_LOGS;
  if (rows > have) rows = have;
  if (!rows || !cols) return;
  if (rmx_logp_rows != rows || rmx_logp_cols != cols) {
    // First paint (or a geometry change): wipe the band once, so no status page row stays
    // above the log. Later paints overwrite every cell with its own background.
    for (unsigned y = 0; y < rows * pit; ++y) {
      if (__atomic_load_n(&d->yield_requested, __ATOMIC_ACQUIRE)) return;
      for (unsigned x = 0; x < cols * adv; ++x)
        *(volatile uint32_t *)(d->frame + (uintptr_t)(inset + y) * d->stride + (uintptr_t)x * 4) = 0u;
    }
    rmx_logp_rows = rows; rmx_logp_cols = cols;
  }
  // The ring wraps at BP_LOGS; log_row is the newest line, so the window ends there.
  unsigned first = (v->log_row + BP_LOGS - (rows - 1)) % BP_LOGS;
  for (unsigned r = 0; r < rows; ++r) {
    if (__atomic_load_n(&d->yield_requested, __ATOMIC_ACQUIRE)) return;
    const char *text = v->logs[(first + r) % BP_LOGS];
    for (unsigned x = 0; x < cols; ++x) {
      unsigned c = (unsigned char)text[x];
      if (c < 32 || c > 126) c = ' ';
      uint64_t glyph = font[c - 32];
      for (unsigned y = 0; y < pit; ++y) {
        // Font.h stores the first six rows in the high word.
        unsigned bits = y < 6 ? (unsigned)(glyph >> (32 + y * 5)) :
                        y < 12 ? (unsigned)(glyph >> ((y - 6) * 5)) : 0;
        uintptr_t at = d->frame + (uintptr_t)(inset + r * pit + y) * d->stride +
                       (uintptr_t)x * adv * 4;
        for (unsigned dx = 0; dx < adv; ++dx)
          *(volatile uint32_t *)(at + dx * 4) =
            dx < 5 && ((bits >> dx) & 1) ? 0xffffffffu : 0u;
      }
    }
  }
}
'''

HOOK = r'''  // m140: 12 s is late enough that the ring has the console in it. From here the panel is
  // not a status page any more, it is the console.
  if (now >= 12 && visible->log_lines >= 24) {
    bp_rawlog_page(visible, now);
    __asm__ volatile("dsb sy" ::: "memory");
    last_draw = now;
    return;
  }
'''


def main():
    src = io.open(PATH, encoding="utf-8").read()
    if "bp_rawlog_page" in src:
        print("m140: already applied")
        return 0
    i = src.find(DRAW)
    if i < 0:
        print("m140: FAIL, the draw() anchor is not in the file")
        return 1
    j = src.find(VISIBLE, i)
    if j < 0:
        print("m140: FAIL, the visible anchor is not in the file")
        return 1
    j_end = j + len(VISIBLE)
    out = src[:i] + FUNC + src[i:j_end] + "\n" + HOOK + src[j_end:]
    io.open(PATH, "w", encoding="utf-8", newline="\n").write(out)
    print("m140: function before draw()@%d, hook after visible@%d" % (i, j))
    check = io.open(PATH, encoding="utf-8").read()
    if check.count("bp_rawlog_page") != 2:
        print("m140: FAIL, bp_rawlog_page appears %d times" % check.count("bp_rawlog_page"))
        return 1
    if "if (now >= 12 && visible->log_lines >= 24)" not in check:
        print("m140: FAIL, the hook is missing")
        return 1
    print("m140: verified, file is now %d bytes" % len(check))
    return 0


sys.exit(main())
