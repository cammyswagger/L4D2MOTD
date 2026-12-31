"""Compare old and new finishing on identical native frames; test footage only."""
from pathlib import Path
import json,shutil,sys,time,subprocess
import engine as e

def finish(kind,motion):
    root=e.ROOT/'qa-local-20261229'
    src=root/kind
    data=json.loads((src/'result.json').read_text('utf8'))
    data.update(decoder='full' if kind.endswith('full') else 'tiny',motion=motion)
    folder=root/(kind+'-'+motion)
    folder.mkdir(exist_ok=True)
    e.WORK=folder/'raw';e.LOG=folder/'log';e.LIB=src/'lib'
    e.LOG.mkdir(exist_ok=True)
    runner=e.Inference(data,lambda **info:data.update(info))
    runner.folder.mkdir(exist_ok=True,parents=True)
    for p in (src/'raw'/data['id']).glob('f*.png'):
        shutil.copyfile(p,runner.folder/p.name)
    for name in ['video.mp4','balanced.yuv','frames.yuv']:
        (runner.folder/name).unlink(missing_ok=True)
    start=time.monotonic()
    target=runner.encode()
    shutil.copyfile(target,folder/'sample.mp4')
    data.update(encode_seconds=round(time.monotonic()-start,2),status='done')
    data.pop('hash',None);data.pop('size',None)
    (folder/'result.json').write_text(json.dumps(data,indent=2),encoding='utf8')
    print(kind,motion,data['trimmed_frames'],data['detected_cuts'],data['encode_seconds'],flush=True)
if __name__=='__main__':
    for mode in ['smooth','hold']:finish(sys.argv[1],mode)
