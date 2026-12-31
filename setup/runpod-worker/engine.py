"""Local CPU inference and MP4 encoding for 映帧."""
from pathlib import Path
import base64
import ctypes
import datetime
import json
import os
import re
import secrets
import shutil
import struct
import subprocess as sp
import time
import threading

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / 'models'
OUTPUT = ROOT / 'outputs'
LIB = ROOT / 'library'
WORK = ROOT / 'work'
LOG = ROOT / 'logs'
for folder in (OUTPUT, LIB, WORK, LOG):
    folder.mkdir(exist_ok=True)
SD = str(ROOT / 'bin' / 'sd-cli.exe')
FF = str(ROOT / 'bin' / 'ffmpeg.exe')
FLAGS = (sp.CREATE_NO_WINDOW | sp.BELOW_NORMAL_PRIORITY_CLASS) if os.name=='nt' else 0
if os.name!='nt':
    SD='/opt/sd/sd-cli'
    FF='/usr/bin/ffmpeg'
STYLES = {
    'plain': '',
    'film': '电影摄影，柔和的轮廓光，细腻的明暗层次，浅景深，胶片质感。',
    'product': '高端商业广告，简洁干净的背景，柔光箱布光，真实的材质细节与反射，精致构图。',
    'anime': '日系手绘动画，清晰的线条，明快的赛璐璐上色，细腻的手绘背景。',
    'ink': '写意中国水墨，宣纸纹理，墨色层层晕染，大量留白，淡雅设色。',
}
SIZES = {
    'image': {'draft': (512,288,448), 'normal': (768,432,640), 'fine': (1024,576,832)},
    'video': {'draft': (512,288,384), 'normal': (640,352,480), 'fine': (832,480,640)},
    'lite': {'draft': (384,224,288)}
}
VIDEO_FILES = ['fastwan.gguf', 'umt5.gguf','wan22_vae.safetensors','taew2_2.safetensors','wan13.gguf','rcm.safetensors','tiny.safetensors','wan_vae.safetensors']
IMAGE_FILES = ['zimage.gguf','qwen.gguf','ae.safetensors']
JOB_ID = r'[0-9]{8}-[0-9]{6}-[0-9a-f]{6}'

def sizes(mode, level, aspect):
    profile='image' if mode=='t2i' else 'lite' if mode=='t2v' and level=='draft' else 'video'
    w,h,s = SIZES[profile][level]
    return {'wide':(w,h),'tall':(h,w),'square':(s,s)}[aspect]

def free_memory():
    m = (ctypes.c_ulonglong * 8)()
    m[0] = 64
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        return round(m[2]/2**30, 1)
    return 0

