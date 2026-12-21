# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib>=3.8"]
# ///
"""Графики (PNG) и сводка (summary.md) по load.csv, queries.csv, extra.csv.

Запуск: uv run --script charts.py [каталог_результатов] [ROWS]
Оформление под печатную курсовую: светлый фон, подписи на русском,
системы различаются не только цветом, но и штриховкой/формой маркера (ч/б печать).
"""
import csv
import math
import os
import sys
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter  # noqa: E402

R = sys.argv[1] if len(sys.argv) > 1 else "results"
ROWS = int(sys.argv[2]) if len(sys.argv) > 2 else 10_000_000
OUT = os.path.join(R, "charts")

# heap_serial — та же таблица heap без параллельных воркеров (необязательна: может отсутствовать)
SYSTEMS = ["heap", "heap_serial", "columnar", "clickhouse"]
NAME = {"heap": "PostgreSQL heap", "heap_serial": "PostgreSQL heap (без параллелизма)",
        "columnar": "Citus columnar", "clickhouse": "ClickHouse MergeTree"}
SHORT = {"heap": "heap", "heap_serial": "heap без параллелизма"}
COLOR = {"heap": "#2a78d6", "heap_serial": "#2a78d6", "columnar": "#eb6834", "clickhouse": "#1baf7a"}
HATCH = {"heap": "", "heap_serial": "", "columnar": "////", "clickhouse": "\\\\\\\\"}
MARKER = {"heap": "o", "heap_serial": "o", "columnar": "s", "clickhouse": "^"}
HOLLOW = {"heap_serial"}  # тот же цвет, что heap, но контурный маркер — различим и в ч/б
INK, MUTED, GRID, NEUTRAL = "#0b0b0b", "#52514e", "#dcdbd5", "#8c8b85"
GIB = 2**30

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
    "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
    "text.color": INK, "figure.facecolor": "white", "axes.facecolor": "white",
    "axes.spines.top": False, "axes.spines.right": False, "hatch.linewidth": 0.8,
    "savefig.dpi": 200, "savefig.bbox": "tight", "legend.frameon": False,
})


def ru(x, nd=None):
    """Число в русской записи: десятичная запятая."""
    s = f"{x:.{nd}f}" if nd is not None else f"{x:g}"
    return s.replace(".", ",")


def rows(name):
    path = os.path.join(R, name)
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def num(s):
    return float(s) if s not in ("", None) else None


T_MIN = 1e-3  # нижняя граница времени для отношений, средних геометрических и лог. шкалы


def clamp(x):
    return max(x, T_MIN)


def rn(x, nd):
    """Как ru(), но '—' для отсутствующего значения."""
    return "—" if x is None else ru(x, nd)


def geomean(xs):
    xs = [clamp(x) for x in xs]
    return math.exp(sum(map(math.log, xs)) / len(xs)) if xs else None


