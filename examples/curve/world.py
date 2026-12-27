import bpy, bmesh, math, random
from mathutils import Vector, Quaternion, Matrix
R = RCP_BLENDER; n = NUM_FRAMES; sc = bpy.context.scene; beauty = RENDER_CONFIG["mode"] == "beauty"; rnd = random.Random(5)
sm = lambda x: (lambda u: u * u * u * (u * (6 * u - 15) + 10))(min(1, max(0, x)))
def tag(objs, role):
    for o in objs: R["tag_clay_role"](o, role)
def link(name, data, role):
    o = bpy.data.objects.new(name, data); sc.collection.objects.link(o); tag([o], role); return o
def prop(slug, h, loc, rot=0, role="mid"):
    o = R["fetch_polyhaven_cc0"](slug, location=loc, target_height=h, rotation_deg=(0, 0, rot)); assert o, slug; tag(o, role); return o
def mat(name, col, rough, **k):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    for a, v in k.items(): b.inputs[a.replace("_", " ")].default_value = v
    return m
def lathe(name, prof, N=48, mod=None):
    b = bmesh.new(); rows = [[b.verts.new((x, *(q * (mod(i, x, 2 * math.pi * a / N) if mod else 1) * c for c in (math.cos(2 * math.pi * a / N), math.sin(2 * math.pi * a / N))))) for a in range(N)] for i, (q, x) in enumerate(prof)]
    for A, B in zip(rows, rows[1:]):
        for a in range(N): b.faces.new((A[a], A[(a + 1) % N], B[(a + 1) % N], B[a]))
    b.faces.new(rows[0][::-1]); b.faces.new(rows[-1]); bmesh.ops.recalc_face_normals(b, faces=b.faces); me = bpy.data.meshes.new(name); b.to_mesh(me); b.free()
    for p in me.polygons: p.use_smooth = len(p.vertices) == 4
    return me

# --- a flooded marble hall: bust on a plinth, a ring of columns, three chandeliers ---
HZ = 1.42; marble = mat("Marble", (.03, .26, .24), .12, Coat_Weight=.6)
_t = marble.node_tree; _c = _t.nodes.new("ShaderNodeTexCoord"); _n = _t.nodes.new("ShaderNodeTexNoise"); _n.inputs["Scale"].default_value = 2.6; _n.inputs["Detail"].default_value = 9; _n.inputs["Distortion"].default_value = 1.6
_r = _t.nodes.new("ShaderNodeValToRGB"); _e = _r.color_ramp.elements; _e[0].position = .30; _e[0].color = (.008, .10, .11, 1); _e[1].position = .72; _e[1].color = (.16, .52, .44, 1)
for _p, _k in ((.485, (.03, .27, .25, 1)), (.50, (.95, .55, .16, 1)), (.515, (.04, .30, .27, 1))): _x = _e.new(_p); _x.color = _k
_t.links.new(_c.outputs["Object"], _n.inputs["Vector"]); _t.links.new(_n.outputs[0], _r.inputs[0]); _t.links.new(_r.outputs[0], _t.nodes["Principled BSDF"].inputs["Base Color"]); dark = mat("PlinthStone", (.20, .018, .03), .12, Coat_Weight=.8)
bust = prop("marble_bust_01", .62, (0, 0, 1.10), 0, "hero")
pl = lathe("Plinth", [(.30, 0), (.30, .10), (.25, .13), (.22, .17), (.21, .95), (.24, .99), (.28, 1.03), (.28, 1.10)], 64); pl.materials.append(dark); o = link("Plinth", pl, "mid"); o.rotation_euler = (0, -math.pi / 2, 0)
cm = lathe("Column", [(.46, 0), (.46, .18), (.40, .26), (.34, .34), (.34, 6.2), (.42, 6.4), (.50, 6.6), (.50, 7.0)], 72, lambda i, x, a: 1 + (.045 * (abs(math.cos(9 * a)) - .6) if 3 <= i <= 4 else 0)); cm.materials.append(marble)
for i in range(14):
    a = 2 * math.pi * (i + .5) / 14; o = link(f"Col{i}", cm, "bg"); o.location = (6.4 * math.cos(a), 6.4 * math.sin(a), 0); o.rotation_euler = (0, -math.pi / 2, 0)
