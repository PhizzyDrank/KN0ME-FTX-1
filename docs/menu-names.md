# SETUP names, written out

`tools/dev/make_main_names.py` reads this file. A name in **bold** replaces the one before it, *keep* leaves it. 21 letters at most; 13 for the keys in the first table.

## Category keys (left column, 13 letters)

| Now | Proposed | Letters | Note |
|---|---|---|---|
| TX GNRL | TX GENERAL | 10 |  |
| DATE&TIME | DATE & TIME | 11 |  |
| SOFT VERSION | VERSION | 7 | "SOFTWARE VER." would fit too |
| BEACON SET. | BEACON SETUP | 12 |  |
| SmartBeac. | SMARTBEACON | 11 |  |
| MSG FIL. | MSG FILTER | 10 | "MESSAGE FILTER" is 14, one too many |
| MSG TEMPLATE | MSG TEMPLATES | 13 |  |
| VFO IND COLOR | RING COLOR | 10 | VFO indicator = the dial ring |

## Names (21 letters)

### RADIO SETTING

| Where | Now | Proposed | Letters | Note |
|---|---|---|---|---|
| MODE SSB and 5 more | AF TREBLE GAIN | **AUDIO TREBLE GAIN** | 17 |  |
| MODE SSB and 5 more | AF MIDDLE TONE GAIN | **AUDIO MIDRANGE GAIN** | 19 |  |
| MODE SSB and 5 more | AF BASS GAIN | **AUDIO BASS GAIN** | 15 |  |
| MODE SSB and 10 more | AGC FAST DELAY | *keep* |  |  |
| MODE SSB and 10 more | AGC MID DELAY | *keep* |  |  |
| MODE SSB and 10 more | AGC SLOW DELAY | *keep* |  |  |
| MODE SSB and 10 more | LCUT FREQ | **LOW CUT FREQUENCY** | 17 |  |
| MODE SSB and 10 more | LCUT SLOPE | **LOW CUT SLOPE** | 13 |  |
| MODE SSB and 10 more | HCUT FREQ | **HIGH CUT FREQUENCY** | 18 |  |
| MODE SSB and 10 more | HCUT SLOPE | **HIGH CUT SLOPE** | 14 |  |
| MODE SSB and 10 more | USB OUT LEVEL | **USB AUDIO OUT LEVEL** | 19 |  |
| MODE SSB and 7 more | TX BPF SEL | **TX BANDPASS FILTER** | 18 |  |
| MODE SSB and 8 more | MOD SOURCE | **MODULATION SOURCE** | 17 |  |
| MODE SSB and 8 more | USB MOD GAIN | **USB MODULATION GAIN** | 19 |  |
| MODE SSB and 10 more | RPTT SELECT | **USB PTT SIGNAL** | 14 | which USB line keys the radio (RTS / DTR) |
| MODE SSB and 3 more | NAR WIDTH | **NARROW FILTER WIDTH** | 19 |  |
| MODE SSB | CW AUTO MODE | *keep* |  |  |
| MODE FM | RPT SHIFT | **REPEATER SHIFT** | 14 |  |
| MODE FM | RPT SFT FREQ(28MHz) | **REPEATER OFFSET 28M** | 19 | M as in 50M MAX POWER; "144 MHz" does not fit |
| MODE FM | RPT SFT FREQ(50MHz) | **REPEATER OFFSET 50M** | 19 |  |
| MODE FM | RPT SFT FREQ(144MHz) | **REPEATER OFFSET 144M** | 20 |  |
| MODE FM | RPT SFT FREQ(430MHz) | **REPEATER OFFSET 430M** | 20 |  |
| MODE FM | SQL TYPE | **SQUELCH TYPE** | 12 |  |
| MODE FM | TONE FREQ | **TONE FREQUENCY** | 14 |  |
| MODE FM | DCS CODE | *keep* |  |  |
| MODE FM | DCS RX REVERS | **DCS RX INVERTED** | 15 |  |
| MODE FM | DCS TX REVERS | **DCS TX INVERTED** | 15 |  |
| MODE FM | PR FREQ | **PR TONE FREQ** | 12 | the no-communication squelch's tone (Yaesu's manual, "SQL TYPE": muted while it is there); named as SQUELCH's choice PR FREQ |
| MODE FM | DTMF DELAY | *keep* |  |  |
| MODE FM | DTMF SPEED | *keep* |  |  |
| MODE FM | DTMF MEMORY1 | **DTMF MEMORY 1** | 13 |  |
| MODE FM | DTMF MEMORY2 | **DTMF MEMORY 2** | 13 |  |
| MODE FM | DTMF MEMORY3 | **DTMF MEMORY 3** | 13 |  |
| MODE FM | DTMF MEMORY4 | **DTMF MEMORY 4** | 13 |  |
| MODE FM | DTMF MEMORY5 | **DTMF MEMORY 5** | 13 |  |
| MODE FM | DTMF MEMORY6 | **DTMF MEMORY 6** | 13 |  |
| MODE FM | DTMF MEMORY7 | **DTMF MEMORY 7** | 13 |  |
| MODE FM | DTMF MEMORY8 | **DTMF MEMORY 8** | 13 |  |
| MODE FM | DTMF MEMORY9 | **DTMF MEMORY 9** | 13 |  |
| MODE DATA | PSK TONE | **PSK TONE FREQUENCY** | 18 |  |
| MODE DATA | DATA SHIFT (SSB) | *keep* |  |  |
| MODE RTTY | MARK FREQUENCY | *keep* |  |  |
| MODE RTTY | SHIFT FREQUENCY | *keep* |  |  |
| MODE RTTY | POLARITY TX | **TX POLARITY** | 11 |  |
| DIGITAL | DIGITAL POPUP | **DIGITAL POP-UP** | 14 |  |
| DIGITAL | LOCATION SERVICE | *keep* |  |  |
| DIGITAL | STANDBY BEEP | *keep* |  |  |
| DIGITAL | DP-ID LIST | *keep* |  |  |
| DIGITAL | RADIO ID | *keep* |  |  |
| WIRES-X | PRESET SEARCH | *keep* |  |  |
| WIRES-X | VHF PRESET FREQ | **VHF PRESET FREQUENCY** | 20 |  |
| WIRES-X | UHF PRESET FREQ | **UHF PRESET FREQUENCY** | 20 |  |
| WIRES-X | WIRES-X DG-ID | *keep* |  |  |
| WIRES-X | SEARCH SETUP | *keep* |  |  |
| WIRES-X | Node Mode | **NODE MODE** | 9 | the only one in small letters |

