const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(require('node:path').join(__dirname,'../web/fullscreen.js'),'utf8');
function harness(kind='native'){
 const classes=new Set(),handlers={},timers=[];let entered=0,exited=0,blurred=0;
 const button={setAttribute(k,v){this[k]=v;},blur(){blurred++;}},help={hidden:true};
 const document={body:{classList:{add:x=>classes.add(x),remove:x=>classes.delete(x),toggle(x,on){on?classes.add(x):classes.delete(x);}}},documentElement:{},activeElement:{tagName:'BODY'},getElementById:id=>id==='fullscreen'?button:help,addEventListener:(name,fn)=>handlers[name]=fn};
 const enter=async()=>{entered++;document.fullscreenElement=document.documentElement;};
 const exit=async()=>{exited++;document.fullscreenElement=null;};
 if(kind==='native'){document.documentElement.requestFullscreen=enter;document.exitFullscreen=exit;}
 if(kind==='webkit'){document.documentElement.webkitRequestFullscreen=enter;document.webkitExitFullscreen=exit;}
 vm.runInNewContext(source,{document,setTimeout:fn=>{timers.push(fn);return timers.length;},clearTimeout(){}});
 return {button,help,document,handlers,classes,timers,counts:()=>({entered,exited,blurred})};
}
(async()=>{
 let h=harness();await h.button.onclick();assert.equal(h.button.textContent,'Exit full screen');assert.equal(h.button['aria-pressed'],'true');assert.ok(h.classes.has('hdmi-fullscreen'));
 h.timers.at(-1)();assert.ok(h.classes.has('fullscreen-idle'));
 let prevented=false;h.handlers.keydown({code:'Space',preventDefault(){prevented=true;}});assert.equal(prevented,false,'fullscreen must not consume the reveal key');assert.ok(h.classes.has('fullscreen-idle'),'button presses must keep HDMI controls hidden');
 h.handlers.pointermove();assert.ok(!h.classes.has('fullscreen-idle'));
 h.document.fullscreenElement=null;h.handlers.fullscreenchange();assert.equal(h.button.textContent,'Full screen');assert.ok(!h.classes.has('hdmi-fullscreen'),'native Esc exit updates controls');
 h.handlers.keydown({code:'KeyF',repeat:true});assert.equal(h.counts().entered,1,'held F must not repeatedly toggle');
 h.handlers.keydown({code:'KeyF',ctrlKey:true});assert.equal(h.counts().entered,1);
 h.handlers.keydown({code:'KeyF',preventDefault(){}});await new Promise(setImmediate);assert.equal(h.counts().entered,2);assert.equal(h.counts().blurred,2);
 await h.button.onclick();assert.equal(h.counts().exited,1);
 h=harness('webkit');await h.button.onclick();assert.equal(h.button.textContent,'Exit full screen');await h.button.onclick();assert.equal(h.counts().exited,1);
 h=harness('unsupported');await h.button.onclick();assert.equal(h.help.hidden,false);assert.match(h.help.textContent,/browser/);
 h=harness();h.document.documentElement.requestFullscreen=async()=>{throw Error('denied');};await h.button.onclick();assert.equal(h.help.hidden,false);
 console.log('Passed: full-screen entry/exit, F/repeat handling, native Esc synchronization, idle controls, Space preservation, WebKit and unsupported/denied fallback.');
})().catch(error=>{console.error(error);process.exitCode=1;});
