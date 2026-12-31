"""Run the actual two-stage local engine in an isolated workspace."""
import json,shutil,time
import engine as e
base=e.ROOT/'qa-local-20261229'
folder=base/'guided'
folder.mkdir(exist_ok=False)
e.LIB=folder/'lib';e.WORK=folder/'raw';e.LOG=folder/'log';e.OUTPUT=folder
for p in [e.LIB,e.WORK,e.LOG]:p.mkdir()
j=e.create_job(dict(provider='local',mode='t2v',level='draft',aspect='wide',style='plain',seconds=2,
    seed=1217,keyframe=True,compose=True,
    still_prompt=json.loads((base/'t2i'/'result.json').read_text('utf8'))['prompt'],
    prompt='The fox lifts its head very slightly and blinks. Snow falls slowly. Steady camera.'))
start=time.monotonic()
def update(**kw):
    j.update(kw)
    if kw.get('progress')==10 and not j.get('first_seconds'):
        j['first_seconds']=round(time.monotonic()-start,2)
    print(round(time.monotonic()-start,2),kw.get('progress'),flush=True)
inst=e.Inference(j,update);inst.run()
j.update(elapsed=round(time.monotonic()-start,2),status='done',progress=100)
shutil.copyfile(e.LIB/(j['id']+'-input.png'),folder/'sample.png')
shutil.copyfile(e.OUTPUT/j['file'],folder/'sample.mp4')
(folder/'result.json').write_text(json.dumps(j,ensure_ascii=False,indent=2),encoding='utf8')
print('PASS',j['elapsed'],flush=True)
