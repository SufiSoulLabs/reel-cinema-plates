"""Real recorded moves, cut to the second that matters: python recordings.py WORK_FOLDER > writes fights.json and parkour.json beside this file.
From the Carnegie Mellon motion capture database (mocap.cs.cmu.edu), as repacked on the same skeleton as our universal-2.glb: huggingface.co/datasets/codepawl/cmu-mocap-glb
Parkour and flips (PARK) from the hhtools Parkour Mocap by YaojieShen (Roboparty), Apache-2.0: huggingface.co/datasets/codepawl/parkour-mocap-glb
The takes nobody repacked (names with parc:) come from the original: huggingface.co/datasets/YaojieShen/hhtools_parkour_mocap, also Apache-2.0
Martial arts (names with osu:) from the Open Motion Project by ACCAD, The Ohio State University, CC BY 3.0: accad.osu.edu/research/motion-lab/mocap-system-and-data
Each cut is (recording, the frame of the hit at 60 a second, limb that hits). The hit lies on frame HIT of the cut, which is 24 a second, and points along x."""
import json,struct,sys,urllib.request,subprocess,os
import numpy as np
B="pelvis spine_01 spine_02 spine_03 neck_01 Head clavicle_l upperarm_l lowerarm_l hand_l clavicle_r upperarm_r lowerarm_r hand_r thigh_l calf_l foot_l ball_l thigh_r calf_r foot_r ball_r".split()
def load(path,out):
    b=open(path,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); bn=b[28+n:]
    def acc(i):
        a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; t={5126:'<f4',5123:'<u2',5125:'<u4',5122:'<i2',5121:'u1',5120:'i1'}[a['componentType']]
        w={'SCALAR':1,'VEC3':3,'VEC4':4,'MAT4':16,'VEC2':2}[a['type']]; o=v.get('byteOffset',0)+a.get('byteOffset',0)
        x=np.frombuffer(bn,t,a['count']*w,o).reshape(-1,w).astype(float)
        return x/{'<i2':32767,'i1':127}.get(t,1) if a.get('normalized') else x
    N=j['nodes']; par={c:i for i,x in enumerate(N) for c in x.get('children',[])}
    name={x.get('name'):i for i,x in enumerate(N)}
    A=j['animations'][0]; ch={(c['target']['node'],c['target']['path']):c['sampler'] for c in A['channels']}
    T=max(acc(s['input'])[-1,0] for s in A['samplers']); ts=np.arange(0,T,1/60.)
    def samp(i,p,d):
        k=ch.get((i,p))
        if k is None: return np.tile(d,(len(ts),1))
        s=A['samplers'][k]; t=acc(s['input'])[:,0]; v=acc(s['output']).copy()
        if p=='rotation':
            for q in range(1,len(v)):
                if v[q]@v[q-1]<0: v[q]*=-1
        r=np.stack([np.interp(ts,t,v[:,c]) for c in range(v.shape[1])],1)
        return r/np.linalg.norm(r,axis=1,keepdims=True) if p=='rotation' else r
    def mat(t,q,s):
        x,y,z,w=q.T; M=np.zeros((len(q),4,4)); M[:,3,3]=1
        R=np.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],1).reshape(-1,3,3)
        M[:,:3,:3]=R*s[:,None,:]; M[:,:3,3]=t; return M
    memo={}; rest={}
    def W(i,an):
        d=memo if an else rest
        if i in d: return d[i]
        x=N[i]; t,q,s=(np.array(x.get(k,e),float) for k,e in(('translation',[0,0,0]),('rotation',[0,0,0,1]),('scale',[1,1,1])))
        M=mat(samp(i,'translation',t),samp(i,'rotation',q),samp(i,'scale',s)) if an else mat(t[None],q[None],s[None])
        if i in par: M=W(par[i],an)@M
        d[i]=M; return M
    np.savez_compressed(out,m=np.stack([W(name[b],1) for b in B],1).astype('f4'),rest=np.stack([W(name[b],0)[0] for b in B]).astype('f4'))
    return len(ts)
