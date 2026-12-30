/* .shared first, at 0x606ADE00: read by the meter payload (bands.c).
 * the top of SQ9PD V5's erased hole; the meter payload ends below it */
MEMORY { hole (rwx) : ORIGIN = 0x606ADE00, LENGTH = 0x2B435C - 0x2ADE00
         more (rwx) : ORIGIN = 0x606CF800, LENGTH = 0x7F8       /* the end of V5's erased tail, above the meter payload's .more1: scope.c
          * above the meter payload's .more2, below M-ALL's lamp picture: af.c and most of dialog.c */
         af (rwx) : ORIGIN = 0x606B1000, LENGTH = 0x688
         tiles (rwx) : ORIGIN = 0x605F1E34, LENGTH = 0x28A0 }     /* not erased: the pixels of Yaesu's D-COLOR tile BLUE, shown by nobody */
SECTIONS {
    .tiles : { KEEP(*(.tiles.api)) *(.tiles) . = ALIGN(4); *(.tiles.text) . = ALIGN(4); tiles_ram = .; *(.tiles.ram) } > tiles
    .af : { *(.af) . = ALIGN(4); *(.af.data) } > af
    .more : { *(.more) *(.more.data) } > more
    .payload : { *(.shared) . = ALIGN(4); *(.text.hook) *(.text*) *(.rodata*) . = ALIGN(4); *(.data*) *(.bss*) *(COMMON) . = ALIGN(4); } > hole
    /DISCARD/ : { *(.ARM.attributes) *(.comment) *(.ARM.exidx*) }
}
