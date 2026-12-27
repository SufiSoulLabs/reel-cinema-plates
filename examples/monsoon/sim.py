import numpy as np,math,json,sys,time; from pathlib import Path; sys.path.insert(0,str(Path(__file__).resolve().parents[2])); import scripts.posed_figure as F; from scripts import blocks
from clock import *
t0=time.time(); A=lambda *a:np.array(a,float)
stand=dict(pel=A(.035,0,.895),pit=2,yaw=0,roll=4,sp=1,tw=5,hp=-9,hy=-10,hl=A(.30,-.03,.90),hr=A(-.25,-.10,.90),el=A(.4,1,0),er=A(-.4,1,0),fl=A(.07,.02,.075,10,0),fr=A(-.13,-.13,.075,-24,0),kl=A(.1,-1,0),kr=A(-.25,-1,0),al=A(.10,-.15,-1),ar=A(-.05,-.25,-1),cl=16,cr=18,nl=A(0,0,0),sl=5,sr=5,tl=0,tr=0)
P=lambda **q:{**stand,**q}
low=P(pel=A(0,.03,.475),pit=-19,roll=44,sp=-2,tw=0,hp=8,hl=A(.74,-.30,.57),hr=A(-.50,-.20,1.03),el=A(.2,1,-.2),er=A(-.2,1,-.4),al=A(1,-.3,-.05),ar=A(-1,-.2,.45),cl=6,cr=6,sl=8,sr=8,tl=20,tr=20,fl=A(.12,-.06,.113,30,26),fr=A(-.90,.04,.075,-40,0),kl=A(.8,-1,.2),kr=A(-.5,-1,.6))   # one long line from the far foot to the near hand, face and both arms clear of the cape
low2={**low,'pel':A(.02,.05,.52),'roll':24,'tw':-12,'hl':A(.74,-.28,.74),'hr':A(-.62,-.24,.98)}
rise=P(pel=A(.05,.02,.84),pit=-10,roll=-5,sp=-1,tw=-10,hp=-4,hl=A(.64,-.26,1.20),hr=A(-.62,-.12,1.02),al=A(1,-.2,.2),ar=A(-1,-.1,.1),cl=2,cr=2,sl=8,sr=8,tl=20,tr=20,fl=A(.08,0,.075,10,0),fr=A(-.30,.22,.16,-20,22),kr=A(-.5,-1,0))
hold=P(pel=A(.03,.01,.89),pit=5,roll=5,sp=2.5,tw=-9,hp=-10,hy=10,hl=A(.48,-.33,1.43),hr=A(-.56,.06,.98),el=A(.5,.3,-1),er=A(-.4,1,.1),al=A(.20,-.13,.97),nl=A(.475,-.88,0),ar=A(-1,.05,-.25),cl=-10,sl=9,tl=28,cr=14,fl=A(.07,-.04,.075,14,0),fr=A(-.17,.14,.105,-34,16))
end={**stand,'hp':-4,'hy':-6}
KEY=[(1,stand),(14,stand),(66,low),(168,low2),(222,rise),(262,hold),(322,hold),(350,end),(361,end)]
LIFT=float(F.H['pelvis'][2]+F.H['thigh_l'][2])/2-.880   # keeps the legs long and nearly straight when the body changes
for q_ in (stand,rise,hold,end):
    for k_ in ('pel','hl','hr'): q_[k_]=np.array(q_[k_],float)+[0,0,LIFT]
def pose_at(f):
    for (a,p),(b,q) in zip(KEY,KEY[1:]):
        if f<=b: u=sm((f-a)/(b-a)); return {x:p[x]*(1-u)+q[x]*u for x in p}
    return KEY[-1][1]
def Z(f): return F.rot((0,0,1),yaw(f))
LOOK=[(1,(.6,-9,1.5)),(52,(.6,-9,1.5)),(72,(.4,2.2,1.05)),(140,(.2,2.2,1.05)),(168,None),(244,None),(262,(1.6,-1.1,1.4)),(322,(1.4,-1.0,1.3)),(344,(.15,-.66,1.48)),(361,(.15,-.66,1.48))]     # what her eyes rest on, in the street: far off, the bullets, the flock, us
def gaze(f):
    for (a,p),(b,q) in zip(LOOK,LOOK[1:]):
        if f<=b: return None if p is None or q is None else (A(*p)+(A(*q)-A(*p))*sm((f-a)/(b-a)))@Z(f)
