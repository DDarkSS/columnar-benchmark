"""100 positive key lookups in groups of 10. No concurrent other benchmarks."""
from measure import *
import csv
key_fields='counterid eventdate userid eventtime watchid'.split()
def select_keys():
    out=sqlrun(f"""SELECT {','.join(key_fields)},resolutionwidth FROM {schema}.heap
        TABLESAMPLE SYSTEM (0.15) REPEATABLE (4263)
        ORDER BY md5(watchid::text), {','.join(key_fields)} LIMIT 100;""")
    rows=[row.split('|') for row in out.splitlines()]
    assert len(rows)==len(set(tuple(r[:5]) for r in rows))==100
    return rows

def query(row,tbl):
    tests=[]
    for i,(field,value) in enumerate(zip(key_fields,row)):
        if i in (1,3):
            assert re.fullmatch(r"[0-9 :-]+",value)
            value=f"'{value}'"
        else: value=str(int(value))
        tests.append(field+'='+value)
    return f"SELECT resolutionwidth FROM {schema}.{tbl} WHERE "+' AND '.join(tests)+';'

def batch(keys,config):
    tbl,idx=config.split('_')
    change={'no':f'DROP INDEX {schema}.{tbl}_key;', 'bt':'', 'force':'SET LOCAL columnar.enable_custom_scan=off; SET LOCAL enable_seqscan=off;'}[idx]
    script=['BEGIN;', "SET LOCAL statement_timeout='600s';",change]
    for j,k in enumerate(keys):
        q=query(k,tbl)
        script+=['\\echo PLAN','EXPLAIN (FORMAT JSON) '+q,'\\echo DATA','\\timing on',q,'\\timing off']
    script+=['ROLLBACK;']
    chunks=sqlrun('\n'.join(script)+'\n').split('PLAN\n')[1:]
    assert len(chunks)==len(keys)
    results=[]
    for k,chunk in zip(keys,chunks):
        plan,res=chunk.split('\nDATA\n')
        p=json.loads(plan)[0]['Plan']
        line=re.fullmatch(r'(-?\d+)\nTime: ([0-9.]+) ms[^\n]*\n',res)
        if not line or line[1]!=k[5]: raise RuntimeError(res[:120])
        scans=[x for x in walk(p) if 'Scan' in x['Node Type']]
        scan=scans[-1]
        results.append(dict(ms=float(line[2]),answer=int(line[1]),access=scan.get('Custom Plan Provider',scan['Node Type']),index=scan.get('Index Name',''),plan=p))
    return results

if __name__=='__main__':
    folder=Path('points')
    folder.mkdir(exist_ok=True)
    keyfile=folder/'keys.csv'
    if not keyfile.exists():
        keys=select_keys()
        with keyfile.open('w') as f:
            w=csv.writer(f);w.writerow(key_fields+['resolutionwidth']);w.writerows(keys)
    else: keys=list(csv.reader(keyfile.open()))[1:]
    rng=random.Random(4263)
    configs=['heap_bt','heap_no','col_no','col_bt','col_force']
    for i in range(10):
        for pos,cfg in enumerate(rng.sample(configs,len(configs))):
            dest=folder/f'{i:02}_{cfg}.json'
            if dest.exists(): continue
            data=batch(keys[i*10:i*10+10],cfg)
            for j,row in enumerate(data):
                row.update(key=i*10+j+1,config=cfg,seq=50*i+10*pos+j+1)
            dest.write_text(json.dumps(data,ensure_ascii=False,indent=1))
            print(datetime.now(),i,cfg,round(sum(x['ms'] for x in data),1),flush=True)
    print('COMPLETE')
