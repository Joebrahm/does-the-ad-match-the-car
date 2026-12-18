import json,re,sys,random,collections,urllib.request
S=json.load(open(sys.argv[1]))
tot=collections.Counter();bad=collections.Counter();ex=collections.defaultdict(list)
def scrub(t): return re.sub(r'\+?\(?\d{3}\)?[\s.\-]*\d{3}[\s.\-]*\d{4}','[phone]',t)
def chk(name,claim,truth,d,m):
    if claim and truth:
        tot[name]+=1
        if claim!=truth:
            bad[name]+=1
            ex[name].append((claim,truth,scrub(d[max(0,m.start()-70):m.end()+70]).replace('\n',' ')))
for v,o in S.items():
    l,x=o['listing'],o['vin'] or {};d=l['description']
    dt=x.get('DriveType','').lower()
    truth='4wd' if re.search('4wd|4x4|awd|all-wheel',dt) else ('2wd' if re.search('fwd|rwd|front|rear|4x2',dt) else '')
    m=re.search(r'\b(4x4|4wd|awd|all[- ]wheel drive|fwd|front[- ]wheel drive|rwd|rear[- ]wheel drive)\b',d,re.I)
    if m: chk('drive','4wd' if re.match('4|awd|all',m[1],re.I) else '2wd',truth,d,m)
    m=re.search(r'\bv[- ]?(6|8)\b',d,re.I)
    if m: chk('cylinders',m[1],x.get('EngineCylinders',''),d,m)
    m=re.search(r'\b([\d]{1,3}(?:,\d{3}|k))\s*(?:original\s+|actual\s+)?miles\b',d,re.I)
    if m and l['odometer']:
        c=int(m[1].lower().replace(',','').replace('k','000'));o_=float(l['odometer'])
        tot['miles']+=1
        if abs(c-o_)>max(2000,.05*o_): bad['miles']+=1; ex['miles'].append((c,o_,scrub(d[max(0,m.start()-70):m.end()+70]).replace('\n',' ')))
print('flagged/claims:',{k:f'{bad[k]}/{tot[k]}' for k in tot})
random.seed(1)
for k,e in ex.items():
    print('\n==',k)
    for r in random.sample(e,min(5,len(e))): print(r)
L=[len(o['listing']['description']) for o in S.values()]
print('median desc chars',sorted(L)[len(L)//2],'distinct first-200',len({o['listing']['description'][:200] for o in S.values()}))