PARC_TAKES={"143":"D0429_踢月转体__01_Sk00_143","141":"D0429_PKO015_组合跑_09_Sk00_141"}
PARC={"Hips":(-1,0,0,0),"Torso":(0,0,0,.236151),"Head":(1,0,0,.223894),"RightArm":(1,-.02405,-.18311,.2435),"RightForeArm":(3,0,-.274788,0),"RightHand":(4,0,-.258947,0),"LeftArm":(1,-.02405,.18311,.2435),"LeftForeArm":(6,0,.274788,0),"LeftHand":(7,0,.258947,0),"RightUpLeg":(0,0,-.084887,0),"RightLeg":(9,0,0,-.421546),"RightFoot":(10,0,0,-.40987),"LeftUpLeg":(0,0,.084887,0),"LeftLeg":(12,0,0,-.421546),"LeftFoot":(13,0,0,-.40987)}
def parc(path):
    """The original parkour set, for the takes nobody repacked (names with parc:). A pickle can carry code, so this reader builds plain numbers and refuses everything else"""
    import pickle
    class Safe(pickle.Unpickler):
        def find_class(self,m,n):
            if (m,n) in (("numpy._core.multiarray","_reconstruct"),("numpy.core.multiarray","_reconstruct"),("numpy","ndarray"),("numpy","dtype")): return getattr(np if m=="numpy" else np._core.multiarray,n)
            raise ValueError(f"refused {m}.{n}")
    import io; d=Safe(io.BytesIO(Safe(open(path,'rb')).load()["motion_data"])).load(); C=np.array([[0,1.,0],[0,0,1],[1,0,0]])      # x ahead, y left, z up -> z ahead, x left, y up
    t=np.arange(0,(len(d["root_pos"])-1)/d["fps"],1/30)*d["fps"]; i=t.astype(int); w=t-i; j=np.minimum(i+1,len(d["root_pos"])-1)
    def at(x,rot): b=x[j].copy(); k=w.reshape(-1,*[1]*(x.ndim-1)); b=np.where((x[i]*b).sum(-1,keepdims=True)<0,-b,b) if rot else b; r=x[i]*(1-k)+b*k; return r/np.linalg.norm(r,axis=-1,keepdims=True) if rot else r
    def turn(q): x,y,z,w=np.moveaxis(q,-1,0); return np.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],-1).reshape(*q.shape[:-1],3,3)
    def pose(p0,r0,J):
        G=[]; Q={}; P={}
        for k,(n,(par,*o)) in enumerate(PARC.items()):
            if par<0: R,p=r0,p0
            else: R0,q=G[par]; R=R0@J[:,k-1]; p=q+R0@np.array(o)
            G.append((R,p)); Q[n]=C@R@C.T; P[n]=p@C.T
        mix=lambda a,b,f:(lambda u:u[0]@u[2])(np.linalg.svd(a*(1-f)+b*f))
        for n,f in (("ToSpine",.3),("Spine",.65),("Spine1",1)): Q[n]=mix(Q["Hips"],Q["Torso"],f); P[n]=P["Hips"]*(1-f*.6)+P["Head"]*f*.6
        P["Neck"]=P["Head"]; Q["Neck"]=mix(Q["Torso"],Q["Head"],.5); P["Head"]=P["Head"]+Q["Head"]@np.array([0,.09,.01])
        for s in ("Left","Right"): P[s+"Shoulder"]=P["Neck"]*.8+P[s+"Arm"]*.2; Q[s+"Shoulder"]=Q["Torso"]; P[s+"Hand_end"]=P[s+"Hand"]+Q[s+"Hand"]@np.array([.08 if s=="Left" else -.08,0,0]); P[s+"ToeBase"]=P[s+"Foot"]+Q[s+"Foot"]@np.array([0,-.04,.13])
        return P,Q
    e=np.tile(np.eye(3),(21,1,1)); return pose(at(d["root_pos"],0),turn(at(d["root_rot"],1)),turn(at(d["joint_rot"],1))),pose(np.zeros((21,3)),e,np.tile(np.eye(3),(21,14,1,1)))
