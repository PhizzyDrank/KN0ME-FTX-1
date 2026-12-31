# What this firmware changes

Compared with Yaesu's MAIN V01-13, DISPLAY V01-10 and IFDSP V01-10. **†** marks what has only been tested in the emulator, or partly.

## Meters

- **Three bar-meter looks besides Yaesu's needle**: LED, ARC and DIGITS. Receive shows S; transmit shows PO, SWR, ALC and COMP together (FM: PO and SWR).
- **METER LOOK and C4FM PICTURE** in SETUP → DISPLAY SETTING → METER. †
- **Long press on a meter** goes to the next picture. **Tap** cycles the peak mode, with peak hold. On the needle, a tap still opens Yaesu's dialog.
- **S readings past S9** take the VFO's digit colour, on the needle's scale too.
- **A VFO with no meter** (in split) shows a greyed, empty S meter.
- **TEMP gauge** in the top bar.
- **Volts and amps** in the top bar. Volts turn amber below 11.5 V and red below 10.8 V. AMMETER (SETUP → DISPLAY SETTING → DISPLAY): on transmit only or always, with the gauge or the figure alone.

## Main screen

- **Status bar** in plain words instead of Yaesu's word pictures.
- **AGC key** †: how far the AGC has the gain down, in dB and as a column that fills from the top (single and stacked).
- **ATT, IPO/AMP, DNF and AGC** as four joined keys. Each still opens Yaesu's own choices.
- **Filter width and shift** beside the mode, in the single layout. On transmit in SSB and AM the width shows the transmit passband.
- **Neutral look**: tags and indicators in white and dark grey, so they suit any look.
- **Memory channel name** as tall as the frequency, in the frequency's colour or gradient.
- **Repeater shift sign** in a box of its own beside the VFO or memory tag. On a memory channel the sign, the channel number and the name stand in one row, in every layout.
- **Indicators as icons**: NB, DNR, the tone mode, the APRS beacon and the repeater shift in small boxes beside the mode key; PROC, KEYER, MONI and BK-IN above the scope. The level (or keyer speed) stands beside its icon where there is room.
- **HIDE STACKED VIEW** (SETUP → DISPLAY SETTING → DISPLAY): MAIN/SUB switches between side by side and single only.
- **LOCK** also parks the FUNC knob; a padlock replaces the knob's function in the top bar.
- **Start-up screen and screen saver** show your call sign and glyph in place of Yaesu's logo.
- **Smooth gradients** on keys and tiles where Yaesu's show bands.

## FUNC menu

- **A full-screen grouped list with five tabs** instead of Yaesu's grid: CUSTOM, ALL MODES, VOICE, CW, FM/C4FM. Names are written out, with the value under the name, and each function appears once.
- **Values change in their row**: no box over the list. Another row, a tab or a key acts at once.
- **PARK FUNCTION KNOB** †: the FUNC knob at home parked, so a bump changes nothing; a function you pick wakes it for 5 seconds. Every value on the FUNC list turns by the knob, except MOX and TUNER.
- **PMG page as five rows** †, each linked to a memory channel: name, frequency, mode, repeater shift, tone, channel number, level and when it was last heard. The bar meters work there too, and a long press changes their look. No soft keys on this page. Hold a row to pick another memory (touch, dial or FUNC knob); a channel renamed or retuned in MEM follows by itself.
- **The FUNC knob on the main screen** steps the looks, a colour or the grid, and the screen follows each click.
- **MIC TEST** † (VOICE tab): the microphone's spectrum and a level bar, without transmitting.

## Colours

All in FUNC → CUSTOM → LOOK, but for VISUALIZER and the dimmers (CUSTOM).

| Setting | Choices |
|---|---|
| LOOK | one tap changes the whole screen, meters and dial ring too. Six dark, four light: CLASSIC, PHOSPHOR, ABYSS, HORNET, DARKROOM, NIXIE, CERAMIC, TUNDRA, TELETYPE, BLISS. Each has its own background, colours, grid and meters, and keeps its own changes |
| CUSTOMIZE | 12 backgrounds, 10 accents that set all the colours at once, and FREQ, TEXT, SCOPE, AUDIO, GRID, METERS and the dial ring one by one. DEFAULT resets this look only |
| FREQ | 10 plain colours and 20 gradients |
| TEXT | 15 colours for values, and for the lit key and frame in menus |
| SCOPE | 18, all named: Yaesu's 12 plus NEON, DARK, TOXIC, PLASMA, CRIMSON, OCEAN |
| AUDIO | 18 for the audio spectrum, oscilloscope and filter window: Yaesu's original, 16 of ours, and white |
| VISUALIZER | the audio in the filter's place: OFF, BARS, LINE, MIRROR, WAVE or FILTER; OFF is Yaesu's own spectrum. In FM (and C4FM with DV METER off) it is the wide key right of AGC; hold it for the next. The picture follows the sound about a tenth of a second sooner than Yaesu's † |
| DIAL RING † | 14 colours (Yaesu has 3), chosen separately for VFO and memory, plus the dimmer |

