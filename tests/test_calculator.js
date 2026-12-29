// Check the page adapter without opening USB or changing the project's settings.
const assert=require('node:assert/strict')
const {sharedRequest}=require('../web/motion.js')
async function test(){
  global.fetch=async(path,options)=>{
    assert.equal(path,'/calculate')
    assert.equal(options.method,'POST')
    assert.equal(options.headers['Content-Type'],'application/json')
    const {text}=JSON.parse(options.body)
    return Response.json(text==='7/0'?{error:'除数不能为零'}:{text,result:'47'})
  }
  assert.equal((await sharedRequest('/calculate',{text:'12+35',action:'equals'})).result,'47')
  await assert.rejects(sharedRequest('/calculate',{text:'7/0',action:'equals'}),/除数/)
  console.log('calculator adapter OK')
}
test().catch(e=>{console.error(e);process.exitCode=1})
