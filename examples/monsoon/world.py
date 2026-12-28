import bpy, bmesh, math, os, random, json, sys
from mathutils import Vector, Matrix
HERE = os.environ["MONSOON_DIR"].rstrip("/") + "/"   # this folder, after sim.py has run
sys.path.insert(0, HERE)
from clock import orbit, ramp, scene, sm
from scripts.street import shophouses
from scripts.water import crowns, footfalls, ripples
import numpy as np
import scripts.stage_kit as stage
stage.tag = RCP_BLENDER["tag_clay_role"]
R = RCP_BLENDER; n = NUM_FRAMES; sc = bpy.context.scene; beauty = RENDER_CONFIG["mode"] == "beauty"; rnd = random.Random(11); FIG = json.load(open(HERE + "fig.json"))
def mat(name, col, rough, **k):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    for a, v in k.items(): b.inputs[a.replace("_", " ")].default_value = v
    return m
def add(name, me, role, m=None, loc=(0, 0, 0), tint=None):
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.location = loc; R["tag_clay_role"](o, role, tint)
    if m and not me.materials: me.materials.append(m)
    return o
def bm_mesh(name, fn, smooth=True):
    b = bmesh.new(); fn(b); me = bpy.data.meshes.new(name); b.to_mesh(me); b.free()
    for p in me.polygons: p.use_smooth = smooth
    return me
def lathe(name, prof, S=20):   # along +x
    def fn(b):
        rows = [[b.verts.new((x, q * math.cos(2 * math.pi * a / S), q * math.sin(2 * math.pi * a / S))) for a in range(S)] for q, x in prof]
        for A, B in zip(rows, rows[1:]):
            for a in range(S): b.faces.new((A[a], A[(a + 1) % S], B[(a + 1) % S], B[a]))
        b.faces.new(rows[0]); b.faces.new(rows[-1]); bmesh.ops.recalc_face_normals(b, faces=b.faces)
    return bm_mesh(name, fn)
def boxes(name, L):
    def fn(b):
        for x, y, z, sx, sy, sz in L:
            for v in bmesh.ops.create_cube(b, size=1)["verts"]: v.co = Vector((v.co.x * sx + x, v.co.y * sy + y, v.co.z * sz + z))
    return bm_mesh(name, fn, False)
def keyf(o, *p, f):
    for q in p: o.keyframe_insert(q, frame=f)
COPPER, WATER = (.72, .34, .16), (.86, .86, .86)   # true colours. Pale blue drops were painted as glowing blue beads
TEAL, BLACK = (.05, .20, .22), (.035, .03, .03)
WEAR = dict(Skin=(.50, .29, .19), Hair=BLACK, Bun=BLACK, Wisps=BLACK, Shirt=TEAL, Skirt=TEAL, Trousers=(.03, .13, .15), Cape=(.80, .33, .04), Eyes=(.72, .69, .65), Iris=(.035, .02, .012))   # left grey, the painter cannot tell cape from dress and smears one over the other
water = mat("Water", (.75, .95, 1), .0, Transmission_Weight=1., IOR=1.33)
mats = dict(Skin=mat("Skin", (.36, .20, .13), .45), Hair=mat("Hair", (.02, .015, .02), .35), Bun=mat("Bun", (.02, .015, .02), .35), Wisps=mat("Wisps", (.02, .015, .02), .35), Shirt=mat("Shirt", (.02, .14, .16), .7), Trousers=mat("Trousers", (.02, .16, .18), .7), Skirt=mat("Skirt", (.02, .14, .16), .7), Eyes=mat("Eyes", (.8, .78, .74), .15), Iris=mat("Iris", (.05, .025, .012), .1), Cape=mat("Cape", (.95, .42, .03), .35, Coat_Weight=.5))
for nm, d in FIG["mesh"].items():
    me = bpy.data.meshes.new(nm); me.from_pydata([tuple(v) for v in d["v"]], [], d["f"]); me.update()
    for p in me.polygons: p.use_smooth = True
    o = add(nm, me, "hero", mats[nm], tint=WEAR.get(nm)); c = o.modifiers.new("Cache", "MESH_CACHE"); c.cache_format = "PC2"; c.filepath = HERE + nm + ".pc2"; c.frame_start = 1; R["mark_ttm_mask"]([o])     # her true outline, for limb_check.py
    if nm == "Cape": s = o.modifiers.new("Thick", "SOLIDIFY"); s.thickness = .008; s.offset = 0
    s = o.modifiers.new("Sub", "SUBSURF"); s.levels = s.render_levels = 1

