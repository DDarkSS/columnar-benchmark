"""Verify and summarize the completed matrix, point and Q20 diagnostics."""
from check import *
verify()
series=points()
assert len(series)==500
source=Path('queries.sql').read_text().splitlines()
assert len(source)==43
for (q,c),r in M.items():
    t=c.split('_')[0]
    assert r['query']==re.sub(r'FROM hits(?=[ ;])','FROM '+schema+'.'+t,source[q-1])
    assert r['plan']['Plan']['Actual Rows']==r['rows'][0]==r['rows'][1]
    assert all(a.get('Relation Name',t)==t for a in walk(r['plan']['Plan']))
    assert r['plan']['Execution Time']>0
    assert r['config']==c
for c in configs:
    assert len([1 for q,t in M if t==c])==43
expected=list(csv.DictReader(open('points/keys.csv')))
assert len(set(tuple(list(row.values())[:5]) for row in expected))==len(expected)==100
assert len({(a['config'],a['key']) for a in series})==500
for r in series:
    assert r['answer']==int(expected[r['key']-1]['resolutionwidth']) and r['ms']>0
    if r['config'].endswith('no'):assert not r['index']
    if r['config']=='col_force':assert r['index']=='col_key'
for mode in ['default','force']:
    r=json.loads(Path('q20_'+mode+'.json').read_text())
    assert r['query']==M[20,'col_bt']['query']
    assert r['plan']['Plan']['Actual Rows']==0 and len(r['ms'])==10 and min(r['ms'])>0
    print('Q20 controlled',mode,scan(r),median(r['ms']))
summary=[]
for c in configs:
    hasidx=[q for q in range(1,44) if M[q,c]['index']]
    print('B-tree',c,hasidx)
    for label,scope in [('all',range(1,44)),('except_Q29',[i for i in range(1,44) if i!=29])]:
        t=[best(q,c) for q in scope]
        summary.append(dict(config=c,scope=label,queries=len(t),btree_plans=len(set(hasidx)&set(scope)),total_s=round(sum(t)/1000,6),geomean_ms=round(geometric_mean(t),4),sum_repeat1_s=round(sum(M[i,c]['samples_ms'][0] for i in scope)/1000,6),sum_repeat2_s=round(sum(M[i,c]['samples_ms'][1] for i in scope)/1000,6)))
savecsv('summary.csv',summary)
savecsv('point_summary.csv',[dict(config=c,n=len(t),median_ms=round(median(t),5),p95_ms=sorted(t)[94],btree_plans=sum(1 for x in series if x['config']==c and x['index'])) for c,t in groups(series).items()])
print('OK: 172 query plans, 344 timed runs, 500 lookups, 20 Q20 control measurements')
