# History: retired ideas and version log

> Reference only. Read this before bringing back an idea, so a known failure is not repeated. Live rules are in [`HANDBOOK.md`](../HANDBOOK.md). Section and rule numbers inside old entries refer to the handbook of that time.

## 1. Retired ideas and why they failed

| Killed / Rejected Item | Version Retired | Why It Failed / Was Cut |
| :--- | :---: | :--- |
| **Primitive Sphere/Cone Human Dummies & Straight-Line Rear-Chase Camera Lock** | `v8.4` | Proven on *Mile-Long Bullet* Pass 4 & Pass 5: keeping the camera glued behind a bullet's tail made new props feel identical, and sculpting a human head from spheres/cones forced LTX-2.5 to render a cartoon/animated puppet because Layout-to-Render obeys clay outlines literally. Replaced by full 360° bullet-time orbits + real CC0-1.0 MakeHuman sculpted actors (`g body` + eyeballs, world-aim bone posing, BONE-tail offset math, and 15-second close-up clay checks). |
| **Abstract Placeholder Obstacles & Opaque Solid Window Slabs in Clay + Disconnected Multi-Scene Cuts** | `v8.4` | Proven on *Mile-Long Bullet* Pass 2 & Pass 3: stitching 3 separate 3D files caused jarring teleport jumps, while simplified 4-bar frames & flat `#` walls rendered literally as a weird floating cage and nonsense wall because LTX-2.5 obeys clay silhouettes verbatim. Replaced by single-pass `169f` one-takes (`VGI~` + `TE`), open see-through window frames in clay, and real sculpted architectural/prop silhouettes (e.g., commuter train seats/straps + 12-tick skyscraper clock face). |
| **Raw Primitive-Only Python Blender Scenes Shipped as Final Beauty** | `v8.0` | Proven on *Murano Bullet-Time 360°* v1: real 300° bullet-time/FPV/Vertigo physics, but hand-coded Python cubes/sine ribbons looked like cheap hollow plastic CG. Now used strictly as `clay_layout` / auto-calibrated `depth_canny` directors feeding `ltx25_layout` or `vace_depth_style` `base_hq` (flagged by `check_blender_primitive_slop()`). |
| **Pure 2D AI Photo-Animation Hero Shots (Zero 3D Rig / Zero Real Physics)** | `v7.2` | Proven on *Opalescent Orchid Drop* & *Crimson Forest Skiff*: routing 100% of beats into flat image-to-video AI produced gentle static photo-wiggles with unnatural 2D object physics and zero bullet-time / 360° / fly-through spectacle. Hard-blocked by `validate_hero_sequence()`'s True-3D Spectacle Hard Gate. |
| **Starved `TI2V-5B` (`480p / 18st`), High-Noise LoRA `1.25`, & Fractional `24→30` RIFE** | `v7.1` | Proven on *Opalescent Orchid Drop* & *Glass Lantern v2*: starved 5B + zero tail margin caused a `76×` delayed recoil snap; High-Noise LoRA `>=1.0` amplifies Wan 2.2 snap-back; fractional `24→30` RIFE caused `6` ripple freeze-snaps and `5.98×` 6 Hz chug. Replaced by `i2v_a14b` (`hi_w=0.75`, `Euler`), `704×1280 / 32st` 24p bypass, symmetric `2×` RIFE, `+0.60s` tail buffer, and `tempo_gate.py` jerk/freeze/cadence gates. |
| **Frozen Mid-Air Splash Crowns as Beat-Start Keyframes** | `v7.0.1` | Proven on *Opalescent Orchid Drop* Beat 2 Take 1: starting video diffusion on a frozen splash crown caused a hallucinated floating bubble and streak. Replaced by poised pre-impact or continuous ripple keyframes. |
| **Raw Procedural Python `sin()` Geometry Faking Organic Life + Synthetic Sine-Wave Audio** | `v7.0` | Proven on *Glass Lantern v1*: passed `tempo_gate.py` yet read as robotic CG with synthetic tones. Replaced by real sculpted/CC0 3D models + Colab `ACE-Step-1.5` & `MOSS-SoundEffect-v2.0`. |
| **`vace_matchcut` engine (portal between two paintings)** | `v8.9` | Needed a 22 GB GPU and gave 33 frames without sound; `ltx25_layout` takes a first and a last picture, runs on a T4 and keeps sound. |
| **Brush-stroke filters, toon-gouache materials, painted skies and paper finish made in Blender code** | `v8.8` | Unused by every film since the painter took over the look; it does this better from plain clay. About 770 lines removed with the unused Smithsonian downloader. |
| **Smooth PBR `Principled BSDF` + Voronoi Polka-Dots + Glossy Liquid on 3D NPR Scenes** | `v6.5` | Read like cheap CG; replaced by Cycles `ShaderNodeBsdfToon` + flat-bristle normal maps + matte-luminous graphic liquid + `ART_PRINT_PALETTES`. |
| **Single-Image 2.5D Depth-Warp Camera Control (`Depth-Anything-V2-Small-hf`)** | `v6.4` | Proven failure on *Through the Brass Keyhole*: squashed 2D hero objects flat on ~30° orbits and snapped edge window bars off. Replaced by real 3D Blender geometry. |
| **Silver/Heavy/Restricted Video Models (`ostris` orbit LoRA, `ReCamMaster`, `Uni3C`, `Wan2.2-Fun`, `MiniMax-H3`, `SkyReels`, `GWTF`, `Helios`, `LongCat`, `NewtonGen`)** | `v6.2–v6.3` | Photoreal drift, 28–64 GB bloat, or territory/license restrictions (`MiniMax-H3` excludes US/EU/UK); beaten cleanly by Blender `clay_layout`/auto-depth → `ltx25_layout` (`WanGP` INT8 / native) / `vace_depth_style` / `0.00 GB` Apache-2.0 TTM. |
| **Local-CPU Projection & Slow Per-Frame CPU Painterly Filters (`~4,750 LOC` purged)** | `v6.1` | 8–22 min/shot on 2-vCPU VM; obsoleted by GPU Blender, GPU look finish (`<2ms/f`), and vectorized `<15ms/f` paper finish. |
| **35mm Photographic Stack, Non-Commercial/Restricted Weights (`MMAudio`, `DA3`, `Apple SHARP`, `Hunyuan3D`), Destructive sRGB Blue-Kill & `miniature_twilight`** | `v3.5–v6.0` | Violated commercial-clean lock, caused muddy brown skies, or explicitly rejected by founder taste review. *(Note: `TRELLIS.2-4B` core is `MIT`, deferred via YAGNI because its bundled `DINOv3` is Meta-gated and `RMBG-2.0` is `CC BY-NC` unless bypassed; `LTX-2.5` & `WanGP` are isolated in `optional_community_models`.)* |

