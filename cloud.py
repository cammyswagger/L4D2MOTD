"""Explicit, per-job cloud providers. No provision/start/delete operations."""
import base64
import json
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit
import engine as e
import access

MODELS={
 'z-image-turbo':('t2i',),
 'fastwan2.2-ti2v-5b':('t2v','i2v'),
 'wan2.1-t2v-1.3b':('t2v',),
}
GROK_BASE='https://api.grok.com/v1/'
GROK_MEDIA={'vidgen.x.ai','imgen.x.ai','vidgen.grok.com','imgen.grok.com'}

def model_id(mode,level,provider):
    if provider=='grok':
        return 'grok-imagine-image-2.0' if mode=='t2i' else 'grok-imagine-video-1.5'
    if mode=='t2i':
        return 'z-image-turbo'
    return 'wan2.1-t2v-1.3b' if mode=='t2v' and level=='draft' else 'fastwan2.2-ti2v-5b'

def status(cfg):
    return dict(openai=bool(cfg.get('openai')),deepseek=bool(cfg.get('deepseek')),grok=bool(cfg.get('grok')),aliyun=bool(cfg.get('workspace') and cfg.get('ali')),
                runpod=bool(cfg.get('endpoint') and cfg.get('runpod')),
                deepinfra=bool(cfg.get('deepinfra')),autodl=bool(cfg.get('autodl')),
                billing=bool(cfg.get('billing')))

def public_config(cfg):
    flags=status(cfg)
    return {key:flags[key] for key in ('grok','autodl','openai','deepseek','billing')}

def configure(body):
    if any(key in body for key in ('ali','workspace','fal')):
        raise ValueError('旧版配置页已停用，请刷新工作台后再保存。')
    with access.LOCK:
        cfg=access.settings()
        for key in ('grok','autodl','openai','deepseek'):
            value=body.get(key,'')
            if not isinstance(value,str):raise ValueError('密钥格式不正确。')
            value=value.strip()
            if not value:continue
            if not re.fullmatch(r'[!-~]{12,512}',value):
                raise ValueError('请检查 API Key，不能有空格或换行。')
            cfg[key]=value
        for channel in ('openai','deepseek','grok'):
            if body.get('forget')==channel:cfg[channel]=''
        cfg['billing']=body.get('billing') is True
        if body.get('clear') is True:
            cfg.update(grok='',autodl='',openai='',deepseek='',billing=False)
        access.store(cfg)
        return public_config(cfg)

def validate(provider,accepted):
    if provider=='local':
        return
    cfg=access.settings()
    flags=status(cfg)
    if provider not in ('grok','autodl'):
        raise ValueError('该渠道已停用，请选择本地、Grok 或 AutoDL。')
    if not flags[provider]:
        raise ValueError('请在「接口与云端」填写所选渠道的密钥。')
    if not flags['billing'] or accepted is not True:
        raise ValueError('云端计费关闭，或本次请求未确认上传与计费。')

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def grok_error(ex,url):
    # A provider error body can echo prompts, images or credentials. Return only
    # known failure categories and parameter names, never the raw response.
    route=url[len(GROK_BASE):]
    stage={'images/generations':'提交图片','videos/generations':'提交视频','models':'读取模型',
           'chat/completions':'对话'}.get(route,'查询任务')
    try:detail=ex.read(8192).decode('utf8','replace').lower()
    except OSError:detail=''
    reason={400:'请求参数未通过校验',401:'请核对 API Key',402:'请核对账户余额',
            403:'请检查模型权限',404:'请检查模型或任务是否可用',413:'请求过大，请减小首帧',
            422:'请求格式不符合模型要求',429:'请求受限，请查看额度和并发限制'}.get(ex.code,'请先核对云端记录，避免重复计费')
    if any(word in detail for word in ('insufficient credits','no credits','spending limit','insufficient balance','out of credits')):
        reason='请核对 Grok API 余额和支出上限'
    elif any(word in detail for word in ('content policy','safety policy','moderation','content_filter')):
        reason='未通过服务商内容审核'
    elif ex.code in (400,422):
        fields=[key for key in ('deferred','response_format','quality','resolution','aspect_ratio','duration','image.url','max_tokens','model','prompt') if key in detail]
        if fields:reason+='，请检查 '+', '.join(fields[:4])
    return RuntimeError(f'Grok {stage} HTTP {ex.code}，{reason}。')