def fit(d,name,zr,out):
    """A BVH take of the Ohio State fighter on our own skeleton. Trunk: turned from how he stands at ease. Limbs: the way they point, and round it the way the knee or elbow folds, taken from the picture where it is bent most"""
    ax={'X':(1,2),'Y':(2,0),'Z':(0,1)}; nz=lambda v:v/np.maximum(1e-9,np.linalg.norm(v,axis=-1,keepdims=True))
    def read(p):
        a,b=open(p,errors='ignore').read().split('MOTION'); N=[]; st=[]
        for l in a.splitlines():
            q=l.split()
            if not q: continue
            if q[0] in ('ROOT','JOINT','End'): N.append([q[1] if q[0]!='End' else N[st[-1]][0]+'_end',st[-1] if st else -1,None,[]]); cur=len(N)-1
            elif q[0]=='{': st.append(cur)
            elif q[0]=='}': st.pop()
            elif q[0]=='OFFSET': N[st[-1]][2]=np.array(q[1:4],float)
            elif q[0]=='CHANNELS': N[st[-1]][3]=q[2:]
        X=np.array([l.split() for l in b.split('\n') if len(l.split())>10],float); n=len(X); k=0; P={}; Q={}; G=[]
        for nm,par,o,ch in N:
            t=np.tile(o,(n,1)); r=np.tile(np.eye(3),(n,1,1)); t=t*0 if any('pos' in c for c in ch) else t
            for c in ch:
                v=X[:,k]; k+=1
                if 'pos' in c: t[:,'XYZ'.index(c[0])]=v; continue
                i,j=ax[c[0]]; M=np.tile(np.eye(3),(n,1,1)); v=np.radians(v); M[:,i,i]=M[:,j,j]=np.cos(v); M[:,j,i]=np.sin(v); M[:,i,j]=-np.sin(v); r=r@M
            if par>=0: R,T=G[par]; t=T+np.einsum('fij,fj->fi',R,t); r=R@r
            G.append((r,t)); P[nm]=t/100; Q[nm]=r
        return P,Q
    (P,Q),(SP,SQ)=parc(f'{d}/{name}.pkl') if os.path.exists(f'{d}/{name}.pkl') else (read(f'{d}/{name}.bvh'),read(f'{d}/{name.split("_")[0]}_A1_Stand.bvh')); I={b:i for i,b in enumerate(B)}; n=len(P['Hips'])
    h=(SP['LeftUpLeg']-SP['RightUpLeg'])[20]; f=np.cross(h,[0,1,0]); w=-np.arctan2(f[0],f[2]); Y=np.array([[np.cos(w),0,np.sin(w)],[0,1,0],[-np.sin(w),0,np.cos(w)]])
    m=np.zeros((n,len(B),4,4)); m[...,3,3]=1; RR=lambda b:(lambda u:u[0]@u[2])(np.linalg.svd(zr[I[b],:3,:3])); RP=lambda b:zr[I[b],:3,3]
    def frame(a,b): a=nz(a); b=nz(b-(a*b).sum(-1,keepdims=True)*a); return np.stack([a,b,np.cross(a,b)],-1)
    size=RP('pelvis')[1]/(SP['Hips'][20,1]-SP['LeftToeBase'][20,1]); low=min(P[k][:,1].min() for k in P)
    def put(b,D,p): m[:,I[b],:3,:3]=D@RR(b); m[:,I[b],:3,3]=(p-[0,low,0])*size
    for b,q in zip("pelvis spine_01 spine_02 spine_03 neck_01 Head clavicle_l clavicle_r".split(),"Hips ToSpine Spine Spine1 Neck Head LeftShoulder RightShoulder".split()): put(b,Q[q]@SQ[q][20].T@Y.T,P[q])
    for s,S in (('_l','Left'),('_r','Right')):
        for up,lo,end,tip,a,b,c in (('upperarm','lowerarm','hand',None,'Arm','ForeArm','Hand'),('thigh','calf','foot','ball','UpLeg','Leg','Foot')):
            u=nz(P[S+b]-P[S+a]); v=nz(P[S+c]-P[S+b]); fold=np.cross(u,v); k=int(np.argmax(np.linalg.norm(fold,axis=1))); ru=RP(lo+s)-RP(up+s); rv=RP(end+s)-RP(lo+s)
            rest_=np.array([1.,0,0]) if tip else np.cross(ru,[0,0,1.]); hu=Q[S+a]@Q[S+a][k].T@fold[k]; hv=Q[S+b]@Q[S+b][k].T@fold[k]
            put(up+s,frame(u,hu)@frame(ru,rest_).T,P[S+a]); put(lo+s,frame(v,hv)@frame(rv,rest_).T,P[S+b])
            if tip: D=frame(P[S+'ToeBase']-P[S+c],hv)@frame(RP('ball'+s)-RP('foot'+s),rest_).T; put('foot'+s,D,P[S+c]); put('ball'+s,D,P[S+'ToeBase'])
            else: put('hand'+s,frame(nz(P[S+'Hand_end']-P[S+c]),hv)@frame(rv,rest_).T,P[S+c])
    i=np.arange(0,n-1,.5); j=i.astype(int); w=(i-j)[:,None,None,None]; np.savez_compressed(out,m=(m[j]*(1-w)+m[j+1]*w).astype('f4'),rest=zr.astype('f4'))
