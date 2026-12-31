"""Deterministic LTX-2.5 prompt compiler. Pure local preview and job preparation."""
import base64
import re
import struct

PROMPT_LIMIT = 1024  # LTX-2.5 Gemma TOKENIZER_MAX_LENGTH, counted as characters
ROLES = {'character':'character', 'scene':'setting', 'prop':'prop'}
ANIME = r'二次元|日漫|动漫|手绘|水墨|油画|anime|cartoon|卡通|插画|2d动画'
CG = r'3d|三维|渲染|虚幻引擎|游戏引擎|pbr|立体模型|ue5|unreal engine|blender|octane'
REAL = r'真人|写实照片|实拍|纪录片|真实皮肤|real footage|photorealistic'
def match(pattern,text):
    return bool(re.search(pattern,text,re.I))

def number(opts,key,default,lo,hi):
    v=opts.get(key,default)
    if type(v) not in (int,float) or not lo<=v<=hi:
        raise ValueError(f'{key} 需在 {lo}～{hi} 之间。')
    return round(v,3)

def photo(value):
    # The studio serializes bounded canvas images as baseline JPEG.
    if not isinstance(value,str) or not value.startswith('data:image/jpeg;base64,'):
        raise ValueError('请重新选择参考图或尾帧。')
    b=base64.b64decode(value.partition(',')[2],validate=True)
    if len(b)>1536*1024 or not b.startswith(b'\xff\xd8\xff') or not b.endswith(b'\xff\xd9'):
        raise ValueError('图片格式异常或超出 1.5 MB。')
    i=2
    while i+9<len(b) and b[i]==255:
        tag=b[i+1]
        size=int.from_bytes(b[i+2:i+4],'big')
        if size<2 or i+2+size>len(b):break
        if tag in (192,193,194):
            h,w=struct.unpack('>HH',b[i+5:i+9])
            if 0<min(w,h) and max(w,h)<=2048:return b
            break
        if tag==218:break
        i+=size+2
    raise ValueError('参考图尺寸或格式无效。')

def assets(opts,mode):
    refs=opts.get('references',[])
    if not isinstance(refs,list) or len(refs)>5:raise ValueError('最多可使用 5 个参考。')
    seen=set()
    clean=[]
    for r in refs:
        if not isinstance(r,dict):raise ValueError('参考资料格式错误。')
        idx=r.get('id')
        if type(idx)!=int or not 1<=idx<=99 or idx in seen or r.get('role') not in ROLES:
            raise ValueError('参考编号重复或角色类型无效。')
        seen.add(idx)
        desc=r.get('desc','')
        if not isinstance(desc,str) or len(desc)>100 or re.search(r'[<>\x00-\x1f]|@ref',desc,re.I):
            raise ValueError(f'@ref{idx} 描述限 100 字，请移除控制符及其他编号。')
        item=dict(id=idx,role=r['role'],desc=desc.strip())
        if r.get('image'):
            photo(r['image'])
            item['image']=r['image']
        elif not item['desc']:raise ValueError(f'请为 @ref{idx} 添加图片或文字描述。')
        clean.append(item)
    end=opts.get('end_frame','')
    if end:
        if mode!='i2v':raise ValueError('尾帧仅用于图生视频。')
        photo(end)
    photos=sorted([r for r in clean if r.get('image')],key=lambda r:(r['role']=='scene',r['id']))
    if len(photos)==5 and photos[-1]['role']!='scene':
        raise ValueError('第 5 个图像槽用于背景，五图中需有场景图。')
    for i,r in enumerate(photos,1):
        r['slot']='background' if i>1 and i==len(photos) and r['role']=='scene' else 'pic'+str(i)
    return clean,end

def resolve_look(value,style,text):
    if value not in ('auto','3d','real','other'):raise ValueError('请选择支持的画风。')
    if value!='auto':return value
    if style in ('ink','anime'):return 'other'
    if match(CG,text):return '3d'
    if match(ANIME,text) and not match(REAL,text):return 'other'
    return 'real'


