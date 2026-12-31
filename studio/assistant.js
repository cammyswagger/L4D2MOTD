'use strict';
(()=>{
 const panel=$('chatPanel'),log=$('chatLog'),channel=$('chatProvider'),model=$('chatModel'),book=$('chatBook');
 const field=$('chatBrief'),fixed=$('chatFixed'),action=$('chatAction'),save=$('chatSave');
 const storeKey='zt.director.v2';
 const defaults={grok:'',openai:'',deepseek:'',offline:''};
 const fresh=name=>({name,rows:[],fixed:'',draft:''});
 let projects=[fresh('我的创作')],index=0,undo=[],pending=false,ids={...defaults},listed={};
 try{
  const data=JSON.parse(localStorage.getItem(storeKey));
  if(data?.projects?.length&&Array.isArray(data.projects)){
   projects=data.projects;index=Math.min(projects.length-1,data.index||0);save.checked=true;
   ids={...defaults,...(data.ids||{})};channel.value=data.channel in defaults?data.channel:'grok';
  }
 }catch{}
 const project=()=>projects[index];
 const el=(tag,content,parent,cls='')=>{
  const node=document.createElement(tag);node.textContent=content;node.className=cls;parent.append(node);return node;
 };
 function note(msg){$('chatStatus').textContent=msg}
 function persist(){
  if(!save.checked)return;
  try{localStorage.setItem(storeKey,JSON.stringify({projects,index,ids,channel:channel.value}))}
  catch{note('浏览器没有可用空间，本次修改只保留在当前页面。')}
 }
 const timing=$('chatSeconds'),totalTime=$('chatLength');
 const durations=()=>[...$('seconds').querySelectorAll('button[data-value]')]
  .filter(b=>!b.hidden&&!b.disabled).map(b=>Number(b.dataset.value));
 const single=()=>choice.mode!=='t2i'&&['write','revise'].includes(action.value);
 const selectedSeconds=()=>Number(timing.value||choice.seconds);
 function populateTiming(){
  const options=durations();
  const current=options.includes(Number(choice.seconds))?Number(choice.seconds):options[0];
  timing.replaceChildren(new Option('跟随工作台 · '+current+' 秒',''),
    ...options.map(n=>new Option(n+' 秒',String(n))));
  if(current!==Number(choice.seconds))timing.value=String(current);
 }
 function updateTarget(){
  const split=choice.mode!=='t2i'&&action.value==='shots';
  $('chatTiming').hidden=!single()&&!split;
  timing.hidden=!single();totalTime.hidden=!split;
  $('chatTimeLabel').textContent=split?'分镜总时长':'视频时长';
  $('chatTimeLabel').htmlFor=split?'chatLength':'chatSeconds';
  const suffix=split?' · 共 '+totalTime.value+' 秒':single()?' · '+selectedSeconds()+' 秒':'';
  $('chatTarget').textContent=$('modelName').textContent+' · '+titles[choice.mode]+suffix;
 }
 function durationRequest(){
  if(choice.mode==='t2i')return '图片';
  const allowed=durations().join('、');
  if(action.value==='shots')return '总时长 '+totalTime.value+' 秒。每镜可选 '+allowed+' 秒，无法精确相加时说明差额。';
  if(!single())return choice.seconds+' 秒单镜';
  return '本次单镜指定 '+selectedSeconds()+' 秒，优先于旧稿时长。只返回一张卡，seconds 必须为 '+selectedSeconds()+'，按此时长安排动作、运镜及台词节奏。';
 }
 function chooseModel(list){
  const saved=ids[channel.value]||'';
  if(saved&&(!list.length||list.includes(saved)))return saved;
  if(list.length)return list[0];
  return '';
 }
 function switchModel(){
  $('modelIds').replaceChildren();$('chatModels').hidden=true;
  const offline=channel.value==='offline';
  model.value=offline?'':chooseModel(listed[channel.value]||[]);
  model.hidden=$('readModels').hidden=offline;
  $('chatContext').checked=false;
  $('chatContext').disabled=offline;
  $('chatGo').textContent=offline?'整理描述':'发送';
  if($('askGo'))$('askGo').textContent=offline?'整理描述':'发送';
  note(offline?'本地规则模板 · 免费，不调用对话模型。':
   !state?.cloud?.[channel.value]?'尚未配置密钥。可在「配置密钥」中填写，或选本地技能。':
   model.value?'当前模型来自本机已保存选择或账号清单。可再读取清单或手填。':'请先读取模型清单或手填账号里实际可用的对话模型 ID。');
  persist();
  if(!offline&&state?.cloud?.[channel.value])readModelList(false);
 }
 channel.onchange=switchModel;
 model.oninput=()=>{ids[channel.value]=model.value.trim();$('chatContext').checked=false;persist()};
 $('chatModels').onchange=()=>{
  if($('chatModels').value){model.value=$('chatModels').value;model.oninput();note('已切换为 '+model.value+'，下一条消息生效。')}
 };
 async function readModelList(focus){
  const provider=channel.value;
  if(!state?.cloud?.[provider])return note('请先配置该渠道的密钥。');
  $('readModels').disabled=true;
  try{
   const r=await post('chat-models',{channel:provider});
   if(channel.value!==provider)return;
   listed[provider]=r.models||[];
   $('modelIds').replaceChildren(...listed[provider].map(id=>new Option(id,id)));
   $('chatModels').replaceChildren(new Option('从账号模型中选择…',''),...listed[provider].map(id=>new Option(id,id)));
   $('chatModels').hidden=!listed[provider].length;
   model.value=chooseModel(listed[provider]);
   model.oninput();
   if(!model.value)note('账号清单里没有可直接选用的对话模型，请手选或填写模型 ID。');
   else note('已读取 '+listed[provider].length+' 个候选 ID。当前使用 '+model.value+'。');
   if(focus){model.focus();model.select()}
  }catch(err){note(err.message)}finally{$('readModels').disabled=false}
 }
 $('readModels').onclick=()=>readModelList(true);
 $('chatKeys').onclick=()=>$('cloudSettings').click();
 $('cloudDialog').addEventListener('close',()=>{if(panel.open)switchModel()});
 function renderBooks(){
  book.replaceChildren(...projects.map((p,i)=>new Option(p.name,String(i))));
  book.value=String(index);fixed.value=project().fixed;field.value=project().draft;
  $('chatContext').checked=false;render();persist();
 }
 book.onchange=()=>{index=+book.value;renderBooks()};
 $('chatNew').onclick=()=>{
  const n=prompt('项目名称','创作 '+(projects.length+1))?.trim();
  if(!n)return;
  projects.push(fresh(n.slice(0,50)));index=projects.length-1;renderBooks();
 };
 $('chatRename').onclick=()=>{
  const n=prompt('项目名称',project().name)?.trim();if(n){project().name=n.slice(0,50);renderBooks()}
 };
 $('chatDelete').onclick=()=>{
  if(!confirm('移除本浏览器内该项目的对话和草稿？作品不会受到影响。'))return;
  projects.splice(index,1);if(!projects.length)projects.push(fresh('我的创作'));index=0;renderBooks();
 };
 save.onchange=()=>{
  if(save.checked)persist();
  else{
   if(!confirm('关闭保存并移除本浏览器中的对话存档？当前页面仍会保留对话。')){save.checked=true;return}
   localStorage.removeItem(storeKey);
  }
 };
 field.oninput=()=>{project().draft=field.value;persist()};
 fixed.oninput=()=>{project().fixed=fixed.value;persist()};
 function bring(){
  if(pending)return;
  if(field.value&&field.value!==$('prompt').value&&!confirm('用工作台描述替换输入草稿？'))return;
  field.value=$('prompt').value;field.oninput();field.focus();
 }
 action.onchange=timing.onchange=totalTime.onchange=updateTarget;
 $('bringText').onclick=bring;
 function fill(text,duration){
  if(!text.trim()||text.length>1024||/[<>]/.test(text))return note('请编辑为 1 到 1024 字，且不含尖括号。');
  undo.push({text:$('prompt').value,mode:choice.mode,seconds:choice.seconds,provider:choice.provider});
  if(undo.length>20)undo.shift();
  $('chatUndo').disabled=false;
  $('prompt').value=text;$('prompt').dispatchEvent(new Event('input'));
  const possible=[...$('seconds').children].some(b=>!b.hidden&&Number(b.dataset.value)===duration);
  if(duration&&possible&&choice.mode!=='t2i'){director.manual('seconds');setChoice('seconds',duration)}
  panel.close();$('prompt').focus();
  toast(duration&&!possible?'提示词已应用，该时长不可用，请核对画幅和时长。':'已应用，可在对话导演中撤销。未提交生成。');
 }
 $('chatUndo').onclick=()=>{
  const old=undo.at(-1);if(!old)return;
  if(old.mode!==choice.mode||old.provider!==choice.provider)return note('请先切回应用时的生成模式和渠道。');
  undo.pop();$('prompt').value=old.text;$('prompt').dispatchEvent(new Event('input'));
  setChoice('seconds',old.seconds);populateTiming();updateTarget();$('chatUndo').disabled=!undo.length;note('已恢复原描述和时长。');
 };
 function linked(s){
  if(s.asset==='none')return null;
  const match=s.asset?jobById(s.asset):state.jobs.find(j=>j.status==='done'&&j.seconds&&j.prompt===s.prompt.trim());
  return match?.status==='done'&&match.seconds?match:null;
 }
 function arrange(shots){
  const chosen=shots.map(s=>({job:linked(s),s})).filter(item=>item.job);
  if(!chosen.length)return note('请先在镜头卡下关联作品库中的视频。不会自动补拍。');
  if(!confirm('按分镜顺序带入 '+chosen.length+' 条视频，跳过 '+(shots.length-chosen.length)+' 条未关联镜头。将替换当前混剪草稿，可撤销。'))return;
  const timeline=chosen.map(({job,s})=>({ref:job.id,start:0,count:Math.round(24*Math.min(job.seconds,s.seconds||job.seconds)),x:50,y:50,reason:'分镜 · '+s.title}));
  const len=timeline.reduce((n,c)=>n+c.count,0)/24;
  if(len>60)return note('已关联的片段合计超过 60 秒，请减少关联镜头。');
  panel.close();
  window.openMontage({mix:{cuts:timeline,template:'cinema',fit:'contain',aspect:chosen[0].job.aspect,length:len<=15?15:len<=30?30:60,volume:22}});
 }
 const frames=new WeakMap();
 async function lastFrame(job){
  const v=document.createElement('video');
  v.muted=true;v.preload='auto';
  try{
   await new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>reject(Error('读取视频超时')),12000);
    v.onerror=()=>{clearTimeout(timer);reject(Error('视频无法读取'))};
    v.onloadedmetadata=()=>{v.currentTime=Math.max(0,v.duration-0.015)};
    v.onseeked=()=>{clearTimeout(timer);resolve()};
    v.src='/file/'+encodeURIComponent(job.file);
   });
   const c=document.createElement('canvas');c.width=v.videoWidth;c.height=v.videoHeight;
   c.getContext('2d').drawImage(v,0,0);
   return await new Promise(resolve=>c.toBlob(resolve,'image/png'));
  }finally{v.removeAttribute('src');v.load()}
 }
 function boardTools(card,s,previous,area){
  const head=card.querySelector('b');
  const frame=el('button','＋  添加首帧',card,'framePick');
  head.after(frame);
  const input=el('input','',card);input.type='file';input.hidden=true;input.accept='image/png,image/jpeg,image/webp';
  frame.onclick=()=>input.click();
  const bar=el('div','',card,'frameBar');frame.after(bar);
  if(s.lens){
   const guide=el('details','',card);
   const title=el('summary',s.lens+' · 选镜理由',guide);
   title.style.cssText='cursor:pointer;color:var(--lime);padding:6px 0;font-size:13px';
   el('p',s.why||'按本镜内容选择构图。',guide);
   head.after(guide);
  }
  const hint=el('small','',card,'boardHint');bar.after(hint);
  const showError=e=>hint.textContent=e.message;
  const remove=el('button','移除首帧',bar,'link');
  function paint(){
   const item=frames.get(s);remove.hidden=!item;
   if(!item){frame.textContent='＋  添加首帧';return}
   frame.replaceChildren();const pic=el('img','',frame);pic.alt='镜头首帧';pic.src=item.url;
   hint.textContent='首帧仅本次会话保留 · 点击可替换';
  }
  async function use(file){
   if(!file||!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>32*1024*1024)throw Error('需 32 MB 内 JPG、PNG 或 WebP');
   const bitmap=await createImageBitmap(file);bitmap.close();
   remove.onclick();frames.set(s,{file,url:URL.createObjectURL(file)});paint();
  }
  remove.onclick=()=>{if(frames.has(s))URL.revokeObjectURL(frames.get(s).url);frames.delete(s);hint.textContent='';paint()};
  input.onchange=()=>{use(input.files[0]).catch(showError);input.value=''};
  paint();
  const still=el('input','',card);still.placeholder='首帧构图 · 静态画面';still.value=s.still||'';still.oninput=()=>{s.still=still.value;persist()};hint.after(still);
  const end=el('input','',card);end.placeholder='结束动作 · 供下一镜接续';end.value=s.end||'';end.oninput=()=>{s.end=end.value;persist()};area.after(end);
  const editor=el('button','展开编辑 ↗',bar,'link');
  function zoom(){
   const d=el('dialog','',document.body,'shotZoom');
   const top=el('div','',d,'wbHead');el('b',head.textContent,top);
   el('button','完成',top,'quiet').onclick=()=>d.close();
   const marker=document.createComment('shot');card.before(marker);d.append(card);
   d.onclose=()=>{marker.replaceWith(card);d.remove()};
   d.showModal();area.focus();
  }
  editor.onclick=zoom;
  card.onclick=e=>{if(!card.closest('.shotZoom')&&[card,head,area].includes(e.target))zoom()};
  function leave(){card.closest('.shotZoom')?.close()}
  const apply=card.querySelector('.wbRow .quiet');
  const image=el('button','生图',bar,'quiet');
  image.onclick=()=>{
   const text=still.value.trim()||area.value.trim();
   if(!text||text.length>1024||/[<>]/.test(text))return showError(Error('请先精简首帧描述'));
   leave();setChoice('mode','t2i');fill(text,0);toast('已带入文生图，请核对后点击生成图片');
  };
  const images=(state?.jobs||[]).filter(j=>j.status==='done'&&!j.seconds&&j.file);
  if(images.length){
   const pick=el('select','',card);still.before(pick);pick.add(new Option('从作品库选择首帧',''));
   images.forEach((j,i)=>pick.add(new Option((j.prompt||j.file).slice(0,32),String(i))));
   pick.onchange=async()=>{if(pick.value!=='')try{await use(await (await fetch('/file/'+encodeURIComponent(images[pick.value].file))).blob())}catch(e){showError(e)}};
  }
  if(previous){
   el('button','接上镜动作',bar,'link').onclick=()=>{
    if(!previous.end?.trim())return showError(Error('请先填写上一镜的结束动作'));
    const start=previous.end.trim();
    if(area.value.includes(start)){hint.textContent="已包含上一镜结束动作";return}
    if(!area.value.startsWith(start)){area.value=start+' '+area.value;area.oninput()}
    hint.textContent='已引用上一镜结束动作，请核对衔接。';
   };
   el('button','取上镜尾帧',bar,'link').onclick=async()=>{
    try{
     if(!state?.jobs)throw Error('预览未连接视频库，可手动添加首帧');
     const j=linked(previous);if(!j)throw Error('请先在上一镜关联已生成的视频');
     await use(await lastFrame(j));
    }catch(e){showError(e)}
   };
  }
  apply.textContent='带入工作台';
  apply.onclick=async()=>{
   if(!area.value.trim()||area.value.length>1024||/[<>]/.test(area.value))return showError(Error('请输入 1–1024 字且不含尖括号'));
   const item=frames.get(s);
   if(item){
    const old=sourceImg;await loadSource(item.file);
    if(sourceImg===old)return showError(Error('首帧载入失败'));
   }else if(s.seconds)setChoice('mode','t2v');
   else setChoice('mode','t2i');
   leave();fill(area.value,s.seconds);
  };
  card.querySelector('.wbRow .link').addEventListener('click',leave);
 }
 function render(){
  log.replaceChildren();
  if(!project().rows.length){
   el('h3','从一句需求开始',log);
   el('p','说出主体、用途和希望保留的细节。可用「带入当前描述」修改工作台原文。',log);
  }
  for(const r of project().rows){
   const box=el('article','',log,r.role==='user'?'msg userMsg':'msg');
   el('small',r.name,box);el('p',r.text,box);
   const strip=el('div','',box,'shotStrip');
   for(const [i,s] of (r.shots||[]).entries()){
    const card=el('section','',strip,'shotCard');
    el('b',String(i+1).padStart(2,'0')+'  '+s.title+(s.seconds?' · '+s.seconds+' 秒':''),card);
    const area=el('textarea','',card);area.value=s.prompt;area.rows=4;area.setAttribute('aria-label','编辑镜头描述');
    const attach=el('select','',card);attach.setAttribute('aria-label','关联已有视频');
    attach.append(new Option('自动匹配相同描述的视频',''),new Option('跳过此镜头','none'));
    for(const j of state.jobs.filter(j=>j.status==='done'&&j.seconds))attach.append(new Option(j.id.slice(9,15)+' · '+j.prompt.slice(0,48),j.id));
    attach.value=s.asset||'';
    const badge=el('small','',card);
    function refreshLink(){const j=linked(s);badge.textContent=j?'已关联 '+j.id+' · '+j.seconds+' 秒':'待补镜头 · 可选已有作品'}
    attach.onchange=()=>{s.asset=attach.value;persist();refreshLink()};refreshLink();
    const row=el('div','',card,'wbRow'),len=el('small',area.value.length+' / 1024',row);
    area.oninput=()=>{s.prompt=area.value;len.textContent=s.prompt.length+' / 1024';refreshLink();persist()};
    el('button','再修改',row,'link').onclick=()=>{
     field.value=area.value;field.oninput();action.value='revise';
     timing.value=durations().includes(s.seconds)?String(s.seconds):'';
     updateTarget();field.focus();
    };
    el('button','复制',row,'link').onclick=async()=>{try{await navigator.clipboard.writeText(area.value);note('已复制')}catch{area.select()}};
    el('button','应用',row,'quiet').onclick=()=>fill(area.value,s.seconds);
    boardTools(card,s,r.shots[i-1],area);
   }
   if(r.shots?.length>1){
    const total=r.shots.reduce((n,c)=>n+c.seconds,0);
    el('small',r.shots.length+' 个镜头 · '+(total?total+' 秒 · ':'')+'逐镜应用，生成需分别确认',box);
    el('button','送到混剪',box,'quiet').onclick=()=>arrange(r.shots);
    el('button','下载分镜',box,'link').onclick=()=>downloadText('分镜.json',JSON.stringify(r.shots,null,2),'application/json');
   }else if(r.role==='assistant'&&!r.shots?.length){
    el('button','带入输入框',box,'link').onclick=()=>{field.value=r.text.slice(0,2400);field.oninput()};
   }
  }
  log.scrollTop=log.scrollHeight;
  if(log.lastElementChild?.querySelector('.shotCard'))log.scrollTop+=log.lastElementChild.getBoundingClientRect().top-log.getBoundingClientRect().top;
 }
 const skillKey='zt.skills.v1';
 let defaultsMD=[],prefs={};
 try{prefs=JSON.parse(localStorage.getItem(skillKey))||{}}catch{}
 function parseSkill(md){
  const m=md.trim().match(/^# ([^\n]{1,24})\n匹配：([^\n]+)\n本地：([^\n]+)\n+([\s\S]+)$/);
  if(!m||md.length>880||/[<>]/.test(md)||m[3].length>240||!m[4].trim())throw Error('格式应为 # 名称、匹配：关键词、本地：提示、正文，各占一行，最多 880 字。');
  return {name:m[1],words:m[2].split(/\s+/),local:m[3].split('/'),rule:m[4],md};
 }
 const ready=fetch('/skills.json').then(r=>r.json()).then(list=>{
  for(const raw of list){
   try{defaultsMD.push(parseSkill(raw.replace(/\r/g,'')))}catch{$('skillNote').textContent='已跳过格式错误的技能'}
  }
 }).catch(()=>{$('skillNote').textContent='内置技能未加载，请更新工作室并刷新。'});
 function catalog(){
  const map=new Map(defaultsMD.map(x=>[x.name,x]));
  for(const item of Object.values(prefs))if(item.md)map.set(item.name,parseSkill(item.md));
  return [...map.values()];
 }
 function selectSkills(d){
  const text=[d.brief,d.fixed,d.style].join(' ').toLowerCase();
  return catalog().filter(x=>{
   const mode=prefs[x.name]?.mode;
   if(mode==='off'||(d.mode==='t2i'&&['动作指导','声音设计','剪辑指导'].includes(x.name)))return false;
   return mode==='on'||(x.name==='分镜设计'&&d.action==='shots')||x.words.some(w=>w==='*'||text.includes(w.toLowerCase()));
  });
 }
 function keep(x,mode){
  prefs={...prefs,[x.name]:{name:x.name,md:x.md,mode}};
  try{localStorage.setItem(skillKey,JSON.stringify(prefs));$('skillNote').textContent='已保存 · '+x.name}
  catch{$('skillNote').textContent='仅本次生效，无法写入浏览器存储'}
 }
 function listSkills(){
  const box=$('skillList');box.replaceChildren();
  for(const x of catalog()){
   const row=el('div','',box,'wbRow'),toggle=el('button',x.name+'  ›',row,'link'),mode=el('select','',row);
   mode.setAttribute('aria-label',x.name);
   for(const [v,t] of [['auto','自动'],['on','常开'],['off','关闭']])mode.add(new Option(t,v));
   mode.value=prefs[x.name]?.mode||'auto';mode.onchange=()=>keep(x,mode.value);
   const editor=el('div','',box);editor.hidden=true;
   toggle.onclick=()=>editor.hidden=!editor.hidden;
   const area=el('textarea','',editor);area.value=x.md;area.rows=7;
   el('button','保存规则',editor,'quiet').onclick=()=>{
    try{
     const next=parseSkill(area.value);
     if(next.name!==x.name)throw Error('请保留技能名称，新技能请用导入。');
     Object.assign(x,next);keep(x,mode.value);editor.hidden=true;
    }catch(e){$('skillNote').textContent=e.message}
   };
  }
 }
 $('skillOpen').onclick=async()=>{await ready;listSkills();$('skillHub').showModal()};
 $('skillDone').onclick=()=>$('skillHub').close();
 $('skillReset').onclick=()=>{
  if(!confirm('清除技能编辑、导入和开关设置？'))return;
  prefs={};try{localStorage.removeItem(skillKey)}catch{}
  listSkills();$('skillNote').textContent='已恢复内置技能';
 };
 $('skillImport').onclick=()=>$('skillFile').click();
 $('skillFile').onchange=async e=>{
  const file=e.target.files[0];if(!file)return;
  try{
   if(file.size>8192)throw Error('文件过大');
   const x=parseSkill((await file.text()).replace(/\r/g,''));
   if(catalog().length>=20||catalog().some(s=>s.name===x.name))throw Error('技能已存在或已达 20 个上限');
   keep(x,'off');listSkills();
  }catch(err){$('skillNote').textContent=err.message}
  e.target.value='';
 };
 function schedule(total,n,allowed){
  let plans=new Map([[0,[]]]);
  const cost=a=>a.reduce((s,v)=>s+(v-total/n)**2,0);
  for(let i=0;i<n;i++){
   const next=new Map();
   for(const [sum,list] of plans)for(const v of allowed){
    const a=[...list,v],old=next.get(sum+v);
    if(!old||cost(a)<cost(old))next.set(sum+v,a);
   }
   plans=next;
  }
  return [...plans.values()].sort((a,b)=>{
   const delta=x=>x.reduce((s,v)=>s+v,0)-total;
   return Math.abs(delta(a))-Math.abs(delta(b))||delta(b)-delta(a);
  })[0];
 }
 function finalPose(beat){
  return beat.replace(/走向([^，。；]+)/g,'停在$1前')
   .replace(/推开([^，。；]+)/g,'$1已经打开')
   .replace(/收起([^，。；]+)/g,'手里握着收好的$1')
   .replace(/回头望向/g,'侧身望着').replace(/站起身/g,'站稳');
 }
 // Framing, subject placement, camera behaviour, dramatic purpose.
 const lenses={
  space:['环境全景','平视，主体偏居一侧，保留周围空间','固定机位','先交代人与环境的距离，让观众看清接下来能往哪里走。'],
  lonely:['远景 · 留白','人物位于画面边缘，空旷环境占据大部分画幅','镜头停留','用环境的尺度压小人物，把孤独留给观众感受。'],
  pair:['双人中景','从两人侧面平视，保留彼此之间的间隙和双方视线','固定机位','让两人的距离与身体朝向交代关系，为后续正反打建立轴线。'],
  shoulder:['过肩近景','越过一人肩侧，前景肩线虚化，焦点落在对方脸上','在对话轴线同侧保持机位','借前景遮挡压缩空间，把注意力放在对方如何接住这句话。'],
  detail:['细节特写','贴近动作发生的位置，焦点锁定接触点，背景虚化','机位不动','让一个细微动作暴露情绪，或让关键线索被看见。'],
  face:['面部特写','与眼睛等高，视线方向保留少量空间，焦点落在眼睛','镜头停留在反应上','暂时排除环境干扰，让眼神和呼吸传递未说出口的话。'],
  threat:['背侧中近景','从人物背侧取景，画面一侧留出尚未揭示的空间','缓慢向前逼近','限制观众的视野，让画外的威胁保持未知。'],
  power:['低机位中景','从略低处仰拍，主体占据画面上部','稳定机位','用高度差强化逼近感与支配感。'],
  fragile:['高机位全景','从斜上方俯看，主体周围保留退路的边界','固定机位','让观众看清人物处境，突出无助与受困感。'],
  chase:['侧向全身景','从侧面看清步幅，运动方向前方留出空间','镜头与主体同向移动','保持行动方向可读，让速度与距离制造紧张。'],
  warm:['平视近景','平视取景，保留自然的视线空间与柔和背景','镜头轻缓靠近','缩短观众与人物的心理距离，保留亲近感。'],
  medium:['中景','平视，构图同时容纳主体与动作目标','稳定机位','让动作的起因和结果在同一个画面内可读。'],
  object:['产品近景','略偏正面，完整保留产品轮廓和标识','固定机位','先看清产品形态，避免细节抢走主体。']
 };
 function directLens(beat,d,i,n){
  const own=/过肩|大?特写|远景|全景|近景|中景|俯拍|仰拍|跟拍|固定镜头|固定机位|手持|运镜|推镜|拉镜|摇镜|一镜到底|close.up|wide shot/i;
  if(own.test(beat+' '+(d.fixed||''))||/全程|始终|一镜到底/.test(d.brief)&&own.test(d.brief))return null;
  const pair=/两人|二人|双方|对方|对峙|对视|争吵|争执|对话|交谈|质问|审讯|对坐/.test(d.brief);
  if(/指尖|手指|握紧|攥紧|扳机|钥匙|门把手|按下|握住|手心|表盘|纹理|水滴/.test(beat))return 'detail';
  if(/泪|瞳孔|眼神|眼眶|嘴唇|咬牙|屏息|愣住|沉默|回头|表情|震惊|强忍/.test(beat))return 'face';
  if(/追逐|狂奔|飞奔|奔跑|冲刺|疾驰|逃跑/.test(beat))return 'chase';
  if(/蜷缩|无助|被困|瘫坐|无路可退/.test(beat))return 'fragile';
  if(/居高临下|威逼|步步紧逼|压迫|逼近对方/.test(beat))return 'power';
  if(/孤独|独自|孤单|落寞|空无一人/.test(beat))return 'lonely';
  if(pair&&/质问|追问|反问|回答|审讯|逼问|说[道：]|低声|对话|对峙|争吵/.test(beat))return 'shoulder';
  if(/恐惧|紧张|悬疑|身后|脚步声|不安|潜入|警觉|跟踪/.test(beat))return 'threat';
  if(/拥抱|依偎|温柔|微笑|安慰|重逢/.test(beat))return 'warm';
  if(/产品|商品|香水|包装/.test(beat))return 'object';
  if(pair&&/两人|对坐|相对|对视|面对面/.test(beat))return 'pair';
  return i===0&&n>1?'space':'medium';
 }
 function lensPlan(key,mode,seconds){
  if(!key)return {};
  const [lens,frame,move,why]=lenses[key];
  const motion=seconds<=3&&/缓慢|轻缓/.test(move)?'保持机位':move;
  const direction=mode==='i2v'?'沿用首帧构图，'+motion:mode==='t2i'?lens+'，'+frame:lens+'，'+frame+'，'+motion;
  return {lens,why,direction,framing:lens+'，'+frame};
 }
 function offline(d,skills){
  const split=d.action==='shots',movie=d.mode!=='t2i';
  const n=split?(movie&&d.total===60?6:3):1;
  const times=split&&movie?schedule(d.total,n,d.allowed):Array(n).fill(d.seconds||0);
  const scenes=d.brief.split(/[；。\n]+/).map(x=>x.trim()).filter(Boolean);
  const shots=times.map((seconds,i)=>{
   const phase=i===0?0:i===n-1?2:1;
   const enabled=skills.some(x=>x.name==='摄影指导');
   if(movie&&(d.ltx||split&&enabled)){
    const parts=scenes.length===1?d.brief.split(/[，,；。]+/).filter(Boolean):scenes;
    const cut=k=>Math.ceil(k*parts.length/n);
    const group=parts.slice(cut(i),cut(i+1));
    const beat=group.join('，')||(i===0?'主体保持起始姿态':i===n-1?'主体动作放缓，停在结束姿态':'主体沿原方向继续动作');
    const first=parts[0]||d.brief;
    const anchor=d.mode==='i2v'||i===0?'':first.split(/[，,]/)[0];
    const previous=i>0?finalPose(parts[cut(i)-1]||''):'';
    const clean=x=>x?.replace(/[。！；]+$/,'');
    const plan=lensPlan(enabled&&directLens(beat,d,i,n),d.mode,seconds);
    const camera=plan.direction;
    const detail=skills.find(x=>['商品摄影','灯光指导','美术指导'].includes(x.name));
    const lighting=d.mode==='t2v'&&detail?(detail.local[phase]||detail.local[0]):'';
    const extra=d.ltx?[]:skills.filter(x=>x!==detail&&!['摄影指导','质量审查','声音设计'].includes(x.name)).map(x=>x.local[phase]||x.local[0]);
    const sentences=[d.fixed,previous&&previous!==beat?'画面开始时，'+previous:'',beat,camera,lighting,...extra];
    return {...plan,title:'镜头 '+(i+1),seconds,still:[...new Set([d.fixed,plan.framing,anchor,previous||first].filter(Boolean))].join('，'),end:finalPose(group.at(-1)||beat),
      prompt:[...new Set(sentences.filter(Boolean).map(clean))].join('。')+'。'};
   }
   const notes=skills.filter(x=>!['质量审查','声音设计','摄影指导'].includes(x.name)).map(x=>
    x.local.length===1?x.local[0]:split?x.local[phase]||x.local[0]:x.local.join(''));
   const subject=split&&scenes.length===n?scenes[i]:d.brief;
   const plan=lensPlan(enabled&&directLens(subject,d,i,n),d.mode,seconds);
   const view=d.action==='vary'?'更换构图，将视觉中心移至画面三分线。':'';
   const mode=d.mode==='i2v'?'沿用首帧主体外形、背景与光向。':movie?'':'静态画面，强调构图与材质。';
   return {...plan,title:split?'镜头 '+(i+1):'构图稿',seconds,still:[plan.framing,subject].filter(Boolean).join('，'),end:movie?subject:'',prompt:[d.fixed,subject,plan.direction,mode,view,...notes].filter(Boolean).join('\n')};
  });
  return {reply:skills.find(x=>x.name==='声音设计')?.local.join('')||'',shots};
 }
 function audit(answer,d,skills){
  const notes=['技能 · '+(skills.map(x=>x.name).join(' / ')||'无')];
  if(d.action==='shots'&&d.mode!=='t2i'){
   const sum=answer.shots.reduce((s,x)=>s+x.seconds,0);
   notes.push('分镜 '+sum+' 秒'+(sum===d.total?'':'（目标 '+d.total+' 秒，差 '+Math.abs(sum-d.total)+' 秒，请剪辑时调整）'));
   if(answer.shots.some(s=>!d.allowed.includes(s.seconds)))notes.push('有镜头时长不受当前渠道支持，请调整。');
  }
  if(answer.shots.some(s=>s.prompt.length>1024||/[<>]/.test(s.prompt)))notes.push('有镜头超过 1024 字或含尖括号，应用前请修改。');
  if(d.fixed&&answer.shots.some(s=>!s.prompt.includes(d.fixed)))notes.push('请核对锁定文字。');
  answer.reply=[...notes,answer.reply].filter(Boolean).join('\n');
 }
 function lastBrief(){
  const typed=field.value.trim()||($('askBrief')&&$('askBrief').value.trim())||project().draft;
  if(typed)return typed;
  const last=[...project().rows].reverse().find(r=>r.role==='user');
  return last?.text||$('prompt').value.trim();
 }
 async function send(vary){
  await ready;
  if(pending)return;
  const p=project(),ch=channel.value,id=model.value.trim(),brief=vary?lastBrief():(field.value.trim()||($('askBrief')&&$('askBrief').value.trim())),local=ch==='offline';
  if(!brief)return note('请先输入创作需求。');
  if(!local&&(!state.cloud[ch]||!state.cloud.billing||!id))return note('请填写密钥、开启手动计费并选择对话模型。');
  if(local&&action.value==='talk'&&!vary)return note('本地技能不提供自由对话，请切换云端服务或选择整理提示词。');
  const historyRows=vary?p.rows.slice(-2):(!local&&$('chatContext').checked?p.rows.slice(-8):[]);
  const history=!local?historyRows.map(r=>({role:r.role,content:[r.text,...(r.shots||[]).map(s=>s.prompt)].join('\n').slice(0,2200)})):[];
  const data={channel:ch,model:id,mode:choice.mode,target:$('modelName').textContent,style:choice.style,aspect:choice.aspect,
    duration:durationRequest(),seconds:single()?selectedSeconds():0,action:vary?'vary':action.value,brief,fixed:fixed.value.trim(),history};
  data.ltx=choice.provider==='autodl'&&choice.mode!=='t2i';data.allowed=durations();data.total=Number(totalTime.value);
  const skills=selectSkills(data);
  data.cinematography=skills.some(x=>x.name==='摄影指导');
  data.skills=skills.map(x=>x.name+'：'+x.rule);
  if(!local&&!confirm('将附带以下技能规则：'+skills.map(x=>x.name).join('、')+'。\\n'+'向 '+channel.selectedOptions[0].text+' / '+id+' 发送本次输入、锁定文字、生成设置和 '+history.length+' 条历史消息？\n不发送原图、视频、截图或其他项目。对话可能产生费用，生成另行确认。'))return;
  pending=true;note('正在整理…');if($('askStatus'))$('askStatus').textContent='正在整理…';
  const controls=[$('newShot'),channel,model,book,field,fixed,action,timing,totalTime,$('chatModels'),$('chatKeys'),$('bringText'),$('chatGo'),$('chatVary'),$('chatDelete'),$('chatNew'),$('readModels'),$('askGo'),$('askVary'),$('askBrief')].filter(Boolean);
  controls.forEach(b=>b.disabled=true);log.inert=true;
  try{
   const answer=local?offline(data,skills):await post('chat',{...data,accepted:true});
   if(data.seconds){
    if(!answer.shots.length&&answer.reply)answer.shots=[{title:'可编辑草稿',prompt:answer.reply}];
    const mismatch=answer.shots.some(s=>s.seconds&&s.seconds!==data.seconds);
    for(const s of answer.shots)s.seconds=data.seconds;
    if(mismatch)answer.reply+=' 本次按所选 '+data.seconds+' 秒应用，请核对模型写出的时间描述。';
   }
   audit(answer,data,skills);
   p.rows.push({role:'user',name:'我 · '+data.target+(data.seconds?' · '+data.seconds+' 秒':''),text:brief},{role:'assistant',name:local?'本地技能':ch+' / '+id,text:answer.reply,shots:answer.shots});
   if(field.value.trim()===brief){field.value='';p.draft=''}
   if($('askBrief')&&$('askBrief').value.trim()===brief)$('askBrief').value='';
   render();renderAsk(answer);persist();note('可编辑镜头卡后应用，不会自动提交。');
   if($('askStatus'))$('askStatus').textContent='已给出文字稿，点应用才会填入工作台。';
  }catch(err){note(err.message);if($('askStatus'))$('askStatus').textContent=err.message}
  finally{pending=false;log.inert=false;controls.forEach(b=>b.disabled=false)}
 }
 function renderAsk(answer){
  const box=$('askResult');if(!box)return;
  box.replaceChildren();
  if(!answer)return;
  el('p',answer.reply||'',box);
  for(const s of answer.shots||[]){
   const card=el('section','',box,'shotCard');
   el('b',s.title+(s.seconds?' · '+s.seconds+' 秒':''),card);
   const area=el('textarea','',card);area.value=s.prompt;area.rows=4;
   el('button','应用',card,'quiet').onclick=()=>fill(area.value,s.seconds);
  }
 }
 function toggleAsk(show){
  const side=$('askSidebar');if(!side)return;
  side.hidden=!show;document.body.classList.toggle('ask-open',show);
  if(show){
   if(!pending){switchModel();populateTiming()}
   if(!$('askBrief').value)$('askBrief').value=field.value||$('prompt').value;
   $('askBrief').focus();
  }
 }
 $('newShot').onclick=()=>{
  if(pending)return;
  const rows=project().rows;
  if(!rows.at(-1)?.shots?.length)rows.push({role:'assistant',name:'分镜画布',text:'手动镜头',shots:[]});
  const shots=rows.at(-1).shots;
  shots.push({title:'自定义镜头',seconds:choice.mode==='t2i'?0:selectedSeconds(),prompt:field.value.trim()});
  render();persist();const strip=log.querySelector('.msg:last-child .shotStrip');strip.scrollLeft=strip.scrollWidth;
 };
 $('chatGo').onclick=()=>send(false);
 $('chatVary').onclick=()=>send(true);
 if($('askGo'))$('askGo').onclick=()=>{field.value=$('askBrief').value;send(false)};
 if($('askVary'))$('askVary').onclick=()=>{field.value=$('askBrief').value||lastBrief();send(true)};
 if($('askClose'))$('askClose').onclick=()=>toggleAsk(false);
 if($('askDirector'))$('askDirector').onclick=()=>toggleAsk($('askSidebar').hidden);
 field.onkeydown=ev=>{if(ev.ctrlKey&&ev.key==='Enter'){ev.preventDefault();send(false)}};
 function open(withText){
  if(!state?.tools_ready)return toast('请重启工作室以加载新版服务');
  if(!pending){switchModel();renderBooks();populateTiming()}
  updateTarget();panel.showModal();log.scrollTop=log.scrollHeight;
  if(withText&&!pending)bring();else if(!project().rows.length&&!matchMedia('(max-width:760px)').matches)field.focus();
 }
 $('openChat').onclick=()=>open(false);$('promptAsk').onclick=()=>open(true);
})();