CUTS={   # name: recording, frame of the hit, what hits, seconds of the recording before it that are squeezed into the wind-up
    "kick":("75_16-jump-kick",240,"foot_r",.20),
    "heel":("88_06-jump-and-spin-kick",78,"foot_l",.30),
    "scythe":("90_06-jump-kick",222,"foot_l",.20),
    "cross":("13_17-boxing",117,"hand_r",.20),
    "hook":("14_01-boxing",1459,"hand_l",.22),
    "upper":("15_13-boxing",3296,"hand_l",.25),
    "round":("135_07-mawashigeri",386,"foot_r",.24),                    # karate: the kick that comes round
    "side":("135_11-yokogeri",304,"foot_r",.24),                        # karate: the edge of the foot, straight out
    "block":("135_01-bassai",839,"hand_l",.16),                         # karate: the forearm that turns a blow away
    "straight":("144_20-punch-sequence",192,"hand_r",.18),              # one foot well before the other, all of him behind the fist
    "body":("144_20-punch-sequence",552,"hand_r",.22),                  # down on bent knees, and into the ribs
    "sweep":("90_07-jump-kick",371,"foot_l",.22),                       # the end of a high kick: the leg comes down and round, low, and takes a man's feet away
    "boot":("osu:Male2_G18_PushKickRight",53,"foot_r",.24),             # the sole of the foot, straight out: it does not hurt him, it sends him away
    "axe":("osu:Male2_G6_AxeKick",114,"foot_r",.26),                    # the heel goes up over the head and comes down
    "spun":("osu:Male2_G4_SpinningBackKick",75,"foot_l",.30),           # turns his back on him, and the heel is already there
    "wheel":("osu:Male2_G7_Capoeira",51,"foot_l",.36),                  # hands to the floor, the legs go over
    "arc":("osu:Male2_G9_RoundhouseRight",23,"foot_r",.26),              # the round kick at head height, the hip all the way over
    "low":("osu:Male2_G16_DoubleKick",64,"foot_r",.22),                 # two kicks on one leg: into the ribs, and without the foot coming down
    "high":("osu:Male2_G16_DoubleKick",82,"foot_r",.20),                # the head
    "crescent":("osu:Male2_G19_ReverseSpinCrescentLeft",90,"foot_l",.34),   # his back turned, and the leg comes round like a gate
    "lash":("osu:Male2_E12_BackfistRight",55,"hand_r",.22),             # the back of the fist
    "duck":("osu:Male2_E21_DuckLeft",68,"hand_l",.24),                  # under a blow, on bent knees
    "rise":("osu:Male2_E8_UppercutRight",38,"hand_r",.24),              # and up out of it, the legs first
    "whirl":("87_01-jump-with-kick-and-spin",254,"foot_r",.26),         # lying flat in the air, and the legs go round
}
WHOLE={  # not a blow but a stretch of time: recording, first frame, last frame, seconds it should take, 1 if it must join up with its own beginning
    "guard":("15_13-boxing",660,748,1.5,1),
    "felled":("90_18-rugpullfall",36,92,.80,0),                         # his feet are pulled away and he lands flat on his back. "getup" goes on from there
    "getup":("140_08-get-up-from-ground-laying-on-back",84,350,1.25,0),
}
PAIR={   # two people recorded together: whose move, the other one, first frame, last frame, seconds. Which way they stand to each other is taken out, so the game can turn them as far as it likes
    "swing":("21_10-360-degree-two-person-whip-2-subjects-subject-b","20_10-360-degree-two-person-whip-2-subjects-subject-a",137,241,1.0),     # has him by the wrist and swings him round
    "swung":("20_10-360-degree-two-person-whip-2-subjects-subject-a","21_10-360-degree-two-person-whip-2-subjects-subject-b",137,241,1.0),    # is swung, and at the end his feet leave the floor
}
PARK={   # getting over things and through the air, from people who do it for a living: recording, first frame, last frame, the frame that has to meet the world (a hand on the edge, a foot on the wall, hands on the floor), 1 to swap left and right
    # Written to parkour.json. The game carries him along, so only his turning is kept, and his going down where he rolls. "at" in the file is the second of that frame
    "kong":("box-vault-high-038",366,441,400,0),                        # both hands, legs through between the arms
    "hand":("box-vault-high-028",284,350,310,0),                        # one hand, legs past the side
    "legs":("box-vault-high-034",286,346,318,0),                        # legs first, a hand behind him
    "dive":("box-vault-high-042",330,428,373,0),                        # stretched out, down onto the hands, over the shoulder, up on his feet
    "dash":("trapezoid-vault-high-068",211,281,246,0),                  # feet first, sitting in the air, both hands behind him
    "cart":("88_07-cartwheel",14,104,44,0),                             # a cartwheel across the edge
    "over":("90_14-front-hand-flip",236,312,260,0),                      # a handspring: both hands on it, the legs go over the top
    "front":("front-flip-148",256,308,256,0),
    "turn":("side-flip-144",288,336,288,0),                             # a side flip: the shoulder goes first
    "back":("back-flip-146",243,292,243,0),
    "off":("incline-flip-044",352,408,361,0),                           # a foot against the wall, and backwards over
    "moon":("parc:143",262,328,278,0),                                  # a kick at the moon: one leg goes up and the body turns over after it
    "wing":("87_01-jump-with-kick-and-spin",226,290,226,0),              # a butterfly: he lies flat in the air and both legs sweep round after him
    "pass":("parc:141",250,318,279,0),                                  # one hand, side on, both legs past: the quickest way over
    "bound":("49_05-run-leap",24,60,26,0),                              # a running leap, one leg out in front
    "boundR":("49_05-run-leap",24,60,26,1),
}
HIT,LONG=3,20                                                     # frames at 24: the hit is on 3, the cut ends on 20
def cut(m,rest,at,limb,before):
    I={b:i for i,b in enumerate(B)}; t=[]
    for f in range(LONG+1):                                       # quick into it, two frames of holding, then out of it at the speed it was done
        s=-before*(1-f/HIT) if f<=HIT else (f-HIT)*.012 if f<=HIT+2 else .024+(f-HIT-2)/24
        t.append(min(max(at+s*60,0),len(m)-1))
    d=m[at,I[limb],:3,3]-m[at,I["pelvis"],:3,3]; yaw=np.arctan2(d[0],d[2])   # glTF: he faces +z at rest, so this is how far round the blow goes
    c,s_=np.cos(-yaw),np.sin(-yaw); Y=np.array([[c,0,s_],[0,1,0],[-s_,0,c]])
    def R(x): u,_,v=np.linalg.svd(x[...,:3,:3]); return u@v
    out={"turn":[],"up":[]}
    for q in t:
        a=int(q); w=q-a; n=min(a+1,len(m)-1); M=R(R(m[a])*(1-w)+R(m[n])*w); D=Y@M@np.swapaxes(R(rest),1,2)   # turned from rest, in the world
        out["turn"].append(np.round(D.reshape(len(B),9),4).tolist())
        y=m[a,0,1,3]*(1-w)+m[n,0,1,3]*w; out["up"].append(round(float(y-m[at,0,1,3]),4))
    return out
