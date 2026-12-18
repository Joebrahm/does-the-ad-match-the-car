import csv,sys,re,json,random,collections,urllib.request,urllib.parse
csv.field_size_limit(10**9)
path=sys.argv[1]
VIN=re.compile(r'^[A-HJ-NPR-Z0-9]{17}$')
T={c:int(v) for c,v in zip("123456789",range(1,10))}
T.update(dict(zip("ABCDEFGHJKLMNPRSTUVWXYZ",[1,2,3,4,5,6,7,8,1,2,3,4,5,7,9,2,3,4,5,6,7,8,9])));T['0']=0
W=[8,7,6,5,4,3,2,10,0,9,8,7,6,5,4,3,2]
def ok(v):
    r=sum(T[c]*w for c,w in zip(v,W))%11
    return v[8]==('X' if r==10 else str(r))
n=0;c=collections.Counter();seen={};cols=None
for row in csv.DictReader(open(path,encoding='utf-8',errors='replace')):
    n+=1;cols=cols or list(row)
    for k,v in row.items():
        if v: c[k]+=1
    v=row['VIN'].strip().upper()
    if VIN.match(v) and len(row['description'])>200:
        c['_vin_desc']+=1
        if ok(v):
            c['_checksum_ok']+=1
            seen.setdefault(v,row)
print('rows',n);print('columns',cols)
print('fill%',{k:round(100*c[k]/n) for k in cols})
print('17-char VIN + desc>200:',c['_vin_desc'],'checksum ok:',c['_checksum_ok'],'unique:',len(seen))
random.seed(365);S=random.sample(list(seen),500)
res={}
for i in range(0,500,50):
    data=urllib.parse.urlencode({'format':'json','data':';'.join(S[i:i+50])}).encode()
    for r in json.load(urllib.request.urlopen('https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVINValuesBatch/',data,timeout=90))['Results']:
        res[r['VIN']]=r
json.dump({v:{'listing':{k:seen[v][k] for k in ('year','manufacturer','model','drive','fuel','cylinders','transmission','type','odometer','price','description')},'vin':res.get(v)} for v in S},open('sample500.json','w'))
m=collections.Counter();tot=collections.Counter();ex=collections.defaultdict(list)
norm=lambda s:re.sub(r'[^a-z0-9]','',s.lower())
def drv(s):
    s=s.lower()
    if '4wd' in s or '4x4' in s or 'awd' in s or 'all-wheel' in s: return '4wd'
    if 'fwd' in s or 'front' in s: return '2wd'
    if 'rwd' in s or 'rear' in s or '4x2' in s: return '2wd'
for v in S:
    l=seen[v];d=res.get(v,{})
    def cmp(name,a,b):
        if a and b:
            tot[name]+=1
            if a!=b: m[name]+=1; ex[name].append((a,b))
    cmp('year',l['year'].split('.')[0],d.get('ModelYear',''))
    mk=norm(d.get('Make',''));lm=norm(l['manufacturer'])
    cmp('make',lm,mk if not(lm and mk and (lm in mk or mk in lm)) else lm)
    cmp('drive',drv(l['drive']),drv(d.get('DriveType','')))
    cmp('cylinders',re.sub(r'\D','',l['cylinders']),d.get('EngineCylinders',''))
    f=d.get('FuelTypePrimary','').lower();lf=l['fuel']
    if lf in('gas','diesel'): cmp('fuel',lf,'gas' if 'gasoline' in f else ('diesel' if 'diesel' in f else ''))
print('mismatch / comparable:',{k:f'{m[k]}/{tot[k]}' for k in tot})
print('examples',{k:v[:5] for k,v in ex.items()})
print('decoded with Trim:',sum(bool(res.get(v,{}).get('Trim')) for v in S),'/500')