# --- flooded lantern street running along y ---
bpy.ops.mesh.primitive_plane_add(size=160); fl = bpy.context.object; fl.name = "Flood"; R["tag_clay_role"](fl, "mid", (.012, .020, .030), wet=True); fl.data.materials.append(mat("Flood", (.004, .03, .045), .04))
for nm, (v, f, col, glow) in shophouses(seed=11).items():      # solid houses: plain boxes came back as a different street in every picture
    me = bpy.data.meshes.new(nm); me.from_pydata([tuple(p) for p in v], [], f); me.update(); o = add(nm, me, "bg", mat(nm, col, .6), tint=col); R["tag_clay_role"](o, "bg", col, glow)
add("Ends", boxes("Ends", [(-3, 52, 6, 9, 5, 12), (5, 54, 8, 8, 5, 16), (-4, -52, 7, 9, 5, 14), (4, -54, 5, 9, 5, 10)]), "bg", mat("Wood", (.09, .035, .05), .5), tint=(.09, .06, .05))
lan = lathe("Lantern", [(.05, -.24), (.13, -.22), (.205, -.12), (.225, 0), (.205, .12), (.13, .22), (.05, .24)], S=40); lcol = [mat(f"Glow{i}", c, .5, Emission_Color=(*c, 1), Emission_Strength=6.) for i, c in enumerate(((1, .36, .08), (1, .62, .20), (.95, .18, .16), (.15, .75, .70)))]
wire = []
for r, y in enumerate([-30, -24, -19, -14.5, -10.5, -7, -4, 4, 7, 10.5, 14.5, 19, 24, 30]):
    for i in range(9):
        u = i / 8; x = -5.4 + 10.8 * u; z = 4.6 - .9 * 4 * u * (1 - u) + .25 * math.sin(r * 2.1); m = lan.copy(); m.materials.clear(); m.materials.append(lcol[(i * 3 + r) % 4 if rnd.random() < .5 else (i + r) % 2]); o = add(f"Lan{r}_{i}", m, "hero", None, (x, y, z - .3)); R["tag_clay_role"](o, "hero", (1, .42, .10), .10); o.rotation_euler = (0, math.pi / 2, rnd.uniform(0, 3)); s = rnd.uniform(.85, 1.35); o.scale = (s,) * 3
        o.location.z = z - .24 * s - .02      # the top of the paper touches the cord
    cord = [(-6.3 + 12.6 * k / 60, 4.6 - 3.6 * (q := (k * .21 + -.9) / 10.8) * (1 - q) + .25 * math.sin(r * 2.1)) for k in range(61)]
    wire.append([(x, y, z) for x, z in cord])
def cords(b):   # one unbroken sagging cord a row. Separate straight bars were painted as sticks poking out of the lanterns
    for line in wire:
        rings = [[b.verts.new((x, y + .007 * math.cos(a), z + .007 * math.sin(a))) for a in (.8, 2.4, 3.9, 5.5)] for x, y, z in line]
        for A, B in zip(rings, rings[1:]):
            for k in range(4): b.faces.new((A[k], A[(k + 1) % 4], B[(k + 1) % 4], B[k]))
add("Cords", bm_mesh("Cords", cords), "bg", mats["Hair"], tint=(.05, .04, .035))

