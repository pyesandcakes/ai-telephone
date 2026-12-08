const fs=require('fs'),vm=require('vm'),assert=require('assert');
function run(multi){
 const nodes={},calls=[],prints=[];function node(){return {style:{},offsetHeight:1200,children:[],hidden:true,disabled:false,value:'',_text:'',set textContent(v){this._text=v;this.children=[]},get textContent(){return this._text},appendChild(c){this.children.push(c)},setAttribute(k,v){this[k]=v},classList:{add(){},remove(){}},focus(){}};}
 const context={document:{getElementById(id){return nodes[id]||(nodes[id]=node())},createElement:node},window:{scrollTo(){}},Terminal:{print(raw){prints.push(JSON.parse(raw))},call(id,raw){calls.push({id,...JSON.parse(raw)})}},setTimeout(){}};
 vm.runInNewContext(fs.readFileSync('sunmi-terminal/app/src/main/assets/index.html','utf8').split('<script>')[1].split('</script>')[0],context);
 function respond(data){const call=calls.shift();context.window.nativeEvent('response',{id:call.id,data});return call;}
 context.window.nativeEvent('scan',{code:'1'.repeat(40)});
 respond({multi_select:multi,status:'completed',frames:[2,3].map(iteration=>({iteration,source:'generated',caption:'caption '+iteration}))});
 respond({image:'a'});respond({image:'b'});
 const cards=nodes.gallery.children;
 cards[0].onclick();cards[1].onclick();
 if(multi){cards[0].onclick();cards[1].onclick();assert(nodes.preview.disabled);cards[1].onclick();cards[0].onclick();}
 nodes.preview.onclick();const request=calls[0];
 if(multi)assert.deepEqual(Array.from(request.iterations),[2,3]);else assert.equal(request.iteration,3);
 cards[0].onclick(); // busy guard must preserve the approved selection
 respond({job:'job',sha256:'hash',pages:[{png:'a'},{png:'b'}]});
 assert.equal(nodes.receipt.children.length,2);
 context.window.nativeEvent('ready',{configured:true,uncertain:false});nodes.print.onclick();assert.equal(prints.length,1);
 context.window.nativeEvent('printing',{duration_ms:6500});
 assert.equal(nodes.receipt.style.transition,'transform 6500ms linear');
 assert.equal(nodes.receipt.style.transform,'translateY(-1240px)');
 context.window.nativeEvent('printed',{ok:false,uncertain:true,message:'Check paper'});
 assert.equal(nodes.receipt.style.transform,'translateY(0)');
 assert.equal(nodes.warning.hidden,false);
 nodes.back.onclick();nodes.preview.onclick();
 if(multi)assert.deepEqual(Array.from(calls[0].iterations),[2,3]);else assert.equal(calls[0].iteration,3);
}
run(true);run(false);console.log('Terminal selection, preview pages and legacy fallback passed');
