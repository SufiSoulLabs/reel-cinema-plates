# a tall vase broken by one hit and frozen mid-air while the camera travels round it
import bpy, math, numpy as np
from mathutils import Vector
from scripts.shot_kit import SceneClock, travel
from scripts.shatter import shatter
N=NUM_FRAMES; tag=RCP_BLENDER["tag_clay_role"]; clock=SceneClock([(1,1),(N*.3,1),(N*.42,.03),(N*.8,.03),(N,1)],num_frames=N)
bpy.ops.mesh.primitive_plane_add(size=60); tag(bpy.context.object,"bg")
bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,.4)); bpy.context.object.scale=(1.1,1.1,.8); tag(bpy.context.object,"mid")
prof=[(.0,.0),(.28,.0),(.34,.05),(.52,.5),(.5,.85),(.3,1.15),(.17,1.35),(.17,1.55),(.27,1.7),(.23,1.7),(.13,1.55),(.13,1.35),(.25,1.12),(.44,.83),(.46,.5),(.3,.1),(.0,.07)]
S=48; v=[]; f=[]; rows=[]
for r,z in prof:
    if r==0: rows.append([len(v)]*S); v.append((0,0,z+.8))
    else: rows.append(list(range(len(v),len(v)+S))); v+=[(r*math.cos(2*math.pi*k/S),r*math.sin(2*math.pi*k/S),z+.8) for k in range(S)]
for a,b in zip(rows,rows[1:]):
    for k in range(S): q=[]; [q.append(x) for x in (a[k],a[(k+1)%S],b[(k+1)%S],b[k]) if x not in q]; f.append(q)
me=bpy.data.meshes.new("Vase"); me.from_pydata(v,[],f); o=bpy.data.objects.new("Vase",me); bpy.context.scene.collection.objects.link(o); tag(o,"hero"); bpy.context.view_layer.update()
hit=int(N*.27); P=shatter(o,clock,N,hit_frame=hit,impact=(.5,0,1.55),count=140,speed=3.4,direction=(-1.1,0,.25),floor=.03)
for p in P: tag(p,"hero")
print("pieces",len(P))
cam=bpy.data.objects.new("C",bpy.data.cameras.new("C")); bpy.context.scene.collection.objects.link(cam); bpy.context.scene.camera=cam; cam.data.lens=30
for i in range(1,N+1):
    a=math.radians(-120+230*travel(i,1,N-1,14,14)); cam.location=(3.9*math.cos(a)-.3,3.9*math.sin(a),1.5); cam.rotation_euler=(Vector((-.25,0,1.65))-cam.location).to_track_quat("-Z","Y").to_euler("XYZ",cam.rotation_euler); cam.keyframe_insert("location",frame=i); cam.keyframe_insert("rotation_euler",frame=i)
