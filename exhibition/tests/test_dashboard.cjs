const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(require('node:path').join(__dirname,'../web/dashboard.js'),'utf8');
(async()=>{
 const elements={};for(const id of ['unlock','control-key','present','image-screen','text-screen','reveal','end','pause','resume','set','iterations','health','turn-state','turn-help','notice','jobs','live','caption'])elements[id]={dataset:{},value:'',replaceChildren(){},append(){}};
 const requests=[],store=new Map(),session='a'.repeat(32);
 const fetch=async(url,options={})=>{
  requests.push({url,options});let data={};
  if(url==='/api/dashboard')data={session:{id:session,status:'completed',revealed:1,ready_frames:3},iterations:3,jobs:[],paused:false,processing_enabled:true,free_bytes:1000,archive_bytes:0};
  if(url==='/api/display-action')data={accepted:true,already_applied:false};
  return {ok:true,headers:{get:()=> 'application/json'},json:async()=>data};
 };
 vm.runInNewContext(source,{document:{getElementById:id=>elements[id],addEventListener(){}},location:{hash:'',pathname:'/'},history:{replaceState(){}},sessionStorage:{getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v)},URLSearchParams,fetch,setTimeout(){},window:{open(){}},URL:{}});
 assert.equal(elements.unlock.hidden,false);assert.equal(requests.length,0);
 elements['control-key'].value='private-control-key';await elements.unlock.onsubmit({preventDefault(){}});
 assert.equal(elements.unlock.hidden,true);assert.equal(elements['control-key'].value,'');
 assert.equal(elements.iterations.value,3);assert.equal(elements.resume.hidden,true);assert.equal(elements.pause.hidden,false);
 await elements.reveal.onclick();
 const request=requests.find(r=>r.url==='/api/display-action');assert.ok(request);
 assert.deepEqual(JSON.parse(request.options.body),{action:'reveal',session,iteration:2});
 assert.equal(elements.notice.textContent,'Image revealed.');
 assert.equal(request.options.headers.Authorization,'Bearer private-control-key');
 console.log('Passed: private browser unlocking, authenticated requests, simplified controls and session-guarded remote reveal.');
})().catch(e=>{console.error(e);process.exitCode=1;});