def request(url,token='',body=None,extra=None,media=False,timeout=35):
    # No user-provided URLs and no API credentials on result downloads.
    headers={'User-Agent':'LumaFrame/2'}
    if media:
        urlparts=urlsplit(url)
        if (urlparts.scheme!='https' or urlparts.username or urlparts.password or urlparts.port not in (None,443)
             or not ((urlparts.hostname or '').endswith(('.aliyuncs.com','.deepinfra.com')) or urlparts.hostname in GROK_MEDIA) or token or extra):
            raise RuntimeError('云端结果域名不受支持，未下载。')
    elif token:
        headers['Authorization']='Bearer '+token
    raw=None
    if body is not None:
        headers['Content-Type']='application/json'
        raw=json.dumps(body,ensure_ascii=False).encode()
    headers.update(extra or {})
    try:
        req=urllib.request.Request(url,data=raw,headers=headers)
        opener=urllib.request.build_opener(NoRedirect,urllib.request.ProxyHandler({})) if urlsplit(url).hostname=='127.0.0.1' else urllib.request.build_opener(NoRedirect)
        with opener.open(req,timeout=timeout) as res:
            cap=(100 if media else 18)*1024**2
            data=res.read(cap+1)
            if len(data)>cap:
                raise RuntimeError('云端结果过大，请缩短时长。')
            return data if media else json.loads(data)
    except urllib.error.HTTPError as ex:
        if url.startswith(GROK_BASE):
            raise grok_error(ex,url) from None
        if media and urlsplit(url).hostname in GROK_MEDIA:
            raise RuntimeError(f'Grok 成品下载 HTTP {ex.code}，请先恢复原任务，不要重复生成。') from None
        raise RuntimeError(f'云端返回 HTTP {ex.code}，请核对账号权限、区域和端点。') from None
    except (OSError,ValueError):
        raise RuntimeError('云端连接或响应异常。若已提交，请先查云端记录，避免重复计费。') from None

def inventory():
    token=access.settings().get('runpod')
    if not token:
        raise ValueError('请先保存 RunPod API Key。')
    base='https://api.runpod.io/v2/'
    gpus=request(base+'catalog/gpus?include=AVAILABILITY',token)['gpus']
    out={'gpus':[dict(id=g['id'],memory=g.get('memory'),price=(g.get('price') or {}).get('secure'),
                      availability=g.get('availability')) for g in gpus if (g.get('memory') or 0)>=24]}
    for path,arr in [('pods','pods'),('serverless','endpoints')]:
        try:
            rows=request(base+path,token)[arr]
            out[arr]=[{k:item.get(k) for k in ('name','id','status','type')} for item in rows]
        except RuntimeError:
            out[arr]=None
    return out

def pod_plan(data):
    gpu=str(data.get('gpu','NVIDIA GeForce RTX 4090'))
    if not re.fullmatch('[A-Za-z0-9 .()_+-]{1,100}',gpu):
        raise ValueError('GPU ID 无效。')
    return dict(preview_only=True,method='POST',url='https://api.runpod.io/v2/pods',
                body=dict(name='lumaframe-preview',image='runpod/pytorch:2.1.0-py3.10-cuda11.8.0-devel-ubuntu22.04',
                          gpu={'id':gpu,'count':1},disk=50,mounts={'persistent':dict(size=30,path='/workspace')}))

def source(j):
    return 'data:image/png;base64,'+base64.b64encode((e.LIB/(j['id']+'-input.png')).read_bytes()).decode()

def grok_body(j):
    mode=j['mode']
    body=dict(model=model_id(mode,j['level'],'grok'),resolution=j['resolution'],
              prompt=(j['prompt']+'\n'+e.STYLES[j['style']]).strip())
    if mode=='i2v':
        body['image']={'url':source(j)}
    else:
        body['aspect_ratio']={'wide':'16:9','tall':'9:16','square':'1:1'}[j['aspect']]
    if mode=='t2i':
        # Deferred image requests only support URL output. Keep the request ID
        # so an interrupted download can resume without another generation.
        body.update(n=1,quality=j['quality'],response_format='url',deferred=True)
    else:
        body['duration']=j['seconds']
    return body

