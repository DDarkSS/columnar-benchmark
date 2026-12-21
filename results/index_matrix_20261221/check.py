from measure import *
from collections import Counter
from statistics import median,geometric_mean
import csv
def savecsv(name,rows):
    with open(name,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
configs=['heap_no','heap_bt','col_no','col_bt']
M={}
for path in sorted(Path('measures').glob('*.json')):
    r=json.loads(path.read_text())
    M[r['q'],r['config']]=r
def best(q,c):return min(M[q,c]['samples_ms'])
def scan(r):
    return ', '.join((a.get('Custom Plan Provider') or a['Node Type']) for a in walk(r['plan']['Plan']) if 'Scan' in a['Node Type'])
def points():
    data=[j for file in sorted(Path('points').glob('*.json')) for j in json.loads(file.read_text())]
    return sorted(data,key=lambda a:a['seq'])
def groups(rows):
    return {c:[a['ms'] for a in rows if a['config']==c] for c in configs+['col_force']}
def verify():
    assert len(M)==172
    raw=[]
    for q in range(1,44):
        checks=[]
        counts=[]
        for c in configs:
            r=M[q,c]
            assert len(r['samples_ms'])==2 and min(r['samples_ms'])>0
            p=r['plan']['Plan']
            assert not r['index'] or r['index']==[c.split('_')[0]+'_key'] and c.endswith('bt')
            if q<=7 or q==20:checks.extend(r['checks'])
            counts.extend(r['rows'])
            raw.append(dict(seq=r['seq'],q=q,config=c,rows=r['rows'][0],warm1_ms=r['samples_ms'][0],warm2_ms=r['samples_ms'][1],best_ms=best(q,c),scan=scan(r),index=','.join(r['index']),workers=sum(a.get('Workers Launched',0) for a in walk(p)),shared_hit=p.get('Shared Hit Blocks'),shared_read=p.get('Shared Read Blocks'),start=r['start'],end=r['end']))
        assert len(set(counts))==1,(q,counts)
        if checks: assert len(set(checks))==1,(q,checks)
    assert sorted(r['seq'] for r in raw)==list(range(1,173))
    savecsv('timings.csv',raw)
    savecsv('matrix_ms.csv',[dict(q=q,**{c:best(q,c) for c in configs},heap_index=bool(M[q,'heap_bt']['index']),col_index=bool(M[q,'col_bt']['index'])) for q in range(1,44)])
    for c in configs:
        series=[best(q,c) for q in range(1,44)]
        print(c,sum(series)/1000,geometric_mean(series),Counter(scan(M[q,c]) for q in range(1,44)))
    rows=points()
    if len(rows)==500:
        assert [r['seq'] for r in rows]==list(range(1,501))
        for k in range(1,101):
            assert len(set(r['answer'] for r in rows if r['key']==k))==1
        savecsv('point_ms.csv',[{k:v for k,v in r.items() if k!='plan'} for r in rows])
        for c,x in groups(rows).items():
            assert len(x)==100
            print(c,median(x),sorted(x)[94],Counter(r['access'] for r in rows if r['config']==c))
    else: print('point measurements',len(rows))
if __name__=='__main__':verify()
