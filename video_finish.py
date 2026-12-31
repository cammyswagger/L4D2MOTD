"""Offline video processing: preserve shot boundaries and limit transient decoder artifacts."""
from statistics import median
import re
import struct
import subprocess as sp

def clamp(x,lo,hi):
    return min(hi,max(lo,x))

def moments(plane):
    mean=sum(plane)/len(plane)
    return mean,max(1.,sum((v-mean)**2 for v in plane)/len(plane))**.5

def clipping(y,u,v):
    # Sample BT.709 limited-range YCbCr. Count clipped channels, not entire pixels.
    n=0
    for a,b,c in zip(y,u,v):
        l=1.164*(a-16);b-=128;c-=128
        for value in (l+1.793*c,l-.213*b-.533*c,l+2.112*b):
            n+=value<=4 or value>=251
    return n/(3*len(y))

def inspect(raw,n,count):
    stats=[];cuts=[];clipped=[];previous=None
    with raw.open('rb') as stream:
        for i in range(count):
            planes=[stream.read(n)[::47] for _ in range(3)]
            y=planes[0]
            if previous is not None:
                diff=sum(abs(a-b) for a,b in zip(y,previous))/len(y)
                if diff>32:cuts.append(i)
            previous=y
            stats.append([moments(p) for p in planes])
            if i<10:clipped.append(clipping(*planes))
    return stats,cuts,clipped

def trim_count(clipped,cuts):
    # Avoid dropping a healthy first frame or borrowing reference levels across a cut.
    if len(clipped)<8 or (cuts and cuts[0]<=7):return 0
    baseline=median(clipped[4:8])
    threshold=max(.085,2.0*baseline,baseline+.055)
    if clipped[0]<threshold:return 0
    return 2 if clipped[1]>threshold and clipped[2]<clipped[1] else 1

def stabilize(raw,dest,n,count,conditioned,tiny,stop,cancelled):
    stats,cuts,clipped=inspect(raw,n,count)
    skip=trim_count(clipped,cuts) if not conditioned else 0
    ref=stats[:1] if conditioned else stats[4:8]
    end=min(cuts[0] if cuts else count,9 if conditioned else 7)
    # Do not flatten a genuine fade, correct clean footage or force natural exposure shifts back to the initial palette.
    if not conditioned and not skip:end=0
    if conditioned and (not tiny or end==1):end=1
    with raw.open('rb') as src,dest.open('wb') as out:
        src.seek(3*n*skip)
        for i in range(skip,count):
            if stop.is_set():raise cancelled
            mix=0
            if i<end and not (conditioned and not i):
                mix=(.75 if conditioned else .82)*(1-(i-skip)/max(1,end-skip))**1.35
            for k,(mu,sigma) in enumerate(stats[i]):
                plane=src.read(n)
                if not mix:
                    out.write(plane)
                    continue
                target=median(p[k][0] for p in ref)
                std=median(p[k][1] for p in ref)
                gain=1+mix*(clamp(std/max(sigma,4),.72,1.13)-1) if sigma>=4 else 1
                limit=14 if k==0 else 6
                shift=clamp(target-mu,-limit,limit)*mix
                table=bytes(clamp(round((x-mu)*gain+mu+shift),16,235 if k==0 else 240) for x in range(256))
                out.write(plane.translate(table))
    return skip,cuts

def validate_png(path,width,height):
    with path.open('rb') as f:header=f.read(24)
    if len(header)!=24 or header[:16]!=b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR' or struct.unpack('>II',header[16:])!=(width,height):
        raise RuntimeError('生成的 PNG 尺寸或文件头异常。')

