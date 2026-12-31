from pathlib import Path
import urllib.request as u,hashlib,time,concurrent.futures as cf
root=Path(__file__).parent
name='LTX-2.5-Licon-MSR-V1.safetensors'
sha='d45cedd720e5819ccbe200a4b0ae01f7ae0e0d2966d700a24ebd4c7739515d4f'
url='https://huggingface.co/LiconStudio/LTX-2.5-Multiple-Subject-Reference/resolve/aa19b48f845995525d8ace60cdc89b842e951ce6/'+name
size=1308840536
def fetch(start):
    end=min(size,start+(8<<20))-1
    path=root/f'{start}.part'
    for i in range(9):
        if path.exists() and path.stat().st_size==end-start+1:return path
        try:
            request=u.Request(url+f'?download=true&part={start}&attempt={i}',headers={'Range':f'bytes={start}-{end}'})
            begin=time.monotonic()
            with u.urlopen(request,timeout=20) as r:
                if r.headers.get('Content-Range')!=f'bytes {start}-{end}/{size}':raise ValueError('bad range')
                data=bytearray()
                while buf:=r.read1(524288):
                    data.extend(buf)
                    if time.monotonic()-begin>15+i*7 and len(data)<(end-start+1)*.7:raise TimeoutError()
            if len(data)!=end-start+1:raise ValueError('bad length')
            path.write_bytes(data)
            return path
        except Exception as ex:print(start,type(ex).__name__,flush=True);time.sleep(1+i)
    raise RuntimeError(start)
with cf.ThreadPoolExecutor(10) as pool:
    parts=list(pool.map(fetch,range(0,size,8<<20)))
tmp=root/(name+'.partial')
with tmp.open('wb') as f:
    for p in parts:f.write(p.read_bytes())
assert hashlib.file_digest(tmp.open('rb'),'sha256').hexdigest()==sha
tmp.replace(root/name)
for p in parts:p.unlink()
print('Verified',flush=True)
