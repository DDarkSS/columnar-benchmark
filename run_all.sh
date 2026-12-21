#!/usr/bin/env bash
# ClickBench (первые ROWS строк): PostgreSQL heap vs Citus columnar vs ClickHouse MergeTree.
# Запуск: ./run_all.sh [этап ...]; без аргументов — download pg ch charts.
# Этапы: download | pg (= pg_load pg_queries pg_serial pg_extra pg_explain + остановка) |
#        ch (= ch_load ch_queries ch_extra + остановка) | charts | stop | selftest
# Совместим с bash 3.2 (macOS).
set -euo pipefail
export LC_ALL=C
cd "$(dirname "$0")"
exec </dev/null   # ни одна команда не должна случайно читать stdin скрипта

ROWS=${ROWS:-10000000}
export CPUS=${CPUS:-4}   # тот же лимит читает docker-compose.yml
case $CPUS in ''|*[!0-9]*) echo "CPUS должно быть целым числом" >&2; exit 1 ;; esac
URL=https://datasets.clickhouse.com/hits_compatible/hits.tsv.gz
TSV=data/hits.tsv
R=results
TAB=$(printf '\t')
PK="CounterID, EventDate, UserID, EventTime, WatchID"   # PK из ClickBench (= ORDER BY в ClickHouse)
QH="system,query_no,run,seconds,note,error"
XH="system,query,run,seconds,note,error"
LH="system,metric,value"

mkdir -p "$R/explain"
exec > >(tee -a "$R/run.log") 2>&1

log() { printf '%s %s\n' "$(date '+%F %T')" "$*" >&2; }
die() { log "ОШИБКА: $*"; exit 1; }
dc() { docker compose --progress quiet "$@"; }
pg_sql() { dc exec -T pg psql -X -q -At -v ON_ERROR_STOP=1 -U postgres "$@"; }
ch_sql() { dc exec -T ch clickhouse-client "$@"; }

# 43 запроса ClickBench, по одному на строку
Q=()
while IFS= read -r line; do Q+=("$line"); done < sql/queries.sql

# ---------- разбор времени, измеренного клиентом внутри контейнера ----------

# psql \timing: сумма всех строк «Time: N ms» (несколько — если в скрипте несколько операторов)
pg_secs() {
  awk '/^Time: [0-9]+[.,][0-9]+ ms/ { v = $2; sub(",", ".", v); s += v; n++ }
       END { if (!n) exit 1; printf "%.6f\n", s / 1000 }'
}
# clickhouse-client --time: в пакетном режиме печатает секунды (3 знака, шаг 1 мс) отдельной строкой в stderr
ch_secs() {
  awk '/^[0-9]+(\.[0-9]+)?([eE][-+]?[0-9]+)?$/ { v = $0; n++ }
       END { if (!n) exit 1; printf "%.6f\n", v }'
}
secs() { case $1 in clickhouse) ch_secs ;; *) pg_secs ;; esac; }

# ---------- CSV ----------

reset_rows() {  # файл заголовок система: создать файл или удалить строки системы
  if [ -s "$1" ]; then grep -v "^$3," "$1" > "$1.tmp" || true; mv "$1.tmp" "$1"; else echo "$2" > "$1"; fi
}
csv() {  # файл поле...: дописать строку с CSV-экранированием
  local f=$1 line="" x; shift
  for x in "$@"; do
    case $x in *[\",]*) x="\"$(printf '%s' "$x" | sed 's/"/""/g')\"" ;; esac
    line="$line,$x"
  done
  echo "${line#,}" >> "$f"
}

# ---------- SQL ----------

qsql() {  # система запрос: запрос ClickBench к таблице нужной системы
  case $1 in
    clickhouse) printf '%s\n' "$2" ;;
    *) printf '%s\n' "$2" | sed -E "s/FROM hits([ ;])/FROM hits_$1\1/" ;;
  esac
}
pgq() { printf '\\timing on\n%s\n' "$1"; }   # обычный запрос с замером в psql

