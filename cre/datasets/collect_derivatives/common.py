"""Shared helpers for derivatives collectors (public unauthenticated endpoints only; polite retries)."""
import hashlib, io, json, re, time, zipfile, threading
from pathlib import Path
import pandas as pd, requests

ROOT = Path('/home/user/SBL')
OUT = ROOT / 'data' / 'derivatives'
RAW = ROOT / 'data' / 'raw' / 'derivatives'
S3 = 'https://s3-ap-northeast-1.amazonaws.com/data.binance.vision'
CDN = 'https://data.binance.vision/'
_tl = threading.local()

def sess():
    if not hasattr(_tl, 's'):
        _tl.s = requests.Session()
        _tl.s.headers['User-Agent'] = 'research-data-collector/1.0'
    return _tl.s

def get(url, params=None, retries=6, timeout=60, json_body=None, raw=False):
    """GET (or POST when json_body) with exponential backoff. Returns Response or None on 403/404/451."""
    for i in range(retries):
        try:
            if json_body is not None:
                r = sess().post(url, json=json_body, timeout=timeout)
            else:
                r = sess().get(url, params=params, timeout=timeout)
            if r.status_code == 200:
                return r
            if r.status_code in (403, 404, 451):
                return None
            if r.status_code == 429:
                time.sleep(5 * (i + 1))
        except requests.RequestException:
            pass
        time.sleep(min(1.5 ** i, 20))
    return None

def s3_list(prefix, delimiter=None, suffix='.zip'):
    """List keys (or common prefixes when delimiter) under an S3 prefix, with pagination."""
    out, marker = [], None
    for _ in range(200):
        p = {'prefix': prefix, 'max-keys': 1000}
        if delimiter: p['delimiter'] = delimiter
        if marker: p['marker'] = marker
        r = get(S3, params=p)
        if r is None: break
        if delimiter:
            ks = re.findall(r'<Prefix>([^<]+)</Prefix>', r.text)
            out += [k for k in ks if k != prefix]
        else:
            ks = re.findall(r'<Key>([^<]+)</Key>', r.text)
            out += [k for k in ks if k.endswith(suffix)]
        if '<IsTruncated>true</IsTruncated>' in r.text:
            marker = (re.findall(r'<NextMarker>([^<]+)</NextMarker>', r.text) or [ks[-1] if ks else None])[0]
            if marker is None: break
        else: break
    return out

def sha(b): return hashlib.sha256(b).hexdigest()

def zip_csv(b, **kw):
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        return pd.read_csv(z.open(z.namelist()[0]), **kw)

def to_ts(s, unit=None):
    s = pd.to_numeric(s).astype('int64')
    if unit is None:
        unit = 'us' if s.iloc[0] > 10**14 else 'ms'
    return pd.DatetimeIndex(pd.to_datetime(s, unit=unit, utc=True), name='time')

def save(df, sub, name):
    p = OUT / sub; p.mkdir(parents=True, exist_ok=True)
    f = p / f'{name}.parquet'
    df = df[~df.index.duplicated(keep='last')].sort_index()
    df.to_parquet(f, compression='zstd')
    return f

def save_raw(sub, name, data: bytes):
    """Raw downloads are never overwritten."""
    p = RAW / sub; p.mkdir(parents=True, exist_ok=True)
    f = p / name
    if not f.exists():
        f.write_bytes(data)
    return f
