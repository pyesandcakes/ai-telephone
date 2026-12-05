const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(require('node:path').join(__dirname,'../web/typography.js'),'utf8');
const flush=async()=>{for(let i=0;i<15;i++)await new Promise(setImmediate);};
class Element{constructor(){this.style={};this.children=[];this.value='';}append(...els){this.children.push(...els);}replaceChildren(){this.children=[];}}
(async()=>{
 const elements={};for(const id of ['typography-panel','saved-typography','font-preview','font-axes','font-style','font-layout','font-picker','save-font','reset-font','refresh-fonts','font-upload','font-notice'])elements[id]=new Element();
 const fonts=[{id:'variable',family:'variable',label:'Variable',source:'adobe',axes:[{tag:'TEST',name:'Custom',min:-.5,max:2,default:1}],styles:[{weight:400,style:'normal'}]},{id:'regular',family:'regular',label:'Regular',source:'upload',axes:[],styles:[{weight:400,style:'italic'}]}];
 let data={revision:0,fonts,settings:{font:'variable',axes:{TEST:1},weight:400,style:'normal',scale:1,lineHeight:1.45,letterSpacing:0}};
 const requests=[],events=[];let poll;
 const context={document:{getElementById:id=>elements[id],createElement:()=>new Element(),dispatchEvent:e=>events.push(e.type)},sessionStorage:{getItem:()=> 'secret'},structuredClone,ArrayBuffer,Event,fetch:async(url,options)=>{requests.push({url,options});if(url==='/api/typography'&&options.method==='POST')data={...data,revision:data.revision+1,settings:JSON.parse(options.body)};return {ok:true,json:async()=>structuredClone(data)};},setTimeout:fn=>poll=fn};
 vm.runInNewContext(source,context);await flush();
 assert.equal(elements['font-picker'].children.length,2);
 const row=elements['font-axes'].children[0];assert.equal(row.children[1].min,-.5);assert.equal(row.children[2].max,2);
 row.children[2].value=1.5;row.children[2].oninput();assert.equal(elements['font-preview'].style.fontVariationSettings,'"TEST" 1.5');
 assert.equal(requests.filter(r=>r.options.method==='POST').length,0,'preview must not save');
 await elements['save-font'].onclick();assert.equal(data.settings.axes.TEST,1.5);assert.equal(data.revision,1);
 elements['saved-typography'].onload();assert.ok(events.includes('typographychange'),'refit after stylesheet loads');
 elements['font-picker'].value='regular';elements['font-picker'].onchange();assert.equal(elements['font-preview'].style.fontVariationSettings,'normal');assert.equal(elements['font-preview'].style.fontStyle,'italic');
 assert.equal(elements['font-style'].disabled,true);assert.match(elements['font-axes'].children[0].textContent,/Regular font/);
 await poll();assert.equal(elements['font-picker'].value,'regular','poll must preserve unsaved draft');
 elements['reset-font'].onclick();assert.equal(elements['font-picker'].value,'variable');
 const file=new ArrayBuffer(20);elements['font-upload'].files=[{size:20,arrayBuffer:async()=>file}];await elements['font-upload'].onchange();
 assert.ok(requests.some(r=>r.url==='/api/fonts'&&r.options.body===file));
 assert.ok(requests.every(r=>r.options.headers.Authorization==='Bearer secret'));
 console.log('Passed: variable/regular font controls, preview before save, draft preservation, stylesheet refit and authenticated upload.');
})().catch(e=>{console.error(e);process.exitCode=1;});
