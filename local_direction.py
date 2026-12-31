"""Small offline composition hints, without an external LLM or prompt uploads."""
import re

def has(pattern,text):
    return bool(re.search(pattern,text,re.I))

def direct(text,style='plain',enabled=True,video=False):
    text=text.strip()
    # Preserve detailed briefs, dialogue, typography and user-provided storyboards.
    if not enabled or len(text)>220 or len(re.findall(r'[\u3400-\u9fff]',text))>70 or has(
            r'["“「」”]|台词|对白|字幕|文案|海报|排版|写着|文字|标题|typography|poster|[0-9]\s*[-至]\s*[0-9]',text):
        return text
    cn=has(r'[\u3400-\u9fff]',text)
    hints=[]
    def add(a,b):hints.append(a if cn else b)
    animal=has(r'狐狸|赤狐|小猫|小狗|熊猫|兔子|松鼠|雪豹|fox\b|kitten|puppy|squirrel|panda',text)
    product=style=='product' or has(r'商品|产品|腕表|香水|茶具|酒瓶|一瓶|耳机|product|perfume|bottle',text)
    portrait=has(r'人像|面部|肖像|演员|女孩|男孩|女人|男人|女性|男性|女士|男士|女生|男生|侧脸|人脸|portrait|face\b',text)
    group=has(r'两名|两位|两个|二人|两人|多人|学生',text)
    landscape=has(r'山谷|风景|云海|山脉|日出|日落|海岸|landscape|seascape|mountains',text)
    if not has('虚焦|剪影|抽象|模糊|blurred subject|silhouette|abstract',text):
        if animal:add('焦点落在双眼，保留眼神光和细小毛发。','Focus on the eyes, with subtle catchlights and fine strands of fur.')
        elif product:add('主体轮廓完整，边缘清晰，表面材质和反射自然。','Keep the product fully in frame with defined edges and natural surface reflections.')
        elif portrait or group:add('眼神清晰，神态自然，面部细节柔和。','Sharp eyes, a relaxed expression and subtle facial detail.')
        elif landscape:add('前景、中景和远景有清晰的空间层次。','Distinct foreground, middle distance and horizon.')
        elif not has('构图|composition|拼贴|图标|logo',text):add('构图简洁，主体与背景层次分明。','Clear composition with separation between subject and background.')
    if not has('光|灯|阴影|暗|夜|反射|日出|日落|light|shadow|sunset|night|dark|水墨|手绘|动漫|剪纸|anime|flat',text) and style=='plain':
        add('柔和的侧光保留明暗细节。','Soft side lighting preserves highlight and shadow detail.')
    if video and group and not has('保持各自|不要互相遮挡|identity',text):
        add('每个人保持各自的面容和服装，动作不要互相遮挡。','Each person keeps a distinct face and outfit, without covering one another.')
    if video and not has('镜头|运镜|机位|环绕|跟拍|摇摄|推近|航拍|camera|tracking|dolly|pan |orbit|shot',text):
        add('镜头平稳，动作保持连贯。','Steady camera and continuous movement.')
    return text+(' '+' '.join(hints) if hints else '')

def prepare(data):
    import engine as e
    mode=data.get('mode')
    style=data.get('style')
    provider=data.get('provider') or 'local'
    level=data.get('level') or 'normal'
    limit=e.prompt_limit(provider, mode, style, level)
    if (mode not in ('t2v','t2i','i2v') or style not in ('plain','film','product','anime','ink')
            or not isinstance(data.get('prompt'),str) or not 0<len(data['prompt'].strip())<=limit
            or re.search(r'[<>\x00-\x08\x0b-\x1f]',data['prompt'])):
        raise ValueError(f'请检查画面描述和风格，描述应为 1 到 {limit} 字。')
    guided=mode=='t2v' and data.get('keyframe') is True
    assist=data.get('compose') is True
    prompt=data['prompt'].strip()
    extra=dict(compose=assist,keyframe=guided)
    if guided:
        first=data.get('still_prompt','')
        still=e.still_prompt_limit(style)
        if not isinstance(first,str) or len(first)>still or re.search(r'[<>\x00-\x08\x0b-\x1f]',first):
            raise ValueError(f'首帧描述最多 {still} 字，请移除尖括号及控制符。')
        extra['still_prompt']=first.strip()
        extra['frame_text']=direct(first.strip() or prompt,data['style'],assist)
    extra['render_text']=direct(prompt,data['style'],assist,mode=='t2v') if mode!='i2v' else prompt
    return extra
