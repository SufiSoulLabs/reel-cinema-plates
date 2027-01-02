# `reel-cinema-plates` handbook

> The rules. Each one is stated once, here. Steps are in [`SKILL.md`](SKILL.md), planning and Blender craft in [`references/directing_playbook.md`](references/directing_playbook.md), retired ideas and versions in [`references/history.md`](references/history.md).
> **New here? Read section 1, *The order of work* below it, sections 2 and 3, then section 11 for where the work stands.** Everything needed to carry on should be in this repo; if you learned it in a chat, write it here.
> When a rule changes, change it here and enforce it in code or a test where possible.

## 1. What this repo is for

**Extraordinarily beautiful, cinematic hero shots with awe-inspiring physics: 360° moves, slow time, bullet time. Pure spectacle that holds the viewer.**

- **Length:** aim for **10 seconds or more**. Shorter only when a shot is a building block for something else.
- **Screen:** a phone, held upright, `1080×1920`. Judge every shot at that size.
- **Test of success:** people marvel. If a shot feels ordinary, weightless, synthetic or familiar, it is not finished.
- **Ideas are judged by how they feel in motion**, not by how pretty one still is. Start from the instant that gives chills, then build the shot around it.
- **Range:** make wildly different worlds. Never settle into a few recycled templates.
- **Fix causes permanently:** a lesson belongs in a validator, a test or this file, not in a promise to try harder.
- **Say it plainly:** describe shots by what the viewer sees and hears, show pictures, give one clear recommendation, and say honestly when a beat needs another take.

### The order of work: one film, start to finish

Every stage ends at a gate. **Do not start the next stage until the gate is passed:** most are here because skipping them cost us a round of painting or filming. Numbers in brackets are the sections with the details.

| Stage | Do | Gate: what must be true |
| :--- | :--- | :--- |
| **1. The moment** | Say the scene back to the owner in one sentence: what happens, what it feels like, what the last second is | The owner says yes. Someone is in danger or does the impossible; objects alone have failed |
| **1b. The lead** | Three or four different leads in costume and in the film's light [4, *Casting*] | **The owner picks one,** or says to skip it. *Monsoon* skipped this without asking, and "she's not aesthetic" was the first thing said about the finished film |
| **2. Rough 3D: story and timing** | Whole film in grey, one camera, real speeds [4] | `staging_check.py` is clean: the camera's circle is felt, the danger is seen before the answer, the answer starts before the thing arrives, the face is big enough. **The owner has watched it move** and likes the timing |
| **3. Movement of bodies** | Recorded movement, joined. `movement_check.review()` on the whole run, then `movement_check.py sheet`, **every frame** | No fault left unexplained. **The owner has seen the rough leap, blow or landing** (`movement_check.py clip`: twice at real speed, then slowly) |
| **4. Layout fit for painting** | True colours, lit by the film's own light; what we follow at least 48 pixels wide, faces 96 tall and lit from the camera's side; small things life size; fists when the camera circles; both arms and legs in view at key pictures [4] | The stranger test. **Now freeze the 3D.** Any later change to a body means repainting every key picture it touches |
| **5. Key pictures** | One for the first frame, the big event, each side of an orbit, the run of whatever we follow, and the last frame [5]. The sun's place worked out per view | Each fits its layout. **All laid side by side: same ground, same light, same person.** Two rounds at most, then film |
| **6. The hardest seconds** | Film the fastest stretch alone, four times slower, from one key picture to the next [6, *Fast limbs*] | `movement_check.py sheet OUT LAYOUT FILM`: every frame agrees with its layout. Same fault twice? Change the 3D or the picture, not the words |
| **7. The whole film** | One long take with pictures pinned, then the slow stretches put in with `fast_moment.py put` | Both sides of every join looked at: same colours, no jump |
| **8. Repair** | List faults with their times, worst first; refilm only that stretch | Nothing on the list that a viewer would notice at real speed on a phone |
| **9. Finish and sound** | `lay_over.sh`, `phone_finish.sh`, sound from the picture [7] | `tempo_gate.py --require-audio` passes, and it was watched with sound |
| **10. Close** | Fetch everything, stop the GPU [8] | Film, pictures and job lists saved in the film's folder; a new lesson became a check, a test or one rule here |

Stages 2 to 4 are free and take seconds to minutes; stages 5 to 7 cost about 12 minutes of GPU for each 6 seconds tried. So the cheap stages carry the hard questions. The order is drawn from what worked and what failed on *Monsoon* and *Iron Kick*. *First Flight* will be the first film to follow it from stage 1, so correct it there.

**When something looks wrong, start here**

| You see | Usual cause | Look at, then do |
| :--- | :--- | :--- |
| A leg or arm changes in mid-air | Two recordings joined badly, or hips turned against the chest | `movement_check.review()`, every-frame sheet; fix the 3D, never the prompt |
| A limb smears or doubles in fast movement | Too fast for the video model | Film that stretch 4x slower, put it back |
| Two of something | It was named in the words although the layout shows it | Delete every mention |
| The thing we follow vanishes | Under about 48 pixels, or it leaves too fast | Camera closer, its own key picture; still lost: lay our 3D one over those frames, `lay_stretch.py` |
| The sun jumps, or there are two shadows | One light sentence used for every view | Say what the light falls on, per view |
| Extra or wrong hands | Hands open and edge-on, or hidden | Fists, or turn the body |
| A third hand, or a second arm growing out of the body, while the camera goes round | An arm points at the camera, or a sleeve shows but its hand does not. The key picture guesses, and the film keeps the guess | `arms_hard_to_read` in `scripts/skeleton.py` names the frames before anything is painted. Lay the near arm across the view and put the far one wholly behind the body (`rearm` in `examples/iron_kick/sim.py`). Change the pose while the arms are out of the picture. Then repaint the key picture and refilm |
| A person slides at a key picture | The picture sits beside its outline | `layout_fit.py`; repaint |
| A jump in colour where a slow stretch starts or ends | The two clips differ in more than colour | `fast_moment.py put` handles it; look at both joins |
| The ground or the houses change between views | Pictures chosen one at a time | Lay all key pictures side by side before filming |
| The camera move is not felt | The hero turns as well | Hold the hero still, move the world (`orbit_reads`) |
| The danger feels like an afterthought | It arrives after the person has reacted, or nothing around it reacts | `cause_first(..., arrives=)`; shadow, air and water or dust move first |
| The lead is plain or not aesthetic | Nobody chose them; light only from behind | Casting; `face_light()`; clothes that make the line of the body |
| The face goes soft or changes | Under 96 pixels tall in the film | `face_reads`; come closer, or film that stretch slowly |
| Everything looks deformed | The 3D body is not a true body, or the painter is the wrong one | The painting beside its 3D frame; then the same input through another painter |
| "What is that thing?" | Its shape does not explain itself | The stranger test, side view in clear air |
| A small prop looks huge, toy-like or lost | Close to a wide lens, or no contrast | `check_props(beside=)`; a faint glow, never a bigger prop; lay it over the film |
| A ball or prop dips or jumps in the first moments | The painted first picture has it somewhere else than the layout; the film slides it back | Compare each small thing's place with the layout; move it in the picture by hand, then film |
| An arm, ball or background melts while the camera whips round | The picture changes too much between two frames | Film that stretch 4 times slower, pinned at both ends, like a fast limb |

