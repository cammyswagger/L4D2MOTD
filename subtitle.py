import json
import subprocess as sp
import tempfile
import threading
import re
import wave
from array import array
from pathlib import Path
import engine as e
import delivery

BUSY=threading.Lock()
TOOL=e.ROOT/'tools'/'whisper'

STAMP=r'(\d{2,}):(\d\d):(\d\d),(\d{3})'
def speech_window(wav,srt):
    # A sustained, loud opening can dominate Whisper's short-clip decoding.
    # Only consider another pass if the first pass misses most of the audio.
    with wave.open(str(wav),'rb') as audio:
        if (audio.getnchannels(),audio.getsampwidth(),audio.getframerate())!=(1,2,16000):return
        length=audio.getnframes()/16000
        if not 4<=length<=45:return
        end=re.findall(r'-->\s*'+STAMP,srt)
        if end:
            h,m,s,ms=map(int,end[-1])
            if (3600*h+60*m+s+ms/1000)>.38*length:return
        levels=[]
        while block:=audio.readframes(640):
            samples=array('h',block)
            levels.append((sum(x*x for x in samples)/len(samples))**.5/32768)
    if sum(v>.19 for v in levels[:15])<12:return
    gap=next((i for i in range(15,min(95,len(levels)-3)) if max(levels[i:i+3])<.062),None)
    if gap is None or sum(v>.035 for v in levels[gap+15:])<20:return
    tail=max(i for i,v in enumerate(levels) if v>.035)
    return gap*40,min(round(length*1000),(tail+1)*40+430)

def offset_cues(text,ms):
    def fmt(m):
        hours,minutes,seconds,sub=map(int,m.groups())
        total,sub=divmod((hours*3600+minutes*60+seconds)*1000+sub+ms,1000)
        minutes,seconds=divmod(total,60)
        return f'{minutes//60:02d}:{minutes%60:02d}:{seconds:02d},{sub:03d}'
    return '\n'.join(re.sub(STAMP,fmt,line) if '-->' in line else line for line in text.splitlines())

def decode(exe,model,wav,out):
    sp.run([str(exe),'-ng','-t','4','-l','zh','-m',str(model),'-f',str(wav),'-osrt','-ojf','-of',str(out)],check=True,capture_output=True,timeout=300,creationflags=e.FLAGS)
    srt=out.with_suffix('.srt')
    text=srt.read_text(encoding='utf-8-sig').strip() if srt.is_file() else ''
    marks=confidence_marks(out.with_suffix('.json'),text)
    return text,marks

def confidence_marks(path,srt):
    """Use whisper.cpp JSON token probability p. Missing JSON means no marks."""
    if not path.is_file() or not srt:return []
    try:
        data=json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError):
        return []
    rows=data.get('transcription') if isinstance(data,dict) else None
    if not isinstance(rows,list):return []
    blocks=[b for b in re.split(r'\n\s*\n',srt.strip()) if '-->' in b]
    marks=[]
    for i,row in enumerate(rows):
        if not isinstance(row,dict):continue
        tokens=row.get('tokens') if isinstance(row.get('tokens'),list) else []
        probs=[t.get('p') for t in tokens if isinstance(t,dict) and isinstance(t.get('p'),(int,float))]
        if not probs:continue
        score=sum(probs)/len(probs)
        if score<0.55 or min(probs)<0.35:
            marks.append(dict(index=i+1,score=round(score,3),text=str(row.get('text') or '').strip()))
    if marks and len(marks)>len(blocks):
        marks=marks[:len(blocks)]
    return marks

def apply_marks(srt,marks):
    if not marks:return srt
    low={m['index'] for m in marks}
    blocks=re.split(r'\n\s*\n',srt.strip())
    out=[]
    cue=0
    for block in blocks:
        if '-->' not in block:
            out.append(block);continue
        cue+=1
        lines=block.splitlines()
        if cue in low and lines:
            text_at=next((i for i,line in enumerate(lines) if '-->' in line),None)
            if text_at is not None and text_at+1<len(lines) and not lines[text_at+1].startswith('【低置信度】'):
                lines[text_at+1]='【低置信度】'+lines[text_at+1]
        out.append('\n'.join(lines))
    return '\n\n'.join(out)+'\n'

def transcribe(job):
    src=delivery.source(job)
    if src.suffix.lower()!='.mp4': raise ValueError('请选择视频作品。')
    import video_finish
    if not video_finish.has_audio(e.FF,src,e.FLAGS):
        raise ValueError('此视频没有音轨，无法识别人声。')
    exe=TOOL/'whisper-cli.exe'
    model=TOOL/'ggml-small.bin'
    if not exe.is_file() or not model.is_file(): raise RuntimeError('本地字幕模型或工具缺失。')
    if not BUSY.acquire(blocking=False): raise RuntimeError('字幕识别正在进行，请稍候。')
    try:
        with tempfile.TemporaryDirectory(prefix='.subtitle-',dir=e.ROOT) as tmp:
            wav=Path(tmp)/'audio.wav'
            out=Path(tmp)/'result'
            sp.run([e.FF,'-nostdin','-v','error','-i',str(src),'-map','0:a:0','-vn','-ar','16000','-ac','1','-c:a','pcm_s16le',str(wav)],check=True,capture_output=True,timeout=120,creationflags=e.FLAGS)
            result,marks=decode(exe,model,wav,out)
            window=speech_window(wav,result)
            if window:
                start,stop=window
                voice=Path(tmp)/'voice.wav'
                try:
                    sp.run([e.FF,'-nostdin','-v','error','-i',str(wav),'-ss',str(start/1000),'-to',str(stop/1000),
                            '-af','highpass=f=90,lowpass=f=7400,acompressor=threshold=-19dB:ratio=2:attack=4:release=90:makeup=2',
                            str(voice)],check=True,capture_output=True,timeout=60,creationflags=e.FLAGS)
                    alternative,alt_marks=decode(exe,model,voice,Path(tmp)/'retry')
                    if alternative.count('-->')>result.count('-->'):
                        marked=apply_marks(offset_cues(alternative,start),alt_marks)
                        return dict(srt=marked,original=result,low_confidence=alt_marks,
                                    confidence_source='whisper.cpp JSON token probability p',
                                    note='检测到开头强声，已补识别后段并恢复时间码。请听原声核对，尤其是开头。低置信度句子已标出。')
                except (sp.SubprocessError,OSError):
                    if not result:raise
            if not result: raise RuntimeError('没有识别出字幕，请检查音轨。')
            return dict(srt=apply_marks(result,marks),low_confidence=marks,
                        confidence_source='whisper.cpp JSON token probability p' if marks or Path(str(out)+'.json').is_file() else '')
    except (sp.SubprocessError,OSError) as ex:
        raise RuntimeError('字幕识别失败，可能无音轨或超时；原片未改动。') from ex
    finally:
        BUSY.release()
