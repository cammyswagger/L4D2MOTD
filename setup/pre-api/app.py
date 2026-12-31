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
import sys
import threading
import time
import traceback
import webbrowser

import engine as e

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
            if j['status']=='cancelled':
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
                    if j['status']!='stopping':
                        j.update(kw)
            task=e.Inference(j,update)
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
            try:
                record(j)
                if j['status']=='cancelled':
                    (e.LIB/(key+'-input.png')).unlink(missing_ok=True)
            except OSError:
                traceback.print_exc()

def info():
    with LOCK:
        jobs=[j.copy() for j in reversed(list(JOBS.values())) if j['status']!='cancelled']
    ready=lambda files:all((e.MODELS/f).is_file() for f in files)
    return dict(app='LumaFrame',key=TOKEN,version='1.0',memory=e.free_memory(),sizes=e.SIZES,
                image=ready(e.IMAGE_FILES),video=ready(e.VIDEO_FILES),jobs=jobs,now=time.time())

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
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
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
            if path=='/api/state':
                return self.answer(info())
            if path in ('/','/studio.css','/studio.js','/mark.svg'):
                return self.file(WEB/('index.html' if path=='/' else path[1:]))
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
                or self.headers.get_content_type()!='application/json'):
            return self.answer({'error':'连接已更新，请刷新页面。'},403)
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<6*2**20:
                raise ValueError('数据大小异常。')
            data=json.loads(self.rfile.read(length))
            if not isinstance(data,dict):
                raise ValueError('请求格式错误。')
            with LOCK:
                active=sum(j['status'] in BUSY for j in JOBS.values())
                if STOPPING:
                    raise ValueError('服务正在退出。')
                if self.path=='/api/new':
                    if active>=6:
                        raise ValueError('队列已满，最多可同时安排 6 个任务。')
                    j=e.create_job(data)
                    record(j)
                    JOBS[j['id']]=j
                    PENDING.put(j['id'])
                    result={'id':j['id']}
                elif self.path=='/api/cancel':
                    key=data.get('id')
                    j=JOBS.get(key)
                    if j and j['status']=='queued':
                        j.update(status='cancelled',message='已取消')
                        record(j)
                        (e.LIB/(key+'-input.png')).unlink(missing_ok=True)
                    elif key in RUNNING:
                        j.update(status='stopping',message='正在取消')
                        RUNNING[key].stop.set()
                    result={'ok':True}
                elif self.path=='/api/folder':
                    os.startfile(str(e.OUTPUT))
                    result={'ok':True}
                elif self.path=='/api/exit':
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
