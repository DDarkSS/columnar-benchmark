#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
pg(){ docker exec -i colbench-pg-1 psql -X -U postgres -d postgres -v ON_ERROR_STOP=1 "$@"; }
docker inspect colbench-pg-1 --format '{{.Image}} CPU={{.HostConfig.NanoCpus}} Memory={{.HostConfig.Memory}}'
pg <<'SQL'
SELECT version();
SELECT extname,extversion FROM pg_extension;
SELECT name,setting,unit FROM pg_settings WHERE name IN ('effective_cache_size','jit','maintenance_work_mem','max_parallel_workers','max_parallel_workers_per_gather','max_worker_processes','shared_buffers','work_mem','enable_seqscan','enable_indexscan','columnar.enable_custom_scan');
CREATE SCHEMA bench_idx_20261221;
SQL
for tbl in heap col; do
 if [[ "$tbl" == heap ]]; then am=heap; opts=""; freeze="WITH (FREEZE)"; else am=columnar; opts="WITH (columnar.compression = zstd)"; freeze=""; fi
 date
 { sed -e "s/^CREATE TABLE hits$/CREATE TABLE bench_idx_20261221.$tbl/" -e "s/^);$/) USING $am $opts;/" create_pg.sql
 cat <<SQL
\timing on
BEGIN;
TRUNCATE bench_idx_20261221.$tbl;
COPY bench_idx_20261221.$tbl FROM '/data/hits.tsv' $freeze;
COMMIT;
VACUUM ANALYZE bench_idx_20261221.$tbl;
CREATE INDEX ${tbl}_key ON bench_idx_20261221.$tbl USING btree (counterid,eventdate,userid,eventtime,watchid);
SELECT count(*) AS rows, sum(userid) AS sum_id, sum(resolutionwidth) AS sum_w, min(eventdate), max(eventdate) FROM bench_idx_20261221.$tbl;
SELECT pg_total_relation_size('bench_idx_20261221.$tbl') AS total_bytes,pg_relation_size('bench_idx_20261221.${tbl}_key') AS index_bytes;
SQL
 } | pg
done
date