def create_job(data):
    provider=data.get('provider','local')
    if provider not in ('local','aliyun','runpod','fal','deepinfra','autodl'):
        raise ValueError('不支持的推理服务。')
    mode,aspect,level,style = (data.get(k) for k in ('mode','aspect','level','style'))
    if (mode not in ('t2v','i2v','t2i') or aspect not in ('wide','tall','square')
            or level not in ('draft','normal','fine') or style not in STYLES):
        raise ValueError('请检查生成参数。')
    prompt = str(data.get('prompt') or '').strip()
    if not prompt or len(prompt)>900 or re.search(r'[<>\x00-\x08\x0b-\x1f]', prompt):
        raise ValueError('请输入 1 到 900 字的描述，不含尖括号或控制符。')
    video = mode!='t2i'
    seconds = data.get('seconds') if video else 0
    allowed=(5,) if provider=='deepinfra' else (2,4,6,8,10,12,15,20,30) if provider=='aliyun' else (2,4,6,8,10,12)
    if video and (type(seconds)!=int or seconds not in allowed):
        raise ValueError('该服务不支持此视频时长。')
    if provider=='fal' and mode!='t2i':raise ValueError('fal 低价接口仅支持文生图。')
    if provider=='deepinfra' and (mode!='t2v' or aspect=='square'):
        raise ValueError('DeepInfra FastWan 仅支持横屏或竖屏的五秒文生视频。')
    seed = data.get('seed')
    if seed is None:
        seed = secrets.randbelow(2147483647)
    if type(seed)!=int or not 0<=seed<=2147483647:
        raise ValueError('种子必须是 0 到 2147483647 之间的整数。')
    if provider=='local' and not all((MODELS / f).is_file() for f in (VIDEO_FILES if video else IMAGE_FILES)):
        raise ValueError('相应的模型文件未就绪，请检查 models 文件夹。')
    if shutil.disk_usage(ROOT).free<2*2**30:
        raise ValueError('D 盘剩余空间不足 2 GB。')
    ident = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-') + secrets.token_hex(3)
    w,h = sizes(mode,level,aspect)
    if provider=='aliyun':
        w,h={'wide':(1280,720),'tall':(720,1280),'square':(960,960) if video else (1024,1024)}[aspect]
    if provider=='fal':
        w,h={'wide':(1024,576),'tall':(576,1024),'square':(1024,1024)}[aspect]
    if provider=='deepinfra':
        w,h=(854,480) if level=='draft' else (1280,720)
        if aspect=='tall':w,h=h,w
    if mode=='i2v':
        raw = data.get('source','')
        if not isinstance(raw,str) or not raw.startswith('data:image/png;base64,'):
            raise ValueError('请先选择一张图片。')
        image = base64.b64decode(raw.partition(',')[2],validate=True)
        if (len(image)<36 or image[:16]!=b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'
                or struct.unpack('>II',image[16:24])!=(w,h) or len(image)>4*2**20):
            raise ValueError('首帧尺寸与画幅不符，请重新选择图片。')
        (LIB / (ident+'-input.png')).write_bytes(image)
    target = {'wide':[1280,720],'tall':[720,1280],'square':[960,960]}[aspect] if video else [w,h]
    if provider=='deepinfra':target=[w,h]
    label='Wan 2.1 · 1.3B' if mode=='t2v' and level=='draft' else 'FastWan 2.2 · 5B' if video else 'Z-Image Turbo'
    if provider=='aliyun':
        label='百炼 · '+('Wan 3.0' if video else 'Z-Image Turbo')
    elif provider=='runpod':
        label='RunPod · '+label
    elif provider=='autodl':label='AutoDL · '+label
    elif provider=='fal':label='fal · Z-Image Turbo'
    elif provider=='deepinfra':label='DeepInfra · FastWan 2.2'
    return dict(id=ident,mode=mode,aspect=aspect,level=level,style=style,prompt=prompt,seed=seed,provider=provider,
        seconds=seconds,width=w,height=h,target=target,frames=seconds*8+1,created=time.time(),
        status='queued',message='等待生成',progress=0,model=label,
        file=ident+('.mp4' if video else '.png'))

class Cancelled(Exception):
    pass

