import numpy as np,math,json,time; import figure as F
from clock import *
t0=time.time(); A=lambda *a:np.array(a,float)
stand=dict(pel=A(0,0,.90),pit=0,yaw=0,roll=0,sp=0,tw=0,hp=-14,hl=A(.27,-.05,.86),hr=A(-.27,-.05,.86),el=A(.4,1,0),er=A(-.4,1,0),fl=A(.11,0,.075,8,0),fr=A(-.13,.03,.075,-8,0),kl=A(.1,-1,0),kr=A(-.1,-1,0),al=A(.05,-.1,-1),ar=A(-.05,-.1,-1),cl=14,cr=14)
P=lambda **q:{**stand,**q}
low=P(pel=A(.02,.10,.50),pit=-50,roll=8,sp=-5,tw=14,hp=10,hl=A(.72,-.30,1.02),hr=A(-.60,-.42,.42),el=A(.2,1,.3),er=A(-.2,.6,1),al=A(1,-.2,.35),ar=A(-1,-.3,-.2),cl=5,cr=5,fl=A(.10,-.02,.075,20,0),fr=A(-.80,.20,.075,-50,0),kl=A(.5,-1,.2),kr=A(-.2,-.5,1))
low2={**low,'pel':A(.02,.08,.54),'roll':-6,'tw':-14,'hl':A(.74,-.28,.62),'hr':A(-.66,-.34,.86)}
rise=P(pel=A(.05,.02,.84),pit=-10,roll=-5,sp=-1,tw=-10,hp=-4,hl=A(.64,-.26,1.20),hr=A(-.62,-.12,1.02),al=A(1,-.2,.2),ar=A(-1,-.1,.1),cl=5,cr=5,fl=A(.08,0,.075,10,0),fr=A(-.30,.22,.16,-20,-20),kr=A(-.5,-1,0))
hold=P(pel=A(.02,0,.895),pit=4,sp=1.5,hp=-16,hl=A(.66,-.16,1.12),hr=A(-.66,-.10,1.05),al=A(1,-.1,.25),ar=A(-1,-.1,.2),cl=5,cr=5,fl=A(.10,-.05,.075,12,0),fr=A(-.12,.12,.075,-18,0))
end={**hold,'pit':0,'sp':0,'hp':-2,'hl':A(.33,-.10,.88),'hr':A(-.33,-.08,.88),'al':A(.2,-.1,-1),'ar':A(-.2,-.1,-1),'cl':14,'cr':14}
KEY=[(1,stand),(14,stand),(66,low),(168,low2),(222,rise),(262,hold),(322,hold),(350,end),(361,end)]
LIFT=float(F.H['pelvis'][2]+F.H['thigh_l'][2])/2-.880   # keeps the legs long and nearly straight when the body changes
for q_ in (stand,rise,hold,end):
    for k_ in ('pel','hl','hr'): q_[k_]=np.array(q_[k_],float)+[0,0,LIFT]
def pose_at(f):
    for (a,p),(b,q) in zip(KEY,KEY[1:]):
        if f<=b: u=sm((f-a)/(b-a)); return {x:p[x]*(1-u)+q[x]*u for x in p}
    return KEY[-1][1]
def Z(f): return F.rot((0,0,1),yaw(f))
def mesh(fs): i=sorted({i for f in fs for i in f}); m={x:j for j,x in enumerate(i)}; return np.array(i),[[m[x] for x in f] for f in fs]
V=F.V; ti=F.keep['tights']; top_=max(V[i][2] for f in F.keep['body'] for i in f)
M={'Skin':mesh(F.keep['body']),'Hair':mesh([f for f in F.keep['hair'] if min(V[i][2] for i in f)>top_-.12]),
   'Shirt':mesh([f for f in ti if min(V[i][2] for i in f)>.95 and max(abs(V[i][0]) for i in f)<.40]),'Trousers':mesh([f for f in ti if max(V[i][2] for i in f)<1.03 and min(V[i][2] for i in f)>.26 and max(abs(V[i][0]) for i in f)<.31])}
OFF={'Skin':0,'Hair':.004,'Shirt':.007,'Trousers':.016}
def normals(v,fs):
    q=np.array([f[:4] if len(f)>3 else f+[f[-1]] for f in fs]); nn=np.cross(v[q[:,2]]-v[q[:,0]],v[q[:,3]]-v[q[:,1]]); o=np.zeros_like(v)
    for c in range(4): np.add.at(o,q[:,c],nn)
    return o/np.maximum(1e-9,np.linalg.norm(o,axis=1,keepdims=True))
# short rain cape: a near-full circle of cloth hung from the neck, open in front
C,Rw,L=76,19,.60; th=np.radians(np.linspace(-82,262,C)); nk=F.H['neck_01']
def ringpts(r): return np.stack([(.098+r)*np.cos(th),.012+(.088+r)*np.sin(th),np.zeros(C)],1)
rest=np.array([ringpts(.80*L*r/(Rw-1))+[0,0,-.6*L*r/(Rw-1)] for r in range(Rw)]); dv=np.linalg.norm(rest[1:]-rest[:-1],axis=2); dh=np.linalg.norm(rest[:,1:]-rest[:,:-1],axis=2); db=np.linalg.norm(rest[2:]-rest[:-2],axis=2)
X=rest+nk; Xo=X.copy()
def cap(X,a,b,r):
    d=b-a; t=np.clip(((X-a)@d)/(d@d),0,1)[...,None]; c=a+t*d; w=X-c; l=np.linalg.norm(w,axis=-1,keepdims=True); return np.where(l<r,c+w/np.maximum(l,1e-6)*r,X)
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
    q={k:z@v for k,v in Q.items()}; caps=[(q['pelvis'],q['spine_03'],.145),(q['spine_03'],q['neck_01'],.10),(q['upperarm_l'],q['upperarm_r'],.085),(q['neck_01'],q['head'],.066),(q['thigh_l'],q['thigh_r'],.150)]
    for s in 'lr': caps+=[(q['upperarm_'+s],q['lowerarm_'+s],.066),(q['lowerarm_'+s],q['hand_'+s],.052),(q['thigh_'+s],q['calf_'+s],.115)]
    return top,caps,(q['neck_01'],z@S@A(0,0,1))
