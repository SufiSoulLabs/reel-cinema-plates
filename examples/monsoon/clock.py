import math
N=361
sm=lambda x:(lambda u:u*u*u*(u*(6*u-15)+10))(min(1,max(0,x)))
def ramp(f,K):   # smooth keys [(frame,value)]
    if f<=K[0][0]: return K[0][1]
    for (a,x),(b,y) in zip(K,K[1:]):
        if f<=b: return x+(y-x)*sm((f-a)/(b-a))
    return K[-1][1]
SPEED=[(1,.5),(34,.45),(66,.16),(196,.16),(225,.30),(258,.22),(280,.03),(318,.03),(332,.9)]   # scene seconds per film second
def scene(f): return sum(ramp(1+i*.25,SPEED) for i in range(int(round((f-1)*4))))*.25/24
def yaw(f):   # two full turns at an even rate, eased at both ends
    L,e=224,44; g=min(L,max(0,f-40)); v=1/(L-e); u=v*g*g/(2*e) if g<e else 1-v*(L-g)**2/(2*e) if g>L-e else v*(g-e/2); return 720*u
