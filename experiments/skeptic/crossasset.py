"""Does the 'SOL trend edge' replicate on OTHER assets of the point-in-time universe (incl. coins that died inside the window)?
Close-only rules (Donchian 75/19, EWMAC 16/32 cont1, SMA 50/200, price>SMA100). Rows <= 2023-12-31 only."""
import sys; sys.path.insert(0,'/home/user/SBL/experiments/skeptic')
from indep_lib import *
import warnings; warnings.filterwarnings('ignore')
u=pd.read_parquet(D+'/universe/pit_top150_daily.parquet'); u=u[(u.time<=END)&(u.time>=START-pd.Timedelta(days=400))]
assets=sorted(u.asset.unique())
rows=[]
def donch(c,n,fr):
    m=max(2,int(round(n*fr))); hi=c.rolling(n).max().shift(1); lo=c.rolling(m).min().shift(1)
    return pd.Series(hyst((c>hi).values,(c<lo).values),index=c.index).shift(1).fillna(0)
def ewmac(c):
    sig=c.pct_change().ewm(span=32,adjust=False,min_periods=32).std()
    raw=(c.ewm(span=16,adjust=False,min_periods=16).mean()-c.ewm(span=32*1,adjust=False,min_periods=32).mean())/(c*sig)
    return raw.clip(0,1).shift(1).fillna(0)
for a in assets:
    try:
        cm=pd.read_parquet(f'{D}/coinmetrics/{a}.parquet')
    except FileNotFoundError: continue
    s=(cm['PriceUSD'].fillna(cm['ReferenceRateUSD']) if 'ReferenceRateUSD' in cm else cm['PriceUSD']).dropna().loc[:END]
    s=s[~s.index.duplicated()]
    if len(s.loc[START:])<500: continue
    s=s.reindex(pd.date_range(s.index.min(),s.index.max(),freq='1D')).ffill(limit=3)
    r=s.pct_change(); r=r.where(r<9,0.0)
    c=np.exp(np.log1p(r.fillna(0)).cumsum())      # glitch-cleaned level
    dead = s.index.max() < END-pd.Timedelta(days=15)
    d={}
    for nm,w in [('donch75',donch(c,75,.25)),('ewmac16_32',ewmac(c)),('ma50_200',(c.rolling(50).mean()>c.rolling(200).mean()).astype(float).shift(1).fillna(0)),('p>sma100',(c>c.rolling(100).mean()).astype(float).shift(1).fillna(0))]:
        W=w.reindex(CAL).fillna(0.0); rr=r.reindex(CAL).fillna(0.0)
        net=W*rr-W.diff().abs().fillna(W.abs())*COST
        d[nm]=sharpe(net)
    bh=sharpe(r.reindex(CAL).fillna(0.0))
    rows.append(dict(asset=a,dead_in_window=dead,n_days=len(s.loc[START:]),bh=bh,**d))
df=pd.DataFrame(rows); df.to_csv('/home/user/SBL/experiments/skeptic/crossasset.csv',index=False)
rules=['donch75','ewmac16_32','ma50_200','p>sma100']
print('assets',len(df),'dead in window',int(df.dead_in_window.sum()))
print(df[rules+['bh']].describe().loc[['mean','50%','max']].round(2))
print('by dead flag (median SR):'); print(df.groupby('dead_in_window')[rules+['bh']].median().round(2))
print('share with SR>1:',(df[rules]>1).mean().round(3).to_dict())
print('SOL row:',df[df.asset=='sol'].round(2).to_dict('records'))
print(df.sort_values('donch75',ascending=False).head(8)[['asset','dead_in_window','n_days','bh']+rules].round(2))
