import math
N=361
sm=lambda x:(lambda u:u*u*u*(u*(6*u-15)+10))(min(1,max(0,x)))
def ramp(f,K):   # smooth keys [(frame,value)]
    if f<=K[0][0]: return K[0][1]
    for (a,x),(b,y) in zip(K,K[1:]):
        if f<=b: return x+(y-x)*sm((f-a)/(b-a))
    return K[-1][1]
SPEED=[(1,1),(10,1),(24,.25),(54,.25),(66,.03),(188,.03),(202,.6),(226,.6),(256,.22),(280,.03),(314,.03),(334,.9)]   # scene seconds per film second: real speed, the drop, the held dodge, release, the stop, rain again
def scene(f): return sum(ramp(1+i*.25,SPEED) for i in range(int(round((f-1)*4))))*.25/24
def yaw(f): return 0.   # she never turns while the camera circles. A hero who spins the same way as the camera cancels the orbit out
ORBIT=[(1,-80,.05),(48,-73,.35),(80,-45,1.5),(190,130,1.5),(262,240,.9),(308,269,.35),(342,283,0)]   # (frame, degrees, degrees per frame): waits while the bullets come, one full circle round the held dodge, calm for the stop
def orbit(f):
    for (a,x,m),(b,y,n) in zip(ORBIT,ORBIT[1:]):
        if f<=b: w=b-a; u=(f-a)/w; return (2*u**3-3*u*u+1)*x+(u**3-2*u*u+u)*w*m+(3*u*u-2*u**3)*y+(u**3-u*u)*w*n
    return float(ORBIT[-1][1])
