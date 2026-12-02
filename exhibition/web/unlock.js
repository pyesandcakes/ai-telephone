(async()=>{
 const invitation=new URLSearchParams(location.hash.slice(1)).get('invite');
 // The invitation fragment is not sent in the URL request, referrer, or origin logs.
 history.replaceState(null,'',location.pathname);
 if(!invitation)return;
 const status=document.getElementById('invitation-status');status.textContent='Opening…';
 try{
  const r=await fetch('/unlock',{method:'POST',headers:{'X-Invitation':invitation}});
  if(!r.ok){const d=await r.json();status.textContent=d.error||'Tap the exhibition NFC tag again.';return;}
  location.replace('/');
 }catch{status.textContent='Connection interrupted. Please tap the NFC tag again.';}
})();
