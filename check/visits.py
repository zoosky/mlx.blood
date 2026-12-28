import sys,numpy as np
d=sys.argv[1]; L=lambda v,n: np.fromfile(f'{d}/{v}.{n}.f32','<f4'); rel=lambda x,y: float(np.linalg.norm(x-y)/np.linalg.norm(y))
for n in ['wo','mout']:
    for a,b,what in [(n+'1',n,'probe vs reference bf16'),(n+'1',n+'32','probe vs reference f32'),(n,n+'32','reference bf16 vs f32')]:
        e=[rel(L(v,a),L(v,b)) for v in range(48)]; print(f'{n:5}{what:26} median {np.median(e):.5f} max {max(e):.5f} at visit {int(np.argmax(e))}, {sum(x<=0.005 for x in e)} of 48 at most 0.005')
