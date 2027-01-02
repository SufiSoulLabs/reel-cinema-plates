# Evidence: why pictures break, what we tested, what to try next

One page in place of six research reports (December 2026 and January 2027). **Read it before researching anything again.** The full reports are in git history at commit `2fb2d27`. Rules that came out of it are in the [handbook](../HANDBOOK.md); how to use them, in [`craft.md`](craft.md); tools, licences and rejects, in [`sources.md`](../carry-forward/skills/carry-forward/references/sources.md).

**Three causes explain almost every fault:** the thing is too **small** to draw, too **fast** to draw, or **hidden** and guessed. A way of working cures these; no setting or add-on does.

## Tested by us

| Fault | Cause | What worked | What did not |
| :--- | :--- | :--- | :--- |
| Bullets and small props change | LTX works in [blocks of 32 by 32 pixels and 8 frames](https://arxiv.org/abs/2501.00103) | Our 3D ones laid over the film and left out of pictures, words and layout | Three wordings |
| Fast hands, faces and legs smear | The makers call it ["a known limitation"](https://github.com/Lightricks/LTX-2/issues/194) | Filmed 4 times slower and put back: a hand, a face, a whole leap, a rush to a face | Drafting at full size |
| Deformed bodies | Our first people were tubes | A true body, real hands | More words; a detailed grey figure |
| Legs swapping sides | Recorded hips turned back to front | The reader reads each bone's twist off the moving body | Smoothing the joints alone |
| Extra limbs | Hidden limbs are guessed; words named what the view cut off | Turn the hero; skeleton guide; describe only what is in view | The outline check alone |
| Another face, other clothes | Each picture painted on its own | One cut-out of the hero given to every painting | Words; an uncut picture |
| A hero changing halfway round | The video invents what it has not been shown | Pictures pinned along one take, every 60 to 160 frames | Joining short pieces |
| The flying ball vanishes | 10 to 20 pixels wide | Camera closer, 48 pixels or more | |
| A soft face | 45 pixels wide | Crisp at about 170, when also filmed slowly | Sharpening; a bigger GPU alone gives about 85 |

## How bad the models are

- People marked faults in 37% of pictures from a leading painter, hands above all; one person scored 80 of 100, two 43, a group 16 ([MagicMirror](https://arxiv.org/pdf/2509.10260)). **Prefer one person, large.**
- Paying does not solve it: the best of ten editors scored 0.65 for bodies touching ([MPIE-Bench](https://arxiv.org/abs/2607.27616)). A free tool held to a 3D layout [beat a paid one](https://arxiv.org/abs/2611.16217): exact staging is where we can win; painted people and surface beauty are where paid tools lead.
- **Machines cannot judge.** The best checker scored [48.6 at "which looks more real", people 86.4](https://arxiv.org/pdf/2605.18984); the best free hand checker finds [28 to 37% of broken hands](https://github.com/tablesizedogo/ai-hand-defect-detector). They may reject obvious breakage; the owner chooses.
- "Better or worse?" caught 17 to 30 of 45 harmful edits; [narrow questions worked](https://arxiv.org/abs/2611.36315). Check one named thing at a time, close up.
- Draft colours bled into [27 to 64% of films](https://arxiv.org/abs/2612.02428), and stiff grey limbs give stiff people. Things told to stay out were [drawn in 8 to 19% of cases](https://arxiv.org/abs/2611.09304).
- Viewers judge by [how people move](https://dl.acm.org/doi/10.1145/3772318.3791799) first; missing [skin, hair and cloth texture](https://dl.acm.org/doi/10.1145/3772363.3799321) gives fakes away most reliably. They spot [wrong solid movement and bending](https://arxiv.org/html/2603.19607) better than wrong light.
- A face of 70 pixels [lost its likeness at every quality setting](https://github.com/dgrauet/ltx-2-mlx/issues/188) on LTX-2.3.
- Pinned first and last pictures [made the acting stiff in 2 of 4 tries](https://huggingface.co/Lightricks/LTX-2.5/discussions/84).

## What other makers do that we should keep doing

They expect the first take to be wrong and plan time to find where. They [film the hardest action first, alone](https://higgsfield.ai/@gqlbooks/blogs/ai-sword-fight-gone-wrong-what-4-tries-taught-me), run [several short tests before a full draft](https://higgsfield.ai/@grupoaresrd/blogs/one-take-a-paper-bar-one-real-beer), choose between takes, and [cover a small mark with a tracked patch](https://higgsfield.ai/@tanhenry/blogs/from-unreal-blockout-to-real-looking-ad-my-full-ai-workflow) instead of refilming. Restoring [13 dropped frames of a leap](https://higgsfield.ai/@gilson-spectree/blogs/how-mud-shaped-a-fight-in-donos-da-mata) made a fighter "finally look fast". Most used paid models and wrote about themselves, so copy the method, not the promise.

## To try next, in this order

Nothing here is proven by us. Change one thing at a time, same words and seeds; from 10 bad pictures in 20 to 3 is real, from 6 to 3 may be luck. Move a winner into the handbook and delete it here.

| Gap | Next step |
| :--- | :--- |
| **Fine detail at 1080x1920** | [ReCaVSR](https://huggingface.co/kopper/ReCaVSR) (commercial use free, 15.2 GB by its makers) against plain enlarging, blind, on a calm orbit and a fast moment. Keep it only if it wins 4 looks of 5, and only after repairs. FlashVSR and SeedVR2, both in WanGP, are second choice |
| **Choosing between takes** | Draft four seeds with the first pass only (288x512, `guidance_phases: 1`), judge movement and staging, finish one or two. First check that a draft and its full take share poses |
| **Truer bent knees, hips and shoulders** | Looked at 2 January 2027. [MHR](https://github.com/facebookresearch/MHR) (Meta) and [SOMA-X](https://github.com/NVlabs/SOMA-X) (NVIDIA), both Apache 2.0, reshape the flesh as a joint bends; our MakeHuman body does not. SOMA-X is also the body that MotionBricks and Kimodo move. Test: one hard pose on ours and on SOMA-X, both painted, side by side, before *First Flight*. [Anny](https://github.com/naver/anny) is built on the same MakeHuman body as ours: nothing to gain. NVIDIA's SOMA Retargeter is for robots. **None would have stopped the changing leg:** that was our own reader of the recording |
| **Joining movements** | [MotionBricks](https://github.com/NVlabs/motionbricks) on *Iron Kick*'s leap, side by side with ours, before *First Flight*. Then [Kimodo SOMA](https://github.com/nv-tlabs/kimodo), movement from words, known to slide feet |
| **A face that must stay small** | Same camera, a square window 2.5 heads high that follows the head, filmed at 768x768 from its own layout; enlarge the wide film first, paste only the face, match colour, pin eyes and mouth, feather through the hair. Risk: two performances that do not match. Coming closer is always better |
| **Repairing one patch** | Crop, ordinary LTX-2.5 with an approved still as reference, paste back with matched colour and grain. Three tries at most, then change the layout |
| **A stronger painting step** | Test 4b below. Ask before spending |
| **Variety and depth in stills** | [Z-Image](https://huggingface.co/Tongyi-MAI/Z-Image) for casting; its [depth version](https://huggingface.co/alibaba-pai/Z-Image-Turbo-Fun-Controlnet-Union-2.1) started from our coloured render; 40 steps instead of 4 on one still |
| **A leg hidden in front of a body** | Compare distances, not outlines, with [Depth Anything 3 Base](https://huggingface.co/depth-anything/DA3-BASE), on 30 good and 30 faulty pictures |
| **Shimmer and odd frames** | Compare outside the moving area ([blender-skills](https://github.com/EL4CTEO/blender-skills)) |
| **Big collapses and liquids** | [Physika](https://github.com/voyager-so/physika). Installing it was refused once: ask the owner |
| **If LTX stalls** | [SolarRenderer](https://github.com/Enderfga/SolarRenderer), [Coarse-to-Real](https://github.com/GonzaloGNogales/coarse2real), [WorldCast](https://github.com/PixCtrol/WorldCast) for orbits (48 GB). Licences not checked |
| **Feedback from strangers** | Show a film to 5 to 10 people who know nothing about it: what happened, what would you replay, what looked wrong? |

**Test 4b, Muse and Omni against our own tool.** The owner approved the test, **not the spending: ask first.** The same three seconds of rough film (72 frames: the strike at full speed, the freeze, the start of the orbit), the same picture and words, vertical, 720p. Check each tool's own page first: does it take a guide video, give vertical, and charge for input? Try Google Flow's free daily credits before paying. [Omni 1.2 Flash](https://braindetox.kr/en/posts/gemini_omni_1_2_flash_video_api_price.html) costs about $0.07 a second and reportedly follows [only three seconds of motion](https://letsdatascience.com/news/google-launches-gemini-omni-12-flash-with-15-second-video-ch-678ef595); [Muse Video 2](https://www.digitalapplied.com/blog/meta-muse-video-2-image-2-price-length-access) about $0.08. **Pass:** contact within 2 frames, a true freeze, the same camera path, the right limbs, **and** the owner prefers it unlabelled. Then try it on a second, unlike subject.

## Licence traps: open code does not clear the model files it downloads

- **MiniMax H3:** [bars showing its results](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE) in the US, EU, UK and South Korea. That rules out FaceRefine and WanGP's H3 face refiner.
- **InsightFace files:** [non-commercial research only](https://github.com/deepinsight/insightface), and [WanGP's face refiners download them](https://github.com/deepbeepmeep/WanGP/blob/main/postprocessing/face_refiner/bridge.py). Likeness scores built on them too.
- **MAGI-2:** commercial use, films included, needs a [separate agreement](https://huggingface.co/sand-ai/MAGI-2/blob/main/LICENSE).
- **No commercial use or no licence:** UnderPressure, Kimodo SMPL-X (use SOMA), LBM relighting, FlashRelight, LTX-Best-Face-ID, NeDO's trained files, DogML. **QuantFunc:** closed engine, avoid. **VideoFaceDetailer:** AGPL, borrow the idea only.
- **LTX-2.5:** free below $10M yearly revenue; the owner's account has accepted the terms. Its [Slow-Motion-Control add-on](https://huggingface.co/Lightricks/LTX-2.5-22b-LoRA-Slow-Motion-Control) has terms of its own, and **only the owner may accept them**.
- **LTX Face Restore:** needs about 25 GB of ordinary memory, and was "not much sharper" on a real video.

**Skip:** a new video model for its own sake, automatic scores for choosing takes, relighting a finished film, skin add-ons, training a custom character unless stills disagree.
