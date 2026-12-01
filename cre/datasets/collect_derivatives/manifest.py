"""Build data/manifest/derivatives.json from the files on disk."""
import hashlib, json, datetime as dt
from pathlib import Path
import pandas as pd
ROOT = Path('/home/user/SBL'); D = ROOT / 'data' / 'derivatives'
files = {}; series = {}
for p in sorted(D.glob('*/*.parquet')):
    h = hashlib.sha256(p.read_bytes()).hexdigest()
    d = pd.read_parquet(p)
    # gaps: count of gaps > 3x median spacing
    ix = d.index; gaps = 0
    if len(ix) > 3:
        dd = ix.to_series().diff().dropna(); med = dd.median(); gaps = int((dd > 3 * med).sum())
    key = f'{p.parent.name}/{p.name}'
    files[key] = dict(sha256=h, bytes=p.stat().st_size, rows=len(d), first=str(ix.min()), last=str(ix.max()), gaps_gt_3x_median=gaps, columns=list(d.columns))
    s = series.setdefault(p.parent.name, dict(n_files=0, rows=0, bytes=0, first=None, last=None))
    s['n_files'] += 1; s['rows'] += len(d); s['bytes'] += p.stat().st_size
    s['first'] = str(min(filter(None, [s['first'], str(ix.min())]))); s['last'] = str(max(filter(None, [s['last'], str(ix.max())])))
META = json.load(open(Path(__file__).with_name('meta.json')))
out = dict(category='derivatives', collected_utc=str(dt.datetime.now(dt.timezone.utc)), series=series, files=files, **META)
out['total_bytes_parquet'] = sum(f['bytes'] for f in files.values())
(ROOT / 'data' / 'manifest').mkdir(exist_ok=True)
(ROOT / 'data' / 'manifest' / 'derivatives.json').write_text(json.dumps(out, indent=1))
print(len(files), out['total_bytes_parquet'] / 1e6, 'MB')
