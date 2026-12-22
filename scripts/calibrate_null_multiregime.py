"""Seeded, synthetic feature-to-markout calibration (not market evidence).
Compare iid normal-screen approximation against circular-shift diagnostic.
"""
import argparse
import json
import math
from pathlib import Path
import numpy as np

def fit(feature,returns,cut):
    choices=[]
    for th in (.15,.25,.35,.45):
        signal=np.where(feature[:cut]>=th,1,np.where(feature[:cut]<=-th,-1,0))
        active=signal!=0
        if active.sum()>=20:choices.append((float(np.mean(signal[active]*returns[:cut][active])),-th))
    if not choices:raise ValueError('no training signals')
    return -max(choices)[1]

def generate(rng,n,kind):
    # Block-sign features and independently generated block-sign returns.
    # Returns share no directional predictive signal with features under null.
    span=16
    x=np.repeat(rng.normal(size=(n+span-1)//span),span)[:n]
    noise=rng.normal(size=n)
    if kind=='iid':x=rng.normal(size=n)
    if kind in ('serial','heteroskedastic','predictive'):
        noise=.8*np.repeat(rng.normal(size=(n+span-1)//span),span)[:n]+.6*noise
    if kind=='heteroskedastic':
        vol=np.tile(np.r_[np.ones(128),np.full(128,3.)],(n+255)//256)[:n]
        x*=vol;noise*=vol
    feature=np.tanh(x)
    if kind=='predictive':noise=noise+.35*feature
    return feature,noise

def score(feature,returns,seed):
    cut=len(feature)//2;th=fit(feature,returns,cut)
    x=np.where(feature[cut:]>=th,1,np.where(feature[cut:]<=-th,-1,0));y=returns[cut:]
    n=int(np.count_nonzero(x));z=x[x!=0]*y[x!=0]
    observed=float(np.mean(z));stderr=float(np.std(z,ddof=1)/math.sqrt(n))
    naive=.5*math.erfc(observed/(stderr*math.sqrt(2))) if stderr else 1.
    # Exact circular cross-correlations at every offset; excludes near-aligned offsets.
    corr=np.fft.irfft(np.conj(np.fft.rfft(x))*np.fft.rfft(y),n=len(x))/n
    offsets=np.arange(17,len(x)-16)
    chosen=np.random.default_rng(seed).choice(offsets,99,replace=False)
    p=(1+int(np.count_nonzero(corr[chosen]>=observed-1e-12)))/100
    return dict(threshold=th,signals=n,mean=observed,naive_p=naive,shift_p=p)

def run(out,seeds=3500,predictive=1000):
    kinds=('iid','serial','heteroskedastic','predictive')
    summary=[]
    with (out/'cases.jsonl').open('w') as f:
        for j,kind in enumerate(kinds):
            k=predictive if kind=='predictive' else seeds
            naive=shift=0
            for i in range(k):
                seed=1_000_000*j+i+20261221
                x,y=generate(np.random.default_rng(seed),2048,kind);r=score(x,y,seed+91)
                naive+=r['naive_p']<=.05;shift+=r['shift_p']<=.05
                f.write(json.dumps(dict(regime=kind,seed=seed,**r))+'\n')
            summary.append(dict(regime=kind,episodes=k,naive_significant=naive,shift_significant=shift,naive_fraction=naive/k,shift_fraction=shift/k))
    result=dict(scope='synthetic independent RNG episodes; not exchange days; stylized block-dependence generators',observations_per_episode=2048,train_fraction=.5,random_circular_shifts=99,nominal_alpha=.05,results=summary)
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);p.add_argument('--seeds',type=int,default=3500);p.add_argument('--predictive',type=int,default=1000);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False);print(json.dumps(run(a.out,a.seeds,a.predictive),indent=2))
