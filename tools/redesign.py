"""The UI redesign's patches outside our C payload: stock calls and pointers sent to our code,
stock immediates and data changed, and Yaesu's pictures restyled in place.  Used by tools/build_display_payload.py
(they need the payload's symbols, so they go into 020_icom_meters.json) and by tools/dev/make_dither.py (the pictures
restyled here are left out of the dither patch, 050: patch files may not overlap)."""
import struct
import redesign_finish as finish

BASE = 0x60400000
H = bytes.fromhex

# image offset: (the 8 stock bytes there, our veneer) -> ldr pc,[pc,#-4]; .word veneer
HOOKS = {
    0x1464C: ('f0472de900a0a0e1', 'chaotic_link_send'),           # the line to MAIN, one task at a time: send, an ACK, the knob's (link.c)
    0x1539C: ('70402de9e4461fe5', 'chaotic_link_acked'),
    0x14D30: ('f0472de90050a0e1', 'chaotic_link_knob'),
    0x4372C: ('1500d6e5000050e3', 'chaotic_loop_hook'),   # main loop: not before the copy after the last flip has ended (hook_flip.S)
    0x641D4: ('0030a0e110001fe5', 'chaotic_copy_hook'),   # that copy: not before the one before it has ended
    0x2406C: ('184500e304408de0', 'chaotic_text_top_hook'),   # text: the string's top, one for all readings of a readout (hook_text.S)
    0x3FF40: ('040055e307005513', 'chaotic_tags_hook'),   # header tags (NB, DNR, ring, tone, +-): not Yaesu's in single, our lamps (bands.c)
    0x400B4: ('08009de5a400d0e5', 'chaotic_num_hook'),    # ... the new frame's address, kept for the exit (mem_row.c)
    0x403DC: ('5cd08de2f08fbde8', 'chaotic_hdr_end_hook'), # header tag routine's exit: our lamps back where Yaesu's memory clears cut them
    0x3E608: ('64d08de2f08fbde8', 'chaotic_row_close_hook'), # soft keys: painted out of sight, shown in one piece (soft_row.c)
    0x2C3A74: ('f04f2de91cb08de2', 'chaotic_grid_over_hook'), # SQ9PD's grid over the trace in EXPAND: not with our grids (hook_grid.S)
    # Yaesu's busiest painters, the same pixels with less work (fast.c)
    0xC88EC: ('321ea0e300a0a0e3', 'chaotic_flat_hook'),    # flat scope's trace: its two nested loops
    0xC5E08: ('ff4f2de9325ea0e3', 'chaotic_trace3d'),      # 3D scope's trace
    0x23D64: ('ff5f2de90060a0e1', 'chaotic_text_in_hook'),   # text, raw block: the light sets' colours (light.c)
    0x629B4: ('f0472de90350a0e1', 'chaotic_runs_hook'),      # his third sprite painter (runs, no zero test): the 3D scope's cage (light.c)
    0x6247C: ('f0472de90360a0e1', 'chaotic_block_hook'),
    0x62818: ('f05f2de90360a0e1', 'chaotic_sprite'),       # sprite
    0x24868: ('f05f2de90360a0e1', 'chaotic_sprite_under'), # ... only where black
    0xC8A00: ('010052e1047048c0', 'chaotic_af_row_hook'),  # AF-FFT (MULTI): its loop along a row
    0xC83B0: ('00a0a0e3010058e3', 'chaotic_osc_hook'),     # oscilloscope (MULTI)
    0x247EC: ('0da0a0e1082084e0', 'chaotic_filter_hook'),  # the filter's live spectrum
    0x625A0: ('f8402de90350a0e1', 'chaotic_fill'),         # rectangle fill
    0x614BC: ('0010a0e198009fe5', 'chaotic_wf_line'),      # the waterfall's next line: three or four a turn with FAST3, FAST4 (speed.c)
    0x3EBE8: ('f04f2de90050a0e1', 'chaotic_clar_hook'),   # CLAR's painter: not in single (the row above the scope says it), stacked's after our boxes made room
    0x25234: ('2600dde51370a0e3', 'chaotic_cap_hook'),    # caption row's PROC, KEYER, MONI, BK-IN: our lamps, packed
}
# image offset: (stock bl, symbol) -> blx symbol (our C is Thumb)
CALLS = {
    0x6821C: ('e7ffffeb', 'chaotic_sd_busy'),  # the SD card's waits let the other tasks run, and end (sd.c)
    0x683B8: ('80ffffeb', 'chaotic_sd_answer'),
    0x680F8: ('74ffffeb', 'chaotic_sd_in'),
    0x68198: ('69ffffeb', 'chaotic_sd_out'),
    0xC84E0: ('000058e3', 'chaotic_front3d'),   # ... its nearest trace, from his pictures: the style's colours (hook_light.S)
    # the filter curve's level lines (0x63860, white where nothing is): the outline's colour in a light style (light.c)
    0x256B0: ('6af800eb', 'chaotic_filt_line'),
    0x2578C: ('33f800eb', 'chaotic_filt_line'),
    0x257C4: ('25f800eb', 'chaotic_filt_line'),
    0xC93E0: ('78ffffeb', 'chaotic_frame_check'),      # a frame from MAIN is checked: PMG's readings are taken here, none is missed (custom.c)
    0x3C9B4: ('151f00eb', 'chaotic_wf_speed'),        # SPEED changed (speed.c)
    0x4500C: ('e07000eb', 'chaotic_wf_block'),        # ... a spectrum has come
    0x4510C: ('4478ffeb', 'chaotic_af_end'),          # the audio frame is whole, one buffer: its picture, not the one before (af_live.c)
    0x45144: ('3678ffeb', 'chaotic_af_end'),          # ... the other
    0x15724: ('679301eb', 'chaotic_link_init'),  # the line to MAIN: our lock made beside his (link.c)
    0xC99DC: ('5e0000eb', 'chaotic_rx_refuse'),          # ... a frame refused: too long, more than there is, its sum wrong
    0xC9AC4: ('240000eb', 'chaotic_rx_refuse'),
    0xC9CA4: ('acffffeb', 'chaotic_rx_refuse'),
    0x42390: ('5fee01fa', 'chaotic_layer_clear'),     # the menu layer cleared whole: its copy is due (hook_layer.S)
    0x42760: ('6bed01fa', 'chaotic_layer_clear'),
    0x428A4: ('a3d7ffeb', 'chaotic_func_list'),       # FUNC's grid -> the grouped list (func_list.c); Yaesu's grid when the list does not fit
    0x4279C: ('d4e7ffeb', 'chaotic_home_paint'),      # ... Yaesu's home painter for 0x20/0x37/0x39 frames: not while the list covers the screen
    0x4260C: ('bc7f00eb', 'chaotic_func_clear'),      # ... Yaesu's clear of his FUNC area when it closes (y 146 on): from the top bar, after the list
    0x4263C: ('66110aeb', 'chaotic_vfo_paint'),       # ... SQ9PD's VFO painter (0x2C6BDC), every frame but 0x3A: not under the list (the dial, MOX ...)
    0x439E4: ('aa8bffeb', 'chaotic_boxes_all'),       # ... the filter boxes, every UI tick: not under it
    0x4398C: ('f78affeb', 'chaotic_box_one'),         # ... one of them
    0x270EC: ('def8ffeb', 'chaotic_filt_shape'),      # ... a filter's shape
    0x41320: ('e0f4ffeb', 'chaotic_shift_sq'),        # ... the repeater-shift square (0x3E6A8), its six calls: nowhere, the sign is in the header (mem_row.c)
    0x41420: ('a0f4ffeb', 'chaotic_shift_sq'),
    0x414C0: ('78f4ffeb', 'chaotic_shift_sq'),
    0x414DC: ('71f4ffeb', 'chaotic_shift_sq'),
    0x415C0: ('38f4ffeb', 'chaotic_shift_sq'),
    0x41628: ('1ef4ffeb', 'chaotic_shift_sq'),
    0x3F994: ('da8a00eb', 'chaotic_name_clear'),      # the small name's clear: not in our headers, the name is in mem_row.c's row (strip.c)
    0x3FE2C: ('cc8fffeb', 'chaotic_num_text'),        # a memory channel's number, and its X: ours there too (mem_row.c)
    0x403D8: ('0e8900eb', 'chaotic_mem_x'),
    0x3F614: ('ba8b00eb', 'chaotic_pmg_freq_clear'),  # PMG page: the big frequency's clear ran into the cards
    0x41314: ('02fdffeb', 'chaotic_pmg_labels'),      # PMG page: Yaesu's labels -> five cards (pmg.c)
    0x438F8: ('7185ffeb', 'chaotic_pmg_bars'),        # ... his bars, every UI tick
    0x43AA8: ('0585ffeb', 'chaotic_pmg_bars'),
    0x3D6F4: ('f59400eb', 'chaotic_grid_v_hook'),     # flat scope's grid: a vertical (hook_grid.S, SCOPE GRID)
    0x3D74C: ('2b330aeb', 'chaotic_grid_h_hook'),     # ... a horizontal
    0x27464: ('558b0aeb', 'chaotic_green_line'),      # scope markers: the green RX line ends on the flat trace's bottom, split path (hook_marker.S)
    0x27554: ('198b0aeb', 'chaotic_green_line'),      # ... FIX path (and CENTER with a shift)
    0x3CB5C: ('689600eb', 'chaotic_canvas_clear'),    # MULTI's two headings: drawn out of sight first, on the style's page (hook_spots.S)
    0x3CDFC: ('c09500eb', 'chaotic_canvas_clear'),    # MULTI's two headings: drawn out of sight first, on the style's page (hook_spots.S)
    0x3DD24: ('3bfeffeb', 'chaotic_grid_paint'),      # ... the painter itself, in MULTI: its arguments kept, to paint it again (scope_grid.c)
    0x3DD9C: ('1dfeffeb', 'chaotic_grid_paint'),      # ... and in the other layouts, EXPAND too
    0x10AE4: ('32ffffeb', 'chaotic_lock_turn'),       # LOCK: the FUNC knob's turn (encoder 3's interrupt; hook_custom.S)
    0x3E014: ('5297ffeb', 'chaotic_rd_func_name'),    # status bar: the FUNC knob's function, or the padlock while locked (rd_status.c)
    0xC89D0: ('1b6afdeb', 'chaotic_af_fft_hook'),      # AF-FFT: its heights are made -> AF BARS (custom.c, hook_custom.S)
    0x247D4: ('a7faffeb', 'chaotic_af_filter_hook'),   # ... the filter's spectrum's: none where a digital call's panel is
    0x38928: ('0dadffeb', 'chaotic_rd_func_page'),    # FUNC: "PAGE n/3" -> PAGE and dots
    0x3968C: ('b4a9ffeb', 'chaotic_rd_func_value'),   # FUNC: a cell's value, none when unavailable
    # T-COLOR (custom.c): the calls that write in the value orange
    0x38BC4: ('66acffeb', 'chaotic_amber_text'),      # FUNC: BACK
    0x38D20: ('0facffeb', 'chaotic_amber_text'),      # ... FWD
    0x3E050: ('181a00eb', 'chaotic_row_open_hook'),   # soft keys: where they are painted (soft_row.c)
    0x3E488: ('9c7709eb', 'chaotic_page_label'),      # soft keys: names; PAGE's word is left out (custom.c)
    0x3E5F4: ('da95ffeb', 'chaotic_amber_text'),      # soft keys: values
    0x399E0: ('dfa8ffeb', 'chaotic_amber_text'),      # value banner: its title
    0x39B84: ('76a8ffeb', 'chaotic_amber_text'),
    0x2DBA0: ('6fd8ffeb', 'chaotic_amber_text'),      # SETUP
    0x2F80C: ('54d1ffeb', 'chaotic_amber_text'),
    0x2FDBC: ('e8cfffeb', 'chaotic_amber_text'),
    0x2FF14: ('92cfffeb', 'chaotic_amber_text'),
    0x42890: ('c6dbffeb', 'chaotic_banner'),          # value box: over FUNC's list the value changes in its row (func_list.c)
    0x397D0: ('3c41d9e5', 'chaotic_banner_id'),       # value banner: the CUSTOM page's functions (hook_custom.S)
    0x398E4: ('041190e7', 'chaotic_banner_name'),
    0x43090: ('f43cffeb', 'chaotic_boot_call'),      # power-up: the call sign and GLYPH in the logo's place (splash.c)
    0x24B18: ('3ef700eb', 'chaotic_saver'),          # ... and in the screen saver's
    0x39A9C: ('fda400eb', 'chaotic_banner_value'),     # ... its value: GLYPH's is drawn (custom.c)
    0x3EAD4: ('4f8f00eb', 'chaotic_value_sprite'),    # ATT row: values
    0x3EB0C: ('418f00eb', 'chaotic_value_sprite'),
    0x2DC64: ('3ed8ffeb', 'chaotic_rd_menu_text'),    # SETUP: every menu text; the title becomes a breadcrumb
    # SETUP's list painter (rd_setup.c): same places, new look
    0x30F2C: ('9bc500eb', 'chaotic_rd_m_cat'),        # category
    0x30F5C: ('8fc500eb', 'chaotic_rd_m_cat'),        # ... the lit one
    0x30AB4: ('b9c600eb', 'chaotic_rd_m_row'),        # row background
    0x2F0C8: ('34cd00eb', 'chaotic_rd_m_none'),       # value box fill
    0x2F0EC: ('c9cd00eb', 'chaotic_rd_m_none'),       # value box frame
    0x30BA0: ('78ca00eb', 'chaotic_rd_m_sel'),        # selected row's frame
    0x304E8: ('2cc800eb', 'chaotic_rd_m_edit'),       # edit box fill
    0x30954: ('02cdffeb', 'chaotic_rd_m_open'),       # "DONE" on a row's key -> ">"
    0x30508: ('c2c800eb', 'chaotic_rd_m_none'),       # edit box frame
    0x30D40: ('16c600eb', 'chaotic_rd_m_key'),        # BACK
    0x31060: ('ecc500eb', 'chaotic_rd_m_frame'),      # the category under the knob: Yaesu's orange frame picture
    0x30DE0: ('dfcbffeb', 'chaotic_rd_menu_text'),    # BACK's label
    0x30E14: ('99c900eb', 'chaotic_rd_m_none'),       # BACK's outline
    0x30C84: ('45c600eb', 'chaotic_rd_m_key'),        # scroll up button
    0x30C98: ('dec600eb', 'chaotic_rd_m_none'),       # ... its picture
    0x30CD0: ('32c600eb', 'chaotic_rd_m_key'),        # scroll down button
    0x30CE4: ('cbc600eb', 'chaotic_rd_m_none'),       # ... its picture
    0x3117C: ('c3ffffeb', 'chaotic_rd_ground_hook'),  # the page's ground (hook_setup.S)
    0x30828: ('5cc700eb', 'chaotic_rd_m_none'),       # a ">" row: its box
    0x3084C: ('f1c700eb', 'chaotic_rd_m_none'),       # ... the box's outline
    0x30B58: ('8aca00eb', 'chaotic_rd_m_sel'),        # ... chosen: Yaesu's orange frame round the box
    0x30BE4: ('acc700eb', 'chaotic_rd_m_rule'),       # divider after a row
    0x30528: ('bac800eb', 'chaotic_rd_m_arrow'),      # a row being changed: "<"
    0x30548: ('b2c800eb', 'chaotic_rd_m_arrow'),      # ... ">"
    0x30C5C: ('53ca00eb', 'chaotic_rd_m_scroll'),     # scroll bar
    0x30CB0: ('d8c600eb', 'chaotic_rd_m_scroll_arrow'),# scroll up's arrow
    0x30CFC: ('c5c600eb', 'chaotic_rd_m_scroll_arrow'),# scroll down's
    0x30E3C: ('d1c900eb', 'chaotic_rd_m_backsel'),    # the knob on BACK
    0x31088: ('c7c500eb', 'chaotic_rd_m_none'),       # a recolour of the category under the knob, pixel by pixel
    0x30028: ('5cc900eb', 'chaotic_rd_m_none'),       # VERSION: a line at the right edge
    0x3015C: ('0fc900eb', 'chaotic_rd_m_ver'),        # ... a row
    0x301DC: ('2eca00eb', 'chaotic_rd_m_none'),       # ... its divider
    0x30214: ('e1c800eb', 'chaotic_rd_m_key'),        # ... BACK
    0x30348: ('4ccc00eb', 'chaotic_rd_m_none'),       # ... its outline
    0x30370: ('84cc00eb', 'chaotic_rd_m_backsel'),    # ... the knob on it
    0xC6A08: ('d10300eb', 'chaotic_rd_row_touch'),    # SETUP's taps: the rows
    0xC6968: ('c20300eb', 'chaotic_rd_arrow_touch'),  # ... "<" of a row being changed
    0xC6988: ('ba0300eb', 'chaotic_rd_arrow_touch'),  # ... ">"
    0x30310: ('93ceffeb', 'chaotic_rd_menu_text'),    # ... its label
    0x40138: ('f18800eb', 'chaotic_rd_mode_clear'),   # mode box: its clear, up to the tag (rd_grid.c)
    0x40280: ('648900eb', 'chaotic_rd_mode_box'),
    0x403B8: ('518800eb', 'chaotic_rd_mode_clear'),
    0x4036C: ('7c8effeb', 'chaotic_rd_mode_text'),    # ... its text, centred in the tag
    0x29AF8: ('a8e200eb', 'chaotic_rd_kb_face'),       # keyboard: each key's face machined (rd_setup.c)
    0x2666C: ('cbef00eb', 'chaotic_rd_filt_fill'),    # filter window: one window 314-796 in the meter's colour
    0x266F0: ('48f000eb', 'chaotic_rd_filt_frame'),   # ... no outline: a rule between words and picture
    0x3E830: ('118f00eb', 'chaotic_rd_att_bg'),       # ATT row: background columns -> four keys (rd_grid.c)
    0x3E854: ('ef8f00eb', 'chaotic_rd_att_none'),     # ... its frame picture
    0x3EA24: ('948e00eb', 'chaotic_rd_att_wipe'),     # ... a cell wiped before its new words, a column at a time
    0x3E888: ('909000eb', 'chaotic_rd_att_none'),     # ... its dividers
    0x634A4: ('d444cde1', 'chaotic_frame_hook'),      # the frame round a menu's key: T-COLOR
    0x3A110: ('13a7ffeb', 'chaotic_key_text'),        # the pop-ups' key labels: the lit one's on T-COLOR's lamp
    0x3A594: ('f2a5ffeb', 'chaotic_key_text'),
    0x3A69C: ('b0a5ffeb', 'chaotic_key_text'),
    0x3A784: ('76a5ffeb', 'chaotic_key_text'),
    0x3A9A0: ('efa4ffeb', 'chaotic_key_text'),
    0x3BA58: ('c1a0ffeb', 'chaotic_key_text'),
    0x3BCC8: ('25a0ffeb', 'chaotic_key_text'),
    0x3BFA0: ('6f9fffeb', 'chaotic_key_text'),
    0x3C3C4: ('669effeb', 'chaotic_key_text'),
    0x3FB2C: ('398b00eb', 'chaotic_tag_who'),       # header: MAIN / SUB as keys, grey when not in focus (icom_meters.c)
    0x3FAC8: ('528b00eb', 'chaotic_tag_who'),       # ... VFO, TX, RX, memory tags: keys too, TX red on the air
    0x3FBC8: ('128b00eb', 'chaotic_tag_what'),      # ... RX, TXRX
    0x3ECDC: ('cd8e00eb', 'chaotic_value_sprite'),  # "CLAR RX" in T-COLOR
    0x61F84: ('230200eb', 'chaotic_dial'),          # the needle's S scale: past S9 in the VFO's digit colour (icom_meters.c)
    0x269A0: ('feee00eb', 'chaotic_filt_tab'),      # filter panel: a tab's ground
    0x635EC: ('ebfbffeb', 'chaotic_rd_m_track'),      # scroll column (shared by every list)
    0x63768: ('8cfbffeb', 'chaotic_rd_m_thumb'),      # its thumb
}
# image offset: (stock conditional ARM branch, our ARM symbol): same condition, to us
BRANCHES = {
    0x15430: ('0cfcffea', 'chaotic_link_refused'),        # a touch MAIN refused four times: given up, no restart of the display (link.c)
    0xC995C: ('b44bfdeb', 'chaotic_rx'),                  # the receive task's read (link.c); its bl becomes a b
    0x15548: ('e3ffff0a', 'chaotic_link_lost'),       # a touch MAIN never answered: give that one up, not the panel (hook_link.S)
    0x60C98: ('e07301ea', 'chaotic_layer_copy'),      # after a flip: the menu layer copied only when it may have changed (hook_layer.S)
    0x60CEC: ('cb7301ea', 'chaotic_layer_copy'),
    0x61FC4: ('130200ea', 'chaotic_dial_sprite'),  # the needle's dial, greyed (no meter): its blue as below
    0x38E68: ('040000ca', 'chaotic_func_id_hook'),    # FUNC: the cells of the CUSTOM page (hook_custom.S)
    0x273C8: ('7c900aea', 'chaotic_rx_marker_hook'),  # scope markers, CENTER: the green RX marker too when TX != RX (hook_marker.S)
    0x10B18: ('b0a501ea', 'chaotic_lock_event'),      # LOCK: the FUNC knob's turn sends nothing (hook_custom.S)
    0x128B0: ('c5f102ea', 'chaotic_lock_press'),      # LOCK: nor its press (the front keys to MAIN)
}
# image offset: (stock word, symbol): a literal pointing at a stock table now points at ours
WORDS = {
    0x448D0: ('00494460', 'chaotic_layer_ask3'),      # fb_from_handle's jump table: whoever asks for the menu layer may draw on it
    0x448D4: ('08494460', 'chaotic_layer_ask4'),
    0x3C018: ('14d84d60', 'chaotic_rd_mode_keys'),     # MODE painter's key table
    0xC6D08: ('14d84d60', 'chaotic_rd_mode_keys'),     # MODE touch table
    0x40F98: ('18284660', 'chaotic_rd_status_sprite'),  # status painter's sprite routine (blx r6)
    0x40F80: ('010a1830', 'chaotic_rd_status_clear'),   # its bar clear; this word is SQ9PD's clock code, dead since our clock hook
    0x25800: ('a0c86960', 'chaotic_speed_cap'),        # SPEED with FAST3 and FAST4, eight numbers (speed.c): the words above the scope
    0x3A17C: ('88c86960', 'chaotic_speed_name'),       # ... the pick's names
    0x3A178: ('28db4d60', 'chaotic_speed_keys'),       # ... its keys, painter and
    0xC6D30: ('28db4d60', 'chaotic_speed_keys'),       # ... touch
    0xC7100: ('04cd4d60', 'chaotic_rd_menu_touch'),     # SETUP list's touch table: BACK halved, DEFAULT beside it
}
# image offset: (stock bytes, new bytes): plain data or immediates
BYTES = {
    0x253BC: ('060055e3', '080055e3'),              # SPEED's eight numbers (speed.c): the words above the scope
    0x3C9A8: ('060054e3', '080054e3'),              # ... the change of speed
    0x3A010: ('040058e3', '070058e3'), 0x3A11C: ('060054e3', '080054e3'),       # ... the pick: the lit key, how many
    0xC9208: ('0620a0e3', '0820a0e3'),              # ... the check of every state frame (NAK 15 03, then FIRMWARE UPDATE)
    0xC8F68: ('050050e3', '070050e3'), 0xC9054: ('050052e3', '070052e3'),       # ... and of the pick's: its number, the knob's
    0xC6CE8: ('0830a0e3', '0a30a0e3'),              # ... how many places a tap is looked for
    0x23EDAA: ('0000', '0302'),                     # ... the 3D scope: turns a line, FAST2 has 5 (table 0x23EDA4; two of the blanks behind it)
    0x25230: ('b3f400eb', '0000a0e1'),              # the row above the scope: Yaesu's clear of a tag at x 0-54 he never draws; our icons start there (bands.c)
    0x42F48: ('327e00eb', '0000a0e1'),              # power-up: Yaesu's logo is not drawn (mov r0, r0)
    0x42F68: ('0e7600eb', '0000a0e1'),              # ... nor its fade-in started: chaotic_boot_call starts it, with something to show
    0x431C0: ('e782ffeb', '0000a0e1'),              # ... nor the call sign, small, at its bottom: it stands there big already
    0xD8E8C: ('61010000', '00000000'),              # the logo's descriptor: no runs, they are gone
    0xB53AC: ('472b', '492b'),                       # BUTTON SETUP's names: SQ9PD's ~B1: text, numbers 73 and 74 too (PARK FUNC, WIDGET)
    0xD97E8: ('ff00', '1a15'),                       # ... and PARK FUNC's, 0x1A
    0xD98D4: ('ff00' * 5, '901591159215931594' '15'), 0xD98E0: ('ff00' * 8, '9615971598159915' '9a159b159c159d15'), 0xD98F0: ('ff00ff00', '9e159f15'),     # touch widget by function id: the CUSTOM page's cells
    0x2C310: ('691a04e3', 'e41801e3'),          # keyboard screen (MY CALL ...) body: 0x4A69 -> 0x18E4, as the pop-ups
    0x29C378: ('005c0fe3', '58509fe5'),         # SQ9PD's boxes round the soft keys in EDIT (0x29C32C): their orange 0xFC00 from the word after his code,
    0x29C3D8: ('ffffffff', '00fc0000'),         # ... which T-COLOR writes
    0x28B20A: ('80f9', 'a5f4'),                 # Yaesu's VOL bar colour (table 0x28B208: off, VOL, SQL, RF-G): red-orange 0xF980 -> the amber 0xF4A5
    0x40E68: ('b047', '00bf'),                  # top bar: the SD tag (Thumb blx sprite) not drawn
    0x39ED0: ('691a04e3', 'e41801e3'),          # pop-up window body (BAND, MODE ...): 0x4A69 -> 0x18E4, dark as the top bar
    0x3DEE8: ('211800e3', 'e41801e3'),          # knob-function word (D-LEVEL ...): its box's black fill -> the bar's grey (0x18E4)
    0x3DF10: ('409200eb', '0000a0e1'),          # ... no outlined box (sprite 0xDDB18)
    0x3DFDC: ('3f3ba0e3', 'ff3f0fe3'),          # ... the word white, not orange (it names the knob, it is not a value)
    0x3DFEC: ('212800e3', 'e42801e3'),          # ... its text background: the bar's grey
    0x40CEE: ('06f52175', 'dff89052'),          # status painter: add.w r5, r6, #0x284 -> ldr.w r5, [pc, #0x290] (0x40F80)
    0xC707C: ('0870a0e3', '0970a0e3'),          # SETUP list's touch search: 8 -> 9 entries (DEFAULT)
    0x3BC98: ('101081e2', '041081e2'),
    0x2BFB74: (b'PROC LEVEL'.hex(), b'PROC\x00LEVEL'.hex()),   # soft key and FUNC tile: PROC, full size
    0xDD05E: ('010092006e004f001a106f0092006e004f001b10dd0092006e004f001c104b0192006e004f001d10010096006e004f001a106f0096006e004f001b10dd0096006e004f001c104b0196006e004f001d1001005a016e004f005a106f005a016e004f005b10dd005a016e004f005c104b015a016e004f005d10',
              '010092006d004f001a106e0092006d004f001b10db0092006d004f001c10480192006d004f001d10010096006d004f001a106e0096006d004f001b10db0096006d004f001c10480196006d004f001d1001005a016d004f005a106e005a016d004f005b10db005a016d004f005c1048015a016d004f005d10'),   # ATT row cells (3 layouts): 4 x 109 px from x 1 to 437, Yaesu's width, before the picture at 440 (draw and touch)
    0xD91B8: ('bb01', 'b801'),                  # filter picture: x 443 -> 440, so it ends at 796 (its art is 356 wide)
    0xD9244: ('bd01bd011a01aa022d00', 'be01be011b01ab022e00'),   # filter picture's clip, left (5 windows): 1 px further in
    0xD9258: ('1d031d038d011d038d01', '1b031b038b011b038b01'),   # and right: 797 -> 795, 397 -> 395. Yaesu's baseline ran onto
                                                                 # the window's outline
    0xD91C2: ('bb01', 'b801'),                  # ... the other layout's
    0xD96E8: ('32014100ee01', '3a014100e601'),  # frequency area x 306 w 494 -> 314 w 486: still to the screen's edge, as Yaesu's (w 482 stopped
                                                 # at 795 and the last small digit's slant, to 796, stayed behind)
    0xD96F2: ('32014100ee01', '3a014100e601'),  # ... its second copy          # BAND labels: y + 0x10 -> y + 4 (rd_band.c draws a second line)
}




