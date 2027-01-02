# Staging, fights, great moments, sound: lessons already paid for

From the owner's earlier work, kept because they hold for any film. Bodies and poses: [`anatomy/poses.md`](anatomy/poses.md).

## What the owner's words have meant

They see that something is wrong before they can say why, and are nearly always right. **Never answer with a measurement. Look closer.** They decide by seeing: two pictures side by side beat any question. When they repeat something, it was not understood. "Keep making it better" means: name the weakest part, rebuild that, show it.

| They say | It was | What cured it |
|---|---|---|
| "weird" (a pose) | limbs through each other, a borrowed pose | measure overlaps, then change the idea of the pose |
| "weird" (hands) | wrong size, backs to the front, fingers bent by guess | hands from recorded people |
| "just shapes", "blocky" | things built from boxes and tubes | real bodies and recordings |
| "messy", "unclear" | too many styles or lines at once | readable at a glance |
| "vague" | a filter over the old picture | chosen edges, few tones |
| "boring" (an opening) | quiet and tasteful | as loud as the best moment |
| "isn't visually delightful" | a gesture that looked like defeat | the same moment as release |
| "can be more visually delightful" | right idea, muddy picture: dark on dark, gold on orange | one big simple shape, dark against bright |
| "more legendary" | two plain shots | a chosen place, a table of times, its own music, silence |
| "more classy" | straps, pouches, guards | fewer pieces, better cut: nothing a tailor has no word for |
| "more aesthetic" (light, cloth) | thick shapes with an outline, flat cloth | thin veils, clear in the middle; pleats and satin |
| "technically the opposite" | the picture showed the reverse of the story | say who does what to whom, turn every sign round |

## What the owner said about our films

Read before planning the next one. "Held" means it also worked on a second, unlike film.

| Film | They said | The cause | Where it lives now | State |
|---|---|---|---|---|
| *Monsoon* | "She's the one moving and not the camera around her" | she turned while the camera circled | `staging_check.orbit_reads` | held: in *Iron Kick* the camera goes 205 degrees round him and he turns less than 1 |
| *Monsoon* | the bullets "come later like an after thought" | she ducked before or after the danger, never because of it | `staging_check.cause_first`, `arrives=` | to prove |
| *Monsoon* | "She's not aesthetic" | the lead was never chosen; lit from behind | Casting and `face_light`, handbook section 4 | to prove; the owner put casting off for *Iron Kick* |
| *Monsoon* | "Her face loses clarity" | about 45 pixels tall in the film | `staging_check.face_reads`; slow filming of a close face | slow filming held on *Iron Kick* |
| *Monsoon* | "Some minor timing errors" | the first bullets passed 0.4 s before she ducked | `arrives=` | to prove |
| *Monsoon* | "every picture model is deforming the pics" | tube bodies, then the wrong painter | true bodies (`blocks.py`), klein, `body_check`, `limb_check` | held |
| *Monsoon* | "she actually has another hand showing" | the text named a hand outside the frame; nobody traced the limbs | `out_of_picture`; look enlarged at every limb | held |
| *Iron Kick* | "Her broom is bent" | a thin prop painted by guess | look at every object, not only the person | held since |
| *Iron Kick* | "His hand is messed up" | open hands edge-on to a circling camera | fists; both hands enlarged | held in this film |
| *Iron Kick* | "His leg changes multiple times" | two recordings joined badly; hips back to front | `movement_check.review`, every frame, rough clip to the owner | being refilmed |

Add a line the day they say it, in their words.

## Every shot

