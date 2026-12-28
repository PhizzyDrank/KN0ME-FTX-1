# Read this before you flash

No warranty. A bad flash can cost you a radio.

## Before

1. Keep Yaesu's original files: DISPLAY V01-10, MAIN V01-13, IFDSP V01-10.
2. Back up memories and settings, on the SD card or over USB.
3. Try the recovery keys while nothing is wrong: power off, hold **QMB + V/M + MT**, power on and keep holding about 3 seconds. FIRMWARE UPDATE should appear. Power off again without updating.

## Flashing

1. Take the battery out and run from a DC supply. A power loss in the middle of a write is the worst that can happen.
2. Format a microSD card in the radio. Copy the `.SFL` files into its `FTX-1` folder.
3. Compare the files' sha256 with `verification.json`.
4. Hold **QMB + V/M + MT** at power-on, turn FUNC to YAESU BOOT LOADER, and mark the files.
5. Do not touch the card or the power until the radio restarts.

The parts belong together: flash all of them from the same build.

## If it goes wrong

| What you see | Do this |
|---|---|
| It starts, but the screen is wrong or it crashes later | Flash Yaesu's DISPLAY V01-10, then reset |
| Black, frozen, or restarting over and over | Hold **QMB + V/M + MT** at power-on, about 3 seconds, and flash Yaesu's files |
| Settings or keys are mixed up | Going back to other firmware does not repair saved settings. Reset (hold **BACK + FINE/FAST** at power-on), then load a backup from before the trouble |
| "Broken file" | Copy the file again and check its sha256 |
| The card is not accepted | Format it in the radio |
| The boot loader never appears | Stop. Yaesu's service |

## Going back

- Set the scope colour to one of Yaesu's twelve first. With one of the newer ones saved, an older display firmware refuses to work with MAIN until a reset.
- Do not load a settings backup made with the mod into Yaesu's firmware.

## Sources

- [Yaesu's firmware update manual](https://www.yaesu.com/Files/BB2B47AE-1018-01AF-FAE48FDCB1919193/Firmware_Ver_Up_Manual_ENG_FTX-1_2511-C.pdf)
- [The recovery keys](https://github.com/iCassius/FTX-1-Firmware/issues/1)
- [WG3U's FTX-1 Firmware Workshop](https://wg3u.github.io/ftx1-workshop/)