SHAPE=dict(skirt=.66,bun=True,build=.9)     # her body as plain blocks with real hands
# rain cape to the knee: a wide cloak of cloth hung from the neck, open in front so the body and both arms stay in sight
C,Rw,L=74,25,.80; th=np.radians(np.linspace(-75,255,C)); nk=F.H['neck_01']
def ringpts(r): return np.stack([(.098+r)*np.cos(th),.012+(.088+r)*np.sin(th),np.zeros(C)],1)
rest=np.array([ringpts(.80*L*r/(Rw-1))+[0,0,-.6*L*r/(Rw-1)] for r in range(Rw)]); dv=np.linalg.norm(rest[1:]-rest[:-1],axis=2); dh=np.linalg.norm(rest[:,1:]-rest[:,:-1],axis=2); db=np.linalg.norm(rest[2:]-rest[:-2],axis=2)
X=rest+nk; Xo=X.copy()
def cap(X,a,b,r):
    d=b-a; t=np.clip(((X-a)@d)/(d@d),0,1)[...,None]; c=a+t*d; r=r[0]+(r[1]-r[0])*t if isinstance(r,tuple) else r; w=X-c; l=np.linalg.norm(w,axis=-1,keepdims=True); return np.where(l<r,c+w/np.maximum(l,1e-6)*r,X)
def step(X,Xo,top,caps,dt,t,up):
    vel=(X-Xo)*.990; Xn=X+vel+(A(0,0,-9.8)+A(.5*math.sin(2*t),.6,0))*dt*dt; Xo=X; X=Xn
    for _ in range(14):
        X[0]=top[0]; X[1]=top[1]
        for e in(0,1):
            for a,b,d in((X[e:-1:2],X[e+1::2],dv[e::2]),(X[:,e:-1:2],X[:,e+1::2],dh[:,e::2])):
                w=b-a; l=np.linalg.norm(w,axis=2); c=(w*((l-d)/np.maximum(l,1e-6)*.5)[...,None]); a+=c; b-=c
        w=X[2:]-X[:-2]; l=np.linalg.norm(w,axis=2); m=np.minimum(0,l-db*.82); c=w*(m/np.maximum(l,1e-6)*.25)[...,None]; X[:-2]+=c; X[2:]-=c
        for q in caps: X=cap(X,*q)
        o,ax=up; h=(X-o)@ax; X=X-np.maximum(0,h-.015)[...,None]*ax   # the cape never flies above the collar
        X[...,2]=np.maximum(X[...,2],.012)
    return X,Xo
def rig_at(f):
    R,Q=F.pose(pose_at(f)); z=Z(f); S=R['spine_03']; top=[((rest[r]+nk-F.H['spine_03'])@S.T+Q['spine_03'])@z.T for r in(0,1)]
    q={k:z@v for k,v in Q.items()}; caps=[(q['pelvis'],q['spine_03'],.145),(q['spine_03'],q['neck_01'],(.165,.075)),(q['upperarm_l'],q['upperarm_r'],.070),(q['neck_01'],q['head'],.066),(q['thigh_l'],q['thigh_r'],.150)]
    bust=[z@(Q['spine_03']+S@(A(x,-.105,1.215)-F.H['spine_03'])) for x in(-.075,.075)]; caps.append((bust[0],bust[1],.085))
    for s in 'lr': caps+=[(q['upperarm_'+s],q['lowerarm_'+s],.060),(q['lowerarm_'+s],q['hand_'+s],.052),(q['hand_'+s],q['middle_03_'+s],.080),(q['thigh_'+s],q['calf_'+s],.115)]
    a,b,r0,r1=blocks.skirt_rod(Q,SHAPE['skirt'],SHAPE['build']); caps.append((z@a,z@b,(r0+.02,r1+.03)))
    return top,caps,(q['neck_01'],z@S@A(0,0,1))
top,caps,up=rig_at(1)
for i in range(420): X,Xo=step(X,Xo,top,caps,1/150,i/150,up)
out={'Cape':[]}; faces={}; info=[]; tS=0; last=1/150
for i in range(N):
    f=1+i
    if i:
        dT=scene(f)-scene(f-1); ns=max(2,math.ceil(dT*220)); dt=dT/ns
        for j in range(ns): top,caps,up=rig_at(f-1+(j+1)/ns); Xo=X-(X-Xo)*(dt/last); X,Xo=step(X,Xo,top,caps,dt,tS,up); last=dt; tS+=dt
    z=Z(f)
    for m,(v,fc) in blocks.person(F,pose_at(f),look=gaze(f),**SHAPE).items():
        m={'Tunic':'Skirt'}.get(m,m); out.setdefault(m,[]).append(v@z.T); faces[m]=fc
    out['Cape'].append(X.reshape(-1,3).copy()); info.append(float(out['Hair'][-1][:,2].max()))
faces['Cape']=[[r*C+c,r*C+c+1,(r+1)*C+c+1,(r+1)*C+c] for r in range(Rw-1) for c in range(C-1)]
for m in out: F.pc2(m+'.pc2',out[m])
json.dump(dict(mesh={m:dict(v=np.asarray(out[m][0]).tolist(),f=faces[m]) for m in out},top=info),open('fig.json','w'))
from scripts import body_check
for f in (4,66,124,204,308,356):
    for w in body_check.joints(F,pose_at(f)): print('BODY CHECK frame',f,w)
print('OK',round(time.time()-t0),'s; top',[round(info[i],2) for i in range(0,361,24)],'finite',np.isfinite(np.array(out['Cape'])).all())
