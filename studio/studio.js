'use strict';

(() => {
  const key = 'zhitong.studio.theme';
  const button = document.getElementById('themeToggle');
  const system = matchMedia('(prefers-color-scheme: dark)');
  let choice;
  try { choice = localStorage.getItem(key); } catch {}
  function render() {
    const dark = choice === 'dark' || (choice !== 'light' && system.matches);
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    button.title = dark ? '切换到日间模式' : '切换到夜间模式';
    button.setAttribute('aria-label', button.title);
  }
  button.addEventListener('click', () => {
    choice = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    render();
    try { localStorage.setItem(key, choice); } catch {}
  });
  system.addEventListener('change', render);
  render();
})();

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
const choice = {provider:'local',mode:'t2v',level:'normal',aspect:'wide',style:'plain',seconds:'2',filter:'all'};
choice.imageModel='z-image-turbo';
const cloudPhoto=()=>choice.provider==='autodl'&&choice.mode==='t2i';
const ltxStill=()=>cloudPhoto()&&choice.imageModel==='ltx-2.5';
const usesLtx=()=>choice.provider==='autodl'&&(!cloudPhoto()||ltxStill());
const titles={t2v:'文生视频',i2v:'图生视频',t2i:'文生图'};
const drafts = Object.fromEntries(Object.entries(samples).map(([k,v])=>[k,v[0]]));
let state,selected='',sourceImg=null,sending=false,online=false,toastTimer,historyKey='',queueKey='',stopped=false,refreshNo=0;
const busy=j=>['queued','running','stopping'].includes(j.status);
const seenErrors=new Set();
function toast(str){clearTimeout(toastTimer);$('toast').textContent=str;$('toast').hidden=false;toastTimer=setTimeout(()=>$('toast').hidden=true,3600)}
async function post(path,body={}){
 const response=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-Studio-Key':state?.key||''},body:JSON.stringify(body)});
 const data=await response.json().catch(()=>{throw Error('本机服务响应异常（HTTP '+response.status+'），请先查看队列，避免重复提交。')});
 if(!response.ok)throw new Error(data.error||'请求失败');
 return data;
}
function sizes(){
 let profile=choice.mode==='t2i'?'image':choice.mode==='t2v'&&choice.level==='draft'&&!guided()&&state.sizes.lite?'lite':'video';
 if(choice.provider==='autodl')profile=choice.mode==='t2i'?'gpu_image':'gpu_video';
 if(choice.provider==='grok')profile=choice.mode==='t2i'?'grok_image':'grok_video';
 const [w,h,s]=(state.sizes[profile]||state.sizes.gpu_video)[choice.level];
 return {wide:[w,h],tall:[h,w],square:[s,s]}[choice.aspect];
}
function setChoice(id,value){
 if(id==='mode' && choice.mode!==value){
  drafts[choice.mode]=$('prompt').value;
  $('prompt').value=drafts[value];
 }
 const prev=choice.provider;
 if(id==='provider'&&prev==='local'&&value!==prev){lastLocalLevel=choice.level;lastLocalDuration=choice.seconds}
 choice[id]=String(value);
 if(id==='provider'&&prev!=='local'&&value==='local'){setChoice('level',lastLocalLevel);setChoice('seconds',lastLocalDuration)}
 if(id==='provider'){
  if(value==='autodl'){
   director.enter();
   setChoice('level','fine');
   if(choice.seconds==='2'&&!director.locked('seconds'))setChoice('seconds','4');
  }
  if(value!=='grok'&&!['2','4','6','8','10','12'].includes(choice.seconds))setChoice('seconds','6');
 }
 for(const b of $(id).querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset.value===String(value)));
 if(id==='filter')return historyView();
 formView();
}
document.querySelectorAll('.choices button').forEach(btn=>btn.onclick=()=>{
 const field=btn.parentElement.id;
 director.manual(field);
 setChoice(field,btn.dataset.value);
});
let gpuConnecting=false;
function gpuView(){
 const g=state?.gpu||{}; $('gpuCard').hidden=choice.provider!=='autodl';
 if(choice.provider!=='autodl')return;
 const pct=g.total?Math.min(100,100*g.downloaded/g.total):0;
 $('gpuSummary').textContent=(g.checking?'检测中 · ':'')+(g.message||'等待检测')+(g.gpu_name?' · '+g.gpu_name+' · 显存 '+Math.round(g.gpu_used/1024)+' / '+Math.round(g.gpu_memory/1024)+' GB':'');
 $('gpuProgress').value=pct; $('gpuModels').textContent=g.total?(g.downloaded/1e9).toFixed(2)+' / '+(g.total/1e9).toFixed(2)+' GB · '+pct.toFixed(0)+'% · '+(g.engine?'推理端已安装':'推理端待安装')+' · '+(g.worker?'服务连接':'服务未连接'):'没有下载状态';
 const repairBox=$('gpuRepairs');repairBox.replaceChildren();for(const f of g.repairs||[]){const d=document.createElement('div');d.className='repair-row';const label=document.createElement('small');label.textContent=f.name+' · '+(f.complete?'校验通过':f.failed?'需重新连接':f.done+'/'+f.total+' 个区块已修复');const bar=document.createElement('progress');bar.max=Math.max(1,f.total);bar.value=f.complete?bar.max:f.done;d.append(label,bar);repairBox.append(d)}
 const video=usesLtx();
 const missingService=video&&g.worker&&!g.video_ready&&g.ltx_verified&&g.engine&&g.ffmpeg;
 const restoreVideo=missingService&&state?.video_reconnect;
 if(g.worker){
  $('gpuModels').textContent+=' · 图片'+(g.image_ready?'就绪':'未就绪')+' · LTX 视频'+(g.video_ready?'就绪':'未就绪');
  if(missingService)$('gpuSummary').textContent+=restoreVideo?' · 请恢复视频服务':' · 请退出并重新打开工作室以启用视频恢复';
 }
 $('gpuReconnect').textContent=gpuConnecting?'正在连接…':restoreVideo?'恢复视频服务':'连接已就绪实例';
 $('gpuReconnect').disabled=gpuConnecting||g.state!=='gpu'||(!restoreVideo&&(g.worker||!(g.image_ready||g.video_ready)));
}
function estimateCost(){
 if(!state)return '';
 const p=choice.provider,n=Number($('batch').value)||1,sec=Number(choice.seconds),photo=choice.mode==='t2i';
 if(p==='local')return '预计云端费用 ¥0（不含本机电费）';
 if(p==='grok')return 'Grok 按实际使用计费，费用以控制台账单为准';
 const rate=Number($('gpuRate').value);if(!rate)return '填入实际租卡单价；GPU 按开机时间计费';
 const [w,h]=sizes(),matched=state.jobs.find(j=>j.provider==='autodl'&&j.status==='done'&&j.mode===choice.mode&&(!photo||(j.image_model||'z-image-turbo')===choice.imageModel)&&j.width===w&&j.height===h&&j.seconds===(photo?0:sec)&&j.elapsed>0&&director.matches(j));
 return matched?'历史耗时估价 ¥'+(rate*matched.elapsed*n/3600).toFixed(3)+'（不含闲置/存储）':'暂无同规格实测；租卡每分钟 ¥'+(rate/60).toFixed(3);
}
function costView(){ $('costHint').textContent=estimateCost() }
$('gpuRate').value=localStorage.getItem('zt_gpu_rate')||'';
$('gpuRate').oninput=()=>{localStorage.setItem('zt_gpu_rate',$('gpuRate').value);costView()};$('batch').onchange=costView;
$('gpuRefresh').onclick=async()=>{try{await post('gpu-refresh');await refresh();toast('正在检测云显卡')}catch(e){toast(e.message)}};
$('gpuReconnect').onclick=async()=>{
 if(gpuConnecting)return;
 const video=usesLtx()&&state?.video_reconnect===true;
 gpuConnecting=true;gpuView();
 try{
  await post('gpu-reconnect',{video});
  toast(video?'视频服务已连接，正在更新状态':'连接已验证');
 }catch(e){toast(e.message)}
 finally{gpuConnecting=false;await refresh();gpuView()}
};
function count(){ $('count').textContent=$('prompt').value.length+' / 1024';director.schedule() }
function formView(){
 director.view();
 const missing=renderView();
 const mode=choice.mode,photo=mode==='t2i',input=mode==='i2v';
 $('duration').hidden=photo;$('srcBlock').hidden=!input;
 $('promptLabel').textContent=input?'动作与运镜':'画面描述';
 $('modelName').textContent=guided()?'Z-Image → FastWan':photo?'Z-Image Turbo':mode==='t2v'&&choice.level==='draft'&&state?.sizes.lite?'Wan 2.1 · 1.3B':'FastWan 2.2 · 5B';
 $('verb').innerHTML=icon('spark')+(sending?'正在提交':photo?'生成图片':'生成视频');
 const provider=choice.provider,remote=provider!=='local',cfg=state?.cloud||{};
 const grok=provider==='grok';
 const limits=grok?['2','4','5','6','8','10','12','15']:['2','4','6','8','10','12'];
 $('seconds').querySelectorAll('button').forEach(b=>b.hidden=!limits.includes(b.dataset.value));
 const labels=grok?(photo?['1K 速览','1K 标准','2K 精细']:['480p','720p','1080p']):[mode==='t2v'&&!remote&&!guided()?'轻量':'速览','标准','精细'];
 $('level').querySelectorAll('button').forEach((b,i)=>b.textContent=labels[i]);
 $('seed').disabled=$('reroll').disabled=grok;
 $('seed').closest('.seed').hidden=grok;
 if(remote)$('modelName').textContent=grok?'Grok · Imagine '+(photo?'Image 2.0':'Video 1.5'):'AutoDL · '+(photo?'Z-Image Turbo':'LTX-2.5 · 音画同步');
 $('imageModelField').hidden=!cloudPhoto();
 $('imageModelNote').textContent=ltxStill()?'单帧生成 · 不导出视频':'PNG 原图';
 if(ltxStill())$('modelName').textContent='AutoDL · LTX-2.5';
 $('generate').disabled=sending||!online||(remote?!(cfg[provider]&&cfg.billing):missing.length>0)||(provider==='autodl'&&!(state?.gpu?.worker&&(usesLtx()?state.gpu.video_ready:state.gpu.image_ready)))||(ltxStill()&&!state?.ltx_still);
 gpuView();costView();
 $('cloudHint').textContent=remote?'付费云端 · 每次确认后上传生成；先在接口与云端填写配置。':'本地推理 · 无云端调用费用';
 $('hint').textContent=!online?'正在连接本机服务':$('generate').disabled&&!sending?'对应模型尚未就绪':photo?'本机生成 · PNG 原图':choice.level==='fine'?'精细解码耗时较长 · 24 fps · MP4':'CPU 本机生成 · 24 fps · MP4';
 if(remote)$('hint').textContent=!cfg[provider]||!cfg.billing?'请先配置此接口并开启手动计费。':grok?(photo?'Grok · 保存为 PNG · 按张计费':'Grok · MP4 · 按时长计费，停止等待不等于取消计费'):photo?'Z-Image · PNG 原图 · 按租卡时长计费':'LTX-2.5 · 原生 24 fps + 同步音频 · 按租卡时长计费';
 if(grok&&online&&!state.sizes.grok_image)$('hint').textContent='请退出服务后重新打开工作室，加载 Grok 接口。';
 if(ltxStill()&&!$('generate').disabled)$('hint').textContent='LTX-2.5 · 实验性单帧 PNG · 按租卡时长计费';
 if(ltxStill()&&online&&!state?.ltx_still){
  $('hint').textContent='请退出工作室并从桌面重新打开，加载新版图片服务。';
 }else if(online&&provider==='autodl'&&cfg.autodl&&cfg.billing&&$('generate').disabled&&!sending){
  const g=state.gpu||{};
  $('hint').textContent=gpuConnecting?'正在连接云显卡…':g.state!=='gpu'?'请检测已开机的云显卡':!g.worker?'请先连接云显卡实例':!usesLtx()?'Z-Image 未就绪':!$('gpuReconnect').disabled?'LTX 未就绪，请点「恢复视频服务」':'请检查 LTX 模型校验及推理环境';
 }else if(!photo&&Number(choice.seconds)>6&&['local','runpod','autodl'].includes(provider))$('hint').textContent+=' · 长视频耗时和显存需求更高';
 count();
 if(!state)return;
 $('dimensions').textContent=grok?labels[['draft','normal','fine'].indexOf(choice.level)]+' · '+({wide:'16:9',tall:'9:16',square:'1:1'})[choice.aspect]:'生成 '+sizes().join(' × ');
 if(online&&!remote&&!$('generate').disabled){
  const matching=state.jobs.find(j=>j.status==='done'&&(j.provider||'local')==='local'&&!!j.keyframe===guided()&&(!j.decoder||photo||(j.decoder==='full')===(choice.level==='fine'||renderSettings().full_vae))&&j.mode===mode&&j.width===sizes()[0]&&j.height===sizes()[1]&&j.seconds===(photo?0:Number(choice.seconds)));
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
  director.imageAspect(img.width>img.height*1.25?'wide':img.height>img.width*1.25?'tall':'square');
 }else drawSource();
}
$('clearSrc').onclick=()=>{sourceImg?.close();sourceImg=null;drawSource()};
$('drop').onclick=()=>$('pick').click();
$('pick').onchange=async()=>{const f=$('pick').files[0];$('pick').value='';if(f)await loadSource(f)};
document.addEventListener('dragover',ev=>{if(ev.dataTransfer.types.includes('Files')){ev.preventDefault();$('drop').classList.add('over')}});
document.addEventListener('dragleave',()=>$('drop').classList.remove('over'));
document.addEventListener('drop',ev=>{ev.preventDefault();if(document.querySelector('dialog[open]'))return;$('drop').classList.remove('over');if(ev.dataTransfer.files[0])loadSource(ev.dataTransfer.files[0])});
document.addEventListener('paste',ev=>{if(document.querySelector('dialog[open]'))return;if(ev.clipboardData.files[0]){ev.preventDefault();loadSource(ev.clipboardData.files[0])}});
const submitFeedback=document.createElement('small');
submitFeedback.hidden=true;submitFeedback.setAttribute('role','alert');
submitFeedback.style.cssText='color:#ffcf97;white-space:normal;line-height:1.6';
$('generate').after(submitFeedback);
function submissionError(message){
 submitFeedback.textContent=message;submitFeedback.hidden=false;toast(message);
}
async function submit(){
 if($('generate').disabled)return;
 submitFeedback.hidden=true;
 const prompt=$('prompt').value.trim();
 if(!prompt&&!(director.enabled()&&choice.mode==='i2v')){$('prompt').focus();return submissionError(choice.mode==='i2v'?'未提交。图生视频需要填写动作描述，例如「镜头缓慢推近」。':'未提交，请先填写画面描述。')}
 if(choice.mode==='i2v'&&!sourceImg)return submissionError('图生视频未提交，请先选择起始图片。');
 if(choice.provider==='grok'){
  if(choice.mode==='t2i'&&state.version==='2.0.0')return submissionError('旧版图片服务尚未更新，请等任务完成后退出服务，再双击桌面工作室加载 2.0.1。');
  if([...prompt].length>1024||/[<>\x00-\x08\x0b-\x1f]/.test(prompt))return submissionError('未发送到 Grok。请把描述控制在 1024 字以内，移除尖括号及控制符。');
  if(choice.mode!=='t2i'&&![...$('seconds').children].some(b=>!b.hidden&&b.dataset.value===choice.seconds))return submissionError('未提交，请重新选择 Grok 支持的视频时长。');
  if(choice.mode==='i2v'){
   drawSource();
   const png=$('source').getAttribute('src')||'';
   if(!png.startsWith('data:image/png;base64,')||png.length>13981038)return submissionError('首帧无法编码或超过 10 MB，请降低分辨率后再提交。');
  }
 }
 if(!$('seed').checkValidity())return toast('种子应为 0 到 2147483647 之间的整数');
 const batch=Number($('batch').value)||1;
 if(director.busy())return toast('正在准备参考资料，请稍后提交。');
 if(director.enabled()){
  try{await director.prepare()}catch(err){return toast(err.message)}
  if($('generate').disabled||prompt!==$('prompt').value.trim())return;
 }
 const modelNotice=choice.provider==='grok'?titles[choice.mode]+' · '+$('modelName').textContent+' · '+$('dimensions').textContent+(choice.mode==='t2i'?'':' · '+choice.seconds+' 秒')+'\n':cloudPhoto()?(ltxStill()?'AutoDL · LTX-2.5（实验性单帧 PNG）':'AutoDL · Z-Image Turbo')+'\n':'';
 if(choice.provider!=='local'&&!window.confirm(modelNotice+'本次提交 '+batch+' 个任务。'+estimateCost()+'。将向'+({grok:'Grok',autodl:'AutoDL'})[choice.provider]+'上传提示词'+(choice.provider==='grok'&&choice.mode==='i2v'?'和裁切后的首帧':director.notice())+'并产生费用。'+director.confirmation()+'确认提交？'))return;
 const body={...choice,...renderSettings(),accepted:choice.provider!=='local',seconds:Number(choice.seconds),prompt,seed:choice.provider==='grok'||$('seed').value===''?null:Number($('seed').value)};
 delete body.imageModel;
 if(cloudPhoto())body.image_model=choice.imageModel;
 if(choice.mode==='i2v')body.source=$('source').src;
 if(director.active())body.ltx=director.settings();
 if(choice.provider==='autodl'&&$('gpuRate').value!=='')body.gpu_rate=Number($('gpuRate').value);
 let added=0;
 sending=true;formView();
 try{
  for(let i=0;i<batch;i++){await post('new',{...body,seed:i?null:body.seed});added++;}await refresh();toast('已加入 '+added+' 个生成任务');
  $('tasks').scrollIntoView({block:'nearest',behavior:'smooth'});
 }catch(e){submissionError((body.provider==='grok'?'Grok · ':'')+titles[body.mode]+' · 本机提交时出错。'+(added?'已有 '+added+' 个任务入队。':'')+e.message)}finally{sending=false;formView()}
}
$('generate').onclick=submit;
document.addEventListener('keydown',ev=>{if(ev.ctrlKey&&ev.key==='Enter'&&!document.querySelector('dialog[open]')){ev.preventDefault();submit()}});
const jobById=id=>state?.jobs.find(x=>x.id===id);
async function restore(j){
 if(j.kind==='mix')return window.openMontage?.(j);
 if(j.provider==='autodl'&&j.mode==='t2i')setChoice('imageModel',j.image_model||'z-image-turbo');
 if((j.provider||'local')==='local'){
  useKeyframe=!!j.keyframe;$('stillPrompt').value=j.still_prompt||'';
  $('motion').value=j.motion||'smooth';$('fullVae').checked=j.level==='normal'&&j.decoder==='full';
 }
 if((j.provider||'local')==='local'||(j.provider==='autodl'&&j.mode==='t2i'))$('compose').checked=!!j.compose;
 setChoice('provider',['local','grok','autodl'].includes(j.provider)?j.provider:'local');setChoice('mode',j.mode);setChoice('style',j.style);setChoice('level',j.level);setChoice('aspect',j.aspect);
 if(j.seconds)setChoice('seconds',choice.provider!=='grok'&&![2,4,6,8,10,12].includes(j.seconds)?'6':j.seconds);
 try{await director.restore(j)}catch(e){return toast(e.message)}
 if(j.mode==='i2v'){
  $('clearSrc').click();
  const res=await fetch('/file/'+j.id+'-input.png');
  if(res.ok)await loadSource(await res.blob(),false);else toast('原始首帧已移除');
 }
 $('prompt').value=j.prompt;$('seed').value=j.seed;count();$('mode').scrollIntoView({block:'nearest'});
}
let previewZoom=1,zoomX=0,zoomY=0,zoomDrag=null;
const previewStage=$('stage');
function ensureFullscreenClose(){
 if($('previewFullscreenClose'))return;
 const close=document.createElement('button');
 close.id='previewFullscreenClose';close.type='button';close.className='preview-fullscreen-close';
 close.textContent='× 关闭全屏';close.title='关闭全屏（Esc）';close.setAttribute('aria-label','关闭全屏');
 close.onclick=()=>{if(document.fullscreenElement===previewStage)document.exitFullscreen().catch(()=>toast('无法退出全屏，请按 Esc'));};
 previewStage.append(close);
}
ensureFullscreenClose();
const previewMedia=()=>previewStage.querySelector(':scope>img,:scope>video');
function applyPreviewZoom(){
 const media=previewMedia();if(!media)return;
 const bw=previewStage.clientWidth,bh=previewStage.clientHeight,iw=media.naturalWidth||media.videoWidth||bw,ih=media.naturalHeight||media.videoHeight||bh;
 const fit=Math.min(bw/iw,bh/ih),mx=Math.max(0,(iw*fit*previewZoom-bw)/2),my=Math.max(0,(ih*fit*previewZoom-bh)/2);
 zoomX=Math.max(-mx,Math.min(mx,zoomX));zoomY=Math.max(-my,Math.min(my,zoomY));
 media.style.transformOrigin='center';media.style.transform=previewZoom>1?`translate(${zoomX}px,${zoomY}px) scale(${previewZoom})`:'';
 previewStage.classList.toggle('zoomed',previewZoom>1);const label=$('zoomReset');if(label)label.textContent=Math.round(previewZoom*100)+'% · 重置';
}
function resetPreviewZoom(){previewZoom=1;zoomX=zoomY=0;zoomDrag=null;previewStage.classList.remove('dragging');applyPreviewZoom();}
previewStage.addEventListener('wheel',ev=>{if(document.fullscreenElement!==previewStage||!previewMedia())return;ev.preventDefault();const old=previewZoom,box=previewStage.getBoundingClientRect(),x=ev.clientX-box.left-box.width/2,y=ev.clientY-box.top-box.height/2;previewZoom=Math.max(1,Math.min(4,old*(ev.deltaY<0?1.15:1/1.15)));if(previewZoom<=1.01){resetPreviewZoom();return}const ratio=previewZoom/old;zoomX=x-(x-zoomX)*ratio;zoomY=y-(y-zoomY)*ratio;applyPreviewZoom();},{passive:false});
previewStage.addEventListener('pointerdown',ev=>{if(document.fullscreenElement!==previewStage||previewZoom<=1||ev.button!==0||ev.target!==previewMedia())return;const media=previewMedia(),box=previewStage.getBoundingClientRect();if(media.tagName==='VIDEO'&&ev.clientY>box.bottom-48)return;ev.preventDefault();zoomDrag={id:ev.pointerId,x:ev.clientX,y:ev.clientY,sx:zoomX,sy:zoomY};previewStage.setPointerCapture(ev.pointerId);previewStage.classList.add('dragging');});
previewStage.addEventListener('pointermove',ev=>{if(!zoomDrag||zoomDrag.id!==ev.pointerId)return;zoomX=zoomDrag.sx+ev.clientX-zoomDrag.x;zoomY=zoomDrag.sy+ev.clientY-zoomDrag.y;applyPreviewZoom();});
function endZoomDrag(ev){if(!zoomDrag||zoomDrag.id!==ev.pointerId)return;zoomDrag=null;previewStage.classList.remove('dragging');if(previewStage.hasPointerCapture(ev.pointerId))previewStage.releasePointerCapture(ev.pointerId);}
previewStage.addEventListener('pointerup',endZoomDrag);previewStage.addEventListener('pointercancel',endZoomDrag);previewStage.addEventListener('lostpointercapture',endZoomDrag);
previewStage.addEventListener('dragstart',ev=>{if(document.fullscreenElement===previewStage)ev.preventDefault()});
document.addEventListener('fullscreenchange',resetPreviewZoom);
function navWorks(){const all=state?.jobs.filter(j=>j.status==='done')||[];const filtered=all.filter(j=>choice.filter==='all'||(choice.filter==='image')===(j.mode==='t2i'));return filtered.some(j=>j.id===selected)?filtered:all;}
function stepWork(delta){const rows=navWorks();if(rows.length<2)return;const i=rows.findIndex(j=>j.id===selected);show(rows[(i+delta+rows.length)%rows.length]);}
function previewNav(){for(const [delta,label,text] of [[-1,'上一张作品','‹'],[1,'下一张作品','›']]){const btn=document.createElement('button');btn.className='preview-arrow '+(delta<0?'prev':'next');btn.title=label;btn.setAttribute('aria-label',label);btn.textContent=text;btn.onclick=()=>stepWork(delta);$('stage').append(btn);}const zoom=document.createElement('button');zoom.id='zoomReset';zoom.className='preview-zoom-overlay';zoom.title='滚轮缩放，按住鼠标拖动；点击恢复大小';zoom.textContent='100% · 重置';zoom.onclick=resetPreviewZoom;$('stage').append(zoom);ensureFullscreenClose();}

