# Building

Tested on a Mac with Apple silicon.

## You need

1. Xcode's command line tools (`xcode-select --install`), Python 3, and `brew install --cask gcc-arm-embedded`.
2. These files, which are not included:

| Put them in | Files | From |
|---|---|---|
| `firmware/stock/` | `FTX-1_DISPLAY_V0110.SFL`, `FTX-1_MAIN_V0113.SFL`, `FTX-1_IFDSP_V0110.SFL` | Yaesu |
| `firmware/sq9pd-v5/` | `FTX-1_DISPLAY_V0110.SFL`, `FTX-1_MAIN_V0113.SFL` | SQ9PD's Mod V5 |
| `upstream/Yaesu-FTX-1-mod/` | a clone of https://github.com/sq9pd/Yaesu-FTX-1-mod | GitHub |

3. For the IF DSP: `toolchain_gnu_macos-aarch64_xtensa-nxp_rt600_adsp_zephyr-elf.tar.xz` v1.0.1 from [sdk-ng](https://github.com/zephyrproject-rtos/sdk-ng), unpacked in `build/experimental/dv/inputs/tc/x/`.

## Build

```bash
./setup.sh      # once: Python packages and the emulator's native parts
./build.sh
```

`build.sh` decodes your files, writes the patches, starts the patched firmware in the emulator, compares its screens with the reference pictures, and only then writes the three `.SFL` files and `verification.json` to `build/`. It stops at the first thing that does not match.

After a change you meant, accept the new screens with `.venv/bin/python tools/kn0me_build.py --bless`. Look at them first. The reference pictures are for macOS; fonts render a little differently elsewhere.

The IF DSP file is only written if it is the image that was tested (`patches/kn0me/dv/dsp/tested.sha256`).

## Rules the build keeps

- The boot code with the recovery keys (0x0000-0x2B40 of the display image) is never patched.
- Every patch checks the bytes it replaces.
- The version numbers stay Yaesu's, so his own files can always be put back.

## The emulator

Open `KN0ME-FTX-1.app`, or run `.venv/bin/python emulator/webui.py --kn0me`.

It runs the real firmware of the display and the main processor. There is no radio behind it: signals and scope are made up, and the font is a stand-in for Yaesu's.
