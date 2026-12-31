"""AutoDL worker. Bind to localhost, access only via SSH forwarded port."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit
import json, os, secrets, re, threading, time, shutil
from pathlib import Path
from handler import handler
import ltx25_bridge
TOKEN=os.environ.get('LUMAFRAME_WORKER_KEY','')
JOBS={}
STOPS={}
LOCK=threading.RLock()
MAX_JOBS=8
RESULTS=Path(__file__).resolve().parent/'results'
TTL=3600
def process(key,data):
    try:
        out=handler({'input':data},STOPS[key],result_id=key)
        result={'status':'CANCELLED'} if out.get('cancelled') else {'status':'COMPLETED','output':out} if 'base64' in out or 'file' in out else {'status':'FAILED','error':out.get('error','GPU failed')}
    except Exception:result={'status':'FAILED','error':'worker failed'}
    with LOCK:JOBS[key].update(result,finished=time.monotonic())
class Server(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def respond(self,status,data):
        body=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status);self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def authorized(self):
        return self.client_address[0]=='127.0.0.1' and secrets.compare_digest(self.headers.get('Authorization',''),'Bearer '+TOKEN)
    def do_GET(self):
        if not self.authorized():return self.respond(403,{'error':'unauthorized'})
        path=urlsplit(self.path).path
        if path=='/health':return self.respond(200,{'worker':'LumaFrame-AutoDL','ready':True,'cancel':True,'video_ready':ltx25_bridge.ready(),'video_model':'LTX-2.5','ltx_rules':2})
        f=re.fullmatch(r'/result/([a-f0-9]{32})',path)
        if f:
            with LOCK:
                row=JOBS.get(f[1],{}); output=row.get('output',{})
                valid=row.get('status')=='COMPLETED' and output.get('file')==f[1]
            target=RESULTS/f[1]
            if not valid or not target.is_file():return self.respond(404,{'error':'result not found'})
            self.send_response(200);self.send_header('Content-Type',output['media_type']);self.send_header('Content-Length',str(target.stat().st_size));self.end_headers()
            with target.open('rb') as src:shutil.copyfileobj(src,self.wfile,1024*1024)
            return
        m=re.fullmatch(r'/status/([a-f0-9]{32})',path)
        with LOCK:
            row=JOBS.get(m[1]) if m else None
            data=dict(row) if row else None
        return self.respond(200,data) if data else self.respond(404,{'error':'not found'})
    def do_POST(self):
        if not self.authorized():return self.respond(403,{'error':'unauthorized'})
        m=re.fullmatch(r'/cancel/([a-f0-9]{32})',self.path)
        if m:
            with LOCK:
                row=JOBS.get(m[1])
                if row is None:return self.respond(404,{'error':'not found'})
                if row['status']=='IN_PROGRESS':STOPS[m[1]].set()
                return self.respond(200,{'status':row['status']})
        if self.path!='/run':return self.respond(404,{'error':'not found'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=16*1024**2:raise ValueError()
            data=json.loads(self.rfile.read(n))['input']
            if not isinstance(data,dict):raise ValueError()
        except (ValueError,KeyError,TypeError):return self.respond(400,{'error':'invalid input'})
        with LOCK:
            now=time.monotonic()
            for k,v in list(JOBS.items()):
                if v.get('finished') and now-v['finished']>TTL:JOBS.pop(k,None);STOPS.pop(k,None);(RESULTS/k).unlink(missing_ok=True)
            if any(v.get('status')=='IN_PROGRESS' for v in JOBS.values()):return self.respond(409,{'error':'GPU is busy'})
            if len(JOBS)>=MAX_JOBS:
                candidates=[k for k,v in JOBS.items() if v.get('finished')]
                if not candidates:return self.respond(429,{'error':'queue full'})
                JOBS.pop(candidates[0],None);STOPS.pop(candidates[0],None);(RESULTS/candidates[0]).unlink(missing_ok=True)
            key=secrets.token_hex(16);JOBS[key]={'status':'IN_PROGRESS'};STOPS[key]=threading.Event()
            threading.Thread(target=process,args=(key,data),daemon=True).start()
        return self.respond(200,{'id':key})
def main():
    if len(TOKEN)<24:raise RuntimeError('Set a strong LUMAFRAME_WORKER_KEY')
    ThreadingHTTPServer(('127.0.0.1',8797),Server).serve_forever()
if __name__=='__main__':main()
