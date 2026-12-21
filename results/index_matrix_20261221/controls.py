"""Warm Q20 diagnostic on Citus. Never changes global planner settings."""
import csv
from measure import *
query=Path('queries.sql').read_text().splitlines()[19].replace('FROM hits ',f'FROM {schema}.col ')
for mode in ['default','force']:
    cmds=['BEGIN;',"SET LOCAL statement_timeout='600s';"]
    if mode=='force':cmds+=['SET LOCAL columnar.enable_custom_scan=off;','SET LOCAL enable_seqscan=off;']
    cmds+=['EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON, TIMING OFF) '+query,'\\echo TEST','\\timing on']
    cmds+=[query+'\n\\echo ROWS :ROW_COUNT']*12+['\\timing off','ROLLBACK;']
    output=sqlrun('\n'.join(cmds)+'\n')
    p,v=output.split('\nTEST\n')
    plan=json.loads(p)[0]
    vals=[float(x) for x in re.findall(r'Time: ([\d.]+) ms.*\nROWS 0\n',v)]
    assert len(vals)==12
    print(mode,vals)
    Path('q20_'+mode+'.json').write_text(json.dumps(dict(plan=plan,warmup=vals[:2],ms=vals[2:],query=query),indent=2))
