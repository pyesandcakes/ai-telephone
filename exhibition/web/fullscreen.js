// Fullscreen requires a user gesture in each HDMI window; F toggles, Esc exits natively.
(()=>{
 const button=document.getElementById('fullscreen'),help=document.getElementById('fullscreen-help');
 let idleTimer;
 const active=()=>!!(document.fullscreenElement||document.webkitFullscreenElement);
 function activity(){
  document.body.classList.remove('fullscreen-idle');clearTimeout(idleTimer);
  if(active())idleTimer=setTimeout(()=>document.body.classList.add('fullscreen-idle'),3500);
 }
 function changed(){
  const enabled=active();document.body.classList.toggle('hdmi-fullscreen',enabled);
  button.textContent=enabled?'Exit full screen':'Full screen';button.setAttribute('aria-pressed',String(enabled));
  activity();
 }
 async function toggle(){
  help.hidden=true;
  try{
   if(active()){
    const exit=document.exitFullscreen||document.webkitExitFullscreen;
    if(!exit)throw Error();await exit.call(document);
   }else{
    const root=document.documentElement,enter=root.requestFullscreen||root.webkitRequestFullscreen;
    if(!enter)throw Error();await enter.call(root);
   }
   button.blur();changed();
  }catch{help.textContent='Use your browser’s full-screen menu if this control is unavailable.';help.hidden=false;}
 }
 button.onclick=toggle;
 document.addEventListener('fullscreenchange',changed);document.addEventListener('webkitfullscreenchange',changed);
 document.addEventListener('pointermove',activity);document.addEventListener('pointerdown',activity);
 document.addEventListener('keydown',event=>{
  if(event.code!=='Space')activity();
  if(event.code==='KeyF'&&!event.repeat&&!event.ctrlKey&&!event.metaKey&&!event.altKey&&!['INPUT','TEXTAREA'].includes(document.activeElement.tagName)){
   event.preventDefault();toggle();
  }
 });
 changed();
})();
