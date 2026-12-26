import sys,os; from pathlib import Path; sys.path.insert(0,str(Path(__file__).resolve().parents[2])); import scripts.blender_worker as B
W=Path(__file__).parent; m,w,h,spp,out=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),Path(sys.argv[6]); fl=[]
for p in sys.argv[5].split(','): a,_,b=p.partition('-'); b,_,st=(b or a).partition(':'); fl+=list(range(int(a),int(b)+1,int(st or 1)))
r=B.render_blender_beat(W/'world.py',out,num_frames=361,fps=24,width=w,height=h,samples=spp,mode=m,look='custom',chunk_size=361,frame_list=fl,out_mp4=None,backend='local'); print('DONE',r['status'],r['elapsed_s']); sys.stdout.flush(); os._exit(0)
