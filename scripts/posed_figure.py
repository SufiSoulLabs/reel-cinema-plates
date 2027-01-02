"""Pose the CC0 human by hand: named hand and foot targets, spine bend, head turn. numpy only; faces -y, z up, metres.

`import scripts.posed_figure as F`, then `F.skin(pose, vertex_indices)`. The body is chosen when the module loads, from the environment:
MPFB_DATA (<clone of makehumancommunity/mpfb2>/src/mpfb/data), HERO_SEX ("female" or "male") or BODY_SHAPE (JSON for `load_human`).
Signs: `pit`, `sp` and `hp` above zero lean BACK; a foot's fifth number above zero points the toes DOWN.
Optional `tl` / `tr` (degrees, about 35) stand the thumb out beside an open palm, or it points at the camera and looks missing.
Optional `sl` / `sr` fan the fingers of a hand, in degrees (about 10 is a natural open hand). Fingers pressed together and seen
edge-on are painted as a mitten: when a hand matters, fan it and turn it until the camera can count five.
A pose may also be a ready (R, P) pair, such as `mocap.Clip.pose()` gives for recorded movement.
Optional `nl` / `nr` turn a palm to face a direction; their length (0 to 1) is how far, so a pose can ease into it.
"""
import json,math,os,struct,numpy as np
from scripts.human_body import hero_shape,load_human
_rig,_g=load_human(os.environ['MPFB_DATA'],json.loads(os.environ['BODY_SHAPE']) if os.environ.get('BODY_SHAPE') else hero_shape(os.environ.get('HERO_SEX','female')))
V,H,T,PAR,order,Wm=_rig.v,_rig.heads,_rig.tails,_rig.parents,_rig.order,_rig.w
body=_g['body']; keep={'body':_g['skin'],'tights':_g['helper-tights'],'hair':_g['helper-hair'],'skirt':_g['helper-skirt'],'eyes':[_g['helper-l-eye'],_g['helper-r-eye']]}
EYE=V[sorted({i for f in _g['helper-l-eye'] for i in f})].mean(0)
def _true_ends():
    """The free body has hands and feet a tenth and more too small, as nearly all drawn bodies do. Set them to the middle of 6,000 measured people."""
    who='man' if os.environ.get('HERO_SEX')=='male' else 'woman'; N=json.load(open(os.path.join(os.path.dirname(__file__),'../references/anatomy/numbers.json')))[who]
    idx=np.array(sorted({i for f in keep['body'] for i in f})); v=V[idx]; tall=np.ptp(v[:,2]); own=np.array(order)[Wm[idx].argmax(1)]
    for s in 'lr':
        for names,at,want in ((('hand','thumb','index','middle','ring','pinky'),'hand_'+s,N['hand'][2]),(('foot','ball'),'foot_'+s,N['foot'][2])):
            k=[i for i,b in enumerate(order) if b.endswith('_'+s) and b.split('_')[0] in names]; o=H[at].copy()
            if names[0]=='hand': size=np.linalg.norm(v[own=='middle_03_'+s]-o,axis=1).max(); axes=np.ones(3)
            else: size=np.ptp(v[[b in('foot_'+s,'ball_'+s) for b in own]]@((H['ball_'+s]-o)*[1,1,0]/np.linalg.norm((H['ball_'+s]-o)[:2]))); axes=np.array([1.,1.,0.])      # the sole stays on the ground
            g=(want*tall/100/size-1)*axes
            if abs(g).max()<.02: continue
            V[:]+=Wm[:,k].sum(1)[:,None]*(V-o)*g
            for i in k:
                for D in (H,T):
                    if order[i]!=at or D is T: D[order[i]]=D[order[i]]+(D[order[i]]-o)*g
_true_ends()
def rot(ax,deg):
    a=np.array(ax,float); a/=np.linalg.norm(a); t=math.radians(deg); K=np.array([[0,-a[2],a[1]],[a[2],0,-a[0]],[-a[1],a[0],0]]); return np.eye(3)+math.sin(t)*K+(1-math.cos(t))*K@K