function show(j){
 if(!j||j.status!=='done'||j.id===selected)return;
 selected=j.id;
 const video=j.mode!=='t2i',media=document.createElement(video?'video':'img'),url='/file/'+j.file;
 if(video){
  media.muted=true;media.controls=true;media.playsInline=true;media.loop=false;media.autoplay=true;media.poster='/file/'+j.id+'.jpg';
 }else media.alt=j.prompt;
 media.src=url;media.onerror=()=>toast('文件无法播放，请检查作品目录');
 $('stage').replaceChildren(media);$('details').hidden=false;resetPreviewZoom();previewNav();
 $('mediaTag').textContent=(j.kind==='mix'?'混剪':j.kind==='stitch'?'拼接':titles[j.mode])+'  /  '+j.target.join(' × ')+(video?'  ·  '+j.seconds+'s  ·  '+(['grok','aliyun'].includes(j.provider)?(j.native_fps&&j.provider==='grok'?j.native_fps+' fps':'平台原始帧率'):'24 fps'):'  ·  PNG');
 $('params').textContent=j.model+' · '+(video?'生成 '+j.width+' × '+j.height+' · ':'')+(j.seed==null?'':'种子 '+j.seed+' · ')+elapsed(j.elapsed);
 $('caption').textContent=j.prompt;$('caption').classList.remove('open');$('caption').title='点击展开或收起';
 $('save').href=url;$('save').download='智统视觉-'+j.file;
 const local=(j.provider||'local')==='local'&&!['stitch','mix'].includes(j.kind);
 $('editMix').hidden=j.kind!=='mix';$('reuse').hidden=j.kind==='mix';
 $('subtitleAction').textContent=j.mix_srt?'校对 / 下载 SRT':'识别字幕';
 $('subtitleAction').hidden=!video||j.has_audio===false||local;
 $('qualityStamp').textContent=j.kind==='mix'?(j.subtitle_warning||'本机混剪 · 24 fps · 独立副本'):!video?'PNG 原图':local?'本机无声 · 8 → 24 帧/秒'+(j.motion==='hold'?' · 原帧节奏':j.motion==='smooth'?' · 流畅补帧':''):j.provider==='autodl'?'云端生成 · 24 帧/秒':'MP4 视频';
 $('animate').hidden=video;$('continueClip').hidden=!video;
 if(j.estimated_cost_cny!==undefined)$('params').textContent+=' · 估算 ¥'+j.estimated_cost_cny;
 if(j.estimated_cost_usd!==undefined)$('params').textContent+=' · 估算 $'+j.estimated_cost_usd;
 historyView();
}
$('caption').onclick=()=>$('caption').classList.toggle('open');
$('copy').onclick=async()=>{try{await navigator.clipboard.writeText(jobById(selected).prompt);toast('描述已复制')}catch{toast('请选中描述文字后手动复制')}};
$('reuse').onclick=async()=>{await restore(jobById(selected));toast(['fal','aliyun'].includes(jobById(selected).provider)?'原渠道已停用，已切换为本地，请核对参数':'已填入可复用的生成参数')};
$('animate').onclick=async()=>{
 const j=jobById(selected);if(j?.mode!=='t2i')return;
 await loadSource(await (await fetch('/file/'+j.file)).blob());
 $('seed').value='';setChoice('style','plain');$('srcBlock').scrollIntoView({block:'nearest'});toast('首帧已就绪，请描述想要的动作');
};
$('continueClip').onclick=async()=>{
 const v=$('stage').querySelector('video');if(!v||!Number.isFinite(v.duration))return toast('请先等待视频加载');
 try{v.pause();await new Promise((resolve,reject)=>{const timer=setTimeout(()=>reject(new Error('读取尾帧超时')),4000);v.addEventListener('seeked',()=>{clearTimeout(timer);resolve()},{once:true});v.currentTime=Math.max(0,v.duration-.06)});const c=document.createElement('canvas');c.width=v.videoWidth;c.height=v.videoHeight;c.getContext('2d').drawImage(v,0,0);const blob=await new Promise(r=>c.toBlob(r,'image/png'));await loadSource(blob);$('seed').value='';toast('尾帧已选为下一段首帧，可继续生成');}catch(e){toast(e.message)}
};
$('stitch').onclick=()=>{const box=$('stitchList');box.replaceChildren();const picked=[];for(const j of state.jobs.filter(j=>j.status==='done'&&j.seconds)){const row=document.createElement('label');row.className='stitch-row';const c=document.createElement('input');c.type='checkbox';const t=document.createElement('span');t.textContent=j.seconds+'秒 · '+j.prompt.slice(0,50);c.onchange=()=>{if(c.checked)picked.push(j.id);else picked.splice(picked.indexOf(j.id),1);t.textContent=(c.checked?'第 '+(picked.indexOf(j.id)+1)+' 段 · ':'')+j.seconds+'秒 · '+j.prompt.slice(0,50)};row.append(c,t);box.append(row)}$('stitchGo').onclick=async()=>{if(picked.length<2)return toast('至少选择两条片段');try{$('stitchGo').disabled=true;await post('stitch',{ids:picked});$('stitchDialog').close();await refresh();toast('已提交本机拼接')}catch(e){toast(e.message)}finally{$('stitchGo').disabled=false}};$('stitchDialog').showModal()};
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
  button.append(img,tag);button.onclick=()=>show(j);const holder=document.createElement('div');holder.className='work-thumb';const del=document.createElement('button');del.className='thumb-delete';del.title='删除作品（可恢复）';del.setAttribute('aria-label','删除作品');del.innerHTML=icon('trash');del.onclick=()=>trashWork(j.id);holder.append(button,del);box.append(holder);
 }
}
async function trashWork(id){
 const j=jobById(id);if(!j||!confirm('将以下作品移入回收区？\n\n'+(j.prompt||'').slice(0,70)+'\n\n可以恢复，不会永久删除。'))return;
 try{await post('trash',{id});if(selected===id){selected='';$('details').hidden=true;$('stage').innerHTML='<div id="empty"><img src="/mark.svg" width="40" alt=""><b>请选择其他作品</b></div>';$('mediaTag').textContent=''}await refresh();toast('已移入回收区，可恢复');}catch(e){toast(e.message)}
}
$('trashSelected').onclick=()=>trashWork(selected);
async function purgeRecycled(ids,label){
 if(!ids.length)return;
 if(!confirm(label+'？此操作不可恢复。'))return;
 const clear=$('recycleClear');clear.disabled=true;
 try{const result=await post('purge-recycle',{ids,confirmation:'PERMANENT_DELETE'});await refresh();showRecycle();toast('已彻底删除 '+result.deleted+' 个作品')}
 catch(e){toast(e.message);await refresh();showRecycle()}
 finally{clear.disabled=!(state?.recycle||[]).length}
}
function showRecycle(){
 const box=$('recycleList'),rows=state?.recycle||[],clear=$('recycleClear');
 box.replaceChildren();$('recycleCount').textContent=rows.length+' 个作品';clear.disabled=!rows.length;
 clear.onclick=()=>purgeRecycled(rows.map(j=>j.id),'确认清空回收区内 '+rows.length+' 个作品');
 if(!rows.length){box.textContent='回收区为空';return}
 for(const j of rows){
  const row=document.createElement('div');row.className='row recycle-row';
  const label=document.createElement('span');label.textContent=(j.seconds?j.seconds+'秒 · ':'图片 · ')+j.prompt.slice(0,55);
  const btn=document.createElement('button');btn.className='quiet';btn.textContent='恢复';btn.onclick=async()=>{try{await post('restore-trash',{id:j.id});await refresh();showRecycle();toast('作品已恢复')}catch(e){toast(e.message)}};
  const del=document.createElement('button');del.className='quiet danger';del.textContent='彻底删除';del.onclick=()=>purgeRecycled([j.id],'确认彻底删除这件作品');
  const actions=document.createElement('div');actions.className='recycle-actions';actions.append(btn,del);row.append(label,actions);box.append(row)
 }
}
$('recycleOpen').onclick=()=>{showRecycle();$('recycleDialog').showModal()};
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
   row.innerHTML='<div class="row"><b></b><div class="inline job-actions"><button class="link"></button></div></div><small></small>';
   row.querySelector('b').textContent=(j.provider==='grok'?'Grok · ':'')+(j.kind==='mix'?'混剪':titles[j.mode])+' · '+j.prompt;
   const action=row.querySelector('button');
   const recovering=j.status==='error'&&j.remote_id&&!j.remote_failed&&['autodl','aliyun','grok'].includes(j.provider);action.textContent=recovering?'恢复原任务':j.status==='error'?'复用参数':j.provider==='grok'&&j.status==='running'?'停止等待':'取消';
   action.onclick=async()=>{try{if(recovering){await post('recover',{id:j.id})}else if(j.status==='error'){seenErrors.add(j.id);await restore(j)}else await post('cancel',{id:j.id});await refresh()}catch(e){toast(e.message)}};
   if(j.status==='error'){const del=document.createElement('button');del.className='link danger';del.textContent='删除';del.title='只移除失败记录，不影响已完成作品';del.onclick=async()=>{if(!confirm('删除此失败记录？不会删除已完成的作品，也不会取消仍在云端运行的任务。'))return;try{await post('dismiss-error',{id:j.id});await refresh();toast('失败记录已删除')}catch(e){toast(e.message)}};row.querySelector('.job-actions').append(del)}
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
  const res=await fetch('/api/state'+(choice.provider==='autodl'?'?gpu=1':''),{signal:AbortSignal.timeout(5000)});
  const data=await res.json();
  if(n!==refreshNo||stopped)return;
  const init=!online||state?.version!==data.version||JSON.stringify(state?.missing)!==JSON.stringify(data.missing)||state?.image!==data.image||state?.video!==data.video||JSON.stringify(state?.cloud)!==JSON.stringify(data.cloud)||JSON.stringify(state?.gpu)!==JSON.stringify(data.gpu);
  const latest=data.jobs.find(j=>j.status==='done');
  const changed=latest&&(!state||latest.id!==state.jobs.find(j=>j.status==='done')?.id);
  state=data;online=true;$('status').classList.add('online');
  $('status').querySelector('span').textContent=!state.tools_ready?'请重新启动服务':state.jobs.some(busy)?'任务生成中':state.image&&state.video?'本机就绪':'正在准备模型';
  $('status').title='仅本机访问 · 可用内存 '+data.memory+' GB';
  if(init){
   for(const id of ['openChat','promptAsk','openMix','mixFromLibrary']){
    $(id).disabled=!state.tools_ready;$(id).title=state.tools_ready?'':'请退出服务并从桌面重新打开工作室';
   }
 
  }
  if(init||changed)formView();else gpuView();
  if(changed)show(latest);
  historyView();queueView();
 }catch{
  if(n!==refreshNo||stopped)return;
  online=false;$('status').classList.remove('online');$('status').querySelector('span').textContent='连接中断';
  $('generate').disabled=true;$('hint').textContent='请双击桌面快捷方式重新启动';
 }
}
function cloudForm(cfg){
 cfg=cfg||{};
 $('openaiKey').value=$('deepseekKey').value=$('grokKey').value='';$('autodlKey').value='';$('billing').checked=!!cfg.billing;
 const supported=Object.hasOwn(cfg,'deepseek');
 $('grokKey').disabled=$('saveCloud').disabled=$('clearCloud').disabled=!supported;
 $('cloudState').textContent=supported?'Grok '+(cfg.grok?'已配置':'未配置')+' · AutoDL '+(cfg.autodl?'已配置':'未配置')+' · OpenAI '+(cfg.openai?'已配置':'未配置')+' · DeepSeek '+(cfg.deepseek?'已配置':'未配置')+'。尚未验证权限和余额。':'请退出服务后从桌面重新打开新版工作室。';
}
$('cloudSettings').onclick=()=>{cloudForm(state?.cloud);$('cloudDialog').showModal()};
$('saveCloud').onclick=async()=>{
 try{
  const cfg=await post('cloud-config',{openai:$('openaiKey').value,deepseek:$('deepseekKey').value,grok:$('grokKey').value,autodl:$('autodlKey').value,billing:$('billing').checked});
  cloudForm(cfg);await refresh();toast('配置已保存在本机，未提交任何生成任务');
 }catch(e){toast(e.message)}
};
$('clearCloud').onclick=async()=>{
 if(!Object.hasOwn(state?.cloud||{},'deepseek'))return toast('请先重新打开新版工作室。');
 if(!window.confirm('清除本机 Grok、AutoDL、OpenAI 和 DeepSeek 密钥？不会取消已租用的云显卡。'))return;
 try{cloudForm(await post('cloud-config',{clear:true,billing:false}));await refresh();toast('已清除所列渠道的密钥')}catch(e){toast(e.message)}
};
$('folder').onclick=()=>post('folder').catch(e=>toast(e.message));
$('help').onclick=()=>$('guide').showModal();
$('quit').onclick=()=>state?.jobs.some(busy)?toast('还有任务未完成，请先取消或等生成结束'):$('confirmQuit').showModal();
document.querySelectorAll('.close').forEach(btn=>btn.onclick=()=>btn.closest('dialog').close());
$('exit').onclick=async()=>{
 $('confirmQuit').close();
 try{await post('exit');stopped=true;document.body.innerHTML='<main class="shell"><h2>智统视觉已退出。双击桌面快捷方式可重新启动。</h2></main>'}catch(e){toast(e.message)}
};

