"""Prior-day-only fit on real BBO snapshots, no trading or queue position claim."""
import argparse,csv,json,math,statistics,re
from pathlib import Path
from collections import defaultdict

def load(path):
    result={}
    with path.open() as f:
        for r in csv.DictReader(f):
            t=int(r['boundary_ms']);event=int(r['quote_event_ms'])
            if not 0<t-event<=5000 or t in result:raise ValueError('invalid as-of snapshot')
            bid,ask,bq,aq=[int(r[k]) for k in ('bid_1e8','ask_1e8','bid_qty_1e8','ask_qty_1e8')]
            result[t]=((bid+ask)/2,(bq-aq)/(bq+aq))
    return result

def marks(rows,horizon_s,threshold):
    out=[]
    for t,(mid,imb) in sorted(rows.items()):
        if (t//1000)%horizon_s:continue
        target=t+horizon_s*1000
        if any(t+j*1000 not in rows for j in range(1,horizon_s+1)):continue
        direction=(imb>=threshold)-(imb<=-threshold)
        if direction:out.append(direction*(rows[target][0]-mid)/mid*1e4)
    return out

def evaluate(files,horizon=5):
    files=sorted(files)
    if len(files)<2:raise ValueError('need at least two dates')
    identities=[re.fullmatch(r"([A-Z0-9]+)-bookTicker-(\d{4}-\d{2}-\d{2})\.snapshots\.csv",p.name) for p in files]
    if not all(identities) or len({m[1] for m in identities})!=1 or len({m[2] for m in identities})!=len(files):raise ValueError("expected same symbol and unique dates")
    days=sorted((m[2],load(p)) for m,p in zip(identities,files))
    cuts=(.15,.25,.35,.45)
    reports=[]
    for i in range(1,len(days)):
        fitted=[]
        for th in cuts:
            vals=[v for _,rows in days[:i] for v in marks(rows,horizon,th)]
            if len(vals)>=100:fitted.append((statistics.mean(vals),-th,len(vals)))
        if not fitted:raise ValueError('insufficient fit samples')
        avg,neg,n=max(fitted);th=-neg;name,rows=days[i]
        test=marks(rows,horizon,th)
        if not test:raise ValueError('insufficient holdout')
        # Mid-price directional markout, not executable PnL.
        report=dict(training_days=[x[0] for x in days[:i]],test_day=name,threshold=th,training_signals=n,training_mean_markout_bps=avg,test_signals=len(test),test_mean_markout_bps=statistics.mean(test),test_positive_fraction=sum(v>0 for v in test)/len(test),test_zero_fraction=sum(v==0 for v in test)/len(test))
        reports.append(report)
    return dict(scope='real Binance USD-M BTCUSDT BBO snapshots; 5-second nonoverlapping midpoint markouts, no execution or alpha claim',horizon_s=horizon,threshold_grid=list(cuts),days=len(days),holdout_days=len(reports),test_signals=sum(r['test_signals'] for r in reports),folds=reports,limitations=['Event times are exchange timestamps, not arrival timestamps.','Best quote only; no FIFO, order IDs or fills.','Serial dependence, same instrument and short time window; no statistical profitability claim.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('snapshots',nargs='+',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    d=evaluate(a.snapshots);a.out.write_text(json.dumps(d,indent=2)+'\n');print(json.dumps(d,indent=2))
