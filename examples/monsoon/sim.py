import numpy as np,math,json,sys,time; from pathlib import Path; sys.path.insert(0,str(Path(__file__).resolve().parents[2])); import scripts.posed_figure as F; from scripts import blocks
from scripts.skirt import Skirt; from scripts.shot_kit import ClothSheet
from clock import *
t0=time.time(); A=lambda *a:np.array(a,float)
stand=dict(pel=A(.055,0,.885),pit=3,yaw=0,roll=8,sp=1.5,tw=9,hp=-6,hy=-16,hl=A(.27,.05,.86),hr=A(-.19,-.13,.90),el=A(.6,1,0),er=A(-.7,.8,0),fl=A(.075,.03,.075,12,0),fr=A(-.15,-.15,.085,-26,8),kl=A(.1,-1,0),kr=A(-.15,-1,0),al=A(.05,-.12,-1),ar=A(.12,-.30,-1),cl=20,cr=26,nl=A(0,0,0),sl=4,sr=3,tl=0,tr=0)   # weight on one hip
P=lambda **q:{**stand,**q}
low=P(pel=A(0,.03,.475),pit=-19,roll=44,sp=-2,tw=0,hp=8,hl=A(.74,-.30,.57),hr=A(-.50,-.20,1.03),el=A(.2,1,-.2),er=A(-.2,1,-.4),al=A(1,-.3,-.05),ar=A(-1,-.2,.45),cl=6,cr=6,sl=8,sr=8,tl=20,tr=20,fl=A(.12,-.06,.113,30,26),fr=A(-.90,.04,.075,-40,0),kl=A(.8,-1,.2),kr=A(-.5,-1,.6))   # one long line from the far foot to the near hand, face and both arms clear of the cape
low2={**low,'pel':A(.02,.05,.52),'roll':24,'tw':-12,'hl':A(.74,-.28,.74),'hr':A(-.62,-.24,.98)}
rise=P(pel=A(.05,.02,.84),pit=-10,roll=-5,sp=-1,tw=-10,hp=-4,hl=A(.64,-.26,1.20),hr=A(-.62,-.12,1.02),al=A(1,-.2,.2),ar=A(-1,-.1,.1),cl=2,cr=2,sl=8,sr=8,tl=20,tr=20,fl=A(.08,0,.075,10,0),fr=A(-.30,.22,.16,-20,22),kr=A(-.5,-1,0))
hold=P(pel=A(.045,.02,.875),pit=4,roll=8,sp=1,tw=-13,hp=-11,hy=14,hl=A(.48,-.33,1.43),hr=A(-.31,.08,.87),el=A(.5,.3,-1),er=A(-.6,1,0),al=A(.20,-.13,.97),nl=A(.475,-.88,0),ar=A(-.10,-.10,-1),cl=-10,sl=9,tl=28,cr=22,sr=4,fl=A(.09,.02,.075,18,0),fr=A(-.17,-.05,.075,-30,0),kr=A(-.25,-1,0))   # one hand stops them, the other hangs loose
end={**stand,'hp':-4,'hy':0,'tw':4}
KEY=[(1,stand),(26,stand),(60,low),(190,low2),(226,rise),(262,hold),(312,hold),(354,end),(361,end)]   # she moves only after the bullets are seen coming
LIFT=float(F.H['pelvis'][2]+F.H['thigh_l'][2])/2-.880   # keeps the legs long and nearly straight when the body changes
for q_ in (stand,rise,hold,end):
    for k_ in ('pel','hl','hr'): q_[k_]=np.array(q_[k_],float)+[0,0,LIFT]
def pose_at(f):
    for (a,p),(b,q) in zip(KEY,KEY[1:]):
        if f<=b: u=sm((f-a)/(b-a)); return {x:p[x]*(1-u)+q[x]*u for x in p}
    return KEY[-1][1]
def Z(f): return F.rot((0,0,1),yaw(f))
LOOK=[(1,(.6,-9,1.5)),(26,(.4,-5,1.4)),(60,(.3,-1.3,1.25)),(190,(.3,-1.3,1.25)),(206,None),(244,None),(262,(1.6,-1.1,1.4)),(314,(1.4,-1.0,1.3)),(344,(.15,-.66,1.48)),(361,(.15,-.66,1.48))]     # what her eyes rest on: the street, the bullets, the flock, us
def gaze(f):
    for (a,p),(b,q) in zip(LOOK,LOOK[1:]):
        if f<=b: return None if p is None or q is None else (A(*p)+(A(*q)-A(*p))*sm((f-a)/(b-a)))@Z(f)
