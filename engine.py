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
    'lite': {'draft': (384,224,288)},
    'grok_image': {'draft':(1024,576,1024),'normal':(1024,576,1024),'fine':(2048,1152,2048)},
    'grok_video': {'draft':(854,480,480),'normal':(1280,720,720),'fine':(1920,1080,1080)},
    'gpu_image': {'draft': (768,432,640), 'normal': (1280,720,1024), 'fine': (2048,1152,1536)},
    'gpu_video': {'draft': (832,480,640), 'normal': (1280,720,960), 'fine': (1920,1080,1440)}
}
VIDEO_FILES = ['fastwan.gguf', 'umt5.gguf','wan22_vae.safetensors','taew2_2.safetensors','wan13.gguf','rcm.safetensors','tiny.safetensors','wan_vae.safetensors']
IMAGE_FILES = ['zimage.gguf','qwen.gguf','ae.safetensors']
JOB_ID = r'[0-9]{8}-[0-9]{6}-[0-9a-f]{6}'


def local_route(mode,level,full_vae=False):
    if mode=='t2i':return 'image'
    if mode=='t2v' and level=='draft':return 'legacy'
    return 'full' if level=='fine' or (level=='normal' and full_vae) else 'fast'

LOCAL_MODELS={
    'image':IMAGE_FILES,
    'legacy':['wan13.gguf','umt5.gguf','wan_vae.safetensors','tiny.safetensors','rcm.safetensors'],
    'fast':['fastwan.gguf','umt5.gguf','wan22_vae.safetensors','taew2_2.safetensors'],
    'full':['fastwan.gguf','umt5.gguf','wan22_vae.safetensors']
}

def local_readiness():
    """Cheap startup check. The offline audit checks every SHA-256 separately."""
    try:
        manifest=json.loads((ROOT/'setup'/'manifest.json').read_text(encoding='utf8'))
    except (OSError,ValueError):manifest={}
    def valid(path):
        try:
            key=path.relative_to(ROOT).as_posix()
            return path.is_file() and path.stat().st_size==manifest[key]['size']
        except (KeyError,ValueError,OSError):return False
    common=[ROOT/'bin'/n for n in ('ffmpeg.exe','sd-cli.exe','stable-diffusion.dll','ggml.dll','ggml-base.dll')]
    issues=[p.name for p in common if not valid(p)]
    return {k:issues+[n for n in names if not valid(MODELS/n)] for k,names in LOCAL_MODELS.items()}

def sizes(mode, level, aspect, provider='local'):
    profile='image' if mode=='t2i' else 'lite' if mode=='t2v' and level=='draft' else 'video'
    if provider=='autodl':profile='gpu_image' if mode=='t2i' else 'gpu_video'
    if provider=='grok':profile='grok_image' if mode=='t2i' else 'grok_video'
    w,h,s = SIZES[profile][level]
    return {'wide':(w,h),'tall':(h,w),'square':(s,s)}[aspect]

def free_memory():
    m = (ctypes.c_ulonglong * 8)()
    m[0] = 64
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        return round(m[2]/2**30, 1)
    return 0

def autodl_still(data):
    image_model=data.get('image_model','z-image-turbo')
    if data.get('provider')!='autodl' or data.get('mode')!='t2i':
        if 'image_model' in data:raise ValueError('图片模型仅适用于 AutoDL 文生图。')
        return False
    if image_model not in ('z-image-turbo','ltx-2.5'):
        raise ValueError('请选择 Z-Image Turbo 或 LTX-2.5。')
    return image_model=='ltx-2.5'

