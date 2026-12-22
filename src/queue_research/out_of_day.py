"""Frozen prior-day thresholds evaluated on a strictly later untouched day."""
from datetime import date
from statistics import mean
from .research import side

def evaluate_days(days, horizon=30, thresholds=(.15,.25,.35,.45), min_training_signals=20):
    """days: mapping ISO date -> BookEvent sequence for ONE symbol."""
    keys=sorted(days)
    for k in keys: date.fromisoformat(k)
    if len(keys)<2: return {'status':'insufficient_distinct_days','distinct_days':len(keys)}
    if type(horizon) is not int or horizon<1 or not thresholds or any(not 0<t<=1 for t in thresholds): raise ValueError('invalid configuration')
    def scores(rows,t):
        for i in range(0,len(rows)-horizon,horizon+1):
            if rows[i].segment!=rows[i+horizon].segment: continue
            d=side(rows[i].imbalance,t)
            if d: yield d*(rows[i+horizon].mid-rows[i].mid)/100
    fitted=[]
    for threshold in thresholds:
        n=0;total=0.
        for day in keys[:-1]:
            for score in scores(days[day],threshold): n+=1;total+=score
        if n>=min_training_signals: fitted.append((total/n,-threshold,n))
    if not fitted: return {'status':'insufficient_training_signals','training_days':keys[:-1],'test_day':keys[-1]}
    train_mean,negative,count=max(fitted);chosen=-negative
    vals=list(scores(days[keys[-1]],chosen))
    return {'status':'evaluated' if vals else 'no_test_signals','training_days':keys[:-1],'test_day':keys[-1],'threshold':chosen,'training_signals':count,'training_mean_signed_ticks':train_mean,'test_signals':len(vals),'test_mean_signed_ticks':mean(vals) if vals else None,'test_positive_fraction':sum(v>0 for v in vals)/len(vals) if vals else None,'interpretation':'nonoverlapping within-day markouts, not executable returns; test day never used for fitting'}
