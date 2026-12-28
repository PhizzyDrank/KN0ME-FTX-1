"""The radio's CAT commands: what the window's Live page sets, and the list behind its command box.

Every read form here was asked of the emulated MAIN.  In a control, v stands for the
receiver (0 MAIN, 1 SUB)."""
import re

# name, what reads it, what sets it (# = the value, zero-filled to the answer's width), lowest, highest or the choices
RECEIVER = [                                                      # once for MAIN, once for SUB
    ('AF gain', 'AGv', 0, 255), ('RF gain', 'RGv', 0, 255), ('Squelch', 'SQv', 0, 255),
    ('AGC', 'GTv', {'0': 'OFF', '1': 'FAST', '2': 'MID', '3': 'SLOW', '4': 'AUTO'}),
    ('Noise blanker', 'NLv', 0, 10), ('Noise reduction', 'RLv', 0, 10), ('Auto notch', 'BCv', {'0': 'OFF', '1': 'ON'}),
    ('Narrow', 'NAv', {'0': 'OFF', '1': 'ON'}), ('Tone', 'CTv', {'0': 'OFF', '1': 'ENC', '2': 'TSQ', '3': 'DCS'}),
    ('Repeater shift', 'OSv', {'0': 'SIMPLEX', '1': '+', '2': '-', '3': 'ARS'})]
RADIO = [
    ('Mic gain', 'MG', 0, 100), ('Speech processor', 'PR0', {'0': 'OFF', '1': 'ON'}), ('Processor level', 'PL', 0, 100),
    ('AMC level', 'AO', 1, 100), ('VOX', 'VX', {'0': 'OFF', '1': 'ON'}), ('VOX gain', 'VG', 0, 100),
    ('Monitor', 'ML0', {'000': 'OFF', '001': 'ON'}), ('Monitor level', 'ML1', 0, 100),
    ('Break-in', 'BI', {'0': 'OFF', '1': 'ON'}), ('Keyer', 'KR', {'0': 'OFF', '1': 'ON'}), ('Keyer speed', 'KS', 4, 60),
    ('CW pitch', 'KP', 0, 75), ('Preamp HF/50', 'PA0', {'0': 'IPO', '1': 'AMP1', '2': 'AMP2'}),
    ('Preamp VHF', 'PA1', {'0': 'OFF', '1': 'ON'}), ('Preamp UHF', 'PA2', {'0': 'OFF', '1': 'ON'}),
    ('Dual receive', 'FR', {'00': 'DUAL', '01': 'SINGLE'}), ('Transmit on', 'FT', {'0': 'MAIN', '1': 'SUB'}),
    ('Split', 'ST', {'0': 'OFF', '1': 'ON'}), ('TX watch', 'TS', {'0': 'OFF', '1': 'ON'}), ('Lock', 'LK', {'0': 'OFF', '1': 'ON'})]
MODES = {'1': 'LSB', '2': 'USB', '7': 'CW-L', '3': 'CW-U', '5': 'AM', 'D': 'AM-N', '4': 'FM', 'B': 'FM-N', '0': 'AMS', 'H': 'C4FM-DN',
         'I': 'C4FM-VW', '8': 'DATA-L', 'C': 'DATA-U', 'A': 'DATA-FM', 'F': 'DATA-FM-N', '6': 'RTTY-L', '9': 'RTTY-U', 'E': 'PSK'}