ddl() {  # heap|columnar: DDL ClickBench (sql/create_pg.sql без изменений) под имя таблицы
  if [ "$1" = heap ]; then
    sed 's/^CREATE TABLE hits$/CREATE TABLE hits_heap/' sql/create_pg.sql
  else
    sed -e 's/^CREATE TABLE hits$/CREATE TABLE hits_columnar/' -e 's/^);$/) USING columnar;/' sql/create_pg.sql
  fi
}

# Ключ реальной строки: самая маленькая группа (CounterID, EventDate) с >= 100 строками,
# первые 3 строки в порядке PK. Синтаксис общий для PostgreSQL и ClickHouse.
key_sql() {
  echo "SELECT $PK FROM $1 WHERE (CounterID, EventDate) IN (SELECT CounterID, EventDate FROM $1" \
       "GROUP BY CounterID, EventDate HAVING COUNT(*) >= 100 ORDER BY COUNT(*), CounterID, EventDate LIMIT 1)" \
       "ORDER BY UserID, EventTime, WatchID LIMIT 3;"
}
cond() {  # строка ключа (TSV) -> условие WHERE по всем столбцам PK
  local c d u t w
  IFS=$TAB read -r c d u t w <<< "$1"
  echo "CounterID = $c AND EventDate = '$d' AND UserID = $u AND EventTime = '$t' AND WatchID = $w"
}

# ---------- контейнеры ----------

svc() { case $1 in clickhouse) echo ch ;; *) echo pg ;; esac; }

ready() {  # дождаться готовности СУБД
  local i
  for i in $(seq 600); do
    case $1 in
      # по TCP: временный сервер initdb слушает только сокет, так что ждём настоящий
      pg) dc exec -T pg pg_isready -q -h 127.0.0.1 -U postgres >/dev/null 2>&1 && return 0 ;;
      ch) ch_sql -q 'SELECT 1' >/dev/null 2>&1 && return 0 ;;
    esac
    sleep 1
  done
  die "$1 не стал доступен за 10 минут"
}

env_info() {  # параметры окружения для отчёта
  local c
  c=$(dc ps -q "$1")
  date '+%F %T'
  docker version -f 'docker server {{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}'
  docker info -f 'VM: {{.NCPU}} CPU, {{.MemTotal}} B RAM, {{.OperatingSystem}}, kernel {{.KernelVersion}}'
  docker inspect -f 'image {{.Config.Image}} ({{.Image}}); NanoCpus={{.HostConfig.NanoCpus}} Memory={{.HostConfig.Memory}}' "$c"
  if [ "$1" = pg ]; then
    pg_sql -c "SELECT version()"
    pg_sql -c "SELECT extname || ' ' || extversion FROM pg_extension ORDER BY 1"
    pg_sql -c "SELECT name || ' = ' || current_setting(name) FROM pg_settings WHERE name IN ('shared_buffers', 'effective_cache_size', 'work_mem', 'maintenance_work_mem', 'max_parallel_workers_per_gather', 'max_parallel_workers', 'max_worker_processes', 'max_wal_size', 'shared_preload_libraries', 'jit') ORDER BY 1"
  else
    ch_sql -q "SELECT version()"
    ch_sql -q "SELECT name, value FROM system.settings WHERE name IN ('max_threads', 'max_memory_usage')"
    ch_sql -q "SELECT name, value FROM system.server_settings WHERE name IN ('max_server_memory_usage', 'async_load_databases')"
    ch_sql -q "SELECT metric, value FROM system.asynchronous_metrics WHERE metric LIKE 'CGroup%' ORDER BY 1"
  fi
}

up() {  # pg|ch: остановить другую СУБД, запустить эту, проверить архитектуру образа
  local other=pg c ia sa
  [ "$1" = pg ] && other=ch
  dc stop "$other" || true
  [ -z "$(dc ps -q "$other")" ] || die "не удалось остановить $other"
  mkdir -p data
  [ -n "$(dc ps -aq "$1")" ] || docker compose --progress plain pull "$1"
  dc up -d "$1"
  c=$(dc ps -q "$1")
  ia=$(docker inspect -f '{{.Image}}' "$c" | xargs docker image inspect -f '{{.Architecture}}')
  sa=$(docker version -f '{{.Server.Arch}}')
  # без этой проверки Docker молча запустил бы amd64-образ в эмуляции и исказил бы замеры
  [ "$ia" = "$sa" ] || { dc stop "$1"; die "образ $1 собран под $ia, а Docker работает на $sa"; }
  ready "$1"
  [ "$1" = ch ] || pg_sql -c "CREATE EXTENSION IF NOT EXISTS citus_columnar" >/dev/null
  env_info "$1" > "$R/env_$1.txt" || log "ВНИМАНИЕ: env_$1.txt записан не полностью"
  log "$1 запущен ($ia)"
}