# LTX-2.5 Distilled: guidance 1.0. Do not apply the full-model CFG range
# or feed the text encoder a second copy of a timed screenplay.
CFG=1.0
LENGTHS=(2,4,6,8,10,12)
FRAME_NAMES={'wide':'横屏','tall':'竖屏','square':'方形'}
RATIO=re.compile(r'(?P<wide>横(?:版|屏|向画幅)(?:\s*16\s*[:：]\s*9)?|(?<!\d)16\s*[:：]\s*9(?!\d))|'
                 r'(?P<tall>竖(?:版|屏|向画幅)(?:\s*9\s*[:：]\s*16)?|(?<!\d)9\s*[:：]\s*16(?!\d))|'
                 r'(?P<square>方形画幅|正方形画幅|(?<!\d)1\s*[:：]\s*1(?!\d))')
INTERVAL=re.compile(r'(?<![\d.])(?:0{1,2}:)?(\d{1,2}(?:\.\d+)?)\s*(?:秒|s)?\s*'
                    r'(?:[-~—－–～]+|至|到|→)\s*(?:0{1,2}:)?(\d{1,2}(?:\.\d+)?)\s*'
                    r'(?:秒|s(?:ec(?:onds?)?)?\b|(?=\s*[:：\]】]))',re.I)
DURATION=re.compile(r'(?<![\d.])(\d{1,2})\s*(?:秒(?:钟)?|s(?:ec(?:onds?)?)?\b|[- ]second\b)',re.I)
SPEECH=re.compile(r'“[^”\n]*”|"[^"\n]*"|「[^」\n]*」|『[^』\n]*』|‘[^’\n]*’')
CUT=re.compile(r'hard cut to|dissolve to|硬切|切镜|切到|转场至|叠化|淡化至|(?:镜头|分镜)\s*[一二三四五六1-9]\s*[:：]',re.I)
CAMERA=r'机位|运镜|镜头(?:缓|平|推|左|右|拉|沿|从|跟|向|环|移|固定)|推近|推进|拉远|拉镜|跟拍|横移|环绕|摇镜|手持|航拍|俯拍|仰拍|轨道|平移|固定镜头|定镜|推镜|tracking|dolly|handheld|orbit|pan (?:left|right)|camera|static|push in'
DEFAULT_MOTION='保持原图的主体、构图和色彩，主体自然轻动，周围细节随环境轻微变化，镜头稳定。'
DEFAULT_TRANSITION='从首帧自然衔接至尾帧，动作连贯，主体特征保持稳定。'

def default_motion(opts):
    return DEFAULT_TRANSITION if isinstance(opts,dict) and opts.get('end_frame') else DEFAULT_MOTION