# the command box's list: read form (empty: it has none), how to set, what it is.  v receiver, n digits
COMMANDS = [
    ('AB', '', 'AB;', 'MAIN VFO to SUB'), ('AC', 'AC;', 'ACnnn;', 'Antenna tuner; the third digit 3 starts a tune and transmits'),
    ('AG', 'AG0;', 'AGvnnn;', 'AF gain, 0-255'), ('AI', 'AI;', 'AIn;', 'Auto information: the radio reports changes by itself'),
    ('AM', '', 'AM;', 'MAIN VFO to memory'), ('AO', 'AO;', 'AOnnn;', 'AMC level, 1-100'), ('BA', '', 'BA;', 'SUB VFO to MAIN'),
    ('BC', 'BC0;', 'BCvn;', 'Auto notch'), ('BD', '', 'BDv;', 'Band down'), ('BI', 'BI;', 'BIn;', 'Break-in'), ('BM', '', 'BM;', 'SUB VFO to memory'),
    ('BP', 'BP00;', 'BPvnnnn;', 'Manual notch: BPv0 on or off, BPv1 its frequency in 10 Hz'), ('BS', '', 'BSvnn;', 'Band select'),
    ('BU', '', 'BUv;', 'Band up'), ('CF', 'CF000;', 'CFv00ab000;', 'Clarifier: a receive, b transmit; CFv01+nnnn the offset in Hz'),
    ('CH', '', 'CHn;', 'Next (0) or previous (1) memory channel'), ('CN', 'CN00;', 'CNvtnnn;', 'Tone number: t 0 CTCSS, 1 DCS'),
    ('CO', 'CO00;', 'COvtnnnn;', 'Contour and APF: t 0 contour on, 1 its frequency, 2 APF on, 3 its frequency'),
    ('CS', 'CS;', 'CSn;', 'CW spot'), ('CT', 'CT0;', 'CTvn;', 'Tone squelch: 0 off, 1 ENC, 2 TSQ, 3 DCS'),
    ('DA', 'DA;', 'DAnnnnnnnn;', 'Dimmer, in pairs: contrast, display, LED …'), ('DN', '', 'DN;', 'Frequency or channel down'),
    ('DT', 'DT0;', 'DTnnnnnn;', 'Clock: DT0 the date (YYYYMMDD), DT1 the time (HHMMSS)'), ('EO', '', 'EOvkdunnn;', 'Turn a dial'),
    ('EX', 'EX030101;', 'EXaabbccV;', 'A menu item: menu, group, item, value. The Settings page shows each one\'s number'),
    ('FA', 'FA;', 'FAnnnnnnnnn;', 'MAIN frequency, Hz, 9 digits'), ('FB', 'FB;', 'FBnnnnnnnnn;', 'SUB frequency, Hz, 9 digits'),
    ('FN', 'FN;', 'FNn;', 'Dial step: 0 normal, 1 FINE, 2 FAST'), ('FR', 'FR;', 'FRnn;', 'Receivers: 00 dual, 01 single'),
    ('FT', 'FT;', 'FTn;', 'Transmitting VFO: 0 MAIN, 1 SUB'), ('GP', '', 'GPnnnn;', 'General purpose outputs A to D'), ('GT', 'GT0;', 'GTvn;', 'AGC'),
    ('ID', 'ID;', '', 'The model: 0840'), ('IF', 'IF;', '', 'MAIN in one answer: channel, frequency, clarifier, mode, tone, shift'),
    ('IS', 'IS0;', 'ISvn+nnnn;', 'IF shift, Hz'), ('KM', 'KM1;', 'KMntext;', 'CW keyer memory 1-5'), ('KP', 'KP;', 'KPnn;', 'CW pitch: 0-75 for 300-1050 Hz'),
    ('KR', 'KR;', 'KRn;', 'Keyer'), ('KS', 'KS;', 'KSnnn;', 'Keyer speed, 4-60 WPM'), ('KY', '', 'KYtn;', 'Send a CW memory: t 0 text, 1 message; transmits'),
    ('LK', 'LK;', 'LKn;', 'Dial lock'), ('LM', 'LM0;', 'LMnn;', 'Record a voice message'), ('MA', '', 'MA;', 'Memory to MAIN VFO'), ('MB', '', 'MB;', 'Memory to SUB VFO'),
    ('MC', 'MC0;', 'MCvnnnnn;', 'Memory channel'), ('MD', 'MD0;', 'MDvm;', 'Mode: ' + ', '.join(f'{k} {v}' for k, v in MODES.items())),
    ('MG', 'MG;', 'MGnnn;', 'Mic gain, 0-100'), ('ML', 'ML1;', 'MLnnnn;', 'Monitor: ML0 on or off, ML1 its level'), ('MR', 'MR00001;', '', 'Read a channel'),
    ('MS', 'MS;', 'MSnn;', 'Which TX meter'), ('MT', 'MT00001;', 'MTnnnnntext;', 'A channel\'s name'), ('MW', '', 'MWnnnnn…;', 'Write a channel'),
    ('MX', 'MX;', 'MXn;', 'MOX; 1 transmits'), ('MZ', '', 'MZnnnnn…;', 'A channel\'s groups'), ('NA', 'NA0;', 'NAvn;', 'Narrow'), ('NL', 'NL0;', 'NLvnnn;', 'Noise blanker, 0-10'),
    ('OI', 'OI;', '', 'SUB in one answer, as IF'), ('OS', 'OS0;', 'OSvn;', 'Repeater shift: 0 simplex, 1 +, 2 -, 3 ARS'), ('PA', 'PA0;', 'PAbn;', 'Preamp: b 0 HF/50, 1 VHF, 2 UHF'),
    ('PB', 'PB0;', 'PB0n;', 'Play a voice message; transmits'), ('PC', 'PC;', 'PChnnn;', 'RF power, W: h 1 field unit, 2 SPA-1'), ('PL', 'PL;', 'PLnnn;', 'Processor level'),
    ('PR', 'PR0;', 'PRnn;', 'PR0 speech processor, PR1 parametric EQ'), ('PS', 'PS;', 'PSn;', 'Power: 0 off, 9 restart without saving'),
    ('RA', '', 'RA0n;', 'Attenuator'), ('RG', 'RG0;', 'RGvnnn;', 'RF gain, 0-255'), ('RI', 'RI0;', '', 'Status flags'), ('RL', 'RL0;', 'RLvnn;', 'Noise reduction, 0-10'),
    ('RM', 'RM1;', '', 'Meters: 1 S MAIN, 2 S SUB, 3 COMP, 4 ALC, 5 PO, 6 SWR, 7 ID, 8 VDD'), ('SC', 'SC;', 'SCvn;', 'Scan: 0 stop, 1 up, 2 down'),
    ('SD', 'SD;', 'SDnn;', 'Break-in delay'), ('SF', 'SF0;', 'SF0n;', 'What the FUNC knob does'), ('SH', 'SH0;', 'SHv0nn;', 'Filter width, by number'),
    ('SM', 'SM0;', '', 'S meter, 0-255'), ('SQ', 'SQ0;', 'SQvnnn;', 'Squelch, 0-255'), ('SS', 'SS00;', 'SS0n…;', 'Scope: speed, peak, marker, colour, level, span, mode'),
    ('ST', 'ST;', 'STn;', 'Split'), ('SV', '', 'SV;', 'Swap MAIN and SUB'), ('TS', 'TS;', 'TSn;', 'TX watch'), ('TX', 'TX;', 'TXn;', 'TX1 transmits, TX0 stops'),
    ('UP', '', 'UP;', 'Frequency or channel up'), ('VD', 'VD;', 'VDnn;', 'VOX delay'), ('VE', 'VE0;', '', 'Firmware versions: 0 MAIN'), ('VG', 'VG;', 'VGnnn;', 'VOX gain, 0-100'),
    ('VM', 'VM0;', 'VMvnn;', 'VFO (00) or memory (11) mode'), ('VS', 'VS;', 'VSn;', 'VFO in focus: 0 MAIN, 1 SUB'), ('VX', 'VX;', 'VXn;', 'VOX; on, sound can transmit'),
    ('ZI', '', 'ZIv;', 'CW zero in')]