def align(a,b):
    a=a/np.linalg.norm(a); b=b/np.linalg.norm(b); c=np.cross(a,b); d=float(a@b); s=np.linalg.norm(c)
    return np.eye(3) if s<1e-8 else rot(c,math.degrees(math.atan2(s,d)))
def ik(root,target,l1,l2,pole):
    d=target-root; L=np.linalg.norm(d); L2=min(L,(l1+l2)*.995); u=d/L; a=(l1*l1-l2*l2+L2*L2)/(2*L2); h=math.sqrt(max(0,l1*l1-a*a)); p=pole-(pole@u)*u; p/=np.linalg.norm(p)
    m=root+u*a+p*h; return m,root+u*L2
FAN={'thumb_01':-1.2,'index_01':-1.,'middle_01':-.15,'ring_01':.6,'pinky_01':1.4}      # shares of `sl` / `sr`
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
                ax=r@(T['middle_01_'+s]-H[b]); ax/=np.linalg.norm(ax); n0=np.cross(H['index_01_'+s]-H[b],H['pinky_01_'+s]-H[b])*(-1 if s=='l' else 1); n0=r@n0; n0-=(n0@ax)*ax; c=np.array(c,float); k=np.linalg.norm(c); c=c-(c@ax)*ax
                if np.linalg.norm(c)>1e-6: r=rot(ax,min(1.,k)*math.degrees(math.atan2(np.cross(n0,c)@ax,n0@c)))@r
        elif b[:-2]=='foot': r=rot((0,0,1),p['f'+b[-1]][3])@rot((1,0,0),p['f'+b[-1]][4])
        elif b[:2] in('in','mi','ri','pi'):
            s=b[-1]; w=np.cross(H['middle_01_'+s]-H['hand_'+s],np.cross(H['index_01_'+s]-H['hand_'+s],H['pinky_01_'+s]-H['hand_'+s])); r=r@rot(w,p['c'+s]*(-1 if s=='l' else 1))   # above zero closes the hand, toward the palm
            f=p.get('s'+s,0)*FAN.get(b[:-2],0)      # fingers fan out in the plane of the palm
            if f: r=r@rot(np.cross(H['index_01_'+s]-H['hand_'+s],H['pinky_01_'+s]-H['hand_'+s]),f)
        elif b[:-2]=='thumb_01' and (p.get('s'+b[-1],0) or p.get('t'+b[-1],0)):
            s=b[-1]; o=p.get('t'+s,0); i,l=H['index_01_'+s]-H['hand_'+s],H['pinky_01_'+s]-H['hand_'+s]      # `tl` / `tr`: thumb out to the side and back level with the palm
            r=r@rot(H['middle_01_'+s]-H['hand_'+s],o*(-1 if s=='l' else 1))@rot(np.cross(i,l),p.get('s'+s,0)*FAN['thumb_01']-o*.5)
        R[b]=r
    return R,P
def skin(p,idx):
    R,P=p if isinstance(p,tuple) else pose(p); out=np.zeros((len(idx),3)); v=V[idx]
    for k,b in enumerate(order):
        w=Wm[idx,k]; m=w>1e-5
        if m.any(): out[m]+=w[m,None]*((v[m]-H[b])@R[b].T+P[b])
    return out,R,P
def pc2(path,A):
    A=np.asarray(A,'<f4')
    reach=np.abs(A-np.median(A,1,keepdims=True)).max((1,2)); usual=float(np.nanmedian(reach))
    bad=np.flatnonzero(~(reach<=4*max(usual,1e-3)))      # a broken pose or cloth blows up for a few frames and fills the sky; catch it before hours of drawing
    if len(bad): raise ValueError(f"{path}: the shape blows up in {len(bad)} frame(s), first at frame {bad[0]+1}")
    open(path,'wb').write(struct.pack('<12siiffi',b'POINTCACHE2\0',1,A.shape[1],0.,1.,A.shape[0])+A.tobytes())
