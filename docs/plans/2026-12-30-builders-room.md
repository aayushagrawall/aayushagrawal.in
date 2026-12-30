# Builder's room: build plan

**Goal:** build the approved room behind `?room=new`, with today's room unchanged for everyone else.

**Spec:** `docs/specs/2026-12-30-builders-room-design.md`

**How:** a new Blender script builds on `build_room.py` (unchanged but for an optional `margin` in `bake_into`) and bakes into its own folder. The site picks one room at load time; `World/rooms.ts` is the only place that knows which.

## Constraints

- Room files 1.5 MB at most in total; a visitor downloads one room only, preloads included.
- Three.js r137, baked light only, generic objects, open-licence fonts.
- No test suite here: each task ends with a build or a browser check.

## Likely to go wrong

- Wall items floating in view when the camera looks in through the right wall.
- Clicking a polaroid also sending the camera back to the room view.
- A polaroid tapped on a phone before Lite has ever been opened.
- Desk items placed by ray-casting (frame, can, lamp, sign) landing on the new objects.
- `?room=new` preloading one room and loading the other.

## Tasks

- [x] **1. Artwork.** `scripts/room-blender/builders_textures.py FONT_DIR`: pegboard, whiteboard, notebook and rug into `scripts/room-blender/textures/`; `window-{day,sunset,night}.webp` into `static/textures/builders-room/`.
- [x] **2. The room.** `scripts/room-blender/builders_room.py preview|bake`, same arguments as `build_room.py`. Meshes: `room`, `right_wall` (hung items), the existing props, and glow parts named `neon_sign`, `led_*`, `cool_*`, `eyes`, `warm_*`. `room.json` also gets `polaroids: [{center, size, tilt}]`. `install.sh OUT CLI [Room|BuildersRoom]` picks the folder and data file.
- [x] **3. The switch.** `src/index.html` reads `?room=new|old` (kept for the visit) into `window.__aosNewRoom`, before the preloads; `NEW_ROOM` in `config.ts` reads that. `World/rooms.ts` exports `ROOM_DATA`, `ROOM_MODELS`, `ROOM_WINDOWS`. `BakedRoom` hides `right_wall` when the camera is beyond the right wall, and colours the new glow parts.
- [x] **4. Things to click and hit.** Workbench and PC in the football's boxes. Polaroids, desk view only: `projects/software`, `projects/tools`, `experience` on the monitor; GitHub in a new tab. `openPhoneLite(link?: string)` for phones.
- [x] **5. Check and document.** Everything in the spec's "Checking it", both rooms, desktop and phone; README and CLAUDE.md say how to open and rebuild the new room.
