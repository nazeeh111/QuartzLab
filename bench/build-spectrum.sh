#!/usr/bin/env bash
set -euo pipefail
dst=$(cd "$1" && pwd)
test "$(git -C "$dst" rev-parse HEAD)" = 8839261f94a1dfcab1a22040f2f8834e980793a5
# Keep the wrapper outside the upstream workspace. Cargo resolves the exact
# dependency artifacts, including builds that use a separate build directory.
bridge=$(mktemp -d "${dst%/*}/spectrum-bridge.XXXXXXXX")
mkdir -p "$bridge/src"
cp bench/spectrum.rs "$bridge/src/main.rs"
cp "$dst/Cargo.lock" "$bridge/"
python3 - "$dst" "$bridge" <<'PY'
import json,sys
from pathlib import Path
src=Path(sys.argv[1])/"crates"/"monas-spectrum"
(Path(sys.argv[2])/"Cargo.toml").write_text(
    '[package]\nname = "quartzlab-spectrum"\nversion = "0.1.0"\nedition = "2021"\n'
    '[dependencies]\nmonas-spectrum = { path = '+json.dumps(str(src))+' }\n'
    'rustfft = "=6.4.1"\n')
PY
cargo build --release --offline --manifest-path "$bridge/Cargo.toml" --target-dir "$dst/target"
