/* Built by tools/dev/make_look_pages.py: do not edit. */
#define LP_W 0x14D1      /* touch codes: + the place on CUSTOMIZE, + 32 the looks, + 42 CUSTOMIZE itself */
#define LP_LOOKS 10
#define LP_GROUNDS 12
#define LP_ACCENTS 10
#define LP_PLACES 32
#define LP_CELL0 22      /* CUSTOMIZE: the first cell, DEFAULT; then BACK */
#define LP_DEF 30
static const char LN_LOOK[][12] LDATA = {"CLASSIC","PHOSPHOR","ABYSS","HORNET","DARKROOM","NIXIE","CERAMIC","TUNDRA","TELETYPE","BLISS"};
static const char LN_GROUND[][12] LDATA = {"BLACKOUT","MIDNIGHT","LAKE","GUNMETAL","TARMAC","TUNDRA","OVERCAST","TINT","CERAMIC","GREYLINE","TELETYPE","BLISS"};
static const char LN_CELL[][12] LDATA = {"FREQ","TEXT","SCOPE","AUDIO","GRID","METERS","RING VFO","RING MEMORY"};
static const char LN_RING[][12] LDATA = {"BLUE","GREEN","WHITE","NONE","RED","CYAN","YELLOW","MAGENTA","SKY","MINT","PINK","LAVENDER","PEARL","WARM","ICE"};
static const char LN_METER[][12] LDATA = {"NEEDLE","LED","ARC","DIGITS"};
static const u16 LP_RING[] LDATA = {0x3ADF,0x2EE7,0xF79E,0x0000,0xF943,0x06FC,0xFF00,0xF95B,0x555F,0x5FB5,0xFBD6,0xB4BF,0xFF3D,0xFDED,0xBF3F};      /* 3 NONE: an empty ring */
static const u16 LP_SWATCH[] LDATA = {0xFC00,0xF985,0xFEA0,0x97E5,0x1EEB,0x05F5,0x05FF,0x5B3F,0xB2DF,0xF7BE};
static const u8 LP_ACC[][2][4] LDATA = {{{2,0,4,8},{8,11,5,5}},{{30,10,16,6},{30,7,4,4}},{{5,3,12,9},{1,12,6,6}},{{31,12,14,10},{31,4,7,7}},{{6,4,14,11},{5,3,8,8}},{{3,1,10,12},{4,2,9,9}},{{7,5,9,1},{0,8,0,0}},{{0,8,17,2},{3,1,1,1}},{{8,6,8,3},{6,6,3,3}},{{1,9,3,17},{1,14,11,11}}};      /* F, T, D, A: dark ground, light ground */
