"""Validate answer files and recalculate the comparison. No server connection required."""
from complete import *
from itertools import combinations
from collections import defaultdict
allq=list(range(1,44))
num={4,28,29}
def writecsv(path,data):
    with open(path,'w',newline='') as out:
        w=csv.DictWriter(out,fieldnames=list(data[0]))
        w.writeheader();w.writerows(data)
def result(q,m):
    if q in num and m=='ch':return rows(q,m,'units')
    if q in to_fix: return rows(q,m,'ordered')
    return rows(q,m)
def grouped(modes,st):
    return [q for q in allq if status(q,modes)==st]
def sums():
    raw=list(csv.DictReader(open('baseline.csv')))
    assert len(raw)==516 and not any(r["error"] for r in raw)
    best={}
    for q in allq:
        for tag,sysname in zip(main,['heap','heap_serial','columnar','clickhouse']):
            vals=[D(r['seconds']) for r in raw if r['system']==sysname and int(r['query_no'])==q and int(r['run'])>1]
            assert len(vals)==2 and min(vals)>0
            best[q,tag]=min(vals)
    totals=[]
    for skip in [set(),{4},num,{q for q in allq if status(q,main) not in ('same','order')}]:
        line={'n':43-len(skip),'excluded':','.join(map(str,sorted(skip)))}
        line.update({m:sum(best[q,m] for q in allq if q not in skip) for m in main})
        totals.append(line)
    return totals
to_fix=to_order()
def check():
    assert len(list(Path('answers/original').glob('*/*.json')))==344
    prior=list(csv.DictReader(open('index_timings.csv')))
    assert len(prior)==172
    assert {(int(v['q']),v['config']) for v in prior}=={(q,m) for q in allq for m in extra}
    assert all(len(rows(int(v['q']),v['config']))==int(v['rows']) for v in prior)
    assert all(rows(1,m)==[('10000000',)] for m in allm)
    assert all(len(rows(30,m)[0])==90 for m in allm)
    assert all(rows(q,m)==[] for m in allm for q in [20,42])
    checks=[]; pairs=[]
    for q in allq:
        original=[rows(q,m) for m in allm]
        assert all(r is not None for r in original)
        assert len(set(map(len,original)))==1
        assert all(len(r)==len(original[0][0]) for data in original for r in data)
        for m in allm:
            if q in to_fix or (m=='ch' and q in num):
                location='ordered' if q in to_fix else 'units'
                stmt=json.loads(Path('answers',location,m,f'Q{q:02}.json').read_text())['sql']
                assert stmt==re.sub(r'FROM hits\b','FROM '+tables[m],fixed(q))
            assert result(q,m) is not None and len(result(q,m))==len(original[0])
        for a,b in combinations(allm,2):
            pairs.append(dict(q=q,first=a,second=b,original=classify(q,rows(q,a),rows(q,b)),after=classify(q,result(q,a),result(q,b))))
        control=worst([v['after'] for v in pairs if v['q']==q])
        checks.append(dict(q=q,rows=len(original[0]),main=status(q,main),appendix_e=status(q,extra),all8=status(q,allm),check='order_by' if q in to_fix else 'int128' if q==4 else 'lengthUTF8' if q in (28,29) else 'original',after=control))
    exact=[rows(4,m,'exact') for m in allm]
    assert all(a==[('25131007489380998843148972','10000000')] for a in exact)
    for m in allm:
        assert same(4,result(4,m)[0],(str(D(exact[0][0][0])/D(10000000)),))
    for m in allm:
        for n in (32,33):
            assert [r[2] for r in rows(n,m)]==['1']*10
    assert len(pairs)==1204
    for group in (main,extra,allm):
        print_status(group)
    print('controlled',to_fix)
    print('after',Counter(s['after'] for s in checks))
    print('review',[(s['q'],s['after']) for s in checks if s['after']!='same'])
    writecsv('comparison.csv',checks);writecsv('pairs.csv',pairs);writecsv('times_seconds.csv',sums())
    print('original queries',len(checks),'outputs',len(allq)*len(allm),'pairs',len(pairs))
    print('Additional comparisons:',sums())
if __name__=='__main__':check()
