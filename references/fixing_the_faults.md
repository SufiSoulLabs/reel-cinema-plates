# Draw it bigger, time it, repair little

*Research report, 28 December 2026: what others do about our faults, and the build sheet for* Iron Kick*. Nothing in it has been tried here yet. It follows [`hero_shot_bottleneck.md`](hero_shot_bottleneck.md) and corrects it.*

**Makers mostly fix these faults around the AI model, not inside it.** They redraw a small face in a larger window and blend it back. They choose a lead from many different written people. They time a hit in rough 3D first, frame by frame. They film several cheap drafts, let a person choose, and repair only the broken patch. We should adopt all four for *Iron Kick*, and they fit the free tools we already have. Skip the face fixer with the best reported results: its licence bars showing the results in the US, EU, UK and South Korea. One warning matters most. **We ran nothing for this report, and no source tested our exact set-up.** One three-second test comes first: does our tool draw a clear face when the face is simply larger, and does that face fit back on the head? The plans for faces, framing and repair all lean on it.

How to read the evidence: **Measured** means someone counted a result. **Maker's claim** means the tool's own maker reported it. **Ours** means our sum or judgement. A dagger (†) means we saw only a search summary, not the page.

## What people do for each fault, and what we adopt

### Small faces: redraw large, paste back only the face