# --- the water answers her feet: rings on a fine grid, keyed at every frame, and crowns of drops ---
T_ = [scene(i) for i in range(1, n + 1)]; HITS = [h for side in ("foot_l", "foot_r") for h in footfalls(FIG["feet"][side], T_)] + [(T_[0] - .5 - .35 * k, x, y, .5) for k, (x, y) in enumerate(((.07, -.05), (-.15, -.15)))]
pour = random.Random(8); HITS_RAIN = [(pour.uniform(T_[0] - 1, T_[-1]), pour.uniform(-3.2, 3.2), pour.uniform(-3.2, 3.2), .05) for _ in range(260)]
G = 180; ax = np.linspace(-1, 1, G + 1); ax = 14 * np.sign(ax) * (.18 * np.abs(ax) + .82 * np.abs(ax) ** 2.4); XY = np.stack(np.meshgrid(ax, ax, indexing="xy"), -1); FADE = np.clip((14 - np.abs(XY).max(-1)) / 2, 0, 1); NEAR = np.clip((4.5 - np.abs(XY).max(-1)) / 2, 0, 1)      # fine near her, coarse far off
SWELL = [(random.Random(k).uniform(0, 6.28), random.Random(k + 50).uniform(.35, 1.6), random.Random(k + 90).uniform(0, 6.28)) for k in range(14)]
me = bpy.data.meshes.new("Pool"); me.from_pydata([(x, y, .004) for y in ax for x in ax], [], [[j * (G + 1) + i, j * (G + 1) + i + 1, (j + 1) * (G + 1) + i + 1, (j + 1) * (G + 1) + i] for j in range(G) for i in range(G)]); me.update()
for p in me.polygons: p.use_smooth = True
pool = add("Pool", me, "mid", mats.get("Flood")); R["tag_clay_role"](pool, "mid", (.012, .020, .030), wet=True)
def surface(sc_, *_):
    t = T_[min(n, max(1, sc_.frame_current)) - 1]; z = (ripples(XY, t, HITS) + ripples(XY, t, HITS_RAIN, wave=.06, height=.005)) * NEAR + .006
    for a, w, ph in SWELL: z = z + FADE * .0011 * w * np.cos((XY[..., 0] * math.cos(a) + XY[..., 1] * math.sin(a)) * 6.28 / w - t * 2.2 / math.sqrt(w) + ph)
    pool.data.vertices.foreach_set("co", np.concatenate([XY, z[..., None]], -1).reshape(-1).astype("f4")); pool.data.update()
    bits = list(crowns(t, HITS)); old = bpy.data.objects.get("Crown"); keep = stage.spray("Crown_", bits, "mid", tint=WATER) if bits else None
    if old: bpy.data.objects.remove(old)
    if keep: keep.name = "Crown"
bpy.app.handlers.frame_change_post.append(surface)
# --- the light is in the layout too: the video model and the painter both read it ---
if not beauty:
    sc["clay_sky"] = (.060, .100, .18, 1.5)     # deep blue dusk
    for k, (x, y, e) in enumerate([(sx * 4.6, y, 130) for sx in (-1, 1) for y in (-20, -11, -4.5, 4.5, 11, 20)]):
        L = bpy.data.lights.new(f"Lamp{k}", "POINT"); L.energy = e; L.color = (1, .46, .14); L.shadow_soft_size = .5; o = bpy.data.objects.new(f"Lamp{k}", L); sc.collection.objects.link(o); o.location = (x, y, 3.0); o.visible_glossy = False      # the lanterns shine in the water, the lamps behind them do not
    L = bpy.data.lights.new("Dusk", "SUN"); L.energy = 2.4; L.color = (.45, .62, 1); L.angle = 1.2; o = bpy.data.objects.new("Dusk", L); sc.collection.objects.link(o); o.rotation_euler = (.5, .2, .7)

# --- one unbroken move round the dancer, turning the same way as the spin ---
def cam_state(f):
    a = math.radians(orbit(f))
    r = ramp(f, [(1, 2.6), (60, 2.35), (120, 2.30), (180, 2.40), (240, 2.9), (284, 1.86), (320, 1.74), (352, .69), (361, .65)]); z = ramp(f, [(1, 1.25), (76, .72), (150, .62), (225, 1.40), (286, 1.24), (320, 1.28), (352, 1.48), (361, 1.48)])
    tz = ramp(f, [(1, 1.12), (76, .86), (170, .84), (230, 1.05), (286, 1.20), (320, 1.20), (352, 1.47), (361, 1.47)]); off = ramp(f, [(1, .28), (90, .10), (200, .14), (240, .20), (286, .47), (322, .45), (352, .09), (361, .07)])
    return Vector((r * math.cos(a), r * math.sin(a), z)), Vector((0, 0, tz)) + Vector((-math.sin(a), math.cos(a), 0)) * off
