# What the AI gets wrong, why, and what we found

One page in place of three research reports (27 and 28 December 2026), corrected by our own tests. The rules that came out of it are in the [handbook](../HANDBOOK.md); tools and licences are in [`sources.md`](../carry-forward/skills/carry-forward/references/sources.md).

**Three causes explain almost every fault:** the thing is too **small** to draw, it moves too **fast** to draw, or it is **hidden** and has to be guessed. No setting or add-on cures these for good; a way of working does.

## Tested by us

| Fault | Cause | What worked | What did not |
| :--- | :--- | :--- | :--- |
| Bullets and other small props change | LTX works in [blocks of 32 by 32 pixels and 8 frames](https://arxiv.org/abs/2501.00103); a bullet is a sixth of a block | Our 3D ones laid over the film, and left out of pictures, words and layout | Three wordings |
| A dropping hand, a face the camera rushes at | Its makers call it ["a known limitation… not a missing setting"](https://github.com/Lightricks/LTX-2/issues/194) | Film the moment 4 times slower, then speed it up. One hand and one face so far | Drafting at full size: fingers broke at the same frame |
| Deformed bodies | Our first people were tubes: head 6 cm too high, chest half as wide as a real one. The painter copied them | A true body, real hands | More words; a detailed grey figure |
| Extra limbs | Hidden limbs are guessed; words mentioned what the view cut off | Turn the hero so limbs show; skeleton guide; describe only what is in view | Trusting the outline check alone |
| Another face, other clothes | Each picture was painted on its own | One cut-out of the hero given to every painting | Words alone; an uncut picture |
| A hero changing halfway round an orbit | The video invents what it has not been shown | Pictures pinned along one take, every 60 to 160 frames | Joining short pieces |

## How bad the models are, so nobody blames only the scene

- People marked faults in 37% of pictures from a leading painter, mostly bodies, hands above all; one person scored 80 of 100, two 43, a group 16 ([MagicMirror](https://arxiv.org/pdf/2509.10260)). **Prefer one person, large.**
- Paying does not solve it: the best of ten editors scored 0.65 for bodies touching, while AI judges gave the paid ones about 0.98 ([MPIE-Bench](https://arxiv.org/abs/2607.27616)). One free hand checker finds [28 to 37% of broken hands](https://github.com/tablesizedogo/ai-hand-defect-detector). **The owner's eye is the judge.**
- A guide is traced blindly, faults included ([study](https://arxiv.org/pdf/2403.00467)). A free tool kept to a 3D layout [better than a paid one](https://arxiv.org/abs/2611.16217), so exact staging is where we can win; painted people and surface beauty are where paid tools lead.

## The main bottleneck (researched 28 December 2026, not yet tested alone)

**The part people look at is drawn too small.** On *Monsoon* her face was about 45 pixels wide in the video model's picture, one and a half of its 32-pixel blocks, and by our reading of the code the first draft runs at half that. It fell apart at 1.5 s as she ducked; at about 170 pixels, at the end, it is crisp. (That ending was also filmed slowly, so size is not the only difference.) On LTX-2.3 a face of 70 pixels [lost its likeness at every quality setting](https://github.com/dgrauet/ltx-2-mlx/issues/188).

- **Working target:** the subject's "face" (a face, a dial, headlamps, an animal's eyes) at least 128 pixels wide when it matters, near 170 at the great moment. Ours, not a published limit.
- **A bigger GPU alone does not do it:** the same framing at 1088 wide gives about 85. Come closer first.
- **In a full circle, spiral:** wide while the hero faces away, mid-thigh or closer as the face arrives, then hold about two seconds.
- **Pixels do not make beauty or awe.** Those are casting, light and clothes, and the idea and its timing.
- **Rigid things that must stay exact** (products, vehicles, buildings) are better rendered whole in Blender.

Full report, with light, lenses, casting, paid tools and pass marks: [`hero_shot_bottleneck.md`](hero_shot_bottleneck.md).

**Tests, cheapest first:** cast (three painters, 12 faces each, the owner picks); the same 3 seconds with the face at 45, 90 and 180 pixels, then one phase against two; [LTX Face Restore](https://github.com/JonathanColetti/ltx-face-restore) on a close stretch (wants 25 GB of ordinary memory); four takes, the owner picks; full HD on a bigger Colab GPU; a paid model only with the owner's yes.

## Not tried yet, in this order, only if a fault comes back

1. **Film a small hand or face as its own close-up** from the same camera, about 300 pixels wide, and paste it back at the wrist or collar. Done for [faces with LTX on 16 GB](https://github.com/JonathanColetti/ltx-face-restore), by nobody we found for hands.
2. **A painter that follows distance:** [Z-Image-Turbo with depth](https://huggingface.co/alibaba-pai/Z-Image-Turbo-Fun-Controlnet-Union-2.1) (Apache 2.0), started from our coloured render. A [free kit](https://github.com/arasarkan/blender-zimage-6gb) does it from Blender in 6 GB.
3. **Compare distances, not only outlines,** between our 3D and the painting, with [Depth Anything 3 Base](https://huggingface.co/depth-anything/DA3-BASE): an outline cannot see a third leg in front of the body. Try it on about 30 good and 30 faulty pictures first.
4. **Better skin, hair and cloth in 3D with a lighter repaint** ([0.35 strength in one study](https://arxiv.org/html/2602.11117v2)). MetaHuman if a face still looks computer-made; read its terms first and expect days of setup.
5. Paid models, only with the owner's yes.

Change one thing at a time, same words and seeds. From 10 bad pictures in 20 to 3 is real; from 6 to 3 may be luck.
