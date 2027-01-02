# Craft: making the shot extraordinary

How to do it, for any subject. The rules are in the [handbook](../HANDBOOK.md), fights, great moments and sound stacks in [`film_lessons.md`](film_lessons.md), and the evidence, tools and open tests in [`evidence.md`](evidence.md). Numbers marked * are our own starting values, not published facts.

## Time and camera

1. **Real speed first, then the drop.** 0.7 to 1.5 s at normal speed, fall at least 10 times slower within 10 to 16 frames, leave in 4 to 8.* Slow motion alone is [more pleasant but less exciting](https://pmc.ncbi.nlm.nih.gov/articles/PMC6014633); the thrill is the contrast. *Monsoon* began at half speed: its biggest weakness.
2. **Start slow time just after the hit.** Freeze earlier and it looks like a near miss.
3. **Give the camera its own clock:** calm in the freeze (4 to 8 degrees a second*), quick in the action (30 to 40*). The camera is calmer than the hero. Clean turning limit at 24 fps*: about 46 degrees a second at 24 mm, 32 at 35 mm, 22 at 50 mm, 13 at 85 mm.
4. **Change shot size inside the take.** In a full circle, spiral: wide while the hero faces away, mid-thigh or closer as the face arrives, hold about two seconds. Ease in; a rush at a face smears.
5. **Move the point the camera circles:** aim at the next thing that matters, 4 to 8 frames early.*
6. **Everything freezes together,** dust, cloth, hair and rocks, with a tiny drift that keeps it alive. One thing may move freely; it needs its own clock. Plan two or three new things to discover in a long freeze.
7. **Write every camera move down:** start, trigger, path, end, and what becomes newly visible. Nothing new, no move. Distance sets perspective; the lens only crops.
8. **Never cross-fade frames for slow motion** (`hero_director.py` still does): it doubles edges. Render real in-between frames.

## Cause, hit and reaction

- **A struck thing moves at once.** A pause of [2 to 3 frames](https://pmc.ncbi.nlm.nih.gov/articles/PMC6634668) breaks the link between cause and effect. **A surprised person cannot:** [the blink comes first, then head, arms, legs](https://en.wikipedia.org/wiki/Startle_response).
- **The world answers every hit:** light or shadow first, then air and dust, then a body. Marks stay to the last frame. The miss test: take the cause away; if the dust still jumps, it was fake.
- **Plan an action backwards from contact (C):**

| World frame | A leaping kick |
|---|---|
| C−20 to C−13 | Last step and crouch; it gives the weight |
| C−12 to C−5 | Rise: hips, then knee, then foot |
| C−4 to C−1 | Leg snaps out, top speed at C−1 or C |
| C | Contact, both shapes readable, the ball already flattening |
| C+1 | Flattest; deep slow time begins |
| After the hold | Full speed again in 4 to 8 frames; the ball in 2 to 3 |
| Next 14 to 24 | Recoil and landing. Never cut this short, never stop dead |

- **Flight is physics:** 16 frames in the air lifts the hips about 0.54 m, 19 about 0.78. Never slide a body sideways to buy time. Recorded kicks slow down before contact; retime them.
- **The dead stop (for a laugh):** the stopper moves into the path first, so it is theirs, not luck. The object is still within 3 frames; cloth and dust arrive late; 8 to 12 frames of nothing; then they go on as before.
- **Fail the rough 3D if** the contact misses by 1 cm or sinks 2, the struck thing moves before C or later than C+1, top speed is over 2 frames before C, hips leave the gravity curve by 3 cm, or nothing at all moves for 8 screen frames.
- **Size changes speed.** Movement time goes with the [square root of size](https://www.oreilly.com/library/view/visual-effects-society/9780240812427/18_Appendixa.xhtml): a 30 cm animal moves in about 0.4 of a person's time, a 6 m creature in about 1.9.* Ears and eyes lead, tail last. A car body rolls 2 to 4 frames after the hit.

## Every subject has a "face"

One part carries the shot: a face, a dial, headlamps, an animal's eyes. **At least 96 pixels tall in the video model's picture whenever it is seen; 128 wide when it matters, near 170 at the great moment.*** If it must be exact, like a logo, never let AI draw it.

| Subject | Its "face" | Best route |
|---|---|---|
| Product, watch, shoe | Logo, dial, main edge | All Blender |
| Vehicle | Lamps, badge, body line | All Blender; AI for smoke and dust |
| Building, street, room | Doorway or landmark, and a figure for scale | All Blender |
| Wild nature | The one feature that shows size | AI over our layout, or real footage |
| Animal | Eyes and head | AI over our layout, with a close moment |
| Person | Face, then hands | AI for the person, Blender for exact props |

Products: a longer lens from further back, macro for one iconic detail, dark surfaces just out of frame to give metal its edges. Mechanisms: parts leave and arrive in overlapping waves, and a viewer should be able to point at the frame where it locks.

## Casting

1. Write different **people,** not seeds of one text: age, face shape, hair, build, clothes, one memorable feature. Same framing, light and lens.
2. The owner picks the best of four, repeatedly, "none of these" allowed. No beauty score: they [mix up attractiveness and quality](https://arxiv.org/pdf/2610.28195).
3. Stress-test the favourite in the film's light and size: front, three-quarter, profile, calm, effort.
4. Fix a reference set from the **original** face, and one 50 to 80 word description used unchanged everywhere. Neighbouring key pictures get different expressions, or the acting goes stiff.

## Light and finish

1. **Most of the AI look came from the light in our own layout.** The video model copies it.
2. **The main light stays where it is while the camera circles,** so the bright side of the face changes; only a faint edge light may travel. Check the face at four angles before filming.
3. Face toward a large soft light, the harder light behind: `face_light()`, `edge_light()`. A longer lens (85 mm) for faces. Clothes apart from the background in colour or brightness.
4. Lamps are hot in the middle, darker at the rim, and unequal; `glow` near .10. Round things get 40 sides. One low sun and real haze give depth and scale for almost nothing.
5. Rain obeys slow time: a streak is about 13 cm at real speed, times the speed of time; nearly frozen drops are round.
6. `phone_finish.sh`: slight glow, faint red halation round small lights, no grain (0 to 1% survives an upload). Test a finish on night **and** daylight. Agree it with the owner on one finished frame before filming.

## Holding a viewer on a phone

1. **Two-second test:** muted and thumb-sized, are the hero, the danger and the motion all visible?
2. Eyes go to the centre first, then to moving people. Off-centre framing is for after the first second, and not for the peak.
3. Awe needs something vast that [does not fit what we know](https://pmc.ncbi.nlm.nih.gov/articles/PMC9992215/), a scale cue and a slow reveal. One thing nobody has seen before.
4. The last third needs the cleanest work: people spot AI [more easily the longer they watch](https://openaccess.thecvf.com/content/CVPR2026W/APAI/html/Davodi_Perceptual_Judgments_of_Video_Authenticity_An_Examination_of_Viewing_Duration_CVPRW_2026_paper.html).
5. Echo the first picture in the last, so a replay feels continuous.
6. Label it as AI where the platform asks; check the rule that day.

## Sound

1. **Thin the sound, do not slow it.** In the hush: 2 to 4 close, real-speed sounds locked to the picture. Only music slows.
2. Cut the hush dead, leave 1 to 4 frames of nothing at the release, then everything on one frame.*
3. Give the frozen object one signature sound.
4. Phone speakers: the snap of a hit at 1 to 4 kHz, something above every thump; listen once with everything under 250 Hz removed, and once on a real phone.
5. One file at −14 LUFS, quiet freeze, loud hit: [Instagram evens loudness out, TikTok and Shorts mostly do not](https://github.com/shortformkit/short-form-video-delivery-2026).

**Not found anywhere:** frame timings for *The Matrix* rooftop, *Wanted* or *Shaolin Soccer*; how long a slow hold should last. Do not quote numbers for these.
