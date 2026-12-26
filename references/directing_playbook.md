# Universal Directing, Planning & 3D Shooting Playbook (`v8.4`)

> **Use on every future shot or short film** (serene optical worlds, object rituals, kinetic chases, multi-beat narratives, or architectural/nature spectacles) alongside [`HANDBOOK.md`](../HANDBOOK.md).
> Every rule here is general-purpose and paired with enforceable checks in `scripts/hero_director.py` and `scripts/blender_worker.py`.

---

## 1. Pre-Production & Dramaturgy (Before Any Blender or Keyframe)

### 1.1 The 5-Element Scene Formula
Before writing prompts or blocking 3D sets, answer all five in one sentence each:
1. **Driving force / desire:** What wants to happen right now (a projectile reaching its mark, a reflection gathering, a lantern surfacing, a door giving way)?
2. **Resistance / obstacle:** What pushes back (distance, glass, mist, gravity, silence, time)?
3. **Space geometry:** Where things sit and which direction is progress vs. threat (screen travel axis).
4. **Controlled gaze:** The ONE focal anchor the viewer's eye lands on within `0.3s`.
5. **Editing rhythm:** Where the scene breathes, where it accelerates, where the cut lands.

### 1.2 The Three-Jobs Rule & Progressive Beats
Every beat in a sequence must do at least one job (optional manifest field `beat_job`: `emotion | action | pressure | reveal | aftermath`):
- **Advance physical action** (new event, new position, new physical state).
- **Raise pressure** (tighter framing, closer obstacle, rising stakes, louder/quieter contrast).
- **Shift emotion or reveal** (viewer understands or feels something they did not one beat ago).

"Pretty establishing shot" alone is not a job. If viewer state and physical state at the end of a beat match the start, tighten or cut it.

### 1.3 Three Concrete Details per Beat
Replace vague mood words (`"intense moment"`, `"beautiful lighting"`, `"dynamic camera"`) with three observable facts on every beat:
1. **Environmental pressure:** One physical condition shaping the space (slanted blue-hour rain on glass, curling steam, drifting mist, wet asphalt reflection, tight columns).
2. **Physical micro-action (emotion via object/body):** Never name an emotion — show its physical trace (water tension bulging before a drop falls, brass vibrating, a shadow stretching, glass micro-cracks radiating).
3. **Recurring visual or sound motif:** One perceptual hook threaded across cuts (e.g., reflected neon streak, a bell tone, a raindrop sheen, an echoing chime).

### 1.4 Cutting Order & Eye-Trace (Walter Murch Priority)
When choosing cut points across multi-beat reels and short films, prioritize in order:
1. **Emotion (51%)** — Does the cut honor the emotional turn?
2. **Story / Reveal (23%)** — Does it deliver the next visual fact cleanly?
3. **Rhythm (10%)** — Does the cut bite on a physical peak or audio beat?
4. **Eye-trace (7%)** — Where is the viewer looking at the outgoing frame's last instant? Place the incoming beat's focal anchor near that same screen region so the eye glides instead of hunting.
5. **2D Screen Direction (5%)** — Keep directional travel consistent (`screen_dir`: `left_to_right` stays `left_to_right` across consecutive cuts unless intentionally bridged by a `match_cut`, `orbit`, or overhead/head-on neutral shot).
6. **3D Space (4%)** — Respect real room/world layout.

### 1.5 Storyboard Sheet First, Energy Density & Peak vs. Final Image
- **Storyboard first:** Before opening Blender, draft a compact beat table (`Beat | Duration | Job | Framing & Move | Screen Dir | 3 Details | Audio Handoff`) and (for multi-beat films) a single rough visual board so every 3D camera choice checks against the whole arc.
- **Match cut density to energy:** Quiet/ritual moments work best as **one held, uncluttered beat**; escalating tension tightens shot size and duration; kinetic impact earns faster contrast; aftermath settles back into **one held consequence beat**. Never stack two loud kinetic bursts without a breath between them.
- **Peak vs. Final Image:** Separate the **Peak** (the single strongest visual/physical climax) from the **Final Image** (the lasting frame the viewer leaves with). On a middle beat, the end frame is a *handoff*, not a false climax.
- **Multi-block short films (`>15s`):** Group beats into `5–10s` blocks. Each block must deliver a distinct shift, and **change one audio layer** (enter/drop a music stem or diegetic layer) at block boundaries so the middle never goes numb.

