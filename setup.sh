#!/bin/bash
# Python packages and the emulator's native parts.  Needs a C compiler (macOS: xcode-select --install).
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/pip install -q unicorn==2.1.4 capstone==5.0.9 pillow==13.0.0 pyelftools==0.33 numpy==2.5.5 dill==0.4.1
cc -O2 -shared -fPIC -o emulator/ftx1vm/native/libblockctr.dylib emulator/ftx1vm/native/blockctr.c
sh emulator/rxmain/rxcore/build.sh
echo "Ready. Now ./build.sh (docs/BUILDING.md)"