COLD_NOTE=""
cold() {  # перед холодным прогоном: остановка контейнера, сброс page cache ВМ Docker, запуск
  local id
  id=$(docker inspect -f '{{.Image}}' "$(dc ps -aq "$1")")
  dc stop "$1"
  # одноразовый привилегированный контейнер из того же образа (ничего не скачивается)
  if docker run --rm --privileged --network none --entrypoint sh "$id" \
       -c 'sync && echo 3 > /proc/sys/vm/drop_caches' >/dev/null 2>&1; then
    COLD_NOTE=""
  else
    COLD_NOTE=no_drop_caches
    log "ВНИМАНИЕ: не удалось сбросить page cache — холодный прогон без сброса"
  fi
  dc start "$1"
  ready "$1"
}

# ---------- замеры ----------

client() {  # система SQL-скрипт: выполнить в контейнере, вывод клиента (включая время) в stdout
  case $1 in
    # max_threads = лимит CPU контейнера явно, как max_parallel_workers у PostgreSQL
    clickhouse) printf '%s\n' "$2" | dc exec -T ch clickhouse-client --time --format=Null \
                  --max_execution_time=600 --mutations_sync=1 --max_threads="$CPUS" ;;
    *) printf "SET statement_timeout = '600s';\n%s\n" "$2" | pg_sql ;;
  esac
}

measure() {  # система файл id прогон SQL: один замер -> строка CSV; ошибка не прерывает прогон
  local note="" out s err kind
  if [ "$4" = 1 ]; then cold "$(svc "$1")"; note=$COLD_NOTE; fi
  if out=$(client "$1" "$5" 2>&1) && s=$(printf '%s\n' "$out" | secs "$1"); then
    csv "$2" "$1" "$3" "$4" "$s" "$note" ""
    return 0
  fi
  err=$(printf '%s\n' "$out" | grep -m1 -E 'ERROR|Exception|rror' || printf '%s\n' "$out" | head -n1)
  # ponytail: классификация по тексту сообщения; при новых формулировках — смотреть errors.log
  case $err in
    *imeout*|*TIMEOUT*) kind=timeout ;;
    *"not supported"*|*"not implemented"*|*NOT_IMPLEMENTED*|*SUPPORT_IS_DISABLED*) kind=unsupported ;;
    *) kind=error ;;
  esac
  printf '%s %s %s run=%s\n%s\n\n' "$(date '+%F %T')" "$1" "$3" "$4" "$out" >> "$R/errors.log"
  log "  $1 $3 прогон $4: $kind — $err"
  csv "$2" "$1" "$3" "$4" "" "${note:+$note;}$kind" "$err"
}

rows() {  # число строк в таблице системы (0, если таблицы нет)
  case $1 in
    clickhouse) if [ "$(ch_sql -q 'EXISTS TABLE hits')" = 1 ]; then ch_sql -q 'SELECT count() FROM hits'; else echo 0; fi ;;
    *) if [ "$(pg_sql -c "SELECT to_regclass('hits_$1') IS NOT NULL")" = t ]; then
         pg_sql -c "SELECT count(*) FROM hits_$1"; else echo 0; fi ;;
  esac
}
# загрузка завершена: в таблице ROWS строк и записан последний показатель загрузки
loaded() { [ "$(rows "$1")" = "$ROWS" ] && grep -q "^$1,size_bytes," "$R/load.csv" 2>/dev/null; }
need_data() { [ "$(rows "$1")" = "$ROWS" ] || die "в таблице $1 не $ROWS строк — сначала загрузка (pg_load/ch_load)"; }

