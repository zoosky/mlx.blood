# Makes w/fN.json, a prompt and Ollama's tokens after it, from w/pN.json and w/oN.json. forced_ids.py MODEL
import json,sys
from transformers import AutoTokenizer
t=AutoTokenizer.from_pretrained(sys.argv[1],local_files_only=True)
for n in range(5):
    p=json.load(open(f'w/p{n}.json')); o=[a for a,_ in json.load(open(f'w/o{n}.json'))]; x=t.encode(''.join(o),add_special_tokens=False)
    assert [t.decode([i]) for i in x]==o; json.dump(p+x[:-1],open(f'w/f{n}.json','w'))