### CW SETTING

| Where | Now | Proposed | Letters | Note |
|---|---|---|---|---|
| MODE CW | PC KEYING | *keep* |  |  |
| MODE CW | CW BK-IN TYPE | **CW BREAK-IN TYPE** | 16 |  |
| MODE CW | CW FREQ DISPLAY | **CW FREQUENCY DISPLAY** | 20 |  |
| MODE CW | QSK DELAY TIME | **QSK DELAY TIME** | 14 | keep: QSK is the ham word |
| MODE CW | CW INDICATOR | *keep* |  |  |
| KEYER | KEYER TYPE | *keep* |  |  |
| KEYER | KEYER DOT/DASH | *keep* |  |  |
| KEYER | CW WEIGHT | *keep* |  |  |
| KEYER | NUMBER STYLE | **CONTEST NUMBER STYLE** | 20 | cut numbers (T for 0, N for 9) |
| KEYER | CONTEST NUMBER | *keep* |  |  |
| KEYER | CW MEMORY 1 | *keep* |  |  |
| KEYER | CW MEMORY 2 | *keep* |  |  |
| KEYER | CW MEMORY 3 | *keep* |  |  |
| KEYER | CW MEMORY 4 | *keep* |  |  |
| KEYER | CW MEMORY 5 | *keep* |  |  |
| KEYER | REPEAT INTERVAL | *keep* |  |  |

### OPERATION SETTING