def palm(q): return (q['hand_l']+q['middle_01_l'])/2+A(0,0,.02)   # the middle of the raised palm
SHAPE=dict(under=True,bun=True)     # her real body in flat colours
DRESS=Skirt(F,hem=.62)
# rain cape to the knee: a wide cloak of cloth hung from the neck, open in front so the body and both arms stay in sight
C,Rw,L=53,25,.80; th=np.radians(np.linspace(-30,210,C)); nk=F.H['neck_01']
def ringpts(r): return np.stack([(.098+r)*np.cos(th),.012+(.088+r)*np.sin(th),np.zeros(C)],1)
rest=np.array([ringpts(.80*L*r/(Rw-1))+[0,0,-.6*L*r/(Rw-1)] for r in range(Rw)])
CAPE=ClothSheet(rest+nk,pinned_rows=2,floor=.012,crisp=.8,air=1.0)
def flat(caps):   # a tapering limb becomes three plain ones
    out=[]
    for a,b,r in caps:
        if isinstance(r,tuple): out+=[(a+(b-a)*k/3,a+(b-a)*(k+1)/3,r[0]+(r[1]-r[0])*(k+.5)/3) for k in range(3)]
        else: out.append((a,b,r))
    return out
def fall(dt,t,top,caps,up): return CAPE.step(dt,np.array(top),wind=(.5*math.sin(2*t),.6,0),capsules=flat(caps),ceiling=(up[0]+up[1]*.015,up[1]))
def rig_at(f):
    R,Q=F.pose(pose_at(f)); z=Z(f); S=R['spine_03']; top=[((rest[r]+nk-F.H['spine_03'])@S.T+Q['spine_03'])@z.T for r in(0,1)]
    q={k:z@v for k,v in Q.items()}; caps=[(q['pelvis'],q['spine_03'],.145),(q['spine_03'],q['neck_01'],(.165,.075)),(q['upperarm_l'],q['upperarm_r'],.070),(q['neck_01'],q['head'],.066),(q['thigh_l'],q['thigh_r'],.150)]
    bust=[z@(Q['spine_03']+S@(A(x,-.105,1.215)-F.H['spine_03'])) for x in(-.075,.075)]; caps.append((bust[0],bust[1],.085))
    for s in 'lr': caps+=[(q['upperarm_'+s],q['lowerarm_'+s],.060),(q['lowerarm_'+s],q['hand_'+s],.052),(q['hand_'+s],q['middle_03_'+s],.080),(q['thigh_'+s],q['calf_'+s],.115)]
    if DRESS.sheet._dt:      # the cape falls over the dress as it is now
        X_=DRESS.sheet.x; c=X_.mean(1); caps.append((c[3],c[-1],tuple(float(np.linalg.norm(X_[k]-c[k],axis=1).mean())+.02 for k in(3,-1))))
    return top,caps,(q['neck_01'],z@S@A(0,0,1)),((R,Q),z)
WIND=lambda t:(.35*math.sin(2*t),.4,0)
top,caps,up,body=rig_at(1); DRESS.settle(*body)
top,caps,up,body=rig_at(1)
for i in range(420): X=fall(1/150,i/150,top,caps,up)
out={'Cape':[]}; faces={}; info=[]; FEET={'foot_l':[],'foot_r':[]}; HEAD=[]; PALM=[]; tS=0
for i in range(N):
    f=1+i
    if i:
        dT=scene(f)-scene(f-1); ns=max(2,math.ceil(dT*220)); dt=dT/ns
        for j in range(ns): top,caps,up,body=rig_at(f-1+(j+1)/ns); DRESS.step(dt,*body,wind=WIND(tS)); X=fall(dt,tS,top,caps,up); tS+=dt
    z=Z(f)
    for m,(v,fc) in blocks.person(F,pose_at(f),look=gaze(f),**SHAPE).items():
        out.setdefault(m,[]).append(v@z.T); faces[m]=fc
    out.setdefault('Skirt',[]).append(DRESS.sheet.x.reshape(-1,3).copy()); q=F.pose(pose_at(f))[1]
    for s in 'lr': FEET['foot_'+s].append((q['ball_'+s]@z.T).tolist())
    HEAD.append((q['head']@z.T).tolist()); PALM.append((palm(q)@z.T).tolist()); out['Cape'].append(X.reshape(-1,3).copy()); info.append(float(out['Hair'][-1][:,2].max()))
faces['Skirt']=DRESS.faces(); faces['Cape']=[[r*C+c,r*C+c+1,(r+1)*C+c+1,(r+1)*C+c] for r in range(Rw-1) for c in range(C-1)]
for m in out: F.pc2(m+'.pc2',out[m])
json.dump(dict(mesh={m:dict(v=np.asarray(out[m][0]).tolist(),f=faces[m]) for m in out},top=info,feet=FEET,head=HEAD,palm=PALM),open('fig.json','w'))
from scripts import body_check
for f in (4,66,124,204,308,356):
    for w in body_check.joints(F,pose_at(f)): print('BODY CHECK frame',f,w)
print('OK',round(time.time()-t0),'s; top',[round(info[i],2) for i in range(0,361,24)],'finite',np.isfinite(np.array(out['Cape'])).all())
