#!/bin/bash
set -euo pipefail
ch(){ docker exec -i colbench-ch-1 clickhouse-client "$@"; }
ch -q 'SELECT timezone(),version(),count() FROM hits'
sed 's/^CREATE OR REPLACE TABLE hits$/CREATE TABLE check_answers_20261221/' create_ch.sql | ch
docker exec colbench-ch-1 sh -c "clickhouse-client --query 'INSERT INTO check_answers_20261221 FORMAT TSV' < /data/hits.tsv"
ch -q 'SELECT count(),sum(toInt128(UserID)),sum(ResolutionWidth),min(EventDate),max(EventDate), avg(UserID),avg(toInt128(UserID)) FROM check_answers_20261221'