| Where | Now | Proposed | Letters | Note |
|---|---|---|---|---|
| GENERAL | BEEP LEVEL | *keep* |  |  |
| GENERAL | RF/SQL VR | **RF/SQL KNOB** | 11 | VR = variable resistor |
| GENERAL | TUN/LIN PORT SELECT | **TUNER/LINEAR PORT** | 17 |  |
| GENERAL | TUNER SELECT | *keep* |  |  |
| GENERAL and 5 more | CAT-1 RATE | **CAT-1 BAUD RATE** | 15 |  |
| GENERAL and 5 more | CAT-1 TIME OUT TIMER | **CAT-1 TIMEOUT** | 13 |  |
| GENERAL and 5 more | CAT-1 CAT-3 STOP BIT | **CAT-1/3 STOP BITS** | 17 |  |
| GENERAL | CAT-2 RATE | **CAT-2 BAUD RATE** | 15 |  |
| GENERAL | CAT-2 TIME OUT TIMER | **CAT-2 TIMEOUT** | 13 |  |
| GENERAL | CAT-3 RATE | **CAT-3 BAUD RATE** | 15 |  |
| GENERAL | CAT-3 TIME OUT TIMER | **CAT-3 TIMEOUT** | 13 |  |
| GENERAL | TX TIME OUT TIMER | **TX TIMEOUT TIMER** | 16 |  |
| GENERAL | REF FREQ FINE ADJ | **REFERENCE OSC TRIM** | 18 | the reference oscillator's fine adjust |
| GENERAL | CHARGE CONTROL | *keep* |  |  |
| GENERAL | SUB BAND MUTE | *keep* |  |  |
| GENERAL | SPEAKER SELECT | *keep* |  |  |
| GENERAL | DITHER | *keep* |  |  |
| BAND/SCAN | QMB CH | **QUICK MEMORY CHANNELS** | 21 | QMB = quick memory bank |
| BAND/SCAN | BAND STACK | *keep* |  |  |
| BAND/SCAN | BAND EDGE | *keep* |  |  |
| BAND/SCAN | SCAN RESUME | *keep* |  |  |
| RX DSP | IF NOTCH WIDTH | *keep* |  |  |
| RX DSP | NB REJECTION | **NOISE BLANKER REJECT** | 20 |  |
| RX DSP | NB WIDTH | **NOISE BLANKER WIDTH** | 19 |  |
| RX DSP | APF WIDTH | **PEAK FILTER WIDTH** | 17 | APF = audio peak filter; the full words are 22 |
| RX DSP | CONTOUR LEVEL | *keep* |  |  |
| RX DSP | CONTOUR WIDTH | *keep* |  |  |
| TX AUDIO | AMC RELEASE TIME | **AUTO MIC GAIN RELEASE** | 21 | AMC = automatic mic gain control |
| TX AUDIO | PRMTRC EQ1 FREQ | **MIC EQ 1 FREQUENCY** | 18 | PRMTRC = parametric |
| TX AUDIO | PRMTRC EQ1 LEVEL | **MIC EQ 1 LEVEL** | 14 |  |
| TX AUDIO | PRMTRC EQ1 BWTH | **MIC EQ 1 WIDTH** | 14 |  |
| TX AUDIO | PRMTRC EQ2 FREQ | **MIC EQ 2 FREQUENCY** | 18 |  |
| TX AUDIO | PRMTRC EQ2 LEVEL | **MIC EQ 2 LEVEL** | 14 |  |
| TX AUDIO | PRMTRC EQ2 BWTH | **MIC EQ 2 WIDTH** | 14 |  |
| TX AUDIO | PRMTRC EQ3 FREQ | **MIC EQ 3 FREQUENCY** | 18 |  |
| TX AUDIO | PRMTRC EQ3 LEVEL | **MIC EQ 3 LEVEL** | 14 |  |
| TX AUDIO | PRMTRC EQ3 BWTH | **MIC EQ 3 WIDTH** | 14 |  |
| TX AUDIO | P PRMTRC EQ1 FREQ | **PROCESSOR EQ 1 FREQ** | 19 | the EQ used with PROC on |
| TX AUDIO | P PRMTRC EQ1 LEVEL | **PROCESSOR EQ 1 LEVEL** | 20 |  |
| TX AUDIO | P PRMTRC EQ1 BWTH | **PROCESSOR EQ 1 WIDTH** | 20 |  |
| TX AUDIO | P PRMTRC EQ2 FREQ | **PROCESSOR EQ 2 FREQ** | 19 |  |
| TX AUDIO | P PRMTRC EQ2 LEVEL | **PROCESSOR EQ 2 LEVEL** | 20 |  |
| TX AUDIO | P PRMTRC EQ2 BWTH | **PROCESSOR EQ 2 WIDTH** | 20 |  |
| TX AUDIO | P PRMTRC EQ3 FREQ | **PROCESSOR EQ 3 FREQ** | 19 |  |
| TX AUDIO | P PRMTRC EQ3 LEVEL | **PROCESSOR EQ 3 LEVEL** | 20 |  |
| TX AUDIO | P PRMTRC EQ3 BWTH | **PROCESSOR EQ 3 WIDTH** | 20 |  |
| TX GNRL | MAX POWER(BAT) | **MAX POWER ON BATTERY** | 20 |  |
| TX GNRL | QRP MODE | *keep* |  |  |
| TX GNRL and 1 more | HF MAX POWER | *keep* |  |  |
| TX GNRL and 1 more | 50M MAX POWER | *keep* |  |  |
| TX GNRL and 1 more | 70M MAX POWER | *keep* |  |  |
| TX GNRL and 1 more | 144M MAX POWER | *keep* |  |  |
| TX GNRL and 1 more | 430M MAX POWER | *keep* |  |  |
| TX GNRL | AM HF/50 MAX POWER | *keep* |  |  |
| TX GNRL and 1 more | AM V/U MAX POWER | **AM VHF/UHF MAX POWER** | 20 |  |
| TX GNRL | VOX SELECT | *keep* |  |  |
| TX GNRL | EMERGENCY FREQ TX | **ALASKA EMERGENCY TX** | 19 | 5167.5 kHz, US only |
| TX GNRL | TX INHIBIT | *keep* |  |  |
| TX GNRL | METER DETECTOR | *keep* |  |  |
| KEY/DIAL | SSB/CW DIAL STEP | *keep* |  |  |
| KEY/DIAL | RTTY/PSK DIAL STEP | *keep* |  |  |
| KEY/DIAL | FM DIAL STEP | *keep* |  |  |
| KEY/DIAL | CH STEP | **CHANNEL STEP** | 12 |  |
| KEY/DIAL | AM CH STEP | **AM CHANNEL STEP** | 15 |  |
| KEY/DIAL | FM CH STEP | **FM CHANNEL STEP** | 15 |  |
| KEY/DIAL | MAIN STEPS PER REV. | **DIAL STEPS PER TURN** | 19 |  |
| KEY/DIAL | MIC P1 | **MIC KEY P1** | 10 |  |
| KEY/DIAL | MIC P2 | **MIC KEY P2** | 10 |  |
| KEY/DIAL | MIC P3 | **MIC KEY P3** | 10 |  |
| KEY/DIAL | MIC P4 | **MIC KEY P4** | 10 |  |
| KEY/DIAL | MIC UP | **MIC KEY UP** | 10 |  |
| KEY/DIAL | MIC DOWN | **MIC KEY DOWN** | 12 |  |
| KEY/DIAL | MIC SCAN | **MIC KEY SCAN** | 12 |  |
| KEY/DIAL | PROGRESSIVE TUNING | *keep* |  |  |
| OPTION | TUNER TYPE SEL ANT1 | **ANT 1 TUNER TYPE** | 16 |  |
| OPTION | TUNER TYPE SEL ANT2 | **ANT 2 TUNER TYPE** | 16 |  |
| OPTION | ANT2 OPERATION | **ANT 2 OPERATION** | 15 |  |
| OPTION | HF ANT SELECT | **HF ANTENNA SELECT** | 17 |  |
| OPTION | AM MAX POWER | *keep* |  |  |
| OPTION | GPS | *keep* |  |  |
| OPTION | GPS PINNING | *keep* |  |  |
| OPTION | GPS BAUDRATE | **GPS BAUD RATE** | 13 |  |
| OPTION | Bluetooth | **BLUETOOTH** | 9 | small letters, as Node Mode |

