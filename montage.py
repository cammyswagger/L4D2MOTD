"""Offline montage. Timeline positions are integer frames at 24 fps."""
import array
import datetime
import math
from pathlib import Path
import re
import secrets
import shutil
import subprocess as sp
import tempfile
import threading
import time
import engine as e

FPS=24
BASE=e.ROOT/'mix-assets'
BUSY=threading.Lock()
IMPORT=threading.Lock()
PRESETS={'product':('商品展示',72),'talk':('人物口播',192),'travel':('旅行集锦',60),
         'company':('企业宣传',96),'cinema':('电影质感',108),'fast':('短视频快剪',36)}
SIZE={'wide':(1920,1080),'tall':(1080,1920),'square':(1080,1080)}
FORMATS={'mp4':'mov','mov':'mov','m4a':'mov','mp3':'mp3','wav':'wav'}
ID=r'[a-f0-9]{32}\.(?:mp4|mov|m4a|mp3|wav)'
def require(ok,reason='混剪参数异常，请重新选择素材。'):
    if not ok:raise ValueError(reason)

def source(ref,music=False):
    require(isinstance(ref,str))
    if not music and re.fullmatch(e.JOB_ID,ref):
        p=e.OUTPUT/(ref+'.mp4')
    else:
        require(re.fullmatch(ID,ref) and (ref.endswith(('.wav','.mp3','.m4a'))==music))
        p=BASE/ref
    require(p.is_file() and not p.is_symlink() and p.resolve().parent==p.parent.resolve(),'素材已移除，请重新选择。')
    return p

def inputs(p):
    return ['-protocol_whitelist','file,pipe','-threads','2','-f',FORMATS[p.suffix[1:]],'-i',str(p)]

def ff(args,timeout=75):
    try:
        return sp.run([e.FF,'-nostdin','-hide_banner',*args],capture_output=True,timeout=timeout,creationflags=e.FLAGS)
    except (OSError,sp.SubprocessError) as ex:raise RuntimeError('素材处理超时或格式不支持。') from ex

def meta(path,music=False):
    r=ff(inputs(path)+['-map','0:a:0' if music else '0:v:0','-frames:a' if music else '-frames:v','1','-f','null','-'],30)
    streams=r.stderr.split(b'Stream mapping:')[0]
    m=re.search(rb'Duration: (\d+):(\d+):(\d+(?:\.\d+)?)',streams)
    require(not r.returncode and m,'无法读取媒体，请使用普通 MP4、MOV、MP3、M4A 或 WAV。')
    seconds=int(m[1])*3600+int(m[2])*60+float(m[3])
    require(seconds>=.5,'素材至少需要半秒。')
    return dict(frames=math.floor(min(180,seconds)*FPS),long=seconds>180,
                audio=bool(re.search(rb'Stream #0:\d+[^\r\n]*: Audio:',streams)))

def ingest(stream,length,ext):
    require(ext in FORMATS and 0<length<=512*2**20,'单个素材上限 512 MB。')
    require(IMPORT.acquire(False),'请等待上一份素材导入。')
    try:
        BASE.mkdir(exist_ok=True)
        require(shutil.disk_usage(BASE).free>length+2*2**30,'请至少保留 2 GB 空间。')
        ref=secrets.token_hex(16)+'.'+ext
        with tempfile.TemporaryDirectory(dir=BASE) as tmp:
            p=Path(tmp)/ref
            with p.open('xb') as out:
                while length:
                    chunk=stream.read(min(length,2**20))
                    require(chunk,'本机导入中断。')
                    out.write(chunk);length-=len(chunk)
            info=meta(p,ext not in ('mp4','mov'))
            p.replace(BASE/ref)
        return dict(ref=ref,**info)
    finally:IMPORT.release()

def envelope(p,seconds):
    r=ff(['-v','error',*inputs(p),'-t',str(seconds),'-vn','-ac','1','-ar','8000','-f','s16le','pipe:1'])
    pcm=array.array('h');pcm.frombytes(r.stdout)
    return [sum(map(abs,pcm[i:i+400]))/400 for i in range(0,len(pcm),400)]

