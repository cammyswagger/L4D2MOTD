import pathlib,subprocess,hashlib,json,struct,time,sys
r=pathlib.Path(__file__).resolve().parent.parent; key=str(r/'setup/autodl-ssh/REDACTED_SSH_KEY');host='root@REDACTED_HOST';ssh=['ssh.exe','-i',key,'-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=7','-p','REDACTED_PORT',host];N=8*1024*1024; name=sys.argv[1];assert name in ('umt5.gguf','wan22_vae.safetensors','fastwan.gguf');m=json.loads((r/'setup/manifest.json').read_text())['models/'+name]
code="""cd /root/autodl-tmp/lumaframe && /root/miniconda3/bin/python - <<'PY'
import pathlib,json,hashlib
n='MODEL_NAME';p=pathlib.Path('models/'+n+'.part');size=json.load(open('manifest.json'))['models/'+n]['size'];out=[]
with p.open('rb') as f:
 while size:
  count=min(size,8*1024*1024);out.append(hashlib.sha256(f.read(count)).hexdigest());size-=count
print(json.dumps(out))
PY
"""
a=json.loads(subprocess.run(ssh+['bash -s'],input=code.replace('MODEL_NAME',name).encode(),capture_output=True,check=True,timeout=180,creationflags=subprocess.CREATE_NO_WINDOW).stdout);local=r/'models'/name;bad=[];h=hashlib.sha256()
with local.open('rb') as f:
 for i,b in enumerate(iter(lambda:f.read(N),b'')):
  h.update(b)
  if hashlib.sha256(b).hexdigest()!=a[i]:bad.append(i)
assert h.hexdigest()==m['sha256'];print('bad chunks',len(bad),flush=True)
for offset in range(0,len(bad),4):
 chunk=bytearray()
 with local.open('rb') as f:
  for i in bad[offset:offset+4]:
   f.seek(i*N);b=f.read(min(N,m['size']-i*N));chunk.extend(struct.pack('>II',i,len(b)));chunk.extend(b)
 for attempt in range(3):
  try:
   out=subprocess.run(ssh+['cd /root/autodl-tmp/lumaframe && /root/miniconda3/bin/python -u repair_receive_batch.py '+name],input=chunk,capture_output=True,timeout=100,creationflags=subprocess.CREATE_NO_WINDOW)
   if out.returncode==0:print(out.stdout.decode(errors='replace'),flush=True);break
   print('batch retry',offset,out.returncode,flush=True)
  except subprocess.TimeoutExpired:print('batch timeout',offset,flush=True)
 else:raise RuntimeError('batch transfer blocked; progress retained')
final=subprocess.run(ssh+['cd /root/autodl-tmp/lumaframe && /root/miniconda3/bin/python -u repair_receive_batch.py '+name+' --final'],input=b'',capture_output=True,timeout=180,creationflags=subprocess.CREATE_NO_WINDOW);print(final.stdout.decode(errors='replace'),final.stderr.decode(errors='replace'));assert final.returncode==0