def log_axis(ax):
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: ru(v)))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.grid(axis="x", which="major", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def save(fig, name):
    fig.savefig(os.path.join(OUT, name))
    plt.close(fig)


# ---------- данные ----------

load = defaultdict(dict)
for r in rows("load.csv"):
    load[r["system"]][r["metric"]] = float(r["value"])

def runs_of(name, key):
    """{система: {запрос: {прогон: секунды|None}}}, плюс заметки."""
    t, notes = defaultdict(lambda: defaultdict(dict)), defaultdict(dict)
    for r in rows(name):
        q = int(r[key]) if key == "query_no" else r[key]
        t[r["system"]][q][int(r["run"])] = num(r["seconds"])
        notes[(r["system"], q)][int(r["run"])] = r["note"]
    return t, notes

qt, qnotes = runs_of("queries.csv", "query_no")
xt, xnotes = runs_of("extra.csv", "query")
QUERIES = sorted({q for s in qt.values() for q in s})
# до первого обращения через defaultdict (оно создаёт пустые ключи)
PRESENT = [s for s in SYSTEMS if s in qt]
XPRESENT = [s for s in SYSTEMS if s in xt]


def cold(t, s, q):
    return t[s][q].get(1)


def warm(t, s, q):
    v = [x for k, x in t[s][q].items() if k > 1 and x is not None]
    return min(v) if v else None


# ---------- графики ----------

def chart_size():
    bars = [("Исходный TSV", "tsv")] + [(NAME[s], s) for s in SYSTEMS]
    bars = [(label, s) for label, s in bars if "size_bytes" in load[s]][::-1]
    if not bars:
        return
    fig, ax = plt.subplots(figsize=(6.7, 2.6))
    for y, (label, s) in enumerate(bars):
        total = load[s]["size_bytes"] / GIB
        idx = load[s].get("index_bytes", 0) / GIB
        color = COLOR.get(s, NEUTRAL)
        ax.barh(y, total - idx, color=color, hatch=HATCH.get(s, ""), edgecolor="white", linewidth=1.5)
        if idx:
            ax.barh(y, idx, left=total - idx, color=color, alpha=0.55, hatch="xx",
                    edgecolor="white", linewidth=1.5)
        ax.text(total, y, f"  {ru(total, 2)} ГБ", va="center", color=INK)
    ax.set_yticks(range(len(bars)), [b[0] for b in bars])
    ax.set_xlabel("Размер, ГБ (1 ГБ = 2³⁰ байт)")
    ax.set_title("Размер данных на диске")
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.set_xlim(0, max(load[s]["size_bytes"] for _, s in bars) / GIB * 1.18)
    if any(load[s].get("index_bytes") for _, s in bars):
        ax.legend(handles=[Patch(facecolor=COLOR["heap"], alpha=0.55, hatch="xx", edgecolor="white",
                                 label="индекс первичного ключа (heap)")], loc="lower right")
    save(fig, "1_size.png")


# этап загрузки: метрика, подпись, цвет и штриховка (порядковая серая шкала — для ч/б печати)
STEPS = [("copy_s", "Загрузка данных (COPY / INSERT)", "#3b3b38", ""),
         ("insert_s", "Загрузка данных (COPY / INSERT)", "#3b3b38", ""),
         ("pkey_s", "Построение первичного ключа", "#76756f", ""),
         ("vacuum_analyze_s", "VACUUM ANALYZE", "#a9a8a1", ""),
         ("merge_wait_s", "Фоновые слияния ClickHouse (≈)", "#d4d3cc", "....")]


def chart_load():
    systems = [s for s in SYSTEMS if any(st[0] in load[s] for st in STEPS)][::-1]
    if not systems:
        return
    fig, ax = plt.subplots(figsize=(6.7, 2.4))
    used = set()
    for y, s in enumerate(systems):
        left = 0.0
        for k, label, color, hatch in STEPS:
            v = load[s].get(k)
            if v is None:
                continue
            ax.barh(y, v, left=left, color=color, hatch=hatch, edgecolor="white", linewidth=1.5)
            left += v
            used.add(label)
        ax.text(left, y, f"  {ru(left, 0)} с", va="center", color=INK)
    ax.set_yticks(range(len(systems)), [NAME[s] for s in systems])
    ax.set_xlabel("Время, с")
    ax.set_title(f"Время загрузки {ROWS:,} строк".replace(",", " "))
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.set_xlim(0, max(sum(load[s].get(st[0], 0) for st in STEPS) for s in systems) * 1.15)
    handles, seen = [], set()
    for _, label, color, hatch in STEPS:
        if label in used and label not in seen:
            seen.add(label)
            handles.append(Patch(facecolor=color, hatch=hatch, edgecolor="white", label=label))
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=2)
    save(fig, "2_load_time.png")


