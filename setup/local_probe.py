"""Offline-only diagnostics. Exercise installed CPU engine in a disposable work/library tree."""
import base64, hashlib, json, os, sys, time, shutil, subprocess
from pathlib import Path
import engine as e
out=e.ROOT/'qa-local-20261229'
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def inventory():
    known=json.loads((e.ROOT/'setup'/'manifest.json').read_text(encoding='utf8'))
    report={}
    for name,data in known.items():
        path=e.ROOT/name
        report[name]={'exists':path.exists(),'size':path.stat().st_size if path.is_file() else 0,'sha256':digest(path) if path.is_file() else '', 'source':data.get('url','')}
        report[name]['verified']=report[name]['sha256']==data['sha256'] and report[name]['size']==data['size']
    (out/'checksums.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print('Inventory',len(report),'failed',[k for k,v in report.items() if not v['verified']],flush=True)

def original():
    snapshot={}
    for folder in ('outputs','library','recycle'):
        for f in (e.ROOT/folder).rglob('*'):
            if f.is_file():snapshot[f.relative_to(e.ROOT).as_posix()]=digest(f)
    record=out/'original-sha256.json'
    if not record.exists():
        with record.open('x') as f:json.dump(snapshot,f,indent=2)
    baseline=json.loads(record.read_text())
    changed=[k for k,v in baseline.items() if snapshot.get(k)!=v]
    print('Original files',len(baseline),'changed or missing',len(changed),flush=True)
    if changed:raise ValueError('Review changes')

def render(kind):
    mode='i2v' if kind.startswith('i2v') else 't2i' if kind.startswith('t2i') else 't2v'
    folder=out/kind
    folder.mkdir(parents=True,exist_ok=False)
    e.LIB=folder/'lib';e.LOG=folder/'log';e.WORK=folder/'raw';e.OUTPUT=folder
    for d in (e.LIB,e.LOG,e.WORK):d.mkdir()
    prompt='A small red fox stands in a snowy pine forest. It slowly turns its head toward the camera, ears twitching as snow drifts down. Soft winter daylight, steady medium shot, natural wildlife photography.'
    if mode=='t2i':prompt='A tiny red fox sitting in soft snow in a pine forest, soft winter light, detailed orange fur, centered composition, natural wildlife photography.'
    data=dict(mode=mode,aspect='wide',level='normal' if mode=='t2v' else 'draft',seed=1217,style='plain',prompt=prompt,seconds=2,provider='local')
    if mode=='i2v':
        img=out/'t2i'/'sample.png'
        data['source']='data:image/png;base64,'+base64.b64encode(img.read_bytes()).decode('ascii')
        data['prompt']='The fox lifts its head very slightly and blinks. Snow falls slowly. Steady camera.'
    j=e.create_job(data)
    def update(**kw):j.update(kw)
    runner=e.Inference(j,update)
    start=time.monotonic()
    if kind=='t2v-baseline' or kind.endswith('-full'):
        runner.folder.mkdir()
        args=runner.command()
        if kind.endswith('-full') and '--tae' in args:
            i=args.index('--tae');args[i:i+2]=['--vae-tiling','--vae-tile-size','256x256','--vae-tile-overlap','0.25']
        runner.call(args,True)
        result=runner.encode()
    else:
        runner.run()
        result=folder/j['file']
    elapsed=round(time.monotonic()-start,2)
    target=folder/('sample.png' if mode=='t2i' else 'sample.mp4')
    shutil.copyfile(result,target)
    j.update(elapsed=elapsed,size=target.stat().st_size,hash=digest(target))
    (folder/'result.json').write_text(json.dumps(j,ensure_ascii=False,indent=2),encoding='utf8')
    print('PASS',kind,j['width'],j['height'],j['size'],elapsed,flush=True)
if __name__=='__main__':
    for kind in sys.argv[1:]:
        if kind=='inventory': inventory()
        elif kind=='original':original()
        elif kind in ('t2v-baseline','t2v-full','t2v-final','t2i','i2v','i2v-full'):
            print('Starting',kind,time.ctime(),flush=True);render(kind)
        else:raise ValueError('Unknown case')