let useKeyframe=false,lastLocalLevel='normal',lastLocalDuration='2';
const guided=()=>choice.provider==='local'&&choice.mode==='t2v'&&useKeyframe;
function renderSettings(){
 const local=choice.provider==='local',image=choice.mode==='t2i';
 if(!local&&!(image&&choice.provider==='autodl'))return {};
 const extra={compose:choice.mode!=='i2v'&&$('compose').checked};
 if(guided())Object.assign(extra,{keyframe:true,still_prompt:$('stillPrompt').value.trim()});
 if(!image)Object.assign(extra,{motion:$('motion').value,full_vae:choice.level==='normal'&&$('fullVae').checked});
 return extra;
}
function renderView(){
 const local=choice.provider==='local',photo=choice.mode==='t2i',movie=choice.mode==='t2v';
 $('renderSetup').hidden=!local&&!(photo&&choice.provider==='autodl');
 if($('renderSetup').hidden)return [];
 const legacy=movie&&!guided()&&choice.level==='draft';
 const full=choice.level==='fine'||renderSettings().full_vae;
 const profile=photo?'image':legacy?'legacy':full?'full':'fast';
 const missing=local?[...(state?.missing?.[profile]||[]),...(guided()?state?.missing?.image||[]:[])]:[];
 $('renderTitle').textContent=movie?'生成方式':photo?'画面优化':'运动优化';
 $('renderRoute').textContent=ltxStill()?'LTX-2.5 · 单帧':photo?'Z-Image Turbo':guided()?'Z-Image → FastWan':legacy?'Wan 2.1':'FastWan 2.2';
 $('localPath').hidden=!movie;
 $('directMode').setAttribute('aria-pressed',String(!guided()));
 $('guidedMode').setAttribute('aria-pressed',String(guided()));
 $('firstDescription').hidden=!guided();
 $('composeRow').hidden=!movie&&!photo;
 $('videoOptions').hidden=photo;
 $('fullRow').hidden=choice.level!=='normal';
 $('motionLabel').textContent=($('motion').value==='hold'?'原帧节奏':'流畅补帧')+' · '+(full?'完整解码':'快速解码');
 $('renderNote').textContent=missing.length?'此组合缺少 '+missing.join('、'):photo?'只为简短描述补充细节。需要严格按原文生成时，可取消勾选。':
   (guided()?'多画一张首帧，适合突出主体和材质，耗时更长。':legacy?'轻量档用于构图预览，商用授权待核。':movie?'适合直接尝试动作。想更好地保留主体细节，可选先画后动。':'首帧取自所选图片，建议只写动作和运镜。')+
   ' 本机无声，8 帧/秒导出为 24 帧/秒。'+(full?'完整解码可能消耗数十分钟。':'');
 return missing;
}
$('directMode').onclick=()=>{useKeyframe=false;formView()};
$('guidedMode').onclick=()=>{useKeyframe=true;formView()};
for(const id of ['motion','fullVae','compose'])$(id).onchange=formView;
function rowText(container,label,value){
 const tag=document.createElement('strong'),p=document.createElement('p');
 tag.textContent=label;p.textContent=value;container.append(tag,p);
}
$('compositionView').onclick=async()=>{
 const req={mode:choice.mode,style:choice.style,prompt:$('prompt').value.trim(),...renderSettings()};
 try{
  const plan=await post('compose-preview',req),box=$('renderPreview');box.replaceChildren();
  if(plan.keyframe)rowText(box,'首帧画面',plan.frame_text);
  rowText(box,req.mode==='t2v'?'视频描述':'图片描述',plan.render_text);
  $('renderDialog').showModal();
 }catch(e){toast(e.message)}
};
function downloadText(name,body,mime){
 const a=document.createElement('a'),url=URL.createObjectURL(new Blob([body],{type:mime}));
 a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),5000);
}
$('handoff').onclick=async()=>{
 const id=selected;
 $('handoff').disabled=true;
 try{
  const info=await post('delivery-info',{id}),box=$('deliveryFacts');
  if(selected!==id)return;
  $('deliveryModel').textContent=(info.model||'作品')+' · '+info.file;
  $('deliveryRisk').textContent=info.review;
  box.replaceChildren();
  rowText(box,'文件',info.target.join(' × ')+' · '+(info.bytes/1048576).toFixed(2)+' MB'+(info.seconds?' · '+info.seconds+' 秒':''));
  rowText(box,'SHA-256 校验值',info.sha256);
  if(info.file.endsWith('.mp4')){
   const audio=info.has_audio===false?'无音轨':info.loudness!=null&&info.true_peak!=null?
    '综合响度 '+info.loudness+' LUFS · 真峰值 '+info.true_peak+' dBTP':info.has_audio?'有音轨':'待核';
   rowText(box,'声音',audio+(info.audio_warning?'\n'+info.audio_warning:''));
  }
  const localVideo=(info.provider||'local')==='local'&&info.kind!=='stitch'&&info.file.endsWith('.mp4');
  const save=$('makeLabel'),note=$('deliveryStatus');
  save.hidden=!localVideo;save.disabled=false;
  note.textContent=info.kind==='mix'?'如成片包含 AI 生成内容，可另存带标识的副本。纯实拍请直接保存原版。':localVideo?'副本带可见标识和基础元数据。正式发布还需按平台要求声明。':'仅支持本机直接生成的 MP4 另存标识副本。';
  $('saveReport').onclick=()=>downloadText(id+'-check.json',JSON.stringify(info,null,2),'application/json');
  save.onclick=async()=>{
   if(info.kind==='mix'&&!confirm('请确认成片确实包含 AI 生成素材。将另存带有「含 AI 生成内容」字样的副本，原片不变。'))return;
   save.disabled=true;note.textContent='正在生成独立副本，原件保留…';
   try{const r=await post('delivery-mark',{id,contains_ai:info.kind==='mix'});if(save.dataset.job===id)note.textContent='已保存到交付目录 '+r.folder}
   catch(e){if(save.dataset.job===id){note.textContent=e.message;save.disabled=false}}
  };
  save.dataset.job=id;
  $('handoffDialog').showModal();
 }catch(e){toast(e.message)}finally{$('handoff').disabled=false}
};
$('openDelivery').onclick=()=>post('delivery-folder').catch(e=>$('deliveryStatus').textContent=e.message);