## 2. The quality floor

Two approved films set the minimum. New work must match or beat them.

| Floor | Sheet | What it proves |
| :--- | :--- | :--- |
| Scenic orbit (`v8.2.2`) | [`floor_v82_celadon_orbit_sheet.jpg`](references/floor_v82_celadon_orbit_sheet.jpg) (`Celadon_Pavilion_190deg_Rising_Orbit_v82.mp4`, Drive `1zYlc6JKoa4ka79RKgHiqA4CBmcufi1cl`) | 190° rising orbit, real parallax, native 48 kHz sound, no jerks or freezes |
| Kinetic one-take (`v8.4`) | [`floor_v84_one_take_bullet_sheet.jpg`](references/floor_v84_one_take_bullet_sheet.jpg) (`Twilight_NeoNoir_MileLong_Bullet_v3.mp4`, Drive `1f72SU9Er-k1ulTw6Wp5qgBSagW13G-9-`) | 7.04 s, zero cuts, clean rigid-body shatter, impacts in sync with sound |

**What every hero shot must have:**
1. **Real 3D underneath.** At least one beat uses `ltx25_layout`, `vace_depth_style`, `i2v_ttm`, 3D-guided `i2v_ti2v_5b`, or `blender_native` with real CC0 assets. A photo animated by AI never counts, and plain Python shapes never ship as the final picture. `validate_hero_sequence()` and `check_blender_primitive_slop()` enforce this.
2. **A camera or time move that breaks the axis:** 180°–360° orbit, bullet time, spiral climb, portal into a sideways arc, dolly zoom, banked flight, or a chase around a moving hero. No default push-in down a corridor.
3. **Physics you believe:** weight, inertia, contact, gravity, cause and effect. Nothing floaty, melting or frozen.
4. **Light and material you want to touch** (section 3).
5. **Sound that belongs to the picture**, kept from render to delivery.

## 3. Taste

**Look at the pictures before designing. Never work from memory.** Open the 20 approved anchors in [`references/taste_anchors/`](references/taste_anchors/) and put every look frame beside its anchor with `make_reference_comparison_strip()`.

- **Yes:** luminous, colour-bathed, three-dimensional worlds where coloured light passes through or transforms translucent, refractive or finely crafted materials (blown, stained or dichroic glass, backlit alabaster, celadon, water caustics, rain, mist, bioluminescence, silkscreen, woodblock, cyanotype, enamel), with intricate, graceful detail, organic or geometric.
- **Any subject:** nature, ocean, sky, plants, cosmos, objects, landscapes or architecture. Never only buildings.
- **Never:** bleak concrete or brutalist slabs; pitch-black or charcoal gloom; drab grey stone; flat 2D panels; chunky linocut outlines; stock-wallpaper clichés; cute miniatures (`Handmade Diorama`, `Miniature Twilight`); muddy or blurry washes (`Nocturnal Watercolor`, muddy brown).