def chart_queries(kind):
    pick = warm if kind == "warm" else cold
    fig, ax = plt.subplots(figsize=(6.7, 9.0))
    for i, s in enumerate(PRESENT):
        pts = [(clamp(pick(qt, s, q)), q) for q in QUERIES if pick(qt, s, q) is not None]
        if pts:
            h = s in HOLLOW  # контур чуть крупнее: при равном времени виден кольцом вокруг точки heap
            ax.scatter([p[0] for p in pts], [p[1] for p in pts], s=64 if h else 34, marker=MARKER[s],
                       facecolors="none" if h else COLOR[s], edgecolors=COLOR[s] if h else "white",
                       linewidths=1.2 if h else 1.0, label=NAME[s], zorder=3 + i)
    log_axis(ax)
    ax.set_yticks(QUERIES, [f"Q{q}" for q in QUERIES], fontsize=7.5)
    ax.set_ylim(max(QUERIES, default=1) + 0.7, min(QUERIES, default=1) - 0.7)
    ax.grid(axis="y", color=GRID, linewidth=0.4)
    what = "тёплый прогон: минимум из прогонов 2–3" if kind == "warm" else \
        "холодный прогон: после перезапуска и сброса кэша ОС"
    ax.set_title(f"Время выполнения запросов ClickBench\n({what})")
    ax.set_xlabel("Время, с (логарифмическая шкала)")
    ax.set_ylabel("Запрос")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.05), ncol=2 if len(PRESENT) > 3 else 3)
    save(fig, "3_queries_warm.png" if kind == "warm" else "3b_queries_cold.png")


def speedup_data(base):
    return [(q, clamp(warm(qt, base, q)) / clamp(warm(qt, "columnar", q))) for q in QUERIES
            if warm(qt, base, q) is not None and warm(qt, "columnar", q) is not None]


def chart_speedup(base, fname):
    data = speedup_data(base)
    if not data:
        return
    fig, ax = plt.subplots(figsize=(6.7, 9.0))
    for q, r in data:
        s = "columnar" if r >= 1 else base
        ax.barh(q, r - 1, left=1, height=0.72, color=COLOR[s], hatch=HATCH[s], edgecolor="white", linewidth=1.0)
    # засечка на конце столбца: видна и при отношении около 1
    ax.scatter([r for _, r in data], [q for q, _ in data], marker="|", s=40, color=INK, linewidths=1.0, zorder=3)
    log_axis(ax)
    ax.xaxis.set_major_locator(LogLocator(subs=(1, 2, 5)))   # узкий диапазон: без 2 и 5 подписана только «1»
    # общая шкала для графиков 4 и 4b — их можно сравнивать на глаз
    rs = [r for b in ("heap", "heap_serial") if b in PRESENT for _, r in speedup_data(b)]
    lo, hi = min(rs), max(rs)
    ax.set_xlim(min(lo, 1) / 1.6, max(hi, 1) * 1.6)
    ax.axvline(1, color=INK, linewidth=0.8)
    g = geomean([r for _, r in data])
    ax.axvline(g, color=MUTED, linewidth=1.2)
    ax.set_yticks(QUERIES, [f"Q{q}" for q in QUERIES], fontsize=7.5)
    ax.set_ylim(max(QUERIES) + 0.7, min(QUERIES) - 0.7)
    b = SHORT[base]
    ax.set_title(f"Ускорение Citus columnar относительно {NAME[base]}\n(тёплый прогон, время {b} / время columnar)")
    ax.set_xlabel(f"Во сколько раз columnar быстрее {b}\n(логарифмическая шкала; < 1 — {b} быстрее)")
    ax.set_ylabel("Запрос")
    ax.legend(handles=[Patch(facecolor=COLOR["columnar"], hatch=HATCH["columnar"], edgecolor="white",
                             label="columnar быстрее"),
                       Patch(facecolor=COLOR[base], edgecolor="white", label=f"{b} быстрее"),
                       Line2D([], [], color=MUTED, linewidth=1.2, label=f"среднее геометрическое: {ru(g, 2)}×")],
              loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=2)   # ниже подписи оси в две строки
    save(fig, fname)


