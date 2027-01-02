# Stop treating the first take as finished

**Our biggest gap comes after filming.** We plan the rough 3D carefully, then largely accept the first result. *Monsoon* rests on one main take, and her face breaks up at about 1.5 seconds with no repair on record. Three changes should help most: inspect and repair every film, test the hardest seconds first and choose between takes, and make the scene visibly react to each hit. All three fit *Iron Kick*, mostly for free. We found no new video model worth switching to. One thing needs you before we film: the official terms for LTX-2.5, our video model.

**How far to trust this.** We watched no videos and read no transcripts; YouTube blocked our reader. The makers' evidence is mostly self-reported posts on one company's blog, Higgsfield, which sells AI video tools. Most of those makers used paid models we don't use. The ranking is our judgement, and we ran none of these fixes. A dagger (†) means we saw only a search summary, not the page.

## The ranked answer

| | Change | Likely gain | Cost and effort | When |
|---|---|---|---|---|
| **1** | Inspect, repair and retime the film | High | Free; half a day to set up, then about 15 minutes a film plus repairs | *Iron Kick* |
| **2** | Film the hardest seconds first, then choose between takes | High, if faults differ between takes | About 3 to 7 Colab units | *Iron Kick* |
| **3** | Make the scene react to every hit | High | Free; about a day in 3D | *Iron Kick*, before filming |
| **4** | Keep the main light still as the camera circles | Medium | Free; about an hour | *Iron Kick*, before filming |
| **5** | Approve one fully finished frame, and judge on a phone | Medium | Free; about an hour | *Iron Kick*, before filming |
| **6** | Restore fine detail with a new enlarging tool | Medium, uncertain | One test day; about 1 to 4 units | After a take is approved |
| **7** | Learn from strangers and real viewers | None on this film; high over several | Free; about an hour a film | Start now |

Costs are our estimates. We have about 1,100 units.

## 1. Treat the take as raw footage

