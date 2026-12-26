"""Four unlike hero subjects as grey layouts, one still each. Pick one with SHOT=product, creature, vehicle or place."""
import bpy, math, os, random
from mathutils import Vector, noise
import scripts.stage_kit as stage
tag=stage.tag=RCP_BLENDER["tag_clay_role"]; SHOT=os.environ["SHOT"]; R=random.Random(4)
def obj(role,smooth=True):
    o=bpy.context.object
    if smooth and o.type=="MESH":
        for p in o.data.polygons: p.use_smooth=True
    tag(o,role); return o
def mesh(name,v,f,role):
    me=bpy.data.meshes.new(name); me.from_pydata(v,[],f)
    for p in me.polygons: p.use_smooth=True
    o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o); tag(o,role); return o
def loft(name,rings,role):   # closed tube through rings of equal length
    n=len(rings[0]); v=[tuple(p) for r in rings for p in r]
    f=[[i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j] for i in range(len(rings)-1) for j in range(n)]
    return mesh(name,v,f+[list(range(n))[::-1],[(len(rings)-1)*n+j for j in range(n)]],role)
def ground(fn,size,n,role="bg",cy=0):
    v=[(size*(i/n-.5),cy+size*(j/n-.5),0) for j in range(n+1) for i in range(n+1)]; v=[(x,y,fn(x,y)) for x,y,_ in v]
    return mesh("ground",v,[[j*(n+1)+i,j*(n+1)+i+1,(j+1)*(n+1)+i+1,(j+1)*(n+1)+i] for j in range(n) for i in range(n)],role)
def ell(x,y,z,a,b,n=20): return [(x+a*math.cos(t),y,z+b*math.sin(t)) for t in [2*math.pi*k/n for k in range(n)]]
cam=bpy.data.objects.new("Cam",bpy.data.cameras.new("Cam")); bpy.context.scene.collection.objects.link(cam); bpy.context.scene.camera=cam
def shoot(at,to,lens): cam.location=at; cam.data.lens=lens; cam.rotation_euler=(Vector(to)-Vector(at)).to_track_quat("-Z","Y").to_euler()
if SHOT=="product":      # a chronograph coming apart in the air
    bpy.ops.mesh.primitive_plane_add(size=60,location=(0,0,-2.6)); obj("bg")
    ax=Vector((.42,-.38,.82)).normalized(); q=ax.to_track_quat("Z","X")
    def put(d,off=(0,0)): return q@Vector((off[0],off[1],d))
    def cyl(r,h,d,role,off=(0,0),n=64): bpy.ops.mesh.primitive_cylinder_add(vertices=n,radius=r,depth=h,location=put(d,off)); bpy.context.object.rotation_euler=q.to_euler(); m=bpy.context.object.modifiers.new("b","BEVEL"); m.width=min(.025,h*.3); m.segments=3; return obj(role,False)
    def ring(R1,r,d,role): bpy.ops.mesh.primitive_torus_add(major_radius=R1,minor_radius=r,major_segments=96,minor_segments=20,location=put(d)); bpy.context.object.rotation_euler=q.to_euler(); return obj(role)
    def gear(r,d,off,teeth,role="hero"):
        cyl(r,.05,d,role,off,40); cyl(r*.3,.12,d,"mid",off,24)
        for k in range(teeth):
            a=2*math.pi*k/teeth; bpy.ops.mesh.primitive_cube_add(size=1,location=put(d,(off[0]+r*1.05*math.cos(a),off[1]+r*1.05*math.sin(a)))); o=bpy.context.object; o.scale=(r*.16,r*.1,.05); o.rotation_euler=(q@Vector((0,0,1)).rotation_difference(Vector((0,0,1)))@__import__("mathutils").Quaternion((0,0,1),a)).to_euler(); obj(role,False)
    cyl(1.0,.16,-2.0,"hero"); ring(1.0,.09,-1.6,"hero")
    gear(.42,-.75,(-.3,.2),28); gear(.3,-.6,(.38,.3),22); gear(.24,-.8,(.2,-.42),18); gear(.16,-.5,(-.42,-.4),14)
    cyl(.95,.04,.35,"mid")
    for k in range(12): a=math.pi*k/6; cyl(.035,.09,.4,"hero",(.78*math.cos(a),.78*math.sin(a)),12)
    for a,l,w in ((.6,.62,.03),(2.4,.42,.045),(4.4,.7,.012)):
        bpy.ops.mesh.primitive_cube_add(size=1,location=put(.85,(l/2*math.cos(a),l/2*math.sin(a)))); o=bpy.context.object; o.scale=(l,w*1.6,.02); o.rotation_euler=(q@__import__("mathutils").Quaternion((0,0,1),a)).to_euler(); obj("hero",False)
    ring(1.05,.1,1.5,"hero")
    for k in range(26):
        s=R.uniform(.02,.045); bpy.ops.mesh.primitive_uv_sphere_add(radius=s,location=put(R.uniform(-1.3,1.2),(R.uniform(-1.6,1.6),R.uniform(-1.6,1.6)))); obj("mid")
    shoot((6.4,-1.9,2.6),(.02,-.05,.0),42)
