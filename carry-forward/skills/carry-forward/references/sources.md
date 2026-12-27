# Tools, models and repos already studied

As of December 2026. **Check here before searching.** Search again only for something missing, or newer than this date. Verify a licence before shipping, since they change.

## In use
| What | For | Licence |
| :--- | :--- | :--- |
| [reel-cinema-plates](https://github.com/SufiSoulLabs/reel-cinema-plates) | Our own film tools: shot kit, breakable solids, look frames, director, checks | own |
| [WanGP](https://github.com/deepbeepmeep/WanGP) | Runs large video and image models on small GPUs | own licence: credit, no reselling as a service |
| [LTX-2.5](https://huggingface.co/Lightricks) | Video with synced sound, follows a 3D layout | free under $10M a year |
| [FLUX.2 klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) | **First choice** for look frames from a layout; also relights a finished still | Apache-2.0 |
| Qwen-Image-Edit-2511 | Look frames, second choice: richer light, but doll-like people and invented objects | Apache-2.0 |
| Wan 2.2, VACE, [TTM](https://github.com/time-to-move/TTM) | Fallback engines | Apache-2.0 for the core |
| [ACE-Step 1.5](https://github.com/ace-step/ACE-Step-1.5), [MOSS](https://github.com/OpenMOSS/MOSS-TTS) | Music and sound effects | see the manifest in reel-cinema-plates |
| [MPFB2 / MakeHuman](https://github.com/makehumancommunity/mpfb2) | Real human bodies, any age or build | assets CC0 |

## Good, not tested here yet
| What | For | Note |
| :--- | :--- | :--- |
| [RefControl depth](https://huggingface.co/thedeoxen/refcontrol-FLUX.2-klein-4B-reference-depth-lora) | Makes FLUX.2 klein follow a depth picture, against extra limbs | Apache-2.0. First try failed only because WanGP did not find the file |
| [Z-Image-Turbo depth](https://huggingface.co/alibaba-pai/Z-Image-Turbo-Fun-Controlnet-Union-2.1) | A painter that follows depth | Apache-2.0, inside WanGP |
| [Anything2Real](https://huggingface.co/lrzjason/Anything2Real) | Helps Qwen-Image-Edit make people look real | Untested |
| [Kimodo SOMA](https://github.com/nv-tlabs/kimodo) | Human movement from words, pinned to key poses, hands, feet and a path | Commercial use allowed (NVIDIA Open Model License); the SMPL-X version is research only. BVH out, under 3 GB with the text part on the processor |
| [MOSS Image Edit](https://github.com/OpenMOSS/MOSS-Image) | Another painter for layouts, untested | Apache-2.0, inside WanGP. (klein 9B is non-commercial) |
| [FlashVSR](https://github.com/OpenImagingLab/FlashVSR), [SeedVR2](https://github.com/ByteDance-Seed/SeedVR) | Final enlargement | Apache-2.0, inside WanGP. SeedVR2 can over-sharpen AI video |
| [SAM 3D Body](https://github.com/facebookresearch/sam-3d-body) | Body pose from a photo, frame by frame from video | SAM License: no commercial ban, no weapons or military use. Gated |
| [Physika](https://github.com/voyager-so/physika) | Collapses, liquids, cloth, smoke for Blender 4.5+ | MIT or Apache engine, GPL add-on. First to try for big destruction |
| [WorldCast](https://github.com/PixCtrol/WorldCast) | 360 degree orbit round one character | Apache-2.0, about 48 GB, output 480x832 |
| [redetail](https://github.com/Bambushu/redetail) | Detail pass after rendering | MIT, 24 GB or more |
| LTX add-ons: water, slow motion, refine details | Specialised motion | Official copies are gated |
| `references/film_lessons.md` in the main repo | What the owner's words have meant; staging, fights, great moments, sound, scoring a still | Read before planning any film |
| `references/anatomy` and `references/motion` in the main repo | Body sizes, joint limits, hands, faces, poses; 45 recorded moves that play on our figure | Free data, credits listed in the folders. **Works:** found four body faults on its first run |
| [ACCAD motion library](https://accad.osu.edu/research/motion-lab/mocap-system-and-data) | Real recorded human movement | CC BY 3.0, confirmed: commercial use with credit. Has martial-arts kicks, punches and stances, walks, runs, dance |

## Read for craft
| What | Best part |
| :--- | :--- |
| [blender-qa](https://github.com/nonsenseblue/blender-qa) (no licence: ideas only) | Checking a 3D scene in zoomed tiles before rendering |
| [claude-modeling-skills](https://github.com/colinurbs/claude-modeling-skills) (MIT) | Judging your own work with close crops |
| [Blockout](https://github.com/wassermanproductions/blockout) (Apache-2.0) | Planning shots with plain blocks |
| [cgPilot](https://github.com/viamindev/cgPilot) (MIT) | How people, animals, hands and mechanisms move |
| [generative-media-skills](https://github.com/calesthio/generative-media-skills) (MIT) | Shot direction, lenses, product films, effects |
| [blender-commercial-director](https://github.com/Dalizi2026/blender-commercial-director) (restricted licence: ideas only) | Product films, mechanisms, critic checklist |
| [cinematic-city-blender](https://github.com/Prithvi-Web/cinematic-city-blender) (MIT) | Low sun, haze, scale |
| [fight-kit](https://github.com/rogygt/fight-kit) (MIT) | Weight of a hit, holding attention |
| [blockbuster-studio](https://github.com/kilo-loco/blockbuster-studio) (MIT) | Layout shapes that paint well |
| [video-director](https://github.com/win4r/video-director), [blender-skills](https://github.com/EL4CTEO/blender-skills) (MIT) | Shimmer and odd-frame checks |
| [ai-film-skills](https://github.com/RICKY556677/ai-film-skills), [film-studio-skills](https://github.com/machina-exm/film-studio-skills) (no licence: ideas only) | Acting, lighting |

## Tried or judged, and rejected
| What | Why |
| :--- | :--- |
| [HADM hand checker](https://github.com/tablesizedogo/ai-hand-defect-detector) | Misses about two thirds of bad hands; weights have no stated licence |
| SnapMoGen (text to movement) | Non-commercial licence |
| HY-Motion 1.0 (text to movement) | Needs 24 GB or more; licence unchecked |
| LTX Ingredients adapter (face sheet) | Gated, needs 32 GB, not documented to work with a 3D layout |
| Qwen-Image-2.1 | Research licence: no commercial use. Newer than our painter, but not ours to use |
| [MiniMax-H3-Image](https://huggingface.co/MiniMaxAI/MiniMax-H3-Image) | Reported top open model for editing, but 69 GB and its own community licence, unchecked |
| FLUX.3 klein | Gated; commercial pictures only for users under $5M a year. Owner has not accepted the terms |
| Boogu-Image Edit | Apache-2.0, but its makers say keeping a layout is "still not stable enough" |
| MiniMax-H3 | Licence excludes the US, EU and UK |
| Depth-warping a single picture for camera moves | Flattens the hero on real orbits |
| MMAudio, Hunyuan3D, Apple SHARP, DA3 | Licences do not allow commercial work freely |
| SkyReels, Uni3C, ReCamMaster, Wan2.2-Fun, Helios, LongCat and similar | Too heavy, drift, or restricted; beaten by the Blender layout method |
| Fractional frame-rate conversion (24 to 30) | Visible chug. Only exact doubling is clean |
| Raw code-made shapes as the final picture | Look like cheap plastic. Fine as a grey layout |