const subtitleDrafts=new Map(),subtitleNotes=new Map(),subtitleButton=$('subtitleAction');
function subtitleCues(s){
 const blocks=s.replace(/\r/g,'').trim().split(/\n\s*\n/);
 const seconds=m=>Number(m[0])*3600+Number(m[1])*60+Number(m[2])+Number(m[3])/1000;
 let last=0;
 return blocks.map((block,i)=>{
  const lines=block.trim().split('\n');
  if(/^\d+$/.test(lines[0]))lines.shift();
  const t=lines.shift()?.match(/^(\d{2,}):([0-5]\d):([0-5]\d)[,.](\d{3})\s*-->\s*(\d{2,}):([0-5]\d):([0-5]\d)[,.](\d{3})$/);
  if(!t||!lines.join('').trim())throw Error('第 '+(i+1)+' 条字幕缺少时间或文字，请按 SRT 格式填写。');
  const start=seconds(t.slice(1,5)),end=seconds(t.slice(5));
  if(end<=start||start<last)throw Error('第 '+(i+1)+' 条时间重叠或顺序有误。');
  last=end;
  return new VTTCue(start,end,lines.join('\n').replaceAll('&','&amp;').replaceAll('<','&lt;'));
 });
}
subtitleButton.onclick=async()=>{
 const j=jobById(selected);
 if(!j||j.status!=='done'||j.mode==='t2i')return;
 const id=j.id;
 subtitleButton.disabled=true;
 try{
  if(!subtitleDrafts.has(id)){
   subtitleButton.textContent='识别中…';toast('正在本机识别中文语音');
   const answer=await post('subtitle',{id});
   subtitleDrafts.set(id,answer.srt);
   if(answer.note||answer.low_confidence?.length)subtitleNotes.set(id,answer);
  }
  if(selected!==id)return toast('字幕已就绪，返回原作品可继续校对');
  const d=document.createElement('dialog');d.id='subtitleDialog';
  d.innerHTML='<h2>本地字幕校对</h2><p data-title></p><p>播放时可预览修改。已有画面文字不会被消除，刷新前请下载草稿。</p><video controls playsinline></video><textarea aria-label="SRT 字幕草稿" spellcheck="false"></textarea><p data-error role="status"></p><div class="inline"><button type="button" data-save>下载 SRT</button><button type="button" class="quiet" data-close>关闭</button></div>';
  d.querySelector('[data-title]').textContent='作品 '+id;
  if(subtitleNotes.has(id)){
   const note=subtitleNotes.get(id);
   if(note.note)d.querySelector('[data-title]').textContent=note.note;
   if(note.original){
    const original=document.createElement('details'),summary=document.createElement('summary'),pre=document.createElement('pre');
    summary.textContent='查看首次识别结果';pre.textContent=note.original;
    original.append(summary,pre);d.querySelector('textarea').after(original);
   }
   if(note.low_confidence?.length){
    const box=document.createElement('div');box.className='lowConf';
    const title=document.createElement('p');
    title.textContent='低置信度字幕（来源：'+(note.confidence_source||'本地识别')+'）。请听原声后修改，标记可删。';
    box.append(title);
    for(const row of note.low_confidence){
     const item=document.createElement('p');
     item.textContent='第 '+row.index+' 条'+(row.score!=null?' · 平均把握 '+row.score:'')+' · '+(row.text||'');
     box.append(item);
    }
    d.querySelector('textarea').before(box);
   }
  }
  const area=d.querySelector('textarea'),video=d.querySelector('video'),save=d.querySelector('[data-save]'),hint=d.querySelector('[data-error]');
  $('stage').querySelector('video')?.pause();
  video.src='/file/'+j.file;
  const track=video.addTextTrack('subtitles','校对稿','zh');track.mode='showing';
  area.value=subtitleDrafts.get(id);
  area.oninput=()=>{
   subtitleDrafts.set(id,area.value);
   while(track.cues?.length)track.removeCue(track.cues[0]);
   try{
    const cues=subtitleCues(area.value);
    for(const cue of cues)track.addCue(cue);
    hint.textContent=cues.at(-1).end>video.duration+.1?'末条字幕超出片长，请核对。':'';
    save.disabled=false;
   }catch(e){hint.textContent=e.message;save.disabled=true}
  };
  video.onloadedmetadata=area.oninput;area.oninput();
  save.onclick=()=>downloadText(id+'-subtitles.srt','\ufeff'+area.value,'text/plain;charset=utf-8');
  d.querySelector('[data-close]').onclick=()=>d.close();
  d.onclose=()=>{video.pause();d.remove()};
  document.body.append(d);d.showModal();
 }catch(e){toast(e.message)}finally{subtitleButton.disabled=false;subtitleButton.textContent='识别字幕'}
};
formView();refresh();setInterval(refresh,1800);

