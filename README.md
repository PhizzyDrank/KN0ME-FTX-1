# KN0ME-FTX-1

Unofficial firmware for the Yaesu FTX-1, built on [SQ9PD's Mod V5](https://github.com/sq9pd/Yaesu-FTX-1-mod), and the emulator it is tested in.

**Just want it on your radio?** Use the [web patcher](https://phizzydrank.github.io/fine-firmwares/). This repository is the source.

![Main screen](docs/pictures/band-map.png)

| | |
|---|---|
| ![The ten looks](docs/pictures/looks.png) | ![PHOSPHOR](docs/pictures/phosphor.png) |
| ![TUNDRA](docs/pictures/tundra.png) | ![Bar meters](docs/pictures/meter-bar.png) |

## What it adds

- Bar, curve and digit meters with peak hold; volts, amps and temperature in the top bar
- Ten looks of the whole screen, dark and light; each can be customized and keeps its changes
- The received audio as a picture in the filter's place
- FUNC as a full-screen list; values change in their row
- A strip under the scope that shows what each part of the band is for
- Busy channel lockout and a voice leveler in FM and C4FM
- DMR, NXDN and P25 receive (experimental)
- Receive on 174-400 and 470-1,392 MHz, without the cellular bands

The whole list: [docs/FEATURES.md](docs/FEATURES.md).

## Before you flash

Use at your own risk. Read [docs/RECOVERY.md](docs/RECOVERY.md) first and back up your memories and settings. The mod can transmit outside the ham bands; staying where you are licensed is up to you.

## Build it

You bring Yaesu's and SQ9PD's files; none are included. See [docs/BUILDING.md](docs/BUILDING.md).

```bash
./setup.sh
./build.sh
```

Nothing here talks to the radio to flash it. The build ends with three files for an SD card.

## What is where

| Folder | What |
|---|---|
| `patches/kn0me/display` | The screen: C and ARM assembly |
| `patches/kn0me/dv`, `dmr` | Digital voice receive and the voice leveler, for the IF DSP |
| `tools` | The build. `tools/dev/make_*.py` write the patches |
| `emulator` | The radio's display and main processor on a computer; `KN0ME-FTX-1.app` opens it on a Mac |
| `tools/usb` | Memories, settings and live control of a real radio over USB; `FTX-1 USB.app` |

## Credits

By KN0ME and Claude. Built on the work of:

- [SQ9PD](https://github.com/sq9pd/Yaesu-FTX-1-mod): Mod V5, the base of this firmware
- [BD8DIN and VE2TMQ](https://github.com/ve2tmq/ftx1_firmware): the display emulator this one started from
- [Nikolay-Kha](https://github.com/Nikolay-Kha/ft710-internals): Yaesu's firmware file format
- The GNU simulator: the RX processor core

## Licence

[GPL-3.0](LICENSE), as the emulator it builds on. It covers what is in this repository, not Yaesu's or SQ9PD's firmware. The Roboto font has its own licence, beside it. Not affiliated with Yaesu.
