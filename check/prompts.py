import json,subprocess,sys,urllib.request
M,S,B=sys.argv[1:4]  # model directory, work directory, llama.blood checkout with a built blood_cpp
P=["Name three rivers in India.","Write a Python function that returns the n-th Fibonacci number.","Erkläre in zwei Sätzen, warum der Himmel blau ist.","What is 17 * 23? Answer with the number only.","Write a haiku about autumn rain."]
json.dump([{"messages":[{"role":"user","content":p,"thinking":"","name":"","calls":[]}],"tools":"","effort":"none"} for p in P],open(S+'/w/chats.json','w'))
o=subprocess.run([B+'/blood_cpp','tokenize',M,S+'/w/chats.json','--inkling','--chats'],capture_output=True,text=True,cwd=B).stdout
ids=[json.loads(l) for l in o.strip().splitlines()]; assert len(ids)==5,o
for n,(p,i) in enumerate(zip(P,ids)):
    json.dump(i,open(f'{S}/w/p{n}.json','w')); runs=[]
    for _ in range(2):
        q=json.dumps({"model":"inkling-2-mini","stream":False,"think":False,"logprobs":True,"top_logprobs":2,"options":{"temperature":0,"num_predict":32},"messages":[{"role":"user","content":p}]}).encode()
        d=json.load(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:11434/api/chat',q))); runs.append(d)
    a,b=[[x['token'] for x in d['logprobs']] for d in runs]; assert d['prompt_eval_count']+0==len(i),(d['prompt_eval_count'],len(i))
    json.dump([(x['token'],x['top_logprobs'][0]['logprob']-x['top_logprobs'][1]['logprob']) for x in runs[0]['logprobs']],open(f'{S}/w/o{n}.json','w'))
    print(n,len(i),'prompt tokens, Ollama repeats itself:',a==b,len(a),'tokens', round(d['eval_count']/d['eval_duration']*1e9,1),'tok/s', repr(''.join(a))[:150])
