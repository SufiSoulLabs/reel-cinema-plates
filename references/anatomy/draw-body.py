"""Draws the plain bodies and the hand of this folder, straight on, without perspective, so they can be measured in the picture.
python draw-body.py MHR_ASSETS man|woman OUT.png            needs: pip install mhr torch scipy pillow; mhr-download-assets --lod 1 (Meta's Momentum Human Rig, Apache 2.0)
Set by us: man/woman dial, weight and leg, spine and hip length near the survey's middle person (proportions.md); the face is smoothed away on purpose, a half-true face looks uncanny.
Paid for: do not set the chest by the survey's rib cage width. That is bone, the outline is wider: the man came out as a woman."""
import sys, numpy as np, torch
from scipy.sparse import coo_matrix
from PIL import Image
from mhr import MHR
assets, who, out = sys.argv[1:4]; z = np.load(f'{assets}/rig.npz', allow_pickle=False); names = [str(n) for n in z['parameter_names'][:204]]; J = {str(n): i for i, n in enumerate(z['joint_names'])}; m = MHR.from_files(assets, device='cpu', lod=1); F = m.faces.numpy()
DIALS = [('id', 0)] + [('p', names.index('scale_' + n)) for n in ('spine_length', 'uplegs', 'lowlegs', 'hip_width')]
def body(x):
    i, p = torch.zeros(1, 45), torch.zeros(1, 204); i[0, 1] = -1.4 if who == 'man' else 1.3
    for (k, n), v in zip(DIALS, x): (i if k == 'id' else p)[0, n] = float(v)
    with torch.no_grad(): v, s = m(i, p, torch.zeros(1, 72))
    v, j = v[0].numpy().astype(float), s[0, :, :3].numpy(); lo = v[:, 1].min(); return v - [0, lo, 0], j - [0, lo, 0]
def got(v, j):                                                 # crotch height, waist width, hip width, knee height: hundredths of the height
    H = v[:, 1].max(); wide = lambda y, lim: np.ptp(v[(abs(v[:, 1] - y * H) < .012 * H) & (abs(v[:, 0]) < lim * H)][:, 0]) / H * 100
    return np.array([v[(abs(v[:, 0]) < .6) & (v[:, 1] < .6 * H) & (v[:, 1] > .35 * H)][:, 1].min() / H * 100, wide(.6, .135), max(wide(y, .2) for y in (.48, .5, .52)), j[J['l_lowleg']][1] / H * 100])
want = np.array({'man': [48.1, 18.6, 19.6, 27.8], 'woman': [48.0, 18.3, 21.7, 27.5]}[who]); x, step, hold = np.zeros(5), np.array([.4] + [.03] * 4), np.array([.05] + [25.] * 4)
for _ in range(5):
    r = got(*body(x)) - want; D = np.stack([(got(*body(x + step * (np.arange(5) == k))) - want - r) / step[k] for k in range(5)], 1); x = x - .8 * np.linalg.solve(D.T @ D + np.diag(hold), D.T @ r + hold * x)
v, j = body(x); print(who, 'crotch, waist, hips, knee:', got(v, j).round(1), 'wanted', want); H = v[:, 1].max()
e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); N = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(v), len(v))).tocsr(); N.data[:] = 1; deg = np.asarray(N.sum(1)).ravel()[:, None]
w = (np.clip((v[:, 1] / H - .872) / .02, 0, 1) * np.clip((v[:, 2] - v[v[:, 1] > .9 * H][:, 2].mean() + 1) / 3, 0, 1) * (abs(v[:, 0]) < 6.3))[:, None]
for _ in range(500): v = v + w * .5 * (N @ v / deg - v)
def draw(p, W, Hh, scale, cx, cy, base=(200, 190, 178)):
    n = np.zeros_like(p); f = np.cross(p[F[:, 1]] - p[F[:, 0]], p[F[:, 2]] - p[F[:, 0]]); [np.add.at(n, F[:, i], f) for i in range(3)]; n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    X, Y, Z, S = p[:, 0] * scale + cx, cy - p[:, 1] * scale, np.full((Hh, W), -1e9), np.zeros((Hh, W, 3))
    for a, b, c in F:
        x0, x1 = max(0, int(min(X[a], X[b], X[c]))), min(W - 1, int(max(X[a], X[b], X[c])) + 1); y0, y1 = max(0, int(min(Y[a], Y[b], Y[c]))), min(Hh - 1, int(max(Y[a], Y[b], Y[c])) + 1); d = (Y[b] - Y[c]) * (X[a] - X[c]) + (X[c] - X[b]) * (Y[a] - Y[c])
        if x1 < x0 or y1 < y0 or abs(d) < 1e-9: continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1)); u = ((Y[b] - Y[c]) * (gx - X[c]) + (X[c] - X[b]) * (gy - Y[c])) / d; t = ((Y[c] - Y[a]) * (gx - X[c]) + (X[a] - X[c]) * (gy - Y[c])) / d; s = 1 - u - t; z_ = u * p[a, 2] + t * p[b, 2] + s * p[c, 2]; q = Z[y0:y1 + 1, x0:x1 + 1]; k = (u >= -.001) & (t >= -.001) & (s >= -.001) & (z_ > q); q[k] = z_[k]; S[y0:y1 + 1, x0:x1 + 1][k] = (u[..., None] * n[a] + t[..., None] * n[b] + s[..., None] * n[c])[k]
    S /= np.linalg.norm(S, axis=2, keepdims=True) + 1e-9; L = np.array([-.45, .55, .7]); light = np.clip(S @ L / np.linalg.norm(L), 0, 1) * .75 + .3 - np.clip(1 - S[..., 2], 0, 1) ** 3 * .25; im = np.full((Hh, W, 3), 250, 'u1'); hit = Z > -1e8; im[hit] = np.clip(np.array(base) * light[..., None], 0, 255).astype('u1')[hit]; return im
Image.fromarray(draw(v, 860, 1060, 1000 / H, 430, 1030)).save(out); print('wrote', out, ': top of the skull at 30, soles at 1030, middle at 430')
