"""Read-only monitoring and explicit reconnect for the authorized AutoDL instance."""
import json, pathlib, subprocess, threading, time, urllib.request
import access, cloud
ROOT=pathlib.Path(__file__).resolve().parent
KEY=ROOT/'setup'/'autodl-ssh'/'REDACTED_SSH_KEY'
HOST='root@REDACTED_HOST'
SSH=['ssh.exe','-i',str(KEY),'-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','HostKeyAlias=[REDACTED_HOST]:17079','-o','ConnectTimeout=5','-p','REDACTED_PORT']
LOCK=threading.Lock(); CACHE={'state':'unchecked','message':'尚未检测','checked':0}; ACTIVE=False
SCRIPT="""cd /root/autodl-tmp/lumaframe && /root/miniconda3/bin/python - <<'PY'
import json, pathlib, subprocess, shutil
m={k:v for k,v in json.load(open('manifest.json')).items() if k in ('models/zimage.gguf','models/qwen.gguf','models/ae.safetensors')}
rows=[]
for name,meta in m.items():
 p=pathlib.Path(name); partial=pathlib.Path(name+'.part'); complete=p.is_file() and p.stat().st_size==meta['size']; got=meta['size'] if complete else min(meta['size'],partial.stat().st_size if partial.is_file() else 0)
 rows.append(dict(name=p.name,bytes=got,total=meta['size'],complete=complete))
try:
 q=subprocess.run(['nvidia-smi','--query-gpu=name,memory.total,memory.used,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=3); gpu=q.stdout.strip().splitlines()[0].split(',') if q.returncode==0 and q.stdout.strip() else []
except Exception:gpu=[]
exe=pathlib.Path('sd-build/bin/sd-cli'); exe=exe if exe.is_file() else pathlib.Path('/opt/sd/sd-cli')
print(json.dumps(dict(models=rows,gpu=gpu,engine=exe.is_file(),image_verified=pathlib.Path('fg3-image.verified').is_file(),ltx_verified=pathlib.Path('fg3-ltx.verified').is_file(),ffmpeg=bool(shutil.which('ffmpeg')),download=bool(subprocess.run(['pgrep','-f','^/root/miniconda3/bin/python -u get_models.py$'],capture_output=True).returncode==0),repairing=any(subprocess.run(['pgrep','-f',pat],capture_output=True).returncode==0 for pat in ['^/root/miniconda3/bin/python -u repair_models.py$','^/root/miniconda3/bin/python -u repair_fastwan.py$']),repair_log=' | '.join([line for name in ['repair.log','repair-fastwan.log'] if pathlib.Path(name).is_file() for line in pathlib.Path(name).read_text(errors='replace').splitlines()[-2:]]))))
PY
"""
def shell(script,timeout=12):
 if not KEY.is_file():raise RuntimeError('当前实例尚未授权 SSH 公钥')
 p=subprocess.run(SSH+[HOST,'bash -s'],input=script.encode(),capture_output=True,timeout=timeout,creationflags=subprocess.CREATE_NO_WINDOW)
 if p.returncode:raise RuntimeError('实例关机、SSH 不可达或授权失效')
 return p.stdout.decode('utf8','replace')
def get_health():
 token=access.settings().get('autodl');
 if not token:return {}
 try:return cloud.request('http://127.0.0.1:8797/health',token,timeout=2)
 except RuntimeError:return {}
def probe():
 try:
  info=json.loads(shell(SCRIPT)); rows=info.pop('models'); required={'zimage.gguf','qwen.gguf','ae.safetensors'}; ready={r['name'] for r in rows if r['complete']}; gpu=info.pop('gpu'); h=get_health()
  base=bool(gpu and info['engine'] and info['ffmpeg']);state='gpu' if gpu else 'no_gpu'
  return dict(info,state=state,message='显卡实例在线' if gpu else '无卡模式在线',gpu_name=gpu[0].strip() if gpu else '',gpu_memory=int(gpu[1]) if gpu else 0,gpu_used=int(gpu[2]) if gpu else 0,gpu_util=int(gpu[3]) if gpu else 0,downloaded=sum(r['bytes'] for r in rows),verified=sum(r['total'] for r in rows if r['complete']),verified_count=len(ready),total=sum(r['total'] for r in rows),models=rows,image_ready=base and required<=ready and bool(info.get('image_verified')),video_ready=base and bool(info.get('ltx_verified')) and bool(h.get('video_ready')),video_model=h.get('video_model',''),worker=bool(h.get('ready')),cancel_supported=bool(h.get('cancel')),checked=time.time())
 except (OSError,RuntimeError,ValueError,KeyError,IndexError,subprocess.TimeoutExpired):return dict(state='offline',message='实例不在线或 SSH 授权已变更',checked=time.time(),image_ready=False,video_ready=False,worker=False)
def refresh():
 global CACHE,ACTIVE
 with LOCK:
  if ACTIVE:return
  ACTIVE=True
 def run():
  global CACHE,ACTIVE
  val=probe()
  with LOCK:CACHE=val;ACTIVE=False
 threading.Thread(target=run,daemon=True).start()
def repair_status():
 import re
 out=[]
 for name,fn in [('zimage.gguf','repair-zimage-upload.log'),('umt5.gguf','repair-umt5.gguf-upload.log'),('wan22_vae.safetensors','repair-wan22_vae.safetensors-upload.log'),('fastwan.gguf','repair-fastwan.gguf-upload.log')]:
  p=ROOT/'setup'/fn
  if not p.exists():continue
  try:
   s=p.read_text(errors='replace');parts=s.rsplit('bad chunks ',1)
   if len(parts)<2:continue
   tail=parts[1];m=re.match(r'(\d+)',tail)
   if not m:continue
   total=int(m[1]);done=len(set(re.findall(r'patched (\d+)',tail)));complete='LOCAL_REPAIR_READY' in tail;failed='Traceback' in tail and not complete
   out.append(dict(name=name,total=total,done=min(done,total),complete=complete,failed=failed))
  except OSError:pass
 return out
def snapshot():
 with LOCK:out=dict(CACHE,checking=ACTIVE)
 out['repairs']=[]
 if any(not v['complete'] and not v['failed'] for v in out['repairs']):out['repairing']=True
 return out
def status():
 out=snapshot()
 if not out['checking'] and time.time()-out.get('checked',0)>25:refresh()
 return out
def reconnect():
 s=probe()
 if s['state']!='gpu' or not (s['image_ready'] or s['video_ready']):raise ValueError('请等待模型通过校验、运行程序安装完成，再手动开显卡。')
 if not s.get('worker'):
  shell("cd /root/autodl-tmp/lumaframe && test -s worker.key && (pgrep -f '^/root/miniconda3/bin/python -u worker.py$' >/dev/null || { nohup bash -c 'export LUMAFRAME_WORKER_KEY=$(cat worker.key); exec /root/miniconda3/bin/python -u worker.py' >> worker.log 2>&1 </dev/null & })")
  if not get_health():
   subprocess.Popen(SSH+['-o','ExitOnForwardFailure=yes','-o','ServerAliveInterval=20','-N','-L','127.0.0.1:8797:127.0.0.1:8797',HOST],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.DETACHED_PROCESS)
   for _ in range(8):
    time.sleep(1)
    if get_health():break
 if not get_health():raise ValueError('Worker 尚未连接，请检查现有实例和隧道。')
 refresh();return {'ok':True}
