# Builder's room goes live: plan

**Goal:** everyone gets the builder's room; the old room and the `?room=` switch go away.

**Spec:** [docs/specs/2026-12-30-builders-room-design.md](../specs/2026-12-30-builders-room-design.md), "When it goes live". Approved by Aayush on 31 December 2026 after trying the preview.

**Constraints:** no `?room=` leftovers in the code; the files stay in `models/BuildersRoom/` and `textures/builders-room/` (GitHub Pages caches for 10 minutes, so reusing the old names could mix two rooms for returning visitors); `build_room.py` stays, `builders_room.py` builds on it. Nothing goes to `main` before the checks pass.

- [x] **1. One room in the code.** `buildersRoomData.ts` becomes `roomData.ts`; `rooms.ts`, `NEW_ROOM` and `__aosNewRoom` go; `index.html` and `LoadingScreen.tsx` name one picture each; `install.sh` installs only this room. Remove `static/models/Room/`, `static/textures/room/` and the old `room-phone.webp` / `room-blur.webp` (the new ones take their names).
- [x] **2. Pictures.** Retake `about-room.webp`, `og-room.jpg`, the six cards in `images/og/` (the resume card says `/resume`), `docs/social-preview.png` and `docs/demo.gif`. Alt texts match what is in them.
- [x] **3. Words.** What's New, README, CLAUDE.md, the spec's status.
- [x] **4. Check.** `npm run build`; the room, loading and phone checks on the built site; no request for an old file; an old `?room=old` link still opens the room.
- [ ] **5. Live.** Merge to `main`, then the same checks on aayushagrawal.in.
