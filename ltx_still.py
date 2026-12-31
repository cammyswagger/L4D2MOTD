"""Single-frame LTX-2.5 using the existing private AutoDL ComfyUI service."""
import base64
import json
import re
import struct
import subprocess
import time
import uuid

import engine as e
import gpu_status
from setup import ltx25_bridge as bridge


def graph(job, rid):
    w, h = job['width'], job['height']
    text = job.get('render_text', job['prompt'])
    style = e.STYLES[job['style']]
    # The bridge computes length as seconds * 24 + 1. Keep the joint latent
    # expected by the AV transformer, but skip audio decoding and video export.
    g = bridge.graph((text + '\n' + style).strip(), 0, w, h, job['seed'])
    for key in ('create', 'decodea', 'save'):
        del g[key]
    g['crop_still'] = dict(class_type='ImageCrop', inputs=dict(
        image=['decodev', 0], width=w, height=h, x=(-w % 64)//2, y=(-h % 64)//2))
    g['save'] = dict(class_type='SaveImage', inputs=dict(
        images=['crop_still', 0], filename_prefix='ltx/still_' + rid))
    return g


# Use the same pinned SSH connection as the monitor. No listening port or
# persistent helper on the instance. Only encoded JSON enters the fixed script.
_RPC = r"""
import base64, json, urllib.request, urllib.error, urllib.parse
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def call(path, body=None, binary=False):
    req=urllib.request.Request('http://127.0.0.1:8188/api/'+path,
        data=None if body is None else json.dumps(body).encode(),
        headers={'Content-Type':'application/json'})
    with opener.open(req, timeout=25) as response:
        data=response.read(24*1024*1024+1)
        if len(data)>24*1024*1024:raise ValueError('oversized result')
        if binary:return base64.b64encode(data).decode('ascii')
        return json.loads(data) if data.strip() else {}
def run(action, rid, graph):
    if action=='submit':
        try:
            out=call('prompt',dict(prompt_id=rid,prompt=graph,client_id=rid))
            return dict(id=out['prompt_id'])
        except urllib.error.HTTPError as err:
            if err.code==400:return dict(error='rejected')
            raise
    if action=='cancel':
        call('queue',{'delete':[rid]})
        call('interrupt',{'prompt_id':rid})
        return dict(cancelled=True)
    hist=call('history/'+rid).get(rid)
    if not hist:
        queue=call('queue')
        for key in ('queue_running','queue_pending'):
            if any(row[1]==rid for row in queue.get(key,[])):return dict(state=key)
        return dict(state='missing')
    status=hist.get('status',{})
    if status.get('status_str')=='error':return dict(error='inference')
    images=hist.get('outputs',{}).get('save',{}).get('images',[])
    if len(images)!=1:return dict(error='output')
    item=images[0]
    name=item.get('filename','')
    if (item.get('type')!='output' or item.get('subfolder')!='ltx'
            or not name.startswith('still_'+rid+'_') or not name.endswith('.png')
            or '/' in name or '\\' in name):
        return dict(error='output')
    query=urllib.parse.urlencode(dict(filename=name,subfolder='ltx',type='output'))
    return dict(png=call('view?'+query,binary=True))
print(json.dumps(run(*json.loads(base64.b64decode('PAYLOAD')))))
"""


class ConnectionLost(RuntimeError):
    pass


def rpc(action, rid, workflow=None):
    if not re.fullmatch(r'[a-f0-9-]{32,36}', rid):
        raise RuntimeError('LTX 图片任务编号无效。')
    payload = base64.b64encode(json.dumps([action, rid, workflow]).encode()).decode()
    script = "/root/miniconda3/bin/python - <<'PY'\n" + _RPC.replace('PAYLOAD', payload) + "\nPY\n"
    try:
        result = json.loads(gpu_status.shell(script, timeout=90))
    except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired):
        raise ConnectionLost('LTX 单帧连接中断，请恢复原任务，避免重复生成。') from None
    if result.get('error'):
        raise RuntimeError({'rejected':'云端未接受 LTX 单帧流程，请检查节点与版本。',
                            'inference':'LTX 单帧推理失败，请查看云端 ComfyUI 日志。'
                            }.get(result['error'], 'LTX 未返回预期的单张 PNG。'))
    return result


def fetch(task):
    j = task.job
    if j.get('resume_remote'):
        rid = j['remote_id']
    else:
        rid = str(uuid.uuid4())
        workflow = graph(j, rid)
        if task.stop.is_set():
            raise e.Cancelled
        try:
            rid = rpc('submit', rid, workflow)['id']
        except ConnectionLost:
            task.track(rid)
            raise
        task.track(rid)
    deadline = time.monotonic() + 1800
    missing = 0
    while time.monotonic() < deadline:
        if task.stop.wait(3):
            try:
                rpc('cancel', rid)
            except RuntimeError:
                raise RuntimeError('取消尚未确认，请检查云端图片任务。') from None
            raise e.Cancelled
        row = rpc('status', rid)
        if 'png' in row:
            data = base64.b64decode(row['png'], validate=True)
            if (data[:16] != b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR' or len(data) < 33
                    or struct.unpack('>II', data[16:24]) != (j['width'], j['height'])):
                raise RuntimeError('LTX 输出图片格式或尺寸异常。')
            # ComfyUI can embed workflow and prompt text. Export only pixels.
            clean = task.folder/'still.png'
            (task.folder/'raw.png').write_bytes(data)
            task.call([e.FF,'-nostdin','-v','error','-y','-f','png_pipe','-i','raw.png',
                       '-map_metadata','-1','-frames:v','1','-c:v','png','still.png'])
            return clean.read_bytes()
        missing = missing + 1 if row.get('state') == 'missing' else 0
        if missing >= 3:
            raise RuntimeError('云端队列与历史中未找到此单帧任务，未自动重提。')
        running = row.get('state') == 'queue_running'
        task.update(message='LTX-2.5 单帧生成中' if running else 'LTX-2.5 单帧排队中',
                    progress=55 if running else 28)
    raise RuntimeError('LTX 单帧等待超时，请恢复原任务。')
