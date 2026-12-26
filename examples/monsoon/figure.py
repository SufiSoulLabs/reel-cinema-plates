# Posed human + long coat as per-frame vertex files (PC2). numpy only. Body: MakeHuman base mesh (CC0). Faces -y, z up, metres.
import json,gzip,sys,math,struct,numpy as np
import os; D=os.environ['MPFB_DATA'].rstrip('/')+'/'   # <clone of makehumancommunity/mpfb2>/src/mpfb/data
V=[];groups={};g=None
for l in open(D+'3dobjs/base.obj'):
    if l.startswith('v '): V.append([float(x) for x in l.split()[1:4]])
    elif l.startswith('g '): g=l[2:].strip()
    elif l.startswith('f '): groups.setdefault(g,[]).append([int(t.split('/')[0])-1 for t in l.split()[1:]])
V=np.array(V)
def tgt(n,w):
    for l in gzip.open(D+'targets/'+n+'.target.gz','rt'):
        p=l.split()
        if len(p)==4 and p[0].isdigit(): V[int(p[0])]+=w*np.array([float(x) for x in p[1:]])
from scripts.human_body import hero_shape
SHAPE=json.loads(os.environ['BODY_SHAPE']) if os.environ.get('BODY_SHAPE') else hero_shape(os.environ.get('HERO_SEX','female'))   # so other films can reuse this file
for n_,w_ in SHAPE.items(): tgt(n_,w_)
cube={}
for n,f in groups.items():
    if n.startswith('joint'): cube[n]=V[sorted({i for q in f for i in q})].mean(0)
rig=json.load(open(D+'rigs/standard/rig.game_engine.json')); W=json.load(open(D+'rigs/standard/weights.game_engine.json'))['weights']
conv=lambda p:np.stack([p[...,0],-p[...,2],p[...,1]],-1)*.1
V=conv(V); cube={k:conv(v) for k,v in cube.items()}
floor=min(V[i][2] for f in groups['body'] for i in f); V[:,2]-=floor
J={}
def jp(e):
    s=e.get('strategy'); 
    if s=='CUBE': q=cube[e['cube_name']]
    elif s=='MEAN': return V[e['vertex_indices']].mean(0)
    elif s=='VERTEX': return V[e['vertex_index']]
    else: q=conv(np.array(e['default_position']))
    return q-[0,0,floor]
H={b:jp(r['head']) for b,r in rig.items()}; T={b:jp(r['tail']) for b,r in rig.items()}; PAR={b:r['parent'] for b,r in rig.items()}
keep={'body':groups['body']+groups['helper-l-eye']+groups['helper-r-eye'],'tights':groups['helper-tights'],'hair':groups['helper-hair'],'skirt':groups['helper-skirt']}
bones=[b for b in rig if b!='Root']; order=[]; 
while len(order)<len(bones):
    for b in bones:
        if b not in order and (PAR[b] in order or PAR[b] in('','Root',None)): order.append(b)
Wm=np.zeros((len(V),len(order)))
for k,b in enumerate(order):
    for i,w in W[b]: Wm[i,k]=w
s=Wm.sum(1); hd=order.index('head'); Wm[s<1e-6,hd]=1; Wm/=Wm.sum(1,keepdims=True)
def rot(ax,deg):
    a=np.array(ax,float); a/=np.linalg.norm(a); t=math.radians(deg); K=np.array([[0,-a[2],a[1]],[a[2],0,-a[0]],[-a[1],a[0],0]]); return np.eye(3)+math.sin(t)*K+(1-math.cos(t))*K@K
def align(a,b):
    a=a/np.linalg.norm(a); b=b/np.linalg.norm(b); c=np.cross(a,b); d=float(a@b); s=np.linalg.norm(c)
    return np.eye(3) if s<1e-8 else rot(c,math.degrees(math.atan2(s,d)))
