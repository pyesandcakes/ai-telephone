// Exercise decisions and fallbacks without network, browser packages or real photos.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(require('node:path').join(__dirname,'../web/upload.js'),'utf8');
const helper=source.slice(source.indexOf('async function preparePhoto'),source.indexOf('if(new URLSearchParams'));
async function run(options={}){
 const file={size:options.bytes??4000000},revoked=[],draws=[],calls=[];
 const result=options.blob===undefined?{size:450000,type:'image/jpeg'}:options.blob;
 const context={fillRect(){},drawImage(...args){draws.push(args);}};
 const canvas={getContext:()=>options.noContext?null:context,toBlob(callback,type,quality){calls.push({type,quality});if(options.encodeError)throw Error('encoder');callback(result);}};
 class Image{constructor(){this.naturalWidth=options.width??4032;this.naturalHeight=options.height??3024;}set src(v){if(v)queueMicrotask(()=>options.decodeError?this.onerror():this.onload());}}
 const sandbox={Image,URL:{createObjectURL:()=> 'blob:source',revokeObjectURL:v=>revoked.push(v)},document:{createElement:()=>canvas},setTimeout,clearTimeout};
 vm.runInNewContext(helper,sandbox);
 const output=await sandbox.preparePhoto(file);
 assert.deepEqual(revoked,['blob:source']);
 return {file,output,draws,calls,canvas};
}
(async()=>{
 let r=await run();assert.notEqual(r.output,r.file);assert.deepEqual(r.draws[0].slice(1),[0,0,2048,1536]);assert.deepEqual(r.calls,[{type:'image/jpeg',quality:0.92}]);assert.equal(r.canvas.width,1,'release canvas backing store');
 r=await run({width:3024,height:4032});assert.deepEqual(r.draws[0].slice(1),[0,0,1536,2048]);
 r=await run({width:1200,height:800,bytes:1000000});assert.deepEqual(r.draws[0].slice(1),[0,0,1200,800],'never upscale');
 r=await run({width:1200,height:800,bytes:100000});assert.equal(r.output,r.file);assert.equal(r.draws.length,0);
 for(const options of [{decodeError:true},{noContext:true},{encodeError:true},{blob:null},{blob:{size:0,type:'image/jpeg'}},{blob:{size:5000000,type:'image/jpeg'}},{blob:{size:1,type:'image/png'}}]){r=await run(options);assert.equal(r.output,r.file,'safe original fallback '+JSON.stringify(options));}
 assert.ok(source.indexOf('const upload=await preparePhoto(file)')<source.indexOf("get('/claim-upload'"),'prepare before starting reservation expiry');
 assert.ok(source.includes('request.send(upload)'));assert.ok(source.includes('previewURL=URL.createObjectURL(upload)'));
 console.log('Passed: aspect ratio, portrait, no upscale, compact bypass, quality, memory release, decoder/encoder failure and original fallbacks.');
})().catch(error=>{console.error(error);process.exitCode=1;});