# The rest of Yaesu's screens in greys that suit every THEME: the lists' and pop-ups' ground 0x4A69 -> 0x18E4 as BAND's, BACK in the lists white, not orange; the filter
# panel's chosen tab a lighter key (its bar in T-COLOR: chaotic_filt_tab), its markers and value white.
def _movw(old, new):
    return old, struct.pack('<I', int.from_bytes(H(old), 'little') & 0xF000F000 | 0x03000000 | (new >> 12) << 16 | new & 0xFFF).hex()
for _new, _at in ((0x18E4, {0x28228: '691a04e3', 0x28330: '691a04e3', 0x28354: '691a04e3', 0x283EC: '691a04e3', 0x2847C: '69ca04e3', 0x284FC: '691a04e3', 0x28520: '691a04e3', 0x2867C: '693a04e3', 0x28818: '691a04e3', 0x288D4: '694a04e3', 0x28900: '691a04e3', 0x28F14: '691a04e3', 0x28F38: '691a04e3', 0x290F4: '691a04e3', 0x29118: '691a04e3', 0x292DC: '691a04e3', 0x29300: '691a04e3', 0x2941C: '691a04e3', 0x29490: '693a04e3', 0x296A8: '691a04e3', 0x2AB08: '691a04e3', 0x2AE1C: '69aa04e3', 0x2B198: '690a04e3', 0x2B394: '691a04e3', 0x2C360: '691a04e3', 0x2CAE4: '691a04e3', 0x2DF5C: '691a04e3', 0x2E19C: '691a04e3', 0x2E2A4: '691a04e3', 0x2E5E0: '691a04e3', 0x2E6B0: '691a04e3', 0x2E998: '691a04e3', 0x2EA90: '690a04e3', 0x318D4: '691a04e3', 0x319EC: '691a04e3', 0x31A3C: '691a04e3', 0x32078: '691a04e3', 0x32C28: '691a04e3', 0x340B8: '691a04e3', 0x35220: '699a04e3', 0x35AE4: '691a04e3', 0x363FC: '693a04e3', 0x3681C: '699a04e3', 0x36864: '691a04e3', 0x368B8: '691a04e3', 0x368C0: '69ba04e3', 0x36A94: '691a04e3', 0x36A9C: '69ba04e3', 0x36C4C: '691a04e3', 0x36DFC: '690a04e3', 0x36E40: '691a04e3', 0x3707C: '691a04e3', 0x372C0: '691a04e3', 0x379A4: '693a04e3', 0x39CBC: '691a04e3', 0x3A7F8: '691a04e3', 0x3AAAC: '691a04e3', 0x3B6A8: '691a04e3'}),
                  (0xFFFF, {0x32EC0: '3f0ba003', 0x33124: '3f0ba003', 0x34AB0: '3fbba003', 0x34D14: '3fbba003', 0x36940: '3f4ba013', 0x36B40: '3f4ba013', 0x25ABC: '3f2ba0e3', 0x25B60: '3f2ba0e3', 0x25C04: '3f2ba0e3', 0x26D88: '3f0ba003'}),
                  (0x2966, {0x26970: '3f1ba003'})):
    for _a, _old in _at.items(): BYTES[_a] = _movw(_old, _new)
