#!/bin/sh
# Build librxcore (GNU sim/rx core + KN0ME-FTX-1 glue). Needs a C compiler.
# -O3 + LTO + flatten: helpers inline into the interpreter (~2x faster).
# CYCLE_ACCURATE: time advances by modelled RX cycles, not instructions.
# With clang, rx.profdata (profile-guided optimisation, ~30% faster MAIN;
# same C, so the same behaviour) is used when present.
#   build.sh            build librxcore
#   build.sh --train    rebuild rx.profdata from a run of MAIN, then build
cd "$(dirname "$0")" || exit 1
HERE=$(pwd)
case "$(uname)" in Darwin) EXT=dylib;; *) EXT=so;; esac
SRC="rxcore.c mem.c rx.c fpu.c reg.c misc.c err.c rx-decode.c"
FLAGS="-O3 -flto -DCYCLE_ACCURATE -fno-semantic-interposition -fPIC -shared -w -I. -I../compat"
CLANG=; cc --version 2>/dev/null | grep -q clang && CLANG=1
PROFDATA="xcrun llvm-profdata"; [ "$(uname)" = Darwin ] || PROFDATA=llvm-profdata
if [ "$1" = --train ]; then
  [ -n "$CLANG" ] || { echo "--train needs clang"; exit 1; }
  rm -rf "$HERE/pgo-raw"
  (cd src && cc $FLAGS -fprofile-generate -o "../librxcore.train.$EXT" $SRC) || exit 1
  LLVM_PROFILE_FILE="$HERE/pgo-raw/%p.profraw" ../../../.venv/bin/python train.py "$HERE/librxcore.train.$EXT" || exit 1
  $PROFDATA merge -o rx.profdata pgo-raw/*.profraw || exit 1
  rm -rf pgo-raw "librxcore.train.$EXT"
fi
PGO=; [ -n "$CLANG" ] && [ -f rx.profdata ] && PGO="-fprofile-use=../rx.profdata -Wno-profile-instr-out-of-date -Wno-profile-instr-unprofiled"
# build beside, then rename: a running emulator keeps the old file mapped
if ! (cd src && cc $FLAGS $PGO -o "../librxcore.new.$EXT" $SRC); then
  [ -n "$PGO" ] || exit 1
  echo "build.sh: this compiler refused rx.profdata; building without it (build.sh --train makes a new one)"
  (cd src && cc $FLAGS -o "../librxcore.new.$EXT" $SRC) || exit 1
fi
mv -f "librxcore.new.$EXT" "librxcore.$EXT"
