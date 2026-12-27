# Fix the body before replacing the painter

**Both are at fault, but the layout should be fixed first.** Our own block figure was the wrong shape, and side by side the paintings repeat that shape. Published tests show that AI picture tools can copy a guide's mistakes. You are also right that the models are not good enough by themselves: they often break bodies with no layout at all, and hands most of all. The best way forward is to paint the corrected body, repaint each person large and place them back into the shot, then let your eye choose from several versions. If bodies still fail, change to a painter that follows a depth map, or build the person in 3D and use AI only for a light finish. The corrected body is built but **has not been painted yet**, so nobody can say it cures the problem. No source we found gives a percentage split of the blame.

*How to read this report. **Read** means our research opened the source, or the page itself, and read its text. **Search only** means we saw a search summary, not the page. **Inference** is our reasoning. **Ours** is our own measurement or project record. We judged no other creator's pictures by eye.*

## Our old figure gave the painter a wrong body

These are our own measurements of the old block figure.

| Body part | Old block figure | Real body | What that means |
|---|---|---|---|
| Head | 6 cm too high | – | The neck reads as stretched |
| Mid-chest width | 14 cm | 30 cm | Less than half the proper width |
| Waist, front to back | 25 cm | 16 cm | Over half as deep again |
| Hips, front to back | 29 cm | 22 cm | About a third too deep |

**The layout fault is proven.** Its link to the paintings is strong but not yet proven. We compared them side by side; we have not swapped only the body and painted again.

