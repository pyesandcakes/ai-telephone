const fs=require('fs'),vm=require('vm'),assert=require('assert');
const nodes={},calls=[],feeds=[],prints=[],intervals=new Map(),timers=new Map(),events={},docEvents={};let timerId=0;
function node(){return {style:{},offsetHeight:1200,children:[],hidden:true,disabled:false,value:'',_text:'',set textContent(v){this._text=v;this.children=[]},get textContent(){return this._text},appendChild(c){this.children.push(c)},setAttribute(k,v){this[k]=v},classList:{add(){},remove(){}},focus(){}};}
const $=id=>nodes[id]||(nodes[id]=node());
const context={document:{hidden:false,addEventListener(n,f){docEvents[n]=f},getElementById:$,createElement:node},window:{scrollTo(){},addEventListener(n,f){events[n]=f}},
 Terminal:{paperFeed(action){feeds.push(action)},sound(){},soundSettings(){},print(raw){prints.push(JSON.parse(raw))},call(id,raw){calls.push({id,...JSON.parse(raw)})}},
 setTimeout(fn,delay){const id=++timerId;timers.set(id,{fn,delay});return id},clearTimeout(id){timers.delete(id)},setInterval(fn){const id=++timerId;intervals.set(id,fn);return id},clearInterval(id){intervals.delete(id)}};
vm.runInNewContext(fs.readFileSync('sunmi-terminal/app/src/main/assets/index.html','utf8').split('<script>')[1].split('</script>')[0],context);
function reply(data){const request=calls.shift();assert(request);context.window.nativeEvent('response',{id:request.id,data});return request;}
function history(){nodes['utility-open'].onclick();assert.equal(calls[0].operation,'history');reply({sessions:[{id:'a'.repeat(32),ticket:'1'.repeat(40),submitted:'2026-12-10T12:00:00Z',generated_count:2}]});}
const event={preventDefault(){},detail:1};
// History uses the normal lookup/gallery/preview path, never an old print job.
history();assert.equal(nodes['operator-screen'].hidden,false);assert.equal(nodes['session-history'].children.length,1);
nodes['session-history'].children[0].onclick();assert.equal(calls[0].operation,'resolve');assert.equal(calls[0].ticket,'1'.repeat(40));
reply({multi_select:true,status:'completed',frames:[2,3].map(iteration=>({iteration,source:'generated',caption:'caption'}))});reply({image:'a'});reply({image:'b'});
nodes.gallery.children[0].onclick();nodes.gallery.children[1].onclick();nodes.preview.onclick();assert.deepEqual(Array.from(calls[0].iterations),[2,3]);
reply({job:'fresh-preview',png:'a',sha256:'hash'});context.window.nativeEvent('ready',{configured:true,uncertain:false});nodes.print.onclick();assert.equal(prints[0].job,'fresh-preview');
context.window.nativeEvent('printed',{ok:true,uncertain:false});for(const [id,t] of timers){if(t.delay===2500){timers.delete(id);t.fn();break}}
// Tap, hold and every loss-of-interaction path stop future feed requests.
history();nodes['paper-feed'].onmousedown(event);assert.equal(feeds.at(-1),'start');for(const fn of intervals.values())fn();assert.equal(feeds.at(-1),'keep');nodes['paper-feed'].onmouseup();assert.equal(feeds.at(-1),'stop');assert.equal(intervals.size,0);
const afterRelease=feeds.length;nodes['paper-feed'].onclick({preventDefault(){},detail:0});assert.equal(feeds.length,afterRelease);
nodes['paper-feed'].onkeydown({preventDefault(){},keyCode:32});nodes['paper-feed'].onkeyup({preventDefault(){},keyCode:32});const afterKeyRelease=feeds.length;nodes['paper-feed'].onclick({preventDefault(){},detail:0});assert.equal(feeds.length,afterKeyRelease);
for(const cancel of [()=>nodes['paper-feed'].onmouseleave(),()=>events.blur(),()=>events.pagehide(),()=>{context.document.hidden=true;docEvents.visibilitychange();context.document.hidden=false},()=>context.window.nativeEvent('feed-error',{message:'Not ready'})]){
 nodes['paper-feed'].onmousedown(event);assert.equal(feeds.at(-1),'start');cancel();assert.equal(feeds.at(-1),'stop');assert.equal(intervals.size,0);
}
nodes['paper-feed'].onmousedown(event);const cap=[...timers.values()].find(t=>t.delay===8000);assert(cap);cap.fn();assert.equal(feeds.at(-1),'stop');assert.equal(intervals.size,0);
nodes['paper-feed'].onmousedown(event);nodes['utility-close'].onclick();assert.equal(feeds.at(-1),'stop');assert.equal(nodes.scan.hidden,false);
// Late history responses cannot reopen the utility after leaving it.
nodes['utility-open'].onclick();const before=feeds.length;nodes['paper-feed'].onmousedown(event);assert.equal(feeds.length,before);nodes['utility-close'].onclick();reply({sessions:[]});assert.equal(nodes.scan.hidden,false);
console.log('Operator history/reprint path, feed release/cancel/blur/leave/timeout and stale-response checks passed');