/* Studio navigation and compact parameter panels */
(()=>{
 const buttons=[...document.querySelectorAll('#quickControls button')];
 function reveal(id){
  for(const b of buttons){
   const active=b.dataset.pane===id;
   b.setAttribute('aria-expanded',String(active));
   $(b.dataset.pane).hidden=!active;
  }
 }
 for(const b of buttons){
  b.setAttribute('aria-controls',b.dataset.pane);
  b.onclick=()=>reveal($(b.dataset.pane).hidden?b.dataset.pane:null);
 }
 function summaries(){
  const label=id=>$(id).querySelector('[aria-pressed=true]')?.textContent.trim()||'';
  const values=[{local:'本地',autodl:'AutoDL',grok:'Grok'}[choice.provider],label('style'),
   ({wide:'16:9',tall:'9:16',square:'1:1'})[choice.aspect]+(choice.mode==='t2i'?'':' · '+choice.seconds+'s'),
   choice.provider==='autodl'&&choice.mode!=='t2i'?'镜头导演':'优化 / 批量'];
  buttons.forEach((b,i)=>b.querySelector('small').textContent=values[i]);
 }
 const watch=new MutationObserver(summaries);
 for(const id of ['style','provider','mode','seconds','aspect','level'])watch.observe($(id),{attributes:true,subtree:true,attributeFilter:['aria-pressed']});
 summaries();reveal(null);
 $('toSkills').onclick=()=>$('skillOpen').click();
 $('toWorks').onclick=()=>document.querySelector('.library').scrollIntoView({block:'start'});
 $('toCreate').onclick=()=>{reveal(null);$('mode').scrollIntoView({block:'start'});$('prompt').focus({preventScroll:true})};
 document.addEventListener('focusin',e=>{
  if(e.target.closest('.optionPane'))reveal(e.target.closest('.optionPane').id);
 });
})();
