const assert=require('node:assert/strict')
const {MotionDetector,motionSettings}=require('../web/motion.js')
assert.throws(()=>motionSettings({pause:.1}))
assert.throws(()=>motionSettings({startLevel:2,stopLevel:2.2}))
assert.throws(()=>motionSettings({skipAfter:.35,guard:.4}))
const frames=Array.from({length:240},(_,i)=>['gyro','accel'].map(s=>[(i+1)/30,s,0,0,0])).flat()
async function test(){
  let previous=0
  global.fetch=async(path,opts)=>{
    assert.equal(path,'/motion')
    const {token,rows,config}=JSON.parse(opts.body)
    assert.equal(token,previous||undefined)
    assert.equal(config.pause,.5)
    assert.ok(rows[0][0]>previous)
    previous=rows.at(-1)[0]
    const history=rows.map(r=>[r[0],0,'waiting',null])
    return Response.json({token:previous,last:previous,history,events:[]})
  }
  for(const keep of [true,false]){
    previous=0
    const d=new MotionDetector(0,{pause:.5},keep)
    await d.feed(frames.slice(0,80))
    await d.feed(frames)
    assert.equal(d.cursor,8)
    assert.equal(d.history.length===frames.length,keep)
    if(!keep)assert.ok(d.last-d.history[0][0]<=5)
  }
  console.log('motion adapter OK')
}
test().catch(e=>{console.error(e);process.exitCode=1})
