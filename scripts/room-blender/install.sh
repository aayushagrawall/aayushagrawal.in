#!/bin/bash
# Copy a bake (OUT from build_room.py) into static/models/Room/, meshopt-compressing the GLBs,
# and write the numbers the site needs (light map scales, prop positions) into
# src/Application/World/roomData.ts.
#   scripts/room-blender/install.sh OUT [path to gltf-transform cli.js] [room]
# `room` is Room (today's, from build_room.py) or BuildersRoom (the preview, from builders_room.py:
# its own folder and World/buildersRoomData.ts, and the maps' WebP compression happens here).
set -e
OUT=$1
CLI=${2:-gltf-transform}
ROOM=${3:-Room}
HERE=$(dirname "$0")
DEST=$HERE/../../static/models/$ROOM
DATA=$HERE/../../src/Application/World/roomData.ts
if [ "$ROOM" = BuildersRoom ]; then
  DATA=$HERE/../../src/Application/World/buildersRoomData.ts
  python3 "$HERE/builders_finish.py" "$OUT"
fi
mkdir -p "$DEST"
cp "$OUT"/albedo.webp "$OUT"/light-night.webp "$OUT"/light-day.webp "$DEST"/
for m in room glow props; do
  if [ -f "$CLI" ]; then node "$CLI" meshopt "$OUT/$m.glb" "$DEST/$m.glb" --level high --quantize-position 16 --quantize-texcoord 16;
  else $CLI meshopt "$OUT/$m.glb" "$DEST/$m.glb" --level high --quantize-position 16 --quantize-texcoord 16; fi
done
python3 - "$OUT/room.json" "$DATA" <<'EOF'
import json, sys
d = json.load(open(sys.argv[1]))
out = {k: d[k] for k in ('lightMapIntensity', 'props', 'ball', 'polaroids', 'blocks') if k in d}
with open(sys.argv[2], 'w') as f:
    f.write("// Written by scripts/room-blender/install.sh from the bake's room.json. Don't edit by hand.\n")
    f.write('export const ROOM_DATA = ' + json.dumps(out, indent=4) + ';\n')
EOF
cat "$OUT"/room.json
ls -la "$DEST"