elif SHOT=="creature":   # a whale swimming through the sky between towers
    ground(lambda x,y:0,400,2)
    for k in range(70):
        s=1 if k%2 else -1; h=R.uniform(16,46); y=-10+k*3.0; x=s*R.uniform(15,30)
        bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,h/2)); bpy.context.object.scale=(R.uniform(5,9),R.uniform(4,8),h); obj("mid" if k<16 else "bg",False)
    # A humpback's build: long and lean, flat head, low hump two thirds back, thin tail stock, flippers a third of the body.
    prof=[(-15,.12,.3),(-14,.22,.6),(-11.5,.45,.95),(-8,1.05,1.4),(-4,1.9,2.0),(0,2.55,2.5),(4,2.75,2.5),(7,2.5,2.1),(10,1.95,1.45),(12.5,1.25,.85),(14,.6,.4),(14.5,.15,.12)]
    P=lambda t:(.5+t*.42+1.2*math.sin(t*.14),15-t*.82,20.5+t*.12+2.2*math.sin(t*.12+.5))     # nose toward the lens
    fine=[]
    for i in range(len(prof)-1):
        for u in (0,.25,.5,.75): fine.append([prof[i][k]*(1-u)+prof[i+1][k]*u for k in range(3)])
    fine.append(prof[-1]); loft("whale",[ell(*P(t),a,b,40) for t,a,b in fine],"hero")
    def fin(root,tip,w,back):
        r,t=Vector(root),Vector(tip); rows=[]
        for i in range(17):
            u=i/16; c=r.lerp(t,u)+Vector((0,back*u*u,.9*math.sin(u*math.pi))); ww=w*(1-u*.72)*(1 if u<1 else .15)*(1+.07*math.sin(u*40)); h=.24*(1-u)+.03
            rows.append([(c.x,c.y-ww,c.z),(c.x,c.y,c.z+h),(c.x,c.y+ww,c.z),(c.x,c.y,c.z-h)])
        loft("fin",rows,"hero")
    x,y,z=P(6)
    fin((x+2.0,y,z-1.1),(x+10.5,y+3,z-4.8),1.15,3); fin((x-2.0,y,z-1.1),(x-10,y+4,z-1.6),1.15,3)
    x,y,z=P(-14.6); fin((x,y,z),(x+5.4,y+1.2,z+1.0),1.3,2.2); fin((x,y,z),(x-5.4,y+1.2,z+1.0),1.3,2.2)
    x,y,z=P(-5); fin((x,y,z+1.5),(x,y+1.2,z+3.0),1.2,.6)
    shoot((-3.5,-20,1.7),(1.2,12,17),19)
