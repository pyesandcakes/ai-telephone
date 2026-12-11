const incoming = new URLSearchParams(location.hash.slice(1)).get('token');
if(incoming)sessionStorage.setItem('exhibition-token',incoming);
let token = incoming || sessionStorage.getItem('exhibition-token');
history.replaceState(null,'',location.pathname);
const headers = {Authorization:'Bearer '+token};
const screenChannel=typeof BroadcastChannel!=='undefined'?new BroadcastChannel('ai-telephone-screens'):null;
let remoteControl=false,currentSession=null,currentRevealed=0,lastAction=null;
let autoEndDeadline=null;
const $ = id=>document.getElementById(id);
$('unlock').hidden=!!token;
$('unlock').onsubmit=async event=>{
 event.preventDefault();token=$('control-key').value.trim();headers.Authorization='Bearer '+token;
 sessionStorage.setItem('exhibition-token',token);$('control-key').value='';
 try{await refresh();$('unlock').hidden=true;$('notice').textContent='Controls unlocked.';}catch(e){$('unlock').hidden=false;$('notice').textContent=e.message;}
};
async function action(action,id,value){
 try { const guarded=remoteControl&&currentSession&&['reveal','end'].includes(action);
 const payload=guarded?{action,session:currentSession,iteration:currentRevealed+1}:{action,id,value};
 const r=await fetch(guarded?'/api/display-action':'/api/action',{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify(payload)});const d=await r.json();if(!r.ok)throw Error(d.error);lastAction=action;const advanced=d.advanced||(d.accepted&&!d.already_applied);if(action==='reveal'&&advanced&&screenChannel)screenChannel.postMessage('refresh');$('notice').textContent=action==='end'?'Ending this turn…':action==='reveal'?(advanced?'Image revealed.':'Next image is still preparing.'):'Saved.';await refresh(); }catch(e){$('notice').textContent=e.message;}
}
$('image-screen').onclick=()=>window.open('/image#token='+encodeURIComponent(token),'_blank');
$('text-screen').onclick=()=>window.open('/text#token='+encodeURIComponent(token),'_blank');
$('present').onclick=()=>window.open('/display#token='+encodeURIComponent(token),'_blank');
$('reveal').onclick=()=>action('reveal');$('end').onclick=()=>action('end');
document.addEventListener('keydown',e=>{if(e.code==='Space'&&!e.repeat&&!['INPUT','TEXTAREA','BUTTON','SELECT'].includes(document.activeElement.tagName)){e.preventDefault();action('reveal');}});
$('pause').onclick=()=>action('pause',null,true);$('resume').onclick=()=>action('pause',null,false);$('set').onclick=()=>action('iterations',null,Number($('iterations').value));
$('save-appearance').onclick=()=>action('appearance',null,$('appearance').value);
async function privateImage(url,img){const r=await fetch(url,{headers});if(!r.ok)return;const u=URL.createObjectURL(await r.blob());img.onload=()=>URL.revokeObjectURL(u);img.src=u;img.hidden=false;}
async function refresh(){
 const r=await fetch('/api/dashboard',{headers});if(!r.ok){$('unlock').hidden=false;throw Error('Unlock controls with the PC control key. If Access has expired, reload this page to sign in again.');}
 const type=r.headers.get('Content-Type')||'';
 if(!type.includes('application/json'))throw Error('Cloudflare Access sign-in has expired. Reload this page to sign in again.');
 const d=await r.json();$('unlock').hidden=true;
 $('health').textContent=`${d.processing_enabled?'AI processing enabled':'Upload only — AI processing off; queued photos wait for option 3'} · ${d.paused?'Intake paused':d.session?'Visitor turn reserved':d.uploading?'Receiving photo':'Ready for next visitor'} · ${d.submissions} submissions · ${d.generated_images} generated images · Frame ${d.current_iteration} · ${(d.archive_bytes/1024**2).toFixed(1)} MB archived · ${(d.free_bytes/1024**3).toFixed(1)} GB free · Archive: ${d.archive} (${d.archive_status}) · Upload gateway: ${d.gateway} · OneDrive cloud sync: ${d.cloud_sync}`;
 if(d.display_client) $('health').textContent=`Mac display and button only · ${d.display_connected?'Connected to PC':'PC unavailable; cached playback only'} · Generation and OneDrive archive are on the PC`;
 const job=d.session;if(!job&&lastAction==='end'){lastAction=null;$('notice').textContent='';}remoteControl=!d.display_client;currentSession=job&&job.id;currentRevealed=job&&job.revealed||0;
 const remaining=d.auto_end_remaining_seconds;
 if(job&&job.recap_pending)$('notice').textContent='Showing the closing gallery…';
 else if($('notice').textContent==='Showing the closing gallery…')$('notice').textContent='';
 autoEndDeadline=job&&typeof remaining==='number'&&Number.isFinite(remaining)?Date.now()+Math.max(0,remaining)*1000:null;
 renderAutoEnd();
 $('generation-progress').hidden=!job;
 if(job){
  const total=Math.max(1,Number(job.iterations||d.iterations||1));
  const prepared=Math.max(0,Math.min(total,Number(job.generation_ready_frames??job.ready_frames??0)));
  const percent=Math.floor(prepared/total*100);
  $('generation-meter').value=percent;
  $('generation-label').textContent=`Preparation ${percent}% · ${prepared} of ${total} images ready`;
  const stopped=['error','interrupted','stopped','cancelled','recovered'].includes(job.status);
  $('generation-detail').textContent=(d.display_client&&!d.display_connected?'Connection lost · Last reported progress. ':stopped?'Preparation stopped. ':prepared===total?'All images prepared. ':'Updates when each image finishes processing. ')+
    'Includes the original photo.'+(job.appearance_mode==='slow-drift'?' Slow drift mode.':' Text-only mode.')+(d.display_client?` ${job.cached_frames??job.ready_frames??0} downloaded to this Mac.`:'');
 }
 const perf=job&&job.performance;
 const secs=n=>typeof n==='number'&&Number.isFinite(n)?n.toFixed(2)+' s':'—';
 if(perf){
  const t=perf.timings||{},g=perf.generation||{},v=perf.vision_metrics||{};
  $('performance').textContent=`Last prepared image ${perf.iteration} · Generation ${secs(t.generation_seconds)} · Description ${secs(t.vision_seconds)} · Saving/export ${secs(t.storage_and_export_seconds)} · Total before display ${secs(t.total_before_display_seconds)}`+
   (typeof v.load_duration==='number'?` · Vision model loading ${secs(v.load_duration/1e9)}`:'')+
   (typeof g.torch_peak_allocated_bytes==='number'?` · Image generation peak GPU allocation ${(g.torch_peak_allocated_bytes/1024**3).toFixed(2)} GB (PyTorch only)`:'')+
   (g.prompt_encoding?` · Caption ${g.prompt_encoding.content_tokens} tokens / ${g.prompt_encoding.windows} CLIP window(s), no text discarded`:'')+
   (d.display_client&&!d.display_connected?' · Last reported; PC disconnected.':'');
 }else $('performance').textContent='Performance measurements appear after an image finishes.';
 const supported=(d.appearance_modes||['text-only']).includes('slow-drift');
 $('appearance').disabled=!supported;$('save-appearance').disabled=!supported;
 if(!$('appearance').dataset.loaded||lastAction==='appearance'){$('appearance').value=d.appearance_mode||'text-only';$('appearance').dataset.loaded='true';if(lastAction==='appearance')lastAction=null;}
 $('appearance-help').textContent=supported?'Applies to the next visitor. Slow drift uses the original photo for the first 3 transformations, then returns to text-only. Likeness is not guaranteed.':'This PC host supports text-only generation. Update the PC host to enable Slow drift.';
 if(!$('iterations').dataset.loaded){$('iterations').value=d.iterations;$('iterations').dataset.loaded='true';}
 $('pause').hidden=!!d.paused;$('resume').hidden=!d.paused;$('end').disabled=!job&&!d.uploading;
 $('turn-state').textContent=job?['error','interrupted'].includes(job.status)?'This turn needs attention':job.close_requested?'Ending turn safely…':`${job.status==='completed'?'Ready to play':'Preparing images'} · ${job.ready_frames||0} ready · ${job.revealed||0} shown`:d.uploading?'Receiving a photo…':d.paused?'Intake paused':d.display_client&&!d.display_connected?'PC disconnected · Waiting to reconnect':'Ready for the next visitor';
 $('turn-help').textContent=job?'Press Next image (or Space) to reveal a prepared image. End turn releases the installation for another visitor.':'One visitor at a time. Uploads start generation automatically.';
 if(d.runtime_error) $('notice').textContent=d.runtime_error;
 $('jobs').replaceChildren();
 for(const job of d.jobs.slice().reverse()){
  const box=document.createElement('section');box.className='job';const text=document.createElement('p');text.textContent=`${job.id.slice(0,8)} · ${job.status} · ${job.submitted}${job.error?' · '+job.error:''}`;box.append(text);
  if(['pending','queued'].includes(job.status)&&!d.auto_accept){const image=document.createElement('img');image.alt='Private moderation preview';box.append(image);privateImage('/preview/'+job.id,image);}
  const actions=job.status==='pending'&&!d.auto_accept?['approve','reject']:job.status==='queued'?[]:['error','interrupted'].includes(job.status)?['retry','recover']:['completed','stopped','recovered'].includes(job.status)&&!job.cleaned?['cleanup']:[];
  for(const name of actions){const b=document.createElement('button');b.textContent=name;b.onclick=()=>action(name,job.id);box.append(b);}
  $('jobs').append(box);
 }
 $('reveal').disabled=!d.session||d.session.ready_frames<=Math.max(1,d.session.revealed||0);

 const f=await (await fetch('/api/frame',{headers})).json();$('caption').textContent=f.caption||(d.jobs.some(j=>j.status==='pending')?'A memory has arrived. Preparing its images.':'Waiting for a memory.');if(f.iteration)await privateImage('/frame.png',$('live'));else $('live').hidden=true;
}
function renderAutoEnd(){
 const node=$('end-countdown');
 node.hidden=autoEndDeadline===null;
 if(!node.hidden){const seconds=Math.max(0,Math.ceil((autoEndDeadline-Date.now())/1000));node.textContent=seconds?`Turn ends automatically in ${seconds}s.`:'Ending turn…';}
}
function countdown(){renderAutoEnd();setTimeout(countdown,250);}countdown();
async function poll(){try{if(token)await refresh();else $('turn-state').textContent='Private operator controls · Unlock to continue';}catch(e){$('notice').textContent=e.message;}setTimeout(poll,autoEndDeadline===null?4000:1000);}poll();
