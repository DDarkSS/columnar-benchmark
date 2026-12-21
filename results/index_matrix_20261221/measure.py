"""Independent four-way warm comparison, after prepare.sh. Resume by skipping completed files."""
import json, re, random, subprocess, time, sys
from pathlib import Path
from datetime import datetime
import os
os.chdir(Path(__file__).resolve().parent)
schema='bench_idx_20261221'
pg=['docker','exec','-i','colbench-pg-1','psql','-XqAt','-U','postgres','-d','postgres','-v','ON_ERROR_STOP=1']
def sqlrun(sql):
    v=subprocess.run(pg,input=sql,text=True,capture_output=True)
    if v.returncode:
        raise RuntimeError(v.stderr[-1200:])
    return v.stdout

def walk(node):
    yield node
    for child in node.get('Plans',[]): yield from walk(child)

def bench(n,config,statement):
    tbl,idx=config.split('_')
    query=statement.replace('FROM hits ',f'FROM {schema}.{tbl} ').replace('FROM hits;',f'FROM {schema}.{tbl};')
    assert f'FROM {schema}.{tbl}' in query
    drop='' if idx=='bt' else f'DROP INDEX {schema}.{tbl}_key;'
    command=f"""BEGIN;
SET LOCAL statement_timeout='600s';
{drop}
SELECT count(*) FROM pg_indexes WHERE schemaname='{schema}' AND tablename='{tbl}';
EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON) {query}
\\echo START
\\timing on
{query}
\\echo END :ROW_COUNT
{query}
\\echo END :ROW_COUNT
\\timing off
ROLLBACK;
"""
    raw=sqlrun(command)
    flag,rest=raw.split('\n',1)
    assert int(flag)==int(idx=='bt'),flag
    plan,observations=rest.split('\nSTART\n')
    data=json.loads(plan)[0]
    matches=re.findall(r'^(.*?)^Time: ([0-9.]+) ms[^\n]*\nEND (\d+)\n',observations,re.M|re.S)
    if len(matches)!=2: raise ValueError(repr(observations[-350:]))
    for values,ms,count in matches:
        assert int(count)==data['Plan']['Actual Rows'],(count,data['Plan']['Actual Rows'])
    nodes=list(walk(data['Plan']))
    return dict(q=n,config=config,query=query,plan=data,rows=[int(x[2]) for x in matches],
                index=[a['Index Name'] for a in nodes if 'Index Name' in a],
                samples_ms=[float(x[1]) for x in matches],
                checks=[x[0].strip() for x in matches] if n<=7 or n==20 else None)

if __name__=='__main__':
    root=Path('measures')
    root.mkdir(exist_ok=True)
    assert sqlrun(f"SELECT count(*) FROM pg_indexes WHERE schemaname='{schema}' AND indexname IN ('heap_key','col_key');").strip()=='2'
    queries=Path('queries.sql').read_text().strip().splitlines()
    assert len(queries)==43
    configs=['heap_no','heap_bt','col_no','col_bt']
    rng=random.Random(20261221)
    jobs=[]
    for n in [20,37,41,2,24]+[q for q in range(1,44) if q not in {20,37,41,2,24}]:
        order=rng.sample(configs,k=4)
        for config in order: jobs.append((n,config))
    for j,(n,config) in enumerate(jobs,1):
        dest=root/f'q{n:02d}_{config}.json'
        if dest.exists(): continue
        before=datetime.now().astimezone().isoformat(timespec='seconds')
        print(before,j,'Q'+str(n),config,flush=True)
        result=bench(n,config,queries[n-1])
        result.update(seq=j,start=before,end=datetime.now().astimezone().isoformat(timespec='seconds'))
        temp=dest.with_suffix('.tmp')
        temp.write_text(json.dumps(result,ensure_ascii=False,indent=2))
        temp.rename(dest)
        print(result['samples_ms'],result['index'],result['rows'],flush=True)
    print('COMPLETE')
