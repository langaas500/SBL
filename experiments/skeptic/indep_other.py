import sys; sys.path.insert(0,'/home/user/SBL/experiments/skeptic')
from indep_lib import *
R='/home/user/SBL/experiments/search/'
res=[]
def cmp(name, mine, stored):
    stored = stored.reindex(CAL); d=(mine-stored).abs()
    res.append((name, sharpe(mine), sharpe(stored), float(d.max()), float(mine.corr(stored)), int((d>1e-9).sum())))

# ---------- momentum_vol: tsmom_vt LINK L365 skip30 std20 tv0.6 rebal30 th0 (momentum_vol:06163) -------------
M = pd.read_parquet(R+'momentum_vol.parquet')
def tsmom_vt(df, L, s, k, tv, rebal, vt=True):
    c=df.close; r=c.pct_change()
    sig=(c.shift(s)/c.shift(s+L)-1>0).astype(float).where((c.shift(s)/c.shift(s+L)).notna(),0.0)
    sd=r.rolling(k, min_periods=k).std()*np.sqrt(365)
    w = sig*np.minimum(1, tv/sd) if vt else sig
    w = w.where(sd.notna() & (sd>0), 0.0) if vt else w
    days=(c.index - pd.Timestamp('1970-01-01',tz='UTC')).days
    reb = pd.Series(days % rebal == 0, index=c.index)
    held = w.where(reb).ffill().fillna(0.0)      # decision at close t, held over t+1
    return held.shift(1).fillna(0.0)
link=load('LINK')
cmp('momentum_vol:06163 LINK vt L365 s30 std20 tv.6 r30', net_from_weights(tsmom_vt(link,365,30,20,0.6,30), link.close), M['momentum_vol:06163'])
mm=pd.read_parquet(R+'momentum_vol.meta.parquet')
sel=mm[(mm.p_block=='A_tsmom_binary')&(mm.p_asset=='BTC')&(mm.p_L==90)&(mm.p_skip==0)&(mm.p_rebal==7)&(mm.p_th==0)].index
print('binary cfg', list(sel))
btc=load('BTC')
cmp(f'{sel[0]} BTC binary L90 s0 r7', net_from_weights(tsmom_vt(btc,90,0,20,1,7,vt=False), btc.close), M[sel[0]])

# ---------- mean_reversion:03895 ETH zscore n50 k3 time-exit 10, sma200 filter, no stop ---------------------
MR = pd.read_parquet(R+'mean_reversion.parquet')
def mr_z(df, n, k, H, filt=True):
    c=df.close; x=np.log(c); z=(x-x.rolling(n).mean())/x.rolling(n).std()
    E=((z<-k) & ((c>c.rolling(200).mean()) if filt else True)).fillna(False).values
    p=0; hb=0; w=np.zeros(len(c))
    for d in range(len(c)-1):
        if p==1: hb+=1
        if p==1 and hb>=H: newp=0
        elif p==1: newp=1
        else:
            newp=1 if E[d] else 0; hb=0
        w[d+1]=newp; p=newp
    return pd.Series(w,index=c.index)
eth=load('ETH')
cmp('mean_reversion:03895 ETH z50 k3 time10 sma', net_from_weights(mr_z(eth,50,3,10), eth.close), MR['mean_reversion:03895'])

# ---------- calendar_flow:03293 halving a=0 L=12, EW6, no filter ----------------------------------------------
CF = pd.read_parquet(R+'calendar_flow.parquet')
halv=[pd.Timestamp(x,tz='UTC') for x in ('2012-11-28','2016-07-09','2020-05-11')]
def halv_w(idx,a,L):
    g=pd.Series(0.0,index=idx)
    for h in halv:
        ds=(idx-h).days
        g[(ds>=30*a)&(ds<30*(a+L))]=1.0
    return g.shift(1).fillna(0.0)
nets=[]
for a_ in ['BTC','ETH','BNB','XRP','ADA','LTC']:
    d=load(a_); nets.append(net_from_weights(halv_w(d.index,0,12), d.close))
cmp('calendar_flow:03293 halving a0 L12 EW6', sum(nets)/6, CF['calendar_flow:03293'])