Published work points the same way. A 2026 team makes bad-anatomy pictures on purpose by damaging the pose skeleton and keeping the same words (**read**, [ASAP](https://arxiv.org/pdf/2605.25759)). An older study found that ControlNet, a tool that makes a picture follow a guide, traces outlines "blindly", even wrong ones (**read**, [2024 study](https://arxiv.org/pdf/2403.00467)). That study used objects, not people.

There is a limit to this evidence. Our project notes say the current painter is FLUX.2 klein 4B. It looks at the layout as a picture; it is not locked to it. So it can copy a bad body, correct it, or invent a new fault (**inference**). We found no published test of how often it does each.

## The models also break bodies without our help

In one large study, people marked faults in **37% of FLUX.1-dev pictures**, across all subjects. Among the faulty pictures from all the models tested, about 62% had body errors, and hands were the largest named group (**read**, [MagicMirror](https://arxiv.org/pdf/2509.10260)). On prompts chosen to test anatomy, the same model failed **45% of the time**. Special training cut that to 27%, not to zero (**read**, [ASAP](https://arxiv.org/pdf/2605.25759)). These figures are for an older model working from words alone. They are not a failure rate for our painter.

More people makes it worse. FLUX.1-dev scored 80 out of 100 with one person, 43 with two and 16 with a group (**read**, [MagicMirror](https://arxiv.org/pdf/2509.10260)). Small faces and hands in wide shots also come out worse, according to another team's examples (**read**, [FairHuman](https://arxiv.org/pdf/2507.02714)). A thumb on a small figure can be too few pixels to survive, even when the layout is right (**inference**).

**Paying more does not remove the problem.** A July 2026 test of ten editing models, including three leading paid ones, gave the best a body score of only 0.65 (**read**, [MPIE-Bench](https://arxiv.org/abs/2607.27616)). That test used people touching each other, which is harder than one person alone, and newer models have come out since.

**Your eye should outrank the AI checker.** In the same test, AI judges gave the paid models about 0.98 while people could still see fused limbs (**read**, [MPIE-Bench](https://arxiv.org/abs/2607.27616)). Another study found that GPT-4o missed clear six-fingered hands (**read**, [distortion study](https://arxiv.org/html/2503.00811v1)). So when you see a deformation and the assistant does not, we should believe you.

## One small test can separate the two faults

Use one shot that failed. Keep the painter, words, picture size and seeds the same. A seed is the number that fixes the random start, so matching seeds makes the comparison fair. Paint ten of each version:

| Version | Body in the layout | How it is painted |
|---|---|---|
| A | Old block figure | Whole frame |
| B | Corrected body | Whole frame |
| C | Corrected body | Person painted large, then placed back |

Before painting, check that the corrected body shows every finger and both thumbs that the camera should see. Then shuffle the pictures, hide the labels, and mark each one pass or fail yourself.

| What you see | What it means | What to do |
|---|---|---|
| A fails, B passes | The layout was the main fault | Use the corrected body everywhere |
| B fails, C passes | The person was too small in the frame | Repaint people large as a normal step |
| All fail with the **same** fault | Something in the setup still causes it | Lay the body outline over the picture and look again |
| All fail with **different** faults | The model cannot hold this pose | Try an easy standing pose, then change the method |

Ten of each will show only a big difference. **One or two pictures prove nothing.** Our project notes record about a minute per picture for this painter on the free T4. Thirty pictures would then take about half an hour, plus set-up and the work of placing people back. This test is our own design; no published study has run it.

**One of our earlier results needs care.** The project handbook says our earlier, more detailed figure painted as a stiff mannequin, while plain blocks gave a more living woman. That figure had modelling faults, and the painter copied them. So the lesson is not "more detail is better". The body needs the right proportions, a natural pose and the outline of the real clothes, in plain grey (**inference**). Watch version B for that stiff look as well as for wrong shapes.

## If bodies still fail, change the method in this order

**First, make large repaints routine.** Cut out each person with some background, enlarge the cut-out, repaint it with the corrected body as guide, and place it back using the exact mask from Blender. Tools for finding, enlarging and repainting a region already exist (**read**, [Impact Pack](https://github.com/ltdrdata/ComfyUI-Impact-Pack)). A light touch-up improves skin and cloth but keeps a wrong body, so wrong anatomy needs a strong repaint (**inference**). We found no published success rate for this on small figures.

**Second, try a painter that follows depth.** A depth map tells the painter how far away each surface is, and Blender can export an exact one. In two studies using older models, depth was the best single guide for matching a body pose ([study one](https://arxiv.org/pdf/2411.08663), [study two](https://arxiv.org/html/2411.18068v2), both **read**). In the second, a plain rendered picture was the weakest. The first also warns that **even a correct guide does not guarantee a correct body**.

| Option | Why try it | Catch |
|---|---|---|
| **Z-Image-Turbo with its depth control** – first choice | Follows depth and pose; open Apache 2.0 terms ([control card](https://huggingface.co/alibaba-pai/Z-Image-Turbo-Fun-Controlnet-Union-2.1), **read**) | Its makers say the main model fits 16 GB cards ([card](https://huggingface.co/Tongyi-MAI/Z-Image-Turbo), **read**). We found no test with depth control on a 15 GB T4 |
| **Qwen-Image-Edit-2511 with a "make it real" add-on** | Reported on a T4 at 135 seconds per edit ([test record](https://github.com/unslothai/unsloth/pull/26299), **read**); the add-on is made for this job ([Anything2Real](https://huggingface.co/lrzjason/Anything2Real), **read**) | No depth lock. Our notes say Qwen without this add-on kept a doll look |
| **Qwen-Image-2.1 with depth control** | Reported as the top open editing model ([Arena](https://x.com/arena/status/2102416020678008986), **search only**) | Its [licence](https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE) allows research only, not commercial use (**read**). Leave it out |
| **Paid models, such as Nano Banana 3** | A useful comparison; reported at about [$0.03–0.11 a picture up to 4K](https://www.eesel.ai/blog/nano-banana-3-pricing) (**search only**) | Costs money, terms not checked, and no proof that it holds a layout better |

This order is our judgement, not a published ranking. If any download asks us to accept terms, we stop and ask you. The same goes for any paid test.

**Third, let 3D make the body.** If a shot depends on exact hands or an unusual pose, render a realistic human in 3D and use AI only to soften the computer look. This gives the most control over the body (**inference**). Two professional examples appear to work this way: [a film using MetaHumans](https://www.unrealengine.com/spotlights/crafting-stylized-digital-humans-on-daughter-of-the-inner-stars-with-metahuman-and-ue5?lang=en-US) and [an architecture studio using scanned people](https://blog.chaos.com/ai-xoio-pipeline) (both **search only**). The risk is plastic-looking skin, hair and cloth in close-ups.

**Do not animate a broken still and hope the video repairs it.** One maker of a layout-to-video process warns that a mistake in the first picture gets animated too (**read**, [fal](https://blog.fal.ai/from-clay-3d-render-to-a-real-action-short-a-3d-to-ai-pipeline-with-total-control/)). Some video tools, such as Seedance, are different: creators give them crude blocks for movement and separate photo-like sheets for the person (**read**, [example](https://higgsfield.ai/@imaterialprod/blogs/from-grey-boxes-to-a-100-second-episode-my-3d-previs-seedance-2-5-workflow)). That advice does not carry over to painting stills.

## Conclusion

Until now, every painter we tried may have been judged on a body that was already wrong. That makes those contests weak evidence about which model is best, so the next model hunt should wait until the A, B, C test is done.

A perfect painter is not a safe thing to plan around. A steadier plan is to get the body right in 3D, give each person enough pixels, make several versions, and let you reject the bad ones. **The next step costs nothing: paint the corrected body beside the old one on one failed shot.** That needs your eye, but no new licence and no credits.
