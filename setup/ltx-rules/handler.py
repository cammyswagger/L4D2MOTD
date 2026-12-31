"""RunPod Serverless handler for the LumaFrame job contract (no auto-provisioning)."""
import base64
import threading
from pathlib import Path
import engine as e
import ltx25_bridge

LOCK = threading.Lock()
MAX_RESULT = 7 * 1024 * 1024

def handler(event,stop=None,result_id=None):
    data = event.get('input')
    if not isinstance(data, dict):
        return {'error': 'invalid input'}
    allowed = ('mode','aspect','level','seconds','prompt','seed','style','source','ltx')
    clean = {k:data[k] for k in allowed if k in data}
    clean['provider']='autodl' if result_id is not None else 'local'
    # Avoid concurrent jobs sharing the same GPU.
    with LOCK:
        job=None
        try:
            if result_id is not None and clean.get('mode') in ('t2v','i2v'):
                return ltx25_bridge.run(clean,stop,result_id)
            job=e.create_job(clean)
            task=e.Inference(job,lambda **kw:None)
            if stop is not None:task.stop=stop
            task.run()
            output=e.OUTPUT/job['file']
            if result_id is not None:
                import re
                if not re.fullmatch(r'[a-f0-9]{32}',result_id): raise ValueError('invalid result id')
                if output.stat().st_size>100*1024*1024: return {'error':'Result exceeds 100 MiB'}
                result_dir=e.ROOT/'results'; result_dir.mkdir(mode=0o700,exist_ok=True)
                size=output.stat().st_size
                output.replace(result_dir/result_id)
                return {'file':result_id,'size':size,'media_type':'image/png' if job['mode']=='t2i' else 'video/mp4'}
            if output.stat().st_size>MAX_RESULT:
                return {'error':'Result exceeds inline response limit; choose a shorter clip.'}
            return {'base64':base64.b64encode(output.read_bytes()).decode('ascii'),
                    'media_type':'image/png' if job['mode']=='t2i' else 'video/mp4'}
        except e.Cancelled:
            return {"cancelled":True}
        except (ValueError,RuntimeError,OSError,TypeError) as ex:
            if job is not None:
                with (e.LOG/(job['id']+'.log')).open('a',encoding='utf8') as log:log.write('\nFAILED '+type(ex).__name__+': '+str(ex)+'\n')
            return {'error':str(ex)[:140] if isinstance(ex,(ValueError,RuntimeError)) else 'GPU processing failed; see worker log.'}
        finally:
            if job is not None:
                ident=job['id']
                # Only clean this generated job’s files, not model weights or shared volumes.
                (e.OUTPUT/job['file']).unlink(missing_ok=True)
                (e.LIB/(ident+'.jpg')).unlink(missing_ok=True)
                (e.LIB/(ident+'-input.png')).unlink(missing_ok=True)

if __name__=='__main__':
    import runpod
    runpod.serverless.start({'handler':handler})
