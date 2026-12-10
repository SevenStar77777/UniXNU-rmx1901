#!/usr/bin/env python3
"""m142: full-ring log page, with a filtered mode that drops the noise.

m140/m141 already paint the ring itself; the problem is that 184 lines of AppleAPFSContainer
probing bury the few lines that matter. Mode 4 keeps only lines that carry a signal
(9002bbcf, mounting, mount_named, cannot, fail, error, deny, abort, panic, timeout, ret=79)
and paints them at 10x24, with a header counting matched/total so the ratio is visible at a
glance and the header itself doubles as the sign of life.

  1  all 184 lines, 5x12, 6px advance  (119 cols x 186 rows)
  3  all 184 lines, 10x12, 11px advance (98 cols x 186 rows), default
  2  last 93 lines, 10x24, 11px advance (98 cols x 93 rows), largest glyphs
  4  filtered lines only, 10x24 (98 cols x 93 rows), header "F matched/total t=NNs"
"""

import io
import sys

PATH = "package/BootProgress.c"
DRAW = "static void draw(unsigned now) {"
VISIBLE = "const struct bp_core *visible=started ? &render_snapshot : &state;"
OVERLAY = "static void ext_overlay_locked(void) {"
TICKCALL = "  bp_rawlog_tick();"

FUNC = r'''// m141/m142: the ring already holds the whole console; the panel showed 7 lines of it and turned
// the page every 6 s, which is 27 photographs for 184 lines. This paints the ring itself. Cell
// size comes from rmx1901-logpage: 1 = 5x12 (119 cols x 186 rows); 3 = 10x12, 98 cols x 186 rows
// (default, all 184 lines, twice as wide); 2 = 10x24, 98 cols x 93 rows (last 93 lines only);
// 4 = filter, 10x24, only lines that carry a signal, with a header of matched/total and seconds.
// The frame is 1080x2340, so 184 lines fit at 12px pitch; only a 24px pitch has to drop lines.
static unsigned rmx_logp_lines, rmx_logp_at, rmx_logp_mode;
static unsigned char rmx_logp_sel[BP_LOGS];
static unsigned rmx_logp_sel_n;
static unsigned rmx_logp_mode_get(void) {
  if (!rmx_logp_mode) {
    unsigned v = 3;
    PE_parse_boot_argn("rmx1901-logpage", &v, sizeof(v));
    if (!v || v > 4) v = 3;
    rmx_logp_mode = v;
  }
  return rmx_logp_mode;
}
static unsigned char rmx_logp_low(unsigned char c) {
  return (c >= 'A' && c <= 'Z') ? (unsigned char)(c + 32) : c;
}
// "9002bbcf|mounting|mount_named|cannot|fail|error|deny|abort|panic|timeout|ret=79|79 "
static const char rmx_logp_keys[] =
  "9002bbcf|mounting|mount_named|cannot|fail|error|deny|abort|panic|timeout|ret=79|79 ";
static int rmx_logp_hit(const char *s) {
  const char *k = rmx_logp_keys;
  while (*k) {
    const char *e = k;
    while (*e && *e != '|') ++e;
    unsigned n = (unsigned)(e - k);
    for (const char *p = s; *p; ++p) {
      unsigned i = 0;
      while (i < n && p[i] && rmx_logp_low((unsigned char)p[i]) == rmx_logp_low((unsigned char)k[i]))
        ++i;
      if (i == n) return 1;
    }
    k = *e ? e + 1 : e;
  }
  return 0;
}
static unsigned rmx_logp_udec(char *o, unsigned v) {
  char t[12];
  unsigned n = 0;
  if (!v) { o[0] = '0'; return 1; }
  while (v) { t[n++] = (char)('0' + (v % 10)); v /= 10; }
  for (unsigned i = 0; i < n; ++i) o[i] = t[n - 1 - i];
  return n;
}
// One glyph cell at (col, row) inside the grid that starts at -top-.
static void rmx_logp_cell(struct bp_display *d, unsigned top, unsigned adv, unsigned pit,
                          unsigned sx, unsigned sy, unsigned col, unsigned row, unsigned char c) {
  if (c < 32 || c > 126) c = ' ';
  uint64_t glyph = font[c - 32];
  for (unsigned gy = 0; gy < 12; ++gy) {
    // Font.h stores the first six rows in the high word.
    unsigned bits = gy < 6 ? (unsigned)(glyph >> (32 + gy * 5)) : (unsigned)(glyph >> ((gy - 6) * 5));
    for (unsigned dy = 0; dy < sy; ++dy) {
      uintptr_t at = d->frame + (uintptr_t)(top + row * pit + gy * sy + dy) * d->stride +
                     (uintptr_t)col * adv * 4;
      for (unsigned dx = 0; dx < 5; ++dx)
        for (unsigned sxx = 0; sxx < sx; ++sxx)
          *(volatile uint32_t *)(at + (uintptr_t)(dx * sx + sxx) * 4) =
            ((bits >> dx) & 1) ? 0xffffffffu : 0u;
      if (adv > 10)
        *(volatile uint32_t *)(at + 10 * 4) = 0u;   // the one-pixel gutter, kept black
    }
  }
}
static void rmx_logp_str(struct bp_display *d, unsigned top, unsigned adv, unsigned pit,
                         unsigned sx, unsigned sy, unsigned col, unsigned row,
                         const char *s, unsigned cols) {
  for (unsigned i = 0; s[i] && col + i < cols; ++i)
    rmx_logp_cell(d, top, adv, pit, sx, sy, col + i, row, (unsigned char)s[i]);
}
// Wipe the whole grid, so a repaint that has fewer lines than the last one leaves nothing behind.
static void rmx_logp_clear(struct bp_display *d, unsigned top, unsigned pit, unsigned rows) {
  unsigned y1 = top + rows * pit;
  if (y1 > d->height) y1 = d->height;
  for (unsigned y = top; y < y1; ++y) {
    if (__atomic_load_n(&d->yield_requested, __ATOMIC_ACQUIRE)) return;
    volatile uint32_t *p = (volatile uint32_t *)(d->frame + (uintptr_t)y * d->stride);
    for (unsigned x = 0; x < d->width; ++x) p[x] = 0;
  }
}
static void bp_rawlog_paint(const struct bp_core *v, unsigned now) {
  struct bp_display *d = &display;
  if (!d->bound || !d->frame) return;
  if (__atomic_load_n(&d->yield_requested, __ATOMIC_ACQUIRE)) return;
  if (v->log_lines == rmx_logp_lines && now >= rmx_logp_at && now - rmx_logp_at < 1) return;
  rmx_logp_lines = v->log_lines;
  rmx_logp_at = now;
  unsigned mode = rmx_logp_mode_get();
  unsigned adv = mode == 1 ? 6 : 11, pit = (mode == 2 || mode == 4) ? 24 : 12;
  unsigned sx = mode == 1 ? 1 : 2, sy = (mode == 2 || mode == 4) ? 2 : 1;
  unsigned inset = d->height / 24;   // the panel's own top inset
  unsigned cols = d->width / adv;
  if (cols > BP_COLS - 1) cols = BP_COLS - 1;
  unsigned rows = d->height > inset ? (d->height - inset) / pit : 0;
  unsigned have = v->log_lines < BP_LOGS ? v->log_lines : (unsigned)BP_LOGS;
  if (!rows || !cols || !have) return;
  if (mode == 4) {
    // Walk the ring oldest to newest once, keep the indices of the lines that carry a signal,
    // then paint the newest ones that fit under the header row.
    unsigned begin = (v->log_row + BP_LOGS - (have - 1)) % BP_LOGS;
    unsigned n = 0;
    for (unsigned r = 0; r < have; ++r) {
      unsigned idx = (begin + r) % BP_LOGS;
      if (rmx_logp_hit(v->logs[idx]) && n < BP_LOGS) rmx_logp_sel[n++] = (unsigned char)idx;
    }
    rmx_logp_sel_n = n;
    // Two matches on a 97-row page would leave 95 stale rows from the status screen: clear first.
    rmx_logp_clear(d, inset, pit, rows);
    char head[48];
    unsigned h = 0;
    head[h++] = 'F'; head[h++] = ' ';
    h += rmx_logp_udec(head + h, n);
    head[h++] = '/';
    h += rmx_logp_udec(head + h, have);
    head[h++] = ' '; head[h++] = 't'; head[h++] = '=';
    h += rmx_logp_udec(head + h, now);
    head[h++] = 's';
    head[h] = 0;
    rmx_logp_str(d, inset, adv, pit, sx, sy, 0, 0, head, cols);
    unsigned body = rows > 1 ? rows - 1 : 0;
    unsigned show = n < body ? n : body;
    for (unsigned r = 0; r < show; ++r) {
      if (__atomic_load_n(&d->yield_requested, __ATOMIC_ACQUIRE)) return;
      const char *text = v->logs[rmx_logp_sel[n - show + r]];
      for (unsigned x = 0; x < cols && text[x]; ++x)
        rmx_logp_cell(d, inset, adv, pit, sx, sy, x, r + 1, (unsigned char)text[x]);
    }
    unsigned bright = now & 1;
    for (unsigned y = 0; y < 6; ++y)
      for (unsigned x = 0; x < 6; ++x)
        *(volatile uint32_t *)(d->frame + (uintptr_t)(inset + 2 + y) * d->stride +
                               (uintptr_t)(d->width - 12 + x) * 4) =
          bright ? 0xffffffffu : 0xff202020u;
    return;
  }
  if (rows > have) rows = have;
  // The ring wraps at BP_LOGS and log_row is the newest line, so the window ends there; what does
  // not fit (mode 2 only) is the oldest end of the console.
  unsigned first = (v->log_row + BP_LOGS - (rows - 1)) % BP_LOGS;
  for (unsigned r = 0; r < rows; ++r) {
    if (__atomic_load_n(&d->yield_requested, __ATOMIC_ACQUIRE)) return;
    const char *text = v->logs[(first + r) % BP_LOGS];
    for (unsigned x = 0; x < cols; ++x)
      rmx_logp_cell(d, inset, adv, pit, sx, sy, x, r, (unsigned char)text[x]);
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
        print("m142: already applied")
        return 0
    i = src.find(DRAW)
    if i < 0:
        print("m142: FAIL, the draw() anchor is not in the file")
        return 1
    j = src.find(VISIBLE, i)
    if j < 0:
        print("m142: FAIL, the visible anchor is not in the file")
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
    print("m142: function before draw()@%d, hook after visible@%d, tick=%s" % (i, j, tick))
    check = io.open(PATH, encoding="utf-8").read()
    if check.count("bp_rawlog_paint") != 3:
        print("m142: FAIL, bp_rawlog_paint appears %d times" % check.count("bp_rawlog_paint"))
        return 1
    if "if (now >= 12 && visible->log_lines >= 24)" not in check:
        print("m142: FAIL, the hook is missing")
        return 1
    if "rmx_logp_sel" not in check or "rmx_logp_hit" not in check or "rmx_logp_clear" not in check:
        print("m142: FAIL, the filter symbols are missing")
        return 1
    print("m142: verified, file is now %d bytes" % len(check))
    return 0


sys.exit(main())