class Inference:
    def __init__(self,job,update):
        self.job = job
        self.update = update
        self.stop = threading.Event()
        self.ident = job['id']
        self.folder = WORK / self.ident
        self.log = LOG / (self.ident+'.log')

    def command(self):
        j = self.job
        w,h = j['width'],j['height']
        prompt = j['prompt']
        if STYLES[j['style']]:
            prompt += '\n'+STYLES[j['style']]
        lite=j['mode']=='t2v' and j['level']=='draft'
        if lite:
            prompt+=' <lora:rcm:1.0>'
        (self.folder / 'prompt.txt').write_text(prompt,encoding='utf8')
        args = [SD,'--backend','cpu','--mmap','-t','7','--disable-image-metadata','--cfg-scale','1',
                '--flash-attn','on','-s',str(j['seed']),'-W',str(w),'-H',str(h),
                '--prompt-file','prompt.txt']
        if os.name!='nt':
            args[args.index('cpu')]='cuda0'
        if j['mode']=='t2i':
            return args+['--diffusion-model',str(MODELS/'zimage.gguf'),'--llm',str(MODELS/'qwen.gguf'),
                '--vae',str(MODELS/'ae.safetensors'),'--steps','8','--sampling-method','euler',
                '--vae-tiling','--vae-tile-size','384x384','--vae-tile-overlap','0.2','-o','image.png']
        args += ['-M','vid_gen','--t5xxl',str(MODELS/'umt5.gguf'),
                 '--video-frames',str(j['frames']),'--fps','8','-o','f%03d.png']
        if lite:
            return args+['--diffusion-model',str(MODELS/'wan13.gguf'),'--vae',str(MODELS/'wan_vae.safetensors'),
                         '--tae',str(MODELS/'tiny.safetensors'),'--lora-model-dir',str(MODELS),
                         '--lora-apply-mode','forward','--sampling-method','euler','--steps','4',
                         '--sigmas','1,0.783,0.609,0.406,0']
        args += ['--diffusion-model',str(MODELS/'fastwan.gguf'),'--vae',str(MODELS/'wan22_vae.safetensors'),
                 '--sampling-method','lcm','--steps','3','--sigmas','1,0.757,0.522,0']
        if j['level']!='fine':
            args += ['--tae',str(MODELS/'taew2_2.safetensors')]
        else:
            args += ['--vae-tiling','--vae-tile-size','256x256','--vae-tile-overlap','0.25']
        if j['mode']=='i2v':
            args += ['-i',str(LIB/(self.ident+'-input.png'))]
        return args

    def report(self):
        with self.log.open('rb') as f:
            f.seek(max(f.seek(0,2)-6000,0))
            tail=f.read().decode('utf-8','ignore').lower()
        msg,percent = '正在加载模型',4
        if 'condition' in tail or 'text encoder' in tail:
            msg,percent='正在理解提示词',10
        if 'sampling' in tail or 'denois' in tail:
            msg,percent='正在生成画面',16
        steps=8 if self.job['mode']=='t2i' else 4 if self.job['mode']=='t2v' and self.job['level']=='draft' else 3
        progress=re.findall(r'(\d+)\s*/\s*'+str(steps)+r'\b',tail)
        if progress and int(progress[-1])<=steps:
            step=int(progress[-1])
            msg,percent=f'扩散采样 · {step} / {steps}',16+int(step*59/steps)
        if 'sample completed in' in tail or 'vae_decode completed' in tail:
            msg,percent='正在解码画面',78
        elif percent>=16:
            remaining=re.findall(r'eta (\d+):(\d+)',tail)
            if remaining and progress and int(progress[-1])<steps:
                m,s=map(int,remaining[-1])
                msg+=' · 采样预计还需 '+str(max(1,round((m*60+s)/60)))+' 分钟'
        if percent>=self.job['progress'] and msg!=self.job['message']:
            self.update(message=msg,progress=percent)

    def call(self,args,track=False):
        if self.stop.is_set():
            raise Cancelled
        with self.log.open('ab') as log:
            process=sp.Popen(args,cwd=self.folder,stdout=log,stderr=sp.STDOUT,stdin=sp.DEVNULL,creationflags=FLAGS)
            try:
                while process.poll() is None:
                    if self.stop.wait(0.8):
                        raise Cancelled
                    if track:
                        self.report()
                if process.returncode:
                    raise RuntimeError('推理失败，请关闭占用内存的软件后重试，或选择速览。' if track else '输出文件编码失败。')
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()

    def balance_video(self, paths):
        """Match abrupt exposure changes in short clips, preserving gradual changes."""
        j=self.job
        w,h=j['width'],j['height']
        n=w*h
        conditioned=j['mode']=='i2v'
        if conditioned:
            shutil.copyfile(LIB/(j['id']+'-input.png'),paths[0])
        raw=self.folder/'frames.yuv'
        self.call([FF,'-v','error','-framerate','8','-start_number',str(int(paths[0].stem[1:])),
                   '-i','f%03d.png','-pix_fmt','yuv444p','-f','rawvideo',str(raw)])
        if raw.stat().st_size!=len(paths)*3*n:
            raise RuntimeError('视频尺寸或帧数不一致。')
        def moments(plane):
            p=plane[::29]
            mu=sum(p)/len(p)
            return mu,max(1.,sum((x-mu)**2 for x in p)/len(p))**.5
        def bound(x,low,high):
            return max(low,min(high,x))
        with raw.open('rb') as src,(self.folder/'balanced.yuv').open('wb') as dst:
            stats=[]
            for _ in paths:
                stats.append([moments(src.read(n)) for _ in range(3)])
            src.seek(0)
            refs=stats[:1] if conditioned else stats[3:7]
            for i,frame in enumerate(stats):
                if self.stop.is_set():
                    raise Cancelled
                # Limit color drift without locking natural changes in scene lighting.
                mix=0.85 if conditioned else 0.85*max(0,1-i/4)
                for k,(mu,sigma) in enumerate(frame):
                    plane=src.read(n)
                    if mix==0 or (conditioned and not i):
                        dst.write(plane)
                        continue
                    target=sum(s[k][0] for s in refs)/len(refs)
                    std=sum(s[k][1] for s in refs)/len(refs)
                    gain=1+mix*(bound(std/max(sigma,4),.64,1.18)-1)
                    if sigma<4:
                        gain=1
                    shift=bound(target-mu,-20 if k==0 else -8,20 if k==0 else 8)*mix
                    table=bytes(bound(round((x-mu)*gain+mu+shift),0,255) for x in range(256))
                    dst.write(plane.translate(table))
        raw.unlink()

    def encode(self):
        j = self.job
        target = self.folder/'video.mp4'
        paths = sorted(self.folder.glob('f*.png'))
        if len(paths)!=j['frames']:
            raise RuntimeError('帧数异常，未导出视频。')
        # The first unconditioned tiny-decoder frame can have severely clipped highlights.
        if j['mode']=='t2v' and j['level']=='normal':
            paths=paths[1:]
        self.balance_video(paths)
        w,h = j['target']
        vf = ('tpad=stop_mode=clone:stop=2,'
              'minterpolate=fps=24:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:me=epzs:vsbmc=1:scd=none,'
              f'scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h},'
              'setsar=1,unsharp=5:5:0.35,format=yuv420p')
        self.call([FF,'-v','error','-f','rawvideo','-pix_fmt','yuv444p','-video_size',f"{j['width']}x{j['height']}",
                   '-framerate',f"{len(paths)-1}/{j['seconds']}",'-i','balanced.yuv','-vf',vf,'-frames:v',str(j['seconds']*24),'-an','-c:v','libx264',
                   '-threads','5','-preset','fast','-crf','16','-movflags','+faststart',str(target)])
        return target

    def run(self):
        self.folder.mkdir()
        try:
            self.call(self.command(),True)
            self.update(message='插帧并导出 MP4' if self.job['seconds'] else '正在保存图片',progress=90)
            target = self.encode() if self.job['seconds'] else self.folder/'image.png'
            if not target.is_file() or target.stat().st_size<1024:
                raise RuntimeError('未生成有效文件。')
            self.call([FF,'-v','error','-i',str(target),'-vf','scale=480:-2','-frames:v','1','-q:v','2','thumb.jpg'])
            (self.folder/'thumb.jpg').replace(LIB/(self.ident+'.jpg'))
            target.replace(OUTPUT/self.job['file'])
        finally:
            if self.folder.parent==WORK and re.fullmatch(JOB_ID,self.folder.name):
                shutil.rmtree(self.folder,ignore_errors=True)