def inspect(data):
    """Summarize a script without processing any media or changing the editor."""
    raw=data.get('prompt','')
    if not isinstance(raw,str) or len(raw)>PROMPT_LIMIT:raise ValueError(f'描述最多 {PROMPT_LIMIT} 字。')
    raw=raw.strip()
    masked=SPEECH.sub(lambda m:' '*len(m[0]),raw)
    slots=list(INTERVAL.finditer(masked))
    timeline=[]
    warnings=[]
    for i,m in enumerate(slots):
        a,b=map(float,m.groups())
        if b<=a or (timeline and a<timeline[-1]['end']):
            warnings.append('时间段有重叠或结束时间过早，请检查时间标记。')
        line=raw[m.end():slots[i+1].start() if i+1<len(slots) else len(raw)].strip(' ：:，,。；;】]\n')
        timeline.append(dict(start=a,end=b,action=line.split('\n')[0][:100]))
    length=max((s['end'] for s in timeline),default=0)
    heading=DURATION.search(masked[:slots[0].start()] if slots else masked)
    if heading and (heading.start()<12 or match(r'总时长|时长|总长|共计|长达|duration',masked[:heading.start()])):
        stated=int(heading[1])
        if length and length>stated:warnings.append('时间表超过开头标注的时长，按最后一段结束时间估算。')
        length=max(length,stated)
    target=next((n for n in LENGTHS if n>=length),12) if length else None
    if length and target!=length:warnings.append(f'脚本标注 {length:g} 秒，可选时长中建议使用 {target} 秒。')
    ratios=list(dict.fromkeys(m.lastgroup for m in RATIO.finditer(masked)))
    if len(ratios)>1:warnings.append('文字里有多种画幅，使用下方选定的画幅。')
    quotes=len(SPEECH.findall(raw))
    talk=quotes>0 or match(r'对话|对白|台词|旁白|说[：:]|说道|交谈|对谈|口播|问道|回答|说话|dialogue|says\b|speaks\b',masked)
    if match(r'无对白|没有对白|无台词|不要对白|no speech',masked) and not quotes:talk=False
    mode=data.get('mode')
    style=data.get('style','plain')
    look=resolve_look(data.get('look','auto'),style,masked)
    count=len(timeline) or len(CUT.findall(masked))+1
    detailed=bool(timeline or len(raw)>=70 or count>1 or quotes>1)
    if not raw and mode!='i2v':kind='等待描述'
    elif talk:kind='对白短剧' if quotes>1 or count>1 else '人物对白'
    elif timeline or count>1:kind='分镜脚本'
    elif data.get('hasEnd'):kind='首尾帧过渡'
    elif mode=='i2v':kind='首帧动效'
    elif style=='product' or match(r'商品|产品|瓶身|香水|茶汤|美食|腕表|耳机|珠宝|口红|包装|饮料|酒瓶|product',masked):kind='产品展示'
    elif look=='3d':kind='3D 动画'
    elif match(r'风景|山水|海浪|海面|日出|山川|城市全景|湖面|云海|山脉|landscape',masked):kind='风光摄影'
    elif match(r'跑车|奔驰|飞驰|骑车|跑步|追逐|奔跑|疾驰|骑行|running|racing',masked):kind='运动跟拍'
    elif match(r'人像|人物|男人|女人|男孩|女孩|青年|老人|少女|少年|演员|面部|微笑|人群|portrait',masked):kind='人物特写'
    else:kind='自然镜头'
    pace=[]
    for i,slot in enumerate(slots):
        a,b=map(float,slot.groups())
        segment=raw[slot.end():slots[i+1].start() if i+1<len(slots) else len(raw)]
        speech=''.join(m.group(0)[1:-1] for m in SPEECH.finditer(segment))
        units=len(re.findall(r'[\u4e00-\u9fff]',speech))+2*len(re.findall(r'[A-Za-z0-9]+',speech))
        if b>a and units>(b-a)*5:
            pace.append(f'{a:g}–{b:g} 秒的引号内容较密，可能来不及说完；请按语速核对。')
        if 0<b-a<0.8:
            pace.append(f'{a:g}–{b:g} 秒镜头较短，节奏可能过快；请核对。')
    warnings.extend(pace[:4])
    if len(raw)>480 and (len(slots)>3 or quotes>=2):
        warnings.append('长剧本容易漏动作。建议每段只留一个动作，先让人物站定再说话。')
    if slots and any(len(re.findall(r'甩镜|撞上|散落|捡起|滑出|塞进|蹲下|抢过|抛出|旋转|飞过|快速切',s['action']))>=3 for s in timeline):
        warnings.append('同一段有多次快速动作，道具容易遮脸或变形。建议保留稳定中景，将道具特写另拍。')
    if talk and match('落地声|撞击声|爆炸|摇滚|轰鸣',masked):
        warnings.append('强音效可能盖住对白。建议让对白优先，环境音减弱，音乐后期另配。')
    plan=split_plan(raw, dict(timeline=timeline, script_seconds=length))
    if plan['needed']:
        warnings.append(plan['reason']+' 可先查看分镜预览，再决定是否整段生成。')
    return dict(kind=kind,look=look,dialogue=talk,quotes=quotes,detailed=detailed,
                shots=count,timeline=timeline,seconds=target,script_seconds=length,aspect=ratios[0] if len(ratios)==1 else None,
                warnings=list(dict.fromkeys(warnings)), split_plan=plan, intelligence='local-rules')

