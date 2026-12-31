"""Loopback-only server. Start from desktop or run runtime/python.exe app.py."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import ctypes
import json
import os
import queue
import re
import secrets
import subprocess
import sys
import threading
import time
import traceback
import webbrowser

import engine as e
import access
import cloud
import gpu_status
import ltx_director
import delivery
import subtitle
import director_chat
import montage

ADDRESS = ('127.0.0.1', 8796)
HOST = '%s:%s' % ADDRESS
URL = 'http://' + HOST
TOKEN = secrets.token_urlsafe(24)
LOCK = threading.RLock()
JOBS = {}
PENDING = queue.Queue()
RUNNING = {}
BUSY = ('queued','running','stopping')
STOPPING = False
WEB = e.ROOT/'studio'
TRASH=e.ROOT/'recycle'
TRASH.mkdir(exist_ok=True)

def ltx_path(key):
    if not isinstance(key,str) or not re.fullmatch(e.JOB_ID,key):raise ValueError('任务编号无效。')
    return e.LIB/(key+'-ltx.json')

def create_request(data):
    enhanced=data.get('provider')=='autodl' and data.get('mode') in ('i2v','t2v') and data.get('ltx') is not False
    if enhanced:
        if data.get('mode')=='i2v' and not str(data.get('prompt','')).strip():
            data=dict(data,prompt=ltx_director.default_motion(data.get("ltx")))
        plan,assets=ltx_director.build(data)
        settings={**plan['options'],**assets}
    j=e.create_job(data)
    try:
        if enhanced:
            if plan['worker_text']!=j['prompt']:
                j['render_text']=plan['worker_text']
            # Keep images and long prompt text out of the continuously polled job list.
            ltx_path(j['id']).write_text(json.dumps(settings,ensure_ascii=False),encoding='utf8')
            j['ltx']={'version':plan['version'],'look':plan['look'],'cfg':settings['cfg'],
                      'msr':sum('image' in r for r in assets['references']),'end':plan['end_frame'],
                      'segments':[p['seconds'] for p in plan['parts']]}
        return j
    except Exception:
        ltx_path(j['id']).unlink(missing_ok=True)
        (e.LIB/(j['id']+'-input.png')).unlink(missing_ok=True)
        raise

def record(job):
    dst = e.LIB/(job['id']+'.json')
    tmp = dst.with_suffix('.new')
    tmp.write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf8')
    tmp.replace(dst)

def restore():
    for file in sorted(e.LIB.glob('*.json')):
        if not re.fullmatch(e.JOB_ID,file.stem):
            continue
        try:
            j=json.loads(file.read_text(encoding='utf8'))
            if file.stem!=j['id'] or j['file'] not in (file.stem+'.mp4',file.stem+'.png'):
                continue
            if j['status'] in BUSY:
                if (e.OUTPUT/j['file']).is_file() and (e.LIB/(file.stem+'.jpg')).is_file():
                    j.update(status='done',message='已完成',progress=100)
                else:
                    j.update(status='error',message='上次关机或退出时未完成，可复用参数重新生成。')
                record(j)
            if j['status'] in ('cancelled','dismissed'):
                continue
            if j['status']=='done' and not (e.OUTPUT/j['file']).is_file():
                continue
            JOBS[j['id']]=j
        except (KeyError,ValueError,OSError):
            traceback.print_exc()

def worker():
    while True:
        key=PENDING.get()
        with LOCK:
            j=JOBS[key]
            if j['status']!='queued':
                continue
            def update(**kw):
                with LOCK:
                    if j['status']=='stopping' and 'remote_id' in kw:
                        j['remote_id']=kw['remote_id']
                        record(j)
                    if j['status']!='stopping':
                        j.update(kw)
                        if 'remote_id' in kw:
                            record(j)
            task=(montage.Mix if j.get('kind')=='mix' else e.Stitch if j.get('kind')=='stitch' else e.Inference if j.get('provider','local')=='local' else cloud.Remote)(j,update)
            RUNNING[key]=task
            j.update(status='running',started=time.time(),progress=1,message='准备生成')
        try:
            task.run()
            result=dict(status='done',progress=100,message='已完成')
        except e.Cancelled:
            result=dict(status='cancelled',message='已取消')
        except Exception as err:
            traceback.print_exc()
            result=dict(status='error',message=str(err) if isinstance(err,RuntimeError) else '生成中断，请检查本机日志。')
        with LOCK:
            RUNNING.pop(key,None)
            j.update(**result,elapsed=round(time.time()-j['started'],1))
            if j.get('provider')=='autodl' and 'gpu_rate' in j:j['estimated_cost_cny']=round(j['gpu_rate']*j['elapsed']/3600,4)
            try:
                record(j)
                if j['status']=='cancelled':
                    (e.LIB/(key+'-input.png')).unlink(missing_ok=True)
                    ltx_path(key).unlink(missing_ok=True)
            except OSError:
                traceback.print_exc()

def dismiss_error(key):
    if not isinstance(key,str) or not re.fullmatch(e.JOB_ID,key):raise ValueError('任务编号无效。')
    job=JOBS.get(key)
    if not job or job.get('status')!='error':raise ValueError('只能移除失败任务。')
    saved=dict(job,status='dismissed',message='已移除失败记录')
    record(saved)
    ltx_path(key).unlink(missing_ok=True)
    JOBS.pop(key,None)
    return {'ok':True}

def recycle_rows():
    out=[]
    for folder in TRASH.iterdir():
        if not folder.is_dir() or not re.fullmatch(e.JOB_ID,folder.name):continue
        try:
            j=json.loads((folder/(folder.name+'.json')).read_text(encoding='utf8'))
            if j['id']==folder.name and j['file'] in (folder.name+'.mp4',folder.name+'.png'):out.append(dict(id=j['id'],prompt=j['prompt'],seconds=j.get('seconds',0),created=j.get('created',0)))
        except (ValueError,KeyError,OSError):continue
    return sorted(out,key=lambda x:x['created'],reverse=True)

def trash_job(key):
    if montage.BUSY.locked():raise ValueError('请等待本机选段或预览完成。')
    if subtitle.BUSY.locked():raise ValueError('正在识别字幕，请稍后移动作品。')
    if delivery.BUSY.locked():raise ValueError('正在导出标识副本，请稍后移动作品。')
    j=JOBS.get(key)
    if not isinstance(key,str) or not re.fullmatch(e.JOB_ID,key) or not j or j['status']!='done':raise ValueError('只能删除已完成作品。')
    if any(x.get('status') in BUSY and key in x.get('clips',[]) for x in JOBS.values()):raise ValueError('作品正在用于视频拼接，请稍后删除。')
    if j['file'] not in (key+'.mp4',key+'.png'):raise ValueError('作品文件名异常。')
    folder=TRASH/key
    if folder.exists():raise ValueError('回收区已存在同名作品。')
    folder.mkdir();moved=[]
    try:
        for src in (e.OUTPUT/j['file'],e.LIB/(key+'.jpg'),e.LIB/(key+'-mix.srt'),e.LIB/(key+'-input.png'),ltx_path(key),e.LIB/(key+'.json')):
            if src.is_file():
                dst=folder/src.name;src.replace(dst);moved.append((src,dst))
        if not (folder/j['file']).is_file() or not (folder/(key+'.json')).is_file():raise OSError('作品不完整。')
        JOBS.pop(key)
    except Exception:
        for src,dst in reversed(moved):dst.replace(src)
        if not any(folder.iterdir()):folder.rmdir()
        raise
    return {'ok':True}

def restore_trash(key):
    if not isinstance(key,str) or not re.fullmatch(e.JOB_ID,key) or key in JOBS:raise ValueError('回收作品编号异常。')
    folder=TRASH/key; j=json.loads((folder/(key+'.json')).read_text(encoding='utf8'))
    if j.get('id')!=key or j.get('file') not in (key+'.mp4',key+'.png'):raise ValueError('作品文件异常。')
    pairs=[(folder/j['file'], e.OUTPUT/j['file']),(folder/(key+'.jpg'),e.LIB/(key+'.jpg')),(folder/(key+'-input.png'),e.LIB/(key+'-input.png')),(folder/(key+'.json'),e.LIB/(key+'.json'))]
    pairs.append((folder/(key+'-mix.srt'),e.LIB/(key+'-mix.srt')))
    pairs.append((folder/ltx_path(key).name,ltx_path(key)))
    if not pairs[0][0].is_file() or any(dst.exists() for src,dst in pairs if src.exists()):raise ValueError('恢复目标有冲突或文件缺失。')
    moved=[]
    try:
        for src,dst in pairs:
            if src.is_file():src.replace(dst);moved.append((src,dst))
        JOBS[key]=j
        if not any(folder.iterdir()):folder.rmdir()
    except Exception:
        JOBS.pop(key,None)
        for src,dst in reversed(moved):dst.replace(src)
        raise
    return {'ok':True}

GPU_CONNECT = threading.Lock()

def reconnect_gpu(video=False):
    """Reconnect only the existing authorized instance, outside the job lock."""
    if not GPU_CONNECT.acquire(blocking=False):
        raise ValueError('正在连接云显卡，请稍后检测。')
    try:
        if not video:
            return gpu_status.reconnect()
        if not gpu_status.get_health().get('ready'):
            gpu_status.reconnect()
        status=gpu_status.probe()
        if status.get('video_ready'):
            return {'ok':True}
        if not (status.get('state')=='gpu' and status.get('worker') and
                status.get('ltx_verified') and status.get('engine') and status.get('ffmpeg')):
            raise ValueError('请检查显卡、视频模型校验和推理环境。')
        # Never run restore scripts here. They may install new packages.
        result=gpu_status.shell("""set -eu
