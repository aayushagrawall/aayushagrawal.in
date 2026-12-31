# The builder's room: design

Status: built as a preview on 30 Dec 2026, and made the site's only room on 31 Dec 2026 after Aayush tried it. "Today's room" below is the one it replaced.

![Draft of the whole room at night](builders-room-draft-night.webp)
![Draft of the desk at night](builders-room-draft-desk.webp)

The pictures are rough Blender renders of the idea, not the site. Objects, colours and positions can still change.

## Why

The main visitor is a recruiter who gives the site a minute. The room is well laid out but reads as a sneaker fan's bedroom, and flat surfaces and boxy fabric undercut "the build is the proof" (`PRODUCT.md`). The new room should say "this person builds things" at first sight.

**Goals**
- Signs of real work in the opening view and the desk view.
- Fabric, walls, wood and light that look finished up close.
- A room that still feels like the same place.

**Not in this change:** AayushOS, Lite, the CRT model, the camera moves, and the wall outlines and positions of the bed and desk.

**It fails if** the resume gets harder to reach, a toy stops working, the download grows noticeably, or an object claims something about Aayush that isn't true.

## Approaches

| | What it is | Trade-off |
|---|---|---|
| Polish only | Same objects, better made | Safest; still says "sneakers", not "builder" |
| **Builder's room (chosen)** | Keeps the streetwear, cat and red glow, adds signs of work | More modelling and one new click behaviour |
| Bangalore student room | Balcony, monsoon, filter coffee | Most distinctive; loses most of the current look |

## The room

**Right wall** (nearly empty now)
- Wood-slat panel from the back corner to about halfway along.
- On it, a bone-coloured pegboard: screwdrivers, pliers, hammer, tape, coiled cables, parts bins, with a warm light above at night. The two skate decks move beside it.
- A slim workbench below: parts drawers, soldering iron, a circuit board on a cutting mat. This is an addition to the original pitch, because the pegboard looked stranded without it.
- A whiteboard above the clothes rack: a neural network, a falling loss curve, and a to-do list where "sleep" is unticked.

**Back wall**
- The four polaroids already drawn for the room hang on a string above the monitor, visible from the desk view.
- STAY UP becomes real neon tubing and moves right, clear of the curtain.
- COLD STATIC moves to the left wall, between the other two posters; the curtain covers it today.
- The window shows a Bangalore skyline: rain trees, a coconut palm, rooftop water tanks and an elevated metro train. Day, sunset and night versions; the rain effect stays.

**Desk** (the resume frame, internships sign, sticky note, can, lamp, phone and earbuds stay where they are)
- A small original robot, headphones on a stand, and an open notebook in place of the blank sheet.
- A PC under the desk with cool blue light, to balance the red.

**Bed and floor**
- Creased duvet, stuffed pillows, and a blanket draped over the foot of the bed.
- A slumped bean bag, hoodies with sleeves and hoods, rounder sneakers, a woven rug with a fringe.

**Surfaces:** plaster walls with slight variation, visible wood grain on the desk and floor, wear along the desk's front edge.

**Light**
- Day: a sunbeam through the window across the bed and the cat. In today's bake the window glass blocks the sun, and the sun is aimed at the left wall, which is why daylight looks flat. Both need changing.
- Night: no blotches on the walls, no burnt-out paper under the lamp, red on the left, warm light on the right, blue under the desk.

## Behaviour

- Polaroids can be clicked from the desk view only, like the phone and the earbuds. From the whole-room view a click still zooms in to the desk.

| Polaroid | Opens on the monitor |
|---|---|
| imgurr.me | Showcase, Projects: websites |
| first bot | Showcase, Projects: bots and tools |
| utsav '25 | Showcase, Experience |
| 3am commits | GitHub, in a new tab |

- On phones the monitor opens Lite, so the first three open the matching Lite page.
- Football, cat, bed, phone, earbuds, neon, rain, lamp, can, resume frame, clock and live visitors keep working. The football also bounces off the workbench and the PC.
- Nothing new moves on its own, so there is nothing to add for reduced motion.

## Constraints

- **Its own switch.** `NEXT_FOR_EVERYONE` is already on for everyone, so it can't hide this. The new room loads with `?room=new`; everyone else gets today's room. A visitor downloads only one of them, preloads included.
- **Size.** Room files total about 1.35 MB now; the target is 1.5 MB at most. About half of the 4096 px colour atlas is empty, so better packing should pay for most of the new detail.
- **Seen from the right.** The camera can look in through the right wall, which disappears. Things hung on it are solid, so they need to be a separate mesh that is hidden with it.
- **Generic objects only:** no logos or brand designs. Fonts only from the open-licence list.
- **Baked light only**, made by `build_room.py`; Three.js stays at r137.

## Left to the builder

Exact positions, colours, polygon counts, bake settings and how the atlas is packed.

## Checking it

- `npm run build`, then the opening, desk and right-hand views by day, sunset, night, asleep and in rain, on a desktop and a phone-sized screen, with no console errors.
- Every toy and click listed above, tried once in each room.
- Today's room unchanged without `?room=new`.

## When it goes live

Only on Aayush's word. Then: retake the pictures that show the room (`room-phone.webp`, `room-blur.webp`, `about-room.webp`, and the share images and demo where it appears), update the README, add a line to What's New, and remove the old room's files.
