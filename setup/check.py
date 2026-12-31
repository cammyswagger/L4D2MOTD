"""Offline installation and media checks, no downloads."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess as sp
import sys
import urllib.error
import urllib.request as u
import engine as e

def integrity():
    manifest=json.loads((e.ROOT/'setup/manifest.json').read_text('utf-8'))
    for file,details in manifest.items():
        path=e.ROOT/file
        with path.open('rb') as f:
            digest=hashlib.file_digest(f,'sha256').hexdigest()
        assert details['sha256']==digest,file
        print('sha256 ok',file,flush=True)

def server():
    url='http://127.0.0.1:8796'
    st=json.load(u.urlopen(url+'/api/state',timeout=4))
    assert st['app']=='LumaFrame' and st['image'] and st['video']
    for path,token,origin,expected,payload in [
       ('/api/new','',url,403,{}),
       ('/api/new',st['key'],'https://example.org',403,{}),
       ('/api/new',st['key'],url,400,{}),
       ('/api/new',st['key'],url,400,dict(mode='i2v',prompt='test',level='normal',seconds=2,style='plain',aspect='wide')),
       ('/api/new',st['key'],url,400,dict(mode='t2i',prompt='<lora:path:1>',level='normal',style='plain',aspect='tall')),
       ('/api/new',st['key'],url,400,dict(mode='t2v',prompt='test',level='normal',seconds=99,style='plain',aspect='wide')),
       ('/api/cancel',st['key'],url,200,{'id':'test'}),
    ]:
        req=u.Request(url+path,json.dumps(payload).encode(),{'Content-Type':'application/json','Origin':origin,'X-Studio-Key':token})
        try:
            with u.urlopen(req,timeout=5) as r: code=r.status
        except urllib.error.HTTPError as err: code=err.code
        assert code==expected,(path,code)
    for path in ['/models/fastwan.gguf','/file/../app.py','/library/','/app.py','/logs/studio.log']:
        try:
            u.urlopen(url+path,timeout=4)
        except urllib.error.HTTPError as err:
            assert err.code==404
        else:
            raise AssertionError(path)
    print('server and request validation ok')
    warnings=[]
    count=0
    for j in st['jobs']:
        if j['status']!='done':
            continue
        req=u.Request(url+'/file/'+j['file'],headers={'Range':'bytes=12-27'})
        with u.urlopen(req,timeout=5) as r:
            assert r.status==206 and len(r.read())==16
        count+=1
        try:verify(j)
        except (AssertionError,sp.CalledProcessError,KeyError,struct.error) as err:
            warnings.append((j['id'],str(err)[:160] or type(err).__name__))
    print('Inspected',count,'finished files. Warnings:',len(warnings))
    for item in warnings:print('REVIEW',*item)
    if warnings:raise SystemExit(1)

def verify(j):
    path=e.OUTPUT/j['file']
    if j['mode']=='t2i':
        data=path.read_bytes()
        assert list(struct.unpack('>II',data[16:24]))==j['target']
        print('PNG',j['id'],j['target'],len(data),'bytes',j['elapsed'],'s')
        return
    result=sp.run([e.FF,'-nostdin','-hide_banner','-v','info','-threads','3','-i',str(path),'-vf','scale=64:36,format=gray','-fps_mode','passthrough','-f','rawvideo','pipe:1'],
                  capture_output=True,check=True,creationflags=e.FLAGS)
    inf=result.stderr.decode('utf8','replace')
    assert '24 fps' in inf and 'h264' in inf and f"{j['target'][0]}x{j['target'][1]}" in inf, 'Check codec, resolution or fps'
    frames=[result.stdout[i:i+2304] for i in range(0,len(result.stdout),2304)]
    assert len(frames)==j['seconds']*24, f"expected {j['seconds']*24} frames, got {len(frames)}"
    delta=max(sum(abs(a-b) for a,b in zip(frames[0],fr))/2304 for fr in frames)
    assert delta>0.1,'Very little motion'
    print('MP4',j['mode'],j['id'],j['target'],len(frames),'frames, max luma change',round(delta,1),'elapsed',j['elapsed'],'s')

if __name__=='__main__':
    if '--hash' in sys.argv:
        integrity()
    if '--server' in sys.argv:
        server()
