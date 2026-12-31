"""Local-only LTX-2.5 native two-stage audio/video bridge, based on Comfy-Org's video_ltx2_5 workflows."""
import base64, json, pathlib, re, struct, subprocess, time, urllib.request, urllib.error, uuid
BASE='http://127.0.0.1:8188'
ROOT=pathlib.Path('/root/autodl-tmp/lumaframe')
COMFY=pathlib.Path('/opt/ltx25-runtime/ComfyUI')
WEIGHTS={'unet_name':'ltx-2.5-22b-distilled-transformer-nvfp4.safetensors','clip_name':'gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors','video_vae':'ltx-2.5-video-vae-bf16.safetensors','audio_vae':'ltx-2.5-audio-vae-bf16.safetensors','upscale':'ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors'}
RES={'draft':(832,480,640),'normal':(1280,720,960),'fine':(1920,1080,1440)}
def call(path,body=None,timeout=10):
    r=urllib.request.Request(BASE+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json'})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r,timeout=timeout) as f:return json.load(f)
def ready():
    try:return (ROOT/'ltx25.ready').is_file() and bool(call('/system_stats',timeout=2).get('devices'))
    except Exception:return False
def dimensions(level,aspect):
    w,h,s=RES[level];return {'wide':(w,h),'tall':(h,w),'square':(s,s)}[aspect]
MSR='LTX-2.5-Licon-MSR-V1.safetensors'
def graph(prompt,seconds,w,h,seed,source=None,prefix='ltx/preview',*,negative='',cfg=1.0,refs=None,strength=0.6,end=None):
    # Native workflow: half-resolution denoising, latent 2x refinement, joint A/V decode.
    W=((w+63)//64)*64;H=((h+63)//64)*64; frames=seconds*24+1
    g={};
    def n(name,typ,**kw):
        g[name]={'class_type':typ,'inputs':kw};return [name,0]
    model=n('model','UNETLoader',unet_name=WEIGHTS['unet_name'],weight_dtype='default')
    clip=n('clip','CLIPLoader',clip_name=WEIGHTS['clip_name'],type='ltxv',device='default')
    vv=n('vvae','VAELoader',vae_name=WEIGHTS['video_vae']);av=n('avae','VAELoader',vae_name=WEIGHTS['audio_vae'])
    up=n('upscale','LatentUpscaleModelLoader',model_name=WEIGHTS['upscale'])
    pos=n('pos','CLIPTextEncode',clip=clip,text=prompt);neg=n('neg','CLIPTextEncode',clip=clip,text=negative or 'low quality, blurry, distorted, deformed, flickering, unstable motion, ugly')
    cond=n('cond','LTXVConditioning',positive=pos,negative=neg,frame_rate=24.0)
    if refs:
        model=n('msr','ComfyUILTX25MSRICLoRALoader',model=model,lora_name=MSR,strength_model=1.0)
        images={slot:n('ref_'+slot,'LoadImage',image=path) for slot,path in refs.items()}
    if end:
        final=n('end','LoadImage',image=end)
        final=n('end_resize','ImageScale',image=final,width=W,height=H,upscale_method='lanczos',crop='center')
    def guide(stage,latent):
        p,neg=cond,['cond',1]
        if end:
            p=n('tail'+stage,'LTXVAddGuide',positive=p,negative=neg,vae=vv,latent=latent,image=final,frame_idx=-1,strength=1.0)
            neg,latent=[p[0],1],[p[0],2]
        if refs:
            p=n('refs'+stage,'ComfyUILTX25MSRMultiReferenceGuide',positive=p,negative=neg,vae=vv,
                latent=latent,msr_parameters=['msr',1],strength=strength,reference_frames='25',
                use_tiled_encode=True,tile_size=256,tile_overlap=64,**images)
            neg,latent=[p[0],1],[p[0],2]
        guider=n('guide'+stage,'LTXVDualCFGGuider',model=model,positive=p,negative=neg,video_cfg=cfg,audio_cfg=1.0)
        return latent,guider
    def crop(stage,latent):
        if not (refs or end):return latent
        c=g['guide'+stage]['inputs']
        n('crop'+stage,'LTXVCropGuides',positive=c['positive'],negative=c['negative'],latent=latent)
        return ['crop'+stage,2]
    audio=n('audio','LTXVEmptyLatentAudio',audio_vae=av,frames_number=frames,frame_rate=24,batch_size=1)
    video=n('video','EmptyLTXVLatentVideo',width=W//2,height=H//2,length=frames,batch_size=1)
    if source:
        img=n('input','LoadImage',image=source); img=n('resize','ImageScale',image=img,width=W,height=H,upscale_method='lanczos',crop='center');img=n('pre','LTXVPreprocess',image=img,img_compression=18)
        video=n('anchor1','LTXVImgToVideoInplace',vae=vv,image=img,latent=video,strength=0.7,bypass=False)
    video,guider=guide('1',video)
    merged=n('merge','LTXVConcatAVLatent',video_latent=video,audio_latent=audio)
    sampler=n('sampler','KSamplerSelect',sampler_name='euler_ancestral');noise=n('noise1','RandomNoise',noise_seed=seed);sig=n('sig1','ManualSigmas',sigmas='1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0')
    s1=n('s1','SamplerCustomAdvanced',noise=noise,guider=guider,sampler=sampler,sigmas=sig,latent_image=merged)
    sep=n('split1','LTXVSeparateAVLatent',av_latent=s1);v2=n('up','LTXVLatentUpsampler',samples=crop('1',sep),upscale_model=up,vae=vv)
    if source:v2=n('anchor2','LTXVImgToVideoInplace',vae=vv,image=img,latent=v2,strength=1.0,bypass=False)
    v2,guider=guide('2',v2)
    m2=n('merge2','LTXVConcatAVLatent',video_latent=v2,audio_latent=['split1',1]);noise2=n('noise2','RandomNoise',noise_seed=(seed+42)%2147483648);sig2=n('sig2','ManualSigmas',sigmas='0.85, 0.7250, 0.4219, 0.0')
    s2=n('s2','SamplerCustomAdvanced',noise=noise2,guider=guider,sampler=sampler,sigmas=sig2,latent_image=m2);sep2=n('split2','LTXVSeparateAVLatent',av_latent=s2)
    frames=n('decodev','VAEDecodeTiled',samples=crop('2',sep2),vae=vv,tile_size=512,overlap=64,temporal_size=64,temporal_overlap=16)
    sound=n('decodea','LTXVAudioVAEDecode',samples=['split2',1],audio_vae=av)
    vid=n('create','CreateVideo',images=frames,audio=sound,fps=24.0,bit_depth=8,color_space='sRGB')
    n('save','SaveVideo',video=vid,filename_prefix=prefix,format='mp4',codec='h264')
    return g

def validate(g):
    schemas={}
    for name,node in g.items():
        cls=node['class_type']; o=schemas.setdefault(cls,call('/object_info/'+cls)[cls]); ins=o['input']; req=ins.get('required',{}); opt=ins.get('optional',{})
        missing=set(req)-set(node['inputs']); unknown=set(node['inputs'])-set(req)-set(opt)
        if missing or unknown:raise RuntimeError(f'{cls} schema mismatch: {missing} / {unknown}')
        for k,v in node['inputs'].items():
            spec=(req|opt)[k]; typ=spec[0]; opts=spec[1] if len(spec)>1 else {}; choices=typ if isinstance(typ,list) else opts.get('options',[])
            if isinstance(v,list) and len(v)==2 and v[0] in g:continue
            if choices and all(isinstance(i,(str,int,float)) for i in choices) and v not in choices:raise RuntimeError(f'{cls}.{k}: unavailable model or option')
    return True

def cancel(pid):
    q=call('/queue'); pending=q.get('queue_pending',[]);running=q.get('queue_running',[])
    if any(len(x)>1 and x[1]==pid for x in pending):call('/queue',{'delete':[pid]})
    if any(len(x)>1 and x[1]==pid for x in running):call('/interrupt',{})

def run(data,stop,result_id):
    import engine as e
    import ltx_director
    if not re.fullmatch('[a-f0-9]{32}',result_id):raise ValueError('invalid result ID')
    if 'ltx' not in data:return _single(data,stop,result_id)
    if data.get('mode')=='i2v' and not str(data.get('prompt','')).strip():
        data=dict(data,prompt=ltx_director.default_motion(data.get("ltx")))
    plan,assets=ltx_director.build(data)
    parts=plan['parts']
    tmp=[]
    def save(name,raw):
        path=COMFY/'input'/('zt_'+result_id+'_'+name)
        tmp.append(path)
        path.write_bytes(raw)
        return path.name
    try:
        refs={r['slot']:save(r['slot']+'.jpg',ltx_director.photo(r['image']))
              for r in assets['references'] if r.get('image')}
        end=save('end.jpg',ltx_director.photo(assets['end_frame'])) if assets['end_frame'] else None
        if refs and not (COMFY/'models/loras'/MSR).is_file():
            raise RuntimeError('MSR 权重未就绪，已停止本次生成。')
        # One continuous native clip for every supported duration. Never loop a script.
        if len(parts)!=1 or parts[0]['seconds']!=data['seconds']:raise ValueError('invalid timeline')
        if stop and stop.is_set():raise e.Cancelled
        return _single(data,stop,result_id,parts[0]['positive'],negative=plan['negative'],
            cfg=1.0,refs=refs,strength=plan['options']['strength'],end=end)
    finally:
        for path in tmp:path.unlink(missing_ok=True)

def _single(data,stop,result_id,positive='',**controls):
    import engine as e
    if not re.fullmatch('[a-f0-9]{32}',result_id):raise ValueError('invalid result ID')
    mode,level,aspect,sec,seed=(data.get(k) for k in ('mode','level','aspect','seconds','seed'))
    if mode not in ('t2v','i2v') or level not in RES or aspect not in ('wide','tall','square') or type(sec) is not int or sec not in (2,4,6,8,10,12):raise ValueError('unsupported video settings')
    if type(seed) is not int or not 0<=seed<=2147483647:raise ValueError('invalid seed')
    prompt=str(data.get('prompt','')).strip(); style=data.get('style','plain')
    if not prompt or len(prompt)>900 or style not in e.STYLES:raise ValueError('invalid prompt or style')
    if not ready():raise RuntimeError('LTX-2.5 service not ready')
    w,h=dimensions(level,aspect); source=None; p=None; pid=None
    result=(ROOT/'results'/result_id); temp=result.with_suffix('.tmp.mp4'); result.parent.mkdir(mode=0o700,exist_ok=True)
    try:
        if stop is not None and stop.is_set():raise e.Cancelled
        if mode=='i2v':
            raw=data.get('source',''); pre='data:image/png;base64,'
            if not isinstance(raw,str) or not raw.startswith(pre):raise ValueError('missing PNG')
            img=base64.b64decode(raw[len(pre):],validate=True)
            if len(img)<36 or len(img)>8*1024**2 or img[:16]!=b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR' or struct.unpack('>II',img[16:24])!=(w,h):raise ValueError('image dimensions mismatch')
            source='zt_'+result_id+'.png';p=COMFY/'input'/source;p.write_bytes(img)
        g=graph(positive or prompt+' '+e.STYLES[style],sec,w,h,seed,source,'ltx/'+result_id,**controls)
        try:resp=call('/prompt',{'prompt':g,'client_id':uuid.uuid4().hex})
        except urllib.error.HTTPError as ex:raise RuntimeError('Comfy workflow rejected: '+ex.read(2048).decode('utf8','replace')) from None
        pid=resp['prompt_id']; deadline=time.monotonic()+2100
        while time.monotonic()<deadline:
            if stop is not None and stop.wait(3):cancel(pid);raise e.Cancelled
            hist=call('/history/'+pid).get(pid)
            if not hist:continue
            state=hist.get('status',{}); outputs=hist.get('outputs',{})
            if state.get('status_str')=='error':raise RuntimeError('LTX inference failed: '+str(state.get('messages',[]))[-400:])
            files=[f for x in outputs.values() for arr in x.values() if isinstance(arr,list) for f in arr if isinstance(f,dict) and f.get('filename','').endswith(('.mp4','.mov','.mkv'))]
            if not files:
                if state.get('completed'):raise RuntimeError('LTX returned no video')
                continue
            row=files[0]; outbase=(COMFY/'output').resolve(); src=(outbase/row.get('subfolder','')/row['filename']).resolve()
            if outbase not in src.parents or not src.is_file():raise RuntimeError('invalid LTX output')
            args=['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(src),'-t',str(sec),'-vf',f'crop={w}:{h}', '-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',str(temp)]
            subprocess.run(args,check=True,timeout=180,capture_output=True)
            meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(temp)]));streams=meta.get('streams',[])
            if not any(x.get('codec_type')=='audio' for x in streams) or not any(x.get('codec_type')=='video' and x.get('width')==w and x.get('height')==h for x in streams):raise RuntimeError('invalid audio/video export')
            size=temp.stat().st_size
            if not 0<size<=100*1024**2:raise RuntimeError('video exceeds existing 100MiB transfer limit')
            temp.replace(result);src.unlink(missing_ok=True)
            return {'file':result_id,'size':size,'media_type':'video/mp4'}
        if pid:cancel(pid)
        raise RuntimeError('LTX inference timeout')
    finally:
        if p:p.unlink(missing_ok=True)
        temp.unlink(missing_ok=True)

if __name__=='__main__':
    assert validate(graph('A flower in daylight, soft rustle of leaves.',2,832,480,123))
    assert validate(graph('A flower sways gently.',2,832,480,123,'example.png'))
    print('T2V_AND_I2V_SCHEMA_OK')
