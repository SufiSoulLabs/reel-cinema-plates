"""Is this character built like a person? Holds a sketch against 6,000 measured people (numbers.json). Needs Pillow for `ruler`; `points` and `same` are plain Python.

  python check.py ruler PICTURE OUT.png man|woman TOP SOLE MIDDLE     lays real people's lines over the picture. TOP = top of the skull (not the hair), SOLE = under the feet, MIDDLE = middle line of the body; all in pixels
  python check.py points POINTS.json man|woman                       says which measures are unusual. POINTS.json: {"top": y, "sole": y, "chin": y, ...}, the names are in NAMES below; leave out what cannot be seen
  python check.py same A.json B.json ...                             the same character in several straight pictures: what changed size?

Only for a straight view: standing, whole body, camera level and far away (long lens). A low, near or tilted camera changes the real sizes in the picture, so do not judge such a picture with this.
It tells what is unusual, not what is wrong: a tall thin man is unusual too. It knows adults only."""
import json, sys, pathlib
NUM = json.loads((pathlib.Path(__file__).parent / 'numbers.json').read_text())
NAMES = {'top': 'top of the skull', 'chin': 'under the chin', 'neck': 'pit of the neck', 'nipple': 'nipples', 'navel': 'navel', 'crotch': 'crotch', 'knee': 'middle of the kneecap', 'ankle': 'outer ankle bone', 'sole': 'under the feet', 'elbow_y': 'elbow, arm hanging', 'wrist_y': 'wrist, arm hanging', 'tips_y': 'fingertips, arm hanging',
         'shoulders': '[left x, right x] widest outline of the shoulders, arms hanging', 'waist': '[x, x] at the navel', 'hips': '[x, x] widest', 'head_w': '[x, x] head without ears or hair', 'eyes': '[x, x] the two pupils, looking straight ahead', 'hand': 'length of a flat hand, wrist to tip', 'hand_w': 'width at the knuckles without the thumb', 'finger': 'middle finger, palm side', 'foot': 'length of a foot, seen from the side'}
HEIGHTS = ('neck', 'nipple', 'navel', 'crotch', 'knee', 'ankle', 'elbow_y', 'wrist_y', 'tips_y')
def sizes(p):
    H = p['sole'] - p['top']; w = lambda k: abs(p[k][1] - p[k][0]) if isinstance(p.get(k), list) else p.get(k); o = {}
    for k in HEIGHTS:
        if k in p: o[k] = ((p['sole'] - p[k]) / H * 100, 'height of the ' + NAMES[k])
    head = p['chin'] - p['top'] if 'chin' in p else None
    if head: o['heads'] = (H / head, 'heads high')
    for k, n in (('shoulders', 'width of the shoulders'), ('waist', 'width of the waist'), ('hips', 'width of the hips'), ('head_w', 'width of the head'), ('hand', 'length of the hand'), ('hand_w', 'width of the hand'), ('foot', 'length of the foot')):
        if w(k): o[k] = (w(k) / H * 100, n)
    for a, b, k, n in (('shoulders', 'hips', 'shoulders_hips', 'shoulders to hips'), ('waist', 'hips', 'waist_hips', 'waist to hips'), ('eyes', 'head_w', 'eyes_head', 'distance of the eyes to the width of the head'), ('hand_w', 'hand', 'hand_shape', 'hand, width to length'), ('finger', 'hand', 'finger_hand', 'middle finger to hand')):
        if w(a) and w(b): o[k] = (w(a) / w(b), n)
    for a, k, n in (('shoulders', 'shoulders_heads', 'shoulders, in heads'), ('hand', 'hand_head', 'hand to head'), ('foot', 'foot_head', 'foot to head'), ('head_w', 'head_shape', 'head, width to height')):
        if head and w(a): o[k] = (w(a) / head, n)
    return o