### DISPLAY SETTING

| Where | Now | Proposed | Letters | Note |
|---|---|---|---|---|
| DISPLAY | MY CALL | **MY CALLSIGN** | 11 |  |
| DISPLAY | MY CALL TIME | **CALLSIGN SHOW TIME** | 18 | how long it shows at power-up |
| DISPLAY | POP-UP TIME | *keep* |  |  |
| DISPLAY | SCREEN SAVER | *keep* |  |  |
| DISPLAY | SCREEN SAVER(BAT) | **SCREEN SAVER BATTERY** | 20 |  |
| DISPLAY | SAVER TYPE | **SCREEN SAVER TYPE** | 17 |  |
| DISPLAY | AUTO POWER OFF | *keep* |  |  |
| DISPLAY | LED DIMMER | *keep* |  |  |
| DISPLAY | HIDE STACKED VIEW | *keep* |  | ours |
| UNIT | POSITION UNIT | *keep* |  |  |
| UNIT | DISTANCE UNIT | *keep* |  |  |
| UNIT | SPEED UNIT | *keep* |  |  |
| UNIT | ALTITUDE UNIT | *keep* |  |  |
| UNIT | TEMP UNIT | **TEMPERATURE UNIT** | 16 |  |
| UNIT | RAIN UNIT | *keep* |  |  |
| UNIT | WIND UNIT | *keep* |  |  |
| SCOPE | RBW | **RESOLUTION BANDWIDTH** | 20 | the scope's |
| SCOPE | SCOPE CTR | **SCOPE CENTER** | 12 |  |
| SCOPE | 2D DISP SENSITIVITY | **2D SCOPE SENSITIVITY** | 20 |  |
| SCOPE | 3DSS DISP SENSITIVITY | **3D SCOPE SENSITIVITY** | 20 |  |
| SCOPE | AVERAGE | **SCOPE AVERAGING** | 15 |  |
| VFO IND COLOR | VMI COLOR VFO | **RING COLOR VFO** | 14 | VMI = the dial ring; our CUSTOM page says RING |
| VFO IND COLOR | VMI COLOR MEMORY | **RING COLOR MEMORY** | 17 |  |
| VFO IND COLOR | VMI COLOR CLAR | **RING COLOR CLAR** | 15 |  |

