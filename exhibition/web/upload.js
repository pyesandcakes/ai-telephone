const $ = id => document.getElementById(id);
let previewURL;
let submitted = false;
let active = null;
let lastError = '';
const savedKey = 'exhibition-upload';
const ticketKey = 'exhibition-collection-ticket';
// One high-detail upload; no background original transfer or new backend contract.
async function preparePhoto(file){
  if(typeof Image==='undefined'||!file.size)return file;
  let image,canvas,url;
  try{
    image=new Image();url=URL.createObjectURL(file);
    await new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>reject(Error('Photo decode timed out')),15000);
      image.onload=()=>{clearTimeout(timer);resolve();};
      image.onerror=()=>{clearTimeout(timer);reject(Error('Photo cannot be decoded here'));};
      image.src=url;
    });
    const width=image.naturalWidth,height=image.naturalHeight;
    if(!width||!height)return file;
    // Avoid re-encoding already compact photos, and never upscale.
    if(Math.max(width,height)<=2048&&file.size<=750*1024)return file;
    const scale=Math.min(1,2048/Math.max(width,height));
    canvas=document.createElement('canvas');
    canvas.width=Math.max(1,Math.round(width*scale));canvas.height=Math.max(1,Math.round(height*scale));
    const context=canvas.getContext('2d');if(!context)return file;
    context.imageSmoothingEnabled=true;context.imageSmoothingQuality='high';
    context.fillStyle='#fff';context.fillRect(0,0,canvas.width,canvas.height);
    // Browser decoding applies EXIF orientation before drawing; no second rotation.
    context.drawImage(image,0,0,canvas.width,canvas.height);
    const blob=await new Promise(resolve=>{
      const timer=setTimeout(()=>resolve(null),15000);
      try{canvas.toBlob(value=>{clearTimeout(timer);resolve(value);},'image/jpeg',0.92);}
      catch{clearTimeout(timer);resolve(null);}
    });
    return blob&&blob.type==='image/jpeg'&&blob.size>0&&blob.size<file.size?blob:file;
  }catch{
    // HEIC/unsupported decoding, memory limits or encoder failure: use existing upload.
    return file;
  }finally{
    if(image){image.onload=null;image.onerror=null;image.src='';}
    if(url)URL.revokeObjectURL(url);
    if(canvas){canvas.width=1;canvas.height=1;}
  }
}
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
function persistTicket(){
  if(!active||!active.receipt)return;
  try{localStorage.setItem(ticketKey,JSON.stringify({receipt:active.receipt,barcode:active.barcode,ticket:active.ticket,format:active.format||'barcode'}));}catch{}
}
function linearTicket(code){
  if(!/^[0-9]{40}$/.test(code))throw Error('Invalid collection code');
  const patterns='212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 221312 231212 112232 122132 122231 113222 123122 123221 223211 221132 221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 212123 212321 232121 111323 131123 131321 112313 132113 132311 211313 231113 231311 112133 112331 132131 113123 113321 133121 313121 211331 231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 314111 221411 431111 111224 111422 121124 121421 141122 141221 112214 112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 214121 412121 111143 111341 131141 114113 114311 411113 411311 113141 114131 311141 411131 211412 211214 211232 2331112'.split(' ');
  const values=[105];for(let i=0;i<code.length;i+=2)values.push(Number(code.slice(i,i+2)));
  values.push((105+values.slice(1).reduce((sum,value,i)=>sum+(i+1)*value,0))%103,106);
  let x=20;const bars=[];
  for(const value of values){for(let i=0;i<patterns[value].length;i++){const width=Number(patterns[value][i]);if(i%2===0)bars.push('<rect x="'+x+'" y="5" width="'+width+'" height="60"/>');x+=width;}}
  const svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+(x+20)+' 82" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="white"/><g fill="black">'+bars.join('')+'</g><text x="'+((x+20)/2)+'" y="76" text-anchor="middle" font-family="monospace" font-size="7" fill="black">'+code.match(/.{4}/g).join(' ')+'</text></svg>';
  return 'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg);
}
function renderTicket(){
  const linear=(active.format||'barcode')==='barcode';
  $('ticket').dataset.format=linear?'barcode':'qr';
  document.querySelector('.visitor').classList[linear?'add':'remove']('barcode-ticket');
  $('ticket-format').setAttribute('aria-label',linear?'Show QR ticket instead':'Show barcode instead');
  $('barcode').alt=linear?'Your collection barcode':'Your collection QR ticket';
  if(linear){$('barcode').src=linearTicket(active.ticket);}
  else if(active.barcode){$('barcode').src=active.barcode;}
  persistTicket();
}
function showTicket(receipt){
  if(!active||active.receipt!==receipt)return;
  $('ticket').hidden=false;document.querySelector('.rings').hidden=true;$('choose').hidden=true;
  const linear=(active.format||'barcode')==='barcode';
  if(linear&&active.ticket){renderTicket();return;}
  if(!linear&&active.barcode){renderTicket();return;}
  const path='/ticket/'+receipt+(linear?'':'.svg');
  get(path).then(r=>{if(!r.ok)throw Error();return linear?r.json():r.text();}).then(data=>{
    if(!active||active.receipt!==receipt)return;
    if(linear){if(!data.ticket||!/^[0-9]{40}$/.test(data.ticket))throw Error();active.ticket=data.ticket;}
    else active.barcode='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(data);
    if((active.format||'barcode')===(linear?'barcode':'qr'))renderTicket();else persistTicket();
  }).catch(()=>{status('Ticket could not load. Keep this page open and reconnect.',true);setTimeout(()=>showTicket(receipt),3000);});
}
$('ticket-format').onclick=()=>{
  if(!active||!active.receipt)return;
  active.format=(active.format||'barcode')==='barcode'?'qr':'barcode';
  showTicket(active.receipt);
};
function accepted(receipt,ticket){
  active.receipt=receipt;if(ticket)active.ticket=ticket;active.format=active.format||'barcode';remember();$('progress').hidden=true;persistTicket();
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
    if(r.ok){const d=await r.json();if(d.receipt)return accepted(d.receipt,d.ticket);}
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
  lastError='';submitted=true;$('photo').disabled=true;$('choose').disabled=true;$('choose').textContent='Preparing…';status('Preparing your photo.');
  const upload=await preparePhoto(file);
  $('choose').textContent='Connecting…';status('Reserving your turn.');
  const bytes=new Uint8Array(32);crypto.getRandomValues(bytes);
  active={key:Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join(''),expires:Date.now()+210000};remember();
  let claim;
  try{const r=await get('/claim-upload',{method:'POST',headers:{'X-Upload-Key':active.key}});claim=await r.json();if(!r.ok)return failed(claim.error||'Please wait for the next turn.');}
  catch{return failed('Could not connect. Please try again.');}
  if(claim.receipt)return accepted(claim.receipt,claim.ticket);
  if(previewURL)URL.revokeObjectURL(previewURL);previewURL=URL.createObjectURL(upload);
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
    if(request.status===201&&data.receipt)return accepted(data.receipt,data.ticket);
    // Only definitive client errors are safe to retry immediately.
    if(request.status>=400&&request.status<500)return failed(data.error||'Please try another photo.');
    reconcile();
  };
  request.send(upload);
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
try{active=JSON.parse(sessionStorage.getItem(savedKey));const savedTicket=JSON.parse(localStorage.getItem(ticketKey));if(!active)active=savedTicket;else if(savedTicket&&savedTicket.receipt===active.receipt){active.barcode=savedTicket.barcode;active.ticket=active.ticket||savedTicket.ticket;active.format=savedTicket.format||active.format;}}catch{sessionStorage.removeItem(savedKey);}
if(active&&(active.key||active.receipt)){submitted=true;$('choose').disabled=true;$('photo').disabled=true;if(active.receipt){showTicket(active.receipt);watch(active.receipt);}else reconcile();}
else intakeState();
