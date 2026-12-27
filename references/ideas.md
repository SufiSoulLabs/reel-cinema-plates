# Ideas: what to try next, and craft borrowed from others

> One list, so nothing is studied twice. **Nothing under "To test" is proven here.** Move an idea into the [`HANDBOOK.md`](../HANDBOOK.md) only after it wins a side-by-side test, and move a failure into [`history.md`](history.md). No text or code was copied from these sources.

## 1. To test, biggest gap first

| Gap or idea | Next step | Source |
| :--- | :--- | :--- |
| **Real body movement** | Our figures are posed by hand, and movement is what viewers notice first in fake video. Start from recorded movement: Ohio State's ACCAD library is CC BY 3.0 (confirmed on their page; credit "Open Motion Project by ACCAD/The Ohio State University"). `Male2_bvh.zip` covers general and martial-arts movement, with kicks, punches and stances: first use is *Iron Kick*. CMU's terms are described differently by different sites. Map one clip onto our figure and compare side by side | [ACCAD](https://accad.osu.edu/research/motion-lab/mocap-system-and-data), [viewer study](https://dl.acm.org/doi/10.1145/3772318.3791799) |
| **Pictures at full quality** | We paint in 4 fast steps; the normal setting is 40 steps with guidance 4, about 10 times slower. Reports disagree on whether it looks better. Test one still on a bigger GPU | [ComfyUI guide](https://docs.comfy.org/tutorials/image/qwen/qwen-image-edit-2511) |
| **Made-to-order body movement** | Kimodo turns words into human movement, trained on 700 hours of recorded people, and can be pinned to key poses, hand and foot positions and a path. The SOMA versions are cleared for commercial use, export BVH for Blender, and need under 3 GB if the text part runs on the processor. Known fault: sliding feet. Try after one ACCAD clip, on the same kick, side by side. The SMPL-X version is research only | [Kimodo](https://github.com/nv-tlabs/kimodo), [model card](https://huggingface.co/nvidia/Kimodo-SOMA-RP-v1.1) |
| **A better painter** | Same coloured layout and words, compared close up: FLUX.2 klein 4B and MOSS Image Edit HQ, both Apache-2.0 and already inside WanGP. Neither has a published comparison with our painter on layouts | [klein](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B), [MOSS](https://github.com/OpenMOSS/MOSS-Image) |
| **Finishing at 1080x1920** | FlashVSR and SeedVR2 are both inside WanGP and Apache-2.0. SeedVR2's authors warn it over-sharpens AI video and struggles with very large motion, so start with FlashVSR | [FlashVSR](https://github.com/OpenImagingLab/FlashVSR), [SeedVR2](https://github.com/ByteDance-Seed/SeedVR) |
| **Real faces and hands** | The close pass (`scripts/close_pass.py`) fixes stills; whether it survives the video render is not known yet. There is no automatic check; consider a similarity score against the subject sheet | our stills, [VBench-2.0](https://arxiv.org/abs/2503.21755) |
| **Large orbits round one character** | Compare our chained beats with a model made for 360 degree orbits. Wants about 48 GB, output 480x832 | [WorldCast](https://github.com/PixCtrol/WorldCast) |
| **Water, slow motion and detail** | Test the official adapters one at a time. The official copies need their terms accepted; WanGP hosts the detail one | [Lightricks](https://huggingface.co/Lightricks) |
| **A detail pass after the main render** | Reported 1.4 to 2.4 times more fine detail; needs 24 GB or more | [redetail](https://github.com/Bambushu/redetail) |
| **Big collapses and liquids** | `shatter()` pieces do not hit each other and there is no liquid solver. Physika is free, headless, for Blender 4.5+, and outputs Alembic and point caches. Not installed: ask the owner first | [Physika](https://github.com/voyager-so/physika) |
| **Clothes and hair** | MakeHuman's guide shells work as fitted clothes; there is no wardrobe | [MPFB2](https://github.com/makehumancommunity/mpfb2) |
| **Several takes and a look frame at the impact** | Three or four seeds per hero beat, keep the best; start a new beat exactly on the hardest moment so the model sees it sharply | [fal guide](https://blog.fal.ai/from-clay-3d-render-to-a-real-action-short-a-3d-to-ai-pipeline-with-total-control/) |
| **One low sun and real haze** | Depth and scale for very little render time | [Higgsfield](https://higgsfield.ai/@higgsfield.studio/blogs/how-10-ai-agents-built-a-cinematic-city-in-blenderr), [cinematic-city-blender](https://github.com/Prithvi-Web/cinematic-city-blender) |
| **Hit stop** | About 0.1 s at 0.3 speed on contact, and something new every 1 to 2 s | [fight-kit](https://github.com/rogygt/fight-kit) |
| **Shimmer and odd-frame checks** | Compare outside the repaired area; catches flicker the current gate misses | [blender-skills](https://github.com/EL4CTEO/blender-skills), [video-director](https://github.com/win4r/video-director) |
| **Another renderer that takes a rough 3D scene plus a look** | Released code to look at only if LTX-2.5 stalls. Licences not checked | [SolarRenderer](https://github.com/Enderfga/SolarRenderer), [Coarse-to-Real](https://github.com/GonzaloGNogales/coarse2real), [list](https://github.com/GenRender-Hub/Awesome-Generative-Renderers) |

## 2. Borrowed craft, ready to use

| For | Practice | Source |
| :--- | :--- | :--- |
| Products | Longer lens from further back for form, macro for one iconic detail. Dark surfaces just out of frame give bright metal its edges. Prove a moving light on three moments, never one still | [blender-commercial-director](https://github.com/Dalizi2026/blender-commercial-director) |
| Mechanisms | Parts leave and arrive in overlapping waves, never all at once. Muted, a viewer should be able to point at the frame where it locks | same |
| Passing through things | Open the gap as the camera reaches it. Keep the dark middle under half a second | same |
| Any camera move | Write the start frame, trigger, path, end frame and what becomes newly visible. No new information means no move | [generative-media-skills](https://github.com/calesthio/generative-media-skills) |
| Lenses | Distance sets perspective, the lens only crops it. For compression, move the camera back first | same |
| Moving bodies, animals, hands | Mark foot contacts on a real clip first, then animate. Per-subject motion notes for people, animals, hands and mechanisms | [cgPilot](https://github.com/viamindev/cgPilot) (MIT) |
| Distant shapes | Soft and irregular. Flat blocks and hard stripes on rock get painted literally | [blockbuster-studio](https://github.com/kilo-loco/blockbuster-studio) |
| Checking a scene before rendering | Sweep it in zoomed tiles and ask of each part: recognisable, right way round, touching what it should, physically plausible? Became our `check_props` and the stranger test | [blender-qa](https://github.com/nonsenseblue/blender-qa) (no licence stated: ideas only) |
| Judging your own work | A separate reviewer who only looks for faults, given close crops one feature at a time, and no verdict words like "looks right" | [claude-modeling-skills](https://github.com/colinurbs/claude-modeling-skills) (MIT) |
| Two similar characters or objects | One marker colour each in the grey model, worded as "only a marker, never its colour"; say exactly how many there are | [One Pair](https://higgsfield.ai/@khaledelrefay/blogs/one-pair-behind-the-film) |

## 3. What research says (read December 2026)

| Finding | What we do about it | Source |
| :--- | :--- | :--- |
| Draft colours bled into the finished video in 27 to 64% of probes, across 12 models | A marker colour must be the thing's **true** colour, never an arbitrary label | [survey of 72 systems](https://arxiv.org/abs/2612.02428) |
| Stiff placeholder limbs give stiff people; the more detailed the grey model, the more literally it is copied | Fix the movement in grey. The video model will not loosen it | same |
| A portrait used as reference also copies its pose and background | Take the face only: crop close, plain background, and say what may change | same |
| Asking "is it better or worse?" caught only 17 to 30 of 45 harmful edits; narrow measured questions worked | Check one named thing at a time, close up | [ProxyVerse](https://arxiv.org/abs/2611.36315) |
| Told to leave something out, picture models still drew it in 8 to 19% of cases, Qwen included (13%) | Positive wording only; `find_negations()` and a test enforce it | [negation study](https://arxiv.org/abs/2611.09304) |
| LTX's makers: when a guide video drives the shot, prompts describe style, not movement; a first picture that does not line up with the guide snaps or flickers at the start; chaotic motion and large fine textures flicker | Paint each key picture over the exact grey frame it starts on; rewrote the *Monsoon* video prompts | [LTX on warble](https://ltx.io/blog/how-to-reduce-warble-and-ai-pattern-artifacts-in-ltx-2), [prompt guide](https://ltx.io/blog/ltx-2-5-prompt-guide) |
| 490 viewers: they judge by how people move and behave. A second study: movement is mentioned most, but missing skin, hair and cloth texture is what gives fakes away reliably | Spend first on movement, then on skin, hair and cloth close up | [study 1](https://dl.acm.org/doi/10.1145/3772318.3791799), [study 2](https://dl.acm.org/doi/10.1145/3772363.3799321) |
| Awe comes from something vast that does not fit what we already know. An unfamiliar view scored 4.6 against 4.0 for a familiar one (40 students, still pictures in VR: a hint, not proof) | Every film needs one thing nobody has seen before, and room around it to feel its size | [Ochadleus 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC9992215/) |
| 204 clips that give people chills, tested on 600 viewers; the top ten work about 9 times in 10 | Study the top ten with the owner. The papers do not say which moments cause it | [ChillsDB](https://www.nature.com/articles/s41597-023-02064-8) |
| Slow motion (a game maker's advice): start it a split second *after* the hit, ease in and out, keep it short, let the hero move a little faster than the world | Try the hero at a slightly faster clock than the rain | [Slow-mo tips](https://gamedeveloper.com/design/slow-mo-tips-and-tricks) |
| A near-silent beat before a loud hit makes it land harder; sound should slow with the picture | Plan the silence before the bullets stop | [Krotos](https://krotos.studio/blog/the-power-of-silence-times-when-less-was-more-in-sound-design), [CRI](https://blog.criware.com/index.php/2024/06/03/bullet-time/) |

**Looked for and not found:** how long a slow-motion hold should last, and how the long bullet shot in *Wanted* was planned.

## Hands and plain blocks (searched 27 December 2026)

- **Hand checkers are weak.** Best free one tested on real pictures: HADM-L, AUC 0.72; at 10% false alarms it finds 28 to 37% of broken hands; "not five fingers" condemns good half-hidden hands ([test](https://github.com/tablesizedogo/ai-hand-defect-detector)). Small sample, wide error. Its weights have no stated licence, so it is not used here.
- **Repair that people agree on:** more pixels for the hand, a tight crop, a short hand-only text ([guide](https://zsky.ai/blog/ai-hands-fix-guide)); a 3D hand as the guide ([paper](https://arxiv.org/pdf/2506.12680v2)).
- **Plain blocks as the guide.** Many makers block a shot with cubes and a dummy and let the AI supply the look ([example](https://dev.to/glglgl/seedance-25-camera-control-block-out-ai-film-shots-in-blender-first-2i7f), free tool [Blockout](https://github.com/wassermanproductions/blockout), Apache-2.0). Mostly sellers' pages about paid models such as Seedance. Our own v8.4 note says LTX turned a sphere-and-cone person into a puppet. Tested on *Monsoon* frame 308 with our painter: blocks clearly beat the detailed figure for body, face and cloth, and lost only the mitten hand. Now the default (`scripts/blocks.py`).
- **LTX-2.5 makers' own tips** ([page](https://ltx.io/blog/how-to-reduce-warble-and-ai-pattern-artifacts-in-ltx-2)): first picture must match the guide's first frame closely; no motion words in the text; test at 720p and 65 frames, then longer.
