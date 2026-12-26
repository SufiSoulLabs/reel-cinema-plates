# Ideas: what to try next, and craft borrowed from others

> One list, so nothing is studied twice. **Nothing under "To test" is proven here.** Move an idea into the [`HANDBOOK.md`](../HANDBOOK.md) only after it wins a side-by-side test, and move a failure into [`history.md`](history.md). No text or code was copied from these sources.

## 1. To test, biggest gap first

| Gap or idea | Next step | Source |
| :--- | :--- | :--- |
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
