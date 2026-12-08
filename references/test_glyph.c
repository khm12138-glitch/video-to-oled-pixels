#include <stdio.h>
#include <string.h>
#include "u8g2.h"

extern const uint8_t u8g2_font_wqy12_t_gb2312[];
extern const uint8_t *u8g2_font_get_glyph_data(u8g2_t *u8g2, uint16_t encoding);

int main(void) {
  u8g2_t u8g2;
  memset(&u8g2, 0, sizeof(u8g2));
  u8g2_SetFont(&u8g2, u8g2_font_wqy12_t_gb2312);
  /* 汽 U+6C7D, 车 U+8F66, 摇 U+6447 */
  uint16_t codes[] = {0x6309, 0x5F00, 0x59CB};
  const char *names[] = {"按", "开", "始"};
  int ok = 1;
  for (int i = 0; i < 3; i++) {
    const uint8_t *g = u8g2_font_get_glyph_data(&u8g2, codes[i]);
    printf("U+%04X %s: %s\n", codes[i], names[i], g ? "FOUND" : "MISSING");
    if (!g) ok = 0;
  }
  printf("all three glyphs present: %s\n", ok ? "YES" : "NO");
  return ok ? 0 : 1;
}

/* stubs: only needed for linking, not used by the glyph lookup path */
uint8_t u8g2_IsIntersection(u8g2_t *u8g2, u8g2_uint_t x0, u8g2_uint_t y0, u8g2_uint_t x1, u8g2_uint_t y1) {
  (void)u8g2; (void)x0; (void)y0; (void)x1; (void)y1;
  return 1;
}
void u8x8_utf8_init(u8x8_t *u8x8) { (void)u8x8; }
uint16_t u8x8_ascii_next(u8x8_t *u8x8, uint8_t b) { (void)u8x8; (void)b; return 0; }
uint16_t u8x8_utf8_next(u8x8_t *u8x8, uint8_t b) { (void)u8x8; (void)b; return 0; }
uint8_t u8g2_GetKerning(u8g2_t *u8g2, u8g2_kerning_t *kerning, uint16_t e1, uint16_t e2) { (void)u8g2; (void)kerning; (void)e1; (void)e2; return 0; }
uint8_t u8g2_GetKerningByTable(u8g2_t *u8g2, const uint16_t *kt, uint16_t e1, uint16_t e2) { (void)u8g2; (void)kt; (void)e1; (void)e2; return 0; }
uint8_t u8x8_GetUTF8Len(u8x8_t *u8x8, const char *s) { (void)u8x8; (void)s; return 0; }