top,caps,up=rig_at(1)
for i in range(420): X,Xo=step(X,Xo,top,caps,1/150,i/150,up)
out={m:[] for m in M}; cape=[]; bun=[]; info=[]; tS=0; last=1/150
import itertools
u,v=np.meshgrid(np.linspace(0,2*np.pi,16,endpoint=False),np.linspace(.15,np.pi-.15,9)); ball=np.stack([np.sin(v)*np.cos(u),np.sin(v)*np.sin(u),np.cos(v)],-1).reshape(-1,3)
bf=[[r*16+c,(r+1)*16+c,(r+1)*16+(c+1)%16,r*16+(c+1)%16] for r in range(8) for c in range(16)]+[list(range(16)),list(range(128,144))[::-1]]
for i in range(N):
    f=1+i
    if i:
        dT=scene(f)-scene(f-1); ns=max(2,math.ceil(dT*220)); dt=dT/ns
        for j in range(ns): top,caps,up=rig_at(f-1+(j+1)/ns); Xo=X-(X-Xo)*(dt/last); X,Xo=step(X,Xo,top,caps,dt,tS,up); last=dt; tS+=dt
    p=pose_at(f); z=Z(f)
    for m,(idx,fs) in M.items():
        w,R,Q=F.skin(p,idx)
        if OFF[m]: w=w+normals(w,fs)*OFF[m]
        out[m].append(w@z.T)
    bun.append(((ball*[.05,.045,.05]+[0,.085,top_-.05]-F.H['head'])@R['head'].T+Q['head'])@z.T); cape.append(X.reshape(-1,3).copy())
    info.append(float(out['Skin'][-1][:,2].max()))
# the ring of water: a wavering tube that closes round the dancer behind the sweeping arm
U,Sg=260,10; ring=[]; thin=[[],[]]; aa=np.arange(U)*2*np.pi/U; bb=np.arange(Sg)*2*np.pi/Sg
for i in range(N):
    f=1+i; t=scene(f)*6; lag=((aa-math.radians(yaw(212)))%(2*np.pi))/(2*np.pi); g=np.array([sm((f-206-40*l)/20) for l in lag])*(1-sm((f-322)/9))
    rad=1.16-np.array([dent(x,f) for x in aa])+.035*np.sin(3*aa+t)+.02*np.sin(7*aa-1.7*t); hz=1.06+.05*np.sin(2*aa+.8*t)+.018*np.sin(5*aa-2*t); k=g*.034*np.clip(1+.55*np.sin(4*aa+1.3*t)+.45*np.sin(11*aa-2.2*t)+.42*np.sin(23*aa+3*t)+.25*np.sin(41*aa-2*t),.10,2.6)+1e-4   # swelling and pinching, so it reads as liquid and not as a hoop
    ring.append(np.stack([(rad[:,None]+k[:,None]*np.cos(bb))*np.cos(aa)[:,None],(rad[:,None]+k[:,None]*np.cos(bb))*np.sin(aa)[:,None],hz[:,None]+k[:,None]*np.sin(bb)*1.25],-1).reshape(-1,3))
    for s_,(w,q0) in enumerate(((9,0.),(7,2.4))):   # thin ribbons of water coiling round the main one
        q=w*aa+q0+1.6*t; rr=rad+.085*np.cos(q); hh=hz+.095*np.sin(q); kk=g*.0085*(1+.7*np.sin(13*aa+q0-2*t))*np.clip(2.5*np.sin(3*aa+q0+.7*t)-.8,0,1.3)+1e-4   # short ribbons, never a closed coil
        thin[s_].append(np.stack([(rr[:,None]+kk[:,None]*np.cos(bb))*np.cos(aa)[:,None],(rr[:,None]+kk[:,None]*np.cos(bb))*np.sin(aa)[:,None],hh[:,None]+kk[:,None]*np.sin(bb)],-1).reshape(-1,3))
out.update(Cape=cape,Bun=bun,WaterRing=ring,StrandA=thin[0],StrandB=thin[1]); fc={m:M[m][1] for m in M}
fc['Cape']=[[r*C+c,r*C+c+1,(r+1)*C+c+1,(r+1)*C+c] for r in range(Rw-1) for c in range(C-1)]; fc['Bun']=bf; fc['WaterRing']=[[a*Sg+b,((a+1)%U)*Sg+b,((a+1)%U)*Sg+(b+1)%Sg,a*Sg+(b+1)%Sg] for a in range(U) for b in range(Sg)]
fc['StrandA']=fc['StrandB']=fc['WaterRing']
for m in out: F.pc2(m+'.pc2',out[m])
json.dump(dict(mesh={m:dict(v=np.asarray(out[m][0]).tolist(),f=fc[m]) for m in out},top=info),open('fig.json','w'))
print('OK',round(time.time()-t0),'s; top',[round(info[i],2) for i in range(0,361,24)],'cape',np.array(cape).min((0,1)).round(2),np.array(cape).max((0,1)).round(2),'finite',np.isfinite(np.array(cape)).all())