def beats(ref):
    if not ref:return []
    values=envelope(source(ref,True),60)
    points=[]
    for i in range(6,len(values)-1):
        if values[i]>max(160,1.55*sum(values[i-6:i])/6) and values[i]>=values[i+1]:
            at=round(i*1.2)
            if not points or at-points[-1]>=7:points.append(at)
    return points

def diff(a,b):
    return sum(abs(x-y) for x,y in zip(a,b))/len(a)

def analyse(ref,talk):
    p=source(ref)
    stat=meta(p)
    r=ff(['-v','error',*inputs(p),'-t','180','-an','-vf','fps=3,scale=48:28:flags=area,format=gray','-f','rawvideo','pipe:1'])
    n=48*28
    frames=[r.stdout[i:i+n] for i in range(0,len(r.stdout)-n+1,n)]
    require(frames,'素材无法解码。')
    stat['frames']=min(stat['frames'],len(frames)*8+4)
    samples=[];prev=None
    for fr in frames:
        tiny=fr[::7]
        light=sum(tiny)/len(tiny)
        motion=diff(tiny,prev) if prev else 0
        edge=diff(fr[::4],fr[1::4])
        score=min(edge,28)+min(motion,12)*.35-max(0,motion-30)*.6
        if light<14 or light>245:score-=80
        samples.append((score,motion,tiny))
        prev=tiny
    silence=[]
    if talk and stat['audio']:
        env=envelope(p,stat['frames']/FPS)
        cutoff=min(450,sum(env)/max(1,len(env))*.35)
        silence=[round(i*1.2) for i in range(2,len(env)-1) if max(env[i-2:i+2])<cutoff]
    return stat,samples,silence

def settings(d):
    require(isinstance(d.get('template'),str) and d['template'] in PRESETS and isinstance(d.get('aspect'),str) and d['aspect'] in SIZE)
    require(d.get('length') in (15,30,60) and d.get('fit') in ('cover','contain'))
    require(type(d.get('volume')) is int and 0<=d['volume']<=100)
    music=d.get('music') or ''
    if music:source(music,True)
    return dict(template=d['template'],aspect=d['aspect'],length=d['length'],fit=d['fit'],
                music=music,volume=d['volume'],mute=d.get('mute') is True,subtitles=d.get('subtitles') is True)

def check_cuts(cuts):
    require(isinstance(cuts,list) and 1<=len(cuts)<=48,'时间线需要 1 到 48 个镜头。')
    out=[]
    for c in cuts:
        require(isinstance(c,dict))
        ref=c.get('ref');source(ref)
        start,count,x,y=[c.get(k) for k in ('start','count','x','y')]
        require(all(type(v) is int for v in (start,count,x,y)))
        require(0<=start<180*FPS and 6<=count<=60*FPS and start+count<=180*FPS and 0<=x<=100 and 0<=y<=100)
        source_note=c.get('source_note','')
        auth_note=c.get('auth_note','')
        require(isinstance(source_note,str) and isinstance(auth_note,str) and len(source_note)<=200 and len(auth_note)<=200,'来源或授权备注过长。')
        require(not re.search(r'[<>\x00-\x08\x0b-\x1f]',source_note+auth_note),'备注不能包含尖括号或控制符。')
        out.append(dict(ref=ref,start=start,count=count,x=x,y=y,locked=c.get('locked') is True,
                        source_note=source_note.strip(),auth_note=auth_note.strip()))
    require(sum(c['count'] for c in out)<=60*FPS,'剪辑总时长上限为 60 秒。')
    return out

