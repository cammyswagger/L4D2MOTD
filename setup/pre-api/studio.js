'use strict';
const $ = id => document.getElementById(id);
const icons = {
  folder:'M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z M3 10h18',
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M9 9a3 3 0 1 1 4 2.8Q12 12 12 14m0 3v.1',
  power:'M12 3v9M6.5 5.8a9 9 0 1 0 11 0',
  film:'M3 4h18v16H3zM7 4v16M17 4v16M3 9h4m10 0h4M3 15h4m10 0h4M7 12h10',
  picture:'M2 5h13v14H2zM2 16l5-5 4 4 4-3m3-2 4-2v8l-4-2zM10 8h.1',
  image:'M3 3h18v18H3zM3 17l6-6 5 5 3-3 4 4M15 8a1.4 1.4 0 1 0 0 .1',
  upload:'M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5',
  spark:'m10 4 2.1 6.9L19 13l-6.9 2.1L10 22l-2.1-6.9L1 13l6.9-2.1zM19 2v6m-3-3h6',
  trash:'M4 6h16m-12 0V3h8v3m2 0-1 15H7L6 6m4 4v7m4-7v7',
  dice:'M4 3h16a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1zM8 8h.3m7.7 8h.3M8 16h.3M16 8h.3M12 12h.3',
  expand:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6',
  copy:'M9 9h12v12H9zM5 15H3V3h12v2',
  repeat:'M3 12a9 9 0 1 0 3-6.7L3 8m0-6v6h6',
  download:'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
  x:'M5 5l14 14M5 19 19 5',
  play:'M6 3l14 9-14 9z'
};
const icon = name => '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+icons[name]+'"/></svg>';
document.querySelectorAll('[data-icon]').forEach(el=>el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon)));
const samples={
 t2v:[
  '一只可爱的红熊猫坐在一根长满青苔的树枝上。它抬起头向镜头望去，转动毛茸茸的小耳朵，绿叶在阳光下轻轻摇曳。森林背景柔和虚化，明亮的自然光，近景，细腻的野生动物摄影。',
  '低空航拍，清晨的阳光从右侧照亮深青色的海面。巨大的蓝绿色海浪迎面翻卷，破碎成洁白的浪花，金色水雾飞溅，镜头沿着浪尖向前滑行，远处是朦胧的高山。电影级自然纪录片，真实的水流和泡沫，逆光。',
  '夜雨中的城市街头，一辆银色跑车驶过水洼，车轮甩起细密的水花。低机位跟拍，青蓝和橙红的霓虹灯倒映在湿润的地面。',
  '桂林漓江清晨，一叶竹筏缓缓划过青山的倒影，两岸薄雾流动。镜头平稳向前，逆光，清晰的水面波纹，真实自然风光。',
  '微距广告摄影，金色的茶汤从画面上方缓缓倒入白瓷杯中，茶汤泛起细密的涟漪，热气轻轻上升，柔和的窗光，深色木质桌面。'],
 t2i:[
  '自然纪录片的电影剧照，橘红色狐狸在蓝调时刻的雪松林中回眸，毛发上沾着雪花，眼睛晶莹透亮。日落的金色轮廓光，浅景深，中近景，细腻真实的野生动物摄影。',
  '一瓶无标签的琥珀色香水置于黑色火山岩上，磨砂金属瓶盖，水滴凝结在玻璃瓶身，深绿背景。侧后方金色光线穿透玻璃，产品广告摄影，克制而精致。',
  '雪白的小猫趴在木质窗台上，温暖的晨光洒在绒毛上，窗外繁盛的绿叶形成柔和圆形光斑，浅景深，电影摄影。',
  '雨后的江南小镇，乌篷船停在青石拱桥旁，白墙黛瓦，桂花树的枝叶垂在水面上，清透的天青色，留白构图。'],
 i2v:[
  '镜头缓缓推近，主体自然地轻微移动，背景有柔和的光影变化。保持原画面的构图、颜色与质感，镜头平稳。',
  '镜头从左向右平稳环绕，柔和的侧光随角度掠过主体表面，背景虚化，原有主体保持完整。',
  '固定机位，微风吹过，细节轻柔摆动，光影自然变化，保持原来的构图和色彩。']
};
const choice = {mode:'t2v',level:'normal',aspect:'wide',style:'plain',seconds:'2',filter:'all'};
const titles={t2v:'文生视频',i2v:'图生视频',t2i:'文生图'};
const drafts = Object.fromEntries(Object.entries(samples).map(([k,v])=>[k,v[0]]));
let state,selected='',sourceImg=null,sending=false,online=false,toastTimer,historyKey='',queueKey='',stopped=false,refreshNo=0;
const busy=j=>['queued','running','stopping'].includes(j.status);
const seenErrors=new Set();
function toast(str){clearTimeout(toastTimer);$('toast').textContent=str;$('toast').hidden=false;toastTimer=setTimeout(()=>$('toast').hidden=true,3600)}
async function post(path,body={}){
 const response=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-Studio-Key':state?.key||''},body:JSON.stringify(body)});
 const data=await response.json();
 if(!response.ok)throw new Error(data.error||'请求失败');
 return data;
}
function sizes(){
 const profile=choice.mode==='t2i'?'image':choice.mode==='t2v'&&choice.level==='draft'&&state.sizes.lite?'lite':'video';
 const [w,h,s]=state.sizes[profile][choice.level];
 return {wide:[w,h],tall:[h,w],square:[s,s]}[choice.aspect];
}
function setChoice(id,value){
 if(id==='mode' && choice.mode!==value){
  drafts[choice.mode]=$('prompt').value;
  $('prompt').value=drafts[value];
 }
 choice[id]=String(value);
 for(const b of $(id).querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset.value===String(value)));
 if(id==='filter')return historyView();
 formView();
}
document.querySelectorAll('.choices button').forEach(btn=>btn.onclick=()=>setChoice(btn.parentElement.id,btn.dataset.value));
function count(){ $('count').textContent=$('prompt').value.length+' / 900' }
function formView(){
 const mode=choice.mode,photo=mode==='t2i',input=mode==='i2v';
 $('duration').hidden=photo;$('srcBlock').hidden=!input;
 $('promptLabel').textContent=input?'动作与运镜':'画面描述';
 $('modelName').textContent=photo?'Z-Image Turbo':mode==='t2v'&&choice.level==='draft'&&state?.sizes.lite?'Wan 2.1 · 1.3B':'FastWan 2.2 · 5B';
 $('level').querySelector('button').textContent=mode==='t2v'?'轻量':'速览';
 $('verb').innerHTML=icon('spark')+(sending?'正在提交':photo?'生成图片':'生成视频');
 $('generate').disabled=sending||!online||!(photo?state?.image:state?.video);
 $('hint').textContent=!online?'正在连接本机服务':$('generate').disabled&&!sending?'对应模型尚未就绪':photo?'本机生成 · PNG 原图':choice.level==='fine'?'精细解码耗时较长 · 24 fps · MP4':'CPU 本机生成 · 24 fps · MP4';
 count();
 if(!state)return;
 $('dimensions').textContent='生成 '+sizes().join(' × ');
 if(online&&!$('generate').disabled){
  const matching=state.jobs.find(j=>j.status==='done'&&j.mode===mode&&j.width===sizes()[0]&&j.height===sizes()[1]&&j.seconds===(photo?0:Number(choice.seconds)));
  if(matching?.elapsed)$('hint').textContent='上次同尺寸耗时 '+elapsed(matching.elapsed)+' · '+(photo?'PNG 原图':'24 fps · MP4');
 }
 if(input)drawSource();
}
$('prompt').value=drafts.t2v;$('prompt').oninput=count;
$('sample').onclick=()=>{
 const arr=samples[choice.mode];$('prompt').value=arr[(arr.indexOf($('prompt').value)+1)%arr.length];count();
};
$('clear').onclick=()=>{$('prompt').value='';count();$('prompt').focus()};
$('reroll').onclick=()=>$('seed').value=crypto.getRandomValues(new Uint32Array(1))[0]>>>1;
function drawSource(){
 $('clearSrc').hidden=$('source').hidden=!sourceImg;
 if(!sourceImg){$('source').removeAttribute('src');return}
 const [w,h]=sizes(),canvas=document.createElement('canvas');
 canvas.width=w;canvas.height=h;
 const ctx=canvas.getContext('2d'),scale=Math.max(w/sourceImg.width,h/sourceImg.height);
 ctx.fillStyle='#fff';ctx.fillRect(0,0,w,h);
 ctx.imageSmoothingQuality='high';
 ctx.drawImage(sourceImg,(w-sourceImg.width*scale)/2,(h-sourceImg.height*scale)/2,sourceImg.width*scale,sourceImg.height*scale);
 $('source').src=canvas.toDataURL('image/png');
}
async function loadSource(file,auto=true){
 if(!file||!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>32*1024*1024)return toast('请选择 32 MB 以内的 JPG、PNG 或 WebP 图片');
 let img;
 try{img=await createImageBitmap(file)}catch{return toast('图片无法解码，请换一张图片')}
 sourceImg?.close();sourceImg=img;
 if(auto){
  setChoice('mode','i2v');
  setChoice('aspect',img.width>img.height*1.25?'wide':img.height>img.width*1.25?'tall':'square');
 }else drawSource();
}
$('clearSrc').onclick=()=>{sourceImg?.close();sourceImg=null;drawSource()};
$('drop').onclick=()=>$('pick').click();
$('pick').onchange=async()=>{const f=$('pick').files[0];$('pick').value='';if(f)await loadSource(f)};
document.addEventListener('dragover',ev=>{if(ev.dataTransfer.types.includes('Files')){ev.preventDefault();$('drop').classList.add('over')}});
document.addEventListener('dragleave',()=>$('drop').classList.remove('over'));
document.addEventListener('drop',ev=>{ev.preventDefault();$('drop').classList.remove('over');if(ev.dataTransfer.files[0])loadSource(ev.dataTransfer.files[0])});
document.addEventListener('paste',ev=>{if(ev.clipboardData.files[0]){ev.preventDefault();loadSource(ev.clipboardData.files[0])}});
async function submit(){
 if($('generate').disabled)return;
 const prompt=$('prompt').value.trim();
 if(!prompt){$('prompt').focus();return toast('先写一句你想生成的画面')}
 if(choice.mode==='i2v'&&!sourceImg)return toast('请先选择起始图片');
 if(!$('seed').checkValidity())return toast('种子应为 0 到 2147483647 之间的整数');
 const body={...choice,seconds:Number(choice.seconds),prompt,seed:$('seed').value===''?null:Number($('seed').value)};
 if(choice.mode==='i2v')body.source=$('source').src;
 sending=true;formView();
 try{
  await post('new',body);await refresh();toast('已加入生成队列，可以继续编辑下一条');
  $('tasks').scrollIntoView({block:'nearest',behavior:'smooth'});
 }catch(e){toast(e.message)}finally{sending=false;formView()}
}
$('generate').onclick=submit;
document.addEventListener('keydown',ev=>{if(ev.ctrlKey&&ev.key==='Enter'&&!document.querySelector('dialog[open]')){ev.preventDefault();submit()}});
const jobById=id=>state?.jobs.find(x=>x.id===id);
async function restore(j){
 setChoice('mode',j.mode);setChoice('style',j.style);setChoice('level',j.level);setChoice('aspect',j.aspect);
 if(j.seconds)setChoice('seconds',j.seconds);
 if(j.mode==='i2v'){
  $('clearSrc').click();
  const res=await fetch('/file/'+j.id+'-input.png');
  if(res.ok)await loadSource(await res.blob(),false);else toast('原始首帧已移除');
 }
 $('prompt').value=j.prompt;$('seed').value=j.seed;count();$('mode').scrollIntoView({block:'nearest'});
}
function show(j){
 if(!j||j.status!=='done'||j.id===selected)return;
 selected=j.id;
 const video=j.mode!=='t2i',media=document.createElement(video?'video':'img'),url='/file/'+j.file;
 if(video){
  media.muted=true;media.controls=true;media.playsInline=true;media.loop=true;media.autoplay=true;media.poster='/file/'+j.id+'.jpg';
 }else media.alt=j.prompt;
 media.src=url;media.onerror=()=>toast('文件无法播放，请检查作品目录');
 $('stage').replaceChildren(media);$('details').hidden=false;
 $('mediaTag').textContent=titles[j.mode]+'  /  '+j.target.join(' × ')+(video?'  ·  '+j.seconds+'s  ·  24 fps':'  ·  PNG');
 $('params').textContent=j.model+' · '+(video?'生成 '+j.width+' × '+j.height+' · ':'')+'种子 '+j.seed+' · '+elapsed(j.elapsed);
 $('caption').textContent=j.prompt;$('caption').classList.remove('open');$('caption').title='点击展开或收起';
 $('save').href=url;$('save').download='映帧-'+j.file;
 $('animate').hidden=video;
 historyView();
}
$('caption').onclick=()=>$('caption').classList.toggle('open');
$('copy').onclick=async()=>{try{await navigator.clipboard.writeText(jobById(selected).prompt);toast('描述已复制')}catch{toast('请选中描述文字后手动复制')}};
$('reuse').onclick=async()=>{await restore(jobById(selected));toast('已填入原始参数和种子')};
$('animate').onclick=async()=>{
 const j=jobById(selected);if(j?.mode!=='t2i')return;
 await loadSource(await (await fetch('/file/'+j.file)).blob());
 $('seed').value='';setChoice('style','plain');$('srcBlock').scrollIntoView({block:'nearest'});toast('首帧已就绪，请描述想要的动作');
};
$('expand').onclick=()=>document.fullscreenElement?document.exitFullscreen():$('stage').requestFullscreen().catch(()=>toast('当前环境不支持全屏'));
function historyView(){
 if(!state)return;
 const done=state.jobs.filter(j=>j.status==='done');
 const jobs=done.filter(j=>choice.filter==='all'||(choice.filter==='image')===(j.mode==='t2i'));
 $('total').textContent=done.length;
 const key=choice.filter+selected+jobs.map(j=>j.id).join('');
 if(historyKey===key)return;historyKey=key;
 const box=$('history');box.replaceChildren();
 for(const j of jobs){
  const button=document.createElement('button');
  button.className='thumb'+(j.id===selected?' active':'');button.title=j.prompt;
  const img=new Image();img.loading='lazy';img.src='/file/'+j.id+'.jpg';img.alt=j.prompt;
  const tag=document.createElement('span');tag.innerHTML=j.seconds?icon('play')+j.seconds+'s':icon('image')+'PNG';
  button.append(img,tag);button.onclick=()=>show(j);box.append(button);
 }
}
function elapsed(n){const s=Math.floor(n||0);return (s>=60?Math.floor(s/60)+' 分 ':'')+(s%60)+' 秒'}
function queueView(){
 const jobs=state.jobs.filter(j=>busy(j)||(j.status==='error'&&!seenErrors.has(j.id))).reverse();
 $('tasks').hidden=!jobs.length;
 $('queueLabel').textContent=jobs.filter(busy).length+' 个任务 · 依次生成';
 const key=jobs.map(j=>j.id+j.status+j.message).join('');
 if(queueKey!==key){
  queueKey=key;$('queue').replaceChildren();
  for(const j of jobs){
   const row=document.createElement('div');row.className='job '+j.status;
   row.innerHTML='<div class="row"><b></b><button class="link"></button></div><small></small>';
   row.querySelector('b').textContent=titles[j.mode]+' · '+j.prompt;
   const action=row.querySelector('button');
   action.textContent=j.status==='error'?'复用参数':'取消';
   action.onclick=async()=>{try{if(j.status==='error'){seenErrors.add(j.id);await restore(j)}else await post('cancel',{id:j.id});await refresh()}catch(e){toast(e.message)}};
   if(j.status==='running'){
    const bar=document.createElement('progress');bar.max=100;bar.value=j.progress;row.append(bar);
   }
   $('queue').append(row);
  }
 }
 jobs.forEach((j,i)=>{$('queue').children[i].querySelector('small').textContent=j.message+(j.started?' · '+elapsed(j.elapsed||Math.max(0,state.now-j.started)):'')});
}
async function refresh(){
 const n=++refreshNo;
 if(stopped)return;
 try{
  const res=await fetch('/api/state',{signal:AbortSignal.timeout(5000)});
  const data=await res.json();
  if(n!==refreshNo||stopped)return;
  const init=!online||state?.image!==data.image||state?.video!==data.video;
  const latest=data.jobs.find(j=>j.status==='done');
  const changed=latest&&(!state||latest.id!==state.jobs.find(j=>j.status==='done')?.id);
  state=data;online=true;$('status').classList.add('online');
  $('status').querySelector('span').textContent=state.jobs.some(busy)?'本机生成中':state.image&&state.video?'本机就绪':'正在准备模型';
  $('status').title='仅本机访问 · 可用内存 '+data.memory+' GB';
  if(init||changed)formView();
  if(changed)show(latest);
  historyView();queueView();
 }catch{
  if(n!==refreshNo||stopped)return;
  online=false;$('status').classList.remove('online');$('status').querySelector('span').textContent='连接中断';
  $('generate').disabled=true;$('hint').textContent='请双击桌面「映帧」重新启动';
 }
}
$('folder').onclick=()=>post('folder').catch(e=>toast(e.message));
$('help').onclick=()=>$('guide').showModal();
$('quit').onclick=()=>state?.jobs.some(busy)?toast('还有任务未完成，请先取消或等生成结束'):$('confirmQuit').showModal();
document.querySelectorAll('.close').forEach(btn=>btn.onclick=()=>btn.closest('dialog').close());
$('exit').onclick=async()=>{
 $('confirmQuit').close();
 try{await post('exit');stopped=true;document.body.innerHTML='<main class="shell"><h2>映帧已退出。双击桌面快捷方式可重新启动。</h2></main>'}catch(e){toast(e.message)}
};
formView();refresh();setInterval(refresh,1800);
