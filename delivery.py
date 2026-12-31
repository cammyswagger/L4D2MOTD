"""Offline handoff of one completed work. Never bundle the database, prompts or credentials."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess as sp
import tempfile
import threading
import engine as e

BUSY=threading.Lock()

def source(job):
    key=job.get('id','')
    if (not isinstance(key,str) or not re.fullmatch(e.JOB_ID,key)
            or job.get('status')!='done' or job.get('file') not in [key+'.png',key+'.mp4']):
        raise ValueError('请选择已完成的本机作品。')
    path=e.OUTPUT/job['file']
    if not path.is_file() or path.is_symlink() or path.resolve().parent!=e.OUTPUT.resolve():
        raise ValueError('原文件缺失或位置异常。')
    return path

def sha256(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def facts(job):
    file=source(job)
    keys=('id','file','provider','mode','model','aspect','level','seconds','style','seed',
          'width','height','target','native_fps','export_fps','decoder','motion','has_audio',
          'trimmed_frames','first_size','keyframe','compose','pipeline','local_profile','kind')
    info={k:job[k] for k in keys if k in job}
    info.update(bytes=file.stat().st_size,sha256=sha256(file),generated_by_ai=True)
    if file.suffix=='.mp4':
        import video_finish
        try:info.update(video_finish.audio_report(e.FF,file,e.FLAGS))
        except (sp.SubprocessError,RuntimeError,OSError):info['audio_warning']='无法检查音轨，请试听原片。'
    risk='素材、肖像、商标和发布标识仍需逐项核对。'
    if job.get('kind')=='mix':
        info['generated_by_ai']=None
        info['edit_list']=job.get('mix',{})
        risk='混剪包含用户选取的素材，需逐段核对来源、音乐、肖像授权及生成内容标识。'
    elif job.get('kind')=='stitch':
        risk='拼接作品需逐段检查来源、音轨和授权。'
    elif job.get('provider','local')!='local':
        risk='需另核服务商条款、模型许可和素材授权。'
    elif job.get('mode')=='t2v' and not job.get('keyframe') and job.get('level')=='draft':
        risk='轻量档 rCM 与转换权重授权链未确认，暂不建议用于商单。'
    info['review']=risk
    if job.get('model_files'):
        pinned=json.loads((e.ROOT/'setup/manifest.json').read_text(encoding='utf8'))
        info['installed_manifest_references']=[
            dict(name=name,expected_sha256=pinned['models/'+name]['sha256'],url=pinned['models/'+name]['url'])
            for name in job['model_files'] if 'models/'+name in pinned]
    return info

def labelled(job,folder=None):
    src=source(job)
    if job.get('provider','local')!='local' or job.get('kind')=='stitch' or src.suffix!='.mp4':
        raise ValueError('标识副本仅支持本机直接生成的 MP4。')
    if not BUSY.acquire(blocking=False):raise ValueError('请等待本次标识导出完成。')
    try:
        fonts=Path(os.environ.get('SystemRoot','C:/Windows'))/'Fonts'
        if not (fonts/'msyh.ttc').is_file():raise ValueError('本机缺少微软雅黑字体，未生成副本。')
        root=folder or e.ROOT/'deliveries'
        root.mkdir(exist_ok=True)
        dest=root/(job['id']+'-AI')
        if dest.exists():
            raise ValueError('该作品已有标识副本。请打开交付目录查看，或将旧副本移走后再导出。')
        with tempfile.TemporaryDirectory(prefix='.render-',dir=root) as tmp:
            target=Path(tmp)/(job['id']+'-AI.mp4')
            mixed=job.get('kind')=='mix'
            visible='含 AI 生成内容' if mixed else 'AI 生成'
            note=('Contains AI-generated content' if mixed else 'AI-generated video')+' | LumaFrame | '+job['id']
            draw="drawtext=fontfile=msyh.ttc:text='AI 生成':fontsize=max(22\\,h/32):fontcolor=white:box=1:boxcolor=black@0.64:boxborderw=9:x=24:y=22"
            draw=draw.replace('AI 生成',visible)
            args=[e.FF,'-nostdin','-hide_banner','-v','error','-n','-threads','2','-i',str(src),
                  '-map','0:v:0','-map','0:a?','-map_metadata','0','-vf',draw,'-c:v','libx264','-crf','16',
                  '-threads','4','-preset','fast','-pix_fmt','yuv420p','-c:a','copy','-metadata','comment='+note,
                  '-metadata','ai_generated=true','-metadata','content_id='+job['id'],
                  '-movflags','+faststart+use_metadata_tags',str(target)]
            try:sp.run(args,cwd=fonts,check=True,capture_output=True,timeout=240,creationflags=e.FLAGS)
            except sp.SubprocessError:raise RuntimeError('标识副本导出失败，原件未变动。') from None
            if not target.is_file() or target.stat().st_size<1024:raise RuntimeError('标识副本无效。')
            detail=facts(job)
            detail['copy']=dict(filename=target.name,sha256=sha256(target),visible=visible,note=note)
            (Path(tmp)/'delivery.json').write_text(json.dumps(detail,ensure_ascii=False,indent=2),encoding='utf8')
            Path(tmp).rename(dest)
        return {'folder':dest.name}
    finally:BUSY.release()