### 1.6 Conveying Speed & Scale Without Camera Chaos
- **Speed comes from proximity:** Passing inches from sharp foreground geometry (pillars, neon signs, wet barriers, hanging lanterns) makes velocity visceral without whipping the camera wildly.
- **Scale comes from contrast:** Pair a tiny recognizable anchor (lone boat, brass object, doorway, droplet) against towering geometry or open negative space, with mist/haze framing depth without hiding silhouettes.
- **Dynamic trailing lag (never pin a hero to one screen corner):** Vary camera lag so a projectile or vehicle visibly surges into impact and rockets away downrange; locking a moving hero to a static corner makes fast motion feel flat.
- **Bake speed ramps in 3D, not post-hoc:** For fast → bullet-time slow-mo → fast arcs, keyframe the velocity curve directly inside Blender so kinetic contrast stays crisp without post-interpolation stutter.
- **Forward exit continuity across cuts:** Exit every chase/travel beat pointing along the incoming beat's forward travel axis (e.g., an unbroken `away_from_cam` chain) rather than turning back toward the launch point.

### 1.7 Connecting Scenes & True Unbroken One-Takes (`v8.4`)
- **One continuous 3D world beats 3 glued mini-sets:** For any continuous camera/projectile journey (`5–10s`), build **one shared Blender world at one consistent elevation** and render it as a **single-pass `ltx25_layout` one-take** (`121–217f @ 24fps`) with **bookend look references** (`f0` + style-locked `f_end` painted over `[clay_fend, f0]`) and Phase-2 spatial tiling (`tiled_phase2=True` / `VGI~` on 16GB T4, or Lightricks `--chunked` 25-frame latent carry on `>=22GB` GPUs).
- **The Greybox Contract (model real recognizable things + open windows in opaque clay):** Every object that appears during the shot must exist in the grey Blender layout with an unmistakable real-world silhouette (never abstract placeholder bars — LTX-2.5 paints clay verbatim). Because `clay_layout` renders 100% opaque matte grey, model transparent windows as **open see-through frames/mullions** so interiors stay visible before impact, and keep fractured glass shards hidden until `IMPACT` so they burst cleanly on contact rather than looking pre-cracked on frame 1.
- **Layout-to-Render prompt discipline:** Let the grey 3D layout drive camera path, placement, and timing; spend the text prompt on materials, lighting, atmosphere, and synced sound rather than fighting the clay motion.
- **Fallback chaining & intentional multi-shot cuts:** If a one-take exceeds single-pass VRAM, slice the same `.py` script with 1-frame overlap (`frame_start..frame_end`; `hero_director.py` plans this automatically, and direct `blender_worker.py` calls must pass the same `--total-frames` to every slice) and use `hero_image: "chain_prev_last"` + `transition_in: "seamless_chain"` (`80ms` audio crossfade). For narrative short films with real cuts, lock every beat's lighting by painting `Beat N f0` with `[clay_f0, b1_f0]`, keep geographic handoff explicit (outgoing landmark = incoming entry), and always inspect `qa/seams_audit.png` before shipping.

---

## 2. Keyframe & LTX-2.5 Prompt Craft

### 2.1 Painting Implied Motion Into Still Keyframes
Never write the word `"motion"` into an image-generation prompt — paint the **physical residue** motion leaves behind: directional rain streaks, water ripples, leaned banking horizon, trailing mist wake, or taut pre-impact tension.
*(Keep our Continuous-Motion Keyframe Rule: never start an AI video beat on a frozen mid-air splash crown — start on poised pre-impact tension or continuous flow.)*