pg_time() {  # SQL-скрипт с \timing -> секунды; ошибка — останов
  local out
  out=$(printf '%s\n' "$1" | pg_sql 2>&1) || die "psql: $out"
  printf '%s\n' "$out" | pg_secs || die "нет \\timing в выводе psql: $out"
}

# ---------- этапы ----------

download() {
  local n
  if [ -f "$TSV" ] && [ "$(wc -l < "$TSV" | tr -d ' ')" = "$ROWS" ]; then
    log "$TSV уже есть ($ROWS строк) — пропуск"
  else
    log "Скачивание первых $ROWS строк $URL"
    mkdir -p data
    # head закрывает канал после ROWS строк, curl и gzip получают SIGPIPE — это ожидаемо,
    # поэтому pipefail временно выключен, а результат проверяется по числу строк
    set +o pipefail
    curl -sfL --retry 3 "$URL" | gzip -dc 2>/dev/null | head -n "$ROWS" > "$TSV.part"
    set -o pipefail
    n=$(wc -l < "$TSV.part" | tr -d ' ')
    [ "$n" = "$ROWS" ] || die "получено $n строк вместо $ROWS (сеть?)"
    mv "$TSV.part" "$TSV"
  fi
  reset_rows "$R/load.csv" "$LH" tsv
  csv "$R/load.csv" tsv size_bytes "$(wc -c < "$TSV" | tr -d ' ')"
  log "TSV готов: $(du -h "$TSV" | cut -f1)"
}

pg_load() {  # heap|columnar: COPY, (PK), VACUUM ANALYZE, размер
  local t=hits_$1 s out opts="" n
  if loaded "$1"; then log "$t уже загружена ($ROWS строк) — пропуск"; return; fi
  [ -f "$TSV" ] || die "нет $TSV — сначала этап download"
  reset_rows "$R/load.csv" "$LH" "$1"
  log "Загрузка $t"
  { echo "DROP TABLE IF EXISTS $t;"; ddl "$1"; } | pg_sql >/dev/null
  if [ "$1" = columnar ]; then
    # TRUNCATE перед COPY эти параметры не сбрасывает: Citus хранит их по OID таблицы
    pg_sql -c "ALTER TABLE $t SET (columnar.compression = zstd)" >/dev/null
  else
    opts="WITH (FREEZE)"   # как в ClickBench: TRUNCATE + COPY FREEZE в одной транзакции
  fi
  out=$(dc exec -T pg sh -c "psql -X -q -v ON_ERROR_STOP=1 -U postgres -c '\\timing on' -c 'BEGIN' \
        -c 'TRUNCATE $t' -c 'COPY $t FROM STDIN $opts' -c 'COMMIT' < /data/hits.tsv" 2>&1) || die "COPY $t: $out"
  s=$(printf '%s\n' "$out" | pg_secs) || die "нет \\timing у COPY: $out"
  csv "$R/load.csv" "$1" copy_s "$s"; log "  COPY: $s с"
  if [ "$1" = heap ]; then
    # PK ClickBench формально «не обязательно уникален»; на случай дублей — обычный
    # B-tree по тем же столбцам, чтобы прогон не остановился (план точечных запросов тот же)
    if ! s=$(pg_time "$(pgq "ALTER TABLE $t ADD PRIMARY KEY ($PK);")"); then
      log "ВНИМАНИЕ: ключ не уникален — вместо PRIMARY KEY создаётся неуникальный индекс"
      s=$(pg_time "$(pgq "CREATE INDEX ${t}_pk ON $t ($PK);")")
    fi
    csv "$R/load.csv" "$1" pkey_s "$s"; log "  PRIMARY KEY: $s с"
  fi
  s=$(pg_time "$(pgq "VACUUM ANALYZE $t;")")
  csv "$R/load.csv" "$1" vacuum_analyze_s "$s"; log "  VACUUM ANALYZE: $s с"
  n=$(rows "$1"); [ "$n" = "$ROWS" ] || die "в $t $n строк вместо $ROWS"
  pg_sql -c "CHECKPOINT" >/dev/null   # чтобы остановки перед холодными прогонами были быстрыми
  [ "$1" = heap ] && csv "$R/load.csv" "$1" index_bytes "$(pg_sql -c "SELECT pg_indexes_size('$t')")"
  csv "$R/load.csv" "$1" size_bytes "$(pg_sql -c "SELECT pg_total_relation_size('$t')")"
  log "  размер: $(pg_sql -c "SELECT pg_size_pretty(pg_total_relation_size('$t'))")"
  # фактические параметры columnar (сжатие, уровень, размеры stripe/chunk group)
  [ "$1" = heap ] || log "  columnar.options: $(pg_sql -P tuples_only=off -P footer=off \
    -c "SELECT * FROM columnar.options WHERE relation = '$t'::regclass" | tr '\n' ' ')"
  # для методики: первые ROWS строк файла — не случайная выборка; фиксируем, что в неё попало
  [ "$1" = columnar ] || log "  срез данных: $(pg_sql -c "SELECT 'даты ' || min(EventDate) || '..' || max(EventDate) || ', счётчиков ' || count(DISTINCT CounterID) || ', строк с CounterID=62: ' || count(*) FILTER (WHERE CounterID = 62) FROM $t"); корреляция CounterID с физ. порядком: $(pg_sql -c "SELECT round(correlation::numeric, 3) FROM pg_stats WHERE tablename = '$t' AND attname = 'counterid'")"
}