def ik(root,target,l1,l2,pole):
    d=target-root; L=np.linalg.norm(d); L2=min(L,(l1+l2)*.995); u=d/L; a=(l1*l1-l2*l2+L2*L2)/(2*L2); h=math.sqrt(max(0,l1*l1-a*a)); p=pole-(pole@u)*u; p/=np.linalg.norm(p)
    m=root+u*a+p*h; return m,root+u*L2
def pose(p):
    """p: pelvis xyz; pit,yaw,roll (pitch>0 = lean back); sp (pitch per spine bone); tw; hp head pitch; hl hr hand targets; el er elbow poles; fl fr ankle xy+yaw+lift; kl kr knee poles; palm l/r: hand aim dir; curl"""
    R={};P={}
    base=rot((0,0,1),p['yaw'])@rot((0,1,0),p['roll'])@rot((1,0,0),-p['pit'])
    R['pelvis']=base; P['pelvis']=np.array(p['pel'],float)
    for b in order:
        if b=='pelvis': continue
        q=PAR[b]
        if q not in R: q='pelvis'
        P[b]=P[q]+R[q]@(H[b]-H[q]); r=R[q]
        if b.startswith('spine'): r=r@rot((1,0,0),-p['sp'])@rot((0,0,1),p['tw']/3)
        elif b=='neck_01': r=r@rot((1,0,0),-p['hp']*.45)
        elif b=='head': r=r@rot((1,0,0),-p['hp']*.55)@rot((0,0,1),p.get('hy',0))
        elif b[:-2] in('upperarm','thigh'):
            s=b[-1]; arm=b[0]=='u'; low=('lowerarm_' if arm else 'calf_')+s; end=('hand_' if arm else 'foot_')+s
            l1=np.linalg.norm(H[low]-H[b]); l2=np.linalg.norm(H[end]-H[low]); t=np.array(p['h'+s] if arm else p['f'+s][:3],float); m,e=ik(P[b],t,l1,l2,np.array(p[('e' if arm else 'k')+s],float))
            R[b]=align(r@(H[low]-H[b]),m-P[b])@r; R[low]=align(R[b]@(H[end]-H[low]),e-m)@R[b]; continue
        elif b[:-2] in('lowerarm','calf'): P[b]=P[q]+R[q]@(H[b]-H[q]); continue
        elif b[:-2]=='hand':
            s=b[-1]; r=align(r@(T['middle_01_'+s]-H[b]),np.array(p['a'+s],float))@r
            c=p.get('n'+s)          # palm normal wanted
            if c is not None:
                ax=r@(T['middle_01_'+s]-H[b]); ax/=np.linalg.norm(ax); n0=np.cross(H['index_01_'+s]-H[b],H['pinky_01_'+s]-H[b])*(1 if s=='l' else -1); n0=r@n0; n0-=(n0@ax)*ax; c=np.array(c,float); c=c-(c@ax)*ax
                if np.linalg.norm(c)>1e-6: r=rot(ax,math.degrees(math.atan2(np.cross(n0,c)@ax,n0@c)))@r
        elif b[:-2]=='foot': r=rot((0,0,1),p['f'+b[-1]][3])@rot((1,0,0),p['f'+b[-1]][4])
        elif b[:2] in('in','mi','ri','pi'):
            s=b[-1]; w=np.cross(H['middle_01_'+s]-H['hand_'+s],np.cross(H['index_01_'+s]-H['hand_'+s],H['pinky_01_'+s]-H['hand_'+s])); r=r@rot(w,p['c'+s]*(1 if s=='l' else -1))
        R[b]=r
    return R,P
def skin(p,idx):
    R,P=pose(p); out=np.zeros((len(idx),3)); v=V[idx]
    for k,b in enumerate(order):
        w=Wm[idx,k]; m=w>1e-5
        if m.any(): out[m]+=w[m,None]*((v[m]-H[b])@R[b].T+P[b])
    return out,R,P
def pc2(path,A):
    A=np.asarray(A,'<f4'); open(path,'wb').write(struct.pack('<12siiffi',b'POINTCACHE2\0',1,A.shape[1],0.,1.,A.shape[0])+A.tobytes())