### EXTENSION SETTING

| Where | Now | Proposed | Letters | Note |
|---|---|---|---|---|
| DATE&TIME | TIME ZONE | *keep* |  |  |
| DATE&TIME | DAY | *keep* |  |  |
| DATE&TIME | MONTH | *keep* |  |  |
| DATE&TIME | YEAR | *keep* |  |  |
| DATE&TIME | HOUR | *keep* |  |  |
| DATE&TIME | MINUTE | *keep* |  |  |
| DATE&TIME | GPS TIME SET | **SET CLOCK FROM GPS** | 18 |  |
| MY POSITION | MY POSITION | *keep* |  |  |
| MY POSITION | MY POSITION LATITUDE | *keep* |  |  |
| MY POSITION | MY POSITION LONGITUDE | *keep* |  |  |
| SD CARD | MEM LIST LOAD | **MEMORY LIST LOAD** | 16 |  |
| SD CARD | MEM LIST SAVE | **MEMORY LIST SAVE** | 16 |  |
| SD CARD | MENU LOAD | *keep* |  |  |
| SD CARD | MENU SAVE | *keep* |  |  |
| SD CARD | INFORMATIONS | **CARD INFORMATION** | 16 |  |
| SD CARD | FIRMWARE UPDATE | *keep* |  |  |
| SD CARD | FORMAT | **FORMAT CARD** | 11 |  |
| SOFT VERSION | SOFTVERSION | **SOFTWARE VERSION** | 16 |  |
| CALIBRATION | CALIBRATION | *keep* |  |  |
| RESET | MEMORY CLEAR | *keep* |  |  |
| RESET | MENU CLEAR | *keep* |  |  |
| RESET | ALL RESET | *keep* |  |  |
| CERTIFICATION | CERTIFICATION | *keep* |  |  |

### APRS SETTING

