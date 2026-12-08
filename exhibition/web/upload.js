const $ = id => document.getElementById(id);
let previewURL;
let submitted = false;
let active = null;
let lastError = '';
const savedKey = 'exhibition-upload';
const ticketKey = 'exhibition-collection-ticket';
if(new URLSearchParams(location.hash.slice(1)).has('invite'))history.replaceState(null,'',location.pathname);
function remember(){sessionStorage.setItem(savedKey,JSON.stringify(active));}
function status(message, visible=false){$('status').textContent=message;$('status').classList[visible?'remove':'add']('sr-only');}
async function get(path, options={}){
  const signal=typeof AbortSignal!=='undefined'&&AbortSignal.timeout?AbortSignal.timeout(10000):undefined;
  return fetch(path,{...options,signal});
}
function idle(){
  submitted=false;active=null;sessionStorage.removeItem(savedKey);
  $('photo').disabled=false;$('photo').value='';$('progress').hidden=true;$('progress').value=0;
  $('choose').textContent='Choose Photo';document.querySelector('.rings').dataset.state='idle';
}
async function intakeState(){
  if(submitted)return;
  try{
    const r=await get('/health');if(r.ok){const d=await r.json();if(submitted)return;
      $('choose').disabled=!d.accepting;$('choose').textContent=d.accepting?(lastError?'Try another photo':'Choose Photo'):'Please wait · In use';
      if(!lastError)status(d.accepting?'Ready for a photo.':'Please wait for the next turn.');
    }
  }catch{if(!submitted){$('choose').disabled=true;$('choose').textContent='Reconnecting…';}}
  setTimeout(intakeState,2000);
}
function showTicket(receipt){
  if(!active||active.receipt!==receipt)return;
  $('ticket').hidden=false;document.querySelector('.rings').hidden=true;$('choose').hidden=true;
  // Persist the SVG itself so a closed tab/reload can restore the ticket without a network.
  if(active.barcode){$('barcode').src=active.barcode;return;}
  get('/ticket/'+receipt+'.svg').then(r=>{if(!r.ok)throw Error();return r.text();}).then(svg=>{
    if(!active||active.receipt!==receipt)return;
    active.barcode='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg);
    $('barcode').src=active.barcode;
    try{localStorage.setItem(ticketKey,JSON.stringify({receipt:receipt,barcode:active.barcode}));}catch{}
  }).catch(()=>{status('Ticket could not load. Keep this page open and reconnect.',true);setTimeout(()=>showTicket(receipt),3000);});
}
function accepted(receipt){
  active.receipt=receipt;remember();$('progress').hidden=true;
  try{localStorage.setItem(ticketKey,JSON.stringify({receipt:receipt}));}catch{}
  document.querySelector('.rings').dataset.state='received';$('choose').textContent='Photo sent';
  $('transfer-card').classList.add('sent');status('It’s in. Watch the installation.');watch(receipt);
  setTimeout(()=>showTicket(receipt),1600);
}
function failed(message){
  const key=active&&active.key;
  if(key)get('/release-upload',{method:'POST',headers:{'X-Upload-Key':key}}).catch(()=>{});
  idle();lastError=message;document.querySelector('.rings').dataset.state='error';
  status(message,true);$('choose').disabled=false;$('choose').textContent='Try another photo';setTimeout(intakeState,2000);
}
async function reconcile(){
  // Never create another submission when the acknowledgement may have been lost.
  if(!active)return;
  $('choose').textContent='Confirming…';status('Checking whether your photo arrived.',true);
  try{
    const r=await get('/upload-state',{headers:{'X-Upload-Key':active.key}});
    if(r.ok){const d=await r.json();if(d.receipt)return accepted(d.receipt);}
    const health=await get('/health');
    if(health.ok&&(await health.json()).accepting)return failed('The photo did not arrive. Please try again.');
    if(Date.now()>active.expires)return failed('Could not confirm your photo. Please ask the operator before retrying.');
  }catch{}
  setTimeout(reconcile,2500);
}
$('transfer-card').addEventListener('animationend',event=>{
  if(!['send-off','send-off-reduced'].includes(event.animationName))return;
  $('transfer-card').hidden=true;
  if(previewURL){URL.revokeObjectURL(previewURL);previewURL=null;}
});
$('choose').onclick=()=>$('photo').click();
$('photo').addEventListener('change',async()=>{
  const file=$('photo').files[0];if(!file||submitted)return;
  lastError='';submitted=true;$('photo').disabled=true;$('choose').disabled=true;$('choose').textContent='Connecting…';status('Reserving your turn.');
  const bytes=new Uint8Array(32);crypto.getRandomValues(bytes);
  active={key:Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join(''),expires:Date.now()+210000};remember();
  let claim;
  try{const r=await get('/claim-upload',{method:'POST',headers:{'X-Upload-Key':active.key}});claim=await r.json();if(!r.ok)return failed(claim.error||'Please wait for the next turn.');}
  catch{return failed('Could not connect. Please try again.');}
  if(claim.receipt)return accepted(claim.receipt);
  if(previewURL)URL.revokeObjectURL(previewURL);previewURL=URL.createObjectURL(file);
  $('transfer-card').classList.remove('sent');$('transfer-card').hidden=false;
  $('preview').onerror=()=>{$('preview').hidden=true;};$('preview').hidden=false;$('preview').src=previewURL;
  $('progress').value=0;$('progress').hidden=false;$('choose').textContent='Sending…';
  document.querySelector('.rings').dataset.state='sending';status('Sending your photo.');
  const request=new XMLHttpRequest();request.open('POST','/upload');
  request.setRequestHeader('X-Consent','physical-pre-entry');request.setRequestHeader('X-Upload-Key',active.key);request.timeout=180000;
  request.upload.onprogress=e=>{if(e.lengthComputable){$('progress').value=Math.min(95,e.loaded/e.total*95);if(e.loaded===e.total){$('choose').textContent='Finishing…';status('Photo transferred. Waiting for confirmation.');}}};
  request.onerror=reconcile;request.ontimeout=reconcile;
  request.onload=()=>{
    let data;try{data=JSON.parse(request.responseText);}catch{return reconcile();}
    if(request.status===201&&data.receipt)return accepted(data.receipt);
    // Only definitive client errors are safe to retry immediately.
    if(request.status>=400&&request.status<500)return failed(data.error||'Please try another photo.');
    reconcile();
  };
  request.send(file);
});
async function watch(receipt){
  if(!active||active.receipt!==receipt)return;
  try{
    const r=await get('/status/'+receipt);if(!r.ok)throw Error();const d=await r.json();
    if(d.closed){status('Redeem your token at the end.');showTicket(receipt);return;}
    const needsHelp=['error','interrupted','rejected','cancelled','stopped'].includes(d.status);
    $('choose').textContent=needsHelp?'Ask the operator':d.status==='completed'?'Your turn · Press the button':'Photo sent · Preparing…';
    status(needsHelp?'Please ask the operator to end or recover this turn.':'Photo accepted. Watch the installation.',needsHelp);
  }catch{$('choose').textContent='Photo sent · Reconnecting…';}
  setTimeout(()=>watch(receipt),2500);
}
try{active=JSON.parse(sessionStorage.getItem(savedKey));const savedTicket=JSON.parse(localStorage.getItem(ticketKey));if(!active)active=savedTicket;else if(savedTicket&&savedTicket.receipt===active.receipt)active.barcode=savedTicket.barcode;}catch{sessionStorage.removeItem(savedKey);}
if(active&&(active.key||active.receipt)){submitted=true;$('choose').disabled=true;$('photo').disabled=true;if(active.receipt){showTicket(active.receipt);watch(active.receipt);}else reconcile();}
else intakeState();
