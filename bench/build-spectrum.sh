#!/usr/bin/env bash
set -euo pipefail
dst="$1"
test "$(git -C "$dst" rev-parse HEAD)" = 8839261f94a1dfcab1a22040f2f8834e980793a5
cargo build --release --locked --manifest-path "$dst/Cargo.toml" -p monas-spectrum
libdir="$dst/target/release"
fft=("$libdir"/deps/librustfft-*.rlib)
rustc --edition=2021 -O -L "dependency=$libdir/deps" \
  --extern monas_spectrum="$libdir/libmonas_spectrum.rlib" --extern "rustfft=${fft[0]}" \
  bench/spectrum.rs -o "$libdir/quartzlab-spectrum"