def grok_media(row):
    if row.get('respect_moderation') is False or row.get('moderated') is True:
        raise RuntimeError('Grok 未返回可下载的作品。')
    if row.get('b64_json'):
        return base64.b64decode(row['b64_json'],validate=True)
    url=row.get('url')
    if not isinstance(url,str) or urlsplit(url).hostname not in GROK_MEDIA:
        raise RuntimeError('Grok 未提供受支持的媒体地址，请查看原任务。')
    return request(url,media=True,timeout=180)

def grok_metadata(path,video):
    # The API selects final pixel dimensions from resolution and aspect ratio.
    if not video:
        with path.open('rb') as f:header=f.read(24)
        w,h=int.from_bytes(header[16:20],'big'),int.from_bytes(header[20:24],'big')
        return dict(width=w,height=h,target=[w,h])
    data=subprocess.run([e.FF,'-nostdin','-hide_banner','-protocol_whitelist','file,pipe',
        '-f','mov','-i',str(path),'-map','0:v:0','-frames:v','0','-an','-f','null','-'],
        capture_output=True,timeout=30,creationflags=e.FLAGS).stderr.split(b'Stream mapping:')[0]
    match=re.search(rb'Stream #0:\d+[^\r\n]*?: Video:[^\r\n]*?\b(\d{2,5})x(\d{2,5})\b([^\r\n]*)',data)
    if not match:raise RuntimeError('无法读取 Grok 视频尺寸，请恢复原任务。')
    w,h=map(int,match.groups()[:2])
    info=dict(width=w,height=h,target=[w,h],has_audio=bool(re.search(rb'Stream #0:\d+[^\r\n]*: Audio:',data)))
    fps=re.search(rb'([\d.]+) fps',match[3])
    if fps:info['native_fps']=float(fps[1])
    return info

def inline_or_download(value,video=False):
    if not isinstance(value,str):raise RuntimeError('云端未返回媒体。')
    if value.startswith('data:'):
        prefix,data=value.split(',',1)
        valid=('data:video/mp4;base64',) if video else ('data:image/png;base64','data:image/jpeg;base64')
        if prefix not in valid or len(data)>24*1024**2:raise RuntimeError('云端媒体格式或大小异常。')
        return base64.b64decode(data,validate=True)
    return request(value,media=True,timeout=120)

