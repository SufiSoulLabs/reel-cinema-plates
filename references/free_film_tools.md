# Give the painter our 3D skeleton

**Yes, there are free tools we had not considered, and the first to test costs almost nothing.** Our painter works from a flat picture of the Blender scene, so it has to guess where the limbs are. Blender knows exactly. New free add-ons can hand the painter that knowledge as a stick figure (a skeleton) or a distance map (called depth). Test those first, in the painter we already use, together with doubling its working steps from 4 to 8. Second, try a rival painter, Z-Image-Turbo, which follows Blender's distance map directly. Third, give the video several painted views of the orbit instead of one, so it does not have to invent her back. None of this is proven for our shot: **I found no published count of extra limbs for any of these painting tools, and no open-tool example of a real-looking person in a continuous 10-15 second orbit.** I ran nothing for this report; it rests on makers' pages, code, papers and other people's project logs.

## Test in this order, cheapest answers first

First, watch the rough *Monsoon* film already being made. It will show which faults matter. Then change one thing at a time.

| Order | Test | Why this place | Passes if | Evidence |
|---|---|---|---|---|
| **1** | FLUX.2 klein 4B, our current painter: 4 steps against 8, then 8 with a **skeleton add-on** | Same tool, same machine, clean licence | Clearly fewer extra limbs, same beauty | Reported by a few users; no counts |
| **2** | **Z-Image-Turbo** with Blender's distance map, starting from our coloured render | Best documented small-machine route from Blender | Beats test 1 on limbs, and the owner likes the look | Its maker shows it working; people not covered |
| **3** | **Several painted views** pinned along the orbit in LTX-2.5, our current video tool | Aims at the hidden back and the changing face | Same woman all the way round, no jumps | Official feature; unproven on our shot |
| **4** | **Better 3D person and street**, with a lighter repaint | Leaves the painter less to invent | Owner picks it blind over today's version | Supported by two papers, neither on limbs |
| **5** | **Automatic limb check** against Blender | Throws out bad pictures before the owner sees them | Catches most of our known rejects, keeps good ones | Parts exist; the whole is our idea |
| **6** | **PixRenderer**, a new video tool made for this job | Free browser demo, but days old and landscape only | Whole body, right movement | Makers' own scores only |
| Reserve | **MOSS-Image** painter with skeleton add-on | Most complete new control set, but a new setup and slower | Only if 1 and 2 both fail | Makers' claims |

For tests 1 and 2, use the same frame, words and 20 seeds (a seed is the random starting point of a picture). *Monsoon* frame 124 is the fair one, because it has given three arms. Count extra and missing limbs first, looks second. Twenty is enough only for a big difference: a drop from 10 bad pictures to 3 is probably real, while 6 to 3 could be luck. At our usual 70 seconds a picture, 20 pictures take about 25 minutes; 8 steps will take longer.

## Fix the body plan before the painting begins