ch_load() {
  local s out n t0 st m p prev="" calm=0
  if loaded clickhouse; then log "ClickHouse hits уже загружена ($ROWS строк) — пропуск"; return; fi
  [ -f "$TSV" ] || die "нет $TSV — сначала этап download"
  reset_rows "$R/load.csv" "$LH" clickhouse
  log "Загрузка ClickHouse hits"
  ch_sql < sql/create_ch.sql
  out=$(dc exec -T ch sh -c "clickhouse-client --time --query 'INSERT INTO hits FORMAT TSV' < /data/hits.tsv" 2>&1) \
    || die "INSERT: $out"
  s=$(printf '%s\n' "$out" | ch_secs) || die "нет --time у INSERT: $out"
  csv "$R/load.csv" clickhouse insert_s "$s"; log "  INSERT: $s с"
  # Ждём окончания фоновых слияний, иначе они шли бы во время замеров: две проверки
  # подряд без слияний и с тем же числом активных частей (не попасть в паузу между
  # слияниями). ponytail: точность — шаг опроса 5 с, предел 30 мин.
  t0=$(date +%s)
  while [ $calm -lt 2 ]; do
    sleep 5
    st=$(ch_sql --format=TSV -q "SELECT (SELECT count() FROM system.merges WHERE database = 'default' AND table = 'hits'),
                                        (SELECT count() FROM system.parts WHERE database = 'default' AND table = 'hits' AND active)") \
      || st=""
    m=${st%%"$TAB"*}; p=${st#*"$TAB"}
    if [ "$m" = 0 ] && [ $calm -ge 1 ] && [ "$p" = "$prev" ]; then calm=2
    elif [ "$m" = 0 ]; then calm=1; prev=$p
    else calm=0; fi
    [ $(( $(date +%s) - t0 )) -lt 1800 ] || { log "ВНИМАНИЕ: слияния не закончились за 30 мин"; break; }
  done
  # минус 10 с — две контрольные проверки после последнего слияния
  csv "$R/load.csv" clickhouse merge_wait_s "$(( $(date +%s) - t0 - 10 ))"
  n=$(rows clickhouse); [ "$n" = "$ROWS" ] || die "в ClickHouse $n строк вместо $ROWS"
  csv "$R/load.csv" clickhouse size_bytes \
    "$(ch_sql -q "SELECT sum(bytes_on_disk) FROM system.parts WHERE database = 'default' AND table = 'hits' AND active")"
  log "  частей: $(ch_sql -q "SELECT count() FROM system.parts WHERE database = 'default' AND table = 'hits' AND active"), размер: $(ch_sql -q "SELECT formatReadableSize(sum(bytes_on_disk)) FROM system.parts WHERE database = 'default' AND table = 'hits' AND active")"
}

run_queries() {  # система: 43 запроса × 3 прогона, 1-й прогон холодный
  local i=0 q run t=$1
  [ "$1" = heap_serial ] && t=heap   # та же таблица hits_heap, но без параллельных воркеров
  need_data "$t"
  reset_rows "$R/queries.csv" "$QH" "$1"
  log "Запросы ClickBench: $1"
  for q in "${Q[@]}"; do
    i=$((i + 1))
    q=$(qsql "$t" "$q")
    [ "$1" = clickhouse ] || q=$(pgq "$q")
    # SET до \timing on — в замер не входит
    [ "$1" = heap_serial ] && q=$(printf 'SET max_parallel_workers_per_gather = 0;\n%s' "$q")
    for run in 1 2 3; do measure "$1" "$R/queries.csv" "$i" "$run" "$q"; done
    log "  $1 Q$i готов"
  done
}

extra_sql() {  # система запрос прогон -> SQL-скрипт для дополнительного запроса
  local t=hits k1 kr s
  [ "$1" = clickhouse ] || t=hits_$1
  k1=$(cond "$(printf '%s\n' "$KEYS" | sed -n 1p)")
  kr=$(cond "$(printf '%s\n' "$KEYS" | sed -n "${3}p")")   # DELETE: своя строка на каждый прогон
  case $1:$2 in
    *:point_lookup) s="SELECT * FROM $t WHERE $k1;" ;;
    *:range_100) s="SELECT * FROM $t WHERE $(echo "$k1" | sed 's/ AND UserID.*//') ORDER BY $PK LIMIT 100;" ;;
    clickhouse:update_1) s="ALTER TABLE hits UPDATE ResolutionWidth = ResolutionWidth + 1 WHERE $k1" ;;
    clickhouse:delete_1) s="DELETE FROM hits WHERE $kr" ;;
    *:update_1) s="UPDATE $t SET ResolutionWidth = ResolutionWidth + 1 WHERE $k1;" ;;
    *:delete_1) s="DELETE FROM $t WHERE $kr;" ;;
  esac
  case $1:$2 in
    clickhouse:*) echo "$s" ;;
    *:update_1|*:delete_1) printf 'BEGIN;\n\\timing on\n%s\n\\timing off\nROLLBACK;\n' "$s" ;;
    *) pgq "$s" ;;
  esac
}

