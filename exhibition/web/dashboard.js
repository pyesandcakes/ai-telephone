const incoming = new URLSearchParams(location.hash.slice(1)).get('token');
if(incoming)sessionStorage.setItem('exhibition-token',incoming);
const token = incoming || sessionStorage.getItem('exhibition-token');
history.replaceState(null,'',location.pathname);
const headers = {Authorization:'Bearer '+token};
const screenChannel=typeof BroadcastChannel!=='undefined'?new BroadcastChannel('ai-telephone-screens'):null;
const $ = id=>document.getElementById(id);
async function action(action,id,value){
 try { const r=await fetch('/api/action',{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify({action,id,value})});const d=await r.json();if(!r.ok)throw Error(d.error);if(action==='reveal'&&d.advanced&&screenChannel)screenChannel.postMessage('refresh');$('notice').textContent='Saved.';await refresh(); }catch(e){$('notice').textContent=e.message;}
}
$('image-screen').onclick=()=>window.open('/image#token='+encodeURIComponent(token),'_blank');
$('text-screen').onclick=()=>window.open('/text#token='+encodeURIComponent(token),'_blank');
$('present').onclick=()=>window.open('/display#token='+encodeURIComponent(token),'_blank');
$('reveal').onclick=()=>action('reveal');$('end').onclick=()=>action('end');
document.addEventListener('keydown',e=>{if(e.code==='Space'&&!e.repeat&&!['INPUT','TEXTAREA','BUTTON'].includes(document.activeElement.tagName)){e.preventDefault();action('reveal');}});
$('clear').onclick=()=>action('clear');$('pause').onclick=()=>action('pause',null,true);$('resume').onclick=()=>action('pause',null,false);$('skip').onclick=()=>action('skip');$('reset').onclick=()=>action('reset');$('set').onclick=()=>action('iterations',null,Number($('iterations').value));
async function privateImage(url,img){const r=await fetch(url,{headers});if(!r.ok)return;const u=URL.createObjectURL(await r.blob());img.onload=()=>URL.revokeObjectURL(u);img.src=u;img.hidden=false;}
async function refresh(){
 const r=await fetch('/api/dashboard',{headers});if(!r.ok)throw Error('Open the authenticated link printed by the launcher.');const d=await r.json();
 $('health').textContent=`${d.processing_enabled?'AI processing enabled':'Upload only — AI processing off; queued photos wait for option 3'} · ${d.paused?'Paused':'Accepting submissions'} · ${d.submissions} submissions · ${d.generated_images} generated images · Frame ${d.current_iteration} · ${(d.archive_bytes/1024**2).toFixed(1)} MB archived · ${(d.free_bytes/1024**3).toFixed(1)} GB free · Archive: ${d.archive} (${d.archive_status}) · Upload gateway: ${d.gateway} · OneDrive cloud sync: ${d.cloud_sync}`;
 if(d.display_client) $('health').textContent=`Mac display and button only · ${d.display_connected?'Connected to PC':'PC unavailable; cached playback only'} · Generation and OneDrive archive are on the PC`;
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
 if(d.session) $('notice').textContent=`Buffered: ${d.session.ready_frames||0} · Shown: ${d.session.revealed||0}`;
 const f=await (await fetch('/api/frame',{headers})).json();$('caption').textContent=f.caption||(d.jobs.some(j=>j.status==='pending')?'A memory has arrived. Preparing its images.':'Waiting for a memory.');if(f.iteration)await privateImage('/frame.png',$('live'));else $('live').hidden=true;
}
async function poll(){try{await refresh();}catch(e){$('notice').textContent=e.message;}setTimeout(poll,4000);}poll();