---

## 2. Version history

Commits hold the full detail.

| Version | Commit | What changed |
| :---: | :---: | :--- |
| `v8.9` | — | Any thrown matter (`spray`), props that read (`check_props`, true marker colours), WanGP pinned, `vace_matchcut` removed |
| `v8.8` | — | Consolidation: one body loader (`posed_figure.py`), one ideas list, handbook holds rules only, dead style code removed |
| `v8.7` | — | Any subject: shot kit, breakable solids, casting, subject locks, look-frame painter, picture check, tests on every push |
| `v8.6` | — | Every rule in one place; screen-speed check, learned from *Porcelain Rewind* |
| `v8.5` | — | Continuity and colour: 24 fps timeline, frame-exact chained beats, real BT.709, physics from frame 1. Old AI clips keep their cache: delete the manifest to refresh |
| `v8.4` | `1e34569` / `896cd71` | Unbroken one-takes on a T4, end frames, seam audit, bullet floor sheet |
| `v8.3` | `d19f20c` | Directing playbook, chase camera, overlap and rigid-body checks, motion-to-sound timing |
| `v8.2` | `17957f9` | Native synced sound kept to delivery, clay shading tiers, celadon floor sheet |
| `v8.1` | `8adc0c6` | LTX-2.5 through WanGP on a T4; constant-speed flight camera |
| `v8.0` | `9a226fe` | Blender directs, look frames, AI paints |
| `v7.2` | `7459d99` | Real 3D required in every hero shot |
| `v7.1` | `3eadc95` | Motion smoothness gates; no fractional interpolation |
| `v7.0` | `93ce266` | Runs on Colab as well as Modal; optical materials; CC0 fetchers |
| `v6.5` | `a28b601` | The 20 taste anchors |
| `v6.4` | `e854981` | Real 3D cameras replace depth warping |
| `v6.0–v6.3` | `6f40b48`..`76085b2` | Multi-beat director, tempo gate, five camera rigs, 14 shot patterns |
| `v1.0–v5.0.2` | `74cbf8d`..`aa22c28` | Foundation, licence lock, content caching |
