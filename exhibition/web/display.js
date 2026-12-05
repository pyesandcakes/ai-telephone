const incoming=new URLSearchParams(location.hash.slice(1)).get('token');
if(incoming)sessionStorage.setItem('exhibition-token',incoming);
const token=incoming||sessionStorage.getItem('exhibition-token');
history.replaceState(null,'',location.pathname);
const headers={Authorization:'Bearer '+token};
const textOnly=location.pathname==='/text';
if(textOnly)document.body.classList.add('text-screen');
if(location.pathname==='/image')document.body.classList.add('image-screen');
let shown='',ready=false,pressing=false,session=null,revision=0,prefetching=false,closed=false,pollTimer;
let art=document.getElementById('art');
const state=document.getElementById('screen-state'),caption=document.getElementById('interpretation');
const decoded=new Map();const MAX_IMAGES=6,MAX_BYTES=128*1024*1024;
const key=(sid,index)=>sid+':'+index;
function clearImages(){for(const entry of decoded.values())if(entry.url)URL.revokeObjectURL(entry.url);decoded.clear();}
async function loadImage(sid,index,fallback=false){
 const id=key(sid,index);if(decoded.has(id))return decoded.get(id).promise;
 const entry={url:null,bytes:0};decoded.set(id,entry);
 entry.promise=(async()=>{
  const response=await fetch(fallback?'/frame.png':`/cache/${sid}/${String(index).padStart(6,'0')}.webp`,{headers});
  if(!response.ok)throw Error('Image is not ready.');
  const blob=await response.blob();
  if(closed||decoded.get(id)!==entry)throw Error('Display session changed.');
  entry.url=URL.createObjectURL(blob);
  const image=new Image();image.alt='Current AI Telephone image';image.src=entry.url;
  try{await image.decode();}catch(error){throw Error('Image could not be decoded.');}
  if(closed||decoded.get(id)!==entry){URL.revokeObjectURL(entry.url);throw Error('Display session changed.');}
  entry.image=image;entry.bytes=image.naturalWidth*image.naturalHeight*4;return entry;
 })().catch(error=>{if(entry.url)URL.revokeObjectURL(entry.url);if(decoded.get(id)===entry)decoded.delete(id);throw error;});
 return entry.promise;
}
function prune(sid,current){
 let used=0,count=0;
 for(const [id,entry] of decoded){
  const index=Number(id.split(':').at(-1));
  if(!id.startsWith(sid+':')||index<current||index>=current+MAX_IMAGES||count>=MAX_IMAGES||used+entry.bytes>MAX_BYTES){
   if(entry.url)URL.revokeObjectURL(entry.url);decoded.delete(id);
  }else{used+=entry.bytes;count++;}
 }
}
async function preload(){
 if(textOnly||prefetching||closed)return;prefetching=true;
 try{
  const response=await fetch('/api/buffer',{headers});if(!response.ok)return;
  const buffer=await response.json(),sid=buffer.session;
  if(!sid||sid!==session)return;
  const current=Math.max(1,buffer.revealed||1);prune(sid,current);
  for(const frame of buffer.frames.filter(f=>f.iteration>=current&&f.iteration<current+MAX_IMAGES).sort((a,b)=>a.iteration-b.iteration)){
   if(sid!==session||closed)break;
   const used=[...decoded.values()].reduce((sum,e)=>sum+e.bytes,0);
   const size=(frame.display_dimensions||[2048,2048]).reduce((a,b)=>a*b,1)*4;
   if(used+size>MAX_BYTES&&!decoded.has(key(sid,frame.iteration)))break;
   try{await loadImage(sid,frame.iteration);}catch{break;}
  }
 }catch{}finally{prefetching=false;}
}
function fitText(){
 if(!caption.textContent||location.pathname==='/image')return;
 caption.style.fontSize='';
 const max=parseFloat(getComputedStyle(caption).fontSize),min=14;
 let low=min,high=max;
 // A final scroll fallback remains for an unusually long caption at a tiny viewport.
 for(let i=0;i<8;i++){
  const size=(low+high)/2;caption.style.fontSize=size+'px';
  if(caption.scrollHeight<=caption.clientHeight+1&&caption.scrollWidth<=caption.clientWidth+1)low=size;else high=size;
 }
 caption.style.fontSize=Math.floor(low)+'px';
}
// Refit when Adobe replaces the fallback font, including a late font download.
if(document.fonts){
 document.fonts.ready.then(()=>requestAnimationFrame(fitText));
 document.fonts.addEventListener('loadingdone',()=>requestAnimationFrame(fitText));
}
document.addEventListener('typographychange',()=>requestAnimationFrame(fitText));
window.addEventListener('resize',()=>requestAnimationFrame(fitText));
document.addEventListener('fullscreenchange',()=>requestAnimationFrame(fitText));
document.addEventListener('webkitfullscreenchange',()=>requestAnimationFrame(fitText));
const screenChannel=typeof BroadcastChannel!=='undefined'?new BroadcastChannel('ai-telephone-screens'):null;
if(screenChannel)screenChannel.onmessage=()=>refresh().catch(()=>{});
async function reveal(){
 if(!ready||pressing)return;pressing=true;
 try{
  const response=await fetch('/api/action',{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify({action:'reveal'})});
  const result=await response.json();if(!response.ok)throw Error(result.error||'Controls unavailable.');
  if(result.advanced){if(screenChannel)screenChannel.postMessage('refresh');await refresh();}
 }catch{state.textContent='Connection interrupted. Please ask the operator.';}
 finally{setTimeout(()=>{pressing=false;},650);}
}
document.addEventListener('keydown',e=>{if(e.code==='Space'){e.preventDefault();if(!e.repeat)reveal();}});
async function refresh(){
 const version=++revision;
 const response=await fetch('/api/presentation',{headers});if(!response.ok)throw Error('Open the exhibition display from the operator dashboard.');
 const data=await response.json();if(version!==revision||closed)return;
 ready=data.can_reveal;
 if(session!==data.session){session=data.session;clearImages();shown='';}
 state.textContent={idle:'Tap to send a memory.',ready:'Press the button.',buffering:'Preparing the next memory…',complete:'Your memory has changed.',error:'Please ask the operator.'}[data.phase]||'';
 document.body.classList.toggle('screen-empty',!data.frame);
 if(!data.frame){art.hidden=true;shown='';caption.textContent='';clearImages();return;}
 const id=key(session||data.frame.time,data.frame.iteration);
 if(id!==shown){
  if(!textOnly){
   if(!session)clearImages();
   // Stable frame URLs avoid fetching a different frame if the operator advances again.
   const entry=await loadImage(session||data.frame.time,data.frame.iteration,!session);
   if(version!==revision||closed)return;
   if(art!==entry.image){entry.image.id='art';entry.image.hidden=false;entry.image.classList.add('image-reveal');art.replaceWith(entry.image);art=entry.image;}
   art.hidden=false;document.body.dataset.photoShape=art.naturalWidth/art.naturalHeight>=1.5?'wide':'standard';
  }
  shown=id;caption.textContent=data.frame.caption;caption.scrollTop=0;fitText();
 }
 void preload();
}
window.addEventListener('pagehide',()=>{closed=true;revision++;clearTimeout(pollTimer);clearImages();if(screenChannel)screenChannel.close();});
window.addEventListener('pageshow',event=>{if(event.persisted){closed=false;shown='';poll();}});
async function poll(){if(closed)return;try{await refresh();}catch(e){state.textContent=e.message;}if(!closed)pollTimer=setTimeout(poll,500);}poll();
