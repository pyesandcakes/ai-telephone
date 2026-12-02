const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(require('node:path').join(__dirname,'../web/unlock.js'),'utf8');
async function run(hash,ok=true){
 const status={},calls=[],historyCalls=[],redirects=[];
 await vm.runInNewContext(source,{URLSearchParams,location:{hash,pathname:'/',replace:u=>redirects.push(u)},history:{replaceState:(a,b,u)=>historyCalls.push(u)},document:{getElementById:()=>status},fetch:async(url,options)=>{calls.push({url,options});return {ok,json:async()=>({error:'Invalid invitation'})};}});
 return {status,calls,historyCalls,redirects};
}
(async()=>{
 let c=await run('');assert.equal(c.calls.length,0);assert.equal(c.redirects.length,0);
 c=await run('#invite=upload-only-secret');assert.equal(c.calls[0].url,'/unlock');assert.equal(c.calls[0].options.headers['X-Invitation'],'upload-only-secret');assert.deepEqual(c.historyCalls,['/']);assert.deepEqual(c.redirects,['/']);
 c=await run('#invite=wrong',false);assert.equal(c.redirects.length,0);assert.equal(c.status.textContent,'Invalid invitation');
 console.log('Passed: NFC fragment exchange, secret removed from address, automatic entry, bare URL and invalid invitation remain locked.');
})().catch(e=>{console.error(e);process.exitCode=1;});