run_extra() {  # система: точечные запросы и изменения, где строчное хранение должно выигрывать
  local x run
  need_data "$1"
  if [ "$1" = clickhouse ]; then KEYS=$(key_sql hits | ch_sql --format=TSV)
  else KEYS=$(pg_sql -F "$TAB" -c "$(key_sql "hits_$1")"); fi
  [ "$(printf '%s\n' "$KEYS" | grep -c .)" = 3 ] || die "не удалось выбрать ключи: $KEYS"
  log "Доп. запросы: $1, ключи: $(printf '%s' "$KEYS" | tr '\t\n' ' |')"
  reset_rows "$R/extra.csv" "$XH" "$1"
  for x in point_lookup range_100 update_1 delete_1; do
    for run in 1 2 3; do measure "$1" "$R/extra.csv" "$x" "$run" "$(extra_sql "$1" "$x" "$run")"; done
  done
  log "  строк после доп. запросов: $(rows "$1")"   # ClickHouse: ROWS-3 (DELETE необратим), PostgreSQL: ROWS
}

run_explain() {  # heap|columnar: EXPLAIN (ANALYZE, BUFFERS) по всем 43 запросам
  local i=0 q f
  need_data "$1"
  log "EXPLAIN (ANALYZE, BUFFERS): $1"
  for q in "${Q[@]}"; do
    i=$((i + 1))
    f=$(printf '%s/explain/%s_q%02d.txt' "$R" "$1" "$i")
    q=$(qsql "$1" "$q")
    { echo "-- $q"; printf "SET statement_timeout = '600s';\nEXPLAIN (ANALYZE, BUFFERS) %s\n" "$q" | pg_sql 2>&1; } > "$f" \
      || log "  EXPLAIN Q$i ($1): ошибка, см. $f"
  done
}

