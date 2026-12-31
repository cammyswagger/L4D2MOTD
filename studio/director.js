
'use strict';
const director=(()=>{
 const el=id=>document.getElementById(id);
 const on=el('ltxOn'),look=el('ltxLook'),strength=el('ltxStrength');
 const roles={character:'角色',scene:'场景',prop:'道具'};
 const looks={real:'真人写实','3d':'3D 渲染',other:'原画风'};
 const frames={wide:'横屏 16:9',tall:'竖屏 9:16',square:'方形 1:1'};
 const active=()=>choice.provider==='autodl'&&choice.mode!=='t2i';
 const enabled=()=>active()&&on.checked;
 const hasEnd=()=>enabled()&&choice.mode==='i2v'&&!!end;
 const imageCount=()=>refs.filter(r=>r.image).length;
 const settings=()=>enabled()?{look:look.value,strength:+strength.value,
     references:refs.map(r=>({...r})),end_frame:hasEnd()?end:''}:false;
 let refs=[],next=1,end='',reading=0,revision=0,restoring=false;
 let latest=null,timer=null,desired='',requestNo=0,applying=false,preparing=false;
 const locks=new Set(),before={};
 const locked=id=>active()&&locks.has(id);
 function manual(id){
  if(!active()||!['aspect','seconds'].includes(id))return;
  locks.add(id);delete before[id];
 }
 function enter(){desired='';latest=null}
 function view(){
  el('ltxPanel').hidden=!active();
  el('ltxControls').hidden=!enabled();
  el('ltxStatus').textContent=on.checked?'自动':'已关闭';
  if(!active()){clearTimeout(timer);desired='';el('prompt').placeholder=choice.mode==='i2v'?'描述主体动作和镜头移动…':'描述主体、动作、场景和光线…';return}
  const still=choice.mode==='i2v';
  if(!restoring&&el('prompt').value===samples[choice.mode][0]&&!draftTouched[choice.mode]){
   el('prompt').value='';drafts[choice.mode]='';
  }
  el('prompt').placeholder=still&&enabled()?'可留空。想指定动作，可以写“慢慢回头，微风吹动头发”':
       '写一句想法，或粘贴带时间和台词的剧本…';
  el('ltxCount').textContent=(refs.length?refs.length+' 个参考':'选填')+(hasEnd()?' · 含尾帧':'');
  el('ltxDetailsTitle').textContent=still?'参考图、尾帧与画风':'参考图与画风';
  el('ltxEndBox').hidden=!still;
  el('ltxWeight').hidden=!imageCount();
  el('ltxClearRefs').hidden=!refs.length;
  for(const b of document.querySelectorAll('.ltxAdd button,#ltxText'))b.disabled=refs.length>=5;
  strength.nextElementSibling.value=Number(strength.value).toFixed(2);
  el('ltxReset').hidden=!locks.size&&look.value==='auto'&&strength.value==='0.6';
  if(enabled())describe(latest);
  schedule();
 }
 const draftTouched={};
 const starters=[
  '12秒，竖屏9:16，午后的咖啡店，两位朋友隔桌交谈，普通话对白。\n0-3秒：窗边的女生轻声问：“明天还去吗？”\n3-6秒：男生抬起头，笑着说：“车票都买好了。”\n6-9秒：女生惊喜地问：“几点出发？”\n9-12秒：男生指了指手表，说：“日出之前。”',
  '6秒产品广告，一瓶琥珀色香水置于深灰色石台，清晨的阳光穿过瓶身，镜头缓慢推近，玻璃边缘的细小水珠向下滑落。',
  '8秒横屏，晨曦中的山谷，薄雾沿着山脊流动，航拍镜头平稳向前，露出远方的湖面。'
 ];
 el('ltxExamples').querySelectorAll('button').forEach((b,i)=>b.onclick=()=>{
  const input=el('prompt');if(input.value.trim())return;
  input.value=starters[i];input.dispatchEvent(new Event('input'));input.focus();
 });
 el('prompt').addEventListener('input',()=>{draftTouched[choice.mode]=true});
 function describe(info){
  const empty=!el('prompt').value.trim();
  const still=choice.mode==='i2v';
  el('ltxExamples').hidden=!!(still||!empty);
  el('ltxPreview').hidden=!!(!still&&empty);
  const kind=empty&&!still?'智能识别':info?.kind||'自动匹配';
  const slot=el('ltxBar');
  const timeline=info?.timeline||[];
  el('ltxKind').textContent=kind;
  el('ltxTimeline').textContent=choice.seconds+' 秒 · '+frames[choice.aspect];
  let tip='写一句想法，自动补足镜头和动作。';
  if(empty)tip=still?'只放一张首帧就能生成，动作描述可以留空。':'写一句想法或粘贴剧本，自动匹配时长和画幅。';
  else if(info?.detailed)tip=(timeline.length?timeline.length+' 个时间段 · ':'')+
      (info.quotes?info.quotes+' 句对白 · ':'')+'保留原文，全片一次生成。';
  else if(hasEnd())tip='让首帧自然过渡到尾帧，保持动作连贯。';
  else if(still)tip='保留原图构图和主体，只补充必要的动作。';
  else if(info?.dialogue)tip='保留台词，补充说话时的表情和口型。';
  else if(kind==='产品展示')tip='突出产品材质与细节，已有运镜优先。';
  if(refs.length)tip+=' 已关联 '+refs.length+' 个参考。';
  el('ltxTip').textContent=tip;
  slot.hidden=timeline.length<2||timeline.length>8;
  slot.replaceChildren();
  if(!slot.hidden)for(const beat of timeline){
   const span=document.createElement('span');
   span.style.flex=String(Math.max(1,beat.end-beat.start));
   span.textContent=beat.start+'–'+beat.end+'s';span.title=beat.action;
   slot.append(span);
  }
  const warnings=[...(info?.warnings||[])];
  if(info?.script_seconds&&info.script_seconds!==+choice.seconds&&info.timeline?.length){
   warnings.push('分镜时间将按 '+choice.seconds+' 秒调整，原文保留。点「查看方案」核对新时间。');
  }
  if(info?.split_plan?.needed)warnings.push(info.split_plan.reason+' 点「查看方案」可看拆分预览，不会自动提交。');
  if(info?.seconds&&+choice.seconds!==info.seconds&&locks.has('seconds'))warnings.push('已按手动时长生成方案，脚本建议 '+info.seconds+' 秒。');
  if(info?.aspect&&choice.aspect!==info.aspect&&locks.has('aspect'))warnings.push('已保留手动画幅，脚本为'+frames[info.aspect]+'。');
  el('ltxAlert').hidden=!warnings.length;
  el('ltxAlert').textContent=warnings.join(' ');
 }
 const analysisInput=()=>JSON.stringify({mode:choice.mode,style:choice.style,prompt:el('prompt').value.trim(),look:look.value,hasEnd:hasEnd()});
 function schedule(){
  if(applying||restoring||!enabled()||!state?.key)return;
  const key=analysisInput();
  if(desired===key)return;
  desired=key;clearTimeout(timer);latest=null;
  describe(null);
  timer=setTimeout(()=>analyze(key).catch(()=>{desired=''}),260);
 }
 async function analyze(key){
  const id=++requestNo;
  const plan=await post('ltx-assist',JSON.parse(key));
  if(id!==requestNo||!enabled()||key!==analysisInput()||restoring)return false;
  latest=plan;desired=key;applying=true;
  try{
   for(const id of ['seconds','aspect']){
    if(locked(id))continue;
    const target=plan[id];
    if(target&&!before[id])before[id]=choice[id];
    const value=target||before[id];
    if(!target)delete before[id];
    if(value&&choice[id]!==String(value))setChoice(id,String(value));
   }
   describe(plan);
  }finally{applying=false}
  return true;
 }
 async function prepare(){
  if(!enabled())return;
  if(reading||preparing)throw Error('正在准备参考资料，请稍后再试。');
  clearTimeout(timer);
  const key=analysisInput();
  if(latest&&desired===key)return;
  preparing=true;
  try{if(!await analyze(key))throw Error('设置刚刚更新，请再点一次。')}
  finally{preparing=false}
 }
 el('ltxReset').onclick=()=>{
  locks.clear();look.value='auto';strength.value='.6';desired='';latest=null;
  setChoice('seconds','4');
  view();toast('已恢复自动匹配，参考素材保留');
 };
 function imageAspect(value){
  if(enabled()){delete before.aspect;desired=''}
  if(!locked('aspect'))setChoice('aspect',value);
 }
 function confirmation(){
  if(!enabled())return '';
  const adjust=latest?.script_seconds&&latest.script_seconds!==+choice.seconds&&latest.timeline?.length;
  const split=latest?.split_plan?.needed?' 剧本更适合拆成 '+latest.split_plan.clips.length+' 段分别生成；这次仍只提交当前这一条。':'';
  return '本次为'+frames[choice.aspect]+'，'+choice.seconds+' 秒，整段生成。'+(adjust?'分镜会按所选时长适配，建议先查看方案。':'')+split;
 }
 function notice(){
  let txt=choice.mode==='i2v'?'、首帧':'';
  if(enabled()&&refs.length)txt+='、参考描述及 '+imageCount()+' 张参考图';
  if(hasEnd())txt+='、尾帧';
  return txt;
 }
 function matches(j){
  return enabled()?((j.ltx?.version===2&&j.ltx.msr===imageCount()&&j.ltx.end===hasEnd())||
    (!j.ltx&&!imageCount()&&!hasEnd())):!j.ltx;
 }
 function pick(target,addNew=false){
  const input=document.createElement('input');
  input.type='file';input.accept='image/png,image/jpeg,image/webp';
  input.onchange=()=>{if(input.files[0])read(input.files[0],target,addNew)};
  input.click();
 }
 async function read(file,target,addNew=false){
  let bitmap;
  const rev=revision;
  try{
   reading++;
   if(!/^image\/(png|jpeg|webp)$/.test(file.type)||file.size>32*1024*1024)throw Error('请使用 32 MB 内的 JPG、PNG 或 WebP 图片。');
   bitmap=await createImageBitmap(file,{imageOrientation:'from-image'});
   if(rev!==revision)return;
   const scale=Math.min(1,(target?768:1920)/Math.max(bitmap.width,bitmap.height));
   const canvas=document.createElement('canvas');
   canvas.width=Math.max(1,Math.round(bitmap.width*scale));
   canvas.height=Math.max(1,Math.round(bitmap.height*scale));
   const ctx=canvas.getContext('2d',{alpha:false});
   ctx.fillStyle='white';ctx.fillRect(0,0,canvas.width,canvas.height);
   ctx.imageSmoothingQuality='high';ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);
   let image=canvas.toDataURL('image/jpeg',.91);
   if(image.length>1950000)image=canvas.toDataURL('image/jpeg',.77);
   if(image.length>1950000)throw Error('图片压缩后仍过大，请减小尺寸。');
   if(target){
    target.image=image;
    if(addNew&&refs.length<5)refs.push(target);
   }else end=image;
   render();
  }catch(err){toast(err.message||'图片读取失败')}finally{bitmap?.close();reading--}
 }
 function acceptDrop(node,target){
  node.ondragover=ev=>{ev.preventDefault();ev.stopPropagation()};
  node.ondrop=ev=>{ev.stopPropagation();ev.preventDefault();el('drop').classList.remove('over');if(ev.dataTransfer.files[0])read(ev.dataTransfer.files[0],target)};
  node.onpaste=ev=>{const f=ev.clipboardData.files[0];if(f){ev.stopPropagation();ev.preventDefault();read(f,target)}};
 }
 function render(){
  const list=el('ltxList');list.replaceChildren();
  for(const r of refs){
   const tag='@ref'+r.id,label=roles[r.role];
   const node=document.createElement('div');node.className='ltxRef';
   const pic=document.createElement('button');pic.className='ltxImage';
   pic.title='点击、拖放或粘贴图片';pic.setAttribute('aria-label',tag+' '+label+'图片');
   pic.onclick=()=>pick(r);
   if(r.image){
    const img=new Image();img.src=r.image;img.alt=tag;pic.append(img);
   }else pic.textContent='＋图';
   const text=document.createElement('div');
   const insert=document.createElement('button');insert.textContent=tag+' 插入编号';insert.title='插入到画面描述';
   insert.onclick=()=>{
    const p=el('prompt');
    const limit=p.maxLength>0?p.maxLength:1024;
    if(p.value.length+tag.length+1>limit)return toast('描述长度已达上限');
    p.setRangeText(tag+' ',p.selectionStart,p.selectionEnd,'end');p.focus();count();
   };
   const desc=document.createElement('input');desc.type='text';desc.maxLength=100;
   desc.value=r.desc;desc.setAttribute('aria-label',tag+' 描述');
   desc.placeholder={character:'五官、发型、服饰',scene:'环境、光影、色调',prop:'外形、材质、颜色'}[r.role];
   desc.oninput=()=>r.desc=desc.value;
   const select=document.createElement('select');select.setAttribute('aria-label',tag+' 类型');
   for(const [v,l] of Object.entries(roles))select.add(new Option(l,v));
   select.value=r.role;select.onchange=()=>{r.role=select.value;render()};
   text.append(select,insert,desc);
   const remove=document.createElement('button');remove.textContent='×';remove.title='移除 '+tag;
   remove.onclick=()=>{refs=refs.filter(x=>x!==r);render()};
   node.append(pic,text,remove);acceptDrop(node,r);list.append(node);
  }
  el('ltxEnd').hidden=el('ltxEndClear').hidden=!end;
  if(end)el('ltxEnd').src=end;else el('ltxEnd').removeAttribute('src');
  el('ltxEndPick').querySelector('span').textContent=end?'更换尾帧' :'＋ 选择结束画面';
  view();costView();
 }

 function add(role,withImage){
  if(refs.length>=5)return;
  if(next>99)return toast('请先清空参考，再重新添加。');
  const r={id:next++,role,desc:''};
  if(withImage)pick(r,true);
  else {refs.push(r);render();el('ltxList').lastElementChild.querySelector('input').focus()}
 }
 for(const b of document.querySelectorAll('.ltxAdd button'))b.onclick=()=>add(b.dataset.role,true);
 el('ltxText').onclick=()=>add('character',false);
 el('ltxClearRefs').onclick=()=>{refs=[];next=1;revision++;render()};
 el('ltxEndPick').onclick=()=>pick(null);
 acceptDrop(el('ltxEndPick'),null);
 el('ltxEndClear').onclick=()=>{end='';render()};
 for(const input of [on,look,strength])input.oninput=()=>{if(input===on)enter();view();costView()};
 async function restore(j){
  if(!active())return;
  revision++;requestNo++;reading++;restoring=true;
  refs=[];end='';next=1;on.checked=true;
  locks.clear();delete before.aspect;delete before.seconds;enter();
  try{
   const opts=j.ltx?await post('ltx-settings',{id:j.id}):{};
   look.value=opts.look||'auto';strength.value=opts.strength??.6;
   refs=opts.references||[];end=opts.end_frame||'';
   next=Math.max(0,...refs.map(r=>r.id))+1;
   el('ltxDetails').open=!!(refs.length||end);
   draftTouched[j.mode]=true;
  }finally{reading--;restoring=false;render()}
 }
 el('ltxPreview').onclick=async()=>{
  if(reading)return toast('请等待图片读取完成');
  const btn=el('ltxPreview');btn.disabled=true;
  try{
   await prepare();
   const plan=await post('ltx-preview',{...choice,seconds:+choice.seconds,prompt:el('prompt').value,ltx:settings()});
   const a=plan.analysis,result=el('ltxResult'),story=el('ltxStory');
   story.replaceChildren();result.replaceChildren();el('ltxRaw').open=false;
   el('ltxMeta').textContent=[a.kind,frames[choice.aspect],choice.seconds+' 秒一次生成',looks[plan.look]].join('  ·  ');
   const line=(parent,tag,txt,cls)=>{
    const node=document.createElement(tag);node.textContent=txt;if(cls)node.className=cls;
    parent.append(node);return node;
   };
   for(const w of plan.warnings)line(story,'p',w,'ltxWarn');
   if(a.timeline.length){
    line(story,'h3','时间安排');
    for(const shot of a.timeline){
     const row=line(story,'div','','ltxBeat');
     line(row,'b',shot.start+'–'+shot.end+' 秒');line(row,'span',shot.action);
    }
   }else{
    line(story,'h3',a.detailed?'保留原文':'镜头与动作');
    line(story,'p',plan.parts[0].positive.trim(),'ltxScript');
   }
   if(plan.refs.length){
    line(story,'h3','已关联素材');
    for(const r of plan.refs)line(story,'p','@ref'+r.id+' · '+roles[r.role]+' · '+(r.slot?'图片':'文字')+' '+r.desc);
   }
   if(plan.end_frame)line(story,'p','使用首帧与尾帧引导过渡。');
   if(plan.split_plan?.needed){
    line(story,'h3','建议拆分，不自动提交');
    line(story,'p',plan.split_plan.reason+' '+plan.split_plan.note);
    for(const clip of plan.split_plan.clips){
     const row=line(story,'div','','ltxBeat');
     line(row,'b','第 '+clip.index+' 段 · '+clip.seconds+' 秒');
     line(row,'span',clip.source_start+'–'+clip.source_end+' 秒原剧本\n'+clip.prompt+(clip.note?'\n'+clip.note:''));
    }
   }
   line(result,'pre',plan.parts[0].positive.trim());
   line(result,'small','本机规则分析，不是大语言模型。蒸馏模型 · 引导强度 1.0 · 原生采样 8 步，精修 3 步');
   el('ltxDialog').showModal();el('ltxDialog').scrollTop=0;
  }catch(err){toast(err.message)}finally{btn.disabled=false}
 };
 el('ltxCopy').onclick=async()=>{
  const b=el('ltxCopy');
  try{await navigator.clipboard.writeText(el('ltxResult').querySelector('pre').textContent);b.textContent='已复制'}
  catch{b.textContent='请手动选择文字'}
  setTimeout(()=>b.textContent='复制提示词',1800);
 };
 return {active,enabled,imageAspect,settings,notice,matches,view,restore,manual,locked,enter,schedule,prepare,confirmation,busy:()=>enabled()&&!!(reading||preparing)};
})();
