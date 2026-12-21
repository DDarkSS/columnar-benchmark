from run import *
from decimal import Decimal
secondary={9:'RegionID',10:'RegionID',11:'MobilePhoneModel',12:'MobilePhone, MobilePhoneModel',13:'SearchPhrase',14:'SearchPhrase',15:'SearchEngineID, SearchPhrase',16:'UserID',17:'UserID, SearchPhrase',18:'UserID, SearchPhrase',19:'UserID, m, SearchPhrase',22:'SearchPhrase',23:'SearchPhrase',24:'CounterID, EventDate, UserID, WatchID',25:'CounterID, EventDate, UserID, WatchID',31:'SearchEngineID, ClientIP',32:'WatchID, ClientIP',33:'WatchID, ClientIP',34:'URL',35:'URL',36:'ClientIP',37:'URL',38:'Title',39:'URL',40:'TraficSourceID, SearchEngineID, AdvEngineID, Src, Dst',41:'URLHash, EventDate',42:'WindowClientWidth, WindowClientHeight'}
def fixed(q):
    stmt=queries[q-1]
    if q==4:return stmt.replace('AVG(UserID)','AVG(toInt128(UserID))')
    if q in (28,29):return stmt.replace('length(','lengthUTF8(')
    if q==8:return stmt[:-1]+', AdvEngineID;'
    k=secondary[q]
    return stmt.replace(' LIMIT ', (' ORDER BY ' if q==18 else ', ')+k+' LIMIT ')
if __name__=='__main__':
    for m in sys.argv[1:]:
        if m=='ch':
            for n in [4,28,29]:run(m,n,fixed(n),'units')
            run(m,4,'SELECT sum(toInt128(UserID)), count() FROM hits;','exact')
        else:run(m,4,'SELECT sum(UserID), count(*) FROM hits;','exact')
        for n in [18,24,25,32,33,39,40,41,42]:run(m,n,fixed(n),'ordered')
