const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync('web/app.js','utf8');
const nodes={},requests=[];const get=id=>nodes[id]||(nodes[id]={value:'',hidden:false,disabled:false,dataset:{},files:[],classList:{toggle(){}},addEventListener(){}});
const context={control:true,updateMode(){},$:get,notice(){},api:async(path,data)=>{requests.push({path,data});return {run:'a'}},selectedRun:null,offset:0,historyKey:'',
 FileReader:class{readAsDataURL(){this.result='data:image/png;base64,cGl4ZWxz';this.onload()}},Number,Promise,Error};
// Exercise the exact UI function and start handler without scheduling the poller.
vm.runInNewContext(source.slice(source.indexOf('function updateInputType()'),source.indexOf('  $("replay-reading").onchange'))+'\n}',context);
(async()=>{
 get('input-type').value='photo';get('appearance-mode').value='slow-drift';get('photo').files=[{size:10}];get('mode-label').hidden=true;
 for(const id of ['interval','limit','seed','steps'])get(id).value='1';
 context.updateInputType();assert(!get('photo-input').hidden);assert(!get('appearance-mode').disabled);
 await get('start-form').onsubmit({preventDefault(){}});assert.equal(requests[0].data.appearance_mode,'slow-drift');assert.equal(requests[0].data.photo,'cGl4ZWxz');assert(!('prompt' in requests[0].data));
 get('input-type').value='text';get('prompt').value='original';context.updateInputType();assert(get('appearance-mode').disabled);assert(get('photo-input').hidden);
 await get('start-form').onsubmit({preventDefault(){}});assert(!('appearance_mode' in requests[1].data));assert.equal(requests[1].data.prompt,'original');
 console.log('Photo Slow drift selection and original text flow passed');
})().catch(error=>{console.error(error);process.exit(1)});