elif SHOT=="vehicle":    # a rally buggy in mid-air off a dune
    dune=lambda x,y: 3.2*math.exp(-((y-7)/5)**2)*(1 if y<7 else max(0,1-(y-7)/2.4)) + 1.1*noise.noise(Vector((x*.07,y*.07,0)))*2 + .05*math.sin(5*y+2*noise.noise(Vector((x*.3,y*.1,3)))) + (7*max(0,(y-30)/30) *(1+noise.noise(Vector((x*.03,y*.03,9)))) if y>30 else 0)
    ground(lambda x,y:dune(x,-y+8),120,240)
    piv=bpy.data.objects.new("P",None); bpy.context.scene.collection.objects.link(piv); piv.location=(0,-1.2,4.4); piv.rotation_euler=(math.radians(-13),math.radians(9),math.radians(14))
    def part(o): o.parent=piv
    prof=[(-2.1,.55,.18,.62),(-1.9,.85,.36,.7),(-1.0,.92,.42,.74),(-.2,.9,.42,.74),(.8,.9,.5,.8),(1.7,.82,.46,.8),(2.1,.6,.25,.74)]
    def box(y,a,b,z): return [(a*math.copysign(abs(math.cos(t))**.45,math.cos(t)),y,z+b*math.copysign(abs(math.sin(t))**.45,math.sin(t))) for t in [2*math.pi*k/28 for k in range(28)]]
    part(loft("body",[box(y,a,b,z) for y,a,b,z in prof],"hero")); part(loft("cab",[box(y,a,b,z) for y,a,b,z in ((-.95,.6,.06,1.12),(-.35,.68,.34,1.32),(.55,.68,.38,1.36),(1.15,.62,.12,1.2))],"mid"))
    for sx in (-1,1):
        for y in (-1.35,1.35):
            bpy.ops.mesh.primitive_torus_add(major_radius=.4,minor_radius=.19,location=(sx*1.08,y,.12),rotation=(0,math.pi/2,0)); part(obj("mid")); bpy.ops.mesh.primitive_cylinder_add(radius=.28,depth=.26,location=(sx*1.08,y,.12),rotation=(0,math.pi/2,0)); part(obj("hero"))
            bpy.ops.mesh.primitive_cylinder_add(radius=.05,depth=.9,location=(sx*.75,y,.35),rotation=(0,math.radians(60*sx),0)); part(obj("mid"))
        bpy.ops.mesh.primitive_uv_sphere_add(radius=.17,location=(sx*.5,-2.05,.72)); part(obj("mid"))
    def sand():              # two plumes off the back wheels: thick where they start, thin and wide where they end
        for k in range(7000):
            t=R.random()**1.6; w=.12+.9*t; side=R.choice((-1,1)); up=R.gauss(0,.12+.55*t)
            yield (side*(1.05+.5*t)+R.gauss(0,w*.5), .5+4.6*t+R.gauss(0,.25), 4.0-2.2*t+1.3*t*(1-t)+up), R.uniform(.006,.022)*(2.2 if R.random()<.04 else 1), (side*.2,1,.5-t), R.choice((1,1,1.3,2.5))
    stage.spray("Sand",sand(),"mid",tint=(.80,.62,.40))
    shoot((3.9,-8.2,1.5),(0,-.4,4.1),26)
else:                    # floating islands with falling water, no subject but the place
    ground(lambda x,y:-26+3*noise.noise(Vector((x*.03,y*.03,1))),500,60,cy=120)
    def island(c,r,h):
        rows=[]
        for i in range(15):
            u=i/14; rr=r*(1-u)**.75*(1+.12*math.sin(9*u))+.04
            rows.append([(c[0]+rr*(1+.34*noise.noise(Vector((2*math.cos(t),2*math.sin(t),u*3+c[0]))))*math.cos(t),c[1]+rr*(1+.34*noise.noise(Vector((2*math.cos(t),2*math.sin(t),u*3+c[0]))))*math.sin(t),c[2]-h*u) for t in [2*math.pi*k/40 for k in range(40)]])
        top=[(c[0]+(x-c[0])*.6,c[1]+(y-c[1])*.6,c[2]+.12*r) for x,y,_ in rows[0]]
        loft("island",[top]+rows,"hero" if c[1]<30 else "mid")
        for k in range(int(5+r*2.2)):
            a,d=R.uniform(0,6.3),R.uniform(.1,.62)*r; hh=R.uniform(.1,.2)*r
            bpy.ops.mesh.primitive_cone_add(vertices=9,radius1=hh*.42,radius2=0,depth=hh*1.6,location=(c[0]+d*math.cos(a),c[1]+d*math.sin(a),c[2]+.1*r+hh*.7)); obj("mid")
        for a in (-1.9,-1.1) if r>4 else (-1.5,):
            x,y=c[0]+r*.93*math.cos(a),c[1]+r*.93*math.sin(a); w=.035*r
            loft("fall",[[(x+w*(1-u*.7)*math.cos(t),y-.3*math.sqrt(6*u)+.12*r*.3*math.sin(t),c[2]+.06*r-u*h*1.7) for t in [2*math.pi*k/12 for k in range(12)]] for u in [q/10 for q in range(11)]],"mid")
    island((2.5,20,3),7,9); island((-11,34,12),6,8); island((13,46,17),7,10); island((-6,62,-3),8,11); island((9,14,-6),2.6,4); island((-6.5,13,-3.5),2.2,3.5); island((-20,80,22),10,13); island((24,85,5),11,14)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=9,location=(-8,170,44)); obj("bg")
    shoot((-1,-9,8.5),(.5,30,4.5),24)
