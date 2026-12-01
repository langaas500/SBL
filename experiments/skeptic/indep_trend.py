import sys; sys.path.insert(0,'/home/user/SBL/experiments/skeptic')
from indep_lib import *
S = pd.read_parquet('/home/user/SBL/experiments/search/trend.parquet')
V = pd.read_parquet('/home/user/SBL/experiments/search/vol_regime.parquet')
res=[]
def cmp(name, mine, stored):
    stored = stored.reindex(CAL)
    d = (mine - stored).abs()
    res.append((name, sharpe(mine), sharpe(stored), float(d.max()), float(mine.corr(stored)), float(mine.sum()-stored.sum())))

sol = load('SOL'); c = sol.close
# trend:04278 donchian n=75 exit_frac .25, m=19
def donch(df, n, frac):
    m = max(2, int(round(n*frac)))
    hi = df.high.rolling(n).max().shift(1); lo = df.low.rolling(m).min().shift(1)
    sig = pd.Series(hyst((df.close>hi).values, (df.close<lo).values), index=df.index)
    return sig.shift(1).fillna(0)
cmp('trend:04278 SOL donch75/.25', net_from_weights(donch(sol,75,.25), c), S['trend:04278'])
cmp('trend:04268 SOL donch20/1', net_from_weights(donch(sol,20,1.0), c), S['trend:04268'])
# ewmac 16/32 cont1
def ewmac(df, f, s, mode):
    c = df.close; sig = c.pct_change().ewm(span=32, adjust=False, min_periods=32).std()
    raw = (c.ewm(span=f, adjust=False, min_periods=f).mean() - c.ewm(span=s, adjust=False, min_periods=s).mean())/(c*sig)
    w = {'binary': (raw>0).astype(float).where(raw.notna()), 'cont1': raw.clip(0,1), 'cont3': (raw/3).clip(0,1)}[mode]
    return w.shift(1).fillna(0)
cmp('trend:04312 SOL ewmac16/32 cont1', net_from_weights(ewmac(sol,16,32,'cont1'), c), S['trend:04312'])
# atr channel sma50 k0.5
def wilder_atr(df, n):
    pc = df.close.shift(1)
    tr = pd.concat([df.high-df.low,(df.high-pc).abs(),(df.low-pc).abs()],axis=1).max(axis=1)
    return tr.ewm(alpha=1/n, adjust=False, min_periods=n).mean()
def atrch(df, ma, n, k):
    c = df.close; M = c.rolling(n).mean() if ma=='sma' else c.ewm(span=n, adjust=False, min_periods=n).mean()
    a = wilder_atr(df,14)
    sig = pd.Series(hyst((c>M+k*a).values,(c<M-k*a).values), index=c.index)
    return sig.shift(1).fillna(0)
cmp('trend:04369 SOL atr sma50 k.5', net_from_weights(atrch(sol,'sma',50,.5), c), S['trend:04369'])
cmp('trend:04382 SOL atr ema20 k1', net_from_weights(atrch(sol,'ema',20,1.0), c), S['trend:04382'])
# BTC ma_cross sma 3/20 (trend:00001)
btc = load('BTC')
w = (btc.close.rolling(3).mean() > btc.close.rolling(20).mean()).astype(float).where(btc.close.rolling(20).mean().notna()).shift(1).fillna(0)
cmp('trend:00001 BTC sma3/20', net_from_weights(w, btc.close), S['trend:00001'])
# keltner SOL EMA50 k=2 exit mid (vol_regime:08780)
def keltner(df, n, k, exit_):
    c=df.close; M=c.ewm(span=n, adjust=False, min_periods=n).mean(); a=wilder_atr(df,20)
    ex = (c<M) if exit_=='mid' else (c<M-k*a)
    sig = pd.Series(hyst((c>M+k*a).values, ex.values), index=c.index)
    return sig.shift(1).fillna(0)
cmp('vol_regime:08780 SOL keltner50 k2 mid', net_from_weights(keltner(sol,50,2.0,'mid'), c), V['vol_regime:08780'])
# the keltner ATR here uses ATR20; try alternatives if mismatch
cmp('vol_regime:08782 SOL keltner50 k3 mid', net_from_weights(keltner(sol,50,3.0,'mid'), c), V['vol_regime:08782'])
out = pd.DataFrame(res, columns=['config','SR_mine','SR_stored','max_abs_daily_diff','corr','sum_diff'])
pd.set_option('display.width',250); print(out.to_string())