- One sentence: what must the viewer learn or feel? Two shots that say the same: cut one. **The story is clear with the sound off.**
- What is seen first? Where is the subject going? What does the camera do? What has changed at the end?
- Start in motion, on a detail or a person. Establish after the hook.
- One subject, with a foreground, a middle and a far. A scene needs a near for the person and a far for what they did.
- Wide lens (24 to 35 mm) for scale, long (50 to 85) for faces. Low for power, high seldom, close for decisions and impacts.
- Leave room in the direction of movement. Expect the subject, do not chase it.
- Cut on action. The next shot of the same subject turns at least 30 degrees or clearly changes size. Stay on one side of the line. About 2 s at least for a simple picture.
- People breathe, blink, shift weight, and turn the head before the body. Hips move first in a blow. Hair and cloth settle 2 to 4 frames later.
- Heavy things start and stop slowly. The number of frames is the weight.

## A great moment

1. **Build**, each step more personal. 2. **A held breath**: music out, nothing moves but the hero, about a second. 3. **Everything at once**, sound, colour and light together. 4. **One quiet line after.**

- Choose the place: open ground, the light behind, clear sky round the body. One huge light exactly behind the head, a low camera that backs away as they rise.
- **Nothing crosses the hero or the lens in the great shot.** Give the crowd of things a shape with room inside it. Things that fly past shrink near the camera.
- Step back for the biggest act. A close camera made the most important one look like a blank wall.
- The gesture must say what the person is doing: falling backwards into still water read as being beaten, kneeling with a palm on the water as mending.
- The object is an actor: its own path, bigger than real for its one shot.
- Promise the ending early, small.
- When a scene turns quiet, end the loud effect. Do not wait for it to fade.

## Fights

- Recorded athletes beat invented blows. Chains of two or three, each before the body has recovered, ending the way they were going.
- **The one who is hit sells it.** Straight: folds. From the side: the head goes first and drags the shoulders. From below: stretched off the feet. The body must be where the blow is.
- Camera at the side of the two. **Nothing on top of the contact**: no sparks, no word, no afterimage.
- The last blow: a held breath, the contact, a frozen half second in which only cloth moves, the burst in slow motion. Once only, so it stays special.
- In the air, take the legs from a jump and the fists from the boxer, and tip the whole body into it. `mocap.mix` does this.
- The place fights too: a wall that cracks, then the slide down it.
- A moment after winning: feet wide, chest open, a look over the shoulder.
- A flip is not a pose that spins: arms throw first, the head looks for the ground, the body opens before the feet land. Line up one moment with the world (hand on the edge, foot on the wall) and time the clip from there.
- A villain arrives the opposite way from the hero: upright, slow, no sound, one hand that closes.

## Sound

- **Write music to the film.** Choose a tempo where a bar is a round number of seconds (96 beats a minute: 2.5 s), cuts on bars, the landing on the first beat of the loudest bar. As quiet as possible until then; that is what makes it loud.
- **An impact is a stack:** a snap (2 to 20 ms), a body that says the material (50 to 400 ms), a low thump falling in pitch, a tail that says the space. A snap followed by silence has no punch.
- Many sounds are a sequence (creak, strike, rattle), the small events about 12 dB under the main one.
- Material is heard in the decay: wood stops, glass rings, steel rings longest. Heavy metal is dense and soon damped; long clean ringing is a bell.
- Light rain is single drops. Heavy rain, spray and foam are a blended hiss, not many drops.
- **Phones have no bass:** a thump below 150 Hz alone is silent there. Give it something above.

## Judging a still

Score each 0 to 3, with one sentence of evidence, and name the lowest three: what the eye hits first; light and dark masses when you squint; colours; outlines; big, middle and small detail with a calm centre; things touch the ground and are lit by the scene; near, middle, far; something has happened here; something could move; could it be any other film; faults enlarged; would it stand beside the film it is named after. Under 18 of 36 is not shown, 27 is good. Then shrink it to 160 pixels and look again. This does not replace the owner's eye.

Sources: the owner's own notes; the still rubric and shot checklist follow cjdum/claude-gamedev-skills, the shot questions IshaanKalra2103/creative-skills, the sound stack owoevan-dev/sfx-skill (all MIT).