def plan(data):
    cfg=settings(data);refs=data.get('refs')
    require(isinstance(refs,list) and 1<=len(refs)<=12 and all(isinstance(v,str) for v in refs),'请选择 1 到 12 段视频。')
    refs=list(dict.fromkeys(refs))
    _,unit=PRESETS[cfg['template']]
    talk=cfg['template']=='talk'
    limit=cfg['length']*FPS
    pins=data.get('pins',[])
    pins=check_cuts(pins) if pins else []
    require(all(c['ref'] in refs for c in pins),'请先解除已移除素材的镜头锁定。')
    budget=limit-sum(c['count'] for c in pins)
    require(budget>=0,'锁定片段超过目标时长，请增加时长或解锁。')
    marks=beats(cfg['music']) if not talk else []
    analysis={ref:analyse(ref,talk) for ref in refs}
    used={ref:[] for ref in refs}
    for c in pins:used[c['ref']].append((c['start'],c['start']+c['count']))
    warnings=[]
    if any(v[0]['long'] for v in analysis.values()):warnings.append('较长素材仅分析前 180 秒。')
    if marks and pins:warnings.append('本次保留锁定镜头，未自动对齐节拍。')
    if talk:warnings.append('优先在低音量处切换，请试听并核对句子是否完整。')
    chosen=[];seen=[]
    fixed=data.get('ends') is True
    # Reserve a closing shot before arranging the rest.
    last=None
    order=list(refs)
    if fixed and len(refs)>1 and budget>=24:
        endref=refs[-1]
        end=analysis[endref][0]['frames']
        size=min(unit,budget//3,end)
        if len(pins)<47 and size>=12 and not any(b>end-size for a,b in used[endref]):
            last=dict(ref=endref,start=end-size,count=size,x=50,y=50,reason='指定收尾',source_note='',auth_note='')
            used[endref].append((end-size,end));budget-=size
    need=set(refs) if data.get('all') else set()
    need.difference_update(ref for ref in refs if used[ref])
    while budget>=6 and len(chosen)+len(pins)<(47 if last else 48):
        found=False
        for ref in sorted(order,key=lambda r:r not in need):
            info,rows,pauses=analysis[ref]
            size=min(budget,unit if budget>=unit+12 else budget)
            if need:size=min(size,max(12,budget//len(need)))
            elapsed=sum(c['count'] for c in chosen)
            if marks and not pins and budget-size>=12:
                near=[m-elapsed for m in marks if abs(m-elapsed-size)<=6 and 12<=m-elapsed<=budget-6]
                if near:size=min(near,key=lambda v:abs(size-v))
            available=[];pos=0
            for a,b in sorted(used[ref])+[(info['frames'],info['frames'])]:
                if a-pos>=min(12,size):available.append((pos,a))
                pos=max(pos,b)
            options=[]
            for a,b in available:
                length=min(size,b-a)
                if length<min(12,size):continue
                candidates=[a] if talk else list(range(a,b-length+1,8))
                for start in candidates:
                    stop=start+length
                    if talk and pauses:
                        quiet=[i for i in pauses if start+12<=i<=stop and stop-i<=20]
                        if quiet and stop<b:stop=max(quiet)
                    window=rows[start//8:max(start//8+1,(stop+7)//8)]
                    if not window:continue
                    quality=sum(v[0] for v in window)/len(window)
                    sig=window[len(window)//2][2]
                    if quality<-25 and ref not in need and not talk:continue
                    rank=quality-12*sum(v[1]>46 for v in window[1:])+8*(stop-start)/size
                    options.append((rank,start,stop,sig))
            if not options:continue
            initial=fixed and not chosen and ref==refs[0]
            options.sort(key=(lambda t:t[1]) if talk or initial else (lambda t:-t[0]))
            pick=next((o for o in options[:30] if talk or initial or all(diff(o[3],s)>4 for s in seen)),None)
            if pick is None and ref in need:pick=options[0]
            if not pick:continue
            _,start,stop,sig=pick
            reason='指定开场' if initial else '按顺序保留口播' if talk else '优先清晰画面，减少跳切'
            if not pins and elapsed+stop-start in marks:reason+=' · 节拍'
            chosen.append(dict(ref=ref,start=start,count=stop-start,x=50,y=50,reason=reason,source_note='',auth_note=''))
            used[ref].append((start,stop));seen.append(sig);budget-=stop-start
            need.discard(ref)
            if not talk:order=order[order.index(ref)+1:]+order[:order.index(ref)+1]
            found=True;break
        if not found:break
    for c,raw in zip(pins,data.get('pins',[])):
        require(type(raw.get('index')) is int and 0<=raw['index']<48)
        c.update(locked=True,reason='保留锁定镜头')
        chosen.insert(max(0,min(int(raw.get('index',0)),len(chosen))),c)
    if last:chosen.append(last)
    if fixed and chosen and (chosen[0]['ref']!=refs[0] or chosen[-1]['ref']!=refs[-1]):
        warnings.append('首尾要求与可用素材或锁定镜头冲突，已优先保留锁定内容。')
    require(chosen,'未找到合适画面，可手动添加镜头或更换素材。')
    if budget:warnings.append('未重复素材补时长，成片比目标短 %.2f 秒。'%(budget/FPS))
    if need:warnings.append('未能包含所有必选素材，请加长时间或手动添加。')
    return dict(cuts=chosen,meta={k:v[0] for k,v in analysis.items()},warnings=warnings,beats=len(marks))


def spec(data):
    cfg=settings(data)
    cfg['cuts']=check_cuts(data.get('cuts'))
    require(len({c['ref'] for c in cfg['cuts']})<=12,'单次混剪最多使用 12 份视频。')
    require(shutil.disk_usage(e.ROOT).free>2*2**30,'请保留 2 GB 以上磁盘空间。')
    return cfg

def new_job(data):
    cfg=spec(data)
    ident=datetime.datetime.now().strftime('%Y%m%d-%H%M%S-')+secrets.token_hex(3)
    w,h=SIZE[cfg['aspect']]
    frames=sum(c['count'] for c in cfg['cuts'])
    return dict(id=ident,kind='mix',mode='t2v',provider='local',level='normal',style='plain',seed=None,
                prompt='混剪 · '+PRESETS[cfg['template']][0]+' · '+str(len(cfg['cuts']))+' 个镜头',
                model='智统视觉 · 本机混剪',aspect=cfg['aspect'],width=w,height=h,target=[w,h],
                clips=list(dict.fromkeys(c['ref'] for c in cfg['cuts'])),mix=cfg,seconds=round(frames/FPS,3),
                frames=frames,native_fps=FPS,export_fps=FPS,created=time.time(),file=ident+'.mp4',
                status='queued',message='等待混剪',progress=0)

def render(cfg,folder,call,update,preview=False):
    w,h=SIZE[cfg['aspect']]
    if preview:w,h=w//3,h//3
    meta_by_id={}
    pieces=[]
    audio=False
    for i,c in enumerate(cfg['cuts']):
        ref=c['ref'];p=source(ref)
        if ref not in meta_by_id:meta_by_id[ref]=meta(p)
        info=meta_by_id[ref]
        require(c['start']+c['count']<=info['frames']+1,'镜头超过素材时长，请重新选段。')
        update(progress=5+int(70*i/len(cfg['cuts'])),message=f"剪辑镜头 {i+1} / {len(cfg['cuts'])}")
        duration=c['count']/FPS
        part=f'cut{i:03d}.mkv'
        args=[e.FF,'-nostdin','-v','error','-ss',str(c['start']/FPS),*inputs(p)]
        real=info['audio'] and not cfg['mute']
        if not real:args+=['-f','lavfi','-i','anullsrc=channel_layout=stereo:sample_rate=48000']
        audio=audio or real
        if cfg['fit']=='cover':
            fit=(f"scale={w}:{h}:force_original_aspect_ratio=increase:force_divisible_by=2,"
                 f"crop={w}:{h}:(iw-ow)*{c['x']}/100:(ih-oh)*{c['y']}/100")
        else:
            fit=f'scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2'
        vf=f'setpts=PTS-STARTPTS,fps=24,{fit},setsar=1,format=yuv420p,tpad=stop_mode=clone:stop_duration=0.5,trim=end_frame={c["count"]}'
        af=f'aresample=48000:async=1:first_pts=0,aformat=channel_layouts=stereo,apad,atrim=end_sample={c["count"]*2000},afade=t=in:d=0.01,afade=t=out:st={duration-.015}:d=0.015'
        args+=['-map','0:v:0','-map','0:a:0' if real else '1:a:0','-vf',vf,'-af',af,
               '-t',str(duration),'-c:v','libx264','-threads','4','-crf','25' if preview else '17',
               '-preset','ultrafast' if preview else 'fast','-c:a','pcm_s16le',part]
        call(args)
        pieces.append('file '+part+'\nduration %.9f\n'%duration)
    update(progress=80,message='合并画面与音轨')
    (folder/'cuts.txt').write_text(''.join(pieces),encoding='ascii')
    length=sum(c['count'] for c in cfg['cuts'])/FPS
    args=[e.FF,'-nostdin','-v','error','-f','concat','-safe','1','-i','cuts.txt','-map','0:v']
    if cfg['music'] and cfg['volume']:
        # No looping. A short user track fades to silence at its natural end.
        track=source(cfg['music'],True)
        end=min(length,meta(track,True)['frames']/FPS)
        args=args[:-2]+inputs(track)+['-map','0:v']
        filters=(f"[1:a]aresample=48000,aformat=channel_layouts=stereo,volume={cfg['volume']/100},"
                 f"afade=t=out:st={max(0,end-.7)}:d={min(end,.7)},apad,atrim=duration={length}[bed];"
                 "[0:a]asplit=2[voice][key];[bed][key]sidechaincompress=threshold=0.04:ratio=6:attack=20:release=400[duck];"
                 "[voice][duck]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.92[mixed]")
        args+=['-filter_complex',filters,'-map','[mixed]']
        audio=True
    elif audio:args+=['-map','0:a:0','-af','alimiter=limit=0.92']
    else:args+=['-an']
    if audio:args+=['-c:a','aac','-b:a','192k']
    call(args+['-c:v','copy','-t',str(length),'-movflags','+faststart','result.mp4'])
    out=folder/'result.mp4'
    require(out.is_file() and out.stat().st_size>=1024,'本机混剪没有生成有效视频。')
    actual=meta(out)
    require(abs(actual['frames']-round(length*FPS))<=3 and actual['audio']==audio,'混剪时长或音轨异常，未交付。')
    return out,audio

def preview(data):
    cfg=spec(data)
    BASE.mkdir(exist_ok=True)
    dest=BASE/'previews';dest.mkdir(exist_ok=True)
    # Only discard expired previews from this feature, never library or input files.
    for f in dest.glob('*.mp4'):
        if re.fullmatch(r'[a-f0-9]{32}\.mp4',f.name) and time.time()-f.stat().st_mtime>86400:
            try:f.unlink()
            except OSError:pass
    with tempfile.TemporaryDirectory(dir=BASE) as tmp:
        def call(args):
            try:sp.run(args,cwd=tmp,stdin=sp.DEVNULL,capture_output=True,timeout=120,check=True,creationflags=e.FLAGS)
            except sp.SubprocessError as ex:raise RuntimeError('预览编码失败，请检查所选素材与音轨。') from ex
        out,_=render(cfg,Path(tmp),call,lambda **kw:None,True)
        key=secrets.token_hex(16)+'.mp4'
        out.replace(dest/key)
        return dict(file=key)

class Mix(e.Inference):
    def run(self):
        self.folder.mkdir()
        j=self.job
        try:
            try:out,audio=render(j['mix'],self.folder,self.call,self.update)
            except ValueError as ex:raise RuntimeError(str(ex)) from ex
            self.update(message='保存独立成片',progress=90,has_audio=audio)
            self.call([e.FF,'-v','error','-i',str(out),'-vf','scale=480:-2','-frames:v','1','thumb.jpg'])
            if self.stop.is_set():raise e.Cancelled
            (self.folder/'thumb.jpg').replace(e.LIB/(self.ident+'.jpg'))
            out.replace(e.OUTPUT/j['file'])
            if j['mix']['subtitles'] and (not audio or j['mix']['mute']):
                self.update(subtitle_warning='已静音或无原声，未自动识别字幕。')
            elif j['mix']['subtitles']:
                import subtitle
                self.update(message='成片已保存，正在本机识别中文字幕',progress=95)
                try:
                    result=subtitle.transcribe(dict(j,status='done'))
                    (e.LIB/(self.ident+'-mix.srt')).write_text(result['srt'],encoding='utf8')
                    self.update(mix_srt=True)
                except Exception:
                    self.update(subtitle_warning='自动识别未完成，可在成片预览中重试。')
        finally:
            if self.folder.parent==e.WORK and re.fullmatch(e.JOB_ID,self.folder.name):shutil.rmtree(self.folder,ignore_errors=True)