def whole(m,rest,a,z,secs,loop):
    I={b:i for i,b in enumerate(B)}; n=round(secs*24); R=lambda x:(lambda u:u[0]@u[2])(np.linalg.svd(x[...,:3,:3]))
    h=m[z,I["thigh_l"],:3,3]-m[z,I["thigh_r"],:3,3]; d=np.cross(h,[0,1,0]) if not loop else (m[a:z,I["hand_l"],:3,3]+m[a:z,I["hand_r"],:3,3]-2*m[a:z,0,:3,3]).mean(0)   # which way he faces: his hips, or for a guard his fists
    yaw=np.arctan2(d[0],d[2]); c,s=np.cos(-yaw),np.sin(-yaw); Y=np.array([[c,0,s],[0,1,0],[-s,0,c]]); out={"turn":[],"up":[]}
    def at(q): i=int(q); w=q-i; j=min(i+1,len(m)-1); return m[i]*(1-w)+m[j]*w
    for f in range(n+1):
        k=f/n; M=at(a+(z-a)*k)
        if loop: w=max(0,k-.6)/.4; w=w*w*(3-2*w); M=M*(1-w)+at(a+(z-a)*(k-1) if a+(z-a)*(k-1)>=0 else a)*w      # the end slides into what came just before the beginning
        out["turn"].append(np.round((Y@R(M)@np.swapaxes(R(rest),1,2)).reshape(len(B),9),4).tolist()); out["up"].append(round(float(M[0,1,3]-rest[0,1,3]),4))
    return out
