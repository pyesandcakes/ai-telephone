const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(require('node:path').join(__dirname,'../web/display.js'),'utf8');
const flush=async()=>{for(let i=0;i<15;i++)await new Promise(setImmediate);};
function fixture(path='/combined'){
 const calls=[],revoked=[],events={},windowEvents={},fontEvents={},urls=new Map(),timers=[];let sequence=0;
 let buffer={session:'a'.repeat(32),revealed:1,frames:[1,2,3].map(iteration=>({iteration,display_dimensions:[400,800]}))};
 let presentation={session:buffer.session,can_reveal:true,phase:'ready',frame:{iteration:1,time:'one',caption:'A portrait. '.repeat(60)}};
 const elements={};
 class Element{
  constructor(){this.style={setProperty(n,v){this[n]=v;}};this.children=[];this.listeners={};this.hidden=false;this.clientWidth=350;this.clientHeight=250;this.textContent='';this.classList={add(){},remove(){}};this.naturalWidth=400;this.naturalHeight=800;}
  append(node){this.children.push(node);}
  replaceChildren(...nodes){this.children=nodes;}
  addEventListener(name,fn){this.listeners[name]=fn;}
  replaceWith(next){elements.art=next;}
  get scrollHeight(){return Math.ceil(this.textContent.length*(parseFloat(this.style.fontSize)||32)*.5/this.clientWidth)*(parseFloat(this.style.fontSize)||32)*1.3;}
  get scrollWidth(){return this.clientWidth;}
 }
 class Picture extends Element{async decode(){this.decoded=true;}}
 for(const id of ['art','screen-state','interpretation','recap'])elements[id]=new Element();
 const fetch=async(url,options={})=>{
  calls.push({url,options});
  if(url==='/api/action'){presentation.frame={...presentation.frame,iteration:presentation.frame.iteration+1,caption:'Next caption.'};buffer.revealed=presentation.frame.iteration;}
  let data=url==='/api/presentation'?structuredClone(presentation):url==='/api/buffer'?structuredClone(buffer):{advanced:true};
  return {ok:true,json:async()=>data,blob:async()=>({})};
 };
 const context=vm.createContext({document:{fonts:{ready:Promise.resolve(),addEventListener:(name,fn)=>fontEvents[name]=fn},body:{dataset:{},classList:{add(){},remove(){},toggle(){}}},createElement:tag=>tag==='canvas'?{getContext:()=>({drawImage(){}}),toDataURL:()=> 'data:image/jpeg;base64,test'}:new Element(),getElementById:id=>elements[id],addEventListener:(name,fn)=>events[name]=fn},window:{addEventListener:(name,fn)=>windowEvents[name]=fn},location:{hash:'#token=test',pathname:path},history:{replaceState(){}},sessionStorage:{getItem(){},setItem(){}},headers:{},fetch,URLSearchParams,URL:{createObjectURL:blob=>{const url='blob:'+(++sequence);urls.set(url,blob);return url;},revokeObjectURL:url=>revoked.push(url)},Image:Picture,getComputedStyle:()=>({fontSize:'32px'}),requestAnimationFrame:fn=>fn(),setTimeout(fn,delay){timers.push({fn,delay});return timers.length;},clearTimeout(){}});
 vm.runInContext(source,context);
 return {context,calls,elements,revoked,windowEvents,fontEvents,timers,get buffer(){return buffer;},set buffer(v){buffer=v;},get presentation(){return presentation;},set presentation(v){presentation=v;}};
}
(async()=>{
 const f=fixture();await flush();
 assert.ok(f.elements.art.decoded,'image must decode before being shown');
 assert.equal(f.calls.filter(c=>c.url.includes('/cache/')).length,3,'future images are fetched before a press');
 assert.ok(parseFloat(f.elements.interpretation.style.fontSize)<32,'caption shrinks to available region');
 const fetchedBeforeFont=f.calls.length;
 f.elements.interpretation.style.fontSize='99px';f.fontEvents.loadingdone();
 assert.ok(parseFloat(f.elements.interpretation.style.fontSize)<=32,'late font load refits the existing caption');
 assert.equal(f.calls.length,fetchedBeforeFont,'font fitting must not trigger image or network requests');
 const first=f.elements.art;await vm.runInContext('reveal()',f.context);await flush();
 assert.notEqual(f.elements.art,first);assert.ok(f.elements.art.decoded);
 assert.equal(f.calls.filter(c=>c.url.endsWith('000002.webp')).length,1,'Space reuses the already decoded image');
 assert.equal(f.elements.interpretation.textContent,'Next caption.');
 assert.ok(f.calls.every(c=>c.options.headers.Authorization==='Bearer test'));
 f.presentation={session:null,can_reveal:false,phase:'idle',frame:null};f.buffer={session:null,revealed:0,frames:[]};
 await vm.runInContext('refresh()',f.context);assert.ok(f.revoked.length>=3,'closed visitor cache URLs must be released');
 assert.equal(f.elements.art.hidden,true);assert.equal(f.elements.interpretation.textContent,'');
 const text=fixture('/text');await flush();assert.equal(text.calls.filter(c=>c.url.includes('/cache/')).length,0);
 const bounded=fixture('/image');bounded.buffer.frames=Array.from({length:100},(_,i)=>({iteration:i+1,display_dimensions:[2048,2048]}));await flush();await vm.runInContext('preload()',bounded.context);await flush();
 assert.ok(vm.runInContext('decoded.size',bounded.context)<=6,'cache must remain bounded');
 bounded.windowEvents.pagehide();assert.equal(vm.runInContext('decoded.size',bounded.context),0);
 const recap=fixture('/image');await flush();
 recap.buffer.revealed=3;recap.presentation={...recap.presentation,phase:'complete',recap_enabled:true,can_reveal:false,frame:{iteration:3,time:'final',caption:'Final caption.'}};
 await vm.runInContext('refresh()',recap.context);await flush();
 assert.equal(recap.elements.art,vm.runInContext('art',recap.context),'last frame gets its own view before recap');
 await vm.runInContext('completeSeenAt=Date.now()-2000;refresh()',recap.context);await flush();
 assert.equal(recap.elements.recap.children.length,3);
 assert.deepEqual(recap.elements.recap.children.map(tile=>tile.children[0].alt),['Original photo','Transformation 1','Transformation 2']);
 assert.equal(recap.calls.filter(c=>c.url==='/api/display-action').length,0,'no countdown acknowledgement before the animation finishes');
 const finish=recap.timers.find(t=>t.delay===1110);assert.ok(finish);finish.fn();await flush();
 assert.equal(recap.calls.filter(c=>c.url==='/api/display-action').length,1);
 await vm.runInContext('refresh()',recap.context);await flush();
 assert.equal(recap.calls.filter(c=>c.url==='/api/display-action').length,1,'no repeat acknowledgement after success');
 recap.presentation={session:null,can_reveal:false,phase:'idle',frame:null};await vm.runInContext('refresh()',recap.context);
 assert.equal(recap.elements.recap.hidden,true);assert.equal(recap.elements.recap.children.length,0);
 console.log('Passed: decoded prefetch, instant cached-image swap after acknowledgement, authenticated cache, caption fitting, session cleanup, text-only and bounded memory.');
})().catch(error=>{console.error(error);process.exitCode=1;});
