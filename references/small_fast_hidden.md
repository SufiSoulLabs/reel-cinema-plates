# Draw it bigger, slower, or yourself

**No setting or add-on we found cures these faults for good. A fixed way of working should stop most of them, for any subject.** Three of the four faults share a likely cause: the thing is too small, or moves too fast, for the AI to draw. So draw small things bigger, draw fast things slower, and lay small hard objects over the film straight from our 3D scene. For extra limbs, guide the painter with our 3D scene, then check every picture against it. The overlay is the surest. The rest are well reasoned but unproven with our tools; we ran none of them for this report.

## What to do, in order

| | Fault | Likely cause | Fix | How sure | First test |
|---|---|---|---|---|---|
| **1** | Bullets and other small props change | Smaller than the smallest block the video tool works in | Leave them out of the AI's pictures, words and layout. Lay the Blender version on top | **High** on shape, size and place; blending in needs care | Overlay the bullets on one finished shot |
| **2** | Hands break when small | The first draft is made at half size, so a hand gets about one block | Draft at full size. If that is not enough, film the hand as its own close-up and paste it back | **Medium**: cause well supported, cure untested on hands | Finish our full-size against half-size test |
| **3** | Fast limbs smear | The video tool squeezes 8 frames into one | Slow only the fast moment in 3D, film it, then keep every 4th or 8th frame | **Medium**: cause confirmed by the makers, cure untested with our layout | The half-second hand drop, at normal speed, 4 and 8 times slower |
| **4** | Extra or wrong limbs under clothes | The painter guesses what the cloth hides | Skeleton guide, real 3D clothing, up to four tries, and a check against the 3D scene | **Medium** for the guide, **low** for the automatic check | Run the check on pictures already accepted and rejected |

## Small props: stop asking the AI to paint them

**Proven:** LTX, our video tool, works in [blocks of 32 by 32 pixels and 8 frames](https://arxiv.org/abs/2501.00103). **Our sum:** in the half-size draft, a bullet 10 pixels wide covers about a sixth of a block.

**One maker's report:** after [48 AI runs, none kept the cars stable](https://github.com/mcanozkulekci/youtube-comfyui-workflows/blob/main/videos/11-claude-blender-full-film-workflow/README.md) through a crash. He rendered the cars in 3D and used AI for the smoke and people. Another user found that [naming a person as "out of frame" brought them into 6 of 10 clips](https://huggingface.co/Lightricks/LTX-2.5/discussions/92).

**Our own observation (28 December):** our 3D bullets were sharp and correctly placed. The painter blurred them, invented new ones on her fingers when the words put bullets in front of her palm, and hung them on strings when the words said "thread". So props must leave the words too.

**Our rule to try:** overlay anything under 32 pixels, and preferably anything hard or shiny under about 100. Light it with the painted scene's colours, let hands and posts hide it correctly, and add the same grain over everything last. Do not repaint afterwards.

## Hands: give them more pixels before the first draft

**Proven in the code:** our current two-step setting [draws the first draft at half width and half height](https://github.com/deepbeepmeep/WanGP/blob/main/models/ltx2/ltx_pipelines/distilled.py). **Our sum:** hands 40 to 90 pixels wide then get roughly one block, too little for five fingers.

**One developer's advice, for faces:** make them [at least 150 to 200 pixels wide](https://github.com/dgrauet/ltx-2-mlx/issues/188). A maker using a different video tool disagrees that a larger picture helps and says [only the head's share of the frame matters](https://github.com/Carasibana/ComfyUI-H3-FaceRefine). Our unfinished test should settle it for us.

**If a full-size draft is not enough, film a close-up.** Keep the same camera view, enlarge only the window around the hand, film that, and paste it back at the wrist or sleeve. [A tool for faces](https://github.com/JonathanColetti/ltx-face-restore) already does this with LTX on a 16 GB card. We found nobody doing it for hands. Aim for about 300 pixels wide. The method should suit a paw, wheel or watch too.

**For stills,** use the same enlarge-and-repaint step, guided by our 3D hand. Older studies show [modest gains](https://arxiv.org/pdf/2409.03644), and the guide must line up: in one, the hand score [fell from 0.79 to about 0.4](https://arxiv.org/html/2411.04332v1) when it did not.

## Fast limbs: film the moment slowly, then speed it up

**Confirmed by LTX's makers:** blur in fast motion is ["a known limitation… not a missing setting"](https://github.com/Lightricks/LTX-2/issues/194). They also say that [writing "do not smear" generally does not help](https://github.com/Lightricks/LTX-2/issues/333) and suggest filming the fastest beats as separate short clips.

**One developer's method:** stretch the fast moment, redo it, then drop the extra frames. On LTX he needed [16 times, because 8 barely changed anything](https://github.com/matlowai/ComfyUI-MAINodes/blob/main/DEROPE_ANY_MODEL.md). But he was repeating frames and lightly repainting a finished clip.

**Our inference:** we should do better, because Blender can supply every true in-between position and nothing smeared goes in. At 8 times slower, our half-second drop plus its run-in and run-out is 225 frames, shorter than the 353-frame take we have already made. Fix the first and last pictures so it joins cleanly, and add natural blur afterwards.

**Pass mark:** a countable hand on five of the six fastest frames, in two separate tries. If slowing fails, size is the likelier problem, so use the close-up. Then try a kicked ball or a wing.

## Wrong limbs: compare every painting with the 3D scene

**Our own observation (corrected):** with a skeleton guide, the first version of four of the five key pictures was right. The fifth had a third hand: her real hand was outside the picture, but the words still described it, so the painter added one. Our outline check passed it. So describe only what the view shows (`out_of_picture` in `scripts/skeleton.py` lists what it cuts off).

**Our inference:** put the cape or skirt into the 3D guide as real cloth, and make left and right boots differ where the story allows. If four tries fail in the same place, change the guide, not the luck.

**For checking, measure distance first.** This changes our last report, which put body-part colouring first. An outline check cannot see a third leg in front of the body. A distance map (how far each point is from the camera) should catch many of these, and the idea suits a horse, car or lantern too. That is our inference. Run the same free distance tool on both our plain 3D render and the painting, then compare them part by part.

A robot-video project [already rejects bad clips in a similar way](https://arxiv.org/pdf/2612.01632), but we found no published test on painted people or loose clothes. Two legs side by side at the same distance could still fool it.

**Do not hand the verdict to an AI checker.** One hand checker catches [only 28 to 37% of broken hands](https://github.com/tablesizedogo/ai-hand-defect-detector) while wrongly flagging one good hand in ten. Your eye stays the final judge.

**Test it first** on about 30 good and 30 faulty pictures, including at least 20 good ones with loose clothing, plus an animal and a vehicle. Our suggested pass mark: it catches 80% of whole-limb faults and wrongly drops fewer than 15% of good pictures.

**Licence note:** use [Depth Anything 3 Base](https://huggingface.co/depth-anything/DA3-BASE), which is free for commercial use. Avoid [MoGe-2](https://huggingface.co/microsoft/moge-2-vits-normal), whose model files are now non-commercial.

## Conclusion: decide by size and speed before filming

Before each shot, Blender can tell us how big and how fast every hand, wheel or prop will be. Anything too small gets a close-up or an overlay, and anything too fast gets slowed. The rule never asks what the subject is.

Two things remain unknown: whether full-size drafts fit our usual 16 GB machine for long takes, and whether slowed layouts stay natural in rain, hair and cloth. If the hand tests fail, move the camera closer or stage a simpler hand shape.
