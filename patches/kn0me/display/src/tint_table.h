/* Built by tools/dev/make_freq_colors.py from freq_palette (freq/digits.c): the ICOM meters past S9 follow
 * the VFO's digit colour.  Per entry: figures, lit, unlit. */
#define TINT_OF(s) ((s) == 30 ? 9 : (s) == 31 ? 12 : (s) == 20 ? 15 : (s) < 20 ? (s) % 10 : 10 + ((s) - 20) % 5)      /* freq.h COLOR_OF, but PLASMA a row of its own */
static const u16 TINT[16][3] = {
    {0x633F, 0x7D5F, 0x1906},     /* blue */
    {0x6D5F, 0x95FF, 0x1926},     /* white: ice blue */
    {0xFC00, 0xFD08, 0x3101},     /* orange */
    {0x05F6, 0x4679, 0x0945},     /* teal */
    {0x9D98, 0xB63A, 0x2125},     /* grey */
    {0xFEE0, 0xFF28, 0x3161},     /* yellow */
    {0x06A8, 0x470E, 0x0962},     /* green */
    {0x05FF, 0x467F, 0x0946},     /* sky */
    {0xAAFF, 0xC43F, 0x20C6},     /* violet */
    {0xD809, 0xE20E, 0x2863},     /* ruby */
    {0xFF05, 0xFF4B, 0x3162},     /* SUNSET: its top, yellow */
    {0xFBEC, 0xFCF1, 0x3103},     /* EMBER, CANDY */
    {0xAFE5, 0xC7EB, 0x2182},     /* lime, AURORA */
    {0x8C72, 0xAD55, 0x2104},     /* dark, CHROME */
    {0x07FF, 0x47FF, 0x0986},     /* cyan, NEON */
    {0xF9FD, 0xFB7E, 0x30A6},     /* PLASMA: its top, magenta */
};
