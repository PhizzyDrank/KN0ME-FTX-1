/* The payload: V5's hole, plus two more erased spans of SQ9PD V5 for read-only data (the redesign):
 *   MORE1 0x2CB6A0-0x2CF800, inside V5's tail but erased (its last word, 0x2CFFFC, is read by V5: left alone); freq/scope.c has the rest;
 *         bands.c's .text1 too;
 *   MORE2 0x2AF300-0x2B1000, between the D-COLOR tables (tools/dev/make_freq_colors.py stops at 0x2AF300) and the
 *   caption row's extra letters (060); of .rodata2 only bands.c's letters, the rest is in the hole; also custom.c's seldom-run code (.text2).
 * Stock V5 neither references nor writes either span (checked in the emulator, boot to menus, TX and idle).
 * tools/redesign.py writes .more1 and .more2 as runs of their own; build_display_payload.py writes .payload and .spots. */
/* Reached only from words and calls tools/redesign.py writes into Yaesu's code: kept past --gc-sections. */
EXTERN(chaotic_frame_check)
EXTERN(chaotic_wf_line chaotic_wf_block chaotic_wf_speed chaotic_speed_cap chaotic_speed_name chaotic_speed_keys)      /* speed.c */
EXTERN(chaotic_sd_busy chaotic_sd_answer chaotic_sd_in chaotic_sd_out)      /* sd.c */
EXTERN(chaotic_dial chaotic_tag_who chaotic_tag_what chaotic_dial_sprite chaotic_filt_tab)      /* neutral look */
EXTERN(chaotic_rd_att_wipe chaotic_key_text chaotic_frame_hook chaotic_func_list chaotic_banner chaotic_home_paint chaotic_func_clear chaotic_vfo_paint chaotic_boxes_all chaotic_box_one chaotic_filt_shape chaotic_shift_sq chaotic_rd_att_bg chaotic_rd_att_none chaotic_rd_mode_box chaotic_rd_mode_clear chaotic_rd_mode_text
       chaotic_rd_filt_fill chaotic_rd_filt_frame chaotic_rd_mode_keys chaotic_rd_func_page chaotic_rd_func_value
       chaotic_rd_menu_text chaotic_rd_status_clear chaotic_rd_status_sprite chaotic_rd_m_row chaotic_rd_m_sel
       chaotic_rd_m_edit chaotic_rd_m_none chaotic_rd_m_cat chaotic_rd_m_frame chaotic_rd_kb_face chaotic_rd_m_key chaotic_rd_m_track
       chaotic_rd_m_thumb chaotic_rd_menu_touch chaotic_rd_m_open chaotic_rd_ground_hook chaotic_rd_m_rule chaotic_rd_m_arrow chaotic_rd_m_scroll
       chaotic_rd_m_scroll_arrow chaotic_rd_m_backsel chaotic_rd_m_ver chaotic_rd_row_touch chaotic_rd_arrow_touch chaotic_grid_paint
       chaotic_page_label chaotic_lock_turn chaotic_lock_event chaotic_lock_press chaotic_rd_func_name chaotic_banner_value chaotic_boot_call chaotic_saver chaotic_pmg_labels chaotic_pmg_bars chaotic_pmg_freq_clear)
MEMORY { TAIL (rwx) : ORIGIN = 0x6069DB10, LENGTH = 0x606ADE00 - 0x6069DB10
         SPOTS (r) : ORIGIN = 0x606B2000, LENGTH = 0x606B306C - 0x606B2000   /* and a few small tables; above: HOME's and MT's panels (redesign_finish.py) */
         RAM2 (rw) : ORIGIN = 0x606D0000, LENGTH = 0x9800          /* behind the image, under the boot and interrupt stacks (they start at 0x606DBD80) */
         MORE1 (r) : ORIGIN = 0x606CB6A0, LENGTH = 0x606CF800 - 0x606CB6A0
         MORE3 (rx) : ORIGIN = 0x604D2BB0, LENGTH = 0x604D8DF0 - 0x604D2BB0      /* where Yaesu's logo was (splash.c) */
         MORE4 (rx) : ORIGIN = 0x606C9370, LENGTH = 0x606C99F8 - 0x606C9370      /* blank between two of SQ9PD's functions */
         MORE5 (rwx) : ORIGIN = 0x6052C658, LENGTH = 0x6052F148 - 0x6052C658      /* the pixels of FUNC's old PAGE tile (redesign_finish.py, SAME: its record shows the pop-ups' key); info.c */
         LIGHT (rwx) : ORIGIN = 0x605F46E0, LENGTH = 0x606106A0 - 0x605F46E0      /* the pixels of Yaesu's D-COLOR tiles, above freq.ld's (light.c) */
         MORE2 (r) : ORIGIN = 0x606AF300, LENGTH = 0x606B1000 - 0x606AF300 }
SECTIONS
{
  .light : { KEEP(*(.light.api)) *(.light.text*) *func_list.o(.text .text.*) *rd_setup.o(.text .text.*) *(.light.rodata*) *(.light.data*) } > LIGHT
  .more1 : { *icom_meters.o(.rodata*) *fm_boxes.o(.rodata*) *func_list.o(.rodata*) *rd_setup.o(.rodata*) *rd_grid.o(.rodata*) *topbar.o(.rodata*) *(.text1*) *(.rodata1*) } > MORE1
  .more2 : { *rd_filter.o(.rodata*) *bands.o(.rodata2*) *(.text2*) } > MORE2
  .more5 : { *(.text5*) *(.rodata5*) *(.data5*) } > MORE5
  .more3 : { *splash.o(.text* .rodata*) *pmg.o(.text* .rodata*) *(.text3*) *(.rodata3*) } > MORE3
  .more4 : { *(.text4*) } > MORE4
  .payload : {
    KEEP(*hook.o(.text.hook)) KEEP(*(.text.hook)) KEEP(*fast.o(.text*))
    *(.text*) *(.rodata .rodata.*) *(.rodata2*)
    . = ALIGN(4);
    chaotic_data_start = .;     /* from here on our variables */
    *(.data*)
    *(.bss*) *(COMMON)          /* zeros stored in the image: nothing zeroes this region */
    . = ALIGN(4);
  } > TAIL
  .ram (NOLOAD) : { *(.ram*) } > RAM2          /* work room, not in the image and never cleared: written before it is read (stock.h, WORKROOM) */
  .spots : { KEEP(*(.spots*)) *rd_mode.o(.rodata*) } > SPOTS
  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment) *(.ARM.attributes) }
}
