"""Offline invariants for read-only shot suggestions and short prompt hints."""
import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ltx_director as d
import local_direction as local

def plan(text,seconds=12):
    return d.build(dict(provider='autodl',mode='t2v',level='fine',style='plain',
                        aspect='wide',seconds=seconds,prompt=text,ltx={}))[0]

class Split(unittest.TestCase):
    def test_original_and_fitted_times(self):
        p=plan('15秒短剧。0—3秒：相撞，课本滑出，捡起门票。3—6秒：她问“去吗？”6—10秒：他说“等15秒。”10—13秒：递给他。13—15秒：转身。')
        info=p['analysis']
        self.assertEqual([s['end'] for s in info['timeline']],[2.4,4.8,8,10.4,12])
        beats=info['split_preview']['segments']
        self.assertEqual([s['end'] for s in beats],[3,6,10,13,15])
        self.assertTrue(all(s['seconds'] in d.LENGTHS for s in beats))
        self.assertIn('特写',beats[0]['hint'])
        self.assertEqual(len(p['parts']),1)
        self.assertEqual(p['parts'][0]['positive'].count('等15秒。'),1)
        self.assertNotIn('特写',p['worker_text'])
        self.assertNotIn('split_preview',p['options'])
    def test_long_without_beats(self):
        s=plan('30秒短剧，女生说“等一下。”')['analysis']['split_preview']['segments']
        self.assertEqual(s[-1]['end'],30)
        self.assertTrue(all(x['seconds']<=12 for x in s))
        self.assertEqual(sum(x['action'].count('等一下') for x in s),1)
    def test_long_beat(self):
        s=plan('0-4秒：站定。4-29秒：她说“再见。”')['analysis']['split_preview']['segments']
        self.assertEqual(s[-1]['end'],29)
        self.assertTrue(all(x['end']-x['start']<=x['seconds']<=12 for x in s))
    def test_dense(self):
        s=plan('撞上书架，伸手捡起门票，她说“走，快走！”',6)['analysis']['split_preview']['segments']
        self.assertTrue(any('“走，快走！”' in b['action'] for b in s))
        self.assertTrue(all(x['seconds'] is None for x in s))
    def test_no_false_splits(self):
        for text in ('她等15秒再走。','他说“相撞、捡起、伸手、遮挡，等15秒。”','0-4秒：她微笑。4-12秒：他挥手。'):
            self.assertIsNone(plan(text)['analysis']['split_preview'])
    def test_overlap(self):
        info=plan('0-10秒：走。8-15秒：笑。')['analysis']
        self.assertIsNone(info['split_preview'])
        self.assertTrue(any('重叠' in w for w in info['warnings']))
        text='15秒短剧，0-10秒：走。8-15秒：笑。'
        self.assertEqual(plan(text)['worker_text'],text)
    def test_timing_guards(self):
        for text in ('15秒后再回头','第15秒开始微笑','镜头保持15秒后转场','女生等待15秒。'):
            self.assertIsNone(plan(text)['analysis']['split_preview'])
            self.assertEqual(plan(text)['worker_text'],text)
        self.assertIsNone(plan('12秒，女生拿着门票，避免碰撞、遮挡、甩镜。')['analysis']['split_preview'])
        p=plan('100秒短片，0-50秒：甲，50-100秒：乙。')
        self.assertEqual(p['analysis']['split_preview']['segments'][-1]['end'],100)
        self.assertEqual(p['analysis']['timeline'][-1]['end'],12)
    def test_clean_submission(self):
        p=plan('15秒短片，竖屏9:16，0-5秒：女生问“9:16？”5-15秒：男生微笑。')
        self.assertEqual(p['worker_text'].count('9:16'),1)
        self.assertEqual(p['worker_text'],p['parts'][0]['positive'].strip())
    def test_portraits(self):
        for text in ('一位女性','男性在室内','学生在走廊'):
            self.assertIn('眼神清晰',local.direct(text))
        self.assertNotIn('眼神清晰',local.direct('两个学生的背影'))
        self.assertIn('各自的面容',local.direct('两个成年学生站在窗边',video=True))
        self.assertNotIn('面容',local.direct('两个杯子',video=True))
        self.assertNotIn('面容',local.direct('两人换装',video=True))
        self.assertEqual(local.direct('女性说“你好”',video=True),'女性说“你好”')

if __name__=='__main__':unittest.main(verbosity=2)