| Where | Now | Proposed | Letters | Note |
|---|---|---|---|---|
| GENERAL | MODEM SELECT | *keep* |  |  |
| GENERAL | MODEM TYPE | *keep* |  |  |
| GENERAL | APRS AF MUTE | **APRS AUDIO MUTE** | 15 |  |
| GENERAL | APRS TX DELAY | *keep* |  |  |
| GENERAL | CALLSIGN (APRS) | *keep* |  |  |
| GENERAL | APRS DESTINATION | *keep* |  |  |
| MSG TEMPLATE | MESSAGE TEXT1 | **MESSAGE TEXT 1** | 14 |  |
| MSG TEMPLATE | MESSAGE TEXT2 | **MESSAGE TEXT 2** | 14 |  |
| MSG TEMPLATE | MESSAGE TEXT3 | **MESSAGE TEXT 3** | 14 |  |
| MSG TEMPLATE | MESSAGE TEXT4 | **MESSAGE TEXT 4** | 14 |  |
| MSG TEMPLATE | MESSAGE TEXT5 | **MESSAGE TEXT 5** | 14 |  |
| MSG TEMPLATE | MESSAGE TEXT6 | **MESSAGE TEXT 6** | 14 |  |
| MSG TEMPLATE | MESSAGE TEXT7 | **MESSAGE TEXT 7** | 14 |  |
| MSG TEMPLATE | MESSAGE TEXT8 | **MESSAGE TEXT 8** | 14 |  |
| MY SYMBOL | MY SYMBOL | *keep* |  |  |
| MY SYMBOL | ICON1 | **ICON 1** | 6 |  |
| MY SYMBOL | ICON2 | **ICON 2** | 6 |  |
| MY SYMBOL | ICON3 | **ICON 3** | 6 |  |
| MY SYMBOL | USER | *keep* |  |  |
| DIGI PATH | PATH SELECT | *keep* |  |  |

### APRS BEACON

| Where | Now | Proposed | Letters | Note |
|---|---|---|---|---|
| BEACON SET. | BEACON TYPE | *keep* |  |  |
| BEACON SET. | INFO AMBIGUITY | *keep* |  |  |
| BEACON SET. | INFO SPEED/COURSE | *keep* |  |  |
| BEACON SET. | INFO ALTITUDE | *keep* |  |  |
| BEACON SET. | POSITION COMMENT | *keep* |  |  |
| BEACON SET. | EMERGENCY BEACON | *keep* |  |  |
| AUTO BEACON | INTERVAL TIME | *keep* |  |  |
| AUTO BEACON | PROPORTIONAL | *keep* |  |  |
| AUTO BEACON | DECAY | *keep* |  |  |
| AUTO BEACON | AUTO LOW SPEED | *keep* |  |  |
| AUTO BEACON | BEACON DELAY | *keep* |  |  |
| SmartBeac. | SMART LOW SPEED | *keep* |  |  |
| SmartBeac. | SMART HIGH SPEED | *keep* |  |  |
| SmartBeac. | SMART SLOW RATE | *keep* |  |  |
| SmartBeac. | SMART FAST RATE | *keep* |  |  |
| SmartBeac. | SMART TURN ANGLE | *keep* |  |  |
| SmartBeac. | SMART TURN SLOPE | *keep* |  |  |
| SmartBeac. | SMART TURN TIME | *keep* |  |  |
| BEACON TEXT | STATUS TEXT SELECT | *keep* |  |  |
| BEACON TEXT | TX RATE | **STATUS TX RATE** | 14 |  |
| BEACON TEXT | BEACON FREQUENCY | *keep* |  |  |
| BEACON TEXT | STATUS TEXT1 | **STATUS TEXT 1** | 13 |  |
| BEACON TEXT | STATUS TEXT2 | **STATUS TEXT 2** | 13 |  |
| BEACON TEXT | STATUS TEXT3 | **STATUS TEXT 3** | 13 |  |
| BEACON TEXT | STATUS TEXT4 | **STATUS TEXT 4** | 13 |  |
| BEACON TEXT | STATUS TEXT5 | **STATUS TEXT 5** | 13 |  |

### APRS FILTER