### 2.2 LTX-2.5 Front-Loaded 6-Part Prose Order
LTX-2.5 weights earliest tokens most heavily. Write **one flowing 4–8 sentence present-tense paragraph** (no tag soup, no numbered `Shot 1:` lists, no literal homonym words `crane`/`dolly`/`pan`) in this order:
1. **Shot scale, angle & visual style** (*"Low-angle medium tracking shot painted in luminous twilight..."*)
2. **Scene & motivated light** (ONE primary source + direction + what stays richly dark/colored)
3. **Hero subject & material history** (wear, patina, translucency, wetness — never spotless plastic)
4. **Single chronological action + explicit end state** (*"glides smoothly across... ending as..."*)
5. **Camera motion relative to subject** (describe what the viewer's perspective does without homonym rig words; on `static` beats explicitly state `"locked-off static frame, camera remains completely unmoving"`)
6. **Native soundscape & audio continuity** (explicit ambient & Foley sounds + whether music/ambience carries or drops across cuts)

### 2.3 Single-Beat 3D vs. Native Multi-Shot
- **Hero 3D spectacle beats:** Always render one beat per Blender `clay_layout` trajectory so camera geometry locks 100% pixel-for-pixel.
- **Supporting transitions (optional):** When an LTX-2.5 beat doesn't need strict 3D camera locking, native multi-shot prose supports 2–3 connected cuts in one paragraph by naming each transition (`"A hard cut transitions to..."`, `"A match cut connects..."`), re-establishing framing and subject, and stating audio continuity across the cut.

---

## 3. Headless Blender 4.5 3D Shooting & Physics Discipline

### 3.1 Physics-First Camera & Hero Motion
- Prefer physics- or spline-derived trajectories over linear hand-keying:
  - Static-target sweeps → `rig_bullet_time_orbit()`, `rig_dolly_zoom()`, `rig_keyhole_portal()`, `rig_pano_360_pan()`
  - Constant-speed free flight → `rig_fpv_spline()` (centripetal Catmull-Rom + arc-length sampling + smoothed roll)
  - Tracking a moving hero (projectile, vehicle, bird, boat, falling object) → **`rig_chase_follow()`** (trailing offset in local travel frame + lateral-acceleration banking + lead look-ahead + optional organic operator breath)
- **Pivot fast if a hero looks stiff:** If a rigged limbed character reads like a stiff puppet in clay preview, pivot the framing, silhouette, or hero vehicle/object before spending GPU time painting keyframes.

### 3.2 Night & Dusk Lighting Rule
At night or twilight, **practical lights light the scene, not the sky**: street lamps, lanterns, lit windows, neon signage reflections on wet surfaces, and subtle tinted atmospheric mist. Keep shadow floors colored and luminous (indigo, teal, oxblood, slate) — never pitch-black voids.

### 3.3 Rigid-Body & Shatter Pre-Flight ("Natural, Not Popcorn")
Whenever a shot breaks glass, shatters props, or drops rigid bodies in headless Blender:
1. **Apply unit scale** (`transform_apply(location=False, rotation=True, scale=True)`) on every rigid body and assert non-overlapping start states with **`check_scene_obb_overlaps()`** / **`check_obb_overlaps()`** (`scripts/blender_worker.py`). *(Never trust `BVHTree.overlap` alone — it misses aligned/coplanar overlaps that make walls or fractured panes explode on frame 1!)*
2. **Bake before reading:** Run `bpy.ops.ptcache.bake_all(bake=True)` headless and always step sequentially from `frame_start` upward; jumping directly to a late frame reads an unsimulated state. *(The chunk renderer now steps physics from frame 1 by itself; this still applies to your own scripts.)*
3. **Run `validate_baked_rigidbodies()` / `validate_rigidbody_trajectory()`** before rendering beauty/clay:
   - Zero shard movement above threshold before the impact frame.
   - Peak debris speed stays within momentum physics: `<= (1 + restitution) * impactor_speed + sqrt(2 * g * drop_height)`.
   - Zero bodies falling through `ground_z`.
4. **Clear radial open-corridor shatters for lens fly-throughs:** For through-glass shots, use transparent crystal splinters arranged in tight local radial frames (`w_max = r_inner * sin(half_angle) * 0.85`) around an open center corridor — never opaque stained blocks that fill the lens and smear. Keep fractured shards hidden behind an intact pane on frames `1..IMPACT-1`, apply scale (`location=False, rotation=True, scale=True`) on every passive floor/wall collider, and use `collision_shape="BOX"` with slow-mo `rbw.time_scale` (`~0.15–0.20`) so thin shards float cleanly without floor tunneling.

### 3.4 Motion-Driven Audio Sync (`export_motion_telemetry()`)
For any moving 3D hero (fly-bys, chases, impacts, orbits), export per-frame camera-to-subject distance, radial Doppler velocity, lateral stereo pan, and **closest-approach frame/timestamp** via `export_motion_telemetry()` / `compute_motion_telemetry()`. Feed exact impact and pass-by timestamps into `soundstage.py` (`at_beat` + `offset_s`) or LTX-2.5 soundscape timing.

### 3.5 Headless Blender 4.5 Pitfalls Checklist
- Call `bpy.context.view_layer.update()` before reading `obj.matrix_world` right after changing `location`/`rotation`/`scale`.
- Iterate over `list(bpy.data.objects)` or `list(coll.all_objects)` whenever renaming, deleting, or toggling visibility.
- Re-fetch mesh sub-data after topology edits; never keep stale polygon/vertex references across mode switches.
- Always pass `location=False` to `bpy.ops.object.transform_apply(scale=True)`; recalculate normals after negative-scale mirrors (`bm.calc_volume() > 0`).
- Use Blender 4.x `Principled BSDF` socket names (`Subsurface Weight`, `Transmission Weight`) and `with bpy.context.temp_override(...)` instead of legacy dict overrides.
- Always pass **absolute output paths** in headless Blender (`-b`).
- Check raw Blender logs for any `Traceback` line — drivers/handlers can print tracebacks without failing an outer wrapper.
- Verify framing, silhouettes, and contacts on fast clay/matte frames *before* painting keyframes or running full GPU renders.

### 3.6 Real Sculpted CC0 Human Actors & 15-Second Close-Up Previz (`v8.4`)
Whenever a shot includes a visible human actor in 3D clay layout:
1. **Never sculpt faces or hands from basic primitives:** LTX-2.5 preserves clay geometry literally, so sphere/cone heads force a cartoon look. Load a real anatomically sculpted **CC0-1.0** human mesh (e.g., MakeHuman MPFB2 `base.obj` + `male_young.target.gz` + `rig.game_engine.json` + `weights.game_engine.json`).
2. **Filter MakeHuman `base.obj` strictly to `{"body", "helper-l-eye", "helper-r-eye"}`:** Raw `base.obj` bundles hidden `helper-skirt`, `helper-hair`, `helper-tights`, and `joint-*` cubes that ruin renders if imported unfiltered; keeping the two eye groups prevents hollow sockets.
3. **Pose limbs via aim vectors, not guessed Eulers:** Skeleton bones carry non-zero `roll`, so rotate pose bones by matching `(pb.tail - pb.head).normalized()` to your desired armature-space aim vector (`cur_dir.rotation_difference(tgt_dir)`), then snap the actor's root so the posed hand lands dead-on the held prop.
4. **Account for Blender's `BONE`-tail parenting offset:** `parent_type="BONE"` anchors children at the bone **tail**, not head — compute `matrix_parent_inverse` from `arm_obj.matrix_world @ Matrix.Translation(pb.tail - pb.head) @ pb.matrix` so hats, collars, and held bases seat millimeter-accurately instead of floating.
5. **Run a 15-second close-up check first:** Before rendering all 169–193 clay frames, render just 2–8 close-up actor frames (`--frame-start` / `--frame-end`), inspect face/hat/coat/hand via `view_file`, and only then launch the full clay pass (always passing explicit `--frames N --chunk-size N`) and video render.

---

*Craft principles synthesized and written natively for `reel-cinema-plates`, informed by public cinematography and headless Blender workflows including MIT-licensed `aaddrick/scripting-blender-scenes` & `authrain-cloud-abdullahformuli/claude-blender-skills`, `benjiyaya/LTX-2.5-Agent-Prompt-Skill`, CC0-1.0 MakeHuman/MPFB2 assets, and CC BY 4.0 `smixs/visual-skills`.*
