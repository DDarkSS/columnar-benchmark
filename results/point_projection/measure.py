"""Run with python3 measure.py pg, pg-index or ch on the colbench stand.
Start only the corresponding original container. CSV goes to stdout, plans to stderr.
"""
import csv
import random
import re
import subprocess
import sys

KEY = ("CounterID = 4263 AND EventDate = '2013-07-22' "
       "AND UserID = 92167385380867747 AND EventTime = '2013-07-22 15:44:20' "
       "AND WatchID = 7365193530347883502")
COLUMNS = 'CounterID, EventDate, UserID, EventTime, WatchID'
FIELDS = {'one': 'ResolutionWidth', 'all': '*'}
pg = ['docker', 'exec', '-i', 'colbench-pg-1', 'psql', '-XqAt',
      '-U', 'postgres', '-v', 'ON_ERROR_STOP=1']
ch = ['docker', 'exec', '-i', 'colbench-ch-1', 'clickhouse-client',
      '--max_threads=4', '--use_query_cache=0', '--use_query_condition_cache=0']

def run(command, sql):
    return subprocess.run(command, input=sql, text=True, capture_output=True, check=True)

def schedule():
    rng = random.Random(4263)
    for pair in range(-2, 20):
        order = list(FIELDS)
        rng.shuffle(order)
        for field in order:
            yield pair, field

def query(table, field):
    return f'SELECT {FIELDS[field]} FROM {table} WHERE {KEY}'

def check(command, table):
    result = run(command, f'SELECT ResolutionWidth FROM {table} WHERE {KEY};')
    if result.stdout.strip() != '1996':
        raise ValueError(f'Expected one result equal to 1996 in {table}')

def postgres(system, table, indexed=False, prefer_index=False):
    check(pg, table)
    sql = ['BEGIN;']
    if indexed:
        sql.append(f'CREATE INDEX point_projection_test_idx ON {table} USING btree ({COLUMNS});')
    if prefer_index:
        sql.extend(['SET LOCAL columnar.enable_custom_scan = off;', 'SET LOCAL enable_seqscan = off;'])
    for field in FIELDS:
        sql.extend([f'\\echo PLAN {field}', 'EXPLAIN (ANALYZE, BUFFERS) ' + query(table, field) + ';'])
    sql.extend(['\\echo ENDPLANS', '\\timing on', '\\o /dev/null'])
    for pair, field in schedule():
        sql.extend([f'\\echo SAMPLE {pair} {field}', query(table, field) + ';'])
    sql.extend(['\\timing off', 'ROLLBACK;'])
    out = run(pg, '\n'.join(sql)).stdout
    plans, times = out.split('ENDPLANS')
    print(system, plans, file=sys.stderr)
    samples = re.findall(r'SAMPLE (-?\d+) (one|all)\s+Time: ([\d.]+) ms', times)
    if len(samples) != 44:
        raise ValueError(f'Missing samples for {system}')
    for pair, field, ms in samples:
        if int(pair) >= 0:
            writer.writerow([system, int(pair) + 1, field, ms])

def clickhouse():
    table = 'hits'
    check(ch, table)
    for field in FIELDS:
        print(run(ch, 'EXPLAIN indexes=1 ' + query(table, field)).stdout, file=sys.stderr)
    for pair, field in schedule():
        out = run(ch + ['--time', '--format=Null'], query(table, field))
        if pair >= 0:
            writer.writerow(['MergeTree', pair + 1, field, float(out.stderr.strip()) * 1000])

if __name__ == '__main__':
    writer = csv.writer(sys.stdout)
    writer.writerow(['system', 'pair', 'projection', 'ms'])
    if sys.argv[1:] == ['pg']:
        postgres('heap', 'hits_heap')
        postgres('Citus', 'hits_columnar')
        postgres('Citus B-tree', 'hits_columnar', indexed=True)
    elif sys.argv[1:] == ['pg-index']:
        postgres('Citus prefer index', 'hits_columnar', indexed=True, prefer_index=True)
    elif sys.argv[1:] == ['ch']:
        clickhouse()
    else:
        sys.exit('Usage: measure.py pg|pg-index|ch')
