// Run with node exhibition/tests/test_upload_animation.cjs. No browser dependencies.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname,'../web/upload.js'),'utf8');
function client() {
  const elements = {};
  for(const id of ['choose','photo','preview','transfer-card','progress','status']) {
    const classes = new Set();
    elements[id] = {hidden:true,disabled:false,files:[],value:'',listeners:{},classList:{add:x=>classes.add(x),remove:x=>classes.delete(x),contains:x=>classes.has(x)},addEventListener(name,fn){this.listeners[name]=fn;}};
  }
  const rings={dataset:{}};
  let xhr;
  class Request {constructor(){xhr=this;this.upload={};}open(){}setRequestHeader(){}send(file){this.file=file;}}
  const revoked=[];
  vm.runInNewContext(source,{document:{getElementById:id=>elements[id],querySelector:()=>rings},XMLHttpRequest:Request,URL:{createObjectURL:()=> 'blob:test',revokeObjectURL:url=>revoked.push(url)},fetch:async()=>({ok:true,json:async()=>({status:'pending'})}),setTimeout:()=>{}});
  elements.photo.files=[{name:'photo.jpg'}];elements.photo.listeners.change();
  return {elements,rings,xhr,revoked};
}
{
  const {elements,xhr}=client();
  assert.equal(elements['transfer-card'].classList.contains('sent'),false);
  xhr.upload.onprogress({lengthComputable:true,loaded:100,total:100});
  assert.equal(elements['transfer-card'].classList.contains('sent'),false,'bytes uploaded alone must not trigger success');
  xhr.status=201;xhr.responseText=JSON.stringify({receipt:'test'});xhr.onload();
  assert.equal(elements['transfer-card'].classList.contains('sent'),true);
  elements['transfer-card'].listeners.animationend({animationName:'send-off'});
  assert.equal(elements['transfer-card'].hidden,true);
}
{
  const {elements,xhr,rings}=client();
  xhr.status=400;xhr.responseText=JSON.stringify({error:'Invalid photo'});xhr.onload();
  assert.equal(elements['transfer-card'].classList.contains('sent'),false);
  assert.equal(elements.choose.disabled,false);
  assert.equal(rings.dataset.state,'error');
}
{
  const {elements,xhr,revoked}=client();
  elements.preview.onerror();
  assert.equal(elements.preview.hidden,true,'undecodable browser previews use the photo tile');
  xhr.status=201;xhr.responseText=JSON.stringify({receipt:'test'});xhr.onload();
  elements['transfer-card'].listeners.animationend({animationName:'send-off-reduced'});
  assert.equal(elements['transfer-card'].hidden,true);
  assert.deepEqual(revoked,['blob:test']);
}
console.log('Passed: confirmed-success send-off, failed-upload retry, reduced-motion completion and preview fallback.');
