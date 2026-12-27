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
TURN=[(62,0,0),(124,156,5.0),(204,592,4.4),(262,720,0)]   # (frame, degrees, degrees per frame): she ducks facing us, then whips round twice
def yaw(f):
    if f<=TURN[0][0]: return 0.
    for (a,x,m),(b,y,n) in zip(TURN,TURN[1:]):
        if f<=b: w=b-a; u=(f-a)/w; return (2*u**3-3*u*u+1)*x+(u**3-2*u*u+u)*w*m+(3*u*u-2*u**3)*y+(u**3-u*u)*w*n
    return float(TURN[-1][1])