for s, x, y, z in (("Chandelier_01", -2.9, 3.0, 2.7), ("Chandelier_01", 3.4, 2.4, 3.0), ("Chandelier_01", .8, -3.9, 2.9), ("Chandelier_01", -4.2, -1.4, 2.3), ("Chandelier_01", 4.3, -1.6, 2.4), ("Chandelier_01", .3, 4.4, 2.1)):
    prop(s, 1.1, (x, y, z), rnd.uniform(0, 90), "bg")
    if beauty:
        l = bpy.data.lights.new("Ch", "POINT"); l.color = (1, .62, .30); l.energy = 90; l.shadow_soft_size = .22; lo = bpy.data.objects.new("Ch", l); lo.location = (x, y, z + .45); sc.collection.objects.link(lo)
rb = lathe("RingBeam", [(6.0, 7.0), (6.9, 7.0), (7.0, 7.25), (7.0, 7.7), (6.0, 7.7), (6.0, 7.0)], 96); rb.materials.append(marble); o = link("RingBeam", rb, "bg"); o.rotation_euler = (0, -math.pi / 2, 0)
bpy.ops.mesh.primitive_plane_add(size=160, location=(0, 0, 0)); fl = bpy.context.object; tag([fl], "mid"); wm = mat("Flood", (.006, .035, .05), .03); fl.data.materials.append(wm)
nt = wm.node_tree; tc = nt.nodes.new("ShaderNodeTexCoord"); no = nt.nodes.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 90; bu = nt.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = .10; bu.inputs["Distance"].default_value = .02
nt.links.new(tc.outputs["Object"], no.inputs["Vector"]); nt.links.new(no.outputs["Fac"], bu.inputs["Height"]); nt.links.new(bu.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])

# --- clock (360-frame loop, 15 s): the bullet curves in, meets the other at HIT, time all but stops, then runs back ---
P = 360; HIT = 124; REV = 250
def trap(g, n_, a, b):   # 0..1 over n_ frames at an even speed, easing in over a frames and out over b
    g = min(n_, max(0.0, g)); v = 1 / (n_ - (a + b) / 2)
    if g < a: return v * g * g / (2 * a)
    if g > n_ - b: return 1 - v * (n_ - g) ** 2 / (2 * b)
    return v * (g - a / 2)

def way(f):   # 0..1 flight progress; 1 = contact
    g = (f - 1) % P
    if g <= HIT: return trap(g, HIT, 30, 44)
    if g < REV: return 1.0
    return 1 - trap(g - REV, P - REV, 34, 30)
def after(f):  # seconds of real time since contact
    g = (f - 1) % P
    if g <= HIT or g >= REV + 6: return 0.0
    u = (g - HIT) / (REV + 6 - HIT); top = .062
    return top * (1 - (1 - min(1, u / .72)) ** 1.8) if u < .72 else top * (1 - sm((u - .72) / .28))
A0, A1 = math.radians(186), math.radians(300)   # bends round the bust (face towards -Y), then swings wide
S = 2.3
def arc(u): a = A0 + (A1 - A0) * u; r = .60 + .62 * sm((u - .38) / .62) + .06 * sm(1 - u / .35); return Vector((r * math.cos(a), r * math.sin(a), HZ + .05 * math.sin(math.pi * u)))
def tang(u): return (arc(u + .004) - arc(u - .004)).normalized()
AX = tang(1.0); HP = arc(1.0) + AX * .100 * S   # contact axis and point
# --- engraved bullets, noses mushroom into petals on contact ---
prof = [(.0008, .100), (.006, .0965), (.0115, .089), (.0165, .079), (.0205, .067), (.0235, .053), (.0258, .038), (.0275, .021), (.0285, .004), (.029, -.012), (.029, -.030), (.029, -.048), (.0262, -.051), (.0262, -.058), (.029, -.061), (.029, -.085), (.026, -.094), (.020, -.096)]
fine = [prof[0]]
for (q0, x0), (q1, x1) in zip(prof, prof[1:]):
    m = 3 if abs(x1 - x0) > .008 else 1
    for j in range(1, m + 1): fine.append((q0 + (q1 - q0) * j / m, x0 + (x1 - x0) * j / m))
