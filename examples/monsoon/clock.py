import math
N=361
sm=lambda x:(lambda u:u*u*u*(u*(6*u-15)+10))(min(1,max(0,x)))
def ramp(f,K):   # smooth keys [(frame,value)]
    if f<=K[0][0]: return K[0][1]
    for (a,x),(b,y) in zip(K,K[1:]):
        if f<=b: return x+(y-x)*sm((f-a)/(b-a))
    return K[-1][1]
SPEED=[(1,.5),(20,.45),(50,.16),(196,.16),(225,.30),(258,.22),(280,.03),(318,.03),(332,.9)]   # scene seconds per film second
def scene(f): return sum(ramp(1+i*.25,SPEED) for i in range(int(round((f-1)*4))))*.25/24
def yaw(f):   # two full turns at an even rate, eased at both ends
    L,e=236,44; g=min(L,max(0,f-24)); v=1/(L-e); u=v*g*g/(2*e) if g<e else 1-v*(L-g)**2/(2*e) if g>L-e else v*(g-e/2); return 720*u
def swell(a,t):   # local thickness of the ring of water, metres
    import numpy as np
    return .027*np.clip(1+.40*np.sin(4*a+1.3*t)+.35*np.sin(11*a-2.2*t)+.34*np.sin(23*a+3*t)+.22*np.sin(41*a-2*t),.15,2.1)
def dent(a,f):   # metres the ring is driven in: a deep buckle in front of the chest, a small squeeze all round
    d=(a+math.pi/2+math.pi)%(2*math.pi)-math.pi; hit=sm((f-284)/15)*(1+.10*math.exp(-max(0,f-299)/6)*math.cos((f-299)*.9)); return hit*(.60*math.exp(-(d/.50)**2)+.05)
