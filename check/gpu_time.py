# Sums up what gpu_time.m wrote: the GPU time of a token, and with a second argument the time of every function.
import sys,collections
r=[l.rstrip('\n').split('\t') for l in open(sys.argv[1])]; r=[(float(a),float(b),float(c),int(d),k.strip(';').split(';') if k else []) for a,b,c,d,k in r]; r.sort()
cnt=0;start=0
tot=sum(sum(k.startswith('custom_kernel_route') for k in x[4]) for x in r)//48
# drops the prompt and the first 5 tokens
for j,x in enumerate(r):
    cnt+=sum(k.startswith('custom_kernel_route') for k in x[4])
    if cnt>=48*6: start=j+1; break
r=r[start:]; T=tot-6; busy=0; end=0
for a,b,*_ in r:
    busy+=max(0,b-max(a,end)); end=max(end,b)
span=r[-1][1]-r[0][0]
print(f'{T} tokens: span {span/T*1e3:.2f} ms, GPU busy {busy/T*1e3:.2f} ms, buffers {len(r)/T:.0f}, dispatches {sum(len(x[4]) for x in r)/T:.0f}, barriers {sum(x[3] for x in r)/T:.0f}')
if len(sys.argv)>2:
    t=collections.defaultdict(float);n=collections.Counter()
    for a,b,_,_,k in r:
        if len(k)==1: t[k[0]]+=b-a; n[k[0]]+=1
        elif k: t['several']+=b-a; n['several']+=len(k)
    for k,v in sorted(t.items(),key=lambda x:-x[1])[:32]: print(f'{v/T*1e3:7.2f} ms {n[k]/T:6.0f} x {v/n[k]*1e6:7.1f} us  {k[:90]}')
