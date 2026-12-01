"""NOK + Norwegian tax realism on the top configs (search window only, 2018-2023). Independent long/flat simulator
(own code) cross-checked against cre.search.taxsim.simulate_after_tax. USD close * Norges Bank USDNOK (prev fixing)."""
import sys, numpy as np, pandas as pd
sys.path.insert(0,'/home/user/SBL'); sys.path.insert(0,'/home/user/SBL/experiments/skeptic')
from indep_lib import load, CAL; from cre.search.taxsim import simulate_after_tax; from cre.tax import TaxConfig
R='/home/user/SBL/experiments/search/'; ann=np.sqrt(365); C=0.009
fx=pd.read_parquet('/home/user/SBL/data/nok_fx_firi_kraken/fx/norges_bank_USDNOK_daily.parquet')['nok_per_unit']
fx=fx.reindex(fx.index.union(CAL)).ffill().reindex(CAL)
sr=lambda x:x.mean()/x.std(ddof=1)*ann
print("== NOK vs USD, daily simple returns, rf=0 ==")
for a in ['BTC','ETH','SOL']:
    c=load(a).close.reindex(CAL); rU=c.pct_change().fillna(0); cN=c*fx; rN=cN.pct_change().fillna(0)
    print(a,'Sharpe USD %.3f NOK %.3f ; total ret USD %.2f NOK %.2f ; USDNOK %.2f->%.2f'%(sr(rU),sr(rN),(1+rU).prod()-1,(1+rN).prod()-1,fx.iloc[0],fx.iloc[-1]))
def own_sim(w,close_nok,c=C,rate=0.22):
    """long/flat single asset, w in {0,1} or fractional target; FIFO lots, loss carry, tax paid next Jan 1 from cash (cash may go <0)."""
    lots=[];cash=1.0;realized={};carry=0.0;prev=0.0;year=CAL[0].year;paid=0.0
    P=close_nok.values;W=w.reindex(CAL).fillna(0).values
    for i,d in enumerate(CAL):
        if d.year!=year:
            net=realized.get(year,0.0)+carry; tax=rate*max(net,0); carry=min(net,0); cash-=tax; paid+=tax; year=d.year
        if abs(W[i]-prev)>1e-12:
            pp=P[i-1] if i>0 else P[0]; units=sum(u for u,_ in lots); E=cash+units*pp; tgt=W[i]*E; cur=units*pp
            if tgt<cur:
                x=cur-tgt; u=x/pp; rem=u; basis=0
                while rem>1e-15:
                    lu,lc=lots[0]; t=min(lu,rem); basis+=t*lc; rem-=t
                    if lu-t<1e-15: lots.pop(0)
                    else: lots[0][0]=lu-t
                pr=x*(1-c); cash+=pr; realized[d.year]=realized.get(d.year,0)+pr-basis
            else:
                x=(tgt-cur)/(1+c); cash-=x*(1+c); lots.append([x/pp,x*(1+c)/(x/pp)])
            prev=W[i]
    pn=P[-1]; units=sum(u for u,_ in lots); liq=units*pn*(1-c); basis=sum(u*cc for u,cc in lots)
    net=realized.get(year,0.0)+(liq-basis)+carry; lat=rate*max(net,0)
    return cash+liq-lat, paid, lat
cfg=pd.read_parquet('/home/user/SBL/experiments/results/MASTER_search_configs.parquet')
top=cfg.sort_values('sr_ann',ascending=False).head(40)
rows=[]
cb=load('BTC').close.reindex(CAL)
def bh_after_tax(close,w):  # buy w at t0 with cost, hold, liquidate with latent tax
    wts=pd.Series(0.0,index=CAL); wts.iloc[1:]=w  # decided day0 close, held from day1 (consistent with strategies: first trade at CAL[1] using P[0])
    return own_sim(wts,close*fx)
for i,row in top.iterrows():
    fam=i.split(':')[0]
    if fam not in('trend','vol_regime'): continue
    m=pd.read_parquet(R+fam+'.meta.parquet').loc[i]; a=m.p_asset
    ex=pd.read_parquet(R+fam+'.exposure.parquet',columns=[i])[i].astype(float)
    if not set(np.unique(ex.round(6)))<= {0.0,1.0}: continue
    c=load(a).close.reindex(CAL).ffill()
    W=ex
    tw,paid,lat=own_sim(W,c*fx)
    # cross-check with pipeline sim (start where asset has a price)
    first=c.first_valid_index(); first=c.index[c.index.get_loc(first)+1]; wdf=pd.DataFrame({a:W}).loc[first:]; cl=pd.DataFrame({a:c*fx}).loc[c.index[c.index.get_loc(first)-1]:]
    try:
        o=simulate_after_tax(wdf,cl,C,TaxConfig(rate=0.22,method='FIFO',loss_mode='carry_forward',cash_drag=False),1.0)['terminal_after_tax']
    except Exception as e: o=np.nan
    pre=simulate_after_tax(wdf,cl,C,TaxConfig(enabled=False),1.0)['terminal_after_tax']
    # vm B&H: BTC weight w, buy at CAL[1], after tax
    wvm=float(cfg.loc[i,'vm_weight']); bh,_,_=bh_after_tax(cb,wvm); bhfull,_,_=bh_after_tax(cb,1.0)
    rows.append(dict(id=i,asset=a,pre_tax=pre,after_tax_own=tw,after_tax_pipeline=o,tax_paid_during=paid,latent=lat,vm_bh_after_tax=bh,btc_bh_after_tax=bhfull,sr_usd=cfg.loc[i,'sr_ann']))
d=pd.DataFrame(rows).set_index('id'); pd.set_option('display.width',250)
print("== after-tax NOK terminal wealth (1 NOK start, 2018-01..2023-12; asset flat until it has a price) ==")
print(d.round(3).head(15))
print('top configs beating vol-matched BTC B&H after tax:',(d.after_tax_own>d.vm_bh_after_tax).sum(),'of',len(d),'; own vs pipeline max abs diff',(d.after_tax_own-d.after_tax_pipeline).abs().max())
d.to_csv('/home/user/SBL/experiments/skeptic/cost/tax_nok.csv')
cs=load('SOL').close.reindex(CAL).ffill()
w=pd.Series(0.0,index=CAL); w.loc[cs.first_valid_index():]=1.0; w=w.shift(1).fillna(0)
sb,_,_=own_sim(w,cs*fx); print('SOL buy&hold after tax (NOK, from first price, 1 NOK start):',round(sb,2),' vs top-config after-tax median',round(d.after_tax_own.median(),1),' SOL B&H pre-tax 1+ret',round(cs.dropna().iloc[-1]/cs.dropna().iloc[0],1))
# per-year taxes for best config