def create_job(data):
    ltx_still=autodl_still(data)
    provider=data.get('provider','local')
    if provider not in ('local','grok','runpod','deepinfra','autodl'):
        raise ValueError('不支持的推理服务。')
    mode,aspect,level,style = (data.get(k) for k in ('mode','aspect','level','style'))
    if (mode not in ('t2v','i2v','t2i') or aspect not in ('wide','tall','square')
            or level not in ('draft','normal','fine') or style not in STYLES):
        raise ValueError('请检查生成参数。')
    prompt = str(data.get('prompt') or '').strip()
    if not prompt or len(prompt)>1024 or re.search(r'[<>\x00-\x08\x0b-\x1f]', prompt):
        raise ValueError('请输入 1 到 1024 字的描述，不含尖括号或控制符。')
    video = mode!='t2i'
    seconds = data.get('seconds') if video else 0
    allowed=(5,) if provider=='deepinfra' else (2,4,5,6,8,10,12,15) if provider=='grok' else (2,4,6,8,10,12)
    if video and (type(seconds)!=int or seconds not in allowed):
        raise ValueError('该服务不支持此视频时长。')
    if provider=='deepinfra' and (mode!='t2v' or aspect=='square'):
        raise ValueError('DeepInfra FastWan 仅支持横屏或竖屏的五秒文生视频。')
    seed = data.get('seed')
    if seed is None:
        seed = secrets.randbelow(2147483647)
    if type(seed)!=int or not 0<=seed<=2147483647:
        raise ValueError('种子必须是 0 到 2147483647 之间的整数。')
    extra={}
    if provider=='local':
        import local_direction
        extra.update(local_direction.prepare(dict(data,prompt=prompt)))
        route=local_route('i2v' if extra['keyframe'] else mode,level,data.get('full_vae') is True)
        missing=local_readiness()[route] if os.name=='nt' else [n for n in LOCAL_MODELS[route] if not (MODELS/n).is_file()]
        if extra['keyframe']:
            missing=list(dict.fromkeys(missing+local_readiness()['image']))
        if missing:raise ValueError('文件缺少或大小异常，请检查 '+', '.join(missing))
        extra.update(local_profile=route,model_files=LOCAL_MODELS[route],pipeline='local-v2')
        if extra['keyframe']:
            extra.update(model_files=IMAGE_FILES+LOCAL_MODELS[route],first_size=sizes('t2i',level,aspect))
        if video:
            motion=data.get('motion','smooth')
            if motion not in ('smooth','hold'):raise ValueError('视频补帧方式无效。')
            extra.update(decoder='full' if route=='full' else 'tiny',motion=motion,has_audio=False,export_fps=24)
    elif provider=='autodl' and mode=='t2i' and data.get('compose') is True:
        import local_direction
        extra.update(local_direction.prepare(dict(data,prompt=prompt)))
    if shutil.disk_usage(ROOT).free<2*2**30:
        raise ValueError('D 盘剩余空间不足 2 GB。')
    ident = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-') + secrets.token_hex(3)
    w,h = sizes('i2v' if extra.get('keyframe') else mode,level,aspect,provider)
    if provider=='deepinfra':
        w,h=(854,480) if level=='draft' else (1280,720)
        if aspect=='tall':w,h=h,w
    if mode=='i2v':
        raw = data.get('source','')
        if not isinstance(raw,str) or not raw.startswith('data:image/png;base64,'):
            raise ValueError('请先选择一张图片。')
        image = base64.b64decode(raw.partition(',')[2],validate=True)
        if (len(image)<36 or image[:16]!=b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'
                or struct.unpack('>II',image[16:24])!=(w,h) or len(image)>(10 if provider=='grok' else 4)*2**20):
            raise ValueError('首帧尺寸与画幅不符，请重新选择图片。')
        (LIB / (ident+'-input.png')).write_bytes(image)
    target = {'wide':[1280,720],'tall':[720,1280],'square':[960,960]}[aspect] if video else [w,h]
    if provider in ('deepinfra','autodl','grok'):target=[w,h]
    label='Wan 2.1 · 1.3B' if mode=='t2v' and level=='draft' else 'FastWan 2.2 · 5B' if video else 'Z-Image Turbo'
    if extra.get('keyframe'):label='Z-Image Turbo → FastWan 2.2 · 5B'
    if provider=='grok':
        label='Grok · Imagine '+('Video 1.5' if video else 'Image 2.0')
        seed=None
        extra['resolution']=({'draft':'480p','normal':'720p','fine':'1080p'}[level]
                             if video else '2k' if level=='fine' else '1k')
        if not video:extra['quality']='low' if level=='draft' else 'medium'
    elif provider=='runpod':
        label='RunPod · '+label
    elif provider=='autodl':
        label='AutoDL · '+('LTX-2.5' if video or ltx_still else 'Z-Image Turbo')
        if not video:extra['image_model']='ltx-2.5' if ltx_still else 'z-image-turbo'
    elif provider=='deepinfra':label='DeepInfra · FastWan 2.2'
    native_fps=24 if video and provider=='autodl' else 8
    return dict(id=ident,mode=mode,aspect=aspect,level=level,style=style,prompt=prompt,seed=seed,provider=provider,
        seconds=seconds,width=w,height=h,target=target,frames=None if video and provider=="grok" else seconds*native_fps+1,native_fps=None if provider=="grok" else native_fps,created=time.time(),
        status='queued',message='等待生成',progress=0,model=label,
        file=ident+('.mp4' if video else '.png'),**extra)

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

    def command(self,job=None):
        j = self.job if job is None else job
        if j.get('keyframe'):j=dict(j,mode='i2v')
        w,h = j['width'],j['height']
        prompt = j.get('render_text',j['prompt'])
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
                 '--video-frames',str(j['frames']),'--fps',str(j.get('native_fps',8)),'-o','f%03d.png']
        if lite:
            return args+['--diffusion-model',str(MODELS/'wan13.gguf'),'--vae',str(MODELS/'wan_vae.safetensors'),
                         '--tae',str(MODELS/'tiny.safetensors'),'--lora-model-dir',str(MODELS),
                         '--lora-apply-mode','forward','--sampling-method','euler','--steps','4',
                         '--sigmas','1,0.783,0.609,0.406,0']
        args += ['--diffusion-model',str(MODELS/'fastwan.gguf'),'--vae',str(MODELS/'wan22_vae.safetensors'),
                 '--sampling-method','lcm','--steps','3','--sigmas','1,0.757,0.522,0']
        if j['level']!='fine' and j.get('decoder')!='full':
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
        steps=8 if self.job['mode']=='t2i' else 4 if self.job['mode']=='t2v' and not self.job.get('keyframe') and self.job['level']=='draft' else 3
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
        if self.job.get('decoder')=='full' and ('wan22_vae' in tail or 'decoding' in tail) and percent<90:
            tiles=re.findall(r'(\d+)/(\d+)\s*-\s*[\d.]+s/it\s*-\s*ETA\s+(\d+:\d+)',tail,re.I)
            if tiles and 'sample completed' in tail:
                done,total,eta=tiles[-1]
                if 0<int(done)<int(total) and int(total)>3:
                    percent=78+int(11*int(done)/int(total))
                    msg=f'完整解码 · {done} / {total} · 预计还需 {eta}'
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

    def encode(self):
        import video_finish
        if self.job['mode']=='i2v' or self.job.get('keyframe'):
            shutil.copyfile(LIB/(self.ident+'-input.png'),self.folder/'f000.png')
        return video_finish.encode(self,FF,Cancelled)

    def create_keyframe(self):
        import video_finish
        j=self.job
        w,h=j['first_size']
        still=dict(j,mode='t2i',width=w,height=h,seconds=0,keyframe=False,render_text=j['frame_text'])
        self.update(message='第 1 步 · 用 Z-Image 绘制首帧',progress=5)
        try:self.call(self.command(still))
        except RuntimeError as err:raise RuntimeError('首帧绘制失败，请检查内存或切换为直接生成。') from err
        video_finish.validate_png(self.folder/'image.png',w,h)
        target=LIB/(self.ident+'-input.png')
        tw,th=j['width'],j['height']
        if (w,h)==(tw,th):shutil.copyfile(self.folder/'image.png',target)
        else:
            self.call([FF,'-v','error','-i','image.png','-vf',f'scale={tw}:{th}:force_original_aspect_ratio=increase:flags=lanczos,crop={tw}:{th}',
                       '-frames:v','1',str(target)])
        video_finish.validate_png(target,tw,th)
        self.update(message='第 2 步 · 让首帧动起来',progress=10)

    def run(self):
        self.folder.mkdir()
        try:
            if self.job.get('keyframe'):self.create_keyframe()
            self.call(self.command(),True)
            self.update(message='校验画面并导出 MP4' if self.job['seconds'] else '正在保存图片',progress=90)
            target = self.encode() if self.job['seconds'] else self.folder/'image.png'
            if not target.is_file() or target.stat().st_size<1024:
                raise RuntimeError('未生成有效文件。')
            if not self.job['seconds']:
                import video_finish
                video_finish.validate_png(target,self.job['width'],self.job['height'])
            self.call([FF,'-v','error','-i',str(target),'-vf','scale=480:-2','-frames:v','1','-q:v','2','thumb.jpg'])
            (self.folder/'thumb.jpg').replace(LIB/(self.ident+'.jpg'))
            target.replace(OUTPUT/self.job['file'])
        finally:
            if self.folder.parent==WORK and re.fullmatch(JOB_ID,self.folder.name):
                shutil.rmtree(self.folder,ignore_errors=True)


class Stitch(Inference):
    def run(self):
        self.folder.mkdir()
        try:
            j=self.job; paths=[OUTPUT/(i+'.mp4') for i in j['clips']]
            if not all(p.is_file() for p in paths):raise RuntimeError('源视频已移除。')
            import video_finish
            w,h=j['target']
            target=self.folder/'video.mp4'
            args,audio=video_finish.stitch_args(FF,paths,target,w,h,FLAGS)
            self.update(message='正在拼接画面和音轨' if audio else '正在拼接无声视频',progress=20,has_audio=audio)
            self.call(args)
            if audio and not video_finish.has_audio(FF,target,FLAGS):
                raise RuntimeError('拼接音轨校验失败，原视频未变动。')
            self.update(message='正在保存拼接作品',progress=90)
            self.call([FF,'-v','error','-i',str(target),'-vf','scale=480:-2','-frames:v','1','thumb.jpg'])
            (self.folder/'thumb.jpg').replace(LIB/(self.ident+'.jpg'));target.replace(OUTPUT/j['file'])
        finally:
            if self.folder.parent==WORK and re.fullmatch(JOB_ID,self.folder.name):shutil.rmtree(self.folder,ignore_errors=True)