BYTES[0x3E474] = _movw('860103e3', 0x2104)          # soft keys: the background their letters' edges are mixed with (0x238F0), at the name ...
BYTES[0x3E5E4] = _movw('860103e3', 0x18C3)          # ... and at the value: the slope is darker there than Yaesu's

# ---- colour rule on the ATT row: labels light grey, values amber ----
GREY, AMBER = (26, 53, 27), (31, 32, 0)          # rgb565 parts: the soft-key labels' grey, Yaesu's value orange


def recolour(px, kind):
    """One rgb565 pixel of a letter drawn over black: keep its coverage, change its colour."""
    r, g, b = px >> 11, (px >> 5) & 63, px & 31
    cov = r / 31 if kind == 'label' else g / 63
    to = GREY if kind == 'label' else AMBER
    return round(cov * to[0]) << 11 | round(cov * to[1]) << 5 | round(cov * to[2])


def att_row_sprites(img):
    """(offset, old bytes, new bytes) for the stock ATT-row letters: labels 56x16 (orange), values 64x22 (white)."""
    out = []
    for o in range(0x100000, 0x290000, 4):
        w, h, n, runs, pix = struct.unpack_from('<HHIII', img, o)
        kind = {(56, 16): 'label', (64, 22): 'value'}.get((w, h))
        if not kind or not 0 < n <= w * h: continue
        if not (BASE <= runs < BASE + len(img) and BASE <= pix < BASE + len(img)): continue
        tot = sum(struct.unpack_from('<%dH' % (2 * n), img, runs - BASE)[1::2])
        if tot > w * h: continue
        a = pix - BASE
        old = img[a:a + 2 * tot]
        new = struct.pack('<%dH' % tot, *(recolour(p, kind) for p in struct.unpack('<%dH' % tot, old)))
        if new != old: out.append((a, old, new))
    return out


