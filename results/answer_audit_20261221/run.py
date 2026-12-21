"""Fetch CSV rows, keeping duplicates, order, empty outputs and all selected fields."""
import subprocess, csv, re, io, sys, json, os, datetime, pathlib, time
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
pg=['docker','exec','-i','colbench-pg-1','psql','-Xqt','--csv','-U','postgres','-d','postgres','-v','ON_ERROR_STOP=1']
ch=['docker','exec','-i','colbench-ch-1','clickhouse-client','--max_threads=4','--use_query_cache=0','--use_query_condition_cache=0','--format=CSV','--query']
queries=Path('queries.sql').read_text().strip().splitlines()
assert len(queries)==43
tables={'heap':'public.hits_heap','serial':'public.hits_heap','citus':'public.hits_columnar','ch':'check_answers_20261221','heap_no':'verify_20261221.heap','heap_bt':'verify_20261221.heap','col_no':'verify_20261221.col','col_bt':'verify_20261221.col'}
def run(mode,q,statement,series='original'):
    dest=Path('answers')/series/mode/f'Q{q:02}.json'
    if dest.exists():return
    dest.parent.mkdir(parents=True,exist_ok=True)
    print(datetime.datetime.now().isoformat(timespec='seconds'),series,mode,q,flush=True)
    sql=re.sub(r'FROM hits\b','FROM '+tables[mode],statement)
    assert 'FROM '+tables[mode] in sql
    if mode=='ch':
        proc=subprocess.run(ch+[sql],capture_output=True,timeout=900)
    else:
        prefix="BEGIN; SET LOCAL statement_timeout='750s';"
        if mode=='serial':prefix+="SET LOCAL max_parallel_workers_per_gather=0;"
        if mode.endswith('_no'):prefix+=f"DROP INDEX {tables[mode]}_key;"
        proc=subprocess.run(pg,input=(prefix+'\n'+sql+'\nROLLBACK;\n').encode(),capture_output=True,timeout=900)
    if proc.returncode: raise RuntimeError(proc.stderr.decode()[:850])
    txt=proc.stdout.decode()
    rows=list(csv.reader(io.StringIO(txt,newline=''),strict=True))
    assert all(len(r)==len(rows[0]) for r in rows)
    if q==24: assert len(rows[0])==105
    tmp=dest.with_suffix('.tmp')
    tmp.write_text(json.dumps({'sql':sql,'rows':rows},ensure_ascii=False))
    tmp.rename(dest)
if __name__=='__main__':
    for mode in sys.argv[1:]:
        for n in [28,29,24,25,18,32,33]+[n for n in range(1,44) if n not in {28,29,24,25,18,32,33}]:
            run(mode,n,queries[n-1])
    print('COMPLETE',sys.argv[1:])
