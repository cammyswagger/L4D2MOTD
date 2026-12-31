"""Regression tests using only local files, synthetic frames and temporary directories."""
from pathlib import Path
from unittest.mock import patch
import unittest, tempfile, shutil, json, base64, subprocess as sp, os
import app, engine as e, video_finish as vf, delivery, gpu_status, cloud

def ff(*args):
    return sp.run([e.FF,'-nostdin','-v','error','-threads','2',*map(str,args)],capture_output=True,check=True,
                  timeout=120,creationflags=e.FLAGS).stdout

def media(p,audio=False):
    cmd=['-f','lavfi','-i','color=c=blue:size=320x180:r=24:d=1']
    if audio:cmd+=['-f','lavfi','-i','anoisesrc=c=white:d=1:r=48000:a=0.08','-c:a','aac']
    ff(*cmd,'-c:v','libx264','-threads','2','-pix_fmt','yuv420p',p)

def request(**kwargs):
    return dict(dict(provider='local',mode='t2v',level='normal',aspect='wide',style='plain',
                     seconds=2,prompt='A snow-covered mountain in winter.',seed=1217),**kwargs)

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for name in ['WORK','OUTPUT','LIB','LOG']:
            path=self.root/name;path.mkdir()
            p=patch.object(e,name,path);p.start();self.addCleanup(p.stop)
        self.key='20261229-150606-aabb11'
    def test_filenames(self):
        with self.assertRaises(ValueError): delivery.source({'id':'../escape','status':'done','file':'../escape.mp4'})
        with self.assertRaises(ValueError): e.create_job(request(motion='bad'))
    def test_readiness(self):
        self.assertTrue(all(not v for v in e.local_readiness().values()))
        with patch.object(e,'local_readiness',lambda:{'legacy':['rcm'],'fast':[],'image':[],'full':[]}):
            with self.assertRaisesRegex(ValueError,'rcm'):e.create_job(request(level='draft'))
            self.assertEqual(e.create_job(request())['local_profile'],'fast')
    def test_args(self):
        for kw,profile,tae in [({},'fast',True),({'level':'fine'},'full',False),
                ({'full_vae':True},'full',False),({'level':'draft'},'legacy',True),({'mode':'t2i'},'image',False)]:
            j=e.create_job(request(**kw));inst=e.Inference(j,lambda **kw:None);inst.folder.mkdir()
            cmd=inst.command()
            self.assertEqual(j['local_profile'],profile)
            self.assertEqual(cmd[cmd.index('--backend')+1],'cpu')
            self.assertEqual('--tae' in cmd,tae)
            self.assertEqual(cmd[cmd.index('--cfg-scale')+1],'1')
            self.assertEqual('rcm.safetensors' in j['model_files'],profile=='legacy')
    def test_trim(self):
        self.assertEqual(vf.trim_count([.3,.2,.08,.04,.05,.04,.03,.04],[]),2)
        self.assertEqual(vf.trim_count([.3,.2,.08,.04,.05,.04,.03,.04],[2]),0)
        self.assertEqual(vf.trim_count([.15]*10,[]),0)
    def test_no_probe_on_local_state(self):
        with patch.object(gpu_status,'refresh',side_effect=AssertionError('unexpected cloud query')),patch.object(app,'TRASH',self.root),patch.object(app.access,'settings',lambda:{}):
            self.assertTrue(app.info()['video'])
    def test_mixed_stitch(self):
        for audio in (False,True):
            media(self.root/f'{audio}.mp4',audio)
        for order in [(True,False),(False,True),(False,False),(True,True)]:
            dest=self.root/('joined'+str(order)+'.mp4')
            cmd,has=vf.stitch_args(e.FF,[self.root/f'{k}.mp4' for k in order],dest,320,180,e.FLAGS)
            sp.run(cmd,check=True,capture_output=True,timeout=30,creationflags=e.FLAGS)
            self.assertEqual(vf.has_audio(e.FF,dest,e.FLAGS),any(order))
            frames=ff('-i',dest,'-vf','scale=16:16,format=gray','-an','-f','rawvideo','pipe:1')
            self.assertEqual(len(frames),48*256)
            if has:
                samples=ff('-i',dest,'-vn','-ac','1','-ar','8000','-f','u8','pipe:1')
                self.assertLess(abs(len(samples)-16000),500)
                for i,loud in enumerate(order):
                    self.assertEqual(max(samples[i*8000+500:i*8000+7500])>130,loud)
    def test_cuts_and_first_frame(self):
        for motion in ('smooth','hold'):
            j=e.create_job(request(motion=motion))
            inst=e.Inference(j,lambda **kw:j.update(kw));inst.folder.mkdir()
            for color,num in [('black',0),('white',8)]:
                path=inst.folder/f'f{num:03d}.png'
                ff('-f','lavfi','-i','color=c='+color+':s=640x352','-frames:v','1',path)
                for i in range(num+1,8 if num==0 else 17):shutil.copyfile(path,inst.folder/f'f{i:03d}.png')
            target=inst.encode()
            self.assertEqual(j['trimmed_frames'],0)
            self.assertEqual(j['detected_cuts'],[8])
            vals=ff('-i',target,'-vf','scale=4:4,format=gray','-f','rawvideo','pipe:1')
            self.assertEqual(len(vals),48*16)
            self.assertTrue(all(v<8 or v>247 for v in vals))
            self.assertEqual(sum(v<8 for v in vals),24*16)
    def test_mark_and_provenance(self):
        j=e.create_job(request());j.update(status='done',remote_id='PRIVATE',prompt='SECRET')
        src=e.OUTPUT/j['file'];media(src,True)
        old=delivery.sha256(src)
        new=self.root/'handoff'
        dest=new/delivery.labelled(j,new)['folder']
        video=next(dest.glob('*.mp4'));txt=(dest/'delivery.json').read_text('utf8')
        self.assertNotIn('SECRET',txt);self.assertNotIn('PRIVATE',txt)
        self.assertEqual(json.loads(txt)['copy']['sha256'],delivery.sha256(video))
        self.assertEqual(delivery.sha256(src),old)
        self.assertTrue(vf.has_audio(e.FF,video,e.FLAGS))
        self.assertIn(b'AI-generated video',video.read_bytes())
        pixels=ff('-i',video,'-frames:v','1','-vf','crop=160:72:0:0,format=gray','-f','rawvideo','pipe:1')
        self.assertGreater(max(pixels),210)
        with self.assertRaises(ValueError):delivery.labelled(j,new)
        with self.assertRaises(ValueError):delivery.labelled(dict(j,provider='autodl'),new)
    def test_no_cloud_submission(self):
        with patch.object(cloud.access,'settings',lambda:{'autodl':'dummy','billing':True}):
            with self.assertRaises(ValueError):cloud.validate('autodl',False)
            cloud.validate('local',False)
    def test_incomplete_frames(self):
        inst=e.Inference(e.create_job(request()),lambda **kw:None)
        inst.folder.mkdir()
        with self.assertRaisesRegex(RuntimeError,'帧缺失'):inst.encode()
    def test_compose(self):
        import local_direction as ld
        j=e.create_job(request(mode='t2i',prompt='雪地上的小狐狸',compose=True))
        self.assertIn('眼神光',j['render_text'])
        for text in ('甲说“你好”','海报上写着开业','背景'*80):
            self.assertEqual(ld.direct(text),text)
        self.assertEqual(ld.direct('保留',enabled=False),'保留')
        self.assertEqual(e.create_job(request(provider='autodl',mode='t2i',prompt=j['prompt'],compose=True))['render_text'],j['render_text'])
    def test_guided(self):
        j=e.create_job(request(keyframe=True,level='draft',still_prompt='玻璃瓶',motion='hold'))
        self.assertEqual([j['width'],j['height']],[512,288])
        self.assertEqual(j['frame_text'],'玻璃瓶')
        self.assertEqual(j['motion'],'hold')
        self.assertTrue('zimage.gguf' in j['model_files'] and 'fastwan.gguf' in j['model_files'])
        self.assertNotIn('rcm.safetensors',j['model_files'])
        with self.assertRaises(ValueError):e.create_job(request(keyframe=True,still_prompt='A'*901))
    def test_no_silent_transcription(self):
        import subtitle
        src=e.OUTPUT/(self.key+'.mp4')
        media(src)
        with self.assertRaisesRegex(ValueError,'没有音轨'):
            subtitle.transcribe(dict(file=src.name,id=self.key,status='done'))
    def test_subtitle_offset(self):
        import subtitle
        self.assertEqual(subtitle.offset_cues('1\n00:00:00,000 --> 00:00:59,870\n文字',1680),
                         '1\n00:00:01,680 --> 00:01:01,550\n文字')
        import wave,struct
        wav=self.root/'test.wav'
        with wave.open(str(wav),'wb') as f:
            f.setparams((1,2,16000,0,'NONE','NONE'))
            for value,n in [(11000,42),(400,10),(2800,80),(0,45)]:
                f.writeframes(struct.pack('<h',value)*640*n)
        self.assertEqual(subtitle.speech_window(wav,''),(1680,5710))
        self.assertIsNone(subtitle.speech_window(wav,'1\n00:00:00,000 --> 00:00:05,000\n对白'))
if __name__=='__main__':unittest.main(verbosity=2)
