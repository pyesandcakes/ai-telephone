const incoming=new URLSearchParams(location.hash.slice(1)).get('token');
if(incoming)sessionStorage.setItem('exhibition-token',incoming);
const token=incoming||sessionStorage.getItem('exhibition-token');
history.replaceState(null,'',location.pathname);
const headers={Authorization:'Bearer '+token};
const textOnly=location.pathname==='/text';
if(textOnly)document.body.classList.add('text-screen');
if(location.pathname==='/image')document.body.classList.add('image-screen');
let shown='',objectURL,ready=false,pressing=false;
const screenChannel=typeof BroadcastChannel!=='undefined'?new BroadcastChannel('ai-telephone-screens'):null;
if(screenChannel)screenChannel.onmessage=()=>refresh().catch(()=>{});
const art=document.getElementById('art'),state=document.getElementById('screen-state');
async function reveal(){
 if(!ready||pressing)return;
 pressing=true;
 try{const response=await fetch('/api/action',{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify({action:'reveal'})});const result=await response.json();if(result.advanced){if(screenChannel)screenChannel.postMessage('refresh');art.classList.remove('image-reveal');void art.offsetWidth;art.classList.add('image-reveal');await refresh();}}catch{state.textContent='Connection interrupted. Please ask the operator.';}
 finally{setTimeout(()=>{pressing=false;},650);}
}
document.addEventListener('keydown',e=>{if(e.code==='Space'){e.preventDefault();if(!e.repeat)reveal();}});
async function refresh(){
 const response=await fetch('/api/presentation',{headers});if(!response.ok)throw Error('Open the exhibition display from the operator dashboard.');
 const data=await response.json();ready=data.can_reveal;
 state.textContent={idle:'Tap to send a memory.',ready:'Press the button.',buffering:'Preparing the next memory…',complete:'Your memory has changed.',error:'Please ask the operator.'}[data.phase]||'';
 if(!data.frame){art.hidden=true;shown='';document.getElementById('interpretation').textContent='';return;}
 const id=data.frame.time+':'+data.frame.iteration;
 if(id!==shown){if(!textOnly){const image=await fetch('/frame.png',{headers});if(!image.ok)return;const next=URL.createObjectURL(await image.blob());if(objectURL)URL.revokeObjectURL(objectURL);objectURL=next;art.src=next;art.hidden=false;}shown=id;document.getElementById('interpretation').textContent=data.frame.caption;}
}
async function poll(){try{await refresh();}catch(e){state.textContent=e.message;}setTimeout(poll,500);}poll();
