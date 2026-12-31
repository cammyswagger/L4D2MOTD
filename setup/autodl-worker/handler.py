"""RunPod Serverless handler for the LumaFrame job contract (no auto-provisioning)."""
import base64
import threading
from pathlib import Path
import engine as e

LOCK = threading.Lock()
MAX_RESULT = 7 * 1024 * 1024

def handler(event,stop=None):
    data = event.get('input')
    if not isinstance(data, dict):
        return {'error': 'invalid input'}
    allowed = ('mode','aspect','level','seconds','prompt','seed','style','source')
    clean = {k:data[k] for k in allowed if k in data}
    clean['provider']='local'
    # Avoid concurrent jobs sharing the same GPU.
    with LOCK:
        job=None
        try:
            job=e.create_job(clean)
            task=e.Inference(job,lambda **kw:None)
            if stop is not None:task.stop=stop
            task.run()
            output=e.OUTPUT/job['file']
            if output.stat().st_size>MAX_RESULT:
                return {'error':'Result exceeds inline response limit; choose a shorter clip.'}
            return {'base64':base64.b64encode(output.read_bytes()).decode('ascii'),
                    'media_type':'image/png' if job['mode']=='t2i' else 'video/mp4'}
        except e.Cancelled:
            return {"cancelled":True}
        except (ValueError,RuntimeError,OSError,TypeError):
            return {'error':'GPU inference failed; check worker logs, models and GPU memory.'}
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
