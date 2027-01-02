# Film, 3D and AI pictures: settled lessons

As of January 2027. Working tools and full rules: <https://github.com/SufiSoulLabs/reel-cinema-plates> (`HANDBOOK.md`, `references/directing_playbook.md`, `references/history.md`).

## The method that works
Grey 3D layout in Blender → painted look frames → video model follows the layout → joined and checked. Blender decides camera, timing and physics; the AI only paints.
- **Photo-to-video alone gives gentle wobble,** never real orbits or bullet time. Do not go back to it for hero shots.
- **Order of spending:** a few grey stills, moving grey preview, colour stills, then video. Fix story and motion while it is still grey and free.
- **First free choice:** a Colab T4 with LTX-2.5 layout-to-render through WanGP, and FLUX.2 klein 4B for look frames (about a minute a still, briefs under 360 words because it silently ignores the rest). Neither needs a token.
- **Long shots:** chain beats, each starting from the last frame of the one before. Stay at 24 fps throughout.

- **Gates, in this order:** the moment agreed in one sentence; rough film seen by the owner; every frame of each body's movement checked; 3D frozen; key pictures side by side; hardest seconds filmed alone; whole film; repair; finish and sound. Skipped gates were our most expensive mistakes. Full table: *The order of work* in the handbook.

## What the painter does with your layout
- It paints **exactly the shape it is given.** Teardrop rain became bullets, four bars became a cage, sphere-and-cone people became puppets.
- **Cast before staging.** Paint three or four different leads in costume and in the film's light; the owner picks. A lead nobody chose was called "not aesthetic" after the whole film was made.
- **Light the face and make it big enough:** a soft light on the camera's side, and 96 pixels or more in the video model's own picture for at least half the time it is seen.
- It copies the **face and body** of the model. A bland model gives a bland face whatever the prompt says.
- It paints **film-crew words as objects:** "black flags", "window light", "hangs", "crane", "dolly". Describe what the eye sees.
- A mannequin pose stays one. Give the grey figure weight on one leg, uneven arms, soft hands and flowing cloth before painting.
- The stranger test: crop each key thing in the grey frame; if a stranger could not name it, fix the shape, angle or size before painting. Give small things a marker colour close to their true colour (draft colours leak into the video in 27 to 64% of published tests) and name them in the prompt.
- Viewers spot fakes first by how people move, then by missing skin, hair and cloth texture. Fix movement in the grey model; the video model copies stiffness.
- Prompts name what is there, never the feared fault: "without stains" painted stains. Models draw the unwanted thing in 8 to 19% of cases. Enforce it with a test.
- Give every main thing in the grey model its true colour: garments, skin, hair, props. What stays grey, the painter guesses. When a fault survives two prompt rewrites, stop rewriting and look at the model.
- Describe only what is inside the frame: mention feet in a portrait and the shot pulls back to show them.
- **Stuck after three rewordings? Swap the model and run the same input through both.** That one test did more than weeks of wording.
- **Give the painter a true body in plain colours.** Real proportions, real hands and feet, clothes without folds or texture, and words saying what each shape stands for. Tube bodies were painted as deformed people. Check sizes, joints and balance with numbers before painting (`scripts/body_check.py`, `references/anatomy/README.md` in the main repo): nearly all drawn hands and feet are too small. When results stay wrong, compare the painting with the 3D scene beside it before changing the painter.
- **The painter invents what it cannot see.** From behind, under a cape, a person came back with three hands; better words did not help. At each key picture keep the face, both arms and both legs in plain sight: turn the body, move the camera or open the clothes. Try several versions as tiny drafts first.
- People move like people only when a person moved: use recorded clips (ACCAD, CMU) on your figure, join two for the impossible, turn the head to the target. `mocap.py` does all three. Check the movement as well as the poses, on **every frame**: hips within about 60 degrees of the chest, no knee that changes its mind within a quarter second, the nearer leg stays nearer. Recordings may be stored in an odd resting pose, which silently turns the hips round (`scripts/movement_check.py`).
- Measure each painted key picture against its 3D frame before video (`layout_fit.py`). A beautiful picture of the wrong pose makes the film jump.
- When a guide video drives motion, the prompt describes materials, light and sound only.
- Build water from thousands of drops and torn threads. Any smooth water shape is painted as glass.
- Backgrounds need real shapes as well: plain boxes come back as a different street in every picture.
- A small thing nobody can see may be the right size with no contrast. Give it a faint light of its own; do not enlarge it.
- After changing the 3D, reread every brief. Old words quietly pull the painting back to the old pose.
- Reach the video early. Rough stills, rough film, then fix only what the film shows. Look for ready-made free assets before building your own.
- Never repaint a painted picture: go back to the layout and put every wish in one brief.
- Crop in on hands and feet in the grey model before painting, and film contact from the side where it shows.
- Build small props near life size, pointing where they travel and touching what stops them. Oversized or badly placed ones are noticed first.
- It paints **comparisons** literally: "a rope of water" became real rope, "thinner than a pencil" became pencils. Name the material itself.
- Never enlarge a small prop so a still can explain it. Slow motion explains it: give it one unhurried moment the eye can follow.
- Naming something the layout already shows can **double it** (two moons, ghost balls in a video). Leave it out of the words.
- It may **reassemble** things shown apart. Say how many parts there are, where, and that they are separate.
- Layout control and subject references do not fit in one WanGP video pass, so fix identity in the look frames, with the same description word for word every time.