def fit_script(text,sec,level,info):
    """Fit only explicit timing and output specifications. Preserve dialogue verbatim."""
    masked=SPEECH.sub(lambda m:' '*len(m[0]),text)
    ranges=list(INTERVAL.finditer(masked))
    front=masked[:ranges[0].start()] if ranges else masked
    heading=DURATION.search(front)
    length=info.get('script_seconds') or 0
    edits=[]
    notes=[]
    if length and length!=sec:
        if heading and (heading.start()<12 or match(r'总时长|时长|总长|共计|长达|duration',front[:heading.start()])):
            # A beat such as "等 3 秒再转身" is not the total duration.
            if (ranges or match(r'时长|总长|共计|duration|短片|短剧|视频|广告|影片|生成|制作|横屏|竖屏|clip|film|video',front[:55])
                or re.match(r'^[\s，,。:：]',front[heading.end():]) and heading.start()==0):
                edits.append((*heading.span(1),str(sec)))
        if ranges and not any('重叠' in s for s in info['warnings']):
            for m in ranges:
                for group in (1,2):
                    number=float(m[group])*sec/length
                    edits.append((*m.span(group),f'{number:.2f}'.rstrip('0').rstrip('.')))
        if edits:
            notes.append(f'已按选定的 {sec} 秒适配剧本时间，保留原对白。请核对节奏。')
    # Only strip a quality tag in the preamble. Product names, dialogue and shot text stay intact.
    for m in re.finditer(r'(?<![\w.])(?:4K|8K)(?:超?高清|分辨率)?(?=[\s，,。！]|$)',front[:120],re.I):
        height={'draft':'速览','normal':'标准','fine':'精细'}.get(level,'所选')
        edits.append((*m.span(), '高清' if match(r'[\u3400-\u9fff]',front) else 'HD'))
        notes.append(f'已将片头规格中的 {m[0]} 调整为高清，实际尺寸按{height}档和画幅生成。')
    for start,end,value in sorted(edits,reverse=True):
        text=text[:start]+value+text[end:]
    if len(text)>PROMPT_LIMIT:raise ValueError(f'适配时间后的描述超过 {PROMPT_LIMIT} 字，请稍微精简剧本。')
    return text,notes

def enrich(text,analysis,mode,style,look,end):
    """Preserve the user's lines and beats. Only fill missing details for short ideas."""
    import engine as e
    additions=[]
    cue=SPEECH.sub('',text)
    english=not match(r'[\u3400-\u9fff]',text)
    def add(cn,en):additions.append(en if english else cn)
    if end and text!=DEFAULT_TRANSITION:
        add('动作从首帧自然衔接至尾帧，中间姿态连续。','Move continuously from the first frame into the final pose.')
    if not analysis['detailed'] and text not in (DEFAULT_MOTION,DEFAULT_TRANSITION):
        kind=analysis['kind']
        if analysis['dialogue']:
            if not match('口型|嘴型|lip.sync',cue):
                add('说话时口型配合台词，听者自然回应。' if analysis['quotes']>1 else '说话时嘴型与台词同步，表情自然。',
                    'Natural expressions and lip movement in sync with the dialogue.')
        elif mode=='i2v':
            if not end and not match('保持|原图|原画|原来|构图|preserve',cue):
                add('保持首帧的主体外观和空间关系，动作连贯。','Keep the appearance and layout of the first frame as the action unfolds.')
        elif kind=='产品展示':
            if not match('光|灯|light|反射',cue):add('柔和的侧光勾勒轮廓，材质与包装细节保持清晰。','Soft sidelight reveals the shape and surface detail.')
        elif kind=='人物特写':
            if not match('焦|特写|背影|远景|全景|focus',cue):add('焦点落在人物眼睛，神态自然。','The eyes stay in focus with a natural expression.')
        elif kind=='风光摄影':
            if not match('特写|景深|景别|全景|远景',cue):add('全景呈现远近层次，光影随环境自然变化。','A wide view shows layered depth and natural changes in light.')
        elif match('狐狸|动物|小猫|小狗|熊猫|兔子|fox|kitten|puppy',cue):
            add('毛发随动作轻轻起伏，四肢姿态自然。','Fur moves subtly with the natural body motion.')
        if not match(CAMERA,cue) and not end:
            if kind=='运动跟拍' or match('行走|走过|跑过|骑行|running|walking',cue):
                add('镜头平稳跟随主体，保持运动方向。','A smooth tracking shot follows the subject.')
            elif kind=='产品展示':add('镜头缓慢推近，焦点落在产品细节上。','A slow push in holds focus on product detail.')
            elif mode!='i2v' and not match('静止|不动|无人机|快切|延时',cue):
                add('镜头稳定，动作连续自然。','Steady framing with continuous natural motion.')
    if style!='plain' and not (look in ('3d','real') and style in ('anime','ink')):
        additions.append(e.STYLES[style])
    if look=='3d' and not match(r'3d|三维|渲染|blender|ue5|octane',cue):add('采用三维渲染，材质和光照保持一致。','3D render with consistent materials and lighting.')
    if look=='real' and not analysis['detailed'] and mode=='t2v' and style=='plain' and not match(REAL+'|写实|摄影|电影|动画|卡通|插画|素描|黏土|粘土|剪纸|水彩|pixel art|woodcut|watercolor|漫画|油画',cue):
        add('自然写实的摄影质感。','Natural photographic detail.')
    return text+(' '+' '.join(additions) if additions else '')