**Test 1: our own painter.** We run klein at 4 steps, its lowest setting. One developer found that [8 steps separated fingers that 4 had fused, while 12 invented a floating sword](https://github.com/fernandotonon/QtMeshEditor/pull/1056). That is one seed, so 8 is worth testing and more is not automatically better.

The bigger change is a [skeleton add-on for klein 4B](https://huggingface.co/xocialize/refcontrol-FLUX.2-klein-4B-pose-lora). Such an add-on is called a LoRA: a small file that teaches a model one extra skill. This one is free for commercial use, was trained partly on dance, martial arts and gymnastics, and is shown working at 4 steps. It is little known, and I found no outside review. I prefer it to depth for this fault because a skeleton says "two legs, here". Under a wide cape, a distance map only shows a lump.

**Our earlier depth test was also set up wrongly in our notes.** The [depth add-on's page](https://huggingface.co/thedeoxen/refcontrol-FLUX.2-klein-4B-reference-depth-lora) wants the distance map as the *first* picture, the trigger word `refcontrol`, and the slower full model at about 50 steps. Our handbook says to send depth second and uses the fast model. Correct that before judging it.

**Test 2: Z-Image-Turbo.** A free kit already [turns a grey Blender scene into a photo-like still](https://github.com/arasarkan/blender-zimage-6gb) on a small 6 GB laptop card, in about 35 seconds for a first version. Its [control add-on](https://huggingface.co/alibaba-pai/Z-Image-Turbo-Fun-Controlnet-Union-2.1) accepts distance maps and skeletons, and can also repair one marked area of a picture. Starting from our coloured render should keep our light, but that combination is my suggestion, not a published recipe.

**In reserve: MOSS-Image.** Its [skeleton add-on](https://huggingface.co/thedeoxen/MOSS-Image-pose-control-lora) follows body, hands and face, but the look must come from words, so our lighting would have to be described again.

**Skip two popular files.** The "Anything2Real" klein versions were [built for the larger 9B model](https://huggingface.co/lrzjason/Anything2Real) and will not fit ours. A [klein "anatomy fixer"](https://civitai.com/models/2324991/klein-anatomy-quality-fixer?modelVersionId=2617474) exists for 4B, but its author reportedly calls that version untested, and I could not see its licence.

## Show the video her back before it invents one

**What other makers do differently.** Well-documented small projects make many quick, rough takes and join short pieces. One 15-second film used [shots of 1.5 to 3 seconds and cost $6.19](https://github.com/Kilo-Loco/blockbuster-studio/blob/develop/docs/research/2026-09-outrun-promo-showcase.md). Another maker needed to [render the exact objects in 3D and let AI paint only people and smoke](https://github.com/mcanozkulekci/youtube-comfyui-workflows/blob/main/videos/11-claude-blender-full-film-workflow/README.md), after 48 whole-picture attempts failed. For us that points to keeping the bullets as real Blender renders laid over the film.

**The best bullet-time recipe found** freezes one instant, paints eight views of it, and [pins a view about every 24 frames](https://github.com/apsolut/bullet-time-comfyui) (one second) while LTX-2.5 moves between them. A full circle lasts 6.4 seconds and costs about $0.10 on a paid service. Its author says invented backs are the weak point. That is our advantage: Blender can supply the true back.

**Test 3 combines that recipe with our layout.** Paint the front and get it approved. Then paint each other angle from its own Blender still, using the approved front as the reference for her face and clothes. LTX's makers themselves advise [adding middle and last pictures](https://huggingface.co/Lightricks/LTX-2.5-22b-IC-LoRA-Layout-To-Render) to hold the look. Start with three pictures per piece, since pictures that disagree cause warping. In one project extra pictures [fixed the framing but not a drifting face](https://github.com/Kilo-Loco/blockbuster-studio/blob/develop/docs/research/2026-09-ltx-best-practices.md).

**The machine matters here.** On the 16 GB Google machine we usually get, our current setup accepts only a first and a last picture. So use short pieces covering 45 to 90 degrees, each sharing a picture with the next. Our large-machine route takes three pictures today and needs a small code change for more. Fifteen seconds in one go is a later experiment: LTX-2.5 [allows it if memory does](https://ltx.io/blog/how-to-make-longer-ai-videos), but I found no report of it on a machine like ours.

If we need a bigger machine, try our Colab units first, whenever Google offers one. Otherwise 24 GB cards were reported at roughly [$0.22 to $0.45 an hour](https://aliteq.com/runpod-vs-vast-vs-lambda-cheapest-gpu-cloud). I could not check those prices at the source.

**Test 6: PixRenderer** ([page](https://huggingface.co/Enderfga/PixRenderer), [demo](https://huggingface.co/spaces/Enderfga/PixRenderer)) turns a grey 3D video into a finished one at any length. It appeared on 25 December, makes landscape pictures only, and needs a 24 GB card. Its makers' test gives it [0.72 out of 1 for correct limbs](https://arxiv.org/abs/2612.41443), so it is no cure. Use a harmless test clip, because a public demo means uploading our work.

## Better 3D raw material and a stricter gate

**Test 4: dress the 3D woman and street.** The body tool we use has [free skin, hair, eye and dress packs](https://static.makehumancommunity.org/assets/assetpacks.html). Its community site reported closing services in October, so save copies soon. Poly Haven offers [Japanese wood walls, roof tiles, cobbles and lanterns](https://api.polyhaven.com/assets?t=textures), free for any use.

Then repaint more lightly. A strong repaint draws the body afresh, which is where extra legs can enter. One research team turned 3D people into realistic stills at a [repaint strength of 0.35](https://arxiv.org/html/2602.11117v2), chosen to stay aligned with the original. Our own test found the opposite for heavy repainting: plain blocks beat the detailed grey figure. Both can be true, so compare blocks with a heavy repaint against a well-dressed figure with a light one. A light pass cannot rescue a plastic face.

**If her face still looks computer-made, the next step is MetaHuman,** Epic's realistic digital people. Epic's terms now reportedly [allow use in AI workflows](https://www.metahuman.com/license), and a [free add-on](https://github.com/kvriel/MetaHumanForBlender) brings them into Blender. It needs the owner's Epic account, Unreal Engine and probably days of setup. I saw those terms only in search extracts, so read them live first.

**Test 5: use what Blender knows as the gate.** Tools that draw a skeleton over a finished picture have one slot per joint, so they can miss a third leg. [Sapiens2](https://raw.githubusercontent.com/facebookresearch/sapiens2/main/docs/SEG.md) instead colours every part of the body, left and right separately. We can compare that with Blender's own map and flag any leg where no leg should be. I found nobody who has published this check for painted people. Try it on pictures the owner has already accepted and rejected. **The owner's eye stays the final judge.**

Sharpening comes last. Compare [FlashVSR](https://huggingface.co/JunhaoZhuang/FlashVSR-v1.1) with [SeedVR2](https://huggingface.co/ByteDance-Seed/SeedVR2-3B) on her face at full size. Neither repairs a wrong body.

## Licence traps: what to avoid or check

This is a plain reading, not legal advice.

| Tool | Trap | What to do |
|---|---|---|
| MiniMax-H3 and everything built on it, including SolarRenderer, Viggle Remake and the H3 360 orbit add-on | [Excludes the US, EU, UK and South Korea](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE) | Leave out, although SolarRenderer scored best on limbs (0.85) |
| FLUX.2 klein **9B** | [Non-commercial](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B); our 4B is fine | Check "4B" on every add-on |
| RobotDLSS (render to photo) | [Research and education](https://huggingface.co/allenai/RobotDLSS) | Watch only |
| Krea 2 | Reportedly [free only under $1M yearly revenue](https://krea.ai/krea-2-licensing) | Not needed now |
| LTX-2.5 | [Paid licence above $10M revenue](https://github.com/Bambushu/redetail) | Fine for now |
| PixRenderer | Free to use, but about half its training clips came from [sources with restricted terms](https://huggingface.co/Enderfga/PixRenderer) | Owner decides before release |
| Sapiens2 | [Bans surveillance and undefined "biometric processing"](https://raw.githubusercontent.com/facebookresearch/sapiens2/main/LICENSE.md) | Checking invented people looks fine; the wording is broad |
| SMPL-X body model | [Non-commercial](https://smpl-x.is.tue.mpg.de/modellicense.html) | Avoid |
| Sketchfab items marked NoAI | [May not be fed to AI](https://sketchfab.com/terms) | Skip them |

## Conclusion: the gap is wide, but we have been painting half blind

The paid systems do not win at everything. In one independent test of twelve video tools, [a free one kept to the 3D layout better than the paid Seedance 2.5](https://arxiv.org/abs/2611.16217), while a paid one led on looks. A [second test](https://github.com/2kxx/ProxyGenBench) of other tools put Seedance first on structure, so this is not settled. Still, exact staging looks within reach of free tools. Our weak spots are the painted body and surface beauty. Whether free tools can match the best paid ones on people is unknown.

Set a limit on the stills work. If tests 1 and 2 do not clearly reduce extra limbs, stop adjusting painters. Paint several versions, keep the whole ones, and put the effort into the 3D woman and the short pinned pieces of film.
