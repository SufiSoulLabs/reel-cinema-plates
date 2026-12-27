# From a sketch to a film: getting a true body out of an AI, and keeping it

## What goes wrong, by those who counted

**Still pictures.** Four kinds of fault ([Distortion-5K](https://arxiv.org/abs/2503.00811)): something **too many**, something **missing**, something **misshapen**, two things **grown together**. A fifth and sixth come from a doctors' study ([2024](https://doi.org/10.1101/2024.08.21.24312353), summary only): right part, **wrong way round**, and **wrong size**. Small local faults are far more common than a whole extra limb (about 8 to 1 in [37,000 pictures](https://arxiv.org/abs/2411.13842)); hands first, then feet.

**Video.** Thirteen makers' models against real film, 100 is perfect ([HumanScore, 2026](https://arxiv.org/abs/2604.20157)):

| | real film | the thirteen models |
|---|---|---|
| **joints stay inside what they can do** | 99.9 | **59 to 87, the worst of all** |
| body does not pass through itself | 89 | 70 to 90 |
| no extra limbs | 100 | 78 to 96 |
| bones keep their length | 92 | 59 to 95 |
| no impossible speeds | 98 | 74 to 97 |
| no jerks | 99 | 73 to 99 |

Two more findings from there: good looks and right movement hardly go together, so **a beautiful clip proves nothing about the body**; and the livelier the action, the more bones stretch, while calm clips stay cleaner. Clearer prompts help the framing, but do not cure the joints. Models change every few months: the order of the makers ages, the list of faults does not.

**Do not let an AI be the only judge.** General picture-reading models were poor at finding wrong bodies in both picture studies; a newer one agreed with people in 82 of 100 cases ([2026](https://arxiv.org/abs/2605.25759)). Taste scores do not see them at all. An agent using this handbook must look at enlarged parts one by one, not at the whole picture, and say which it looked at.

## The way to work

Steps 1 to 4 are our own, built from the findings above. **Not yet tried on a finished film.** When a film is made with this, correct this page the same day.

**1. Decide the body in words and numbers, before any picture.** Height, heads high, build, shoulders to hips, one or two oddities, age, origin, how they stand. Take the numbers from `proportions.md`. Write it on the sheet:

> *Example.* Woman, 41, 168 cm, 7 1/2 heads, shoulders to hips 1.3, strong legs, narrow long hands, left shoulder lower, stands on her right leg.

**2. Make the character sheet.** Whole body from the front, arms a little away from the sides, palms to the thighs, feet flat and seen, camera at the height of the navel and **far away (long lens)**, even light, plain ground, close clothes or none that hide the joints. Then the back, the side, the face large, **both hands large, open, palm and back**. One person, the same in all.
- Give the picture model a body to follow: `body-man.png`, `body-woman.png` (free to use, see `README.md`). Models that take a pose or depth picture hold a body better than words do.
- Higgsfield, which the owner has, brings its own way: face first, then the clothes laid flat, then one sheet with front, back and portrait. **One face per sheet:** when a second face appears, it is made again. Its instructions: `get_preset_instructions` with `/character-sheet`. Generating costs credits: ask first.

**3. Check the sheet** with the list below and `check.py`. **Fix it here.** Every fault on the sheet comes back in every shot, and every shot made before the fix is lost.

**4. Shots.** Always start from the sheet, never from the last shot: small changes add up. Choose shots that are easy on the body:
- Hands that must do something fine get their own close shot, or are out of the picture, or hold something simple.
- Bodies that cross, embrace or fight are the hardest. Short clips, seen from the side, one clear action each. Better: move a real recording or our own 3D fighters and let the AI only paint (the fighter model is being made for this: [fighter-model](https://github.com/SufiSoulLabs/fighter-model)).
- Feet in the picture whenever somebody walks, at least once per scene: hidden feet float.

**5. Check the clip frame by frame** where it is fastest and where limbs cross, then **repair or remake**:

| Fault | What to do |
|---|---|
| one hand or foot, rest good | repaint only that part, larger than it is, with some arm around it, then put it back |
| wrong size of a part | back to the sheet; words like "smaller head" rarely hold |
| extra or missing limb | make it again. Do not repair |
| joint bent too far, limb through limb | make it again shorter, or from a recorded movement |
| face drifts | back to the sheet with the face large |
| two people grown together | make it again with a gap, or make them apart and join them |

Finding and repainting faults part by part is shown to work in the 37,000-picture study; its finder is free to look at: [HADM](https://github.com/wangkaihong/HADM) (not tried here, needs a graphics card).

**About prompts.** "Perfect anatomy" and long lists of forbidden faults: we found no proof that they help a general model. In the study above, forbidding named faults was used on a model that had been **trained** with those names. What a prompt can do: say pose, view, distance and what each hand does ("right hand flat on the table, palm down"). A hand with a job goes wrong less often than a hand that is merely there (our own guess, test it).

## The list: look at each line, enlarged

Never "the anatomy looks good". Go through it, and write down what was seen.

**Count**
1. One head, two arms, two legs. Follow every limb from the body to its end. Whose is it?
2. Five fingers on every hand that shows, thumb included; hidden ones must be hidden behind something.
3. Thumb on the right side for this hand (`hands-and-feet.md`). Left foot on the left leg.

**Size**
4. 7 to 8 heads high (unless meant). `check.py ruler` for every straight whole figure.
5. Hand 8/10 of the head, foot longer than the head.
6. Wrist at the crotch, elbow just above the navel, fingertips mid-thigh.
7. Left and right equally long, when both are seen from the same side.

**Joints**
8. Knees and elbows bend the right way, and not past straight.
9. Leg not more than a little behind the hip, unless the back arches.
10. Arm up: has the shoulder gone up with it? Palm turned: has the forearm turned with it?
11. No sharp fold where there is no joint. No bend in the middle of a bone.

**Flesh**
12. Working muscle short and thick, resting one long. Inner calf lower than outer. Back of a straight knee bulges.
13. Limbs touch, press, and stop: no melting into each other, into cloth or the thing held.

**Face**
14. Eyes halfway down the head, 0.41 of its width apart, both looking at the same thing, eyelids over the ball.
15. Skin and eyes equally real. Is it still the person on the sheet? Side by side, always.

**Weight**
16. Something under the middle of the body. Feet on the ground, soles turned as the ground is.

**Only in video**
17. Same person in the first, middle and last frame: head to shoulders, arm, hand, colour of the eyes, scars, side of the parting. `check.py same` for straight views.
18. No bone grows. No limb swaps sides when legs or arms cross.
19. A standing foot does not slide.
20. Speed starts and stops. No jump between two frames.
21. Blinks: a few in every ten seconds of talk.

**More than one serious fault, or any wrong count: make it again.** Three small ones in a wide shot nobody will see. The same three on the lead's face in a close-up lose the film.

## Style: what may be bent, and what not

- **Sizes may be bent, joints may not.** Long legs, a small head (8 heads read as a hero), big eyes: fine, if it is on the sheet, the same in every shot and the same kind for the whole cast. A knee still bends where a knee is.
- **The more real the skin, the closer to real sizes** (`face.md`). For a real-looking film stay inside the brackets of `proportions.md`, apart from the oddity you chose. For a drawn one, go out of them on purpose.
- Bend one or two things clearly. Many things bent a little look like mistakes.
