from pathlib import Path
import subprocess as sp,time,sys,os
os.chdir(Path(__file__).resolve().parents[1])
text="特写镜头，一只橙红色的赤狐站在茂密的深蓝色雪松森林中，白色的细雪缓缓飘落，赤狐轻轻抬起头望向镜头，它的尖耳朵微微抖动，琥珀色的眼睛，毛发上有细小的雪花，暖色逆光勾勒出轮廓，背景虚化。野生动物纪录片，自然光，毛发细节清晰。"
def run(name,w,h,n,seed,prompt,params):
 folder=Path('work',name)
 folder.mkdir(parents=True,exist_ok=True)
 (folder/'prompt.txt').write_text(prompt,encoding="utf-8")
 args=['bin/sd-cli.exe','--backend','cpu','--mmap','-t','7','--disable-image-metadata','-s',str(seed),'-W',str(w),'-H',str(h),'--cfg-scale','1','--prompt-file',str(folder/'prompt.txt'),'-o',str(folder/('out.png' if n==1 else 'f%03d.png'))]
 if n>1:args+=['-M','vid_gen','--t5xxl','models/umt5.gguf','--video-frames',str(n),'--fps','12']
 args+=params.split()
 print(name,time.ctime(),flush=True)
 with open(f"logs/{name}.log","wb") as f:
  rc=sp.call(args,stdout=f,stderr=sp.STDOUT,creationflags=sp.CREATE_NO_WINDOW|sp.BELOW_NORMAL_PRIORITY_CLASS)
 print(name,rc,time.ctime(),flush=True)
def waitfile(file):
 while not Path('models',file).exists(): time.sleep(3)
if 'lite' in sys.argv:
 waitfile("umt5.gguf")
 run("fox",384,224,17,1024,text+' <lora:rcm:1.0>',"--diffusion-model models/wan13.gguf --vae models/wan_vae.safetensors --tae models/tiny.safetensors --lora-model-dir models --lora-apply-mode forward --sampling-method euler --steps 4 --sigmas 1,0.783,0.609,0.406,0 --flash-attn on")
if 'image' in sys.argv:
 waitfile('zimage.gguf')
 run('photo',768,448,1,2407,text,"--diffusion-model models/zimage.gguf --vae models/ae.safetensors --llm models/qwen.gguf --sampling-method euler --steps 8 --flash-attn on --vae-tiling --vae-tile-size 384x384 --vae-tile-overlap 0.2")
if 'fast' in sys.argv:
 waitfile('fastwan.gguf')
 run('wild',640,352,17,1024,text,"--diffusion-model models/fastwan.gguf --vae models/wan22_vae.safetensors --tae models/taew2_2.safetensors --sampling-method lcm --steps 3 --sigmas 1,0.757,0.522,0 --flash-attn on")
