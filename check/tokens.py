import json,sys
from transformers import AutoTokenizer
t=AutoTokenizer.from_pretrained(sys.argv[1],local_files_only=True); S=sys.argv[2]
for n in range(5):
    o=json.load(open(f'{S}/w/o{n}.json'))
    for k,name in [('g','quantized inputs'),('h','plain inputs')]:
        ids=json.loads(open(f'{S}/w/{k}{n}.txt').read().strip().splitlines()[-1]); x=[t.decode([i]) for i in ids]; y=[a for a,_ in o]
        d=next((i for i in range(min(len(x),len(y))) if x[i]!=y[i]),None)
        print(n,f'{name:17}','same' if d is None and len(x)==len(y) else f'differs at {d}: {x[d]!r} for {y[d]!r}, Ollama gap {o[d][1]:.3f}' if d is not None else (len(x),len(y)))