groove = lambda i, x, a: 1 - (.045 if -.047 < x < .002 and math.cos(6 * a + 55 * x) > .45 else 0)
def bullet(name, col, engr):
    me = lathe(name, fine, 96, groove); o = link(name, me, "hero"); m = mat(name, col, .20, Metallic=1.0); me.materials.append(m); t = m.node_tree
    N_ = t.nodes.new; tx = N_("ShaderNodeTexCoord"); se = N_("ShaderNodeSeparateXYZ"); t.links.new(tx.outputs["Object"], se.inputs[0])
    def M_(op, a, b=None):
        q = N_("ShaderNodeMath"); q.operation = op
        for ii, vv in enumerate((a, b)):
            if vv is None: continue
            if isinstance(vv, (int, float)): q.inputs[ii].default_value = vv
            else: t.links.new(vv, q.inputs[ii])
        return q.outputs[0]
    X_ = se.outputs[0]; TH = M_("ARCTAN2", se.outputs[2], se.outputs[1]); wv = M_("MULTIPLY", M_("SINE", M_("MULTIPLY", X_, engr)), .55)
    g1 = M_("ABSOLUTE", M_("SINE", M_("MULTIPLY", M_("ADD", TH, wv), 6))); g2 = M_("ABSOLUTE", M_("SINE", M_("MULTIPLY", M_("SUBTRACT", TH, wv), 6)))
    g3 = M_("ABSOLUTE", M_("SINE", M_("MULTIPLY", X_, engr * 1.0))); h = M_("MINIMUM", M_("SMOOTH_MIN", g1, g2), M_("ADD", g3, .06)); h = M_("MINIMUM", M_("MULTIPLY", h, 4.5), 1.0)
    on = M_("MULTIPLY", M_("GREATER_THAN", X_, .006), M_("LESS_THAN", X_, .072)); h = M_("MAXIMUM", h, M_("SUBTRACT", 1.0, on))
    b = N_("ShaderNodeBump"); b.inputs["Strength"].default_value = .85; b.inputs["Distance"].default_value = .003; t.links.new(h, b.inputs["Height"]); t.links.new(b.outputs[0], t.nodes["Principled BSDF"].inputs["Normal"])
    dk = N_("ShaderNodeMix"); dk.data_type = "RGBA"; dk.inputs[6].default_value = (col[0] * .10, col[1] * .07, col[2] * .06, 1); dk.inputs[7].default_value = (*col, 1); t.links.new(h, dk.inputs[0]); t.links.new(dk.outputs[2], t.nodes["Principled BSDF"].inputs["Base Color"])
    o.scale = (S,) * 3; o.rotation_mode = "QUATERNION"; o.shape_key_add(name="Basis"); k = o.shape_key_add(name="Mush")
    for i, vv in enumerate(me.vertices):
        x, y, z = vv.co; th = math.atan2(z, y); r = math.hypot(y, z); w = max(0, min(1, (x + .035) / .135))   # nose folds back into eight petals
        if w > 0:
            pet = .72 + .28 * math.cos(8 * th); rr = r * (1 - w) + (.030 + .058 * w ** .8 * pet) * w ** .35 * (1 if i >= 96 else .25); xx = -.035 + .030 * math.sin(math.pi * min(1, w * .8)) - .010 * w * pet
            k.data[i].co = (xx, rr * math.cos(th), rr * math.sin(th))
    return o, k
b1, k1 = bullet("BulletBrass", (.90, .56, .18), 285); b2, k2 = bullet("BulletSteel", (.80, .84, .92), 285)
def key(o, *ps, f):
    for p in ps: o.keyframe_insert(p, frame=f)
pos1 = []
for f in range(1, n + 1):
    u = way(f); t = after(f); mu = min(1, t / .030) ** .7; shrink = .118 * S * mu * .92
    p = arc(u); d = tang(u); k1.value = mu; k1.keyframe_insert("value", frame=f); k2.value = mu; k2.keyframe_insert("value", frame=f)
    b1.location = p + AX * shrink; b1.rotation_quaternion = d.to_track_quat("X", "Z") @ Quaternion((1, 0, 0), 26 * u + 5 * t); pos1.append(p.copy())
    v = (1 - u) * 3.6; b2.location = HP + AX * (.100 * S - shrink + v) + Vector((0, 0, 0)) + Vector((math.cos(A1), math.sin(A1), 0)) * (-.22 * v * v * .3); b2.rotation_quaternion = (-AX).to_track_quat("X", "Z") @ Quaternion((1, 0, 0), 22 * u + 5 * t)
    for o in (b1, b2): key(o, "location", "rotation_quaternion", f=f)
