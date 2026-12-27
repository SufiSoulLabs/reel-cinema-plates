"""Look at recorded people before choosing a move: python3 look.py WORK_FOLDER OUT.png 135_07-mawashigeri:0,300 21_10-...+20_10-...:137,241
One row for each: name:first frame,last frame (60 a second), 13 stick figures from the side. Two names with + are two people recorded together, red and blue, with the distance between their nearest hands printed.
Names are the folder names at huggingface.co/datasets/codepawl/cmu-mocap-glb (engine/), or parkour-mocap-glb (motion/). What is missing is downloaded once into WORK_FOLDER. Needs numpy and pillow. Then cut the move with recordings.py."""
import sys, os, urllib.request, numpy as np
from PIL import Image, ImageDraw
here = os.path.dirname(os.path.abspath(__file__)); exec(open(os.path.join(here, 'recordings.py')).read().split('CUTS={')[0])   # its bone list B and its load()
I = {b: i for i, b in enumerate(B)}; work, out, *rows = sys.argv[1:]; os.makedirs(work, exist_ok=True)
C = [("pelvis", "spine_03"), ("spine_03", "neck_01"), ("neck_01", "Head"), ("upperarm_l", "upperarm_r"), ("thigh_l", "thigh_r")] + [(a + s, b + s) for s in ("_l", "_r") for a, b in (("upperarm", "lowerarm"), ("lowerarm", "hand"), ("thigh", "calf"), ("calf", "foot"), ("foot", "ball"))]
def get(n):
    z = os.path.join(work, n + '.npz')
    if not os.path.exists(z):
        g = z[:-4] + '.glb'; urllib.request.urlretrieve('https://huggingface.co/datasets/codepawl/' + (f'cmu-mocap-glb/resolve/main/engine/{n}/{n}.glb' if n[0].isdigit() else f'parkour-mocap-glb/resolve/main/motion/{n}/{n}_motion.glb'), g); load(g, z); os.remove(g)
    return np.load(z)['m'][..., :3, 3]
W = 170; im = Image.new('RGB', (W * 13, W * len(rows)), 'white'); d = ImageDraw.Draw(im)
for r, row in enumerate(rows):
    names, span = row.rsplit(':', 1); who = [get(n) for n in names.split('+')]; a, e = map(int, span.split(',')); fs = np.linspace(a, min(e, min(map(len, who)) - 1), 13).astype(int); side = None
    print(names, 'frames', len(who[0]), *(['nearest hands (m)', [round(float(min(np.linalg.norm(who[0][f][I[x]] - who[1][f][I[y]]) for x in ('hand_l', 'hand_r') for y in ('hand_l', 'hand_r'))), 2) for f in fs]] if len(who) > 1 else []))
    for c, f in enumerate(fs):
        mid = np.mean([w[f][0] for w in who], 0)
        if side is None: side = who[0][f][0] - who[1][f][0] if len(who) > 1 else np.cross(who[0][f][I['thigh_l']] - who[0][f][I['thigh_r']], [0, 1, 0]); side[1] = 0; side = side / max(1e-6, np.linalg.norm(side))
        for w, k in zip(who, ('red', 'blue')):
            q = lambda b: (c * W + W / 2 + (w[f][I[b]] - mid) @ side * 60, r * W + W - 10 - w[f][I[b], 1] * 66)
            for x, y in C: d.line([q(x), q(y)], fill=k, width=3)
            x, y = q('Head'); d.ellipse([x - 6, y - 12, x + 6, y], outline=k, width=2)
        d.text((c * W + 3, r * W + 2), str(f), fill='black')
im.save(out)
