import concurrent.futures as cf, urllib.request as u, pathlib as p, hashlib, os, sys, json, time
root=p.Path(__file__).resolve().parents[1]
os.chdir(root)
files=[
 ("WanVideo_comfy","taew2_1.safetensors","tiny.safetensors"),
 ("WanVideo_comfy","LoRAs/rCM/Wan_2_1_T2V_1_3B_480p_rCM_lora_average_rank_64_bf16.safetensors","rcm.safetensors"),
 ("Wan_2.1_ComfyUI_repackaged","split_files/vae/wan_2.1_vae.safetensors","wan_vae.safetensors"),
 ("Wan2.1-T2V-1.3B-GGUF","Wan2.1-T2V-1.3B-Q8_0.gguf","wan13.gguf"),
 ("umt5-xxl-encoder-gguf","umt5-xxl-encoder-Q4_K_M.gguf","umt5.gguf"),
 ("WanVideo_comfy","Wan21_CausVid_bidirect2_T2V_1_3B_lora_rank32.safetensors","causvid.safetensors"),
 ("WanVideo_comfy","taew2_2.safetensors","tiny22.safetensors"),
 ("FastWan2.2-TI2V-5B-FullAttn-GGUF","FastWan2.2-TI2V-5B-q6_k.gguf","fastwan.gguf"),
 ("Wan_2.2_ComfyUI_Repackaged","split_files/vae/wan2.2_vae.safetensors","wan22_vae.safetensors"),
 ("z_image_turbo","split_files/vae/ae.safetensors","ae.safetensors"),
 ("Qwen3-4B-Instruct-2507-GGUF","Qwen3-4B-Instruct-2507-Q4_K_M.gguf","qwen.gguf"),
 ("Z-Image-Turbo-GGUF","z_image_turbo-Q4_K.gguf","zimage.gguf"),
]
def sha(file):
 with file.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def get(key):
 info,name,out=files[key]
 meta=json.loads(p.Path("setup",info+".json").read_text())
 a=next(x for x in meta["siblings"] if x["rfilename"]==name)
 url='https://huggingface.co/'+meta["id"]+'/resolve/'+meta['sha']+'/'+name
 size,digest=a["size"],a['lfs']['sha256']
 dst=p.Path('models',out)
 print(out,url,size,digest,flush=True)
 if dst.exists() and sha(dst)==digest:return
 chunk=16*1024**2
 folder=p.Path("setup","parts",digest)
 folder.mkdir(exist_ok=True,parents=True)
 def fetch(start):
  end=min(start+chunk,size)-1
  path=folder/str(start)
  if path.exists() and path.stat().st_size==end-start+1:return path
  for k in range(9):
   try:
    req=u.Request(url+f'?download=true&part={start}&attempt={k}',headers={'Range':f'bytes={start}-{end}'})
    begin=time.monotonic()
    with u.urlopen(req,timeout=12+k*5) as r:
     if r.headers.get("Content-Range")!=f"bytes {start}-{end}/{size}":raise ValueError(r.headers.get("Content-Range"))
     data=bytearray()
     while buf:=r.read1(524288):
      data.extend(buf)
      if k<5 and time.monotonic()-begin>15+k*4 and len(data)<(end-start+1)*0.66:raise TimeoutError("slow")
    if len(data)!=end-start+1:raise ValueError("size")
    path.write_bytes(data)
    return path
   except Exception as e:
    print(out,start,str(e)[:90],flush=True);time.sleep(k+1)
  raise ValueError(start)
 start=time.time()
 with cf.ThreadPoolExecutor(8 if key>=9 else 14) as t:
  parts=[]
  for i,x in enumerate(t.map(fetch,range(0,size,chunk))):
   parts.append(x)
   if i%8==0:print(out,round((i+1)*chunk/size*100,1),round(time.time()-start,1),flush=True)
 tmp=dst.with_suffix('.partial')
 with tmp.open('wb') as f:
  for item in parts:f.write(item.read_bytes())
 if sha(tmp)!=digest:raise ValueError("sha256 mismatch: "+out)
 tmp.replace(dst)
 for item in parts:item.unlink()
 print('Verified',out,round(time.time()-start,1),flush=True)
if __name__=='__main__':
 for j in (list(map(int,sys.argv[1:])) or (0,1,2,3,4,7,8,9,10,11)):get(j)
 if len(sys.argv)==1:
  name='models/taew2_2.safetensors'
  item=json.loads(p.Path('setup/manifest.json').read_text())[name]
  path=p.Path(name)
  if not path.is_file() or sha(path)!=item['sha256']:
   tmp=path.with_suffix('.partial')
   with u.urlopen(item['url'],timeout=90) as resp:tmp.write_bytes(resp.read())
   if sha(tmp)!=item['sha256']:raise ValueError('Tiny decoder SHA256 mismatch')
   tmp.replace(path)
  print('verified',name)
