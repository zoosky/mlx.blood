import json,numpy as np
V=200058; L=lambda d:np.fromfile(d+'/logits.f32','<f4').reshape(-1,V)
tot={}
for n in range(5):
    p=len(json.load(open(f'w/p{n}.json'))); f=json.load(open(f'w/f{n}.json')); o=json.load(open(f'w/o{n}.json')); want=np.array(f[p:]); r=L(f'fr{n}')[p-1:-1]
    for tag,name in [('fr','reference'),('fn','reference disturbed'),('fp','probe plain'),('fq','probe quantized')]:
        z=L(f'{tag}{n}')[p-1:-1]; bad=np.where(z.argmax(-1)!=want)[0]; s=np.sort(z,-1); mine=s[:,-1]-z[np.arange(len(want)),want]; g=z[np.arange(len(want)),want]-np.where(np.arange(V)==want[:,None],-1e9,z).max(-1)
        og=np.array([b for _,b in o])[:len(want)]; ok=np.abs(og)<30
        e=tot.setdefault(name,[0,0,[],[]]); e[0]+=len(bad); e[1]+=len(want); e[2]+=[(n,int(i),round(float(og[i]),2),round(float(-g[i]),2)) for i in bad]; e[3]+=list((g-og)[ok])
for k,(a,b,c,d) in tot.items(): print(f'{k:20} {b-a} of {b} as Ollama; gap to the runner-up off by median {np.median(np.abs(d)):.3f} mean {np.mean(np.abs(d)):.3f} | differs (prompt, step, Ollama gap, own gap): {c}')