def points(p, who):
    bad = 0
    for k, (x, n) in sizes(p).items():
        if k not in NUM[who]: continue
        r0, lo, mid, hi, r1 = NUM[who][k]; word = 'usual' if lo <= x <= hi else 'less usual' if r0 <= x <= r1 else 'RARE'; bad += word == 'RARE'
        print(f"{word:11}{n:46}{x:7.2f}   real: {mid:.2f} ({lo:.2f} to {hi:.2f})" + ('' if word == 'usual' else '   ' + ('too small' if x < lo else 'too big') + f', {abs(x / mid - 1):.0%} from the middle'))
    print(f'\n{bad} measure(s) that fewer than 1 in 20 real people have. Up to three is ordinary (95 of 100 real people); four or more: redraw, unless meant.'); return bad
def same(files):
    s = [sizes(json.loads(pathlib.Path(f).read_text())) for f in files]; bad = 0
    for k in s[0]:
        v = [q[k][0] for q in s if k in q]
        if len(v) > 1: d = max(v) / min(v) - 1; bad += d > .05; print(f"{'CHANGED' if d > .05 else 'same':9}{s[0][k][1]:46}" + '  '.join(f'{x:.2f}' for x in v) + f'   {d:.0%}')
    print(f'\n{bad} measure(s) moved more than 5 in 100 between pictures (5 is our own line: about what marking by hand gets wrong).'); return bad
def ruler(pic, out, who, top, sole, mid):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(pic).convert('RGB'); W, H0 = im.size; H = sole - top; pad = int(H * .62); big = Image.new('RGB', (W + pad, H0), (250, 249, 246)); big.paste(im, (0, 0)); lay = Image.new('RGBA', big.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay); fs = max(11, int(H * .024))
    try: f = ImageFont.load_default(fs)
    except TypeError: f = ImageFont.load_default()
    y = lambda s: sole - s / 100 * H; N = NUM[who]; blue, red = (20, 110, 190), (200, 70, 40); last = -99
    rows = [('top of the skull', [100] * 5), ('chin', [100 - v for v in N['head'][::-1]])] + [({'nipple': 'nipple line', 'knee': 'kneecap'}.get(k, NAMES[k].split(',')[0]), N[k]) for k in HEIGHTS if not k.endswith('_y')] + [('sole', [0] * 5)]
    for n, v in rows:
        a, b, c = y(v[3]), y(v[2]), y(v[1])
        if c - a > 1: d.rectangle([0, a, W, c], fill=blue + (38,))
        d.line([0, b, W, b], fill=blue + (210,), width=max(1, int(H / 500))); t = max(b, last + fs * 1.25); last = t; d.line([W, b, W + fs, t], fill=blue + (255,), width=max(1, int(H / 600))); d.text((W + fs * 1.4, t), f'{n}  {v[2]:.0f}', font=f, fill=(25, 35, 45, 255), anchor='lm')
    for k, at in (('shoulders', 77), ('hips', 50.5)):              # widths: the arrow is the middle person, the pale ends the usual range
        for s in (-1, 1):
            a, b, c = (mid + s * N[k][i] / 200 * H for i in (1, 2, 3)); d.rectangle([min(a, c), y(at + 2.5), max(a, c), y(at - 2.5)], fill=red + (80,)); d.line([b, y(at + 2.5), b, y(at - 2.5)], fill=red + (255,), width=max(2, int(H / 350)))
    Image.alpha_composite(big.convert('RGBA'), lay).convert('RGB').save(out); print('wrote', out)
if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['ruler'] and len(a) == 7: ruler(a[1], a[2], a[3], *map(float, a[4:7]))
    elif a[:1] == ['points'] and len(a) == 3: sys.exit(min(1, points(json.loads(pathlib.Path(a[1]).read_text()), a[2])))
    elif a[:1] == ['same'] and len(a) > 2: sys.exit(min(1, same(a[1:])))
    else: print(__doc__, '\nNAMES:', *(f'  {k}: {v}' for k, v in NAMES.items()), sep='\n')
