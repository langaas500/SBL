import sys; sys.path.insert(0,'/home/user/SBL/experiments/skeptic')
from indep_lib import *
S=pd.read_parquet('/home/user/SBL/experiments/search/trend.parquet'); V=pd.read_parquet('/home/user/SBL/experiments/search/vol_regime.parquet')
sol=load('SOL'); c=sol.close
b=pd.read_parquet(D+'/binance/SOLUSDT.parquet'); cm=pd.read_parquet(D+'/coinmetrics/sol.parquet')
print('SOL CM first',cm['PriceUSD'].dropna().index.min(),'Binance first',b.index.min())
# overlap alignment CM vs Binance
ov=pd.concat([cm['PriceUSD'],b['close']],axis=1,keys=['cm','bn']).dropna(); ov=ov.loc[:END]
rr=ov.pct_change().dropna(); print('overlap days',len(ov),'corr daily rets',rr.cm.corr(rr.bn),'median |cm/bn-1|',(ov.cm/ov.bn-1).abs().median())
print('splice-day return:', c.pct_change().loc['2020-08-10':'2020-08-12'].round(3).to_dict())
print('largest daily abs returns:'); print(c.pct_change().abs().sort_values(ascending=False).head(6).round(3))
print('price Apr-Aug 2020 CM:',cm['PriceUSD'].loc['2020-04-10':'2020-08-10'].iloc[[0,30,60,90,120]].round(3).to_dict())
for name,ser in [('trend:04278',S['trend:04278']),('vol_regime:08780',V['vol_regime:08780'])]:
    s=ser.reindex(CAL)
    print(name,'by calendar year sum/Sharpe'); 
    print(pd.DataFrame({'sum':s.groupby(s.index.year).sum().round(3),'SR':s.groupby(s.index.year).apply(lambda x: sharpe(x) if x.std()>0 else np.nan).round(2)}).T)
    pre=s.loc[:'2020-08-10'].sum(); print(' P&L (log-ish sum) in CM-sourced window <=2020-08-10:',round(pre,3),' total',round(s.sum(),3))
    ex=s.copy(); ex.loc['2020-04-01':'2020-08-10']=0; print(' Sharpe excluding CM-sourced window', round(sharpe(ex),3))
# top-10 days share
s=S['trend:04278'].reindex(CAL); top=s.sort_values(ascending=False).head(10).sum(); print('top-10 days share of total sum',round(top/s.sum(),3))
# SOL buy and hold in-window
print('SOL B&H SR',round(sharpe(c.pct_change().reindex(CAL).fillna(0)),3),'BTC B&H SR',round(sharpe(load('BTC').close.pct_change().reindex(CAL).fillna(0)),3))
