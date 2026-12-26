# `reel-cinema-plates` handbook

> The rules. Each one is stated once, here. Steps are in [`SKILL.md`](SKILL.md), planning and Blender craft in [`references/directing_playbook.md`](references/directing_playbook.md), retired ideas and versions in [`references/history.md`](references/history.md).
> **New here? Read sections 1 to 3, then section 11 for where the work stands.** Everything needed to carry on should be in this repo; if you learned it in a chat, write it here.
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
8. **Graphic-print worlds** use the toon-gouache materials, painted sky and freestyle ink in `blender_worker.py`.

**Look presets** live in [`scripts/cinema_optics.py`](scripts/cinema_optics.py): `graphic_twilight` (default), `optical_nocturne`, `noir_painted`, and `custom`, which leaves your look alone. With `exhibit_b_safe=True`, the bans for `exhibit-b` apply automatically (`venetian_drift`, room-tone hiss, stacked whooshes, hands, cute props). Render in linear, finish through AgX, and never crush highlights or subtract blues.

### What the owner has said lands, and what does not

- **Lands:** someone doing the impossible under threat (slipping or stopping bullets), 360° moves, slow time, big scale. The feeling is chills, awe and visual delight.
- **Does not:** objects alone with nothing at stake. Give a thing without people its own impossibility, scale or danger: a whale over a city, a car in mid-air.
- **As aesthetic and cinematic as possible, always.** People are beautiful by default: expressive face, graceful line, flattering light.
- **Cinematic, never AI slop.** The tells: orange against purple neon everywhere, glow on every edge, airbrushed skin and doll faces, toy-like animals, everything sharp and centred, detail with no reason to be there. The cure is restraint: one light, few colours, one accent, worn surfaces, real skin, off-centre framing, a reason for everything in shot. Beauty comes from a specific person, not from words like "stunning" or "glowing skin".
- **People must feel real, not generated.** The owner found the chosen *Monsoon* still "a bit artificial". Causes seen up close: her face is about 55 pixels wide, so the painter fills it with an average smooth one; she is dry in heavy rain; the hair follows the model's solid cap; the fast 4-step setting smooths skin. Being tested: a separate close pass on head and shoulders, set back into the frame, and the slow setting.
- **If someone has to ask what a thing is, it has failed.** The *Monsoon* water ring drew "what's that long circle thing?". Shape, material and motion must explain it at a glance.
- **Real size and sensible placing.** Bullets were called out three times: too long, too large, placed wrong. They were built 8 cm long to read on a phone, a wide lens made the near ones bigger still, and the painter turned them into shell casings. Build small things at life size, keep them away from a wide lens, name them exactly, but not under about 12 pixels or the painter cannot see them, pointing where they are going, touching what stops them.
- **Let slow time explain small things.** Never enlarge a prop so a still can explain it. Give it one unhurried moment in slow motion where the eye can follow it (owner's note).
- **A person needs a dancer's line in the grey model.** Weight on one leg, uneven arms, soft hands, flowing cloth. A mannequin stance stays a mannequin after painting.
- **Check hands and feet in a close crop of the grey model** before painting. A foot bent the wrong way came out looking like a fist. Film an action from the side where the contact shows.
- **Never drop or lose something the owner liked.** Save every good still and its scene here the day it is made.
- **Take the feeling from famous films, never the scene:** own name, characters, setting and look.

## 4. The 3D layout: what the AI will copy

1. **The AI paints exactly the shape you give it.** Four bars become a floating cage; real seats and straps become a train. Every object needs an unmistakable real silhouette.
2. **No people built from spheres and cones.** Use a real CC0 sculpted mesh (playbook 3.6).
3. **Clay is opaque.** Leave windows as open frames, and hide broken pieces until the exact impact frame.
4. **One continuous world.** An unbroken journey is one scene, taken in a single pass or in overlapping slices, never separate sets glued together.
5. **Pace the layout like the finished film.** The render keeps its speed and timing.
6. **Limit how fast pieces cross the screen.** Run `RCP_BLENDER["check_screen_motion"](pieces)` on debris, sparks and drops. Above about 4% of the picture width per frame, fine pieces start to smear. *(Evidence: one film, *Porcelain Rewind*, where detail roughly halved in those frames. Treat it as a warning.)* The remedy is slower time or a wider lens, not more prompt words.
7. **Check cheaply, in this order:** a few close-up frames of the hero (about 15 s), then the full clay strip, then frame-1 overlaps and baked physics. Only then paint look frames.
8. **Always pass explicit `--frames N --chunk-size N`** (the default is 75).

## 5. Look frames and prompts

**Look frames**
- Make them with [`scripts/look_frames.py`](scripts/look_frames.py): free on a T4, about 4 minutes each. Compare two or three seeds.
- Paint the first frame over `[clay_f0.png]` **alone**, because a second picture can pull the framing off the 3D. Add a subject sheet only when the subject must match another shot, then compare the framing with the clay.
- For long takes, paint the last frame over `[clay_fend.png, f0]` so palette and light match at both ends.
- **Show every key element in the first frame.** Anything the model has not seen, it will invent.
- Never start a beat on a frozen splash. Begin on tension just before the event, or in smooth motion.

**Prompts**
- Write 4–8 flowing present-tense sentences, most important first. The order is in playbook 2.2. The layout already directs motion, so spend words on material, light, air and sound.
- Name what can be seen. Hollow words (`cinematic`, `masterpiece`, `8k`, `epic`, `stunning`, `beautiful lighting`) are rejected by `lint_antislop_prompts()`.
- Never write `crane`, `dolly` or `pan`: the model draws the object. Rig names belong only in the `camera_motion` field.
- With people in the shot, say "Live-action 35mm film footage".
- For Wan 2.2: state what stays still, give a clear end state, and write `locked-off static frame` on static beats.
- Pass `look="custom"` when the look frames already carry the grade.

## 6. Engines

| Need | Engine | Notes |
| :--- | :--- | :--- |
| **Hero shots on a 16 GB T4 (`--high-mem`)** | `ltx25_layout` → WanGP `INT8 ConvRot` | `768×1344 @ 24fps`, no `HF_TOKEN`. Roughly 7–14 min per 121 frames, about 23 min for a 169-frame take. Long takes switch on tiled phase 2 (`VGI~`) and an end frame (`TE`) by themselves. |
| **Hero shots on `>=22 GB` (L4, A100)** | `ltx25_layout` → `ltx_pipelines.ic_lora` | `1088×1920 @ 24fps`, about 2 min per beat on A100. Needs a free `HF_TOKEN`; without one, set `RCP_LTX25_BACKEND=wangp`. Handles low memory (`--offload disk`, `--tile`) and long takes (`--chunked`) itself. |
| **Fully unrestricted licence** | `vace_depth_style` with `base_hq` | 20 steps, `CFG=5.0`, `>=22 GB`. Avoid the 1.3B model on delicate glass. |
| **Exact 3D motion, no extra weights** | `i2v_ttm`, or `i2v_ti2v_5b` with `ttm_guide` | Guides must start from rest. |
| **Pure optical showcase** | `blender_native` | Only with real CC0 scans, PBR materials and an HDRI. |
| **Quiet supporting beats** | `i2v_a14b`, `i2v_ti2v_5b` | Never the hero shot. High-noise LoRA `0.75`; keep `flow_shift=3.0` on T4; never pass `last_image` to the 5B model. |

- **Longer than one pass (217 frames):** chain beats with `hero_image: "chain_prev_last"` and `transition_in: "seamless_chain"`. The next beat starts from the raw last frame, with an 80 ms sound crossfade.
- **Frame rate:** stay at native 24 fps. Never use fractional `24→30` interpolation; only exact doubling (`16→30`) is clean. Put speed ramps in Blender.
- **T4 rules:** always `--attention sdpa`, never `--quantize-transformer`.
- **Sound:** keep the engine's own synced 48 kHz track, or layer an ACE-Step score and MOSS effects with [`scripts/soundstage.py`](scripts/soundstage.py) (`--stage score|sfx|mix`, `-14 LUFS`). Never ship synthetic sine tones, and never strip audio with `-an`.
- **Caching:** finished beats and stems are cached by content, so redoing one beat leaves the others free. After an engine or colour fix, delete the matching manifest to force a re-render.

### Building blocks for any subject

- **Time:** give everything in the scene one `SceneClock` and keep the camera on film frames. That split is what makes slow motion and bullet time.
- **Travel:** use `travel()` for orbits and spins. `keyed()` stops at every key, which reads as a stutter in a continuous move.
- **Cloth:** `ClothSheet` covers capes, flags, curtains and sails. Give it a capsule for every solid part it can touch, hips included, or it cuts through. **Bodies:** `SkinnedRig` moves anything with bones; `load_human()` fills one with a CC0 person of any age or build. **Casting:** the default is `hero_shape()`, a fit adult with clear, expressive features. The painter copies the face it is given, so set the look in the model and the description both; "calm narrow face" on an in-between model came out plain.
- **Breaking things:** `shatter()` in `scripts/shatter.py` turns any closed solid into pieces that fly on the scene clock, so a break can slow or freeze while the camera travels round it.
- **Water:** let its thickness swell and pinch, and hide it before it forms and after it bursts. An even tube reads as a hoop.
- **Before rendering:** `find_camera_hits()` lists whatever passes too close to the lens.
- **Quick first stills:** `scripts/stage_kit.py` has people in fitted clothes, ground, rods, rubble and a camera. Build two key moments as single grey frames before animating anything.
- **Start from** [`examples/kit_demo`](examples/kit_demo) (no people), [`examples/shatter`](examples/shatter) (a break) or [`examples/monsoon`](examples/monsoon) (a person). Copy the structure, never the subject.

### Keeping a subject the same

Anything seen more than once (person, animal, object, vehicle, place) goes in the manifest's `subjects` table with one fixed description and, ideally, a `sheet` image showing it from several sides. Write `{id}` in a prompt, or list it in the beat's `subjects`, and the same words go into every beat. `look_frame_brief()` lists the images and wording for painting each look frame. Every brief ends with `CINEMATIC_FINISH`, our recipe for light, colour, depth and texture; set `finish` to replace it for a drawn or graphic film. Do not name something the clay already shows as if it were extra: a sphere plus "a pale moon" gave two moons. Try the subject in cheap stills at its hardest angle and light before any video.

## 7. Checks before anyone sees it

1. **Before GPU time:** `validate_hero_sequence()` is clean, the clay strip looks right, and look frames sit well beside their anchor. A fresh reviewer who has not seen the reasoning is worth the minute.
2. **After render:** `tempo_gate.py --require-audio` passes (lurches, freezes, cadence, sound).
   Then `picture_check.py FILM --reference LOOK_FRAME --sheet look_at.png` flags sudden loss of detail, single odd frames and colours drifting from the look frame. It shows where to look; it does not judge anatomy or taste.
3. **With your own eyes:** every frame on `sheet_beats.png`, the joins on `qa/seams_audit.png`, and `qa/review_proxy.mp4` played with sound. **Passing the numbers is not the same as good:** the checks can miss a bad hand or a soft edge, so look at the fastest frames at full size.
4. **Look for:** smooth inertia, solid outlines, clean edges, clean darks, impacts in time with sound, and the idea still working with the sound off.
5. **When something is wrong,** fix the worst beat first and change one thing per retake, so you learn what worked. Pacing trims go through `edl.json --reassemble`, which costs nothing.

## 8. Colab and cloud

- Upload straight to `/content/`; missing subfolders give HTTP 500.
- On HTTP 503 (no capacity), try another GPU: A100, then L4, then T4 `--high-mem`.
- Check the log after 5 minutes. On `Connection was lost`, run `restart-kernel` and start again.
- On runs over 10 minutes, check status at least every 8 minutes and download the result at once.
- Confirm every upload and download. A dropped connection can lose a hand-off without an error.
- WanGP installs into its own Python 3.11 (`ensure_wangp_env()`); set `RCP_LTX25_PYTHON` only to manage it yourself. Blender needs Python 3.11 and `bpy==4.5.0`; pass `--fast-exit` on Linux.
- **Always stop the GPU afterwards** and confirm `Usage rate: 0.00/hr` and `Active assignments: 0` (`colab --auth=adc usage`, or `modal container list`).

## 9. Licences and boundaries

- All 17 core entries in [`license_manifest.json`](references/license_manifest.json) stay `commercial_ok: true` (today `Apache-2.0`, `MIT` and `CC0-1.0`; `BSD-3-Clause` and `OFL-1.1` are also allowed).
- `LTX-2.5` (free under $10M a year) and `WanGP` (credit on commercial resale, no reselling as a service) stay separate in `optional_community_models`. `MiniMax-H3` stays out: its licence excludes the US, EU and UK.
- The repo stays independent of `exhibit-b` and `editorial-dossier-studio`; they may use its output.

## 10. Worth trying next

Found by studying other people's work. **None of these is proven here yet.** Move one into the rules only after it wins a side-by-side test.

| Idea | Why | Source |
| :--- | :--- | :--- |
| A detail pass after the main render | Reported 1.4–2.4× more fine detail; needs 24 GB or more | [redetail](https://github.com/Bambushu/redetail) |
| Three or four takes per hero beat, keep the best | Results vary by seed | [fal guide](https://blog.fal.ai/from-clay-3d-render-to-a-real-action-short-a-3d-to-ai-pipeline-with-total-control/) |
| A new beat and look frame exactly at the impact | The model gets a sharp picture of the hardest moment | same |
| One low sun and real haze | Depth and scale for very little render time | [Higgsfield](https://higgsfield.ai/@higgsfield.studio/blogs/how-10-ai-agents-built-a-cinematic-city-in-blenderr), [cinematic-city-blender](https://github.com/Prithvi-Web/cinematic-city-blender) |
| A brief hit stop (about 0.1 s at 0.3 speed) on contact, and something new every 1–2 s | Gives hits weight and holds attention | [fight-kit](https://github.com/rogygt/fight-kit) |
| Physika for fracture and liquid in Blender 4.5 | Stable large breakages and real water | [physika](https://github.com/voyager-so/physika) |
| Soft, irregular distant shapes; no hard stripes on rock | Flat blocks and stripes get painted literally | [blockbuster-studio](https://github.com/kilo-loco/blockbuster-studio) |
| Shimmer and odd-frame checks, compared outside the repaired area | Catches flicker the current gate misses | [blender-skills](https://github.com/EL4CTEO/blender-skills), [video-director](https://github.com/win4r/video-director) |

### Borrowed craft (reviewed December 2026)

Ideas studied and restated here; no text or code was copied.

| For | Practice | Source |
| :--- | :--- | :--- |
| Products | Longer lens from further back for form, macro for one iconic detail. Dark surfaces just out of frame give bright metal its edges. Prove a moving light on three moments, never one still | [blender-commercial-director](https://github.com/Dalizi2026/blender-commercial-director) |
| Mechanisms | Parts leave and arrive in overlapping waves, never all at once. Muted, a viewer should be able to point at the frame where it locks | same |
| Passing through things | Open the gap as the camera reaches it. Keep the dark middle under half a second | same |
| Any camera move | Write the start frame, trigger, path, end frame and what becomes newly visible. No new information means no move | [generative-media-skills](https://github.com/calesthio/generative-media-skills) |
| Lenses | Distance sets perspective, the lens only crops it. For compression, move the camera back first | same |
| Light and rigging words | Say what the eye sees, not what the crew does. "Black flags" gave real flags, "window light" a window, "hangs" wires. The director now warns about these | our watch still |
| Comparisons | They are painted literally too. "A rope of water" gave real rope with bullets tied on; "thinner than a pencil" gave pencils. The director warns about these. Say what it is made of and what is not there | our *Monsoon* stills |
| Moving bodies, animals, hands | Mark foot contacts on a real clip first, then animate. Per-subject motion notes for people, animals, hands and mechanisms | [cgPilot](https://github.com/viamindev/cgPilot) (MIT) |
| Several small things in one shot | Give each its own silhouette in the clay. Teardrop rain beside bullets was painted as bullets | our *Monsoon* stills |

### Where the repo is still thin (reviewed December 2026)

In place now, for any subject: the shot kit (`scripts/shot_kit.py`), bodies (`scripts/human_body.py`), subject locks, the picture check and tests on every push. Still open:

| Gap | Next step | Source |
| :--- | :--- | :--- |
| **Large orbits round one character** | Compare our chained beats with a model made for 360 degree orbits. Wants about 48 GB, output 480x832 | [WorldCast](https://github.com/PixCtrol/WorldCast) |
| **Water, slow motion and detail** | Test the official adapters one at a time. The official copies need their terms accepted; WanGP hosts the detail one | [Lightricks](https://huggingface.co/Lightricks) |
| **Big collapses and liquids** | `shatter()` pieces do not hit each other and there is no liquid solver. Trial Physika: free, headless, Blender 4.5+, outputs Alembic and point caches. Not installed or tested here yet | [Physika](https://github.com/voyager-so/physika) |
| **Hands and faces** | No automatic check. Look at them at full size; consider a similarity score against the subject sheet | [VBench-2.0](https://arxiv.org/abs/2503.21755) |
| **Clothes and hair** | MakeHuman's guide shells work as fitted clothes; there is no wardrobe | [MPFB2](https://github.com/makehumancommunity/mpfb2) |

### Lessons that must outlive this repo

Anything useful to a different project also goes in [`carry-forward`](carry-forward), a small plugin holding settled lessons, tool verdicts and a starter for new repos. Update it whenever a general lesson is won, raise its version, and save it to the owner's account again. The owner should never pay for the same lesson twice.

## 11. Where the work stands (26 December 2026)

Update this section at the end of every working session.

- **Current film: *Monsoon*** ([`examples/monsoon`](examples/monsoon)), 15 s. A dancer in a saffron rain cape slips a flight of bullets in a flooded lantern street; her spin sweeps the rain into a ring of water that catches the rest.
  - Done: movement, camera, moving grey preview, first colour still. Her face is settled (see the description in the look briefs: a specific woman, freckles, uneven fringe, unpainted lips). The still of her stopping the bullets works: knee-length cape, wrap dress, a floating stream of clear water. The chosen picture is `examples/monsoon/stills/stopping_the_bullets.jpg`; use it as her reference.
  - Next: choose colour stills for the four key moments (frames 24, 104, 308, 361), show them, then render the video in chained beats on Colab.
- **Next film: *Iron Kick*** ([`examples/iron_kick`](examples/iron_kick)). The owner asked for a scene with the spirit of *Shaolin Soccer*: impossible kung fu football, awe and then a laugh. Two grey key moments are built and being painted.
- **After that: *First Flight*.** The owner asked for the spirit of Superman's first flight. Ours: a salt farmer on a mirror-like salt flat at dawn crouches, fails once, then the shallow water leaps away around her and she tears up through the cloud into silence and sunlight, laughing. No cape, no emblem. Two grey moments are built and being painted ([`examples/first_flight`](examples/first_flight)). First paintings: the joy lands, but the water was painted as a salt crust and the clouds as snow. Both need softer, thinner shapes.
- **Range test:** the same tools gave strong first stills of a whale over a city, floating islands and a dune jump. The exploded watch works once the prompt lists each layer in order; its numerals are still scrambled. Scenes and stills are in [`examples/range`](examples/range). The owner cares about the whale: a leaner, larger version is being painted.
- **Unfinished comparison:** decoder and frame-rate options for sharper fast motion. One of four clips is done.
- **Budget:** the owner approved up to 1,000 Colab units for improving the work. Always stop the GPU afterwards.