cd /opt/ltx25-runtime/ComfyUI || exit 1
if ! test -x ../venv/bin/python || ! test -s main.py || ! test -s ../model-paths.yaml || ! test -s /root/autodl-tmp/lumaframe/ltx25.ready; then
  echo missing; exit 0
fi
if pgrep -f '^/opt/ltx25-runtime/venv/bin/python -u main.py' >/dev/null || (echo > /dev/tcp/127.0.0.1/8188) 2>/dev/null; then
  echo pending; exit 0
fi
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
nohup /opt/ltx25-runtime/venv/bin/python -u main.py --listen 127.0.0.1 --port 8188 --extra-model-paths-config /opt/ltx25-runtime/model-paths.yaml --disable-auto-launch --offline >> ../ltx-start.log 2>&1 </dev/null &
echo started
""").strip()
        if result=='missing':
            raise ValueError('云端缺少现有 LTX 运行环境，未安装或下载任何组件。')
        for _ in range(15):
            time.sleep(1)
            if gpu_status.get_health().get('video_ready'):
                return {'ok':True}
        raise ValueError('视频服务尚未就绪，请稍后点检测。若仍未就绪，请检查云端 ltx-start.log。')
    except subprocess.TimeoutExpired as ex:
        raise ValueError('云显卡连接超时，请稍后点检测。') from ex
    finally:
        GPU_CONNECT.release()
        gpu_status.refresh()

def info(check_gpu=False):
    with LOCK:
        jobs=[j.copy() for j in reversed(list(JOBS.values())) if j['status']!='cancelled']
    missing=e.local_readiness()
    gpu=gpu_status.status() if check_gpu else gpu_status.snapshot()
    return dict(app='LumaFrame',key=TOKEN,version='2.0.1',tools_ready=True,ltx_rules=2,video_reconnect=True,ltx_still=True,gpu=gpu,missing=missing,cloud=cloud.public_config(access.settings()),memory=e.free_memory(),sizes=e.SIZES,
                image=not missing['image'],video=any(not missing[k] for k in ('legacy','fast','full')),jobs=jobs,recycle=recycle_rows(),now=time.time())


def purge_recycle(ids,confirmation):
    if confirmation!='PERMANENT_DELETE' or not isinstance(ids,list) or not ids or not all(isinstance(k,str) and re.fullmatch(e.JOB_ID,k) for k in ids) or len(set(ids))!=len(ids):
        raise ValueError('请先确认要彻底删除的回收作品。')
    def safe_plain(path):
        info=path.lstat()
        return not path.is_symlink() and not (getattr(info,'st_file_attributes',0)&0x400)
    root=TRASH.resolve()
    if not safe_plain(TRASH):raise ValueError('回收区路径异常。')
    plans=[]
    for key in ids:
        folder=TRASH/key
        if key in JOBS or not folder.is_dir() or not safe_plain(folder) or folder.resolve().parent!=root:
            raise ValueError('只能删除回收区中的作品，请刷新后重试。')
        meta=folder/(key+'.json')
        if not meta.is_file() or not safe_plain(meta):raise ValueError('回收区记录异常。')
        j=json.loads(meta.read_text(encoding='utf8'))
        if j.get('id')!=key or j.get('file') not in (key+'.png',key+'.mp4'):raise ValueError('回收作品文件名异常。')
        allowed={key+'.json',j['file'],key+'.jpg',key+'-input.png',key+'-mix.srt',ltx_path(key).name}
        files=list(folder.iterdir())
        if not (folder/j['file']).is_file() or any(p.name not in allowed or not p.is_file() or not safe_plain(p) or p.resolve().parent!=folder.resolve() for p in files):
            raise ValueError('回收区含异常文件，未执行删除。')
        plans.append((folder,sorted(files,key=lambda p:p.name.endswith('.json'))))
    for folder,files in plans:
        for p in files:p.unlink()
        folder.rmdir()
    return {'ok':True,'deleted':len(plans)}


class Handler(BaseHTTPRequestHandler):
    server_version = 'LumaFrame/1.0'
    def log_message(self,*args):
        pass

    def headers_for(self,status,mime,size):
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(size))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header('Cache-Control','no-store' if not self.path.startswith('/file/') else 'private, max-age=3600')

    def answer(self,data,status=200):
        body=json.dumps(data,ensure_ascii=False).encode()
        self.headers_for(status,'application/json; charset=utf-8',len(body))
        self.end_headers()
        self.wfile.write(body)

    def file(self,path):
        mime={'.css':'text/css','.js':'text/javascript','.html':'text/html','.svg':'image/svg+xml',
              '.jpg':'image/jpeg','.png':'image/png','.mp4':'video/mp4'}.get(path.suffix)
        if not path.is_file() or not mime:
            return self.send_error(404)
        size=path.stat().st_size
        start,end=0,size-1
        req=self.headers.get('Range')
        if req:
            m=re.fullmatch(r'bytes=(\d{1,14})-(\d{0,14})',req)
            if not m:
                return self.send_error(416)
            start=int(m[1])
            if m[2]:
                end=min(end,int(m[2]))
            if start>end:
                return self.send_error(416)
        remaining=end-start+1
        self.headers_for(206 if req else 200,mime,remaining)
        self.send_header('Accept-Ranges','bytes')
        if req:
            self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
        self.end_headers()
        with path.open('rb') as f:
            f.seek(start)
            while remaining:
                chunk=f.read(min(256*1024,remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining-=len(chunk)

    def do_GET(self):
        try:
            if self.headers.get('Host')!=HOST:
                return self.send_error(403)
            path=urlsplit(self.path).path
            if path=='/skills.json':
                docs = []
                for skill in sorted((WEB/'skills').glob('*/SKILL.md')):
                    if skill.resolve().is_relative_to(WEB.resolve()) and skill.stat().st_size <= 16384:
                        docs.append(skill.read_text(encoding='utf-8-sig', errors='replace'))
                return self.answer(docs)
            if path=='/api/state':
                return self.answer(info(check_gpu=urlsplit(self.path).query=='gpu=1'))
            if path in ('/','/studio.css','/studio.js','/mark.svg','/director.js','/director.css','/workbench.css','/assistant.js','/montage.js'):
                return self.file(WEB/('index.html' if path=='/' else path[1:]))
            preview=re.fullmatch(r'/mix-preview/([0-9a-f]{32}\.mp4)',path)
            if preview:return self.file(montage.BASE/'previews'/preview[1])
            clip=re.fullmatch(r'/mix-input/([0-9a-f]{32}\.mp4)',path)
            if clip:return self.file(montage.BASE/clip[1])
            m=re.fullmatch('/file/('+e.JOB_ID+r')(\.mp4|\.png|\.jpg|-input\.png)',path)
            if m and m[1] in JOBS:
                folder=e.OUTPUT if m[2] in ('.png','.mp4') else e.LIB
                return self.file(folder/(m[1]+m[2]))
            self.send_error(404)
        except (ConnectionError,TimeoutError):
            pass

    def do_POST(self):
        global STOPPING
        if (self.headers.get('Host')!=HOST or self.headers.get('Origin',URL)!=URL
                or self.headers.get('X-Studio-Key')!=TOKEN
                or self.headers.get_content_type()!=('application/octet-stream' if self.path=='/api/mix-import' else 'application/json')):
            return self.answer({'error':'连接已更新，请刷新页面。'},403)
        try:
            length=int(self.headers.get('Content-Length','0'))
            if self.path=='/api/mix-import':
                return self.answer(montage.ingest(self.rfile,length,self.headers.get('X-Format','')))
            if not 0<length<(16 if self.path in ('/api/new','/api/ltx-preview') else 6)*2**20:
                raise ValueError('数据大小异常。')
            data=json.loads(self.rfile.read(length))
            if not isinstance(data,dict):
                raise ValueError('请求格式错误。')
            if self.path in ('/api/chat-models','/api/chat'):
                if STOPPING:raise ValueError('服务正在退出。')
                return self.answer(director_chat.chat(data) if self.path=='/api/chat' else director_chat.models(data))
            if self.path in ('/api/mix-plan','/api/mix-preview'):
                with LOCK:
                    if STOPPING:raise ValueError('服务正在退出。')
                    if not montage.BUSY.acquire(False):raise ValueError('请等待上次选段或预览完成。')
                try:
                    result=montage.plan(data) if self.path=='/api/mix-plan' else montage.preview(data)
                finally:montage.BUSY.release()
                return self.answer(result)
            if self.path=='/api/gpu-reconnect':
                with LOCK:
                    if STOPPING:raise ValueError('工作室正在退出。')
                return self.answer(reconnect_gpu(data.get('video') is True))
            if self.path=='/api/subtitle':
                key=data.get('id')
                if not isinstance(key,str) or not re.fullmatch(e.JOB_ID,key):raise ValueError('作品编号无效。')
                with LOCK:
                    if STOPPING:raise ValueError('工作室正在退出。')
                    job=JOBS.get(key,{}).copy()
                    delivery.source(job)
                if job.get('mix_srt') and (e.LIB/(key+'-mix.srt')).is_file():
                    srt=(e.LIB/(key+'-mix.srt')).read_text(encoding='utf8')
                    marks=[dict(index=i+1,text=line[6:]) for i,block in enumerate(re.split(r'\n\s*\n',srt.strip()))
                           for line in block.splitlines() if line.startswith('【低置信度】')]
                    return self.answer(dict(srt=srt,low_confidence=marks,confidence_source='已保存字幕中的低置信度标记'))
                return self.answer(subtitle.transcribe(job))
            if self.path in ('/api/delivery-info','/api/delivery-mark'):
                key=data.get('id')
                if not isinstance(key,str) or not re.fullmatch(e.JOB_ID,key):raise ValueError('作品编号无效。')
                with LOCK:
                    if STOPPING:raise ValueError('工作室正在退出。')
                    job=JOBS.get(key,{}).copy()
                    delivery.source(job)
                if self.path=='/api/delivery-mark' and job.get('kind')=='mix' and data.get('contains_ai') is not True:
                    raise ValueError('请先确认混剪中含有 AI 生成内容。')
                return self.answer(delivery.facts(job) if self.path.endswith('info') else delivery.labelled(job))
            with LOCK:
                active=sum(j['status'] in BUSY for j in JOBS.values())
                if STOPPING:
                    raise ValueError('服务正在退出。')
                if self.path=='/api/compose-preview':
                    import local_direction
                    result=local_direction.prepare(data)
                elif self.path=='/api/ltx-assist':
                    result=ltx_director.inspect(data)
                elif self.path=='/api/ltx-preview':
                    result=ltx_director.build(data)[0]
                elif self.path=='/api/ltx-settings':
                    key=data.get('id')
                    path=ltx_path(key)
                    if not JOBS.get(key,{}).get('ltx') or not path.is_file():
                        raise ValueError('未找到原始参考图与增强配置。')
                    result=json.loads(path.read_text(encoding='utf8'))
                elif self.path=='/api/new':
                    if active>=6:
                        raise ValueError('队列已满，最多可同时安排 6 个任务。')
                    cloud.validate(data.get('provider','local'),data.get('accepted'))
                    if data.get('provider')=='autodl':
                        g=gpu_status.status()
                        z_image=data.get('mode')=='t2i' and not e.autodl_still(data)
                        if not (g.get('worker') and g.get('image_ready' if z_image else 'video_ready')):
                            raise ValueError('AutoDL 还未就绪，请在云显卡状态区检测并连接。')
                    try:
                        j=create_request(data)
                    except (ValueError,TypeError,KeyError) as ex:
                        if data.get('provider')=='grok':
                            mode=data.get('mode')
                            if mode not in ('t2i','i2v','t2v'):mode='unknown'
                            # Log only known validation categories, never uploaded content.
                            category=next((x for x in ('首帧','时长','描述','种子','图片','生成参数','空间') if x in str(ex)),'参数')
                            print(time.strftime('%Y-%m-%d %H:%M:%S'),'Grok',mode,'入队前校验失败',category)
                        raise
                    rate=data.get('gpu_rate')
                    if j['provider']=='autodl' and isinstance(rate,(int,float)) and 0<=rate<=1000:j['gpu_rate']=rate
                    record(j)
                    JOBS[j['id']]=j
                    PENDING.put(j['id'])
                    result={'id':j['id']}
                elif self.path=='/api/dismiss-error':
                    result=dismiss_error(data.get('id'))
                elif self.path=='/api/trash':
                    result=trash_job(data.get('id'))
                elif self.path=='/api/restore-trash':
                    result=restore_trash(data.get('id'))
                elif self.path=='/api/purge-recycle':
                    result=purge_recycle(data.get('ids'),data.get('confirmation'))
                elif self.path=='/api/mix-export':
                    if active>=6:raise ValueError('队列已满。')
                    j=montage.new_job(data)
                    record(j);JOBS[j['id']]=j;PENDING.put(j['id'])
                    result={'id':j['id']}
                elif self.path=='/api/stitch':
                    ids=data.get('ids');
                    if not isinstance(ids,list) or not 2<=len(ids)<=20 or len(set(ids))!=len(ids) or not all(isinstance(i,str) and re.fullmatch(e.JOB_ID,i) for i in ids):raise ValueError('请选择 2 到 20 条不同视频。')
                    clips=[JOBS.get(i) for i in ids]
                    if not all(j and j.get('status')=='done' and j.get('seconds') and (e.OUTPUT/j['file']).is_file() for j in clips):raise ValueError('视频不存在或尚未生成完成。')
                    if active>=6:raise ValueError('队列已满。')
                    first=clips[0];total=sum(j['seconds'] for j in clips)
                    if total>600:raise ValueError('单次拼接最多 10 分钟。')
                    ident=e.datetime.datetime.now().strftime('%Y%m%d-%H%M%S-')+secrets.token_hex(3)
                    j=dict(id=ident,kind='stitch',clips=ids,provider='local',mode='t2v',aspect=first['aspect'],level='normal',style='plain',seed=0,prompt='拼接 '+str(len(ids))+' 段视频',seconds=total,created=time.time(),status='queued',message='等待拼接',progress=0,model='智统视觉 · 视频拼接',width=first['target'][0],height=first['target'][1],target=first['target'],file=ident+'.mp4')
                    record(j);JOBS[ident]=j;PENDING.put(ident);result={'id':ident}
                elif self.path=='/api/recover':
                    j=JOBS.get(data.get('id'))
                    if not j or j.get('status')!='error' or j.get('provider') not in ('autodl','aliyun','grok') or not re.fullmatch(r'[\w-]{1,180}',j.get('remote_id','')):raise ValueError('没有可恢复的已提交云端任务。')
                    if active>=6:raise ValueError('队列已满。')
                    j.update(status='queued',progress=24,message='恢复原云端任务',resume_remote=True);record(j);PENDING.put(j['id']);result={'ok':True}
                elif self.path=='/api/cancel':
                    key=data.get('id')
                    j=JOBS.get(key)
                    if j and j['status']=='queued':
                        j.update(status='cancelled',message='已取消')
                        record(j)
                        (e.LIB/(key+'-input.png')).unlink(missing_ok=True)
                        ltx_path(key).unlink(missing_ok=True)
                    elif key in RUNNING:
                        j.update(status='stopping',message='正在取消')
                        RUNNING[key].stop.set()
                    result={'ok':True}
                elif self.path=='/api/cloud-config':
                    if active:
                        raise ValueError('请先完成或取消队列中的任务再修改云端配置。')
                    result=cloud.configure(data)
                elif self.path=='/api/gpu-refresh':
                    gpu_status.refresh()
                    result={'ok':True}
                elif self.path=='/api/cloud-inventory':
                    result=cloud.inventory()
                elif self.path=='/api/delivery-folder':
                    folder=e.ROOT/'deliveries'
                    folder.mkdir(exist_ok=True)
                    os.startfile(str(folder))
                    result={'ok':True}
                elif self.path=='/api/folder':
                    os.startfile(str(e.OUTPUT))
                    result={'ok':True}
                elif self.path=='/api/exit':
                    if montage.BUSY.locked() or director_chat.BUSY.locked() or montage.IMPORT.locked():
                        raise ValueError('请先等待对话、导入或混剪完成。')
                    if subtitle.BUSY.locked():raise ValueError('请等待字幕识别完成。')
                    if delivery.BUSY.locked():raise ValueError('请等待标识副本导出完成。')
                    if active:
                        raise ValueError('还有任务未完成，请先取消任务或等生成结束。')
                    STOPPING=True
                    threading.Thread(target=self.server.shutdown,daemon=True).start()
                    result={'ok':True}
                else:
                    return self.send_error(404)
            self.answer(result)
        except (ValueError,TypeError,KeyError) as ex:
            self.answer({'error':str(ex)},400)
        except RuntimeError as ex:
            self.answer({'error':str(ex)},400)
        except OSError:
            traceback.print_exc()
            self.answer({'error':'文件保存失败，请检查 D 盘空间。'},500)

class Server(ThreadingHTTPServer):
    allow_reuse_address=False
    def get_request(self):
        sock,addr=super().get_request()
        sock.settimeout(20)
        return sock,addr

def main():
    access.init()
    show='--quiet' not in sys.argv
    try:
        http=Server(ADDRESS,Handler)
    except OSError:
        from urllib.request import ProxyHandler, build_opener
        with build_opener(ProxyHandler({})).open(URL+'/api/state',timeout=5) as response:
            if json.load(response).get('app')!='LumaFrame':
                raise RuntimeError('端口 8796 正在被其他程序使用。')
        if show:
            webbrowser.open(URL)
        return
    with http:
        restore()
        threading.Thread(target=worker,daemon=True).start()
        if show:
            threading.Timer(.35,webbrowser.open,args=(URL,)).start()
        http.serve_forever(.25)

if __name__=='__main__':
    with (e.LOG/'studio.log').open('a',encoding='utf8',buffering=1) as out:
        sys.stderr=sys.stdout=out
        try:
            main()
        except Exception:
            traceback.print_exc()
            if '--quiet' not in sys.argv:
                ctypes.windll.user32.MessageBoxW(0,'启动失败，请查看 D:\\codex\\LumaFrame\\logs\\studio.log','映帧',16)
