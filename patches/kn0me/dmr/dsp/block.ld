/* The second hook calls from 0x223EA0 and call8 reaches 512 KB, so the entry points must be at 0x1A3EA4 or higher. */
MEMORY { ram (rwx) : ORIGIN = 0x1A8000, LENGTH = 0x10000 }
SECTIONS {
  .text : { *(.entry.literal .entry) *(.literal .literal.* .text .text.*) *(.rodata .rodata.*) } > ram
  .far MAX(., 0x1ADC40) : { *(.far.literal .far) } > ram           /* called from 0x22DAF9-0x22DC3F: at 0x1ADC40 or higher (af.c) */
  .data : { *(.data .data.*) . = ALIGN(4); } > ram
  .bss (NOLOAD) : { . = ALIGN(4); block_bss = .; *(.bss .bss.* COMMON) . = ALIGN(4); block_bss_end = .; } > ram
  /DISCARD/ : { *(.comment) *(.xtensa.info) *(.xt.*) *(.eh_frame) }
}