cams = [cam_state(i)[0] for i in range(1, n + 1)]
if not beauty: stage.edge_light(cams, [(0, 0, cam_state(i)[1].z) for i in range(1, n + 1)], [bpy.data.objects[k] for k in FIG["mesh"]], energy=420)
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 25; cam.data.clip_start = .02; cam.data.clip_end = 300; cam.rotation_mode = "QUATERNION"; cam.data.dof.use_dof = beauty; cam.data.dof.aperture_fstop = 4.; lastq = None
for i in range(1, n + 1):
    p, t = cam_state(i); q = (t - p).to_track_quat("-Z", "Y")
    if lastq and q.dot(lastq) < 0: q.negate()
    lastq = q; cam.location = p; cam.rotation_quaternion = q; cam.data.dof.focus_distance = max(.6, (Vector((0, 0, 1)) - p).length - .1); keyf(cam, "location", "rotation_quaternion", f=i); cam.data.dof.keyframe_insert("focus_distance", frame=i)

# --- bullets: life size (3.4 cm), one smooth pointed shape. Grooves and rims get painted as screws and shell casings ---
bm = lathe("Bullet", [(.0004, .0215), (.0018, .0185), (.0034, .0135), (.0049, .007), (.0060, -.001), (.0062, -.006), (.0062, -.0135), (.0052, -.0195), (.0008, -.0197)]); bm.transform(Matrix.Scale(.83, 4)); bm.materials.append(mat("Copper", (.85, .42, .22), .2, Metallic=1.))
RUN = [0.]
for i in range(1, n + 1): RUN.append(RUN[-1] + ramp(i, [(1, .25), (9, .25), (16, .035), (34, .035), (50, .05), (66, .006), (188, .006), (202, .25), (240, .3)]))
near = lambda p, i: (p - cams[i - 1]).length
FIRST = [(.34, 1.37, -.05), (.10, 1.22, -.30), (-.16, 1.30, .12), (.22, 1.12, .30), (-.34, 1.18, -.18), (.46, 1.26, -.42), (-.05, 1.46, -.55), (.74, 1.10, .05), (-.48, 1.40, .35), (.58, 1.48, .42), (.02, 1.08, .55), (-.26, 1.52, -.80), (.90, 1.34, -.25)]   # x, z, y at frame 124: they cross where her head and chest were
FIRST = [q for q in FIRST if min((Vector((q[0], q[2] + RUN[i] - RUN[124], q[1])) - cams[i - 1]).length for i in range(66, 188)) > 1.2]   # a round nearer the lens than she is looks huge beside her
print("FIRST FLIGHT", len(FIRST), "rounds")
for b, (x, z, y1) in enumerate(FIRST):
    o = add(f"Shot{b}", bm, "hero", tint=COPPER)
    for i in range(1, n + 1):
        p = Vector((x, y1 + RUN[i] - RUN[124], z)); o.location = p; o.rotation_euler = (RUN[i] * 9, 0, math.pi / 2); o.hide_render = abs(p.y) > 20 or near(p, i) < .16; keyf(o, "location", "rotation_euler", "hide_render", f=i)
def trail(name, at, back, hide, m=16):   # raindrops strung out behind a bullet, finer with distance. Never rings: they read as hoops
    for k in range(m):
        q = add(f"{name}{k}", dm, "mid", tint=WATER); u = (k + 1) / m; s0 = .0032 * (1 - .75 * u) * rnd.uniform(.7, 1.3); w = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * .012 * u
        for i in range(1, n + 1, 2): q.location = at(i) + back * (.028 + .30 * u ** 1.3) + w; q.scale = (s0,) * 3; q.hide_render = hide(i); keyf(q, "location", "scale", "hide_render", f=i)
dm = bm_mesh("Drop", lambda b: bmesh.ops.create_icosphere(b, subdivisions=2, radius=1)); dm.materials.append(water)
def wisp(b):   # a straight thread of torn rain, widest just behind the round, fading to nothing
    rows = [[b.verts.new((-u, q * math.cos(a), q * math.sin(a))) for a in (0, 1.05, 2.09, 3.14, 4.19, 5.24)] for u, q in ((.022, .0008), (.05, .0020), (.14, .0017), (.28, .0010), (.42, .0002))]
    for A, B in zip(rows, rows[1:]):
        for k in range(6): b.faces.new((A[k], A[(k + 1) % 6], B[(k + 1) % 6], B[k]))