charts() {
  log "Графики и сводка"
  if command -v uv >/dev/null 2>&1; then
    uv run --quiet --script charts.py "$R" "$ROWS"   # matplotlib во временном окружении uv
  else
    [ -x .venv/bin/python ] || { python3 -m venv .venv && .venv/bin/pip install -q matplotlib; }
    .venv/bin/python charts.py "$R" "$ROWS"
  fi
}

selftest() {  # проверки без Docker: разбор времени, подстановка таблиц, DDL, CSV
  local f t n
  ok() { [ "$1" = "$2" ] || die "selftest: '$1' != '$2' ($3)"; }
  ok "$(printf 'Time: 0.512 ms\n' | pg_secs)" 0.000512 "psql < 1 с"
  ok "$(printf '62|1\nTime: 12345.678 ms (00:12.346)\n' | pg_secs)" 12.345678 "psql > 1 с"
  ok "$(printf 'Time: 0.100 ms\nTime: 1.200 ms\nTime: 1000.000 ms (00:01.000)\nTime: 2,700 ms\n' | pg_secs)" 1.004000 "psql: сумма"
  ! printf 'psql:<stdin>:2: ERROR:  boom\n' | pg_secs >/dev/null || die "selftest: psql без Time"
  ok "$(printf '0.123\n' | ch_secs)" 0.123000 "ch"
  ok "$(printf 'Warning: x\n1.2e-05\n' | ch_secs)" 0.000012 "ch: экспонента"
  ok "$(printf '0.5\n12.3457\n' | ch_secs)" 12.345700 "ch: последняя строка"
  ! printf 'Code: 241. DB::Exception: Memory limit\n' | ch_secs >/dev/null || die "selftest: ch без времени"
  ok "${#Q[@]}" 43 "число запросов"
  for t in heap columnar; do
    n=$(for q in "${Q[@]}"; do qsql "$t" "$q"; done | grep -c "FROM hits_$t[ ;]")
    ok "$n" 43 "подстановка hits_$t"
    n=$(for q in "${Q[@]}"; do qsql "$t" "$q"; done | grep -c -E 'FROM hits[ ;]' || true)
    ok "$n" 0 "остатки FROM hits ($t)"
  done
  ok "$(ddl heap | head -n1)" "CREATE TABLE hits_heap" "DDL heap"
  ok "$(ddl columnar | head -n1)|$(ddl columnar | tail -n1)" "CREATE TABLE hits_columnar|) USING columnar;" "DDL columnar"
  ok "$(cond "62${TAB}2013-07-15${TAB}-1${TAB}2013-07-15 10:00:00${TAB}7")" \
     "CounterID = 62 AND EventDate = '2013-07-15' AND UserID = -1 AND EventTime = '2013-07-15 10:00:00' AND WatchID = 7" "cond"
  f=$(mktemp)
  csv "$f" heap 1 'x,y' 'say "hi"' ''
  ok "$(cat "$f")" 'heap,1,"x,y","say ""hi""",' "CSV"
  rm -f "$f"
  log "selftest: OK"
}

stage_pg() {
  up pg
  pg_load heap; pg_load columnar
  run_queries heap; run_queries columnar; run_queries heap_serial
  run_extra heap; run_extra columnar
  run_explain heap; run_explain columnar
  dc stop pg
}
stage_ch() { up ch; ch_load; run_queries clickhouse; run_extra clickhouse; dc stop ch; }

[ $# -gt 0 ] || set -- download pg ch charts
log "=== run_all.sh $* (ROWS=$ROWS)"
for st in "$@"; do
  case $st in
    download) download ;;
    pg) stage_pg ;;
    pg_load) up pg; pg_load heap; pg_load columnar ;;
    pg_queries) up pg; run_queries heap; run_queries columnar ;;
    pg_serial) up pg; run_queries heap_serial ;;
    pg_extra) up pg; run_extra heap; run_extra columnar ;;
    pg_explain) up pg; run_explain heap; run_explain columnar ;;
    ch) stage_ch ;;
    ch_load) up ch; ch_load ;;
    ch_queries) up ch; run_queries clickhouse ;;
    ch_extra) up ch; run_extra clickhouse ;;
    charts) charts ;;
    stop) dc stop ;;
    selftest) selftest ;;
    *) die "неизвестный этап: $st" ;;
  esac
done
log "=== готово: $*"
