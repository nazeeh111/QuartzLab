#!/usr/bin/env bash
set -euo pipefail
pin=8839261f94a1dfcab1a22040f2f8834e980793a5
dst="$1"
test ! -e "$dst"
git init -q "$dst"
git -C "$dst" fetch --depth=1 --filter=blob:none https://github.com/musithang/sdrtop.git "$pin"
git -C "$dst" sparse-checkout init --cone
git -C "$dst" sparse-checkout set crates
git -C "$dst" checkout --detach FETCH_HEAD
test "$(git -C "$dst" rev-parse HEAD)" = "$pin"
mkdir -p "$dst/crates/monas-dsp/examples"
cp bench/monas.rs "$dst/crates/monas-dsp/examples/quartzlab.rs"
cargo build --release --locked --manifest-path "$dst/Cargo.toml" --example quartzlab -p monas-dsp
"$dst/target/release/examples/quartzlab" --audit <<'CHECK'
1 1
3 1
CHECK