WISP = bm_mesh("Wisp", wisp)
def positions(o): c = [o.animation_data.action.fcurves.find("location", index=k) for k in range(3)]; return [Vector([q.evaluate(i) for q in c]) for i in range(1, n + 1)]
def hidden(o, i): return o.animation_data.action.fcurves.find("hide_render").evaluate(i) > .5
def streak(rounds):   # small things read as fast, and as coming from somewhere, by what they drag. Never by being made larger
    for o in rounds:
        w = add("Wisp_" + o.name, WISP, "mid", tint=(.62, .74, .86)); R["tag_clay_role"](w, "mid", (.62, .74, .86), .03); w.parent = o; at = positions(o)
        for i in range(1, n + 1): w.hide_render = near(at[i - 1], i) < .75 or hidden(o, i); keyf(w, "hide_render", f=i)      # close to the lens a thread looks like a white stick
# slow time explains them: rounds that cross close over her, at her own distance from the lens, so their size reads true beside her
for b, (f0, side, up) in enumerate(((92, .10, .20), (124, -.02, .25), (124, -.34, .33), (150, .05, .22))):     # side and height are measured from her head
    c, t = cam_state(f0); v = (t - c).normalized(); r_ = v.cross(Vector((0, 0, 1))).normalized(); p0 = Vector(FIG["head"][f0 - 1]) - v * .10 + r_ * side + Vector((0, 0, up)); o = add(f"Drift{b}", bm, "hero", tint=COPPER); at = lambda i, p0=p0, f0=f0: p0 + Vector((0, RUN[i] - RUN[f0], 0)); hid = lambda i, at=at: abs(at(i).y) > 6 or near(at(i), i) < .22 or i < 52 or i > 200
    for i in range(1, n + 1): o.location = at(i); o.rotation_euler = (RUN[i] * 9, 0, math.pi / 2); o.hide_render = hid(i); keyf(o, "location", "rotation_euler", "hide_render", f=i)
    trail(f"DriftTrail{b}_", at, Vector((0, -1, 0)), hid)
streak([o for o in list(sc.objects) if o.name.rstrip("0123456789") in ("Shot", "Drift")])
# --- the stop: a flock from her left, halted in open air before her raised palm. Seen from the side, noses toward her, nothing covering them ---
def fall(z, t):
    t0 = math.sqrt(2 * (z - .02) / 9.8); return z - 4.9 * t * t if t < t0 else .02
PALM, GUN, STOP = Vector((.55, -.40, 1.36)), Vector((11.3, -6.6, 1.5)), []
OUT = (GUN - PALM).normalized(); ACROSS = OUT.cross(Vector((0, 0, 1))).normalized()
while len(STOP) < 32:
    far = .09 + .62 * rnd.random() ** 1.2; wide = .035 + .42 * far; p = PALM + OUT * far + ACROSS * rnd.gauss(0, wide) + Vector((0, 0, rnd.gauss(0, wide * 1.2)))
    if .5 < p.z < 2.0 and (p - cams[307]).length > .97 * (PALM - cams[307]).length and all((p - q).length > .075 for q in STOP) and (p - cams[307]).length > .55: STOP.append(p)