def pair(m,rest,other,a,z,secs):
    R=lambda x:(lambda u:u[0]@u[2])(np.linalg.svd(x[...,:3,:3])); n=round(secs*24); out={"turn":[],"up":[]}
    for f in range(n+1):
        q=a+(z-a)*(f/n)**1.35; i=int(q); w=q-i; j=min(i+1,len(m)-1); M=m[i]*(1-w)+m[j]*w; O=other[i]*(1-w)+other[j]*w   # slow to start, fast at the end
        d=O[0,:3,3]-M[0,:3,3]; yaw=np.arctan2(d[0],d[2]); c,s=np.cos(-yaw),np.sin(-yaw); Y=np.array([[c,0,s],[0,1,0],[-s,0,c]])
        out["turn"].append(np.round((Y@R(M)@np.swapaxes(R(rest),1,2)).reshape(len(B),9),4).tolist()); out["up"].append(round(float(M[0,1,3]-rest[0,1,3]),4))
    return out
def park(m,rest,a,z,at,flip):
    I={b:i for i,b in enumerate(B)}; R=lambda x:(lambda u:u[0]@u[2])(np.linalg.svd(x[...,:3,:3])); n=round((z-a)/60*24); out={"turn":[],"up":[],"at":round((at-a)/60,3)}
    z=min(z,len(m)-1); d=m[a,0,:3,3]-m[max(0,a-24),0,:3,3]                                                       # the way he runs up is the way he faces
    if np.hypot(d[0],d[2])<.25: d=np.cross(m[a,I["thigh_l"],:3,3]-m[a,I["thigh_r"],:3,3],[0,1,0])                  # somebody who starts on the spot: his hips
    yaw=np.arctan2(d[0],d[2]); c,s=np.cos(-yaw),np.sin(-yaw); Y=np.array([[c,0,s],[0,1,0],[-s,0,c]]); side=[I[b[:-2]+("_r" if b.endswith("_l") else "_l")] if b[-2:] in ("_l","_r") else i for i,b in enumerate(B)]; F=np.diag([-1.,1,1])
    h=Y@np.cross(m[z,I["thigh_l"],:3,3]-m[z,I["thigh_r"],:3,3],[0,1,0]); over=np.arctan2(h[0],h[2])               # a flip may end facing somewhere else. He goes on the way he was going
    for f in range(n+1):
        q=a+(z-a)*f/n; i=int(q); w=q-i; j=min(i+1,len(m)-1); M=m[i]*(1-w)+m[j]*w; k=f/n; k=-over*k*k*(3-2*k); c,s=np.cos(k),np.sin(k); D=np.array([[c,0,s],[0,1,0],[-s,0,c]])@Y@R(M)@np.swapaxes(R(rest),1,2)
        if flip: D=F@D[side]@F
        out["turn"].append(np.round(D.reshape(len(B),9),4).tolist()); out["up"].append(round(float(M[0,1,3]-rest[0,1,3]),4))
    return out