def encode(task,ff,cancelled):
    j=task.job
    folder=task.folder
    target=folder/'video.mp4'
    paths=sorted(folder.glob('f*.png'))
    w,h=j['width'],j['height']
    if len(paths)!=j['frames'] or paths!=[folder/f'f{i:03d}.png' for i in range(j['frames'])]:
        raise RuntimeError('推理帧缺失或顺序异常，已停止导出。')
    for path in paths:validate_png(path,w,h)
    source_fps=j.get('native_fps',8)
    raw=folder/'frames.yuv'
    task.call([ff,'-nostdin','-v','error','-threads','3','-framerate',str(source_fps),'-start_number','0',
               '-i','f%03d.png','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv444p',
               '-f','rawvideo',str(raw)])
    if raw.stat().st_size!=len(paths)*3*w*h:
        raise RuntimeError('视频尺寸或帧数不一致。')
    skip,cuts=stabilize(raw,folder/'balanced.yuv',w*h,len(paths),j['mode']=='i2v' or j.get('keyframe',False),
                        j.get('decoder','tiny')=='tiny',task.stop,cancelled)
    raw.unlink()
    tw,th=j['target']
    # Source has N+1 frames including the end sample. Keep exact output time after a transient trim.
    rate=f"{len(paths)-1-skip}/{j['seconds']}"
    smooth=j.get('motion','smooth')=='smooth' and source_fps<16
    motion=('minterpolate=fps=24:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:me=epzs:vsbmc=1:scd=fdiff:scd_threshold=10'
            if smooth else 'fps=24')
    timing='tpad=stop_mode=clone:stop=3,'+motion
    if smooth and cuts:
        # minterpolate can promote the next shot by one output frame. Use a
        # nearest-source interval on either side of cuts, leaving other motion intact.
        dt=j['seconds']/(len(paths)-1-skip)
        windows='+'.join(f'between(T,{(idx-skip-1)*dt:.8f},{(idx-skip+1)*dt:.8f})' for idx in cuts)
        timing=('tpad=stop_mode=clone:stop=3,split=2[smooth][orig];[smooth]'+motion+
                "[inter];[orig]fps=24[native];[inter][native]blend=all_expr='if("+windows+",B,A)':shortest=1")
    vf=(f'{timing},'
        f'scale={tw}:{th}:force_original_aspect_ratio=increase:flags=lanczos:in_color_matrix=bt709:out_color_matrix=bt709,'
        f'crop={tw}:{th},setsar=1,format=yuv420p')
    task.call([ff,'-nostdin','-v','error','-f','rawvideo','-pix_fmt','yuv444p','-video_size',f'{w}x{h}',
               '-framerate',rate,'-i','balanced.yuv','-vf',vf,'-frames:v',str(j['seconds']*24),'-an',
               '-c:v','libx264','-threads','5','-preset','fast','-crf','16','-color_range','tv',
               '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
               '-metadata','comment=AI-generated video | LumaFrame | '+j['id'],
               '-movflags','+faststart',str(target)])
    task.update(trimmed_frames=skip,detected_cuts=cuts,export_fps=24,has_audio=False)
    return target

def has_audio(ff,path,flags):
    # ffprobe is not bundled. Have ffmpeg list input streams without decoding the film.
    result=sp.run([ff,'-nostdin','-hide_banner','-i',str(path),'-map','0:v:0','-frames:v','0',
                   '-an','-f','null','-'],capture_output=True,timeout=30,creationflags=flags)
    if result.returncode:raise RuntimeError('拼接源视频读取失败。')
    return bool(re.search(rb'Stream #0:\d+[^\r\n]*: Audio:',result.stderr.split(b'Stream mapping:')[0]))

def audio_report(ff,path,flags):
    """Read original audio only, without rewriting a container or the gallery."""
    if not has_audio(ff,path,flags):return dict(has_audio=False)
    result=sp.run([ff,'-nostdin','-hide_banner','-nostats','-protocol_whitelist','file,pipe',
                   '-i',str(path),'-map','0:a:0','-vn','-af','ebur128=peak=true:framelog=verbose',
                   '-f','null','-'],capture_output=True,timeout=60,creationflags=flags)
    summary=result.stderr.rsplit(b'Summary:',1)[-1]
    info=dict(has_audio=True)
    for field,pattern in [('true_peak',rb'Peak:\s*([+-]?\d+\.\d+) dBFS'),('loudness',rb'I:\s*([+-]?\d+\.\d+) LUFS')]:
        m=re.search(pattern,summary)
        if m:info[field]=float(m[1])
    if info.get('true_peak',-100)>-1:
        info['audio_warning']='音频峰值余量不足，建议降低音量后再交付。'
    elif info.get('loudness',0)<-50:
        info['audio_warning']='音轨接近静音，请试听原片。'
    return info

def stitch_args(ff,paths,target,width,height,flags):
    streams=[has_audio(ff,p,flags) for p in paths]
    audio=any(streams)
    args=[ff,'-nostdin','-v','error']
    filters=[];inputs=[]
    for i,(path,real_audio) in enumerate(zip(paths,streams)):
        args+=['-threads','2','-i',str(path)]
        filters.append(f'[{i}:v:0]setpts=PTS-STARTPTS,scale={width}:{height}:force_original_aspect_ratio=decrease,'
                       f'pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24,format=yuv420p[v{i}]')
        inputs.append(f'[v{i}]')
        if audio:
            src=(f'[{i}:a:0]aresample=48000:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo'
                 if real_audio else 'anullsrc=r=48000:cl=stereo:d=0.001,aformat=sample_fmts=fltp')
            # concat pads short audio up to the next video boundary. Pad the final track separately.
            filters.append(src+f',asetpts=PTS-STARTPTS[a{i}]')
            inputs.append(f'[a{i}]')
    filters.append(''.join(inputs)+f'concat=n={len(paths)}:v=1:a={int(audio)}[out]'+('[sound]' if audio else ''))
    if audio:filters.append('[sound]apad[aligned]')
    args+=['-filter_complex_threads','2','-filter_complex',';'.join(filters),'-map','[out]']
    args+=['-map','[aligned]','-shortest','-c:a','aac','-b:a','192k'] if audio else ['-an']
    args+=['-c:v','libx264','-threads','4','-preset','fast','-crf','18','-movflags','+faststart',str(target)]
    return args,audio