STOP.sort(key=lambda p: -(p - PALM).length)
for b, p0 in enumerate(STOP):   # the outer ones stop first, the last one stops a hand's width away
    o = add(f"Stop{b}", bm, "hero", tint=COPPER); aim = (PALM + (p0 - PALM) * .25 - GUN).normalized(); q0 = aim.to_track_quat("X", "Z"); stop, rel, tw = 262 + 32 * b / len(STOP), 316 + 6 * rnd.random(), rnd.uniform(-1, 1); o.rotation_mode = "QUATERNION"
    at = lambda i, p0=p0, aim=aim, stop=stop: p0 - aim * 9. * max(0., (stop - i) / 44) ** 2.3
    hid = lambda i, at=at: i < 216 or near(at(i), i) < .40 or i > 315
    for i in range(1, n + 1):
        tt = max(0., (i - rel) / 24); p = at(i); roll = 40 * max(0., (stop - i) / 44) ** 2.3; o.location = (p.x, p.y, fall(p.z, tt)) if tt else p
        o.rotation_quaternion = q0 @ Matrix.Rotation(roll, 3, "X").to_quaternion() @ Matrix.Rotation(-tt * 3 * tw, 3, "Y").to_quaternion(); o.hide_render = i < 216 or near(p, i) < .40; keyf(o, "location", "rotation_quaternion", "hide_render", f=i)
    if b % 2 == 0: trail(f"StopTrail{b}_", at, -aim, hid, 9)

for o in sc.objects:      # lit brass. Reddish copper was painted as pink pills; unlit brown vanished against the street
    if o.name.rstrip("0123456789") in ("Shot", "Drift", "Stop"): R["tag_clay_role"](o, "hero", (.86, .50, .13), .05)
# --- rain: threads when time runs, hanging beads when it slows ---
for b in range(760):
    a = rnd.uniform(0, 2 * math.pi); h = .45 + 4.4 * rnd.random() ** .8; z = rnd.uniform(0, 3.4); s = rnd.uniform(.0025, .0045)
    if min((Vector((h * math.cos(a), h * math.sin(a))) - c.xy).length for c in cams[::9]) < 1.1: continue   # a big oval drop near the lens is painted as a bullet
    o = add(f"Rain{b}", dm, "mid", tint=WATER); last = None
    for i in range(1, n + 1, 2):
        zz = (z - 5.2 * scene(i)) % 3.4; v = ramp(i, [(1, 1), (10, 1), (26, .2), (64, 0), (188, 0), (202, .5), (226, .5), (262, 0), (314, 0), (334, 1)]); k = 1
        if last is not None and zz > last + .4: k = 0; keyf(o, "scale", f=i - 1) if o.scale.x == 0 else (setattr(o, "scale", (0, 0, 0)), keyf(o, "scale", f=i - 1))
        o.scale = (s * (1 - .45 * v) * k, s * (1 - .45 * v) * k, s * (1 + 16 * v) * k); o.location = (h * math.cos(a), h * math.sin(a), zz); keyf(o, "scale", "location", f=i); last = zz
for ac in bpy.data.actions:
    for fc in ac.fcurves:
        for kp in fc.keyframe_points: kp.interpolation = "CONSTANT" if fc.data_path == "hide_render" else "LINEAR"

# would a stranger see what these are? Printed for every key moment
for f in (124, 300, 308):
    r = R["check_props"]({"bullets": [o for o in sc.objects if o.name.rstrip("0123456789") in (("Shot", "Drift") if f < 200 else ("Stop",))]}, f, beside=Vector((0, 0, 1.0)) if f < 200 else PALM)["groups"]["bullets"]; q = sorted(o["px"] for o in r["objects"]); print("PROPS", f, "ok" if r["ok"] else "LOOK", "in frame", r["in_frame"], "bad", len(r["bad"]), "px", q[:1] + q[len(q) // 2:len(q) // 2 + 1] + q[-1:], "seen", [o["seen"] for o in r["objects"]][:8], flush=True)
from scripts.staging_check import cause_first, orbit_reads
def size_seen(p, i):   # a round and the thread of rain it drags, as a share of the picture's height
    eye, aim = cam_state(i); v = Vector(p) - eye; ahead = v.dot((aim - eye).normalized())
    return .15 * 25 / (36 * ahead) if ahead > .16 and v.angle(aim - eye) < math.radians(26) else 0
seen = [max(size_seen((x, y1 + RUN[i] - RUN[124], z), i) for x, z, y1 in FIRST) for i in range(1, n + 1)]
for w in orbit_reads([orbit(i) for i in range(1, n + 1)], [0.] * n) + cause_first(seen, 26, height=1): print("STAGING LOOK", w, flush=True)
print("STAGING rounds plainly seen from frame", next((i + 1 for i, s in enumerate(seen) if s > .02), None), "she moves at 26", flush=True)