class Remote(e.Inference):
    def grok(self,token):
        j=self.job
        image=j['mode']=='t2i'
        root=GROK_BASE+('images/' if image else 'videos/')
        if j.get('resume_remote'):
            rid=j['remote_id']
        else:
            res=request(root+'generations',token,grok_body(j),timeout=180)
            if image and res.get('data'):
                return grok_media(res['data'][0])
            if not image and res.get('video'):
                return grok_media(res['video'])
            rid=res['request_id']
            self.track(rid)
        if not isinstance(rid,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,180}',rid):
            raise RuntimeError('Grok 任务编号无效。')
        deadline=time.monotonic()+1800
        while time.monotonic()<deadline:
            if self.stop.wait(4):
                raise RuntimeError('本机已停止等待，Grok 可能仍在生成和计费。可恢复原任务查看。')
            res=request(root+rid,token,timeout=45)
            status=str(res.get('status','')).lower()
            if status=='done':
                self.update(message='正在接收 Grok 作品',progress=84)
                return grok_media(res['data'][0] if image else res['video'])
            if status not in ('pending','processing','queued','in_progress','running'):
                if status in ('failed','expired','cancelled'):self.update(remote_failed=True)
                kind='图片' if image else '视频'
                why={'failed':'生成失败','expired':'任务已过期','cancelled':'任务已取消'}.get(status,'返回未知任务状态')
                raise RuntimeError(f'Grok {kind}{why}，请先在控制台核对原任务。')
            self.update(message='Grok 图片生成中' if image else 'Grok 视频生成中',progress=48)
        raise RuntimeError('Grok 查询超时，请恢复原任务，不要重复生成。')

    def poll(self,url,token,ali):
        deadline=time.monotonic()+(2400 if self.job.get('provider')=='autodl' and self.job.get('mode')!='t2i' else 1800)
        while time.monotonic()<deadline:
            if self.stop.wait(7):
                raise e.Cancelled
            data=request(url,token)
            item=data['output'] if ali else data
            state=item['task_status' if ali else 'status']
            if state in ('SUCCEEDED','COMPLETED'):
                return item
            if state not in ('PENDING','RUNNING','IN_QUEUE','IN_PROGRESS','THROTTLED'):
                raise RuntimeError(('AutoDL: '+str(item.get('error',''))[:160]) if self.job.get('provider')=='autodl' and item.get('error') else '云端任务未完成，请凭任务 ID 查看平台记录。')
            active=state in ('RUNNING','IN_PROGRESS')
            self.update(message='云端生成中' if active else '云端排队中',progress=55 if active else 28)
        raise RuntimeError('查询超时。任务可能仍在计费，请先查云端记录。')

    def fetch(self,cfg):
        j=self.job
        if j['provider']=='grok':return self.grok(cfg['grok'])
        if j['provider']=='deepinfra':
            prompt=(j['prompt']+'\n'+e.STYLES[j['style']]).strip()
            params=dict(prompt=prompt,seconds=5,resolution='480p' if j['level']=='draft' else '720p',
                        orientation='portrait' if j['aspect']=='tall' else 'landscape')
            res=request('https://api.deepinfra.com/v1/inference/FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers',cfg['deepinfra'],params,timeout=300)
            rid=res.get('request_id')
            if rid:self.track(rid)
            if res.get('seed') is not None:
                try:self.update(seed=int(res['seed']))
                except (ValueError,TypeError):pass
            return inline_or_download(res['video_url'],video=True)
        if j['provider']=='autodl':
            if e.autodl_still(j):
                import ltx_still
                return ltx_still.fetch(self)
            root='http://127.0.0.1:8797'
            token=cfg['autodl']
            inp={key:j[key] for key in ('mode','aspect','level','seconds','prompt','seed','style')}
            if j['mode']=='t2i' or j.get('ltx'):inp['prompt']=j.get('render_text',j['prompt'])
            if j['mode']=='i2v':inp['source']=source(j)
            if j.get('resume_remote'):rid=j['remote_id']
            else:
                if j.get('ltx'):
                    if request(root+'/health',token,timeout=8).get('ltx_rules')!=j['ltx']['version']:
                        raise RuntimeError('AutoDL 端尚未加载对应版本的 LTX 提示词规则，已停止提交。')
                    inp['ltx']=json.loads((e.LIB/(j['id']+'-ltx.json')).read_text(encoding='utf8'))
                res=request(root+'/run',token,{'input':inp},timeout=90);rid=res['id'];self.track(rid)
            try:result=self.poll(root+'/status/'+rid,token,False)
            except e.Cancelled:
                try:
                    request(root+'/cancel/'+rid,token,{},timeout=8)
                    for _ in range(20):
                        state=request(root+'/status/'+rid,token,timeout=5).get('status')
                        if state=='CANCELLED':raise e.Cancelled
                        if state in ('COMPLETED','FAILED'):break
                        time.sleep(1)
                except e.Cancelled:raise
                except RuntimeError:pass
                raise RuntimeError('云端取消未确认；请核对 AutoDL 任务状态。') from None
            output=result['output']
            if not isinstance(output,dict):raise RuntimeError('AutoDL Worker 返回格式错误。')
            if output.get('file')==rid and re.fullmatch(r'[a-f0-9]{32}',rid):
                self.update(message='正在下载云端作品',progress=84)
                req=urllib.request.Request(root+'/result/'+rid,headers={'Authorization':'Bearer '+token})
                opener=urllib.request.build_opener(NoRedirect,urllib.request.ProxyHandler({}))
                try:
                    with opener.open(req,timeout=180) as res:
                        size=int(output.get('size',0));cap=100*1024**2
                        if not 0<size<=cap:raise RuntimeError('云端成品大小异常。')
                        received=res.read(size+1)
                        if len(received)!=size:raise RuntimeError('作品传输不完整。')
                        return received
                except (OSError,ValueError):raise RuntimeError('云端成品下载失败，请恢复原任务，不要重复生成。') from None
            if 'base64' not in output:raise RuntimeError('AutoDL Worker 返回格式错误。')
            return base64.b64decode(output['base64'],validate=True)
        if j['provider']=='aliyun':
            base='https://'+cfg['workspace']+'.cn-beijing.maas.aliyuncs.com/api/v1/'
            token=cfg['ali']
            if not j.get('resume_remote') or j['mode']=='t2i':
                raise RuntimeError('此旧渠道只允许恢复已提交的视频任务。')
            rid=j['remote_id']
            url=self.poll(base+'tasks/'+rid,token,True)['video_url']
            return request(url,media=True,timeout=120)
        token=cfg['runpod']
        root='https://api.runpod.ai/v2/'+cfg['endpoint']
        inp={key:j[key] for key in ('mode','aspect','level','seconds','prompt','seed','style')}
        if j['mode']=='i2v':
            inp['source']=source(j)
        res=request(root+'/run',token,{'input':inp})
        rid=res['id']
        self.track(rid)
        try:
            result=self.poll(root+'/status/'+rid,token,False)
        except e.Cancelled:
            try:
                request(root+'/cancel/'+rid,token,{},timeout=12)
            except RuntimeError:
                raise RuntimeError('本机已停止等待，云端取消未确认；请在服务商控制台核对任务 '+rid) from None
            raise
        output=result['output']
        if not isinstance(output,dict) or 'base64' not in output:
            raise RuntimeError('RunPod 返回格式不匹配，请使用映帧 Worker。')
        return base64.b64decode(output['base64'],validate=True)

    def track(self,rid):
        if not isinstance(rid,str) or not re.fullmatch(r'[\w-]{1,180}',rid):
            raise RuntimeError('云端任务编号异常。')
        self.update(remote_id=rid,progress=24,message='云端已接收')

    def run(self):
        self.folder.mkdir(exist_ok=bool(self.job.get('resume_remote')))
        try:
            if self.stop.is_set():
                raise e.Cancelled
            cfg=access.settings()
            if not status(cfg).get(self.job['provider']) or (not cfg.get('billing') and not self.job.get('resume_remote')):
                raise RuntimeError('云端接口未配置或已关闭计费，未提交。')
            self.update(message='恢复原云端任务' if self.job.get('resume_remote') else '正在提交至云端',progress=24 if self.job.get('resume_remote') else 8)
            media=self.fetch(cfg)
            video=self.job['mode']!='t2i'
            if (video and media[4:8]!=b'ftyp') or (not video and not (media.startswith(b'\x89PNG\r\n\x1a\n') or media.startswith(b'\xff\xd8\xff'))):
                raise RuntimeError('返回的媒体格式不正确。')
            target=self.folder/('result.mp4' if video else 'result.png')
            if not video and media.startswith(b'\xff\xd8\xff'):
                jpg=self.folder/'remote.jpg'
                jpg.write_bytes(media)
                self.call([e.FF,'-y','-v','error','-protocol_whitelist','file,pipe','-f','image2','-i',str(jpg),'-frames:v','1',str(target)])
            else:
                target.write_bytes(media)
            self.update(message='检查云端作品',progress=93)
            self.call([e.FF,'-y','-v','error','-protocol_whitelist','file,pipe','-f','mov' if video else 'png_pipe',
                '-i',str(target),'-vf','scale=480:-2','-frames:v','1','-q:v','2','thumb.jpg'])
            if self.job['provider']=='grok':self.update(**grok_metadata(target,video))
            (self.folder/'thumb.jpg').replace(e.LIB/(self.ident+'.jpg'))
            target.replace(e.OUTPUT/self.job['file'])
        except (KeyError,TypeError,IndexError,ValueError):
            raise RuntimeError('云端响应与预期不符，请先在服务商控制台核对任务。') from None
        finally:
            shutil.rmtree(self.folder,ignore_errors=True)