def clip_seconds(span):
    for n in LENGTHS:
        if span <= n + 1e-6:
            return n
    return None

def split_plan(text, info):
    """Recommend separate clips when one pass would drop or crush the script. Preview only."""
    timeline = info.get('timeline') or []
    length = float(info.get('script_seconds') or 0)
    rapid = any(re.search(r'甩镜|撞上|散落|捡起|滑出|塞进|蹲下|抢过|抛出|旋转|飞过|快速切|遮住镜头|纸页', s.get('action','')) for s in timeline)
    needed = bool(timeline) and (length > 12 or (len(timeline) >= 4 and rapid and length >= 8))
    if not needed:
        return dict(needed=False, clips=[], note='')
    masked = SPEECH.sub(lambda m: ' ' * len(m[0]), text)
    slots = list(INTERVAL.finditer(masked))
    preamble = text[:slots[0].start()].strip(' ，,。；;') if slots else ''
    preamble = DURATION.sub('', preamble, count=1).strip(' ，,。；;')
    clips = []
    for i, slot in enumerate(slots):
        start, end = map(float, slot.groups())
        action = text[slot.end(): slots[i + 1].start() if i + 1 < len(slots) else len(text)].strip(' ：:，,。；;】]\n')
        span = max(0.1, end - start)
        seconds = clip_seconds(span)
        scene = (preamble + '。') if preamble else ''
        prompt = f'{seconds}秒，{scene}0-{span:g}秒：{action}'.strip()
        clips.append(dict(index=i + 1, source_start=start, source_end=end, seconds=seconds or 12,
                          span=span, action=action.split('\n')[0][:100], prompt=prompt[:PROMPT_LIMIT],
                          fits=seconds is not None,
                          note='' if seconds and seconds == span else (
                              f'本段 {span:g} 秒，生成时使用 {seconds} 秒，多出的时间留给动作收住。' if seconds else '本段超过 12 秒，需要再拆。')))
    reason = ('剧本长于当前单次上限 12 秒，整段生成会压缩时间轴并提高动作密度。'
              if length > 12 else
              '同一条短片里连续出现遮挡、碰撞或手部道具，整段生成更容易漏动作或变形。')
    return dict(needed=True, reason=reason, clips=clips,
                note='以下分镜只供预览和逐段复制，不会自动提交，也不会产生费用。对白保持原文。')

