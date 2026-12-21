#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
pg(){ docker exec -i colbench-pg-1 psql -X -U postgres -d postgres -v ON_ERROR_STOP=1 "$@"; }
docker inspect colbench-pg-1 --format '{{.Image}} CPU={{.HostConfig.NanoCpus}} Memory={{.HostConfig.Memory}}'
pg <<'SQL'
SELECT version();
SELECT extname,extversion FROM pg_extension;
SELECT name,setting,unit FROM pg_settings WHERE name IN ('effective_cache_size','jit','maintenance_work_mem','max_parallel_workers','max_parallel_workers_per_gather','max_worker_processes','shared_buffers','work_mem','enable_seqscan','enable_indexscan','columnar.enable_custom_scan');
CREATE SCHEMA verify_20261221;
SQL
for tbl in heap col; do
 if [[ "$tbl" == heap ]]; then am=heap; opts=""; freeze="WITH (FREEZE)"; else am=columnar; opts="WITH (columnar.compression = zstd)"; freeze=""; fi
 date
 { sed -e "s/^CREATE TABLE hits$/CREATE TABLE verify_20261221.$tbl/" -e "s/^);$/) USING $am $opts;/" create_pg.sql
 cat <<SQL
\timing on
BEGIN;
TRUNCATE verify_20261221.$tbl;
COPY verify_20261221.$tbl FROM '/data/hits.tsv' $freeze;
COMMIT;
VACUUM ANALYZE verify_20261221.$tbl;
CREATE INDEX ${tbl}_key ON verify_20261221.$tbl USING btree (counterid,eventdate,userid,eventtime,watchid);
SELECT count(*) AS rows, sum(userid) AS sum_id, sum(resolutionwidth) AS sum_w, min(eventdate), max(eventdate) FROM verify_20261221.$tbl;
SELECT pg_total_relation_size('verify_20261221.$tbl') AS total_bytes,pg_relation_size('verify_20261221.${tbl}_key') AS index_bytes;
SQL
 } | pg
done
date
pg <<'SQL'
SELECT datcollate, datctype FROM pg_database WHERE datname=current_database();
SHOW timezone;
SELECT count(*),sum(userid),sum(resolutionwidth),min(eventdate),max(eventdate) FROM public.hits_heap;
SELECT count(*),sum(userid),sum(resolutionwidth),min(eventdate),max(eventdate) FROM public.hits_columnar;
SELECT indexdef FROM pg_indexes WHERE tablename IN ('hits_heap','hits_columnar');
SQL
