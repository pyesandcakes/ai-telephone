const token = new URLSearchParams(location.hash.slice(1)).get('token');
history.replaceState(null,'',location.pathname);
const headers = {Authorization:'Bearer '+token};
const $ = id=>document.getElementById(id);
async function action(action,id,value){
 try { const r=await fetch('/api/action',{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify({action,id,value})});const d=await r.json();if(!r.ok)throw Error(d.error);$('notice').textContent='Saved.';await refresh(); }catch(e){$('notice').textContent=e.message;}
}
$('clear').onclick=()=>action('clear');$('pause').onclick=()=>action('pause',null,true);$('resume').onclick=()=>action('pause',null,false);$('skip').onclick=()=>action('skip');$('reset').onclick=()=>action('reset');$('set').onclick=()=>action('iterations',null,Number($('iterations').value));
async function privateImage(url,img){const r=await fetch(url,{headers});if(!r.ok)return;const u=URL.createObjectURL(await r.blob());img.onload=()=>URL.revokeObjectURL(u);img.src=u;img.hidden=false;}
async function refresh(){
 const r=await fetch('/api/dashboard',{headers});if(!r.ok)throw Error('Open the authenticated link printed by the launcher.');const d=await r.json();
 $('health').textContent=`${d.processing_enabled?'AI processing enabled':'Upload only — AI processing off; queued photos wait for option 3'} · ${d.paused?'Paused':'Accepting submissions'} · ${d.submissions} submissions · ${d.generated_images} generated images · Frame ${d.current_iteration} · ${(d.archive_bytes/1024**2).toFixed(1)} MB archived · ${(d.free_bytes/1024**3).toFixed(1)} GB free · Archive: ${d.archive} (${d.archive_status}) · Upload gateway: ${d.gateway} · OneDrive cloud sync: ${d.cloud_sync}`;
 if(d.runtime_error) $('notice').textContent=d.runtime_error;
 $('jobs').replaceChildren();
 for(const job of d.jobs.slice().reverse()){
  const box=document.createElement('section');box.className='job';const text=document.createElement('p');text.textContent=`${job.id.slice(0,8)} · ${job.status} · ${job.submitted}${job.error?' · '+job.error:''}`;box.append(text);
  if(['pending','queued'].includes(job.status)){const image=document.createElement('img');image.alt='Private moderation preview';box.append(image);privateImage('/preview/'+job.id,image);}
  const actions=job.status==='pending'?['approve','reject']:job.status==='queued'?['reject']:['error','interrupted'].includes(job.status)?['retry','recover']:['completed','stopped','recovered'].includes(job.status)&&!job.cleaned?['cleanup']:[];
  for(const name of actions){const b=document.createElement('button');b.textContent=name;b.onclick=()=>action(name,job.id);box.append(b);}
  $('jobs').append(box);
 }
 const f=await (await fetch('/api/frame',{headers})).json();$('caption').textContent=f.caption||(d.jobs.some(j=>j.status==='pending')?'A memory has arrived. Waiting for approval.':'Waiting for a memory.');if(f.iteration)await privateImage('/frame.png',$('live'));else $('live').hidden=true;
}
async function poll(){try{await refresh();}catch(e){$('notice').textContent=e.message;}setTimeout(poll,4000);}poll();
