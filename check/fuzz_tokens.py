"""Compares the tokens of many random texts with those of the `tokenizers` library. Seed 0 adds a text for every character.

Run: python check/fuzz_tokens.py MODEL_DIR SEED WORK_DIR
"""
import json,random,subprocess,sys
from tokenizers import Tokenizer
M,seed=sys.argv[1],int(sys.argv[2]); r=random.Random(seed)
t=Tokenizer.from_file(M+'/tokenizer.json'); t.encode_special_tokens=True
allc=[c for c in range(0x110000) if not 0xD800<=c<0xE000]
known=[c for c in allc if c<0x3400 or 0xA000<=c<0xAC00 or 0xF900<=c<0x20000]
pool=["'s","'T","'re","'ſ","'LL"," ","  ","\n","\r\n","\t","/","//","'","a","B","ab","AB","ǅ","ʰ","語","\u0301","1","٣","!","?","\u00a0","🙂","é","<|end_message|>"]
out=[]
for i in range(60000):
    n=r.randint(1,24); m=i%4
    if m==0: s="".join(chr(r.choice(known)) for _ in range(n))
    elif m==1: s="".join(r.choice(pool) for _ in range(n))
    elif m==2: s="".join(chr(r.choice(allc)) if r.random()<.2 else r.choice(pool) for _ in range(n))
    else: s="".join(chr(r.randint(0,0x24f)) for _ in range(n))
    out.append(s)
if seed==0:
    for i in range(0,len(known),1): out.append("a"+chr(known[i])+"B"+chr(known[i])+" ")
f=f"{sys.argv[3]}/fz{seed}.json"; json.dump(out,open(f,'w'),ensure_ascii=False)
got=[json.loads(l) for l in subprocess.run(['./mlx-blood','tokenize',M,f],capture_output=True,text=True,check=True).stdout.splitlines()]
want=[e.ids for e in t.encode_batch(out,add_special_tokens=False)]
bad=[(s,g,w) for s,g,w in zip(out,got,want) if g!=w]
print(seed,len(out),len(got),"different",len(bad)); [print(repr(b[0]),b[1],b[2]) for b in bad[:5]]
