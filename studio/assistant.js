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
   !state?.cloud?.[channel.value]?'尚未配置密钥。可在「配置密钥」中填写，或选本地模板。':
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
 function render(){
  log.replaceChildren();
  if(!project().rows.length){
   el('h3','从一句需求开始',log);
   el('p','说出主体、用途和希望保留的细节。可用「带入当前描述」修改工作台原文。',log);
  }
  for(const r of project().rows){
   const box=el('article','',log,r.role==='user'?'msg userMsg':'msg');
   el('small',r.name,box);el('p',r.text,box);
   for(const [i,s] of (r.shots||[]).entries()){
    const card=el('section','',box,'shotCard');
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
 }
 function offline(d){
  const movie=d.mode!=='t2i',split=d.action==='shots';
  const vary=d.action==='vary';
  const beats=split?['环境全景，建立空间与主光方向','中景跟随主体，保持动作连贯','细节特写，画面留白']:vary?['换一种构图，主体位置和光向与上一稿不同']:['主体明确，前后景有层次，柔和侧光'];
  if(split&&movie&&$('chatLength').value==='60')beats.splice(2,0,'近景呈现材质和表情','侧面机位承接前一动作','全景回到场景的空间关系');
  const shots=beats.map((b,i)=>{
   const seconds=!movie?0:!split?d.seconds:totalTime.value==='15'&&choice.provider!=='grok'?[4,6,4][i]:Number(totalTime.value)/beats.length;
   const rhythm=seconds<=4?'直接进入动作，固定机位，完成一个简短动作。':seconds<=8?'短暂建立画面，平稳推进，动作完成后停稳。':'先交代环境，主体动作逐渐展开，缓慢运镜，结尾自然停留。';
   return {title:split?(i===0?'开场':i===beats.length-1?'收尾':'主体 '+i):'构图稿',seconds,
    prompt:[d.fixed,d.brief,b,movie?'单镜 '+seconds+' 秒，保持外观一致。'+rhythm:'材质真实，边缘清晰。'].filter(Boolean).join('\n')};
  });
  const actual=shots.reduce((sum,s)=>sum+s.seconds,0);
  return {reply:vary?'本地模板的另一版，可直接修改。':split&&movie&&actual!==Number(totalTime.value)?'当前渠道仅支持偶数秒，已排为 '+actual+' 秒。':'根据当前设置整理的本地模板，可直接修改。',shots};
 }
 function lastBrief(){
  const typed=field.value.trim()||($('askBrief')&&$('askBrief').value.trim())||project().draft;
  if(typed)return typed;
  const last=[...project().rows].reverse().find(r=>r.role==='user');
  return last?.text||$('prompt').value.trim();
 }
 async function send(vary){
  if(pending)return;
  const p=project(),ch=channel.value,id=model.value.trim(),brief=vary?lastBrief():(field.value.trim()||($('askBrief')&&$('askBrief').value.trim())),local=ch==='offline';
  if(!brief)return note('请先输入创作需求。');
  if(!local&&(!state.cloud[ch]||!state.cloud.billing||!id))return note('请填写密钥、开启手动计费并选择对话模型。');
  if(local&&action.value==='talk'&&!vary)return note('本地模板不提供自由对话，请切换云端服务或选择整理提示词。');
  const historyRows=vary?p.rows.slice(-2):(!local&&$('chatContext').checked?p.rows.slice(-8):[]);
  const history=!local?historyRows.map(r=>({role:r.role,content:[r.text,...(r.shots||[]).map(s=>s.prompt)].join('\n').slice(0,2200)})):[];
  const data={channel:ch,model:id,mode:choice.mode,target:$('modelName').textContent,style:choice.style,aspect:choice.aspect,
    duration:durationRequest(),seconds:single()?selectedSeconds():0,action:vary?'vary':action.value,brief,fixed:fixed.value.trim(),history};
  if(!local&&!confirm('向 '+channel.selectedOptions[0].text+' / '+id+' 发送本次输入、锁定文字、生成设置和 '+history.length+' 条历史消息？\n不发送原图、视频、截图或其他项目。对话可能产生费用，生成另行确认。'))return;
  pending=true;note('正在整理…');if($('askStatus'))$('askStatus').textContent='正在整理…';
  const controls=[channel,model,book,field,fixed,action,timing,totalTime,$('chatModels'),$('chatKeys'),$('bringText'),$('chatGo'),$('chatVary'),$('chatDelete'),$('chatNew'),$('readModels'),$('askGo'),$('askVary'),$('askBrief')].filter(Boolean);
  controls.forEach(b=>b.disabled=true);log.inert=true;
  try{
   const answer=local?offline(data):await post('chat',{...data,accepted:true});
   if(data.seconds){
    if(!answer.shots.length&&answer.reply)answer.shots=[{title:'可编辑草稿',prompt:answer.reply}];
    const mismatch=answer.shots.some(s=>s.seconds&&s.seconds!==data.seconds);
    for(const s of answer.shots)s.seconds=data.seconds;
    if(mismatch)answer.reply+=' 本次按所选 '+data.seconds+' 秒应用，请核对模型写出的时间描述。';
   }
   p.rows.push({role:'user',name:'我 · '+data.target+(data.seconds?' · '+data.seconds+' 秒':''),text:brief},{role:'assistant',name:local?'本地模板':ch+' / '+id,text:answer.reply,shots:answer.shots});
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
  if(withText&&!pending)bring();else field.focus();
 }
 $('openChat').onclick=()=>open(false);$('promptAsk').onclick=()=>open(true);
})();