MENU_ARROWS = (0x173DD0, 0x173FF4, 0xDCCE4, 0xDCCD4)   # SETUP's edit < > and scroll up/down: grey -> near white


def brighten(img):
    out = []
    for o in MENU_ARROWS:
        w, h, n, runs, pix = struct.unpack_from('<HHIII', img, o)
        tot = sum(struct.unpack_from('<%dH' % (2 * n), img, runs - BASE)[1::2])
        a = pix - BASE; old = img[a:a + 2 * tot]
        new = struct.pack('<%dH' % tot, *(min(31, (p >> 11) * 7 // 4) << 11 | min(63, ((p >> 5) & 63) * 7 // 4) << 5 | min(31, (p & 31) * 7 // 4)
                                            for p in struct.unpack('<%dH' % tot, old)))
        out.append((a, old, new))
    return out



def sprite_runs(img):
    """(offset, old, new) for every picture this redesign rewrites: the finish (machined keys, backlit tags), and the
    ATT row's letters and SETUP's arrows where the finish leaves them."""
    fin = [(at, bytes(o), bytes(n)) for at, o, n in finish.runs(img)[0]]
    hit = lambda at, o: any(a < at + len(o) and at < a + len(q) for a, q, _ in fin)
    return [r for r in att_row_sprites(img) + brighten(img) if not hit(r[0], r[1])] + fin


def runs(img, sym):
    """Every run outside the payload: (offset, old, new); sym: the payload's symbols (address, Thumb bit kept)."""
    more = []
    for at, (old, name) in sorted(HOOKS.items()):
        more.append((at, H(old), H('04f01fe5') + struct.pack('<I', sym[name])))
    for at, (old, name) in sorted(CALLS.items()):
        off = (sym[name] & ~1) - (BASE + at + 8)
        more.append((at, H(old), struct.pack('<I', (0xFA000000 | ((off >> 1) & 1) << 24 if sym[name] & 1 else 0xEB000000) | ((off >> 2) & 0xFFFFFF))))
    for at, (old, name) in sorted(BRANCHES.items()):
        more.append((at, H(old), struct.pack('<I', (int.from_bytes(H(old), 'little') & 0xFF000000 if old[6:] != 'eb' else 0xEA000000) | (sym[name] - BASE - at - 8) >> 2 & 0xFFFFFF)))
    for at, (old, name) in sorted(WORDS.items()):
        more.append((at, H(old), struct.pack('<I', sym[name])))
    for at, (old, new) in sorted(BYTES.items()):
        more.append((at, H(old), H(new)))
    more += sprite_runs(img)
    for at, old, new in more:
        assert img[at:at + len(old)] == old, f'stock bytes at 0x{at:X}: {img[at:at + len(old)].hex()} != {old.hex()}'
    return more