def build(data):
    mode,sec=data.get('mode'),data.get('seconds')
    if data.get('provider')!='autodl' or mode not in ('t2v','i2v'):
        raise ValueError('镜头导演仅用于 AutoDL 的 LTX-2.5 视频。')
    if type(sec)!=int or sec not in LENGTHS:raise ValueError('视频时长无效。')
    opts=data.get('ltx',{})
    if not isinstance(opts,dict):raise ValueError('增强配置无效。')
    refs,end=assets(opts,mode)
    explicit=opts.get('look','auto')
    info=inspect(dict(data,look=explicit,hasEnd=bool(end)))
    raw=data.get('prompt','').strip() or (default_motion(opts) if mode=='i2v' else '')
    if not raw or len(raw)>PROMPT_LIMIT or re.search(r'[<>\x00-\x08\x0b-\x1f]',raw):raise ValueError(f'请填写 1～{PROMPT_LIMIT} 字的画面描述。')
    for tag in re.findall(r'@ref\d+',raw,re.I):
        if tag.lower() not in {'@ref'+str(r['id']) for r in refs}:raise ValueError(f'{tag} 没有对应素材，请添加参考或删除编号。')
    warnings=list(info['warnings'])
    if 'cfg' in opts:number(opts,'cfg',1,1,3.5)
    if opts.get('cfg',1)!=1:warnings.append('已将旧版引导强度自动恢复为蒸馏模型默认值。')
    if any(not r.get('image') for r in refs):warnings.append('没有图片的参考只使用文字描述。')
    raw,fit_notes=fit_script(raw,sec,data.get('level'),info)
    warnings.extend(fit_notes)
    if fit_notes:
        fitted=inspect(dict(data,prompt=raw,look=explicit,hasEnd=bool(end)))
        info=dict(info,timeline=fitted['timeline'])
        warnings.extend(w for w in fitted['warnings'] if w not in warnings and ('较密' in w or '过快' in w))
    if not fit_notes and info['seconds'] and sec!=info['seconds']:
        warnings.append(f'按已选时长 {sec} 秒生成，脚本建议 {info["seconds"]} 秒。')
    worker_text=raw
    if info['aspect'] and data.get('aspect') in FRAME_NAMES and info['aspect']!=data['aspect']:
        warnings.append('以手动画幅为准，已移除文字中的冲突画幅。')
        raw=''.join((RATIO.sub('',s) if i%2==0 else s) for i,s in enumerate(re.split('('+SPEECH.pattern+')',raw))).strip(' ，,')
    if not raw:raise ValueError('请补充画面内容。')
    look=info['look']
    style=data.get('style','plain')
    if style not in ('plain','film','product','ink','anime'):raise ValueError('画面风格无效。')
    positive=enrich(raw,info,mode,style,look,end)
    if explicit=='real' and not match('实拍|真人|写实',positive):positive+=' 写实摄影风格。'
    if refs:
        lines=[]
        for r in sorted(refs,key=lambda r:(r.get('slot')=='background',r.get('slot','text'))):
            label=r.get('slot','描述')
            lines.append(f"@ref{r['id']} ({label}) {ROLES[r['role']]} {r['desc']}".rstrip())
        positive='\n'.join(lines)+'\n'+positive
    # This reproduces the previous plain graph exactly for full scripts, down to
    # the separator before the empty style suffix. Single pass preserves voices.
    if positive==raw and style=='plain':positive+=' '
    if len(positive)>PROMPT_LIMIT:
        fallback=raw
        if refs:
            fallback='\n'.join(lines)+'\n'+raw
        if len(fallback)<=PROMPT_LIMIT:
            warnings.append(f'最终描述加上风格和镜头说明会超过 {PROMPT_LIMIT} 字，已只保留原文和参考说明，未改用户原意。')
            positive=fallback
        else:
            raise ValueError(f'最终送出的描述连同风格、镜头说明或参考说明超过 {PROMPT_LIMIT} 字，请精简剧本或参考描述。')
    options=dict(look=explicit,cfg=CFG,strength=number(opts,'strength',.6,.6,.9))
    part=dict(seconds=sec,positive=positive,shots=info['shots'])
    fitted_length=info.get('script_seconds') or 0
    if fit_notes and fitted_length and sec < fitted_length:
        warnings.append(f'整段生成会把 {fitted_length:g} 秒剧本压进 {sec} 秒，动作会更密。拆分预览可保留原来的动作间隔。')
    plan=dict(version=2,look=look,options=options,negative='low quality, blurry, distorted, deformed, flickering, unstable motion, ugly',
              parts=[part],refs=[{k:v for k,v in r.items() if k!='image'} for r in refs],
              end_frame=bool(end),steps=[8,3],warnings=list(dict.fromkeys(warnings)),analysis=info,worker_text=worker_text,
              split_plan=split_plan(data.get('prompt','').strip() or raw, info if info.get('timeline') else inspect(dict(data,prompt=data.get('prompt','')))),
              intelligence='local-rules')
    return plan,dict(references=refs,end_frame=end)
