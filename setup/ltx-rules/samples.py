"""Generate balanced draft examples or label one existing local LTX job. No network."""
from pathlib import Path
import argparse,json,re
import engine as e
from ltx_director import build
BASE=Path(__file__).resolve().parent
# Pairs describe a target and an intentionally bad prompt, not measured model failures.
CASES=[
 ('跳脸','real','青年演员，短发，深绿风衣','清晨窗边','特写，@ref1 轻轻抬眼，固定机位，柔光补光','镜头切换时 @ref1 突然换脸、发色和服装不同'),
 ('变形','3d','木制机械鸟，黄铜关节','黄昏天台','中近景，@ref1 缓缓展开翅膀，缓慢推镜，轮廓光','@ref1 猛烈扭曲，机械翅膀任意变长'),
 ('闪烁','real','穿蓝衣的行人','阴天街道','中景，@ref1 从左侧走过，左横移，阴天漫射光','背景曝光逐帧随机变化，固定机位又拉镜又环绕'),
 ('材质漂移','3d','磨砂玻璃香水瓶','室内摄影棚','全景，@ref1 轻轻转动，环绕运镜，硬光阴影，叠化到 特写，固定机位','@ref1 在玻璃、金属与黏土表面间不断切换'),
 ('多余肢体','real','穿白色衬衫的舞者','夜晚的舞台','全景，@ref1 踏出一步，低角度跟拍。切到 中近景，手持呼吸感，冷青调','同一个舞者同时用四只手向不同方向挥手'),
 ('乱码水印','3d','小型无人机','黄金时刻的峡谷','大远景，高角度，@ref1 飞越峡谷，拉镜。切到 全景，右横移','镜头前叠满随机破碎的字符与漂浮水印'),
]
def template():
    for category,look,desc,scene,action,bad in CASES:
        role='prop' if category in ('材质漂移','乱码水印') else 'character'
        refs=[dict(id=1,role=role,desc=desc),dict(id=3,role='scene',desc=scene)]
        data=dict(provider='autodl',mode='t2v',style='plain',prompt='在 @ref3，'+action,
                  seconds=6,ltx={'look':look,'references':refs})
        p=build(data)[0]
        row=dict(input=data['prompt'],references=refs,expanded=p['parts'][0]['positive'],
                 negative=p['negative'],style=look,source='draft',video=None)
        yield dict(row,label='正样本')
        yield dict(row,label=category,bad_prompt=bad)
def label(ident,category):
    if not re.fullmatch(e.JOB_ID,ident):raise ValueError('无效作品编号')
    job=json.loads((e.LIB/(ident+'.json')).read_text(encoding='utf8'))
    if job.get('status')!='done' or not job.get('ltx') or job['file']!=ident+'.mp4' or not (e.OUTPUT/job['file']).is_file():
        raise ValueError('需要一条已完成的增强版 LTX 视频')
    settings=json.loads((e.LIB/(ident+'-ltx.json')).read_text(encoding='utf8'))
    p=build(dict(job,ltx=settings))[0]
    row=dict(input=job['prompt'],references=p['refs'],expanded=[x['positive'] for x in p['parts']],
             negative=p['negative'],style=p['look'],source='reviewed',video=job['file'],label=category)
    if category!='正样本':row['bad_prompt']=row['expanded']
    return row
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--job')
    parser.add_argument('--label',choices=['正样本']+[t[0] for t in CASES])
    args=parser.parse_args()
    if bool(args.job)!=bool(args.label):parser.error('请同时指定 --job 和 --label')
    if args.job:
        rows=[label(args.job,args.label)]
        target=BASE/'reviewed.jsonl'
    else:
        rows=list(template())
        target=BASE/'examples.jsonl'
    with target.open('a' if args.job else 'w',encoding='utf8') as f:
        for row in rows:f.write(json.dumps(row,ensure_ascii=False)+'\n')
    print(target.name,len(rows))
