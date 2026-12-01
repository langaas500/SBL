import sys; sys.path.insert(0,'/home/user/SBL/experiments/skeptic')
from indep_lib import *
S=pd.read_parquet('/home/user/SBL/experiments/search/trend.parquet')
df=pd.read_parquet('/home/user/SBL/data/spot_intraday/binance_SOLUSDT_1h.parquet')
print(df.index.min(), df.index.max(), len(df), df.columns.tolist()[:6])
df=df.loc[:pd.Timestamp('2023-12-31 23:00',tz='UTC')]
g=pd.date_range(df.index[0],df.index[-1],freq='1h')
c=df['close'].reindex(g).ffill(); h=df['high'].reindex(g).fillna(c); l=df['low'].reindex(g).fillna(c)
n=2160; m=max(2,int(round(n*.25)))
hi=h.rolling(n).max().shift(1); lo=l.rolling(m).min().shift(1)
sig=pd.Series(hyst((c>hi).values,(c<lo).values),index=g).shift(1).fillna(0.0)
hcal=pd.date_range(CAL[0],CAL[-1]+pd.Timedelta(hours=23),freq='1h')
w=sig.reindex(hcal).fillna(0.0); r=c.pct_change().reindex(hcal).fillna(0.0)
gross=(w*r).groupby(hcal.floor('D')).sum(); to=w.diff().abs().fillna(w.abs()).groupby(hcal.floor('D')).sum()
avail=c.reindex(hcal).notna().groupby(hcal.floor('D')).any()
gross[~avail.reindex(gross.index).values]=0.0
net=(gross-to*COST).reindex(CAL)
st=S['trend:09369'].reindex(CAL)
print('trend:09369 hourly SOL donch2160/.25 mine SR',sharpe(net),'stored',sharpe(st),'maxdiff',(net-st).abs().max(),'corr',net.corr(st))