READS = {c[1] for c in COMMANDS if c[1]} | {c[1].replace('v', r) + ';' for c in RECEIVER for r in '01'} | {c[1] + ';' for c in RADIO} \
    | {'MD1;', 'SM1;', 'SH1;', 'IS1;', 'VM1;', 'MC1;', 'DT1;', 'PR1;', 'CN10;', 'CN01;', 'CN11;', 'BP01;', 'BP10;', 'BP11;', 'CF001;', 'CF100;', 'CF101;'} \
    | {f'CO{v}{t};' for v in '01' for t in '0123'} | {f'RM{n};' for n in '012345678'} | {f'KM{n};' for n in '12345'} | {f'SS0{n};' for n in '0123456'}
TRANSMITS = re.compile(r'TX[^0]|MX[^0]|AC..[1-9]|KY.[1-9A-Z]|PB0[1-9]|VX[^0]')


def allowed(cmd, transmit):
    """None, or why this command is not sent."""
    if not re.fullmatch(r'[A-Z]{2}[ -:<-~]{0,60};', cmd):
        return 'A command is two capital letters, its digits and a ";", such as FA; or MD02;'
    if cmd[:2] == 'ZZ' or cmd.startswith('PS') and cmd != 'PS;':
        return 'Not from here: it would undo a load, or leave the radio in a service mode.'
    if re.match('EX050[3-9]', cmd):
        return 'Not from here: resets, calibration and SD card work belong on the radio itself.'
    if cmd != cmd[:2] + ';' and TRANSMITS.match(cmd) and not transmit:
        return 'That can transmit. Switch on "Allow transmitting" first.'
