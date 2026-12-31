#!/bin/bash
# Your firmware files -> decoded images -> patches -> emulator -> build/*.SFL (docs/BUILDING.md)
set -e
cd "$(dirname "$0")"
PY=.venv/bin/python; D=tools/dev
mkdir -p patches/kn0me/main build
$PY tools/prepare.py
for g in freq_colors ring_colors dither caption_row multi_captions; do $PY $D/make_$g.py; done
$PY tools/light/sets.py; $PY $D/make_look_pages.py
$PY tools/build_display_payload.py
for g in meters boxes redesign names link band visual speed custom line dv safe c4fm_glyph pmg wide; do $PY $D/make_main_$g.py; done
$PY tools/kn0me_build.py "$@"