# ---------- сводка ----------

def cell(t, notes, s, q, run):
    v = cold(t, s, q) if run == "cold" else warm(t, s, q)
    if v is not None:
        star = "*" if run == "cold" and "no_drop_caches" in notes[(s, q)].get(1, "") else ""
        return ru(v, 3 if v >= 0.01 else 5) + star
    n = " ".join(notes[(s, q)].values())
    return "не поддерживается" if "unsupported" in n else ("таймаут" if "timeout" in n else ("ошибка" if n else "—"))


def summary():
    L = ["# Сводка результатов", "",
         f"Данные: первые {ROWS:,} строк ClickBench `hits`.".replace(",", " "),
         "Холодный прогон — прогон 1 (перезапуск контейнера + сброс page cache), "
         "тёплый — минимум из прогонов 2–3. Время в секундах, измерено клиентом СУБД внутри контейнера.", ""]
    L += ["## Загрузка и размер", "",
          "| Система | Размер, ГБ | в т. ч. индекс PK, ГБ | Загрузка, с | Этапы, с |", "|---|---|---|---|---|"]
    for s in ["tsv"] + SYSTEMS:
        d = load.get(s, {})
        if not d:
            continue
        short = {"copy_s": "COPY", "insert_s": "INSERT", "pkey_s": "PK", "vacuum_analyze_s": "VACUUM ANALYZE",
                 "merge_wait_s": "слияния (≈)"}
        steps = [(short[st[0]], d[st[0]]) for st in STEPS if st[0] in d]
        L.append(f"| {NAME.get(s, 'Исходный TSV')} | {ru(d.get('size_bytes', 0) / GIB, 2)} | "
                 f"{ru(d['index_bytes'] / GIB, 2) if 'index_bytes' in d else '—'} | "
                 f"{ru(sum(v for _, v in steps), 1) if steps else '—'} | "
                 f"{'; '.join(f'{l}: {ru(v, 1)}' for l, v in steps) or '—'} |")
    present = PRESENT
    L += ["", "## Запросы ClickBench", "",
          "### На общем наборе запросов", "",
          "Только запросы, у которых есть значение у всех систем (" + ", ".join(NAME[s] for s in present) + "); "
          "суммы и средние сопоставимы между системами.", ""]
    common = {}
    for kind, pick in (("cold", cold), ("warm", warm)):
        common[kind] = [q for q in QUERIES if all(pick(qt, s, q) is not None for s in present)]
    L += [f"Запросов в общем наборе: холодный прогон — {len(common['cold'])} из {len(QUERIES)}, "
          f"тёплый — {len(common['warm'])} из {len(QUERIES)}.", "",
          "| Система | Σ холодных | Σ тёплых | Ср. геом. холодных | Ср. геом. тёплых |", "|---|---|---|---|---|"]
    for s in present:
        c = [cold(qt, s, q) for q in common["cold"]]
        w = [warm(qt, s, q) for q in common["warm"]]
        L.append(f"| {NAME[s]} | {rn(sum(c) if c else None, 1)} | {rn(sum(w) if w else None, 1)} | "
                 f"{rn(geomean(c), 3)} | {rn(geomean(w), 3)} |")
    L += ["", "### По каждой системе отдельно", "",
          "По запросам, где у этой системы есть значение; наборы запросов у систем могут различаться, "
          "поэтому эти суммы и средние между системами напрямую не сравнимы.", "",
          "| Система | Запросов (хол. / тёпл.) | Σ холодных | Σ тёплых | Ср. геом. холодных | Ср. геом. тёплых | "
          "Замеров без значения (ошибка/таймаут) |", "|---|---|---|---|---|---|---|"]
    for s in present:
        c = [cold(qt, s, q) for q in QUERIES if cold(qt, s, q) is not None]
        w = [warm(qt, s, q) for q in QUERIES if warm(qt, s, q) is not None]
        miss = sum(1 for q in QUERIES for v in qt[s][q].values() if v is None)
        L.append(f"| {NAME[s]} | {len(c)} / {len(w)} | {rn(sum(c) if c else None, 1)} | {rn(sum(w) if w else None, 1)} | "
                 f"{rn(geomean(c), 3)} | {rn(geomean(w), 3)} | {miss} |")
    L += ["", "Отношения средних геометрических (по запросам, где есть значения у обеих систем; > 1 — вторая быстрее; "
          f"время ограничено снизу {ru(T_MIN * 1000)} мс):", "",
          "| Отношение | Холодный | Тёплый | Запросов (хол. / тёпл.) |", "|---|---|---|---|"]
    # heap_serial / heap — что даёт heap параллельное выполнение (> 1 — с воркерами быстрее)
    for a, b in [("heap", "columnar"), ("heap_serial", "columnar"), ("heap_serial", "heap"),
                 ("heap", "clickhouse"), ("columnar", "clickhouse")]:
        out = []
        for pick in (cold, warm):
            qs = [q for q in QUERIES if pick(qt, a, q) is not None and pick(qt, b, q) is not None]
            out.append((geomean([clamp(pick(qt, a, q)) / clamp(pick(qt, b, q)) for q in qs]), len(qs)))
        if out[0][1] or out[1][1]:
            L.append(f"| {NAME[a]} / {NAME[b]} | {rn(out[0][0], 2)} | {rn(out[1][0], 2)} | "
                     f"{out[0][1]} / {out[1][1]} |")
    L += ["", "### По запросам", "",
          "| Q | " + " | ".join(f"{NAME[s]} хол. | {NAME[s]} тёпл." for s in present) + " | heap / columnar (тёпл.) |",
          "|---" * (2 + 2 * len(present)) + "|"]
    for q in QUERIES:
        h, c = warm(qt, "heap", q), warm(qt, "columnar", q)
        L.append(f"| Q{q} | " + " | ".join(f"{cell(qt, qnotes, s, q, 'cold')} | {cell(qt, qnotes, s, q, 'warm')}"
                                         for s in present) +
                 f" | {ru(clamp(h) / clamp(c), 2) if h is not None and c is not None else '—'} |")
    if xt:
        names = {"point_lookup": "Точечный SELECT * по PK", "range_100": "SELECT * диапазона ключа (100 строк)",
                 "update_1": "UPDATE одной строки", "delete_1": "DELETE одной строки"}
        L += ["", "## Дополнительные запросы (точечный доступ и изменения)", "",
              "| Запрос | " + " | ".join(f"{NAME[s]} хол. | {NAME[s]} тёпл." for s in XPRESENT) + " |",
              "|---" * (1 + 2 * len(XPRESENT)) + "|"]
        for x in names:
            L.append(f"| {names[x]} | " + " | ".join(f"{cell(xt, xnotes, s, x, 'cold')} | {cell(xt, xnotes, s, x, 'warm')}"
                                                     for s in XPRESENT) + " |")
    if any("no_drop_caches" in n for d in list(qnotes.values()) + list(xnotes.values()) for n in d.values()):
        L += ["", "\\* холодный прогон без сброса page cache (сброс не удался, см. run.log)."]
    with open(os.path.join(R, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


os.makedirs(OUT, exist_ok=True)
chart_size()
chart_load()
if QUERIES:
    chart_queries("warm")
    chart_queries("cold")
    chart_speedup("heap", "4_speedup_columnar_vs_heap.png")
    chart_speedup("heap_serial", "4b_speedup_columnar_vs_heap_serial.png")
summary()
print(f"Графики: {OUT}, сводка: {os.path.join(R, 'summary.md')}")
