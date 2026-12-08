// Run with node exhibition/tests/test_upload_animation.cjs.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../web/upload.js'),'utf8');
async function client(claimCode=200,saved=null,savedTicket=null){
 const elements={};for(const id of ['choose','photo','preview','transfer-card','progress','status','ticket','barcode','ticket-format']){
  const classes=new Set();elements[id]={hidden:true,disabled:false,dataset:{},setAttribute(n,v){this[n]=v;},files:[],value:'',listeners:{},classList:{add:x=>classes.add(x),remove:x=>classes.delete(x),contains:x=>classes.has(x)},addEventListener(n,f){this.listeners[n]=f;}};
 }
 const visitor={classList:{add(){},remove(){}}},code='0'.repeat(39)+'1',rings={dataset:{}},requests=[],revoked=[],store=new Map(saved?[['exhibition-upload',JSON.stringify(saved)]]:[]),local=new Map(savedTicket?[['exhibition-collection-ticket',JSON.stringify(savedTicket)]]:[]);
 let statusResult={status:'queued',closed:false},receipt=null;
 class Request{constructor(){requests.push(this);this.upload={};}open(){}setRequestHeader(){}send(file){this.file=file;}}
 const calls=[];
 const fetch=async(url)=>{calls.push(url);return {ok:url!='/claim-upload'||claimCode===200,text:async()=>'<svg xmlns="http://www.w3.org/2000/svg"></svg>',json:async()=>url==='/claim-upload'?{reserved:true,error:'Installation busy'}:url==='/health'?{accepting:true}:url==='/upload-state'?{receipt,ticket:code}:url.startsWith('/ticket/')?{ticket:code}:statusResult};};
 const timers=[];
 vm.runInNewContext(source,{document:{getElementById:id=>elements[id],querySelector:s=>s==='.visitor'?visitor:rings},XMLHttpRequest:Request,URL:{createObjectURL:()=> 'blob:test',revokeObjectURL:u=>revoked.push(u)},fetch,URLSearchParams,location:{hash:'',pathname:'/'},history:{replaceState(){}},setTimeout:(f,ms)=>{f.delay=ms;timers.push(f);},crypto:require('node:crypto').webcrypto,Uint8Array,sessionStorage:{getItem:k=>store.get(k)||null,setItem:(k,v)=>store.set(k,v),removeItem:k=>store.delete(k)},localStorage:{getItem:k=>local.get(k)||null,setItem:(k,v)=>local.set(k,v)},encodeURIComponent});
 if(!saved&&!savedTicket){elements.photo.files=[{name:'photo.jpg'}];await elements.photo.listeners.change();}
 await new Promise(setImmediate);
 return {elements,rings,xhr:requests[0],requests,revoked,store,local,calls,timers,setStatus:x=>statusResult=x,setReceipt:x=>receipt=x};
}
(async()=>{
 let c=await client();c.xhr.upload.onprogress({lengthComputable:true,loaded:100,total:100});
 assert.equal(c.elements.progress.value,95);assert.equal(c.elements.choose.textContent,'Finishing…');
 assert.equal(c.elements['transfer-card'].classList.contains('sent'),false);
 c.xhr.status=201;c.xhr.responseText=JSON.stringify({receipt:'test'});c.xhr.onload();
 assert.equal(c.elements['transfer-card'].classList.contains('sent'),true);
 c.elements['transfer-card'].listeners.animationend({animationName:'send-off'});assert.equal(c.elements['transfer-card'].hidden,true);
 c=await client();c.xhr.status=400;c.xhr.responseText=JSON.stringify({error:'Invalid photo'});c.xhr.onload();
 assert.equal(c.elements.progress.hidden,true);assert.equal(c.elements.choose.disabled,false);assert.equal(c.rings.dataset.state,'error');assert.equal(c.elements.status.classList.contains('sr-only'),false);
 c=await client(409);assert.equal(c.requests.length,0,'losing phone must not send a photo');assert.equal(c.elements.status.textContent,'Installation busy');
 c=await client();c.setReceipt('already-accepted');await c.xhr.onerror();await new Promise(setImmediate);
 assert.equal(c.requests.length,1);assert.equal(JSON.parse(c.store.get('exhibition-upload')).receipt,'already-accepted');assert.equal(c.elements['transfer-card'].classList.contains('sent'),true);
 c.setStatus({status:'completed',closed:true});await c.timers.findLast(f=>f.delay===2500)();await new Promise(setImmediate);assert.equal(c.elements.choose.hidden,true);assert.equal(c.elements.ticket.hidden,false);assert.equal(c.store.has('exhibition-upload'),true);assert.equal(JSON.parse(c.local.get('exhibition-collection-ticket')).ticket,'0'.repeat(39)+'1');assert.equal(c.elements.ticket.dataset.format,'barcode');assert.equal(c.elements['ticket-format']['aria-label'],'Show QR ticket instead');c.elements['ticket-format'].onclick();await new Promise(setImmediate);assert.equal(c.elements.ticket.dataset.format,'qr');assert.equal(c.elements['ticket-format']['aria-label'],'Show barcode instead');
 const savedTicket=JSON.parse(c.local.get('exhibition-collection-ticket'));c=await client(200,null,savedTicket);assert.equal(c.requests.length,0);assert.equal(c.elements.ticket.hidden,false);assert.equal(c.elements.barcode.src,savedTicket.barcode);assert.ok(!c.calls.some(p=>p.endsWith('.svg')),'stored ticket needs no second image download');
 c=await client(200,{key:'a'.repeat(64),receipt:'restored'});assert.equal(c.requests.length,0,'reload must not resubmit');assert.equal(c.elements.choose.disabled,true);
 c=await client();c.elements.preview.onerror();assert.equal(c.elements.preview.hidden,true);c.xhr.status=201;c.xhr.responseText=JSON.stringify({receipt:'test'});c.xhr.onload();c.elements['transfer-card'].listeners.animationend({animationName:'send-off-reduced'});assert.deepEqual(c.revoked,['blob:test']);
 console.log('Passed: reservations, confirmed flight, failures, lost acknowledgements, ticket retention after closure/tab reopen, QR/barcode switching, reload and reduced motion.');
})().catch(e=>{console.error(e);process.exitCode=1;});
