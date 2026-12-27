# Why AI pictures deform people, and what to do

Researched 27 December 2026 after the owner said every picture model was deforming the pictures. **Verdict: both were at fault, and the layout came first.** What we do now is in the handbook, section 4, *People*.

## Our part

The first block body was tubes: head 6 cm too high, chest 14 cm wide where a person has 30, waist 25 cm deep where a person has 16. Painters repeated it. With the same words and seeds, a true body gave a more natural neck, head and chest in the five pairs we compared (our eye; the owner has not ruled). Hidden limbs were the second cause: from behind and under a cape, the painter guessed.

So every painter compared before 27 December was judged on a wrong body. Those contests say little.

## The models' part

- People marked faults in 37% of FLUX.1-dev pictures; most were bodies, hands above all ([MagicMirror](https://arxiv.org/pdf/2509.10260)). On prompts chosen for anatomy it failed 45% of the time, and special training only got that to 27% ([ASAP](https://arxiv.org/pdf/2605.25759)).
- One person scored 80 of 100, two 43, a group 16 (MagicMirror). Prefer one person, large.
- Paying does not solve it: the best of ten editors scored 0.65 for bodies touching, while AI judges gave the paid ones about 0.98 ([MPIE-Bench](https://arxiv.org/abs/2607.27616)). GPT-4o missed clear six-fingered hands ([study](https://arxiv.org/html/2503.00811v1)). **The owner's eye outranks any checker.**
- A guide is traced blindly, faults included ([study](https://arxiv.org/pdf/2403.00467)).

## If bodies still fail, in this order

1. **Paint the person large** and set them back with the exact mask from Blender. A light touch-up keeps a wrong body; it needs a strong repaint.
2. **A painter that follows depth.** First choice: Z-Image-Turbo with its [depth control](https://huggingface.co/alibaba-pai/Z-Image-Turbo-Fun-Controlnet-Union-2.1), Apache 2.0, untested on our T4. Then Qwen-Image-Edit-2511 with [Anything2Real](https://huggingface.co/lrzjason/Anything2Real). Qwen-Image-2.1 is research-only: leave it out. Even a correct guide does not guarantee a correct body ([study](https://arxiv.org/pdf/2411.08663)).
3. **A realistic person rendered in 3D,** with AI only softening the computer look.
4. Paid models only with the owner's yes.

Test one change at a time, same words and seeds, about ten pictures each. One or two prove nothing. **Never animate a broken still:** the video keeps the fault ([fal](https://blog.fal.ai/from-clay-3d-render-to-a-real-action-short-a-3d-to-ai-pipeline-with-total-control/)).