if __name__=='__main__':
    here=os.path.dirname(os.path.abspath(__file__)); w=sys.argv[1]; made={"bones":B,"moves":{}}
    def got(c):
        o=f'{w}/{c.replace("osu:","").replace(":","")}.npz'
        if c.startswith('parc:') and not os.path.exists(o):
            from urllib.parse import quote; n=PARC_TAKES[c[5:]]; subprocess.run(['curl','-sSLf','-m','120','-o',f'{w}/parc{c[5:]}.pkl','https://huggingface.co/datasets/YaojieShen/hhtools_parkour_mocap/resolve/main/'+quote(f'{n}/{n}.pkl')],check=True); fit(w,'parc'+c[5:],got("13_17-boxing")["rest"],o)
        if c.startswith('osu:') and not os.path.exists(o):
            import zipfile; who=c[4:].split('_')[0]; g=f'{w}/{who}_bvh.zip'
            if not os.path.exists(g): subprocess.run(['curl','-sSLf','-m','120','-A','Mozilla/5.0','-o',g,f'https://accad.osu.edu/sites/accad.osu.edu/files/{who}_bvh.zip'],check=True)
            os.makedirs(f'{w}/{who}',exist_ok=True); Z=zipfile.ZipFile(g); [open(f'{w}/{who}/{os.path.basename(i)}','wb').write(Z.read(i)) for i in Z.namelist() if i.endswith('.bvh')]
            fit(f'{w}/{who}',c[4:],got("13_17-boxing")["rest"],o)
        if not os.path.exists(o):
            g=f'{w}/{c}.glb'; src=f'cmu-mocap-glb/resolve/main/engine/{c}/{c}.glb' if c[0].isdigit() else f'parkour-mocap-glb/resolve/main/motion/{c}/{c}_motion.glb'
            subprocess.run(['curl','-sSLf','-m','80','-o',g,f'https://huggingface.co/datasets/codepawl/{src}'],check=True); load(g,o); os.remove(g)
        return np.load(o)
    for name,(c,*how) in {**CUTS,**WHOLE,**PAIR}.items():
        z=got(c); made["rest"]=np.round(z["rest"][:,:3,3],4).tolist()
        if name in PAIR: how[0]=got(how[0])["m"]
        made["moves"][name]=(cut if name in CUTS else whole if name in WHOLE else pair)(z["m"],z["rest"],*how)
    json.dump(made,open(f'{here}/fights.json','w'),separators=(',',':'))
    runs={"bones":B,"moves":{}}
    for name,(c,*how) in PARK.items(): z=got(c); runs["rest"]=np.round(z["rest"][:,:3,3],4).tolist(); runs["moves"][name]=park(z["m"],z["rest"],*how)
    json.dump(runs,open(f'{here}/parkour.json','w'),separators=(',',':'))