**After an update from a build before 2026-12-29g** the radio starts in CLASSIC with the needle; the colours you had are replaced. After a later one, a look you already used keeps its old settings until CUSTOMIZE → DEFAULT. The light looks have colours of their own under the same settings.

**BACKLIGHT** goes one step below 0; that step is not saved.

## Scope

- **Band strip and tag** (single layout): shows what each part of the band is for, and names where you are. On transmit it warns in red (out of band, no phone, too wide …). It never blocks anything. It follows US rules for an Amateur Extra. Outside the ham bands it names the shortwave broadcast bands, HF and VHF air, marine, military, railroad, beacons, land mobile, federal and TV.
- **SPOTS** under the strip, six choices: OFF, ON (named spots such as FT8, beacons, WWV and the ARRL plan on 6 m, 2 m and 70 cm), LICENSE (US class segments), FREQ (round frequencies), PEAKS (the three strongest carriers), YAESU (Yaesu's scale). Saved, OFF from the factory.
- **SPEED has FAST 3 and FAST 4** †: 90 and 120 rows of the waterfall a second. Every spectrum the radio sends gets a row of its own, nothing is stretched. Before you go back to other firmware, set SPEED to FAST 2 or slower.
- **Nine grids** behind the flat scope: YAESU, QUIET, HORIZON, OPEN, RULER, LADDER, BLUEPRNT, AMBER, WATER.
- **SCOPE LINE**: a picture in place of the CENTER / speed / SPAN words.
  - BAND MAP: the whole band, with your span and dial position.
  - NAMES: the same, with the spots' names.
  - CALL: your callsign from SETUP on a plate, with a choice of 44 small glyphs beside it.
  - OUTBOUND: your recent transmissions on their way past the planets.
  - LIGHT: how far your last transmission has travelled.
  - NONE: nothing at all. With the FUNC knob parked, your callsign stands beside the glyph in the status bar instead.
  - AGC †: the last ten seconds of the AGC's gain. A strong signal pulls the line down, the ramp back up is the decay you chose. The number is how far the gain is down now.
  - **WIDGET on a soft key** (BUTTON SETUP, number 74): each tap shows the next picture, and the key names it.
- **Scope marker (MARKER)** has a third value, VFO: hidden on memory channels.
- **Green receive marker** stays at the centre with a repeater shift. On stock it disappears.

## FM and digital voice

- **BCLO**, busy channel lockout, on VHF/UHF in the FM modes and C4FM. It takes the ATT box, which Yaesu greys out there. Keying again within 1.5 s overrides it. Saved, OFF from the factory.
- **LEVEL** †, a voice leveler for each receiver in FM and C4FM. It takes the greyed DNF box. OFF from the factory.
- **Your glyph over C4FM** †: sent with your call. A radio with this firmware shows it before your call sign.
- **How a C4FM call came** †: DIRECT, RPT with the repeater's call sign, or NET (WIRES-X), above the scope.
- **DIGITAL VOICE DECODER** †: receives DMR, NXDN (4800 and 9600) and P25 beside Fusion. Receive only; encrypted calls stay silent. Choices are C4FM ONLY (factory), AUTO, or one mode, in SETUP → RADIO SETTING → DIGITAL.
- **Trunked systems' control channels** †: with DMR (or AUTO) the line above the scope names the system (T3, CON+, CAP+, CAPMAX, HYTERA, XPT), its NET and SITE, and SLOT, TG and ID of a call just assigned; with P25 picked by hand, group and caller. Read only: no sound, no following of calls.
- **Signal panel** † for digital calls, Fusion included: symbol levels and an estimated error rate, as two more keys beside AGC (in dual in the box beside the meter), with the caller's ID where there is room. Three pictures, columns, a curve or running tracks: hold the panel for the next. DV METER (FM/C4FM tab) picks the picture or switches it off.
- **No MODE CHECK message** when you touch or hold the filter box or the signal panel in FM or C4FM.

## Bands and modes

- **Wide receive** †: 174-400 and 470-1,392 MHz, without the cellular bands. Receive only. Above 1 GHz by the dial, not the keypad.
- **CB key** on the BAND screen: the last CB channel used, in AM (19 the first time after power-up). It changes nothing about where the radio may transmit.
- **A band key tunes on the tap**, not a second later. The BAND and MODE windows close after 0.3 s instead of 1 s.
- **Band in metres** under each BAND key; MODE keys grouped by family.

## SETUP

- **EXTENSION SETTING → VERSION** has two more rows: FLASH (how much of the display's flash chip can be seen, and the bank the firmware runs from) and BLANK SPACE (what is empty behind each image, and under it where the rest stands, in KB from each bank's start). It only reads.
- **Restyled as one panel**, with the path in the title bar and larger touch areas.
- **Names written out** instead of Yaesu's abbreviations.
- **DEFAULT key**: puts a single item back to its factory value. It skips texts, the clock, and settings that belong to a VFO or band.
- **New items**: BUSY CHANNEL LOCKOUT, VOICE LEVELER, DIGITAL VOICE DECODER, HIDE STACKED VIEW, METER LOOK, C4FM PICTURE.

## Speed

Instruction counts are from the emulator. How much faster it feels on the radio has not been measured.

- **Scope drawing**: scope screens take about half the display's instructions, or less.
- **Band lookup** in MAIN: about 12 steps instead of about 250.
- **Menu layer**: no longer copied 30 times a second when nothing on it changed.

## Yaesu bugs fixed

- **Dead touch and keys with the picture alive**: when four of MAIN's answers in a row were lost, Yaesu's display never sent another touch until power-off. Now that one touch is dropped and the next works.
- An SD card that stops answering no longer freezes the display. †
- A page could fail to appear, leaving the old one on screen.
- MAIN could overwrite a long message to the display while still sending it.
- Some soft keys were dead while the MODE window was open.
- The bottom key row was briefly seen half drawn when menus, pages or layouts changed.
- MIC EQ did nothing on the FUNC knob at home.

# From SQ9PD's Mod V5

His work, and in here too:

- **Transmit coverage (MARS MOD)**: 30 kHz-75 MHz, 136-174 MHz and 430-470 MHz. You are responsible for staying where you are licensed.
- **TX BPF** 50-4000 Hz in AM and SSB.
- **Button row**: four pages of five buttons, over 70 functions to choose from, with values on the buttons. Hold PAGE to edit.
- **SWR SCAN**: plots SWR across a range. **It transmits while measuring.**
- **Spectrum and waterfall**: AUTO LEVEL, EXPAND, adjustable proportions, averaging, peak hold, D-MODE SCROLL, more speeds.
- **Ghost Meter**: a second needle for peak or average.
- **CW decoder** with punctuation and two text sizes.
- **Progressive tuning**: OFF, SLOW, MEDIUM, FAST.
- **APRS**: modem select, station and message lists, beacon controls, more paths, buttons in the packet window.
- **Clock** in the top bar, 12 or 24 hours.
- **Large memory name** (MEM DISPLAY). Ours is taller and coloured.
- **Memories**: navigation wraps around, and the 60 m channels are hidden.
- **Short and long press** on BAND, MODE and FUNC; SWAP FINE/FAST.
- **SPLIT**: receive starts 5 kHz up in SSB, 1 kHz up in CW.
- **DTMF speed** 150 or 200 ms; NOTCH and CONTOUR markers in the AM filter.
- **SD backup** (MENU SAVE / LOAD) covers the mod's settings.
- **Fixes**: split arrows in every scope mode, the screen layout after leaving PMG, silent beeps at BEEP LEVEL 0, and others.

# Not proven on the radio

- **DMR, NXDN, P25**: no real signal is known to have been decoded. The first try on a radio was silent.
- **Signal panel**: tested with simulated signals.
- **Glyph over C4FM and the path words**: whether repeaters pass the glyph on, how other Yaesu models take it, and whether real headers read as expected. Make the first C4FM transmission into a dummy load at low power.
- **LEVEL**: how it sounds, and whether it brings up hiss on weak FM signals.
- **PMG on transmit**: in the emulator the radio sends on the receiver's working frequency, not the chosen PMG channel's, in Yaesu's own firmware too. First time: dummy load, low power, and read the frequency while transmitting.
- **AGC widget and AGC key**: tested with Yaesu's own AGC code in simulation. How far real signals pull it, and how restless noise makes it, only the radio can show.
- **MIC TEST**: whether the microphone is live on receive, and where GOOD belongs on the bar.
- **Dial ring**: how the mixed colours look, since they light two or three LED lines at once.