This is the common recipe. The clearest example had a face 41 to 62 pixels wide, close to *Monsoon*'s 45. Likeness to the character's close-ups rose [from 0.23 to 0.69, where 1 is a perfect match](https://github.com/AnniCodex/ComfyUI-H3-FaceRefine-Plus). That is a maker's claim, on one invented character. It also used MiniMax H3, the model we cannot use. **We found no published small-face result using LTX, our video tool.**

The makers' lessons still carry over:

- **Paste the face, not the whole window.** Pasting the window [shows as a rectangle](https://github.com/Carasibana/ComfyUI-H3-FaceRefine).
- **Match colour.** One maker calls it the [single most effective fix for visible edges](https://github.com/ryukbk/ComfyUI-VideoFaceDetailer).
- **Pin the features.** Redrawn eyes and mouths slide by a pixel or two, so the face seems to dance. A correction step cut that wobble [from 0.73% to 0.19% of face height](https://github.com/AnniCodex/ComfyUI-H3-FaceRefine-Plus) (maker's claim).

**Adopt:** the recipe, with one change of ours. Blender already knows where the head is, so it can cut the window exactly. We found nobody who has published that full chain.

**Still first:** bring the camera closer. The window gives a cleaner face at the same size in the film. It does not give a close-up. And nothing we found is shown to protect a face through a fast duck or turn.

### Leads: vary the person, not the random start

Fast painting tools give samey results. A new free add-on, [ReDiverse](https://huggingface.co/ReDiverse/FLUX.2-klein-4B-ReDiverse), widens variety on our exact painter (maker's claim). But in its [own sample picture](https://huggingface.co/spaces/ReDiverse/README/resolve/main/assets/klein/s008.jpg), the pose and hat change while the man stays much the same. So **new people come from new written descriptions.**

**Do not let a beauty score choose.** In 7,650 blind comparisons, pictures tuned to popular scorers [ranked below the untouched originals](https://arxiv.org/pdf/2604.07427). Those scorers also [mix up attractiveness with quality](https://arxiv.org/pdf/2610.28195). After 11 to 20 choices, a personal scorer guessed people's next pick [about 73% of the time](https://arxiv.org/pdf/2610.09015). That can sort a pile, not cast a lead.

**Adopt:** you choose from four at a time, with "none of these" allowed. In one study, choosing among four [needed far fewer rounds than choosing between two](https://arxiv.org/pdf/2602.02388).

**Skip for now:** skin add-ons (weak evidence), relighting a finished film (it may change the face), and training a custom character unless the still pictures disagree with each other.

### Timing: a hit and a reaction use different clocks

- **A struck thing moves at once.** In a lab test, a pause of 100 milliseconds, about 2.4 film frames, [greatly weakened the sense that one thing caused the other](https://pmc.ncbi.nlm.nih.gov/articles/PMC6634668).
- **A surprised person cannot move at once.** After a loud sound, [the blink comes first, then head, arms and legs](https://en.wikipedia.org/wiki/Startle_response).
- **Too big beats too small.** Viewers accepted [over-reactions more readily than under-reactions](https://history.siggraph.org/?p=110569)†.

Mixing up these clocks is our best guess at the "minor timing errors".

There is a tool limit too. LTX handles [time in blocks of eight frames](https://github.com/Lightricks/LTX-2/blob/main/packages/ltx-pipelines/docs/pipelines.md). A three-frame kick is smaller than one block. This is the time version of our small-face problem, and it probably explains why filming four times slower helped (ours).

**Adopt:** time everything in the grey 3D film, check it by script, then film the strike four times slower and speed it up.

### Takes: draft four, finish one or two, patch the rest

Our tool already works in two passes: a small one, then a full-size one. **The first pass alone could be our draft**, at roughly 8 to 14 minutes against 35 (ours, untested). It must be the early part of the same take. In a picture test, using the same random start with fewer steps [recovered only 2% of the possible gain](https://arxiv.org/pdf/2611.30728) from choosing among four.

The second pass will redraw faces and hands. So judge drafts on movement and staging, never on the face.

For repairs, a November study found that patching a region with a reference picture [kept the rest intact, 4.36 out of 5](https://arxiv.org/pdf/2611.40165). Redoing the whole clip with open models scored about 1.5. That study used a different video model, so copy the method, not the promise.

**No machine should choose the winner.** The best general checker scored [48.6 at "which looks more real", where a coin toss scores 50 and people 86.4](https://arxiv.org/pdf/2605.18984). Machines may reject obvious breakage. You choose.

## Where this corrects or complicates the earlier report

| Earlier advice | Now |
|---|---|
| Try LTX Face Restore as step 3 | **Demoted to optional.** Its script peaked at [24.7 GB of ordinary memory](https://github.com/JonathanColetti/ltx-face-restore/blob/main/results/multi-face-check/README.md). Our usual machine has about 12, so it will not run there. On one real video it was also ["not much sharper"](https://github.com/JonathanColetti/ltx-face-restore/blob/main/results/restore-check/README.md) and slightly darker |
| Cast 12 faces from one brief per painter | **Changed.** Write 24 different people |
| Film four full takes | **Changed.** Four drafts, then finish one or two |
| Size is the first thing to test | **Kept**, joined to the face-window test |

Some evidence still conflicts:

- **Pinned pictures can cost life.** One LTX-2.5 maker found that set first and last pictures fixed the camera in six of six shots, but [the acting looked unnatural in two of four](https://huggingface.co/Lightricks/LTX-2.5/discussions/84). We rely on pinned pictures, so neighbouring ones need different expressions.
- **More pixels do not always help.** Users of another model [disagree about it](https://huggingface.co/Comfy-Org/MiniMax-H3/discussions/30).
- **Sharpness scores mislead.** In the face example above, the bad original scored sharpest.

## The same fixes for animals, products and vehicles

The rule is the same: find the part people look at, draw it large, and time its cause and effect.

| | Animal | Product | Vehicle |
|---|---|---|---|
| **The "face"** | Eyes and head | Logo, dial, edge | Lamps, badge, body line |
| **Small detail** | Same head window | Render in Blender; no AI on exact parts | Same as product |
| **Casting** | Vary breed, build, markings, ears | Vary form, material, proportion | Vary shape, wear, colour |
| **Reference set** | Head close-up, front, side, back | Logo close-up, front, side, back | Badge close-up, front, side, back |
| **Timing** | Eyes and ears lead, tail last | Moves on contact, then rebounds | Body rolls 2 to 4 frames after a hit |
| **Repair** | Patch with a reference | Place the Blender part on top | Same as product |

These rows are ours, not test results. ReDiverse should help more here than with people, because it varies pose, shape and setting.

**Size changes speed.** Film-miniature practice [scales time by the square root of size](https://www.oreilly.com/library/view/visual-effects-society/9780240812427/18_Appendixa.xhtml)†. Against a person's timing, a 30 cm animal's movements take about 0.4 times as long, and a 6 metre creature's about 1.9 times (our sums).

We found no animal movement library cleared for commercial use. The largest dog set we opened, [DogML](https://github.com/SCUT-BIP-Lab/T2QRM), shows no licence.

## Build sheet for *Iron Kick*

For whoever builds it. Values are starting points at 24 frames a second, assembled from game, film and laboratory sources. No published chart for a film flying kick was found.

### 1. Kick timing card

**C is the contact frame**, in world time (before any slow motion).

| World frame | What happens |
|---|---|
| **C−20 to C−13** | Last step and crouch. Must be seen; it gives the weight |
| **C−12** | Take-off |
| **C−12 to C−5** | Rise. Hips lead, knee folds, foot last. Hips peak near C−4 |
| **C−4 to C−1** | Leg snaps out. Foot reaches top speed at C−1 or C |
| **C** | Sole meets ball. Ball already flattening. Clear outline of foot, ball and face |
| **C+1** | Ball at its flattest. Deep slow time starts here |
| **C+1, held** | The frozen strike and the orbit |
| **After the hold** | Return to full speed over 4 to 8 screen frames. Ball at full speed within 2 to 3 world frames |
| **About C+4** | He lands |
| **Next 14 to 24** | Recoil and landing. Do not cut this short |
| **Last 8 to 12** | Settle. Never stop dead |

- **Flight is physics.** Take-off to landing here is 16 frames, which means the hips rise about 0.54 m. A 0.78 m rise needs about 19 frames. Never slide him sideways to buy time.
- **Why the snap is 3 to 4 frames.** In a study of trained kickers, extension took [11% of a 1 to 1.5 second kick, and recoil 69%](https://pmc.ncbi.nlm.nih.gov/articles/PMC5571909). Those were roundhouse kicks at a pad, not flying kicks.
- **Fix the recorded kick.** Those feet slowed from about 13 to 15 m/s to 6 to 7 m/s by contact. Retime ours so top speed lands 0 to 1 frame before contact. Smooth last, and never across C.
- **Film the strike four times slower:** C−20 to C+2 becomes **89 filmed frames** (LTX needs a multiple of 8, plus 1). Counting from 0, C lands on frame 80, the end of a block. The leg snap becomes 16 frames, or two blocks.
- **Speed it up with blur** by averaging 2 of every 4 filmed frames. Use a single sharp frame at C.

### 2. Order of events at the frozen impact

1. Run-up, leap and snap at full speed.
2. Contact, with the ball flattening on that same frame. No gap: slow motion stretches any gap.
3. Drop into deep slow at C+1. Freeze earlier and it looks like a near miss.
4. Dust jumps, nearest the strike first, then spreading outward.
5. The camera circles; he holds the pose. Dust, apron and hair keep creeping. Use a breath or a small eye movement, with no blink on a pinned picture.
6. His face reaches us at **128 pixels wide or more, nearer 170**, for about two seconds.
7. Time returns. The ball tears away at full speed.

The long freeze replaces the usual 2 to 6 frame "hit stop". Do not use both.

**The comic stop (our design).** B is the frame when the ball meets the broom.

| Frame | What happens |
|---|---|
| **B−8 to B−4** | The broom sweeps into the ball's path, so the stop is hers, not luck |
| **B to B+1** | Bristles bend; ball loses its speed |
| **B+2 to B+3** | Ball dead still. Her skirt and the dust arrive late |
| **Next 8 to 12** | A beat. She does not flinch or look up |
| **After** | She goes on sweeping. Dust settles over 8 to 20 frames |

### 3. Script checks on the grey film

Fail the shot if any of these is true. Tune the limits once on clips you like.

- Foot misses the ball by over 1 cm, or sinks in over 2 cm, at C.
- The ball moves before C, or more than 1 frame after.
- Foot's top speed is more than 2 frames before C.
- A planted foot slides: [toe under 5 cm high and faster than 0.2 m/s](https://github.com/nv-tlabs/kimodo/blob/main/docs/source/benchmark/metrics.md), in over 2% of contact frames.
- Hips leave the gravity curve by over 3 cm, or sideways speed changes by over 5%.
- Hips, chest, leg and cloth all stop on one frame.
- Nothing moves for 8 screen frames.
- Foot, hand or face crosses over 4% of the picture's width per filmed frame.

Then view nine black outlines, C−4 to C+4, and the grey film once on a phone.

### 4. Casting procedure

1. Write 24 different adult cooks. Vary age, face shape, hair, build, clothes and one memorable feature. Include the three already written. Do not lean on "beautiful".
2. Paint two random starts of each in our current painter and in [Z-Image](https://huggingface.co/Tongyi-MAI/Z-Image), with the same framing, light and lens. Remove broken pictures and show one per person per painter, unlabelled.
3. The owner picks the best of four, repeatedly, with "none" allowed. Log one word on why. Keep about four.
4. Paint 6 to 8 variations of each, changing one trait at a time. Pick again, down to two. Expect about 25 choices in all.
5. Stress-test both in the film's light and at the film's face size: front, three-quarter, profile, calm and effort.
6. Fix a reference set: large front face, both three-quarters, profile, full body front, side and back, and 2 to 3 expressions. Make every view from the **original** face, never from the last view.
7. Fix a [50 to 80 word description](https://ltx.io/blog/how-to-maintain-character-consistency-in-ai-video) and paste it unchanged into every prompt.
8. Paint the key pictures with flattering light already in them. Give neighbouring pictures different expressions, such as effort, then calm.

### 5. Face-window method

1. **Same camera position, tighter window.** Moving a second camera closer changes the shape of the face, and it will not fit back.
2. Make the window square, about 2.5 times head height, following the head smoothly. Hold its size steady.
3. Render it at 768x768 as grey layout, plus a mask of face and hair. Leave out anything passing in front.
4. Paint 2 to 3 large portraits in that window, from the approved face, in the film's light. Confirm first that our way of pinning several pictures also works here.
5. Film it with the same adapter, frame count and slow-down. It has as many pixels as a 576x1024 frame, so expect about the same time per frame.
6. Enlarge the wide film to 1080x1920 **first**, then place the face.
7. Take broad light and colour from the wide film, and fine features from the new face. Feather through hair, not along the jaw.
8. Pin features to the old face. If the old face collapsed, pin to Blender's head points. Fade out as he turns away.

The head fills about 300 pixels of window height, which makes the face roughly **185 to 200 pixels wide**, against 45. Back in the 1080-wide film, that 45-pixel face covers about 84.

**Biggest risk:** the wide take and the window take are two performances, so the heads may not match.

### 6. Draft, pick, repair

1. Draft four random starts, first pass only: 288x512, `guidance_phases: 1`, with the same pins and layout.
2. Reject by machine only for a missing or extra limb, a long mismatch with the 3D outline, a cut or a colour jump.
3. The owner picks one or two, unlabelled. If all four share a fault, fix the layout, not the start.
4. Finish those with the same start and settings, two passes. Keep a lossless master.
5. Repair a **crop** with an approved still as reference, 2 to 4 tries. Paste back only the patch, with matched colour and grain. In WanGP, the free program that runs our video model, [the layout version has no mask option](https://github.com/deepbeepmeep/WanGP/blob/main/models/ltx2/vfx.py). Switch to ordinary LTX-2.5; the patch will not follow the layout.
6. If the body moves wrongly, refilm that stretch from a corrected layout. Exact props come from Blender.
7. Stop after three tries per fault. Then change the layout or hide it.

### 7. Tools, licences and verdicts

| Tool | Licence | Verdict |
|---|---|---|
| [LTX-2.5](https://github.com/Lightricks/LTX-2) and its add-ons | Own licence; free below $10M revenue | **Use** |
| [FLUX.2 klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) and [Z-Image](https://huggingface.co/Tongyi-MAI/Z-Image) | Apache 2.0 | **Use** both for casting; klein for key pictures |
| [WanGP](https://github.com/deepbeepmeep/WanGP/blob/main/LICENSE.txt) | Films may be sold; credit asked on direct sale | **Use**, but not its face refiners |
| [FaceRefine-Plus](https://github.com/AnniCodex/ComfyUI-H3-FaceRefine-Plus) | Code MIT | **Port the alignment and colour maths only** |
| [VideoFaceDetailer](https://github.com/ryukbk/ComfyUI-VideoFaceDetailer) | AGPL-3.0 (strict sharing terms) | Borrow the idea, not the code |
| [LTX Face Restore](https://github.com/JonathanColetti/ltx-face-restore) | Code MIT; weights LTX | Later, only on a high-memory machine |
| [Kimodo](https://github.com/nv-tlabs/kimodo) SOMA models | Code Apache 2.0; NVIDIA Open Model | **Use** to pin the contact pose |
| [pybvh](https://pypi.org/project/pybvh/) | MIT | **Use** for motion checks |
| [Practical-RIFE](https://github.com/hzwer/Practical-RIFE) | MIT | Only to smooth slow footage before blur |
| [ReDiverse](https://huggingface.co/ReDiverse/FLUX.2-klein-4B-ReDiverse) | Apache 2.0 | Optional, for poses and settings |
| [Qwen-Image-Edit-2511](https://huggingface.co/Qwen/Qwen-Image-Edit-2511) | Apache 2.0 | Optional still relighting; may need a compressed version |
| [LTX Ingredients](https://huggingface.co/Lightricks/LTX-2.5-22b-IC-LoRA-Ingredients) | LTX | Hold. The reference sheet [stayed on screen in 3 of 8 tests](https://huggingface.co/Lightricks/LTX-2.5-22b-IC-LoRA-Ingredients/discussions/3) |

**Licence traps. An open code licence does not clear the model files it downloads.**

- **[MiniMax H3](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE):** excludes the US, EU, UK and South Korea, and bars showing its **results** there. This rules out FaceRefine as shipped and WanGP's H3 Face Refiner.
- **InsightFace files:** [non-commercial research only](https://github.com/deepinsight/insightface). WanGP's face refiners [download them](https://github.com/deepbeepmeep/WanGP/blob/main/postprocessing/face_refiner/bridge.py). So its TaoMate refiner is not clean either, though TaoMate itself is Apache 2.0. The same goes for likeness scores built on them.
- **[UnderPressure](https://github.com/InterDigitalInc/UnderPressure)** (foot fixing): no commercial use.
- **Kimodo SMPLX model:** research only. Use SOMA.
- **[LBM relighting](https://huggingface.co/jasperai/LBM_relighting):** non-commercial. **[FlashRelight](https://github.com/vivoCameraResearch/FlashRelight):** no licence found.
- **[LTX-Best-Face-ID](https://huggingface.co/Alissonerdx/LTX-Best-Face-ID/discussions/20):** commercial status unanswered.
- **[QuantFunc](https://github.com/QuantFunc/ComfyUI-QuantFunc/blob/main/LICENSE):** closed engine with separate terms. Avoid.
- **[NeDO](https://github.com/zhojyu/nedo)** (learned cloth, works with Blender): the code is Apache 2.0, but its trained files are [reportedly research only](https://huggingface.co/darkaIO/nedo-full-cpu). Use Blender's own cloth until that is cleared.
- **[MAGI-2](https://runtimewire.com/article/sand-ai-magi-2-base-model-weights-license):** commercial use needs a written agreement, and it needs eight very large graphics cards.

### 8. One test order

Units are our estimates for the 16 GB T4 at about 1.3 an hour, with some loading time.

| Test | Pass if | Units |
|---|---|---|
| **1. Grey kick and stop** | All script checks pass; cause is clear with sound off | 0 |
| **2. Big face, same 3 seconds** (gate) | See below | 2 to 3 |
| **3. Casting** | One cook picked gladly, and still himself in the stress test | 3 to 10 |
| **4. Strike, 4x slow** | Whole foot, ball flat at C, blow within 2 played frames of the grey film | 1 to 2 |
| **4b. Muse and Omni**, same 3 seconds as our own tool | See below. **Ask the owner before spending** | 0 (about Rs 50) |
| **5. Draft match** | Draft and full take share poses and timing; draft under 15 minutes | 1 to 1.5 |
| **6. Four drafts, finish best and worst** | Owner still prefers the same one | 2 to 3 |
| **7. Patch repair**, up to three faults | Owner cannot find the edge in 4 of 5 looks; same person | 1 to 3 |

**Total: about 10 to 23 units** of the 1,000 available. The earlier idea of remaking the winner on a bigger machine (about 16 units, range 7 to 34) stays as a later option.

**Test 2 is the gate.** Use *Monsoon*, so it need not wait for casting: one second facing us, one turning, one ducking.

- **First, view the window film alone.** Is the face clear, and is it the same woman? If not, size is not the main fault. Stop, and rethink the framing, window and repair plans.
- **Then compare three versions:** the wide film, face pasted, and face pasted with colour and alignment. A pasted version must win five of six blind looks, with no patch or wobble on a phone.
- **If the face is clear but does not fit,** keep the closer framing and drop the window. Try starting the window from the enlarged wide film.

**Inside test 4,** use two random starts at stated speeds of 24 and 48 frames a second. Give the grey guide matching time. Then try C at mid-block by starting one frame earlier, at C−21. Leave out the words "slow motion" as a separate comparison.

**Test 4b asks whether a stronger paid video AI should replace our painting step.** Added 2 January 2027; the owner approved the test, not the spending.

- **Before paying,** check the tool's own page for three things: does it take a guide video, does it output vertical, and what does it charge for input? Our figures come from other sites. Try the same clip with Google Flow's free daily credits first, if it accepts one.
- **Give each the same things:** three seconds of grey film (72 frames: C−20 to C at full speed, then the freeze and the start of the orbit), the chosen cook's picture, the same words, vertical, 720p. Paint the same 72 frames with LTX to compare.
- **[Omni 1.2 Flash](https://braindetox.kr/en/posts/gemini_omni_1_2_flash_video_api_price.html):** about $0.07 a second, clips of 3 to 15 seconds. Motion clips it follows are reportedly limited to [three seconds](https://letsdatascience.com/news/google-launches-gemini-omni-12-flash-with-15-second-video-ch-678ef595), so it may not follow a whole film of ours.
- **[Muse Video 2](https://www.digitalapplied.com/blog/meta-muse-video-2-image-2-price-length-access):** about $0.08 a second, clips of 4 to 30 seconds. Resellers list [a video-editing mode](https://www.pixazo.ai/models/muse-video). Nobody has confirmed that it keeps an exact camera and timing. Judge only the first three seconds.
- **Pass, both parts:** (1) contact within 2 frames of the grey film, a true freeze, the same camera path, and the right limbs; (2) the owner prefers it to ours, unlabelled.
- **Then:** passes both, try it on a second, unlike subject before changing the method. Looks better but ignores the guide, use it only for shots that need no exact control. Otherwise drop it.
- **Cost:** one try each is about $0.53, plus any minimum top-up or charge for input. One clip proves little; ask again before more tries.

**If test 5 fails,** stop bad takes from the live preview after the first pass instead.

## One decision that is only yours

Lightricks offers an official [Slow-Motion-Control add-on](https://huggingface.co/Lightricks/LTX-2.5-22b-LoRA-Slow-Motion-Control) for LTX-2.5. Downloading it means accepting its terms and sharing your contact details for marketing. **Nobody should accept that for you.** We could not read its page. We do not know if it works with our 3D layout or fits our machine. An unofficial guide suggests [about 24 GB of graphics memory](https://ltxworkflow.com/models/ltx25-lora-slow-motion-control)†; ours has 16. The plan above does not need it. Consider it only if dust or cloth still looks wrong in deep slow time.

## Conclusion

Our advantage is the 3D scene. Most makers must guess where a face is, when a foot lands or which limb is missing. We already know, and we have barely used that knowledge after filming starts. That makes the cheapest next step a script and one three-second test, rather than a new model.

It also marks the limit. These methods can protect a good face and an honest hit. They cannot tell us whether the cook is worth watching or the grandmother is funny. Those stay with you, so your time belongs in casting and in the grey film.