| Where | Now | Proposed | Letters | Note |
|---|---|---|---|---|
| LIST SETTING | STATION LIST SORT | *keep* |  |  |
| STATION LIST | Mic-E | **MIC-E** | 5 |  |
| STATION LIST | POSITION | *keep* |  |  |
| STATION LIST | WEATHER | *keep* |  |  |
| STATION LIST | OBJECT | *keep* |  |  |
| STATION LIST | ITEM | *keep* |  |  |
| STATION LIST | STATUS | *keep* |  |  |
| STATION LIST | OTHER | *keep* |  |  |
| STATION LIST | ALTNET | *keep* |  |  |
| POPUP | BEACON | *keep* |  |  |
| POPUP | MESSAGE | *keep* |  |  |
| POPUP and 1 more | MY PACKET | *keep* |  |  |
| RINGER | TX BEACON | *keep* |  |  |
| RINGER | RX BEACON | *keep* |  |  |
| RINGER | TX MESSAGE | *keep* |  |  |
| RINGER | RX MESSAGE | *keep* |  |  |
| MSG FIL. | MESSAGE GROUP1 | **MESSAGE GROUP 1** | 15 |  |
| MSG FIL. | MESSAGE GROUP2 | **MESSAGE GROUP 2** | 15 |  |
| MSG FIL. | MESSAGE GROUP3 | **MESSAGE GROUP 3** | 15 |  |
| MSG FIL. | MESSAGE GROUP4 | **MESSAGE GROUP 4** | 15 |  |
| MSG FIL. | MESSAGE GROUP5 | **MESSAGE GROUP 5** | 15 |  |
| MSG FIL. | MESSAGE GROUP6 | **MESSAGE GROUP 6** | 15 |  |
| MSG FIL. | BULLETIN 1 | *keep* |  |  |
| MSG FIL. | BULLETIN 2 | *keep* |  |  |
| MSG FIL. | BULLETIN 3 | *keep* |  |  |

### PRESET

| Where | Now | Proposed | Letters | Note |
|---|---|---|---|---|
| PRESET1 and 4 more | PRESET NAME | *keep* |  |  |

### DISPLAY SETTING

| Where | Now | Proposed | Letters | Note |
|---|---|---|---|---|
| SQ9PD (under DISPLAY) | MEM DISPLAY | **MEMORY DISPLAY** | 14 | SQ9PD's |
| SQ9PD (under DISPLAY) | CLOCK FORMAT | *keep* |  |  |
| SQ9PD (under DISPLAY) | SWAP FINE/FAST | *keep* |  |  |
| SCOPE | SCOPE PEAK HOLD | *keep* |  |  |
| SCOPE | SCOPE PEAK TYPE | *keep* |  |  |
| SCOPE | WATERFALL AVG | **WATERFALL AVERAGING** | 19 | SQ9PD's |

### RADIO SETTING

| Where | Now | Proposed | Letters | Note |
|---|---|---|---|---|
| DIGITAL | DV DECODER | **DIGITAL VOICE DECODER** | 21 | ours |

### DISPLAY SETTING

| Where | Now | Proposed | Letters | Note |
|---|---|---|---|---|
| SCOPE | WATERFALL PEAK HOLD | *keep* |  |  |

### RADIO SETTING

| Where | Now | Proposed | Letters | Note |
|---|---|---|---|---|
| MODE FM | BUSY CH LOCKOUT | **BUSY CHANNEL LOCKOUT** | 20 | ours |
| MODE FM | VOICE LEVELER | **VOICE LEVELER** | 13 | ours |

### DISPLAY SETTING

| Where | Now | Proposed | Letters | Note |
|---|---|---|---|---|
| METER | METER LOOK | *keep* |  | ours |
| METER | C4FM PICTURE | *keep* |  | ours |
| SQ9PD (under DISPLAY) | GHOST MODE | *keep* |  |  |
| SQ9PD (under DISPLAY) | GHOST SOURCE | *keep* |  |  |
| SQ9PD (under DISPLAY) | GHOST TIME | *keep* |  |  |
| SQ9PD (under DISPLAY) | GHOST COLOR | *keep* |  |  |

## Not in this list