# --- hanging rain, parted by the bullet and by the shock of the strike ---
water = mat("Rain", (1, 1, 1), .0, Transmission_Weight=1.0, IOR=1.33); bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=(0, 0, -9)); dm = bpy.context.object.data; dm.materials.append(water); bpy.context.object.hide_render = True
for p in dm.polygons: p.use_smooth = True
def cam_at(u): h_ = tang(u); b = math.atan2(-h_.x, h_.y) + 1.0 - .42 * (1 - sm(u / .55)); return arc(u) + Vector((math.cos(b), math.sin(b), 0)) * .92
lens = [cam_at(i / 40) for i in range(41)]; clear = lambda c, r=.62: min((c - q).length for q in lens) > r   # nothing drifts past close to the lens
drops = []; path = [arc(i / 60) for i in range(61)]
while len(drops) < 460:   # dense sleeve of rain along the line of flight
    c = arc(rnd.random()) + Vector([rnd.gauss(0, .13) for _ in range(3)])
    if c.xy.length > .34 and clear(c, .55): drops.append((c, .0035 + .0075 * rnd.random() ** 2.2))
while len(drops) < 900:
    a = rnd.uniform(0, 2 * math.pi); q = 3.3 * math.sqrt(rnd.random()); c = Vector((q * math.cos(a), q * math.sin(a), rnd.uniform(.25, 2.7)))
    if (c.xy.length < .34 and c.z < 1.85) or not clear(c, .75) or (c - HP).length < .2: continue
    drops.append((c, .0045 + .010 * rnd.random() ** 2.2))
for i, (c, r) in enumerate(drops):
    o = link(f"rain{i}", dm, "hero"); j = min(range(61), key=lambda j: (path[j] - c).length); near = path[j]; dv = c - near; dist = dv.length; uj = j / 60
    hd = c - HP; hl = hd.length; ph = rnd.uniform(0, 6)
    for f in range(1, n + 1):
        u = way(f); t = after(f); fall = -.10 * u - 1.1 * t; q = c + Vector((0, 0, fall))
        g_ = max(0, min(1, (u - uj) / .07)); g_ = g_ * g_ * (3 - 2 * g_); push = g_ * .125 * math.exp(-(dist / .15) ** 2); tw = g_ * 1.5 * math.exp(-(dist / .16) ** 2) * (1 + max(0, u - uj)); q = near + Quaternion(tang(uj), tw) @ (dv + (dv / max(dist, 1e-4)) * push) + Vector((0, 0, fall))
        sh = .30 * (1 - math.exp(-t * 45)) * math.exp(-(hl / .55) ** 2); q = q + (hd / max(hl, 1e-4)) * sh
        w = 1 + .10 * math.sin(7 * u + 60 * t + ph) + 1.2 * push; o.location = q; o.scale = (r / math.sqrt(w), r / math.sqrt(w), r * w * 1.15); key(o, "location", "scale", f=f)
# --- crown of molten metal: slivers thrown out flat, across the line of fire ---
hot = mat("Molten", (1, .45, .1), .3, Emission_Color=(1, .30, .012, 1), Emission_Strength=4.2); chip = mat("Chip", (.80, .52, .22), .22, Metallic=1.0)
sl = lathe("Sliver", [(.02, -1), (.55, -.45), (1, 0), (.6, .5), (.02, 1)], 6); sh = sl.copy(); sl.materials.append(hot); sh.materials.append(chip); e1 = AX.cross(Vector((0, 0, 1))).normalized(); e2 = Vector((0, 0, 1)); sparks = []
for i in range(380):
    th = rnd.uniform(0, 2 * math.pi); big = i < 46; d = (e1 * math.cos(th) + e2 * math.sin(th) + AX * rnd.gauss(0, .16)).normalized(); v = rnd.uniform(1.8, 7.5) * (.55 if big else 1); o = link(f"spark{i}", sh if big else sl, "hero"); o.rotation_mode = "QUATERNION"
    r = rnd.uniform(.007, .014) if big else rnd.uniform(.0010, .0026); ax = Vector([rnd.gauss(0, 1) for _ in range(3)]).normalized(); q0 = d.to_track_quat("X", "Z"); ln = r * (1.6 if big else rnd.uniform(6, 16)); sp = rnd.uniform(10, 40)
    for f in range(1, n + 1):
        t = after(f); g = min(1, t / .004); o.location = HP + d * (.05 * g + v * t * (1 - 3.2 * t)) + Vector((0, 0, -4.9 * t * t)); o.scale = (ln * g, r * g, r * g); o.rotation_quaternion = q0 @ (Quaternion(ax, sp * t) if big else Quaternion()); key(o, "location", "scale", "rotation_quaternion", f=f)
