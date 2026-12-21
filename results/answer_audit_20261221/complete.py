"""Recheck changed statements independently when the originals return different rows."""
from compare import *
from controls import fixed,secondary
def to_order():
    return sorted({18}|{n for n in range(1,44) if n not in (4,28,29) and status(n,allm) not in ['same','-']})
if __name__=='__main__':
    assert all(status(q,allm)!='-' for q in range(1,44))
    todo=to_order()
    print('Ties or missing order',todo,flush=True)
    for n in todo:
        if n not in secondary and n!=8:
            print('REVIEW Q',n,flush=True);continue
        for mode in allm:run(mode,n,fixed(n),'ordered')
        print('comparison',n,status(n,allm,'ordered'),flush=True)
    for mode in allm:
        if mode!='ch':run(mode,4,'SELECT sum(UserID), count(*) FROM hits;','exact')
    print('COMPLETE')
