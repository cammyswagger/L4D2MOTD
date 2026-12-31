"""Isolated browser tests. No queue consumer and no access to real cloud credentials."""
from pathlib import Path
import tempfile
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import app
import engine as e
base=Path(__file__).resolve().parent
app.WEB=e.ROOT/(sys.argv[1] if len(sys.argv)>1 else 'studio')
app.ADDRESS=('127.0.0.1',18796)
app.HOST='127.0.0.1:18796'
app.URL='http://'+app.HOST
app.access.settings=lambda:{'autodl':'offline','billing':True}
app.gpu_status.status=lambda:{'worker':True,'video_ready':True,'image_ready':True,'message':'UI TEST'}
app.gpu_status.snapshot=app.gpu_status.status
app.cloud.validate=lambda *args:None
app.cloud.request=lambda *a,**kw:(_ for _ in ()).throw(RuntimeError('No cloud in tests'))
with tempfile.TemporaryDirectory() as tmp:
    e.LIB=Path(tmp)/'library'
    app.TRASH=Path(tmp)/'recycle'
    e.OUTPUT=Path(tmp)/'outputs'
    for d in (e.LIB,app.TRASH,e.OUTPUT):d.mkdir()
    with app.Server(app.ADDRESS,app.Handler) as http:http.serve_forever(.25)
