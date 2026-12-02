const $ = id => document.getElementById(id);
let previewURL;
let submitted = false;
async function intakeState(){
  if(submitted) return;
  try {const r=await fetch('/health');if(r.ok){const d=await r.json();if(submitted)return;$('choose').disabled=!d.accepting;$('status').textContent=d.accepting?'Ready for a photo.':'The installation is occupied. Please wait for the next turn.';}}catch{}
  setTimeout(intakeState,2000);
}
intakeState();
$('transfer-card').addEventListener('animationend', event => {
  if (event.animationName !== 'send-off' && event.animationName !== 'send-off-reduced') return;
  $('transfer-card').hidden = true;
  if (previewURL) { URL.revokeObjectURL(previewURL); previewURL = null; }
});
$('choose').onclick = () => {
  $('photo').click();
};
$('photo').addEventListener('change', () => {
  const file = $('photo').files[0];
  if (!file) return;
  if (previewURL) URL.revokeObjectURL(previewURL);
  previewURL = URL.createObjectURL(file);
  $('transfer-card').classList.remove('sent'); $('transfer-card').hidden = false;
  $('preview').onerror = () => { $('preview').hidden = true; };
  $('preview').hidden = false; $('preview').src = previewURL;
  submitted = true;
  $('photo').disabled = true; $('choose').disabled = true; $('progress').hidden = false;
  $('status').textContent = 'Sending your memory…'; document.querySelector('.rings').dataset.state='sending';
  const request = new XMLHttpRequest();
  request.open('POST', '/upload'); request.setRequestHeader('X-Consent', 'physical-pre-entry');
  request.timeout = 120000;
  request.upload.onprogress = e => { if(e.lengthComputable) $('progress').value = e.loaded/e.total*100; };
  const failed = message => { submitted=false;setTimeout(intakeState,2000); document.querySelector('.rings').dataset.state='error'; $('status').textContent = message; $('photo').disabled = false; $('choose').disabled = false; $('photo').value=''; };
  request.onerror = () => failed('Connection interrupted. Please try again.');
  request.ontimeout = () => failed('The transfer timed out. Ask the operator before retrying.');
  request.onload = () => {
    let data; try {data=JSON.parse(request.responseText);} catch { return failed('Unexpected response. Please ask the operator.'); }
    if(request.status !== 201) return failed(data.error || 'Upload failed. Please try again.');
    document.querySelector('.rings').dataset.state='received'; $('progress').hidden=true;
    $('transfer-card').classList.add('sent');
    $('status').textContent = "It’s in. Watch the installation.";
    watch(data.receipt);
  };
  request.send(file);
});
async function watch(receipt) {
  const labels = {pending:'It’s in. Preparing your turn.',queued:'You’re in the queue. Watch the installation.',processing:'Your memory is being reimagined. Watch the installation.',completed:'Your images are ready at the installation.',stopped:'Your turn has finished. Thank you.',rejected:'This photo wasn’t selected. Please speak to the operator.',interrupted:'The installation was interrupted. The operator will help.',error:'The installation needs attention. Please ask the operator.',recovered:'Your completed images have been recovered.'};
  try {
    const response = await fetch('/status/'+receipt);
    if(!response.ok) throw Error();
    const data = await response.json(); $('status').textContent=labels[data.status] || 'Please ask the operator.';
    if(['pending','queued','processing'].includes(data.status)) setTimeout(()=>watch(receipt),2500);
  } catch { $('status').textContent='Connection lost. Your photo may already be queued; ask the operator.'; }
}