**Making a world feel alive**
1. **Four layers of depth:** soft foreground motes, a hero with small imperfections, a midground that moves with light (ripples, caustics, mist), and a horizon or void with room to breathe. No frozen water, sky or light shafts.
2. **Real optics over plastic:** thin-film and dispersion glass, animated gobos, dynamic-paint water, lens dispersion and glow.
3. **One named light source.** State its direction, what it catches, and which areas stay dark. Dark areas keep colour.
4. **Off-centre framing** on at least two beats in three, with uneven foreground shapes and deliberate empty space. `tempo_gate.py` tracks symmetry.
5. **Materials with a past:** oxidation, damp, veins, wear, paper or ink tooth. Fine grain goes on last.
6. **Recognisable things** (a ship's bell, a lantern, an orchid, a rowboat), never vague "mystical floating rings".
7. **Contrast of energy:** a quiet tight trigger, a tactile turn, then a wide payoff.
8. **Graphic-print worlds** (woodblock, gouache, enamel): keep the grey layout plain and let the look-frame painter make the style, with the anchor as reference and its own `finish`. Brush filters in Blender were removed.

**Look presets** live in [`scripts/cinema_optics.py`](scripts/cinema_optics.py): `graphic_twilight` (default), `optical_nocturne`, `noir_painted`, and `custom`, which leaves your look alone. With `exhibit_b_safe=True`, the bans for `exhibit-b` apply automatically (`venetian_drift`, room-tone hiss, stacked whooshes, hands, cute props). Render in linear, finish through AgX, and never crush highlights or subtract blues.

### What the owner has said lands, and what does not

**Read [`references/film_lessons.md`](references/film_lessons.md) before planning a film:** what the owner's words have meant, great moments, fights, sound, and scoring a still.

- **The bar:** the four scenes the owner asked for are scenes they love (Neo and the bullets, *Shaolin Soccer*, Superman's first flight, the long bullet in *Wanted*). The job is to do each one justice: keep the feeling that made it loved, and make the scene our own. A film is not done because it is finished; it is done when it earns its place beside the original.
- **Lands:** someone doing the impossible under threat (slipping or stopping bullets), 360° moves, slow time, big scale. The feeling is chills, awe and visual delight.
- **Does not:** objects alone with nothing at stake. Give a thing without people its own impossibility, scale or danger: a whale over a city, a car in mid-air.
- **As aesthetic and cinematic as possible, always.** People are beautiful by default: expressive face, graceful line, flattering light.
- **Cinematic, never AI slop.** The tells: orange against purple neon everywhere, glow on every edge, airbrushed skin and doll faces, toy-like animals, everything sharp and centred, detail with no reason to be there. The cure is restraint: one light, few colours, one accent, worn surfaces, real skin, off-centre framing, a reason for everything in shot. Beauty comes from a specific person, not from words like "stunning" or "glowing skin".
- **If someone has to ask what a thing is, it has failed.** The *Monsoon* water ring drew "what's that long circle thing?". Shape, material and motion must explain it at a glance.
- **Real size and sensible placing.** Bullets were called out three times: too long, too large, placed wrong. They were built 8 cm long to read on a phone, a wide lens made the near ones bigger still, and the painter turned them into shell casings. Build small things at life size, keep them away from a wide lens, name them exactly, but not under about 12 pixels or the painter cannot see them, pointing where they are going, touching what stops them.
- **Let slow time explain small things.** Never enlarge a prop so a still can explain it. Give it one unhurried moment in slow motion where the eye can follow it (owner's note).
- **Never drop or lose something the owner liked.** Save every good still and its scene here the day it is made.
- **Take the feeling from famous films, never the scene:** own name, characters, setting and look.

## 4. The 3D layout: what the AI will copy

1. **The AI paints exactly the shape you give it.** Four bars become a floating cage; real seats and straps become a train. Every object needs an unmistakable real silhouette.
2. **People follow their own steps:** see *People* at the end of this section.
3. **Clay is opaque.** Leave windows as open frames, and hide broken pieces until the exact impact frame.
4. **One continuous world.** An unbroken journey is one scene, taken in a single pass or in overlapping slices, never separate sets glued together.
5. **Pace the layout like the finished film.** The render keeps its speed and timing.
6. **Limit how fast pieces cross the screen.** Run `RCP_BLENDER["check_screen_motion"](pieces)` on debris, sparks and drops. Above about 4% of the picture width per frame, fine pieces start to smear. *(Evidence: one film, *Porcelain Rewind*, where detail roughly halved in those frames. Treat it as a warning.)* The remedy is slower time or a wider lens, not more prompt words.
7. **Check cheaply, in this order:** a few close-up frames of the hero (about 15 s), then the full clay strip, then frame-1 overlaps and baked physics. Only then paint look frames.
8. **Always pass explicit `--frames N --chunk-size N`** (the default is 75).
9. **The stranger test, before any painting.** Crop each key thing in the grey frame. If a stranger could not name it, the painter will guess, and guess differently each time. The bullets, the water ring, the feet and the splash were all this one mistake. Do three things:
   - Run `RCP_BLENDER["check_props"]({"bullets": [...]}, frame)`: it flags anything too small, covered up or pointing at the lens.
   - Give small things a marker colour, `tag_clay_role(obj, "hero", tint=(.72, .34, .16))`, and tell the painter what it is. **Use the thing's true colour:** draft colours often survive ([research](references/evidence.md)). Copper bullets marked copper came out right; clear rain marked pale blue came out as glowing blue beads. Mark water light grey.
   - **Colour the big things too: each garment, skin, hair.** Left the same grey, *Monsoon*'s cape and dress were smeared into each other in three paintings running, whatever the prompt said. Tinted, they came out clean first time. Whatever is left grey, the painter guesses.
   - **True size is not enough; it must look true beside the person.** Life-size bullets 1 m from the lens, with her at 2.7 m, looked three times too big, because a painted still is sharp all over. Pass `beside=` (her head or hand) to `check_props`: it flags anything that looks over 1.5 times too big.
   - **Look at every object, not only the person.** While hands were being counted, lantern cords built as separate bars were painted as sticks, and blank eyeballs as a lost gaze. Cords are one curve; people get eyes with `look=` (a point to rest on).
   - **Right size, right place, still unseen? Check contrast, not size.** Life-size copper bullets hung exactly where they should and nobody could find them: brown on brown timber. Give a small key thing a faint light of its own (`glow=` about .05); never enlarge it.
   - Show a thing from the side where its shape reads, in clear air. Half-buried bullets seen from behind became screws and shell casings.
10. **Anything thrown is made of bits, never a skin:** water, sand, sparks, dust, snow. A smooth closed water shape was painted as glass (a tube became a pipe, a splash sheet a glass crown). Use `stage_kit.spray()`: thousands of drops and torn threads, dense where they start and ragged where they end.
11. **Backgrounds need real shapes too.** Plain boxes were painted as a different street in every picture, which would flicker in a film. Give a place its roofs, doors and windows, and a wet floor `wet=True`, so houses and reflections stay the same.
12. **Cloth is cloth, never a cone or a board.** It must collide with the real skin (rods let the legs through), feel the air (`air=`), and keep broad folds (`crisp=`). Compare three or four cuts as small quick drawings at every key moment first: a cape that was lovely in the spin hid the whole body in the duck.
13. **Cause and effect in one look.** An open palm facing a flock of stopped bullets needs no explaining; a ring of water did.

### Casting: the owner chooses, before anything is staged

The owner said the *Monsoon* lead was not aesthetic, more than once, while hands and capes were being repaired. Nobody had chosen her: a description was written and whoever came back was filmed. For every film, people or not:

1. **Paint three or four different leads,** in costume, in the film's own light, half length and large enough to judge. Different people and different clothes, not seeds of one description. **The owner picks one;** that picture is the reference for every later painting.
2. **Clothes make the line of the body.** Cloth that falls, wraps and flies reads as grace; short, stiff or boxy pieces hide it. The same goes for a car's body or an animal's coat.
3. **Light the face.** Light only from behind leaves the eyes in shadow and the face hard. Use `stage_kit.face_light()` beside `edge_light()`, in the colour of a light already in the picture, and say in the prompt where it comes from.

New after the verdict on *Monsoon*; first used on *Iron Kick*, so not proven yet.

### Staging: does it tell its story?

Every technical check had passed on a film whose story did not read. `scripts/staging_check.py` now tests both faults on the 3D, before painting:

1. **A circling camera is only felt round a still hero** (`orbit_reads`). If the hero turns too, the eye decides the hero spins and the camera stands. Hold the pose, move the world.
2. **Cause before effect** (`cause_first`). What the hero answers must be plainly visible, at least 2% of the picture's height, for 8 frames before they answer. Then the danger, the reaction, the held moment, the release.
3. **Small fast things read by what they drag,** not by being enlarged: `stage_kit.streaks()` puts a thin straight thread of torn rain, dust or air behind a bullet, ball or car, sized to the thing, and hides it close to the lens, where it looks like a stick.
4. **Show the owner the rough moving film before painting.** Movement and story are judged there, for free.
5. **The answer begins before the thing arrives** (`cause_first(..., arrives=)`). *Monsoon*'s first bullets passed her at 0.4 s and she began to duck at 0.8.
6. **The face must be big enough to draw** (`face_reads`): 96 pixels tall or more, in the video model's own picture, for half the time it is seen. Hers was about 45, and it went soft and changed. Come closer or use a longer lens; a dial or an animal's head counts as a face.

### People

The painter copies the body it is given and **invents whatever it cannot see.** Work in this order; each step has cost us a round of deformed pictures.

1. **A true body in plain colours:** [`scripts/blocks.py`](scripts/blocks.py), real hands and bare feet, each garment its own colour, clothes without folds. Tube bodies came back as deformed people ([why](references/evidence.md)). Never give LTX a block person without a painted first picture: that made a puppet.
2. **Movement from a real person.** 45 kicks, blows, flips, vaults and falls are ready: `Move("back").pose(F, t)` in [`scripts/mocap.py`](scripts/mocap.py), list and required credits in [`references/motion`](references/motion/README.md). Any BVH clip works too (`Clip`; ACCAD is CC BY 3.0). `mix` joins two for what nobody recorded, `look` turns the face to what matters. Pose by hand only what is left, with [`poses.md`](references/anatomy/poses.md) open: one long line, weight on one leg, no two limbs alike.
   **Then check the movement, not only the poses.** `movement_check.review(F, poses)` over the whole run, one step per frame: joint limits, hips against chest (no more than about 60 degrees), and a knee or elbow that changes its mind within a quarter second. *Iron Kick*'s leap went to the owner twice with legs that changed in the air. First the back leg folded, opened and folded where run met kick; then the recording's hips turned out to be back to front, so the legs swapped sides while every knee bent correctly. Both times a **sample** of frames had looked fine. Where two recordings join, let a limb make one smooth movement across the join, and check that the leg nearest the camera stays nearest.
3. **Hands from animators:** `mocap.hands(F, body, shape="open"|"loose"|"fist"|"reach")`. It also limits recorded wrists, which are often bent back double. For a flat palm to the camera, fan the fingers (`sl`, `sr`) and stand the thumb out (`tl`, `tr`, about 28), or it points at the lens and vanishes. **When the camera circles a person, close the hands into fists.** *Iron Kick*'s open hands came edge-on, and five paintings had five different wrong hands. Look at **both** hands enlarged before calling a picture good; one was missed that way and the owner found it.
4. **Face, both arms and both legs in sight of the camera, at every key picture.** *Monsoon*'s duck was seen from behind under a cape: the painter gave her three hands once and sat her up the next time, whatever the words said. So we turned her to face us and opened the cape behind her. Draw the pose from seven angles in one small sheet first (seconds), then change the turn, the camera or the clothes. A skirt that balloons or a cape that falls across the front hides limbs too. Keep whole feet inside the frame.
5. **Numbers before paint:** [`scripts/body_check.py`](scripts/body_check.py) `build` (sizes), `joints`, `balance`, `overlaps` (limbs through each other), `moving` (sliding feet). On its first run it found small hands and feet, a 37 degree ankle and a 79 degree wrist that no eye had named. The facts behind it: [`references/anatomy`](references/anatomy/README.md).
6. **Say where both arms and hands are,** also a half-hidden one, or a third may be added. One wholly behind the body is the exception: leave it out of the words and, with `draw(..., hidden=("right hand",))`, out of the stick figure. *Iron Kick*'s key picture at frame 168 said "his back to us" when the 3D showed his chest, and the stick figure drew the far arm through his body: three hands.
   - **Judge hands at full size, never on a contact sheet.** That third hand passed on small pictures; the owner saw it at once.
7. **Let the program reject first:** [`scripts/limb_check.py`](scripts/limb_check.py) compares each painting's outline with the 3D one, line by line: too many legs or arms, or a person moved from their place. It caught the three-legged picture a person had to find before. An alarm means look; a pass still gets looked at.
8. **Look enlarged, tracing every limb from the body to its end,** beside the 3D frame: `hand_check.py body` on every painting, then `sheet` for the hands ([`scripts/hand_check.py`](scripts/hand_check.py)). Count legs at the shin as well as feet: a picture with two feet and three shins went to the owner as clean, dark legs on dark water, and the owner saw it at once. Extra feet are easy to miss: two of the first new paintings had three. Paint two or three seeds; one of them is usually whole. Free fault detectors miss about two thirds of bad hands, and the owner's eye outranks all of them.
9. **Real, not generated.** A face about 55 pixels wide comes back smooth and average: cut a crop, repaint it large with a real-looking portrait as second reference, set it back with [`scripts/close_pass.py`](scripts/close_pass.py). On the crop only; on the full frame the painter pasted in a giant head. A hand under about 260 pixels gets the same, with a short hand-only text. People share the weather: soaked hair in strands, water running off the cloth. A calm face needs saying (brow smooth, lips closed), or effort is painted as worry.

## 5. Look frames and prompts

### Painting the key pictures: the recipe that works now

Painter: FLUX.2 klein 4B through [`scripts/look_frames.py`](scripts/look_frames.py), free on a T4, about a minute each.

1. **Paint the clearest view of the hero first,** in the chosen lead's face and clothes. Look at it enlarged; everything after copies it.
2. **Cut the hero out:** `layout_fit.py LAYOUT PAINTED --mask MASK --cut her.png`.
3. **Paint the other key pictures from three images,** in this order: skeleton (`skeleton.py`), layout, cut-out. Say: "refcontrol. Apply pose from image 1 with reference from image 2", then "Image 3 shows only the woman and her clothes on plain grey: take her face and clothes from it and nothing else". The skeleton needs its [add-on](https://huggingface.co/xocialize/refcontrol-FLUX.2-klein-4B-pose-lora) (Apache 2.0), given by web address in `activated_loras`. All three together put a tilted head in place where words, layout alone and layout with cut-out had straightened it. **Seen from behind, leave the skeleton out:** the cape came out better. When unsure, paint both ways.
4. **Two to four seeds each. Measure, then look.** `layout_fit.py --mask` (the head) and `overlap` in `limb_check.py` (the cape and limbs), ranked by both, then the pink outline, then every limb enlarged. Film only pictures that sit in the outline: a picture in a slightly different place makes the person slide there.
5. **A beautiful picture of another pose** is a poster, never a key picture. Keep it, and repaint.

Tested on one film. Without a person, layout and words are enough; for a thing seen more than once, use the cut-out.

**Around the recipe**
- **Light the layout itself:** `tag_clay_role(..., glow=)` for lamps, `scene["clay_sky"]` for the sky, real lamps and a sun. The video model follows the layout too.
- **Small hard things are laid over the film, never painted.** Mark them with `RCP_BLENDER["mark_overlay"]([...])`: they leave every layout, render with mode `overlay`, and go on with `scripts/lay_over.sh` before `phone_finish.sh`. For part of a film only, a ball lost as it is kicked away, use `scripts/lay_stretch.py`. Take them out of every brief too. Use it for anything under about 32 pixels and most shiny props. Hard to see on a phone? Raise the brightness (sixth value of `lay_over.sh`, 1.7 on *Monsoon*), not the size. Render fast ones with 32 samples or more, or their blur turns to dots.
- **Show every key element in the first frame.** What the video model has not seen, it invents. Never start on a frozen splash: begin just before the event.
- **Never repaint a painted picture:** crusty freckles, posterised cloth. Go back to the clay and put every wish in one brief. Changing only the light works as a second pass, but can dull metal.
- **Take out what the painter invented** with [`scripts/strays.py`](scripts/strays.py): it learns the colour, size and shape of any tinted small thing from the layout, numbers the extras, and erases the ones you name. Colourless things such as rain are beyond it.
- **When pictures stay artificial, change the painter before the wording.** After many rounds of rewording, the owner asked whether the painter was at fault. It was: from the same layout klein painted a real woman, hand and street where Qwen-Image-Edit-2511 kept the doll look ([side by side](examples/monsoon/stills/two_painters.jpg)). `"painter": "qwen"` brings the old one back.

### Words

**For the painter**
- **At most 360 words.** klein stops reading there and says nothing; a 590-word brief lost the dusk, the wet clothes and the lanterns. Light first, then the moment, the person, the clothes, the place.
- **Describe only what is inside the frame.** `out_of_picture` in `scripts/skeleton.py` lists the hands, feet and head a view cuts off; go by it, not by memory. We broke this rule and got a third hand coming out of a cape; the outline check passed it and the owner saw it. One text for several pictures: go through it once per picture. The reverse too: what must stay the same (a fringe, a scar, a badge) is written in every one.
- **Changed the layout? Reread every brief.** The words go stale silently, and the painter obeys words as well as shapes.
- **Say what a thing looks like, never by a word that is also an object, a crew job or a comparison.** "A thread of torn rain" became strings from her hands, "a rope of water" real rope, "toggle" cord ties, "fine rings in the water" rings on her fingers, "black flags" real flags, "window light" a window. `crane`, `dolly` and `pan` draw the object; rig names belong only in the `camera_motion` field. The director warns about these.
- **Describe what is there, never what you fear.** "Without stains or holes" put stains on the cape. `find_negations()` warns, and a test keeps every stored brief free of no, not, never and without.
- **Body words act on the whole pose.** "Weight on one hip" put her hand on her hip. For a pose the 3D already shows, say only where each hand is. A small detail ("a few faint freckles") is painted at full strength.
- Hollow words (`cinematic`, `masterpiece`, `8k`, `epic`, `stunning`) are rejected by `lint_antislop_prompts()`.

**For the video**
- **Describe the look; the grey film directs the motion.** Four to eight flowing sentences in the present tense on material, light, air and sound, most important first (playbook 2.2). LTX's makers say the same: no camera or timing words. Say "very slow motion" only where the grey film is slow.
- With people, say "Live-action 35mm film footage". Pass `look="custom"` when the look frames already carry the grade.
- For Wan 2.2: state what stays still, give a clear end state, and write `locked-off static frame` on static beats.

## 6. Engines

| Need | Engine | Notes |
| :--- | :--- | :--- |
| **Hero shots on a 16 GB T4 (`--high-mem`)** | `ltx25_layout` → WanGP `INT8 ConvRot` | `768×1344 @ 24fps`, no `HF_TOKEN`. Roughly 7–14 min per 121 frames, about 23 min for a 169-frame take. Long takes switch on tiled phase 2 (`VGI~`) and an end frame (`TE`) by themselves. |
| **Hero shots on `>=22 GB` (L4, A100)** | `ltx25_layout` → `ltx_pipelines.ic_lora` | `1088×1920 @ 24fps`, about 2 min per beat on A100. Needs a free `HF_TOKEN`; without one, set `RCP_LTX25_BACKEND=wangp`. Handles low memory (`--offload disk`, `--tile`) and long takes (`--chunked`) itself. |
| **Fully unrestricted licence** | `vace_depth_style` with `base_hq` | 20 steps, `CFG=5.0`, `>=22 GB`. Avoid the 1.3B model on delicate glass. |
| **Exact 3D motion, no extra weights** | `i2v_ttm`, or `i2v_ti2v_5b` with `ttm_guide` | Guides must start from rest. |
| **Pure optical showcase** | `blender_native` | Only with real CC0 scans, PBR materials and an HDRI. |
| **Quiet supporting beats** | `i2v_a14b`, `i2v_ti2v_5b` | Never the hero shot. High-noise LoRA `0.75`; keep `flow_shift=3.0` on T4; never pass `last_image` to the 5B model. |

- **One take with pinned pictures, the default for a hero shot:** 353 frames at 576x1024 on a T4 in 35 minutes, with key pictures pinned along it: `build_wangp_ltx25_job(pins=...)`, example [`one_take.json`](examples/monsoon/one_take.json). No joins, and the hero stays the same all the way round. Crop pictures to 9:16 first (`layout_fit.crop_to`), or a white line appears.
- **When one take is not enough:** chain beats with `hero_image: "chain_prev_last"` and `transition_in: "seamless_chain"`. The next beat starts from the raw last frame, with an 80 ms sound crossfade.
- **Frame rate:** stay at native 24 fps. Never use fractional `24→30` interpolation; only exact doubling (`16→30`) is clean. Put speed ramps in Blender.
- **T4 rules:** always `--attention sdpa`, never `--quantize-transformer`.
- **A hit needs a hush before it and no fade-in.** `soundstage.py` keeps both: cues start in 2 ms, and loudness is one fixed gain. Do not run `loudnorm` over a finished mix; it lifts the hush.
- **Sound:** keep the engine's own synced 48 kHz track, or layer an ACE-Step score and MOSS effects with [`scripts/soundstage.py`](scripts/soundstage.py) (`--stage score|sfx|mix`, `-14 LUFS`). Never ship synthetic sine tones, and never strip audio with `-an`.
- **Caching:** finished beats and stems are cached by content, so redoing one beat leaves the others free. After an engine or colour fix, delete the matching manifest to force a re-render.

### Building blocks for any subject

- **Time:** give everything in the scene one `SceneClock` and keep the camera on film frames. That split is what makes slow motion and bullet time.
- **Travel:** use `travel()` for orbits and spins. `keyed()` stops at every key, which reads as a stutter in a continuous move.
- **Cloth:** `ClothSheet` covers capes, flags, curtains and sails. Give it a capsule for every solid part it can touch, hips included, or it cuts through. **Bodies:** `SkinnedRig` moves anything with bones; `load_human()` fills one with a CC0 person of any age or build. **Casting:** the default is `hero_shape()`, a fit adult with clear, expressive features. The painter copies the face it is given, so set the look in the model and the description both; "calm narrow face" on an in-between model came out plain.
- **Breaking things:** `shatter()` in `scripts/shatter.py` turns any closed solid into pieces that fly on the scene clock, so a break can slow or freeze while the camera travels round it.
- **Water:** drops and torn threads, never one smooth skin (section 4).
- **Before rendering:** `find_camera_hits()` lists whatever passes too close to the lens.
- **Skirts, tunics, coat tails:** `scripts/skirt.py`, real cloth round the real body. A stiff cone let the legs poke through and the painter copied the patch.
- **Water that answers:** `scripts/water.py` gives rings and drops from footsteps; `tag_clay_role(..., wet=True)` makes a surface mirror the lights.
- **An old street:** `scripts/street.py`. Plain boxes were painted as a different street each time.
- **Quick first stills:** `scripts/stage_kit.py` (with `scripts/posed_figure.py` for the body) has people in fitted clothes, ground, rods, rubble and a camera. `dress(..., colours=...)` gives skin, hair and each garment its true colour. Build two key moments as single grey frames before animating anything.
- **Start from** [`examples/kit_demo`](examples/kit_demo) (no people), [`examples/shatter`](examples/shatter) (a break) or [`examples/monsoon`](examples/monsoon) (a person). Copy the structure, never the subject.

### Things that belong to the body
**Read positions from the body, never type them.** The bullets were meant to stop before her palm, at a point typed in by hand. The pose changed later, her hand rose, and they stopped at her elbow; every size and count check still passed. `sim.py` now saves the palm (as it does feet and head) and `world.py` reads it. The same goes for a ball and a foot, a rein and a hand, smoke and an exhaust.

### Fast limbs: film them slowly
A hand that crosses the picture in under a second smears in LTX, at normal size and at full size alike; so does a face the camera rushes at. Blender knows every moment in between, so film that stretch four times slower and put it back at full speed with [`scripts/fast_moment.py`](scripts/fast_moment.py): `plan`, `ends`, render with `slow=4`, film between the two clean pictures, `put`. On *Monsoon* the dropping hand, broken in every earlier take, came out whole with five fingers. `put` matches the colours by itself. Then look at the join: if the two versions disagree just after it, move it with `--cut`. Slow a little more than the broken stretch, and trim a stray blink at the end. Proven on a hand, a face, a whole leap and a rush up to a face. Film from one key picture to the next, so there is no extra join.

**The sun stays put while the camera goes round.** Work out from the 3D light where it is from each key picture's camera, and give each picture its own light sentence (`SUN` in [`briefs.py`](examples/iron_kick/briefs.py)). With one sentence for all, the painter put the sun behind him in every view. Never write "the sun is behind us": it paints a sun in front. Write what the light falls on, such as "warm low light falls flat on his back and on the house walls".

**What the story is about must stay big.** In *Iron Kick*'s first full take the flying ball was 10 to 20 pixels wide, LTX left it out, and a furrow dug itself across the pitch. Keep the thing we follow at 48 pixels or more of 1024 in every layout frame (the scene prints it), race the camera close behind it, and give its run a key picture of its own. Let it leave in full view: no arm in front, no camera turning away first.

### Keeping a subject the same

The picture recipe is in section 5. Anything seen more than once (person, animal, object, vehicle, place) goes in the manifest's `subjects` table with one fixed description and, ideally, a `sheet` image showing it from several sides. Write `{id}` in a prompt, or list it in the beat's `subjects`, and the same words go into every beat. `look_frame_brief()` lists the images and wording for painting each look frame. Every brief ends with `CINEMATIC_FINISH`, our recipe for light, colour, depth and texture; set `finish` to replace it for a drawn or graphic film. Do not name something the clay already shows as if it were extra: a sphere plus "a pale moon" gave two moons. The same holds for video: each mention of *Iron Kick*'s ball, even "the one and only ball", added a ghost ball. Leave it out; the layout and the key pictures carry it. Try the subject in cheap stills at its hardest angle and light before any video.

## 7. Checks before anyone sees it

1. **Before GPU time:** `validate_hero_sequence()` is clean, the clay strip looks right, and look frames sit well beside their anchor. A fresh reviewer who has not seen the reasoning is worth the minute.
2. **After render:** `tempo_gate.py --require-audio` passes (lurches, freezes, cadence, sound).
   Then `picture_check.py FILM --reference LOOK_FRAME --sheet look_at.png` flags sudden loss of detail, single odd frames and colours drifting from the look frame. It shows where to look; it does not judge anatomy or taste.
3. **With your own eyes:** every frame on `sheet_beats.png`, the joins on `qa/seams_audit.png`, and `qa/review_proxy.mp4` played with sound. **Passing the numbers is not the same as good:** the checks can miss a bad hand or a soft edge, so look at the fastest frames at full size.
4. **Look for:** smooth inertia, solid outlines, clean edges, clean darks, impacts in time with sound, and the idea still working with the sound off.
5. **When something is wrong,** fix the worst beat first and change one thing per retake, so you learn what worked. Pacing trims go through `edl.json --reassemble`, which costs nothing.

## 8. Colab and cloud

- **Use [`scripts/colab_film.py`](scripts/colab_film.py):** `rent`, `boot`, `official`, `send`, `queue`, `fetch`, `stop`. It carries the lessons below: one machine only, a timer that stops it, retries, results brought home as they finish. The worker on the machine is [`scripts/colab_jobs.py`](scripts/colab_jobs.py), which also describes a job list.
- **Never cut a command off half way.** A rental cut off early still starts and bills, without a name (`colab sessions` shows it as `[?]`). A status call cut off jams the console until `restart-kernel`; the painting carries on meanwhile.
- **Have the layouts, pictures and job lists ready before renting,** and put the next film in the queue while you look at the last one.
- Upload straight to `/content/`; missing subfolders give HTTP 500.
- Ask for a T4 `--high-mem` first: the bigger ones are usually refused, after minutes of waiting, and everything here is timed for the T4.
- **One machine for everything.** The account gets one GPU at a time and big ones are often refused, so keep the machine you get: paint the stills and render the video in the same session.
- **Every new machine has a new web address.** In a cloud session with limited network, the first upload fails with `403 ... no rule`. Ask the owner to allow that exact address and drop the old one.
- Check the log after 5 minutes. On `Connection was lost`, run `restart-kernel` and start again.
- On runs over 10 minutes, check status at least every 8 minutes and download the result at once.
- Confirm every upload and download. A dropped connection can lose a hand-off without an error.
- **WanGP is pinned** to a version proven on a T4 (`WANGP_COMMIT`). It updates almost daily, and one overnight update broke every painting. Move the pin only after a real render on the new version.
- WanGP installs into its own Python 3.11 (`ensure_wangp_env()`); set `RCP_LTX25_PYTHON` only to manage it yourself. Blender needs Python 3.11 and `bpy==4.5.0`; pass `--fast-exit` on Linux.
- **Always stop the GPU afterwards** and confirm `Usage rate: 0.00/hr` and `Active assignments: 0` (`colab --auth=adc usage`, or `modal container list`).

## 9. Licences and boundaries

- All 16 core entries in [`license_manifest.json`](references/license_manifest.json) stay `commercial_ok: true` (today `Apache-2.0`, `MIT` and `CC0-1.0`; `BSD-3-Clause` and `OFL-1.1` are also allowed).
- `LTX-2.5` (free under $10M a year) and `WanGP` (credit on commercial resale, no reselling as a service) stay separate in `optional_community_models`. `MiniMax-H3` stays out: its licence excludes the US, EU and UK.
- The repo stays independent of `exhibit-b` and `editorial-dossier-studio`; they may use its output.

## 10. How we work, and what we work with

### How we work: habits that were expensive to learn

- **Nothing counts as fixed until it works on a second, unlike subject.** After a fix, try it on [`examples/range`](examples/range) (a whale, a car on a dune, islands, a watch) or a daylight picture. The owner asked "I hope nothing is overfitting", and that test at once found four hidden assumptions: a light sized for a person, streaks sized for a bullet, a finish tuned at night, and a light that switched off the default sun. Sizes follow from the subject, never from centimetres typed in.

1. **Reach the video early.** Do not perfect stills. Many rounds went into five pictures before one second of *Monsoon* was filmed; only the film shows which faults matter. Grey stills, then painted stills, then a rough film, then fix what the film shows.
2. **Look for a ready-made free one before building.** People, props, streets and movement mostly exist already (table below). Build only what nobody offers under a licence we can use.
3. **When a picture is wrong, put it beside its 3D frame first.** Most faults were ours: tube bodies, oversized bullets, blank eyes, sticks on lanterns. If the 3D is right, swap the painter on the same input. Rewording comes last; if two rewrites fail, stop rewording.
4. **One change at a time,** same words and seeds, several pictures. One good picture proves nothing.
5. **Fix the cause for every subject.** A fix belongs in a shared tool with a test on unlike cases, not in one scene.
6. **Try variants tiny, all at once.** Four cape cuts drawn small side by side took two minutes, far less than four full renders.
7. **The owner's eye outranks every checker,** ours included. Short blunt remarks have been right each time: trace them to the cause.
8. **Show the plain 3D before painting, and say what is still weak.**
9. **Never call something fixed from a sample.** Say what was looked at: every frame, or only some. Label every comparison sheet with file names; an unlabelled one once led to the wrong picture being chosen and described.
10. **Tools made during a film go into `scripts/` with a test before the film ends.** The machine we work on is wiped.

### What we work with

Full list with licences, plus everything tried and **rejected**: [`carry-forward/.../sources.md`](carry-forward/skills/carry-forward/references/sources.md). **Read it before searching for anything.** Ideas not yet tested, and the research behind our rules: [`references/evidence.md`](references/evidence.md).

| Job | We use | Verdict |
| :--- | :--- | :--- |
| Scene, camera, physics, light | [Blender 4.5](https://www.blender.org) as `bpy` | Works. Decides everything that must be exact |
| A true body | [MPFB2 / MakeHuman](https://github.com/makehumancommunity/mpfb2) (assets CC0) | Works. Ended the deformed bodies that tube people caused |
| Real movement | [ACCAD](https://accad.osu.edu/research/motion-lab/mocap-system-and-data) (CC BY 3.0) and the clips in [`references/motion`](references/motion/README.md) | Works. Nothing drawn by hand moves like a person |
| Painting a still | [FLUX.2 klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) through WanGP | Best free painter so far. Stops reading at 360 words, sometimes adds an arm |
| Painting, second choice | Qwen-Image-Edit-2511 | Richer light, doll-like people, invents objects |
| Making the film | [LTX-2.5](https://huggingface.co/Lightricks) layout-to-render through [WanGP](https://github.com/deepbeepmeep/WanGP) | Works. Follows our 3D exactly, limbs whole, and makes sound: 5 s took 24 minutes on a T4. **Official files only:** the owner's account has access, and WanGP would fetch its author's copy, so run [`scripts/official_ltx.py`](scripts/official_ltx.py) on each new GPU before the first film |
| Holding the painter to our depth | [RefControl depth](https://huggingface.co/thedeoxen/refcontrol-FLUX.2-klein-4B-reference-depth-lora), then [Z-Image-Turbo depth](https://huggingface.co/alibaba-pai/Z-Image-Turbo-Fun-Controlnet-Union-2.1) | Untested. The depth version wants the undistilled model and about 50 steps; we use its skeleton sister at 4 steps (section 5) |
| Score and effects | [ACE-Step](https://github.com/ace-step/ACE-Step-1.5), [MOSS](https://github.com/OpenMOSS/MOSS-TTS) | Built into `soundstage.py` |
| The machine | Google Colab T4 | Works; bigger ones are usually refused |

**Practices borrowed from other people's repos and skills that changed how we work:**

| Practice | From |
| :--- | :--- |
| Sweep the 3D in zoomed tiles: recognisable, right way round, touching what it should? (our stranger test and `check_props`) | [blender-qa](https://github.com/nonsenseblue/blender-qa) |
| Judge with close crops, one feature at a time, no "looks right" | [claude-modeling-skills](https://github.com/colinurbs/claude-modeling-skills) |
| Block the shot in plain shapes, let the AI supply the look | [Blockout](https://github.com/wassermanproductions/blockout) and many makers |
| First picture must match the guide's first frame; prompts give style, not movement | [LTX's makers](https://ltx.io/blog/how-to-reduce-warble-and-ai-pattern-artifacts-in-ltx-2) |
| Mark foot contacts first, then animate | [cgPilot](https://github.com/viamindev/cgPilot) |
| No new information, no camera move; distance sets perspective, the lens only crops | [generative-media-skills](https://github.com/calesthio/generative-media-skills) |
| Hold about 0.1 s on contact; something new every 1 to 2 s | [fight-kit](https://github.com/rogygt/fight-kit) |
| Several seeds per hero beat; never animate a broken still | [fal](https://blog.fal.ai/from-clay-3d-render-to-a-real-action-short-a-3d-to-ai-pipeline-with-total-control/) |

**Agent skills worth calling:** this repo's own [`SKILL.md`](SKILL.md) to make a shot; `carry-forward` when starting any other project; `deep-research` when a fault survives three attempts (it settled whether the painter or our 3D was deforming people: both, ours first).

### Lessons that must outlive this repo

Anything useful to a different project also goes in [`carry-forward`](carry-forward), a small plugin holding settled lessons, tool verdicts and a starter for new repos. Update it whenever a general lesson is won, raise its version, and save it to the owner's account again. The owner should never pay for the same lesson twice.

## 11. Where the work stands (2 January 2027)

**Why this section exists:** so anyone, person or agent, can carry on without the chat. Update it at the end of every working session; delete what is finished.

The owner chose four films, in this order. Each folder's README holds its story and commands.

| Film | The scene it honours | State | Next |
| :--- | :--- | :--- | :--- |
| **1. *Monsoon*** ([folder](examples/monsoon)), 14.6 s | Neo stopping the bullets | Filmed whole. Owner: "a pretty good job, not a ten": she is not aesthetic, her face loses clarity, small timing errors | Film it again with a chosen lead only after these fixes work on *Iron Kick* |
| **2. *Iron Kick*** ([folder](examples/iron_kick)) | *Shaolin Soccer*: impossible kung fu, awe, then a laugh | At stage 6 to 7. All key pictures chosen ([stills](examples/iron_kick/stills)); whole film taken once; rush to his face refilmed and good | Refilm the leap with the corrected hips, film the ball's run, join, repair, finish, sound |
| **3. *First Flight*** ([folder](examples/first_flight)) | Superman's first flight. No cape, no emblem | Both key pictures work: real water, flight reads as flight | Close pass on the face, then animate |
| **4. *One Mile*** ([folder](examples/one_mile)) | The long bullet in *Wanted*: a mile through many things, slow motion, a 360 | Planned | Agree the ending with the owner, then build |

**Carry on from here, in this order:**

1. ***Monsoon* is finished for now,** with sound (`sound.json`, `mix.py`). The mix was balanced by its loudness, not by ear, so ask the owner how it sounds. The owner said to move on.
2. ***Iron Kick* is being filmed.** The owner approved its timing, dropped the casting shortlist for now, and said to finish one great film first. Follow *The order of work* from stage 6. Words: `briefs.py`. Close-ups need a head-and-shoulders reference: with a full-body one the painter zoomed out and once added a second head.
3. **Held on a second, unlike film:** the picture recipe, slowed moments, one take with pins. **Still to prove:** casting, `face_light`, `face_reads`, `arrives=`, and the enlarger test.
4. **Test the main bottleneck early in that film:** the face is drawn too small. Targets, light, casting and kick timing are in [`craft.md`](references/craft.md); open tests, in order, in [`evidence.md`](references/evidence.md). Move what works into the rules above.
5. **Craft to apply:** [`references/craft.md`](references/craft.md). First the speed curve: real speed, then the drop.
6. **Paid models.** The owner may spend up to Rs 1,000 a month. Gemini Omni Flash 1.2 repaints a whole clip; in Google Flow everyone gets 50 credits a day, and 10 s at 720p costs 30 ([Google's table](https://support.google.com/flow/answer/16526234)). Try it free first, on our own rough film. Muse Video 2 is the other candidate. Test both on the same three seconds of *Iron Kick*: test 4b in [`evidence.md`](references/evidence.md). Ask before spending.

**Always:**

- **Then:** a few random shots on subjects never tried, with little guidance. Every fault becomes a general fix.
- **When the owner names a film scene,** repeat back what happens in it, in one sentence, before building. *Curve* was built from a misread request and retired.
- **Range test** ([`examples/range`](examples/range)): whale over a city (the owner cares about this one), floating islands, dune jump and exploded watch. The dune jump proved `stage_kit.spray()` works beyond water. The watch's numerals are still scrambled.
- **GPU reality:** Colab has refused A100 and L4 and given a T4. Plan for a T4: about 70 seconds a picture once warm. In a cloud session every new GPU has a new web address the owner must allow, so finish the layouts first, then open it, set a timer that stops it, and stop it yourself when done.
- **Making effects on a T4:** `colab_film.py sound FILM/sound.json`, then `fetch OUT snd_<name> ...`. It installs itself while films are running and starts after the last one. About 2.5 minutes a sound.
- **Budget:** up to 1,000 Colab units approved.
