"""Compare full answer multisets with multiplicity, preserving order as a separate check."""
from run import *
from collections import Counter
from decimal import Decimal as D
main=['heap','serial','citus','ch']
extra=['heap_no','heap_bt','col_no','col_bt']
allm=main+extra
avg={3:2,4:0,10:3,28:1,29:1,31:4,32:4,33:4}
def rows(q,m,series='original'):
    file=Path(f'answers/{series}/{m}/Q{q:02}.json')
    if not file.is_file():return None
    record=json.loads(file.read_text())
    if series=='original':
        assert record['sql']==re.sub(r'FROM hits\b','FROM '+tables[m],queries[q-1])
    result=record['rows']
    if q==24: assert all(len(a)==105 for a in result)
    return [tuple(x) for x in result]
def same(q,a,b):
    if a==b:return True
    if q not in avg or len(a)!=len(b): return False
    i=avg[q]
    if a[:i]+a[i+1:]!=b[:i]+b[i+1:]:return False
    x,y=D(a[i]),D(b[i])
    return abs(x-y)<=D('1e-12')*max(D(1),abs(x),abs(y))
def classify(q,A,B):
    if A is None or B is None:return '-'
    if len(A)!=len(B):return 'size'
    if all(same(q,a,b) for a,b in zip(A,B)):return 'same'
    pool=list(B)
    for a in A:
        for j,b in enumerate(pool):
            if same(q,a,b):pool.pop(j);break
        else:return 'different'
    return 'order'
def status(q,modes=main,series='original'):
    vals=[rows(q,m,series) for m in modes]
    return worst([classify(q,a,b) for i,a in enumerate(vals) for b in vals[i+1:]])
def worst(lst):return max(lst,key=['same','order','different','size','-'].index)
def print_status(modes):
    ss={q:status(q,modes) for q in range(1,44)}
    print(modes,Counter(ss.values()),[str(q)+':'+st for q,st in ss.items() if st not in ('-','same')])
if __name__=='__main__':
    for modes in [['heap','ch'],['heap','citus'],main,extra,allm]: print_status(modes)
    for n in [4,28,29]:print(n,'units',classify(n,rows(n,'heap'),rows(n,'ch','units')))