Visual effects teams step through each shot, [set a status and leave timed notes](https://raw.githubusercontent.com/lifeart/openrv-web/master/docs/advanced/review-workflow.md). Our handbook asks for a careful look. Our detailed limb and hand checks, though, were built for the still pictures, not the film.

**Do this:** after each take, make one sheet of enlarged faces, hands and feet, every fourth frame. List each fault with its time. You see at most three faults and one question.

Then repair the fault, not the whole film. One maker fixed a wrong strap by [covering it, tracking the patch and adding grain back](https://higgsfield.ai/@tanhenry/blogs/from-unreal-blockout-to-real-looking-ad-my-full-ai-workflow), because refilming "could lose the pose". This suits small marks and edges. A collapsed face may still need refilming.

**Small timing errors may not need a new take either.** One maker restored [13 frames of a leap](https://higgsfield.ai/@gilson-spectree/blogs/how-mud-shaped-a-fight-in-donos-da-mata), and "that was when the fighter finally looked fast". Fit the sound afterwards.

## 2. Test the hardest seconds alone

Several makers do this. One spent [four tries on a sword clash](https://higgsfield.ai/@gqlbooks/blogs/ai-sword-fight-gone-wrong-what-4-tries-taught-me) and now films the hardest action first, alone. Another ran [seven four-second tests](https://higgsfield.ai/@grupoaresrd/blogs/one-take-a-paper-bar-one-real-beer) before any full draft. A third says about one shot in three failed first time, and advises [two takes of a hard shot](https://higgsfield.ai/@noornoir/blogs/33-camera-movements-prompts-and-settings-for-every-shot).

**For *Iron Kick*:** film about four seconds, covering the kick and the start of the freeze. If it fails the same way twice, change the 3D scene, not the wording. Then make the several drafts we planned in December. We have no record of that plan being run.

Measure one more thing: does the kick land on the frame we planned? One maker's endings ran about half a second late, so he [moved the 3D camera timing 6 to 14 frames earlier](https://higgsfield.ai/@grupoaresrd/blogs/four-bottles-cut-by-hand). We don't know if LTX runs late by a steady amount. If it does, we can correct for it in the next film.

## 3. Make the world answer the hit

You said the bullets felt like an afterthought. We think we know why: **nothing in the scene was caused by them.** They were laid on top, with no reflection and no light on her or the water.

In *Wanted*, a bullet passes a face in three steps: [its shadow crosses her, her hair moves, then she blinks](https://farhanriaz.wordpress.com/2008/07/17/wanted-bending-vfx-for-a-killing-machine/)†. That is the pattern to copy: light, then air, then body.

In one study, 16 ordinary viewers were [better at spotting wrong solid movement and bending than wrong light effects](https://arxiv.org/html/2603.19607). In another, people got better at spotting AI clips, [from 58% to 75%, as viewing time rose to eight seconds](https://openaccess.thecvf.com/content/CVPR2026W/APAI/html/Davodi_Perceptual_Judgments_of_Video_Authenticity_An_Examination_of_Viewing_Duration_CVPRW_2026_paper.html)†. Our unbroken takes run 12 to 15 seconds, so every second must survive a long look.

**For *Iron Kick*, check in the grey 3D film:**

- **The ball has effects.** Its shadow arrives first, then dust and earth move, then a person reacts.
- **Marks stay.** The furrow is still there in the last frame, and a painted picture *after* the hit fixes it in place.
- **Everything freezes together.** Dust, cloth, hair, rocks and ball share the slowdown. A maker of a near-identical freeze called [stopping every splinter and the dust on the same frame](https://higgsfield.ai/@brandonlerry/blogs/how-i-built-the-same-3d-shots-with-astra-6-3-and-opus-5-6) the hard part. A tiny drift keeps it alive.
- **The miss test, from the same maker.** Make the foot miss the ball. If the dust still jumps, its cause is fake.
- **The freeze keeps giving.** Ours lasts about six seconds. Plan two or three new things to discover as the camera circles.

## 4. Light, finish and sound

**Keep the sun where it is.** Camera and lighting professionals reviewing AI relighting tools complained that light on a close face ["never really changes much"](https://www.frontiersin.org/journals/communication/articles/10.3389/fcomm.2026.1981401/xml). In an orbit, the bright side of his face should change as we move round. Compare his face at four angles before filming.

**Agree the finish first.** Take one key picture through the overlay, colour, enlarging and phone compression, and get your yes on that. At present you approve grey film and separate stills, never the finished look.

**Listen on a real phone.** *Monsoon*'s sound was balanced by numbers, not by ear. In one count of 135 public videos, [Instagram evened out loudness, while TikTok and Shorts mostly did not](https://github.com/shortformkit/short-form-video-delivery-2026)†. So deliver one file at the common level (−14 LUFS, a loudness measure), but keep the freeze quiet and the hit loud.

## 5. Test one enlarger, and don't expect rescue

Our own rough check compared five *Monsoon* frames with their painted pictures. The film kept about 52 to 64% of the finest detail. Simply shrinking and enlarging a picture kept about 90%. Part of that loss comes from the small copy we measured.

**ReCaVSR** is the new tool to try. It enlarges video while restoring detail, and it is [free for commercial use](https://huggingface.co/kopper/ReCaVSR). In its makers' own test it used [15.2 GB of graphics memory, against 73.9 GB for SeedVR2](https://arxiv.org/html/2609.37831), and 15 viewers rated it steadiest. Nobody has shown it on small faces or on our machine, which would need its memory-saving mode.

Makers disagree about enlargers. One found AI enlarging ["invented skin"](https://higgsfield.ai/@russodev/blogs/how-i-made-this-ai-effect-one-real-take-six-worlds-with-genjutsu-full-workflow) and kept plain scaling. So compare it blind with our present method on the calm orbit and the kick. Keep it only where it wins four looks out of five. It comes after repair, because sharpening a broken face gives a sharp broken face.

## Use now, or let it wait

**Now, for *Iron Kick*:** go in this order: reaction and light checks, finished frame, hardest-seconds test, drafts, your choice, repair, enlarger test, sound. Give each painted picture two rounds at most, then film.

**Later:**

- Shifting the 3D timing to cancel any delay, once measured.
- Ranking many painted candidates by [how well their edges match the grey frame](https://blog.fal.ai/from-clay-3d-render-to-a-real-action-short-a-3d-to-ai-pipeline-with-total-control/).
- A slightly human camera before the freeze, [recorded with a phone](https://higgsfield.ai/@baltao/blogs/block-it-in-blender-first-direct-a-seedance-2-5-scene-from-a-previz).
- Training the painter on one character, only if that character returns.

**Skip:** a new video model, automatic "quality scores" for choosing takes, and chasing perfect loops. In one test, people agreed with the reference choice [87% of the time and the best AI judge 56%](https://arxiv.org/html/2503.09949v4).

## What this corrects in our earlier work

| Before | Now |
|---|---|
| LTX-2.5: simply "use" | Its [official page](https://huggingface.co/Lightricks/LTX-2.5-22b-IC-LoRA-Layout-To-Render) now asks each user to accept terms and share contact details. Commercial use is still free below $10M yearly revenue |
| MAGI-2: commercial use needs an agreement | Confirmed, still ruled out. Its [licence](https://huggingface.co/sand-ai/MAGI-2/blob/main/LICENSE) requires a separate written licence for commercial use, including of the films it makes |
| Compare FlashVSR with SeedVR2 for sharpening | Try ReCaVSR first, always against plain scaling |
| An edge light could follow the camera | A faint one still may, but the main light must not |

## Decisions only you can make

1. **LTX-2.5's terms: settled on 2 January 2027.** The owner's account has access, and `scripts/official_ltx.py` now builds our files from the official ones. What the report said before that: Please read the official page and decide whether to accept. Your contact details may be used for marketing, with an email opt-out. While checking, I also found that WanGP, the program we use on our usual machine, [downloads its own converted copy](https://github.com/deepbeepmeep/WanGP/blob/main/defaults/ltx2_25_22B_layout_to_render.json) rather than the official file. I did not establish whether Lightricks approves that copy. **By our own rule, we should not rely on it until that is settled.** The official files work in our other route, which needs a bigger machine.
2. **Which take wins.** First answer "is anything broken?" for each, then "would you watch it again?"
3. **Showing it to strangers.** Would you send the clip to 5 to 10 people who know nothing about it? Ask what happened, what they would replay, and what looked wrong.
4. **Posting *Monsoon* as an Instagram trial reel.** These go to [people who don't follow you](https://buffer.com/resources/instagram-trial-reels/), and your account must qualify. Check the AI label rule that day. My prediction is that people will leave near 1.5 seconds.
5. **The one-take rule.** The closest maker used three shots and orbited within the last. Would you allow a cut *before* a freeze in a later film? I would keep *Iron Kick* unbroken.
6. **Spending.** Nothing here needs money beyond the units we have.

## What is ours, and what is still unknown

**Our own inference, not proven:** the ranking, costs and gains; why the bullets felt detached; the order for *Iron Kick*; and that makers' habits will carry over to LTX. No maker tested these habits with and without.

**Not found:** a finished, realistic person in a full circle made with LTX-2.5, with settings and number of takes. We couldn't read viewers' comments either.

## Conclusion

The makers closest to us don't seem to have a secret model. They expect the first result to be wrong, and plan time to find out where. We already have real recorded movement, which one of them [named as the missing piece](https://higgsfield.ai/@jbd/blogs/from-a-blender-sketch-to-ai-film). *Iron Kick* should show whether choosing, checking and repairing closes the rest of the gap.
