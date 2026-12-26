import bpy, bmesh, math, os, random, json, sys
from mathutils import Vector, Matrix
HERE = os.environ["MONSOON_DIR"].rstrip("/") + "/"   # this folder, after sim.py has run
sys.path.insert(0, HERE)
from clock import ramp, scene, sm, dent, swell
R = RCP_BLENDER; n = NUM_FRAMES; sc = bpy.context.scene; beauty = RENDER_CONFIG["mode"] == "beauty"; rnd = random.Random(11); FIG = json.load(open(HERE + "fig.json"))
def mat(name, col, rough, **k):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    for a, v in k.items(): b.inputs[a.replace("_", " ")].default_value = v
    return m
def add(name, me, role, m=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.location = loc; R["tag_clay_role"](o, role)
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
water = mat("Water", (.75, .95, 1), .0, Transmission_Weight=1., IOR=1.33)
mats = dict(Skin=mat("Skin", (.36, .20, .13), .45), Hair=mat("Hair", (.02, .015, .02), .35), Bun=mat("Bun", (.02, .015, .02), .35), Wisps=mat("Wisps", (.02, .015, .02), .35), Shirt=mat("Shirt", (.02, .14, .16), .7), Trousers=mat("Trousers", (.02, .16, .18), .7), Skirt=mat("Skirt", (.02, .14, .16), .7), Cape=mat("Cape", (.95, .42, .03), .35, Coat_Weight=.5), WaterRing=water, StrandA=water, StrandB=water)
for nm, d in FIG["mesh"].items():
    me = bpy.data.meshes.new(nm); me.from_pydata([tuple(v) for v in d["v"]], [], d["f"]); me.update()
    for p in me.polygons: p.use_smooth = True
    o = add(nm, me, "hero", mats[nm]); c = o.modifiers.new("Cache", "MESH_CACHE"); c.cache_format = "PC2"; c.filepath = HERE + nm + ".pc2"; c.frame_start = 1
    if nm == "Cape": s = o.modifiers.new("Thick", "SOLIDIFY"); s.thickness = .008; s.offset = 0
    s = o.modifiers.new("Sub", "SUBSURF"); s.levels = s.render_levels = 1
    if nm in ("WaterRing", "StrandA", "StrandB"):   # no hairline hoop before the ring forms or after it bursts
        for f, h in ((1, True), (205, False), (332, True)): o.hide_render = h; o.keyframe_insert("hide_render", frame=f)

# --- flooded lantern street running along y ---
bpy.ops.mesh.primitive_plane_add(size=160); fl = bpy.context.object; fl.name = "Flood"; R["tag_clay_role"](fl, "mid"); fl.data.materials.append(mat("Flood", (.004, .03, .045), .04))
H, AW, SIGN = [], [], []
for side in (-1, 1):
    y = -46
    while y < 46:
        w = rnd.uniform(2.6, 4.2); h = rnd.uniform(5, 10.5); x = side * (6.2 + rnd.uniform(0, .5)); H.append((x + side * 2, y + w / 2, h / 2, 4, w - .08, h)); fx = x - side * .05
        AW.append((fx - side * .55, y + w / 2, 2.75, 1.3, w * .86, .10))
        for q in range(int((h - 3) // 2.1)): H.append((fx, y + w / 2, 4.1 + q * 2.1, .5, w * .7, .10)); AW.append((fx, y + w * .3, 4.7 + q * 2.1, .12, w * .22, 1.0)); AW.append((fx, y + w * .7, 4.7 + q * 2.1, .12, w * .22, 1.0))
        for q in (.06, .5, .94): H.append((fx - side * 1.05, y + w * q, 1.36, .09, .09, 2.72))
        H.append((fx, y + w / 2, .35, .9, w * .7, .7))
        if rnd.random() < .6: SIGN.append((fx - side * .7, y + w * .2, rnd.uniform(3.6, 4.6), .9, .10, 1.3))
        y += w
H += [(-3, 52, 6, 9, 5, 12), (5, 54, 8, 8, 5, 16), (-4, -52, 7, 9, 5, 14), (4, -54, 5, 9, 5, 10)]
add("Houses", boxes("Houses", H), "bg", mat("Wood", (.09, .035, .05), .5)); add("Awnings", boxes("Awnings", AW), "mid", mat("Awning", (.10, .22, .25), .6)); add("Signs", boxes("Signs", SIGN), "mid", mat("Sign", (.5, .08, .12), .5))
lan = lathe("Lantern", [(.05, -.24), (.13, -.22), (.205, -.12), (.225, 0), (.205, .12), (.13, .22), (.05, .24)]); lcol = [mat(f"Glow{i}", c, .5, Emission_Color=(*c, 1), Emission_Strength=6.) for i, c in enumerate(((1, .36, .08), (1, .62, .20), (.95, .18, .16), (.15, .75, .70)))]
wire = []
for r, y in enumerate([-30, -24, -19, -14.5, -10.5, -7, -4, 4, 7, 10.5, 14.5, 19, 24, 30]):
    for i in range(9):
        u = i / 8; x = -5.4 + 10.8 * u; z = 4.6 - .9 * 4 * u * (1 - u) + .25 * math.sin(r * 2.1); m = lan.copy(); m.materials.clear(); m.materials.append(lcol[(i * 3 + r) % 4 if rnd.random() < .5 else (i + r) % 2]); o = add(f"Lan{r}_{i}", m, "hero", None, (x, y, z - .3)); o.rotation_euler = (0, math.pi / 2, rnd.uniform(0, 3)); s = rnd.uniform(.85, 1.35); o.scale = (s,) * 3
        if i < 8: u2 = (i + 1) / 8; wire.append((x + .675, y, z - .9 * 2 * (u2 * (1 - u2) - u * (1 - u)), 1.36, .015, .015))
add("Wires", boxes("Wires", wire), "bg", mats["Hair"])

# --- one unbroken move round the dancer, turning the same way as the spin ---
def cam_state(f):
    L, e = 330, 46; g = min(L, max(0, f - 12)); v = 1 / (L - e); u = v * g * g / (2 * e) if g < e else 1 - v * (L - g) ** 2 / (2 * e) if g > L - e else v * (g - e / 2); a = math.radians(-62 + 345 * u)
    r = ramp(f, [(1, 2.75), (70, 2.6), (120, 2.35), (180, 2.45), (240, 3.0), (290, 2.6), (320, 2.5), (361, 1.75)]); z = ramp(f, [(1, 1.25), (80, .50), (150, .62), (225, 1.55), (286, 1.62), (320, 1.60), (361, 1.50)])
    tz = ramp(f, [(1, 1.18), (80, .72), (170, .74), (230, 1.05), (286, 1.06), (320, 1.10), (361, 1.36)]); off = ramp(f, [(1, .28), (90, .10), (200, .14), (260, .05), (361, .22)])
    return Vector((r * math.cos(a), r * math.sin(a), z)), Vector((0, 0, tz)) + Vector((-math.sin(a), math.cos(a), 0)) * off
cams = [cam_state(i)[0] for i in range(1, n + 1)]
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 25; cam.data.clip_start = .02; cam.data.clip_end = 300; cam.rotation_mode = "QUATERNION"; cam.data.dof.use_dof = beauty; cam.data.dof.aperture_fstop = 4.; lastq = None
for i in range(1, n + 1):
    p, t = cam_state(i); q = (t - p).to_track_quat("-Z", "Y")
    if lastq and q.dot(lastq) < 0: q.negate()
    lastq = q; cam.location = p; cam.rotation_quaternion = q; cam.data.dof.focus_distance = max(.6, (Vector((0, 0, 1)) - p).length - .1); keyf(cam, "location", "rotation_quaternion", f=i); cam.data.dof.keyframe_insert("focus_distance", frame=i)

# --- bullets, slim and about 4 cm long. Bigger was noticed at once; under about 12 pixels the painter cannot see them. First flight skims over the spin; second dives into the water ring ---
bm = lathe("Bullet", [(.001, .040), (.007, .034), (.0125, .024), (.0165, .009), (.0175, 0), (.0175, -.022), (.016, -.024), (.016, -.027), (.0175, -.029), (.0175, -.035), (.015, -.037)]); bm.transform(Matrix.Diagonal((.53, .39, .39, 1))); bm.materials.append(mat("Brass", (.95, .55, .16), .16, Metallic=1.))
RUN = [0.]
for i in range(1, n + 1): RUN.append(RUN[-1] + ramp(i, [(1, .06), (22, .07), (56, .017), (176, .017), (206, .20), (240, .3)]))
near = lambda p, i: (p - cams[i - 1]).length
FIRST = [(-.10, 1.20, .10), (.22, 1.31, -.30), (-.34, 1.36, -.55), (.42, 1.18, .45), (.06, 1.50, .70), (-.50, 1.22, .85), (.30, 1.58, -.95), (-.18, 1.66, -1.25), (.55, 1.42, -1.5), (-.02, 1.28, -1.75), (-.42, 1.52, 1.35), (.14, 1.40, 1.6)]   # x, z, y at frame 124
for b, (x, z, y1) in enumerate(FIRST):
    o = add(f"Shot{b}", bm, "hero")
    for i in range(1, n + 1):
        p = Vector((x, y1 + RUN[i] - RUN[124], z)); o.location = p; o.rotation_euler = (RUN[i] * 9, 0, math.pi / 2); o.hide_render = abs(p.y) > 20 or near(p, i) < .32; keyf(o, "location", "rotation_euler", "hide_render", f=i)
big = add("NearMiss", bm, "hero"); big.scale = (1.3,) * 3   # opens the film: one round tears past the lens and the dancer's ear
for i in range(1, n + 1):
    u = (i - 6) / 30; p = Vector((1.24, -3.5, 1.16)).lerp(Vector((.30, 0, 1.56)), u); big.location = p; big.rotation_euler = (i * .55, 0, math.pi / 2 + .262); big.hide_render = i > 100; keyf(big, "location", "rotation_euler", "hide_render", f=i)
def trail(name, at, back, hide, m=16):   # raindrops strung out behind a bullet, finer with distance. Never rings: they read as hoops
    for k in range(m):
        q = add(f"{name}{k}", dm, "mid"); u = (k + 1) / m; s0 = .0052 * (1 - .75 * u) * rnd.uniform(.7, 1.3); w = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * .012 * u
        for i in range(1, n + 1, 2): q.location = at(i) + back * (.028 + .30 * u ** 1.3) + w; q.scale = (s0,) * 3; q.hide_render = hide(i); keyf(q, "location", "scale", "hide_render", f=i)
dm = bm_mesh("Drop", lambda b: bmesh.ops.create_icosphere(b, subdivisions=2, radius=1)); dm.materials.append(water)
path = lambda i: Vector((1.24, -3.5, 1.16)).lerp(Vector((.30, 0, 1.56)), (i - 6) / 30)
trail("NearTrail", path, (path(1) - path(2)).normalized(), lambda i: i > 100)
# slow time explains them: the camera glides past three life-size rounds, close enough to see each one turn
for b, (f0, side, up, dist) in enumerate(((88, -.02, .045, .36), (118, .10, .05, .75), (150, .04, .10, .80))):
    c, t = cam_state(f0); v = (t - c).normalized(); r_ = v.cross(Vector((0, 0, 1))).normalized(); p0 = c + v * dist + r_ * side + Vector((0, 0, up)); o = add(f"Drift{b}", bm, "hero"); o.scale = (.85, .74, .74); at = lambda i, p0=p0, f0=f0: p0 + Vector((0, RUN[i] - RUN[f0], 0)); hid = lambda i, at=at: abs(at(i).y) > 6 or near(at(i), i) < .22 or i < 52 or i > 200
    for i in range(1, n + 1): o.location = at(i); o.rotation_euler = (RUN[i] * 9, 0, math.pi / 2); o.hide_render = hid(i); keyf(o, "location", "rotation_euler", "hide_render", f=i)
    trail(f"DriftTrail{b}_", at, Vector((0, -1, 0)), hid)
SEC = []
while len(SEC) < 46:
    a = 2 * math.pi * (len(SEC) + rnd.uniform(-.45, .45)) / 46; SEC.append((a, rnd.uniform(-.014, .014), (rnd.uniform(279, 288) if math.cos(a + math.pi / 2) > .8 else rnd.uniform(258, 284)), rnd.uniform(-1, 1), rnd.random()))
def fall(z, t):
    t0 = math.sqrt(2 * (z - .02) / 9.8); return z - 4.9 * t * t if t < t0 else .02
for b, (a, dz, stop, tw, d) in enumerate(SEC):
    # nose in the water, each a few degrees off
    o = add(f"Dive{b}", bm, "hero"); u = Vector((math.cos(a), math.sin(a), 0)); rel = 324 + 7 * d;
    for i in range(1, n + 1):
        t = scene(i) * 6; r0 = 1.16 - dent(a, i) + .035 * math.sin(3 * a + t) + .02 * math.sin(7 * a - 1.7 * t); z0 = 1.06 + .05 * math.sin(2 * a + .8 * t) + .018 * math.sin(5 * a - 2 * t) + dz; back = 8. * max(0., (stop - i) / 42) ** 2.3; tt = max(0., (i - rel) / 24); p = u * (r0 + float(swell(a, t)) + .007 + back); p.z = fall(z0, tt) if tt else z0
        o.location = p; o.rotation_euler = (back * 6, tt * 3 * tw + .16 * tw, a + math.pi + .22 * math.sin(9 * d)); o.hide_render = back > 9 or i < 214 or near(p, i) < .6; keyf(o, "location", "rotation_euler", "hide_render", f=i)   # a wide lens balloons anything closer

# --- rain hangs, is swept into the ring, and falls again when the ring lets go ---
for b in range(620):
    a = rnd.uniform(0, 2 * math.pi); h = .35 + 4.4 * rnd.random() ** .8; z = rnd.uniform(0, 3.4); s = rnd.uniform(.005, .0105); pull = h < 2.0
    if not pull and min((Vector((h * math.cos(a), h * math.sin(a))) - c.xy).length for c in cams[::9]) < .4: continue
    o = add(f"Rain{b}", dm, "mid"); last = None; t0 = rnd.uniform(200, 236)
    for i in range(1, n + 1, 2):
        zz = (z - 5.2 * scene(i)) % 3.4; v = ramp(i, [(1, 1), (64, .15), (200, .15), (225, .5), (270, 0), (318, 0), (332, 1)]); w = sm((i - t0) / 30) if pull and i < 322 else 0.; hh = h + (1.16 - h) * w; aa = a + 1.5 * w; zp = zz + (1.06 - zz) * w; k = 1 - sm((w - .85) / .15)
        if i >= 322 and pull: k = sm((i - 322) / 6)
        if last is not None and zz > last + .4: k = 0; keyf(o, "scale", f=i - 1) if o.scale.x == 0 else (setattr(o, "scale", (0, 0, 0)), keyf(o, "scale", f=i - 1))
        # beads when time is slow, threads when it runs: never bullet-shaped
        o.scale = (s * (1 - .72 * v) * k, s * (1 - .72 * v) * k, s * (1 + 4.5 * v) * k); o.location = (hh * math.cos(aa), hh * math.sin(aa), zp); keyf(o, "scale", "location", f=i); last = zz
for b in range(170):   # the ring breaking up
    a = rnd.uniform(0, 2 * math.pi); r0 = 1.16 - dent(a, 322) + rnd.uniform(-.05, .05); z = 1.06 + rnd.uniform(-.07, .07); s = rnd.uniform(.008, .022); rel = rnd.uniform(322, 330); out = rnd.uniform(.2, 1.9); o = add(f"Break{b}", dm, "hero")
    for i in (1, 320): o.scale = (0, 0, 0); o.location = (r0 * math.cos(a), r0 * math.sin(a), z); keyf(o, "scale", "location", f=i)
    for i in range(322, n + 1):
        t = max(0., (i - rel) / 24); zz = fall(z, t); k = 0 if zz <= .02 else sm((i - 321) / 5); h = r0 + out * t; o.scale = (s * k,) * 3; o.location = (h * math.cos(a), h * math.sin(a), zz); keyf(o, "scale", "location", f=i)
for ac in bpy.data.actions:
    for fc in ac.fcurves:
        for kp in fc.keyframe_points: kp.interpolation = "CONSTANT" if fc.data_path == "hide_render" else "LINEAR"