# ---------- allocation_overlays:00545 BTC sma10 rf0 event -----------------------------------------------------
AO = pd.read_parquet(R+'allocation_overlays.parquet')
c=btc.close
w=((c>c.rolling(10).mean()).astype(float).where(c.rolling(10).mean().notna(),0.0)).shift(1).fillna(0.0)
cmp('allocation_overlays:00545 BTC sma10 rf0', net_from_weights(w,c), AO['allocation_overlays:00545'])
mo=pd.read_parquet(R+'allocation_overlays.meta.parquet')
s2=mo[(mo.p_group=='sma')&(mo.p_asset=='BTC')&(mo.p_sma_n==200)&(mo.p_risk_frac==0)&(mo.p_rebal=='event')].index[0]
w=((c>c.rolling(200).mean()).astype(float).where(c.rolling(200).mean().notna(),0.0)).shift(1).fillna(0.0)
cmp(f'{s2} BTC sma200 rf0', net_from_weights(w,c), AO[s2])

# ---------- derivs_signals:02514 SOL funding f_z n7 L90 above .5 long_when; 02521 below -.5 flat_when --------
DS = pd.read_parquet(R+'derivs_signals.parquet')
f=pd.read_parquet('/home/user/SBL/data/derivatives/binance_um_funding/SOLUSDT.parquet')['funding_rate']
f=f[f.index<=END+pd.Timedelta(days=1)-pd.Timedelta(nanoseconds=1)]            # hard truncate
fd=f.groupby(f.index.floor('D')).sum()
fd=fd.reindex(pd.date_range(fd.index.min(), END, freq='1D', tz='UTC'))          # missing days NaN
def fz(fd,n,L):
    m=fd.rolling(n,min_periods=n).mean()*365*100
    return (m-m.rolling(L,min_periods=L).mean())/m.rolling(L,min_periods=L).std()
z=fz(fd,7,90)
sol=load('SOL'); cs=sol.close
def sigw(cond, act):
    cond=cond.reindex(cs.index)
    base=cond.astype(float).where(cond.notna()) 
    if act=='long_when': w=base.fillna(0.0)
    else: w=(1-base).where(base.notna()).fillna(0.0)
    return w.shift(1).fillna(0.0)
cmp('derivs_signals:02514 SOL f_z7/90 >.5 long', net_from_weights(sigw(z>0.5,'long_when'), cs), DS['derivs_signals:02514'])
cmp('derivs_signals:02521 SOL f_z7/90 <-.5 flat', net_from_weights(sigw(z<-0.5,'flat_when'), cs), DS['derivs_signals:02521'])

# ---------- onchain_macro:04646 BTC CPI rt xlag0 rank730 q.5 below w_off0 -------------------------------------
OM = pd.read_parquet(R+'onchain_macro.parquet')
v=pd.read_parquet('/home/user/SBL/data/sentiment_macro/alfred/CPIAUCSL_monthly_vintages.parquet')
v=v[v['vintage']<=END]
vals={}
for vint,g in v.groupby('vintage'):
    s=g.set_index('obs_date')['value'].sort_index(); last=s.index[-1]
    prev=last-pd.DateOffset(years=1)
    if prev in s.index: vals[vint]=(s.iloc[-1]/s[prev]-1, last)
yoy=pd.Series({k:a for k,(a,b) in vals.items()})
yoy.index=yoy.index+pd.Timedelta(days=1)     # snapshot +1 +xlag(0)
daily=pd.date_range(pd.Timestamp('2010-01-01',tz='UTC'),END,freq='1D')
x=yoy.reindex(daily).ffill(limit=70)
Q=x.rolling(730,min_periods=730).quantile(0.5)
gate=(x<Q).where(x.notna()&Q.notna())
cb=btc.close
w=gate.reindex(cb.index).astype(float).fillna(0.0).shift(1).fillna(0.0)
cmp('onchain_macro:04646 BTC CPI rt x0 rank730 q.5 below', net_from_weights(w,cb), OM['onchain_macro:04646'])
out=pd.DataFrame(res,columns=['config','SR_mine','SR_stored','max_abs_diff','corr','n_days_diff>1e-9'])
pd.set_option('display.width',250); print(out.to_string())

# ---- diagnostics of the two differences
print('--- diag')
st=DS['derivs_signals:02521'].reindex(CAL); mine=net_from_weights(sigw(z<-0.5,'flat_when'), cs)
d=(mine-st).abs(); idx=d[d>1e-9].index
print(idx.min(), idx.max(), len(idx)); print(pd.DataFrame({'mine':mine[idx],'st':st[idx]}).head(8))
print('z on those dates', z.reindex(idx[:5]-pd.Timedelta(days=1)))
print('NaN days in fd:', fd.isna().sum(), fd[fd.isna()].index[:5])
idx2=((net_from_weights(sum([halv_w(load(a_).index,0,12) for a_ in ['BTC']]),btc.close)))
st2=CF['calendar_flow:03293'].reindex(CAL); m2=sum(nets)/6; dd=(m2-st2).abs(); print(dd[dd>1e-9])
