# Fill the frame before upgrading anything

*Research report, 28 December 2026. Nothing in its plan has been tested yet; paid prices need checking again. The owner chose* Iron Kick *as the next film, starting with casting. The plan below is replaced by the test order in [`fixing_the_faults.md`](fixing_the_faults.md): LTX Face Restore needs about 25 GB of ordinary memory, twice what our usual machine has.*

**The major bottleneck is that the part people look at is drawn too small.** In *Monsoon*, her face was about 45 pixels wide in the AI's picture for most of the shot. Our video tool stores the picture in blocks of 32 pixels, so her whole face got about one and a half blocks. Its first draft runs at half size, where she got less than one. No sharpening can bring back a face that was never drawn. **So do two things first: choose a lead you find beautiful, then bring the camera close enough to draw her.** Both cost almost nothing. A bigger machine or a paid tool comes later, if at all. This answer has limits. We are highly confident about the blurred face, but only moderately confident that it is the main reason the film was not a ten. Beauty (who she is, her light, her clothes) and awe (the idea, the staging, the movement) are separate limits, and pixels fix neither. Apart from looking again at your finished film, we ran and bought nothing for this report.

## Your own film already shows the size problem

I compared her face at several moments of the finished *Monsoon*. Sizes are my rough measurements, in the AI's own picture.

| Moment | Face width | What you see |
|---|---|---|
| 0.5 s, standing | about 45 px | Soft, uneven eyes |
| 1.5 s, ducking | about 45 px | Falls apart |
| 13.5 s, facing us | about 70 px | Recognisable, still soft |
| 14.5 s, close | about 170 px | Clear eyes, skin and wet hair |

The same tool drew them all. This is not a clean test: the last two moments come from the ending, which we filmed four times slower and sped up. At the end she is also nearly still, and close to a painted picture we supplied. So size is not the only difference, and step 2 below must test it alone. But it shows that our present setup **can** draw a clear face when the face is large.

Outside evidence agrees:

- **Measured, by one developer:** with a face about 70 pixels wide on LTX-2.3, the version before ours, [every quality setting tried lost the likeness](https://github.com/dgrauet/ltx-2-mlx/issues/188). His advice is 150 to 200 pixels.
- **Measured, on a different image tool:** likeness after simply storing and reopening a picture was [0.21 for faces under a tenth of the picture, and 0.72 above three tenths](https://arxiv.org/pdf/2612.02680).
- **Read in the code:** our tool's normal setting [makes the first draft at half width and height](https://github.com/deepbeepmeep/WanGP/blob/main/models/ltx2/ltx_pipelines/distilled.py). *Monsoon*'s job files don't switch that off. We did not check the run logs.

**Why not just get a bigger machine?** By our sum, Full HD with the same framing lifts 45 pixels to only about 85. Moving from full figure to mid-thigh gives about 128, for free. One user also found [no clear gain in faces from heavier settings or more steps](https://huggingface.co/Lightricks/LTX-2.5/discussions/106).

## What argues against this answer

**Movement may matter as much.** People in studies name [odd motion and expression](https://dl.acm.org/doi/10.1145/3772363.3799321) at least as often as poor detail (we saw only a summary of that one). At 1.5 seconds, her face was both small and moving fast. A sharp face with dead eyes would still look like AI.

**A small first draft is not always bad.** On another video tool, [drafting small and then refining was preferred to working at full size](https://arxiv.org/pdf/2603.21002), 46% to 35%. So half-size drafts may hurt only small things. We should test that, not assume it.

**Our notes disagree about beautiful stills.** One large study found that a still's beauty score [barely predicts the video's quality](https://arxiv.org/pdf/2610.13217). Yet makers cast heavily in stills, and so should we. Both can be true: the study used machine scores for general quality, not whether you find someone beautiful. The still decides who she is. A short film decides whether she survives moving.

**We also film too few takes.** *Monsoon*'s main take used one random starting point. Makers report roughly [3 to 5 tries per kept shot](https://1stdecember.com/blog/how-ai-commercials-are-made) when the design is locked, though such figures come mostly from sellers. More takes will not help if every one has a tiny face, so size comes first.

This ranking is our judgement. No study we found compares all these causes, and one verdict on one film cannot separate them.

## Beauty and awe need their own decisions

**Beauty starts with casting.** Nobody chose *Monsoon*'s lead; a description was written and we filmed who came back. Ask for a specific person with one memorable feature, not "a beautiful woman". Our painter is a fast, four-step type, and fast types can give samey faces. The makers of Z-Image rate their [fast version low for variety and their slower one high](https://huggingface.co/Tongyi-MAI/Z-Image). That slower one and [Qwen-Image-2512](https://huggingface.co/Qwen/Qwen-Image-2512) are both free for commercial use, so compare them with ours.

**Then light her for beauty.**

- Turn her face towards a [large, soft main light](https://theasc.com/article/lighting-a-set/), and keep the harder light behind her.
- Brighten the shadow side of her face, but leave the street dark. This corrects our earlier advice, which suited drama more than beauty.
- Use a longer lens from further back. In one study, 85 mm was the first choice for women's portraits [41% of the time, against 19% for 50 mm](https://pmc.ncbi.nlm.nih.gov/articles/PMC4760932).
- Separate her clothes from the background. *Monsoon* put a teal dress against a teal sky.

**Awe comes from the event.** Slow motion alone makes a scene [more pleasant but less exciting](https://pmc.ncbi.nlm.nih.gov/articles/PMC6014633). So start at real speed, then drop hard into slow time at the impossible moment. Show something huge beside something we know the size of. Give the danger a clear cause. The small timing errors belong here too: fix them in the rough 3D film, where changes are free.

**For a full circle, use a spiral.** Go wide while she faces away. Come to mid-thigh or closer as her face arrives, then hold for about two seconds. This keeps the single unbroken take. A fast rush at the face can smear, so ease in.

## The rule for any subject: find its "face"

Every subject has one part that carries the shot. **Make that part at least 128 pixels wide in the AI's picture when it matters, and nearer 170 for the great moment.** These are our working targets, not published limits. If the part must be exact, such as a logo or a dial, don't let AI draw it at all.

| Subject | Its "face" | Best route |
|---|---|---|
| **Product, watch, shoe** | Logo, dial, main edge | Full Blender. No AI needed |
| **Vehicle** | Headlamps, badge, body line | Full Blender; AI only for smoke and dust |
| **Building, street, room** | Doorway or landmark, plus a figure for scale | Full Blender |
| **Wild nature** | The one feature that shows size | AI over our layout, or real footage |
| **Animal** | Eyes and head | AI over our layout, with a close moment |
| **Person** | Face, then hands | AI for the person; Blender for exact props and, later, the set |

**Full Blender suits rigid things that must stay exact.** It draws every pixel at phone size, so both the small-face and the enlarging problems vanish. One maker tried [48 AI runs and none kept his cars stable](https://github.com/mcanozkulekci/youtube-comfyui-workflows/blob/main/videos/11-claude-blender-full-film-workflow/README.md). Rendering them took about 3 to 6 seconds a frame on a newer card than ours. The cost is building the scene: top solo artists report [40 to 100 hours or more](https://80.lv/articles/this-blender-animation-will-make-you-feel-like-you-re-riding-real-train-in-winter).

Beautiful human close-ups are the hardest subject, and we would not try them in full Blender. The nature and animal rows rest on thinner evidence.

## One plan, cheapest first

The researchers proposed different orders. Some wanted a face-repair tool first, one a product film, one the free paid-tool trial. I put casting and size first because every later step inherits them. Costs are estimates in Colab units, from the 1,000 already available.

| Step | Do | Passes if | Rough cost |
|---|---|---|---|
| **1. Cast** | Same brief in three painters, 12 faces each, unlabelled. **You choose** | You pick one gladly, not as the least bad | 1 to 5 units |
| **2. Size** | The same 3 seconds with her face at 45, 90 and 180 px; then full-size against half-size drafts | The larger face is clearer in 5 of 6 blind looks | 1 to 3 units |
| **3. Repair** | Try LTX Face Restore on the best close stretch | Same woman, no flicker, no darker patch | A few units |
| **4. Takes** | Film the new shot four times. **You choose** | One is clearly better than the rest | About 3 units |
| **5. Bigger machine** | Remake only the winner at Full HD, if Google grants one | Clearly better on your phone | About 16 units (7 to 34) |
| **6. Paid trial** | Same guide and pictures in a paid tool. **Only with your yes** | Wins blind and keeps camera, timing and limbs | Free trial, then about $5 |

**About step 3.** [LTX Face Restore](https://github.com/JonathanColetti/ltx-face-restore) finds the face, enlarges and repairs it, and pastes it back. It is five days old. Its author tested it on a 16 GB card, but it also needs 25 GB of ordinary memory, which we have not confirmed we can get. By our sum, 45 pixels is below what it was trained on, so expect an invented face there. It follows a bigger face; it does not replace one.

**About step 6.** Alibaba lists [30 free seconds of Wan 3.0](https://www.alibabacloud.com/help/en/model-studio/model-pricing) for new users, counting the guide video too. Turn on "Free Quota Only" first; it is off by default. Next would be [Google's Omni 1.2](https://ai.google.dev/gemini-api/docs/pricing), at about $1 per 15 seconds at 720p. **All paid-tool prices came from search extracts, not opened pages, and some sources conflict. Check them again before paying.** One reviewer also calls Omni [not a model for lifelike people](https://blog.segmind.com/gemini-omni-1-2-flash-review/). Seedance follows 3D layouts well but [refuses realistic faces](https://docs.byteplus.com/en/docs/ModelArk/seedance-2-6), so it does not suit this lead.

### What would change the plan

- **The face is still soft at 180 pixels:** size is not the main fault. Compare the slower "sharper" final step LTX offers, then go to step 6.
- **The face is clear but you still don't love her:** stop technical work and return to casting and light.
- **She is clear and beautiful but the film is still not a ten:** the limit is the idea or the movement. Rework the rough 3D film.
- **The full-size draft wins but won't fit our machine for a whole take:** film only the face stretch that way.
- **The paid tool wins only on the face:** buy a few close-ups, not whole shots.

**One decision is yours now:** do you want the quickest possible ten, or awe through a person? For the quickest ten, make one product or vehicle film fully in Blender. We guess 2 to 8 days of work. For a person, start at step 1 with the next film, since you chose to move on from *Monsoon*.

## Conclusion: a framing problem before a money problem

We had been treating quality as something to add at the end, with a better machine or a better sharpener. The evidence points to an earlier moment: when we decide who is in the picture and how much of the picture they fill. The last second of *Monsoon* is the encouraging part: our free tools drew that face. The next film should be designed so its great moment looks like that second, with a lead you chose.
