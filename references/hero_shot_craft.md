# What makes a hero shot extraordinary

Researched December 2026: camera and time, attention, light, sound. Many trade sites could only be read as search extracts, so numbers marked * are our own arithmetic or starting values to try, not published facts.

## Time and camera

1. **Real speed first, then the drop.** 0.7 to 1.5 s at normal speed, fall at least 10 times slower within 10 to 16 frames, leave in 4 to 8.* Slow motion alone is pleasant but lowers excitement; the thrill is the contrast. *Monsoon* starts at half speed and only reaches full speed in its last second: that is its biggest weakness.
2. **Give the camera its own clock.** Calm in the freeze (4 to 8 degrees a second*), quick in the action (30 to 40*). Constant turning feels like a turntable. The camera should be calmer than the hero.
3. **Turning limit for a clean picture at 24 fps*:** about 46 degrees a second at 24 mm, 32 at 35 mm, 22 at 50 mm, 13 at 85 mm.
4. **Change shot size inside the take,** wide to close, as *300*, *Sherlock Holmes* and *Gravity* did.
5. **Move the point the camera circles.** Aim at the next thing that matters, 4 to 8 frames early.*
6. **Let one thing move freely in the frozen world.** Every fast thing needs its own clock: at 1/8 speed a bullet still crosses 1.6 m a frame.*

## Holding a viewer on a phone

1. **Two-second test:** muted and thumb-sized, are the hero, the danger and the motion all visible? Meta counts skips in the first seconds.
2. **Eyes go to the centre first,** then to moving people. Off-centre framing is for after the first second, and not for the peak.
3. **Size needs a scale cue** (a person, a window) and a slow reveal: awe is weaker on a flat screen.
4. **The last third needs the cleanest work.** People spot AI more easily the longer they watch; broken physics and too-perfect surfaces give it away.
5. **Echo the first picture in the last,** so a replay feels continuous.
6. **Label it as AI** where the platform asks. Meta's policy (December 2026) stops recommending unlabelled realistic AI video. Check the current rule before posting.

## Light and finish

**Most of the AI look came from the light in our own layout, not from the finish.** The video model copies the light it is given.

1. **An edge light that travels with the camera,** on the far side of the hero, cooler and brighter than the face: `stage_kit.edge_light(eyes, aims, only)`. It lights the hero's objects only and sizes itself to them, from a watch to a whale; pick a warm `color` for low sun.
2. **Lamps are hot in the middle, darker at the rim, and unequal.** Now built into every glowing thing in the layout. Keep `glow` near .10: at .16 lamps clip to flat pale discs. Give round things 40 sides.
3. **Keep clothes and background apart in colour or brightness.** Teal on a teal sky sinks. Not yet changed in *Monsoon*.
4. **Rain obeys slow time.** A streak is about 13 cm at real speed, times the speed of time; nearly frozen drops are round.
5. **Finish for phones:** `bash scripts/phone_finish.sh in.mp4 out.mp4`: slight wet-air glow, faint red halation round small lights only, no grain. The first version was tuned at night and turned bright skies and sand reddish; test every finish on a daylight picture too. In our simulated upload 0 to 1% of fine grain survived, and it cost six times the file size.
6. **Never cross-fade frames for slow motion** (`hero_director.py` still does): it doubles edges. Make real in-between frames.
7. Untested: the official LTX-2.5 SDR-to-HDR adapter (softer highlights; needs the owner to accept a licence).

## Sound

1. **Thin the sound, do not slow it.** In the hush: 2 to 4 close, real-speed sounds locked to the picture. Only the music slows.
2. **Tie the rain to the speed curve;** cut it dead, 1 to 4 frames of gap at the release, then everything back on one frame.*
3. **Give the frozen object one signature sound.**
4. **Hits start instantly:** no fade-in longer than 2 ms. **To fix in `soundstage.py`:** it fades every clip in, and its final `loudnorm` pass rides the volume and flattens the hush; use one fixed gain and a peak limiter.
5. **Mix for a phone speaker:** the snap of a hit at 1 to 4 kHz, harmonics on every thump, and listen once with everything under 250 Hz removed.

## Not found

Reliable frame timings for *The Matrix* rooftop, *Wanted* or *Shaolin Soccer*; a published ramp length; a test of wordless 15 s spectacle on phones. Do not quote numbers for these.
