# Bodies: true sizes, true joints, true weight

Taken from the owner's own anatomy library ([SufiSoulLabs/vesper, `library/anatomy`](https://github.com/SufiSoulLabs/vesper/tree/claude%2Ffriendly-goldberg-ca1cbl/library%2Fanatomy), December 2026), cut to what this repo uses. The full tables (tall and short, lean and heavy, faces, ageing, expressions, muscles) are there. **Measured, not remembered: where something is not here, look it up, do not fill it in from memory.**

[`scripts/body_check.py`](../scripts/body_check.py) checks sizes, joints and balance on the 3D body **before** painting. On its first run it found four faults in our dancer that no eye had named: hands and feet a tenth too small, an ankle bent 37 degrees (people reach 14), a wrist at 79. The painter had copied all of them.

## Sizes (the middle woman / man, in hundredths of the height)

| | woman | man |
|---|---|---|
| heads high | 7.3 | 7.4 |
| head, chin to top | 13.6 | 13.5 |
| hand, wrist to tip (8/10 of the head) | 11.1 | 11.0 |
| foot (longer than the head) | 15.1 | 15.4 |
| pit of the neck, height | 81.6 | 81.9 |
| elbow / wrist / fingertips, arm hanging, height | 62.9 / 48.7 / 37.7 | 62.9 / 48.2 / 37.3 |
| crotch / kneecap, height | 48.0 / 27.5 | 48.1 / 27.8 |
| shoulders, outline | 27.6 | 29.0 |
| hips | 21.7 | 19.6 |

- Hands and feet are nearly always made too small. Men and women differ in widths, not in heights.
- Weight changes flesh, not wrists, hands and head. A child is not a small adult; the numbers know adults only.
- Everything average looks like a shop dummy: give a character one or two honest oddities and write them down.
- **Sizes may be bent for style, joints may not. The more real the skin, the closer to real sizes.**

The ranges are in [`anatomy/numbers.json`](anatomy/numbers.json).

## How far joints go (degrees, women; men a few less)

| | | | |
|---|---|---|---|
| thigh forward | 134 | thigh back | **18** (more means the back arches) |
| knee | 142, and not past straight | elbow | 150 |
| toes up | **14** (in a deep crouch the heel lifts) | toes down | 62 |
| arm forward and up | 172 | palm down / up from the middle | 82 / 91 |
| wrist back / forward, daily life | 60 / 54 | wrist toward little finger / thumb | 40 / 17 |

Fingers at the knuckle 85, middle joint 95, last joint 83; back past straight 25. No free numbers were found for hip turning, chest turning and toes: use recorded movement.

## What moves with it

- An arm above the horizontal lifts the shoulder. Raised arms over low shoulders is the commonest wrong arm.
- The palm turns in the forearm, not in the wrist. Fingers go sideways only at the knuckles.
- A resting hand is a cascade: index nearly straight, little finger most bent. One bend for all looks like a claw.
- Hanging hands: palms to the thighs, thumbs forward. In a fist the thumb lies outside.
- Right hand, palm toward you: thumb on the right. Counting fingers does not find a swapped hand.
- A working muscle is short and thick, a resting one long and flat. The inner calf ends lower than the outer.
- Cloth and skin fold where a joint closes and pull tight where it opens.

## Weight

- Held poses: the middle of the weight is above the feet, or somebody falls. When one part goes out, another goes back.
- A standing foot does not slide, sink or float. Bones never change length.
- Walking: 105 to 113 steps a minute, the body rises and sinks 3 to 4 cm.
- A recorded person beats a posed one.

## Faces

Eyes halfway down the head, their distance 0.41 of the head's width. A smile moves the cheeks and the outer corners of the eyes, not only the mouth. Skin and eyes must look equally real, or the face turns uncanny. The classical rules (equal thirds and so on) do not fit most people; do not correct faces toward them.

## Looking at a painting or a clip: every line, enlarged

Never "the anatomy looks good". Write down what was seen.

1. One head, two arms, two legs: follow each limb to its end. Five fingers where they show, thumb on the right side for that hand.
2. Hand 8/10 of the head, foot longer than the head, left and right equally long.
3. Knees and elbows bend the right way; nothing bends where there is no joint.
4. Arm up: shoulder up too? Palm turned: forearm turned too?
5. Limbs touch, press and stop. No melting into cloth, water or each other.
6. Something stands under the middle of the body. Soles turned as the ground is.
7. Same person as in the other pictures, side by side.
8. In video also: no bone grows, no limb swaps sides at a crossing, standing feet stay, no jumps. **Across thirteen video models the joints were the worst fault, and livelier action was worse** ([HumanScore](https://arxiv.org/abs/2604.20157)).

A wrong count: make it again. One bad hand: repaint it large with some arm around it. Wrong sizes: fix the 3D body, words will not hold.

## Sources

Sizes: [ANSUR II](https://www.openlab.psu.edu/ansur/), US Army 2012, public (fit soldiers of 17 to 58: very thin, heavy and old people are missing). Joints: [Soucie and others 2011, CDC](https://archive.cdc.gov/www_cdc_gov/ncbddd/jointrom/index.html). Wrist: [Ryu 1991](https://pubmed.ncbi.nlm.nih.gov/1861019/). Fingers: [2024](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11436331/). Walking: [2024](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11757870/). Muscles and expressions: Duval, *Artistic Anatomy*.
