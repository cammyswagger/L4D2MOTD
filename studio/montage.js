'use strict';
(()=>{
 const panel=$('mixPanel'),player=$('mixPlayer'),list=$('mixTimeline'),pool=$('mixPool');
 const controls={template:'mixTemplate',aspect:'mixAspect',fit:'mixFit',length:'mixLength',volume:'mixVolume',
  mute:'mixMute',subtitles:'mixSub',all:'mixAll',ends:'mixEnds'};
 let refs=[],cuts=[],meta={},imports=[],music='',undo=[],waiting=false,loaded=false;
 const key='zt.mix.draft.2',mediaKey='zt.mix.media.2';
 const label=(id)=>imports.find(x=>x.ref===id)?.name||jobById(id)?.prompt||id;
 const frames=(id)=>meta[id]?.frames||imports.find(x=>x.ref===id)?.frames||Math.floor(Math.min(180,jobById(id)?.seconds||0)*24);
 const seconds=f=>+(f/24).toFixed(3);
 const count=()=>cuts.reduce((n,c)=>n+c.count,0);
 const message=t=>$('mixStatus').textContent=t;
 function make(tag,txt,parent,cls=''){
  const n=document.createElement(tag);n.className=cls;n.textContent=txt;parent.append(n);return n;
 }
 function btn(parent,text,handler,cls='link'){
  const b=make('button',text,parent,cls);b.type='button';b.onclick=handler;return b
 }
 function config(){
  const d={music};
  for(const [k,id] of Object.entries(controls)){
   const n=$(id);d[k]=n.type==='checkbox'?n.checked:['volume','length'].includes(k)?+n.value:n.value;
  }
  return d;
 }
 function payload(){return {...config(),refs,cuts}}
 function stash(){
  try{
   localStorage.setItem(key,JSON.stringify(payload()));
   localStorage.setItem(mediaKey,JSON.stringify(imports));
  }catch{message('浏览器空间不足，请下载清单。')}
 }
 function undoPoint(){
  undo.push(JSON.stringify(payload()));if(undo.length>32)undo.shift();
 }
 function clearPlayer(){
  player.pause();player.removeAttribute('src');player.load();
 }
 function change(fn){
  if(waiting)return;
  undoPoint();fn();draw();message('时间线已调整。渲染预览可查看最新画面与声音。');
 }
 function load(d){
  refs=[...new Set(d.refs||d.cuts.map(c=>c.ref))];cuts=d.cuts.map(c=>({...c}));music=d.music||'';
  for(const [k,id] of Object.entries(controls)){
   const n=$(id);
   if(n.type==='checkbox')n.checked=!!d[k];
   else if(d[k]!=null)n.value=d[k]
  }
  draw()
 }
 function select(ref,checked){
  if(checked&&refs.length>=12){message('最多选择 12 个视频。');drawPool();return}
  if(!checked&&cuts.some(c=>c.ref===ref)&&!confirm('这会移除时间线中来自该素材的镜头，保留源文件。')){drawPool();return}
  change(()=>{
   refs=checked?[...refs,ref]:refs.filter(x=>x!==ref);
   if(!checked)cuts=cuts.filter(x=>x.ref!==ref)
  });
  message('已选 '+refs.length+' 段。点「一键混剪」重新编排，或用素材右侧的 ＋ 手动添加。')
 }
 function add(ref){
  if(!refs.includes(ref)&&refs.length>=12)return message('最多选择 12 段。');
  const n=Math.min(frames(ref),24*4,1440-count());
  if(n<6||cuts.length>=48)return message('时间线已满或素材不可用。');
  change(()=>{if(!refs.includes(ref))refs.push(ref);cuts.push({ref,start:0,count:n,x:50,y:50,locked:false,reason:'手动添加',source_note:'',auth_note:''})})
 }
 function drawPool(){
  pool.replaceChildren();
  const query=$('mixFilter').value.toLowerCase();
  const library=state.jobs.filter(j=>j.status==='done'&&j.seconds).map(j=>j.id);
  const items=[...new Set([...refs,...imports.filter(m=>m.video).map(m=>m.ref),...library])];
  for(const ref of items){
   const name=label(ref),pos=refs.indexOf(ref);
   if(!(name+ref).toLowerCase().includes(query))continue;
   const box=make('div','',pool,'asset'+(pos<0?'':' picked'));
   const row=make('label','',box);
   const cb=make('input','',row);cb.type='checkbox';cb.checked=pos>=0;cb.onchange=()=>select(ref,cb.checked);
   if(library.includes(ref)){const img=make('img','',row);img.src='/file/'+ref+'.jpg';img.alt='';img.loading='lazy'}
   const text=make('span','',row);
   make('b',name.slice(0,55),text).title=name;
   make('small',(pos<0?'':'#'+(pos+1)+' · ')+(frames(ref)?seconds(frames(ref))+' 秒':'素材不在库中'),text);
   btn(box,'＋',()=>add(ref)).title='追加一个镜头';
  }
  if(!pool.childElementCount)make('p','未找到视频，可导入本机 MP4 或 MOV。',pool);
  $('mixPicked').textContent=refs.length+' / 12 段';
 }
 function number(parent,name,value,min,max,step,onchange){
  const row=make('label',name,parent),input=make('input','',row);
  Object.assign(input,{type:'number',value,min,max,step});
  input.onchange=()=>{if(input.value===''||!Number.isFinite(+input.value)){input.value=value;return}
   onchange(Math.max(min,Math.min(max,+input.value)))};
 }
 function viewSource(c){
  clearPlayer();
  if(c.ref.endsWith('.mov'))return message('MOV 片段请使用「渲染预览」查看。');
  player.src=(c.ref.includes('.')?'/mix-input/'+c.ref:'/file/'+c.ref+'.mp4')+'#t='+seconds(c.start)+','+seconds(c.start+c.count);
  player.play().catch(()=>message('浏览器暂时无法播放该素材，请用渲染预览。'));
  message('正在查看未裁切的源片段。成片效果请点「渲染预览」。')
 }
 function draw(){
  clearPlayer();drawPool();list.replaceChildren();$('mixStrip').replaceChildren();
  $('mixDuration').textContent=cuts.length+' 镜 · '+seconds(count())+' / '+config().length+' 秒';
  $('mixUndo').disabled=!undo.length;
  $('mixPreview').disabled=!cuts.length;
  $('mixMusicName').textContent=music?label(music):'原声 · 无配乐';
  $('mixRemoveMusic').hidden=!music;$('mixVol').textContent=$('mixVolume').value+'%';
  let cursor=0;
  cuts.forEach((c,i)=>{
   const box=make('article','',list,'cut'+(c.locked?' locked':''));
   const strip=btn($('mixStrip'),i+1,()=>box.scrollIntoView({block:'nearest'}),'block');
   strip.style.flexGrow=String(c.count);strip.title=label(c.ref)+' · '+seconds(c.count)+' 秒';
   const head=make('div','',box,'wbRow');
   btn(head,'▶ '+(i+1)+' · '+seconds(cursor)+'s',()=>viewSource(c));
   const sel=make('select','',head);sel.setAttribute('aria-label','替换第 '+(i+1)+' 镜');
   sel.replaceChildren(...refs.map(ref=>new Option(label(ref).slice(0,30),ref)));sel.value=c.ref;
   sel.disabled=!!c.locked;
   sel.onchange=()=>change(()=>{c.ref=sel.value;c.start=0;c.count=Math.min(frames(c.ref),c.count);c.reason='手动替换'});
   btn(head,c.locked?'已锁定':'锁定',()=>change(()=>{c.locked=!c.locked}));
   const inputs=make('div','',box,'cutInputs');
   const cap=frames(c.ref),free=1440-count()+c.count;
   number(inputs,'入点 / 秒',seconds(c.start),0,seconds(Math.max(0,cap-c.count)),'any',v=>change(()=>c.start=Math.round(v*24)));
   number(inputs,'长度 / 秒',seconds(c.count),.25,seconds(Math.min(free,cap-c.start)),'any',v=>change(()=>c.count=Math.round(v*24)));
   if(config().fit==='cover'){
    for(const k of ['x','y'])number(inputs,k==='x'?'横向 %':'纵向 %',c[k],0,100,1,v=>change(()=>c[k]=Math.round(v)));
   }
   for(const n of inputs.querySelectorAll('input'))n.disabled=!!c.locked;
   const actions=make('div','',box,'wbRow');
   make('small',c.reason||'已保存的镜头',actions);
   for(const [dir,title] of [[-1,'上移'],[1,'下移']]){
    const k=i+dir;
    btn(actions,title,()=>change(()=>{[cuts[i],cuts[k]]=[cuts[k],cuts[i]]})).disabled=!!c.locked||!cuts[k]||!!cuts[k].locked;
   }
   btn(actions,'移除',()=>change(()=>cuts.splice(i,1)),'link danger').disabled=!!c.locked;
   const notes=make('div','',box,'cutNotes');
   const sourceNote=make('input','',notes);sourceNote.type='text';sourceNote.maxLength=200;sourceNote.placeholder='来源备注，例如作品编号或素材名称';sourceNote.value=c.source_note||'';sourceNote.setAttribute('aria-label','第 '+(i+1)+' 镜来源备注');
   const authNote=make('input','',notes);authNote.type='text';authNote.maxLength=200;authNote.placeholder='使用授权备注，请自行填写，不会自动生成许可';authNote.value=c.auth_note||'';authNote.setAttribute('aria-label','第 '+(i+1)+' 镜授权备注');
   sourceNote.onchange=()=>change(()=>{c.source_note=sourceNote.value.trim()});
   authNote.onchange=()=>change(()=>{c.auth_note=authNote.value.trim()});
   sourceNote.disabled=authNote.disabled=!!c.locked;
   cursor+=c.count;
  });
  if(!cuts.length)make('p','勾选素材，自动选段或点击 ＋ 手工排片。',list);
  stash()
 }
 async function run(msg,fn){
  if(waiting)return;waiting=true;message(msg);
  const areas=[panel.querySelector('.mixGrid'),panel.querySelector('.wbFoot'),$('mixNew'),$('mixSave')];
  areas.forEach(n=>n.inert=true);
  try{await fn()}catch(err){message(err.message)}
  finally{waiting=false;areas.forEach(n=>n.inert=false)}
 }
 async function ingest(files,video){
  for(const file of files){
   const ext=file.name.split('.').at(-1).toLowerCase();
   if(!(video?['mp4','mov']:['wav','m4a','mp3']).includes(ext)||file.size>512*2**20)throw Error('请选择支持的格式，单个文件不能超过 512 MB。');
   message('正在复制到本机 · '+file.name);
   const res=await fetch('/api/mix-import',{method:'POST',body:file,headers:{'Content-Type':'application/octet-stream','X-Format':ext,'X-Studio-Key':state.key}});
   const out=await res.json();if(!res.ok)throw Error(out.error||'导入失败');
   imports.unshift({...out,video,name:file.name});
   if(video){if(refs.length<12)refs.push(out.ref)}else music=out.ref;
   draw();
  }
  message('已导入本机。调整设置后点击一键混剪。')
 }
 for(const [button,id,video] of [['mixImport','mixFiles',true],['mixAddMusic','mixMusicFile',false]]){
  $(button).onclick=()=>$(id).click();
  $(id).onchange=()=>{const files=Array.from($(id).files);$(id).value='';if(files.length)run('导入中',()=>ingest(files,video))};
 }
 async function generate(){
  if(!refs.length)throw Error('请先勾选视频。');
  const pins=cuts.map((c,index)=>({...c,index})).filter(c=>c.locked);
  if(cuts.length>pins.length&&!confirm('重新编排未锁定镜头？可撤销，原作品保持不变。'))return false;
  const r=await post('mix-plan',{...config(),refs,pins});
  undoPoint();cuts=r.cuts;meta=r.meta;draw();
  message(r.warnings.join(' ')||'草稿已生成。可锁定镜头、调整入点或渲染预览。');
  return true;
 }
 $('mixPlan').onclick=()=>run('正在本机分析画面、音轨与节拍…',generate);
 $('mixPreview').onclick=()=>run('正在本机渲染低分辨率预览…',async()=>{
  const r=await post('mix-preview',payload());
  player.src='/mix-preview/'+r.file;
  message('这是按当前清单渲染的预览，导出会重新读取原素材。');
  if(panel.open)player.play().catch(()=>{});
 });
 $('mixExport').onclick=()=>run('正在准备本机混剪…',async()=>{
  if(!cuts.length&&!(await generate()))return;
  if(!confirm((count()!==config().length*24?'实际时长与目标不同。':'')+'按当前时间线导出 '+seconds(count())+' 秒 MP4？将新增本机作品，保留所有源文件。')){message('已保留当前时间线。');return}
  await post('mix-export',payload());panel.close();await refresh();toast('已加入本机混剪队列，完成后可在作品库查看。')
 });
 $('mixRemoveMusic').onclick=()=>change(()=>music='');
 $('mixNew').onclick=()=>{if(confirm('清空本次时间线和选项？保留素材及原片。')){undoPoint();load({refs:[],cuts:[],length:15,volume:22,fit:'contain',template:'product',aspect:'tall'})}};
 $('mixUndo').onclick=()=>{if(undo.length)load(JSON.parse(undo.pop()))};
 $('mixNone').onclick=()=>{if(!cuts.length||confirm('清空时间线并取消选择？'))change(()=>{refs=[];cuts=[]})};
 $('mixFilter').oninput=drawPool;
 $('mixRead').onclick=()=>$('mixSheet').click();
 $('mixSheet').onchange=async()=>{
  const f=$('mixSheet').files[0];$('mixSheet').value='';if(!f)return;
  try{
   if(f.size>200000)throw Error();
   const d=JSON.parse(await f.text());
   const valid=r=>typeof r==='string'&&/^(?:\d{8}-\d{6}-[a-f0-9]{6}|[a-f0-9]{32}\.(mp4|mov))$/.test(r);
   if(!Array.isArray(d.refs)||d.refs.length>12||!d.refs.every(valid)||!Array.isArray(d.cuts)||d.cuts.length>48||
      !d.cuts.every(c=>d.refs.includes(c.ref)&&[c.start,c.count,c.x,c.y].every(Number.isInteger)&&c.count>=6&&c.start>=0&&c.start+c.count<=4320&&['source_note','auth_note'].every(k=>c[k]==null||(typeof c[k]==='string'&&c[k].length<=200)))||
      d.cuts.reduce((n,c)=>n+c.count,0)>1440||(d.music&&!/^[a-f0-9]{32}\.(mp3|wav|m4a)$/.test(d.music))||
      !['mixAspect','mixFit','mixTemplate','mixLength'].every(id=>[...$(id).options].some(o=>o.value===String(d[id.slice(3).toLowerCase()]))))throw Error();
   if(!confirm('打开本机剪辑清单并替换当前草稿？可撤销。'))return;
   undoPoint();load(d);message('已载入。清单不包含原片，需要保留本机素材。')
  }catch{message('清单不可用，请选择本工作台导出的 JSON。')}
 };
 $('mixSave').onclick=()=>downloadText('智统视觉-剪辑清单.json',JSON.stringify(payload(),null,2),'application/json');
 for(const id of Object.values(controls))$(id).onchange=()=>{
  draw();message(['mixTemplate','mixLength','mixEnds','mixAll'].includes(id)?'重新点「一键混剪」使选段设置生效。':'已更新，预览和导出将使用当前设置。');
 };
 $('mixVolume').oninput=()=>$('mixVol').textContent=$('mixVolume').value+'%';
 function open(job){
  if(!state?.tools_ready)return toast('请重启工作室加载混剪服务。');
  if(waiting&&job?.mix)return toast('已有混剪请求，请完成后再载入清单。');
  if(!loaded){
   loaded=true;
   try{imports=JSON.parse(localStorage.getItem(mediaKey)||'[]');const draft=JSON.parse(localStorage.getItem(key));if(draft?.cuts)load(draft)}catch{imports=[];cuts=[];refs=[]}
  }
  if(!waiting){
   if(job?.mix){undoPoint();load(job.mix);message('已恢复该作品的剪辑清单。修改后导出会新增作品。')}
   else if(!cuts.length)draw();else drawPool();
  }
  $('stage').querySelector('video')?.pause();if(!panel.open)panel.showModal();
 }
 panel.onclose=()=>player.pause();
 window.openMontage=open;
 $('openMix').onclick=$('mixFromLibrary').onclick=()=>open();
 $('editMix').onclick=()=>open(jobById(selected));
})();
