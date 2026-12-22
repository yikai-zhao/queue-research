"""Verify official Binance bookTicker archives, replay and save as-of snapshots."""
import argparse
from datetime import datetime,timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import time
from zipfile import ZipFile

def digest(path):
    h=sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def replay(binary,archive,out):
    m=re.fullmatch(r'([A-Z0-9]+)-bookTicker-(\d{4}-\d{2}-\d{2})\.zip',archive.name)
    if not m: raise ValueError('not official archive name')
    symbol,day=m.groups()
    checksum=Path(str(archive)+'.CHECKSUM').read_text().split()
    actual=digest(archive)
    if len(checksum)!=2 or checksum[0]!=actual or checksum[1]!=archive.name:raise ValueError('official checksum mismatch')
    with ZipFile(archive) as z:
        names=z.namelist()
        if names!=[archive.stem+'.csv']:raise ValueError('unexpected archive contents')
        info=z.getinfo(names[0]); hint=min(35_000_000,info.file_size//85+1)
    start_ms=int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp()*1000)
    dest=out/(archive.stem+'.snapshots.csv')
    t=time.monotonic()
    decomp=subprocess.Popen(['unzip','-p',str(archive),names[0]],stdout=subprocess.PIPE)
    try:
        result=subprocess.run([str(binary.resolve()),str(start_ms),str(hint),str(dest)],stdin=decomp.stdout,capture_output=True,text=True)
        decomp.stdout.close()
        if decomp.wait()!=0 or result.returncode!=0:raise RuntimeError(f'archive/replay failure: {result.stderr}')
    finally:
        if decomp.poll() is None:decomp.kill();decomp.wait()
    report=json.loads(result.stdout)
    report.update(symbol=symbol,day=day,source_url=f'https://data.binance.vision/data/futures/um/daily/bookTicker/{symbol}/{archive.name}',archive_sha256=actual,checksum_url=f'https://data.binance.vision/data/futures/um/daily/bookTicker/{symbol}/{archive.name}.CHECKSUM',archive_bytes=archive.stat().st_size,inflated_bytes=info.file_size,snapshot_file=dest.name,snapshot_sha256=digest(dest),wall_with_decompression_s=time.monotonic()-t)
    (out/(archive.stem+'.report.json')).write_text(json.dumps(report,indent=2)+'\n')
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--binary',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('archives',type=Path,nargs='+');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for archive in a.archives:
        item=replay(a.binary,archive,a.out);rows.append(item);print(json.dumps(item),flush=True)
    result={'reports':rows,'input_rows':sum(x['input_rows'] for x in rows),'unique_valid_quotes':sum(x['unique_valid_quotes'] for x in rows),'scope':'historical futures best bid/ask updates, not full depth/order IDs, trades or FIFO queue position'}
    (a.out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