for a in bpy.data.actions:
    for fc in a.fcurves:
        for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
# --- light ---
if beauty:
    R["fetch_polyhaven_hdri_cc0"]("belfast_sunset_puresky", res="2k", strength=.17, rotation_z_deg=95)
    _w = sc.world.node_tree; _ev = next(x for x in _w.nodes if x.type == "TEX_ENVIRONMENT"); _hs = _w.nodes.new("ShaderNodeHueSaturation"); _hs.inputs["Saturation"].default_value = 1.75
    for _l in list(_ev.outputs[0].links): _to = _l.to_socket; _w.links.new(_hs.outputs[0], _to)
    _w.links.new(_ev.outputs[0], _hs.inputs["Color"])
    def area(name, loc, tgt, size, en, col):
        l = bpy.data.lights.new(name, "AREA"); l.size = size; l.energy = en; l.color = col; o = bpy.data.objects.new(name, l); o.location = loc; o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(o)
    area("CoolRim", (-1.5, 4.6, 4.0), (0, 0, 1.3), 1.6, 230, (.40, .70, 1)); area("CoolSide", (4.6, -1.0, 3.2), (0, 0, 1.3), 1.4, 120, (.38, .60, 1)); area("WarmKey", (-3.8, -3.2, 3.4), (0, 0, 1.4), 1.0, 120, (1, .74, .46))
    for i in range(7):
        a = 2 * math.pi * i / 7 + .2; l = bpy.data.lights.new("Up", "POINT"); l.color = (.10, .70, .85); l.energy = 70; l.shadow_soft_size = .3; lo = bpy.data.objects.new("Up", l); lo.visible_glossy = False; lo.location = (5.5 * math.cos(a), 5.5 * math.sin(a), .5); sc.collection.objects.link(lo)
    l = bpy.data.lights.new("Flash", "POINT"); l.color = (1, .50, .16); l.shadow_soft_size = .04; lo = bpy.data.objects.new("Flash", l); lo.location = HP; sc.collection.objects.link(lo)
    for f in range(1, n + 1): t = after(f); l.energy = 26 * min(1, t / .006) * math.exp(-t * 12); l.keyframe_insert("energy", frame=f)
# --- camera: rides outside the bullet, then one full turn around the strike, then rides back ---
c = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(c); sc.camera = c; c.data.lens = 34; c.data.dof.use_dof = beauty; c.data.dof.aperture_fstop = 2.4; pe = None
for f in range(1, n + 1):
    g = (f - 1) % P; u = way(f); turn = 2 * math.pi * trap(g - 84, 220, 50, 50); k = math.sin(math.pi * min(1, max(0, (g - 84) / 220))) ** 2
    tgt = pos1[f - 1] + tang(u) * (.03 * S * (1 - u) + .100 * S * sm((u - .86) / .14))
    h_ = tang(u); b = math.atan2(-h_.x, h_.y) + 1.0 - .42 * (1 - sm(u / .55)) - .70 * k + turn; rad = .92 - .06 * k; cp = tgt + Vector((math.cos(b), math.sin(b), 0)) * rad + Vector((0, 0, .05 + .20 * k))
    aim = tgt + Vector((0, 0, .06)); q = (aim - cp).to_track_quat("-Z", "Y"); pe = q.to_euler("XYZ", pe) if pe else q.to_euler("XYZ"); c.location = cp; c.rotation_euler = pe; c.data.dof.focus_distance = (tgt - cp).length
    key(c, "location", "rotation_euler", f=f); c.data.dof.keyframe_insert("focus_distance", frame=f)
print("CLEAR bust", min((Vector((c_.x, c_.y)).length) for c_ in [Vector(p) for p in pos1]), flush=True)
