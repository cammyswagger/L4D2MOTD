"""Local tests. All state and all network calls for the simulated job are isolated."""
import base64, json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import app, cloud, engine as e, ltx_director as d
sys.path.insert(0,str(e.ROOT/'setup'))
import ltx25_bridge as bridge

def request(prompt='在海边缓慢转身',seconds=4,**options):
    return dict(provider='autodl',mode='t2v',aspect='wide',style='plain',level='draft',seed=23,
                prompt=prompt,seconds=seconds,ltx=options)

def compile_prompt(*a,**kw):return d.build(request(*a,**kw))[0]

class Rules(unittest.TestCase):
    script='12秒，竖屏9:16，午后的咖啡店。0-3秒：甲问：“去哪里？” 3-6秒：乙说：“去海边。” 6-8秒：甲说：“几点走？” 8-12秒：乙说：“再等3秒。” 普通话。'
    def test_preserve_timed_dialogue(self):
        p=d.build(dict(request(self.script,12,cfg=3.5),aspect='tall'))[0]
        self.assertEqual(p['options']['cfg'],1)
        self.assertEqual(len(p['parts']),1)
        self.assertEqual(p['parts'][0]['positive'].strip(),self.script)
        self.assertEqual(p['parts'][0]['seconds'],12)
        self.assertEqual(p['analysis']['quotes'],4)
        self.assertEqual(p['analysis']['shots'],4)
        self.assertEqual(p['analysis']['seconds'],12)
        self.assertEqual(p['analysis']['aspect'],'tall')
        self.assertNotIn('no speech',p['parts'][0]['positive'])
    def test_replay_native_graph(self):
        data=dict(request(self.script,12,cfg=3.5),aspect='tall')
        with patch.object(bridge,'_single') as single:
            bridge.run(data,None,'a'*32)
            single.assert_called_once()
            args,opts=single.call_args
            self.assertEqual(opts['cfg'],1.0)
            g=bridge.graph(args[3],args[0]['seconds'],480,832,args[0]['seed'],**opts)
            self.assertEqual(g,bridge.graph(self.script+' ',12,480,832,23))
            self.assertEqual(g['video']['inputs']['length'],289)
    def test_manual_override(self):
        p=compile_prompt(self.script,8)
        self.assertNotIn('9:16',p['parts'][0]['positive'])
        self.assertEqual(p['analysis']['seconds'],12)
        self.assertEqual(len(p['warnings']),2)
    def test_time_not_in_dialogue(self):
        p=d.inspect(request('女孩说：“我给你12秒，竖屏9:16。”'))
        self.assertIsNone(p['seconds'])
        self.assertIsNone(p['aspect'])
        self.assertTrue(p['dialogue'])
        for a in ('0-3秒：甲 3-8秒：乙','0s - 3s: day 3s - 8s: night','0至3秒：起 3至8秒：落'):
            p=d.inspect(request(a))
            self.assertEqual((len(p['timeline']),p['seconds']),(2,8))
    def test_fit_to_clip(self):
        text='生成15秒短片，4K高清，0—3秒：回头。3—10秒：说“等15秒，4K，9:16。”10—15秒：笑。'
        p=compile_prompt(text,12)
        self.assertEqual(p['worker_text'],'生成12秒短片，高清，0—2.4秒：回头。2.4—8秒：说“等15秒，4K，9:16。”8—12秒：笑。')
        self.assertEqual(p['analysis']['timeline'][-1]['end'],12)
        self.assertEqual(compile_prompt(p['worker_text'],12)['parts'],p['parts'])
        self.assertEqual(compile_prompt('她等3秒再转身',6)['worker_text'],'她等3秒再转身')
    def test_fit_request(self):
        text='15秒短片，0-5秒：微笑。5-15秒：说“再等3秒。”'
        with tempfile.TemporaryDirectory() as tmp,patch.object(e,'LIB',Path(tmp)):
            j=app.create_request(request(text,12))
            self.assertEqual(j['prompt'],text)
            def intercept(url,token,body=None,**kw):
                if url.endswith('/health'):return {'ltx_rules':2}
                self.assertEqual(body['input']['prompt'],'12秒短片，0-4秒：微笑。4-12秒：说“再等3秒。”')
                raise RuntimeError('intercepted')
            with patch.object(cloud,'request',intercept):
                with self.assertRaisesRegex(RuntimeError,'intercepted'):
                    cloud.Remote(j,lambda **kw:None).fetch({'autodl':'dummy'})
    def test_style_and_light_prompts(self):
        self.assertEqual(compile_prompt('UE5 渲染飞船')['look'],'3d')
        self.assertEqual(compile_prompt('智统引擎短剧，茶室中两位演员交谈')['look'],'real')
        self.assertEqual(compile_prompt('水墨小船')['look'],'other')
        p=compile_prompt('香水广告，固定机位')
        self.assertNotIn('推近',p['parts'][0]['positive'])
        self.assertLess(len(p['parts'][0]['positive']),90)
        self.assertEqual(p['analysis']['kind'],'产品展示')
    def test_image_default(self):
        p=d.build(dict(request(''),mode='i2v'))[0]
        self.assertEqual(p['parts'][0]['positive'].strip(),d.DEFAULT_MOTION)
        self.assertEqual(d.default_motion({'end_frame':'yes'}),d.DEFAULT_TRANSITION)
    def test_reference_bindings(self):
        refs=[dict(id=3,role='scene',desc='黄昏海边'),dict(id=1,role='character',desc='青年，黑发')]
        p=compile_prompt('@ref1 转过身，切到 @ref3 远景',10,references=refs)
        self.assertEqual(len(p['parts']),1)
        self.assertIn('@ref3',p['parts'][0]['positive'])
        self.assertIn('@ref1',p['parts'][0]['positive'])
    def test_durations(self):
        for seconds in (2,4,6,8,10,12):
            p=compile_prompt('一朵白花随风摇曳',seconds)
            self.assertEqual([part['seconds'] for part in p['parts']],[seconds])
            self.assertEqual(p['steps'],[8,3])
    def test_invalid(self):
        for opts in (dict(strength=.95),dict(references=[dict(id=1,role='prop',desc='')]),
                     dict(end_frame='data:'),dict(references=[dict(id=1,role='character',image='file:///123')]),
                     dict(references=[dict(id=1,role='scene',desc='A')]*2),dict(cfg=float('nan'))):
            with self.assertRaises(ValueError):compile_prompt(**opts)
        for text in ['@ref2 下雨','']:
            with self.assertRaises(ValueError):compile_prompt(text)
    def test_graph(self):
        g=bridge.graph('fox',4,832,480,25,'first.png',negative='flicker',cfg=1.0,
                       refs={'pic1':'fox.jpg','background':'snow.jpg'},strength=.7,end='last.jpg')
        self.assertEqual(g['neg']['inputs']['text'],'flicker')
        for k in '12':
            self.assertEqual(g['guide'+k]['inputs']['video_cfg'],1.0)
            self.assertEqual(g['refs'+k]['inputs']['strength'],.7)
            self.assertEqual(g['refs'+k]['inputs']['latent'],['tail'+k,2])
            self.assertEqual(g['tail'+k]['inputs']['frame_idx'],-1)
            self.assertEqual(g['crop'+k]['inputs']['positive'],['refs'+k,0])
        self.assertEqual(g['up']['inputs']['samples'],['crop1',2])
        self.assertEqual(g['decodev']['inputs']['samples'],['crop2',2])
        self.assertNotIn('msr',bridge.graph('fox',4,832,480,25))
    def test_job(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(e,'LIB',Path(tmp)),patch.object(e,'OUTPUT',Path(tmp)),patch.object(app,'JOBS',{}),patch.object(app,'TRASH',Path(tmp)/'trash'):
            app.TRASH.mkdir()
            old=app.create_request(dict(request(),ltx=False))
            self.assertNotIn('ltx',old)
            for job in [dict(request(),mode='t2i'),dict(request(),provider='aliyun')]:
                self.assertNotIn('ltx',app.create_request(job))
            j=app.create_request(request(look='3d'))
            key=j['id']
            self.assertEqual(j['ltx']['look'],'3d')
            self.assertTrue(app.ltx_path(key).is_file())
            def intercept(url,token,body=None,**kw):
                if url.endswith('/health'):return {'ltx_rules':2}
                self.assertTrue(url.endswith('/run'))
                self.assertEqual(body['input']['ltx']['look'],'3d')
                raise RuntimeError('intercepted')
            with patch.object(cloud,'request',intercept):
                with self.assertRaisesRegex(RuntimeError,'intercepted'):
                    cloud.Remote(j,lambda **kw:None).fetch({'autodl':'dummy'})
            j.update(status='done')
            app.JOBS[key]=j;app.record(j);(e.OUTPUT/j['file']).touch()
            app.trash_job(key);self.assertFalse(app.ltx_path(key).exists())
            app.restore_trash(key);self.assertTrue(app.ltx_path(key).is_file())
            app.trash_job(key);app.purge_recycle([key],'PERMANENT_DELETE')
            self.assertFalse((app.TRASH/key).exists())

if __name__=='__main__':unittest.main()