## Motion and physics
- **Bullet time** = the scene runs on its own clock, the camera on film time.
- Ease-in/ease-out at every key makes an orbit stutter. Use one ramp up, steady travel, one ramp down.
- Drive breaks, water and cloth from formulas or caches on that clock, so they can slow, freeze or reverse.
- Give cloth something solid to hit at every body part, hips included.
- Small things crossing more than about 4% of the picture width per frame smear. So do fast limbs: film that stretch four times slower between two key pictures and put it back at full speed.
- Keep whatever the viewer follows at 48 pixels or more of 1024, or the video model leaves it out.
- In a circling shot the sun stays put: tell the painter, view by view, what the light falls on.
- Water needs uneven thickness. An even tube looks like a hoop. Hide it before it forms and after it bursts.
- Never start a video beat on a frozen splash; the model invents things.

## Beauty and meaning
- **Cinematic, never AI slop.** Tells: orange and purple neon everywhere, glow on every edge, airbrushed skin, doll faces, toy-like animals, everything sharp and centred, pointless detail.
- Cure: one main light, two or three related colours, one small accent, air between near and far, worn surfaces, real skin with small asymmetries, off-centre framing, a reason for everything in shot.
- People look artificial when the face is tiny in frame, when they do not share the weather (dry in the rain), when hair is one solid shape, and when nothing shows effort. Check a close crop of every face. The cure: cut the crop out, repaint it large with a portrait reference, set it back aligned and feathered (`scripts/close_pass.py` in reel-cinema-plates). Never ask for it on the full frame.
- Beauty comes from describing a specific person. Glamour words ("stunning", "glowing skin", "luminous eyes") give the generic AI face.
- If a viewer has to ask what a thing is, it has failed.
- Awe comes from the impossible with something at stake. Objects alone need danger, scale or impossibility of their own.
- Take the feeling of a famous film, never its scene, character or name.

## Checking
- Never call a movement fixed from a sample of frames. Look at all of them beside the layout, and let the owner see the rough movement first: their eye has beaten the checks every time.
- Numbers miss bad hands, soft edges and dull ideas. Always look at the fastest frames at full size.
- A steady soft background is a look; a sudden loss of detail is a fault. Compare a film with itself.
- AI clips often carry no colour label. Convert them to bt709; labelling alone shifts strong colours visibly.
- **Compare every painting with the 3D by program** (outline against outline: extra pieces, moved person). It found a three-legged picture people had passed, and a picture 5% off its place that made her legs slide in the film.
- **Faults in the film come from the pictures given to it.** Same place, same pose, exactly the video's shape, or the video repairs the difference on screen.
- **Free models for drafts, the best paid one for the final,** when the budget allows; the 3D scene serves both.
